# Integrating APIs, Webhooks, and Controlling Duplicate Tasks in AWX / Automation Controller

## 1. Problem statement: one event must not deploy twice unintentionally

When managing infrastructure configuration with Ansible, teams commonly want playbooks triggered automatically from **CI/CD**, change-management systems, or Git events. For example, a branch merge fires a webhook telling AWX to run an app configuration job on staging; after tests pass, operators approve production deployment.

If you connect systems naively — **every HTTP request spawns a new job** — you quickly encounter these failure modes:

- GitHub/GitLab retries a webhook after a timeout even though AWX already received the initial event.
- CI/CD retries an HTTP POST because it missed the response; the first job may already exist.
- Two operators click **Launch** on the same Job Template while one run is waiting.
- Pushes, merge requests, workflows, and schedules all trigger updates to the same host group.
- Two jobs using different inventory/config versions simultaneously edit files, restart services, or rotate secrets on one host.

**This lesson focuses on separating three distinct concerns:**

1. **Triggering a job** via API or webhook.
2. **Detecting and deduplicating repeated deliveries** (the same event delivered multiple times).
3. **Controlling overlapping deployments** (two distinct events targeting the same resource simultaneously).

These are not the same problem. AWX's **Concurrent Jobs** toggle controls parallel execution inside one Job Template, **not uniqueness on a webhook delivery ID**. For strict deduplication, you need an external **idempotency/deduplication** layer or queue combined with idempotent playbooks.

After this lesson, you will know how to lock down Job Templates, call the REST API, use GitHub/GitLab webhooks, monitor job results, design deduplication keys, and handle retries/timeouts without spawning unintended extra jobs.

> **Practice scope:** All URLs, Job Template IDs, and tokens in examples are illustrative, not live endpoints. No commands in this lesson were executed against a real AWX server. All POST requests creating jobs must run against an **authorized AWX lab** using harmless templates before production rollout.

## 2. Components to understand before integrating

| Component | Role in AWX/Controller | Automation notes |
|---|---|---|
| **Project** | Links playbook content to Git/SCM or managed code source | Know which exact revision each job runs |
| **Inventory** | Selects hosts, groups, variables, and inventory sources | Never mix staging and production; verify host sets |
| **Credential** | Provides host, cloud API, Vault, SCM auth... | Scope per environment; never pass passwords in API payloads |
| **Execution Environment** | Image holding Ansible/collections/dependencies for jobs | Pin tested images to avoid surprise runtime shifts |
| **Job Template** | Configures playbook, inventory, credentials, host limits, prompts | Maintain separate templates for sensitive environments |
| **Job** | One concrete execution from a Job Template | Has its own ID, status, timestamps, and output |
| **Workflow Job Template** | Chains jobs, approvals, and success/failure branches | Workflow job IDs differ from single job IDs; poll the right endpoint |
| **Webhook** | Receives GitHub/GitLab events to trigger templates/workflows | Enforce secret/signature checks and restrict subscribed event types |
| **API token** | Authenticates programmatic REST API callers | Store in secret manager with least-privilege `Execute` rights |

High-level integration options:

```mermaid
flowchart TD
    A[Git push / merge / CI event] --> B{Integration pattern}
    B -->|Direct webhook| C[AWX webhook endpoint]
    B -->|Deduplicating gateway| D[Webhook gateway / queue]
    B -->|CI calls API| D
    D --> E[Check delivery ID and resource lock]
    E --> F[POST Job Template launch API]
    C --> G[AWX Job Template / Workflow]
    F --> G
    G --> H[Job queued and run in EE]
    H --> I[Poll status and verify outcome]
    I --> J[Update CI / audit / alerts]
```

These two paths are **architectural choices**, not two mechanisms to wire simultaneously. Sending the exact same webhook directly to AWX **and** to a gateway calling `POST .../launch/` creates duplicate triggers. Define **one launch owner** per event class.

## 3. Designing strictly bounded Job Templates

Before calling the API or enabling webhooks, prepare a Job Template in an AWX lab. Example:

```text
Project:          infra-automation
Playbook:         playbooks/check_app.yml
Inventory:        inventory-staging-lab
Execution Env:    ee-ansible-reviewed
Credential:       ssh-staging-lab
Job Template:     verify-app-staging
Job Type:         Run (or Check for verification templates)
Concurrent Jobs:  Disabled for lab
```

When scaling to production, create **dedicated templates** like `deploy-app-production`, binding only production inventory and production credentials. Never expose one template that lets API callers swap inventory, credentials, job type, or limit freely without need.

In the Job Template form, fields marked **Prompt on Launch** can be overridden at run time. Lock down critical inputs on the template; when runtime inputs are genuinely required, use a **Survey** enforcing variable names, types, and acceptable values.

| Setting | Staging / production recommendation | Risk if left open |
|---|---|---|
| Inventory | Locked per template/environment | Caller picks production hosts by mistake |
| Machine / Vault Credentials | Bound per template privileges; avoid open Prompt on Launch | Caller exercises unintended privileges |
| Limit | Fixed or constrained via approved process | Caller widens host target past approved change scope |
| `extra_vars` | Only required Survey variables | Overrides `group_vars`, safety flags, or environment selection |
| Project revision | Tested release SHA/tag | Job runs unapproved commits |
| Execution Environment | Pinned and tested image | Modules/plugins behave differently across runs |
| Concurrent Jobs | Disabled by default when touching shared resources | Same-template jobs modify files/restart services concurrently |

**RBAC role:** API tokens must never belong to a system-wide `admin`. Create a service account or token per Controller version policy granting only launch permission on required templates and matching job status visibility. Launching a template can trigger privileged host operations; audit the privileges of attached credentials too.

## 4. Essential REST API endpoints

AWX exposes REST API `/api/v2/`. Common endpoints:

| HTTP | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v2/` | Discover API and available resources |
| `GET` | `/api/v2/job_templates/{id}/` | Read Job Template configuration and metadata |
| `GET` | `/api/v2/job_templates/{id}/launch/` | Check launch readiness and required inputs |
| `POST` | `/api/v2/job_templates/{id}/launch/` | Request creating **a new job** from the template |
| `GET` | `/api/v2/jobs/{id}/` | Poll status of a created job |
| `GET` | `/api/v2/jobs/{id}/stdout/` | Fetch job output (govern read rights and storage) |
| `POST` | `/api/v2/jobs/{id}/cancel/` | Request canceling a job if permitted and active |
| `GET` | `/api/v2/workflow_job_templates/{id}/launch/` | Inspect launch readiness for a workflow template |
| `POST` | `/api/v2/workflow_job_templates/{id}/launch/` | Request creating a workflow job |
| `GET` | `/api/v2/workflow_jobs/{id}/` | Poll workflow job status |

**Trailing slashes `/` matter:** AWX may redirect URLs lacking a trailing `/`; API clients should use canonical URLs to prevent unexpected POST redirects. The `launch` endpoint is not a synchronous "run to completion" call—it enqueues a job for Controller orchestration. Capture **the job ID** from the response and poll status separately.

### 4.1. Authenticating API calls over HTTPS

Most integrations pass a **token** in the `Authorization: Bearer ...` header. Inject URLs and tokens via CI/CD secret injection; never commit them to repositories:

```text
AWX_URL=https://awx.example.invalid
AWX_TOKEN=<supplied by secret manager, never committed>
```

`awx.example.invalid` is a non-routable example hostname. Real HTTPS deployments require trusted TLS certificates; configure internal CAs in the client trust store. **Never use `verify=False` or `curl -k` to bypass TLS errors in production.**

Quick `curl` read example (**run only against an authorized lab controller**):

```bash
# AWX_URL and AWX_TOKEN injected securely by CI/secret manager.
curl --fail-with-body --silent --show-error \
  --header "Authorization: Bearer ${AWX_TOKEN:?Missing AWX_TOKEN}" \
  --header 'Accept: application/json' \
  "${AWX_URL:?Missing AWX_URL}/api/v2/job_templates/42/launch/"
```

This illustrates quick API inspection. Passing tokens directly in CLI header flags can **expose the token in process listings or command logs on non-isolated runners**, even though shell history hides variable expansion. Production scripts should read tokens from secret stores inside the process, avoid `set -x`, never log request headers, and run on trusted runners.

## 5. Launching jobs from an authorized CI program

At the API level, clients should follow:

1. `GET .../launch/` to confirm template readiness and check required inputs.
2. `POST .../launch/` **at most once** per deduplicated request.
3. Capture `job`/`id` from the response and **persist it to a durable orchestration log**.
4. `GET /api/v2/jobs/<job_id>/` until terminal status.
5. Report results to CI or change management; never equate HTTP POST success with deployment success.

### 5.1. Python example reading the API and launching a lab Job Template

This `requests` example **illustrates API interaction only** and lacks deduplication locks. Run only against an AWX lab with harmless templates—never deploy it as a production webhook gateway. Pin a tested `requests` version in runner dependencies.

```python
# launch_lab.py — illustrates one API call, NOT a deduplicating service
import json
import os
import time

import requests

base = os.environ["AWX_URL"].rstrip("/")
token = os.environ["AWX_TOKEN"]
template_id = 42  # ID of a harmless Job Template in AWX lab

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {token}",
    "Accept": "application/json",
})
session.verify = True  # Use valid trust store or authorized internal CA

launch_url = f"{base}/api/v2/job_templates/{template_id}/launch/"

# Check whether template is ready to start.
ready_response = session.get(launch_url, timeout=(5, 20))
ready_response.raise_for_status()
readiness = ready_response.json()

if not readiness.get("can_start_without_user_input", False):
    raise RuntimeError("Template missing required credentials/inputs; inspect launch options")

# Lab template enables Survey or Prompt on Launch for change_ticket.
payload = {
    "extra_vars": json.dumps({"change_ticket": "CHG-LAB-001"})
}

# WARNING: if POST times out, DO NOT immediately POST again.
response = session.post(launch_url, json=payload, timeout=(5, 30))
response.raise_for_status()
result = response.json()

if result.get("ignored_fields"):
    raise RuntimeError(f"Launch fields rejected: {list(result['ignored_fields'])}")

job_id = result.get("job") or result.get("id")
if not isinstance(job_id, int):
    raise RuntimeError("Could not determine Job ID; inspect raw response")

print(f"AWX accepted job_id={job_id}")

terminal_states = {"successful", "failed", "error", "canceled"}
for _ in range(60):
    job_response = session.get(f"{base}/api/v2/jobs/{job_id}/", timeout=(5, 20))
    job_response.raise_for_status()
    status = job_response.json().get("status")
    if status in terminal_states:
        print(f"job_id={job_id}, terminal_status={status}")
        if status != "successful":
            raise RuntimeError(f"Job did not succeed: {status}")
        break
    time.sleep(5)
else:
    raise TimeoutError("Polling timed out; job may still be running")
```

Common job states include `new`, `pending`, `waiting`, `running`, and terminal states `successful`, `failed`, `error`, `canceled`. **Polling timeout does not mean the job failed**; preserve the job ID and inspect/monitor rather than launching another job.

**Two adjustments needed before real use:**

- Here, `change_ticket` is accepted only if the template permits it via **Survey** or `ask_variables_on_launch`. Prefer governed Surveys; if disallowed, `extra_vars` may be **ignored** and reported in `ignored_fields`.
- `can_start_without_user_input` reflects template state at GET time; permissions or dependencies can still change before POST. Handle API errors explicitly, and never assume every HTTP error means AWX failed to create a job.

This example **lacks durable state persistence** and does not solve races between triggers. Those belong to the deduplication architecture in sections 9–10.

### 5.2. Why not pass all parameters via `extra_vars`?

`extra_vars` holds high precedence in Ansible and overrides inventory/role variables. In AWX, `extra_vars` submitted to the launch API are accepted only for enabled Survey fields **or** when `ask_variables_on_launch: true`. Fields like inventory, credentials, and limit likewise change only per Prompt on Launch settings and permissions.

Safer inputs are tightly typed/bounded values like `change_ticket` or `release_version`. **Never** accept arbitrary `ansible_become_password`, `ansible_host`, `target_environment`, or raw YAML blocks from webhooks directly into jobs. Check `ignored_fields` and actual job metadata post-launch.

To lock a workflow to an environment, use **dedicated Job Templates** binding inventories and credentials in Controller. Never rely on passing `environment=production` in `extra_vars` to pick target hosts.

## 6. Enabling built-in GitHub/GitLab webhooks in AWX

AWX has **direct webhook integration for GitHub and GitLab** on Job Templates and Workflow Job Templates. Per AWX documentation, basic setup steps are:

1. Create a Job Template or Workflow Template with proper project, inventory, playbook, and permissions.
2. Open the template, check **Enable Webhook**, and select **Webhook Service** (`GitHub` or `GitLab`).
3. Save to generate the **Webhook URL** and **Webhook Key**.
4. In GitHub/GitLab repository settings, create a webhook with that URL and secret/token, subscribing **only to required events**.
5. Enable SSL/TLS verification, send a test event, and confirm the job appears in AWX.

In GitHub, paste Webhook URL into **Payload URL**, choose `application/json`, paste **Webhook Key** into **Secret**, and pick only needed events. In GitLab, supply the Webhook URL and token field matching your version; AWX docs describe **Secret Token** for built-in integration.

### 6.1. Distinguishing Webhook Key from Webhook Credential

| Property | Purpose | When used |
|---|---|---|
| **Webhook URL** | AWX endpoint receiving SCM events | When SCM sends events to AWX |
| **Webhook Key** | Shared secret for AWX to verify incoming webhooks per supported mechanism | When AWX receives requests from SCM |
| **Webhook Credential** | SCM credential, usually holding a token for AWX to **post job status back to SCM** | When AWX updates commit/PR/MR checks |
| **AWX API token** | Lets external programs invoke AWX REST API | When CI/gateway calls `POST .../launch/` and polls status |
| **Machine / Vault Credential** | Lets Ansible jobs connect to hosts or decrypt secrets | When AWX executes playbooks |

**Never reuse one token for everything.** Webhook Key authenticates incoming SCM requests and confers zero SSH access. Webhook Credential posts status updates back and is not a gateway API token. Machine/Vault credentials stay isolated inside AWX Credential objects with strict RBAC.

Per AWX documentation, status callbacks target **GitHub pull request events** and **GitLab merge request events**; for other events, AWX may run the job without a matching PR/MR status target to update. Separate **job ran** from **SCM received status**.

### 6.2. Incoming payload in AWX

When launched by a webhook, AWX injects the payload into an extra variable named **`awx_webhook_payload`**. Treat it as external data from another system, not code reviewed alongside your playbook.

```yaml
# Example verifying webhook payload presence without printing raw contents
---
- name: Validate webhook input in lab job
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Verify webhook payload was provided
      ansible.builtin.assert:
        that:
          - awx_webhook_payload is defined
          - awx_webhook_payload is mapping
        fail_msg: 'This job must be triggered by a valid webhook'
      no_log: true
```

Never dump full `awx_webhook_payload` into production logs: it can contain repo details, branches, commits, senders, and untrusted fields. If reading `ref` or `action`, first verify the schema for your **webhook provider and chosen event**, then allowlist repository/project, branch, and action. **Never pass payload fields directly into shell commands or inventory names.**

### 6.3. Compatibility notes for modern GitLab

Current GitLab docs also describe **webhook signing tokens**, HMAC-SHA256 signatures, and `webhook-id` / `webhook-timestamp` headers, whereas older versions relied on `X-Gitlab-Token`. AWX docs in several versions describe Secret Token authentication. **Never assume your AWX version supports every new GitLab verification mechanism**: verify exact GitLab/AWX versions and test safely in staging. If you need advanced HMAC/timestamp verification or custom replay defenses, front AWX with an organizational webhook gateway.

## 7. Three kinds of "duplicates" to distinguish in design

| Kind | Example | Signature | Primary defense |
|---|---|---|---|
| **Duplicate delivery** | Same GitHub webhook retried twice | Same provider, repository, and delivery ID | Durable dedup key with unique constraint |
| **Duplicate deployment intent** | Push and pipeline both request deploying one commit to staging | Distinct delivery IDs, yet identical release, environment, and target | Business/correlation key and explicit coalescing policy |
| **Overlapping deployments** | Two distinct releases A and B modify production hosts simultaneously | Distinct event IDs and releases targeting shared hosts/services | Resource-scope lock, queue/approval, no parallel execution |

For duplicate deliveries, GitHub sends **`X-GitHub-Delivery`** as the event identifier; GitLab provides **`Idempotency-Key`** across supported releases and `webhook-id` in newer releases, remaining stable across retries. Which header to rely on depends on **provider and version**; verify it is present and non-empty, and never trust client-supplied headers before validating signatures/tokens.

**Same commit does not always equal duplicate intent**: a rollback followed by re-deploying the same SHA, or a deliberate re-run after fixing infrastructure, can be valid. Thus business keys should capture intent, and **authorized retries** must issue a fresh `attempt_id` via proper permissions/approvals.

## 8. Can `Concurrent Jobs` replace deduplication?

**No.** On a Job Template, **Concurrent Jobs** (API field `allow_simultaneous`) governs whether multiple jobs from that template can run in parallel. When disabled, the scheduler generally **queues** simultaneous jobs; it does not collapse two identical webhook deliveries into **one job record**.

For example, if the same webhook arrives twice and spawns two jobs:

```text
Webhook delivery #A → Job 101 (running)
Webhook delivery #A → Job 102 (waiting)
```

Disabling Concurrent Jobs keeps Job 102 from running alongside Job 101, yet **Job 102 can still run right after Job 101 finishes**. If the playbook restarts services, rotates releases, or runs non-idempotent external steps, the second run can cause disruption.

Three limitations to remember:

1. **Template scope:** jobs from **two different templates** can still hit the same hosts. Disabling Concurrent Jobs on one template does not lock globally.
2. **Underlying resources:** jobs may use different inventories, limits, or workflows while modifying the same database or service. Locks must target **the actual protected resource**, not just template ID.
3. **Job slicing:** AWX docs note **job slicing can implicitly allow slices to execute in parallel**, even when `allow_simultaneous` is disabled. Avoid slicing for tasks requiring strict global ordering unless risks are assessed.

| Mechanism | Solves | Does not guarantee |
|---|---|---|
| `allow_simultaneous: false` | Prevents parallel runs of the same template | Does not deduplicate events; does not lock across templates |
| `serial: 1` in playbook | Batches hosts within one job | Does not stop two separate jobs from editing one host |
| Workflow approval | Gates when a step may proceed | Does not detect retried webhooks |
| Durable idempotency key | Returns prior record for retried deliveries | Does not serialize two distinct overlapping events |
| App/environment/host-scope lock | Prevents concurrent mutations on one resource scope | Does not replace task idempotency or rollback plans |

## 9. Gateway / queue architecture for true duplicate control

When systems require **at most one job intent per delivery**, place a gateway/worker in front:

```mermaid
flowchart TD
    A[Webhook / CI HTTP request] --> B[Verify signature, token, schema, allowlist]
    B --> C{Delivery ID already in DB?}
    C -->|Yes| D[Return stored result/tracking ID, do not re-POST]
    C -->|No| E[Insert durable record with unique key]
    E --> F[Enqueue under resource key]
    F --> G{Resource lock free?}
    G -->|No| F
    G -->|Yes| H[Acquire lock and prepare launch]
    H --> I[POST AWX launch once with controls]
    I --> J[Persist AWX job ID and status]
    J --> K[Poll GET jobs/id or receive verified callback]
    K --> L{Job terminal and post-checks done?}
    L -->|No| K
    L -->|Yes| M[Record outcome and safely release lock]
```

This is a **recommended external integration architecture**, not a built-in deduplication guarantee inside the AWX API.

### 9.1. Designing idempotency keys

A **delivery** deduplication key can be constructed as:

```text
delivery_key = provider + ':' + installation_or_project_id + ':' + delivery_id
```

Illustrative examples:

```text
github:org/repo:8f1b...d45
gitlab:project-27:2ac0...e11
```

Do not use bare `delivery_id` alone if multiple providers can collide. Bind the identifier to **an authenticated source**. Enforce a **unique constraint/index** on `delivery_key` in the database. Doing an unlocked `SELECT` then `INSERT` is insufficient because concurrent requests can both see "not found."

When business rules also require coalescing **duplicate deployment intents** (distinct event IDs, identical payload intent), define separately:

```text
deployment_key = app + ':' + environment + ':' + release_digest + ':' + approved_attempt_id
resource_key   = app + ':' + environment + ':' + target_scope
```

`deployment_key` depends on organizational policy. For commit-driven infra jobs, `release_digest` can be the playbook/desired-state revision. `resource_key` locks the target scope and must reflect affected hosts/services/clusters. Two jobs with different host targets that both mutate the same shared database or load balancer may still need **the same resource lock**.

### 9.2. Tracking request state outside AWX

A minimal ledger table:

```text
request_id | delivery_key (UNIQUE) | deployment_key | resource_key
-----------+-----------------------+----------------+-------------
status     | awx_job_id            | received_at    | updated_at
attempt    | source_revision       | approval_ref   | error_code
```

Suggested states:

| Gateway status | Meaning |
|---|---|
| `received` | Request authenticated and durably persisted |
| `queued` | Waiting for resource lock / approval |
| `dispatching` | Worker holds launch right; vulnerable to POST timeout |
| `submitted` | AWX job ID captured and stored |
| `running` | AWX executing / awaiting completion |
| `succeeded` | AWX succeeded and organizational post-checks passed |
| `failed` | AWX failed or post-checks failed |
| `unknown` | Uncertain whether POST created a job; reconciliation needed |

Transactions must guarantee only **one request** claims a given `delivery_key`; resource locks must likewise use atomic/transactional storage, never in-process variables when running multiple gateway replicas.

### 9.3. Handling the POST failure window to AWX

Dangerous race condition:

```text
Gateway                 AWX
   | POST launch ----------> |
   |                         | Creates Job 315
   | <--- connection lost -- |
   | Timeout, no job_id seen
```

If the gateway blindly retries POST, it can spawn **Job 316**. You cannot infer "POST never ran" merely from a timeout, connection reset, or intermediate proxy 5xx.

Therefore:

1. Mark the request **`unknown`/`reconcile_required`**, holding the resource lock and recorded delivery key.
2. Reconcile against AWX using time window, template, source revision, and a **correlation/request ID** passed via Survey if permitted; locate any real job before retrying.
3. If found, persist the Job ID and resume monitoring. If uncertain, escalate per operational runbook instead of auto-retrying when duplicate creation cannot be ruled out.
4. Audit any decision to issue a new **attempt**; operators must hold appropriate environment permissions/approvals.

**Never claim "exactly-once" solely from DB uniqueness + AWX POST.** Because the external DB transaction and AWX's job-creation transaction do not commit atomically together, an uncertainty window always exists. Practical designs aim for *effectively-once* via deduplication, reconciliation, idempotency, and approvals.

## 10. Pseudocode pattern for a deduplicating gateway

This is **pseudocode**, not production-ready application code. Functions like `verify_request`, `atomic_insert`, `claim_resource_lock`, `reconcile`, and `launch_once` must be implemented using your stack's framework, DB, queue, and API client.

```python
# PSEUDOCODE — illustrates algorithm, not directly runnable
def handle_delivery(request):
    verified = verify_request(request)  # signature/token, timestamp, allowlist
    if not verified:
        return reject(401)

    delivery_key = build_delivery_key(request)
    resource_key = build_resource_key(request)  # app + env + target scope

    # DB must enforce UNIQUE(delivery_key) transactionally.
    created, record = atomic_insert_if_absent(
        delivery_key=delivery_key,
        resource_key=resource_key,
        status="received",
    )
    if not created:
        return accepted_with_existing_request_id(record.request_id)

    queue.publish(record.request_id)  # use outbox/transactional queue in production
    return accepted_with_request_id(record.request_id)


def worker_process(request_id):
    record = load_request(request_id)
    if not claim_resource_lock(record.resource_key):
        return defer_request(request_id)

    try:
        mark_dispatching(request_id)
        job_id = launch_once(record)  # POST AWX; never blind-retry on timeout
        save_job_id(request_id, job_id)
        status = poll_until_terminal(job_id)
        record_result_and_postchecks(request_id, status)
    except LaunchOutcomeUnknown:
        mark_unknown_and_reconcile(request_id)
        return  # HOLD lock or hand off to reconciliation process
    finally:
        release_lock_only_if_safe_and_confirmed(request_id)
```

**Production caveat:** `finally` in this pseudocode must not release the lock if an AWX job may still be running. Durable locks need leases/heartbeats, fencing or equivalent ownership checks before unlock; if a worker crashes, never treat an expired lease as proof the AWX job stopped. If `queue.publish` fails after DB insert, use a **transactional outbox** or sweep un-dispatched records so events are never lost.

### 10.1. When should the webhook reply?

A webhook gateway should **authenticate, durably persist the request, return 2xx quickly**, and process the launch asynchronously via queue. This prevents SCM webhook timeouts and retries caused by long-running Ansible jobs. Return a `request_id` for status tracking; **never treat a webhook 2xx response as proof the job finished**.

If verification fails due to invalid signature or schema, return an appropriate error status and write a sanitized audit log. If the database fails to persist durably, do not fake success and do not launch jobs without deduplication protection.

## 11. Playbook-level idempotency: the second line of defense

Gateway deduplication guards launch requests, yet **playbooks must still be idempotent**: re-running against the same desired state should avoid unnecessary changes.

Illustrative staging playbook reading reviewed inventory variables and updating files only when contents differ:

```yaml
# playbooks/configure_app.yml — demo, run only on prepared lab hosts
---
- name: Configure app to desired state
  hosts: app
  become: true
  serial: 1
  vars:
    app_config_dir: /etc/example-app

  pre_tasks:
    - name: Allow only defined environment values
      ansible.builtin.assert:
        that:
          - app_environment is defined
          - app_environment in ['development', 'staging', 'production']
          - app_http_port is defined

  tasks:
    - name: Ensure config directory exists
      ansible.builtin.file:
        path: '{{ app_config_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Write basic config from environment data
      ansible.builtin.copy:
        dest: '{{ app_config_dir }}/app.conf'
        owner: root
        group: root
        mode: '0644'
        content: |
          environment={{ app_environment }}
          port={{ app_http_port }}
      notify: Report config change

  handlers:
    - name: Report config change
      ansible.builtin.debug:
        msg: 'Updated app configuration on {{ inventory_hostname }}'
```

This playbook contains no secrets and its handler **only logs debug output** without restarting real services. For production apps, validate config syntax, use proper roles, service handlers, and health checks. Mode `0644` suits **non-sensitive** data only; for secret-bearing files, use Vault/secret managers, tight modes, `no_log`, and block diff/log leaks.

`serial: 1` batches hosts within **one job run**, yet two separate Job Templates running concurrently against the same hosts can still overwrite each other. Playbook idempotency alone **does not replace** resource locks in gateways/CI.

Certain operations are inherently hard to make idempotent: API record creation, sending emails, rotating passwords, schema migrations, or unchecked scripts. Use target APIs supporting idempotency keys, atomic check-before-create conditions, or target-side transactions/locks. Never set `changed_when: false` just to hide operations that truly mutate state.

## 12. Securing APIs, webhooks, and job data

Defense layers must operate together:

| Layer | Recommendation |
|---|---|
| Transport | HTTPS only with trusted certificates; restrict network access to AWX/gateway |
| Incoming webhooks | Verify shared secret/signature per provider and version; reject invalid events |
| Replay protection | Verify timestamps where supported; store delivery IDs with TTL/retention matching retry windows |
| Event authorization | Allowlist repos/projects, event types, branches/tags, actions, environments, and approved releases |
| API tokens | Least-privilege service tokens; never log, never use shared admin tokens |
| Machine / Vault credentials | Bound per template, never passed via webhooks; separate staging/production |
| Extra vars | Constrain via Survey/Prompt on Launch; reject arbitrary payload variables |
| Runtime | Pinned EEs/collections and tested code revisions |
| Output | Protect stdout/`job_events`, avoid debugging secrets, restrict artifact access |
| Audit | Log delivery key, request ID, AWX job ID, action, actor, approved revision, and outcome |

For GitHub, webhooks support `X-Hub-Signature-256` verifying HMAC-SHA256 over the **raw request body**. For newer GitLab versions, provider docs describe HMAC signing tokens and `webhook-timestamp`; older secret tokens provide weaker guarantees. When building custom gateways, never just parse JSON and compare a caller-claimed string: validate using **provider-supported headers/signatures**, enforce replay checks, and perform constant-time signature comparisons.

**Never equate a webhook payload with deployment authorization.** An unmerged PR/MR webhook is not a release signal. Filter event types, check allowed branches/revisions, and enforce approvals inside workflows/CI; production normally requires a separate explicit approval step.

### 12.1. Caution when viewing `extra_vars` and stdout

AWX exposes job detail, events, and stdout screens. Webhook payloads may reside in `awx_webhook_payload`, while `extra_vars` holds Survey/launch API parameters. Never treat a value's presence inside AWX as justification to expose it on dashboards, APIs, or notifications.

Set `no_log: true` on tasks handling secrets and shield them from downstream debug tasks. Control who can read jobs/output and enforce retention. When posting status or notifications back to SCM, send only minimal info like job ID, commit, and status; never send `hostvars` or rendered config files.

## 13. Tracking status, timeouts, cancellation, and controlled retries

An integration client should track the **job identifier** immediately after launch. Handling guide:

| Scenario | Right action | What not to do |
|---|---|---|
| Job `pending`/`waiting` | Keep resource lock; inspect capacity/dependencies if prolonged | Assume job doesn't exist and spawn another |
| Job `running` | Monitor progress, redacted logs, and SLA | Launch a second job because no completion response arrived yet |
| Job `successful` | Run post-checks and record ledger outcome | Assume status guarantees external health checks passed |
| Job `failed`/`error` | Record failure, collect evidence, decide approved retry | Blindly loop retries on side-effecting jobs |
| Job `canceled` | Inspect partially applied tasks and host state | Assume cancel rolled back host changes |
| Gateway polling timed out | Keep job ID, re-query endpoint, or alert | POST launch again while job may still be running |
| POST timed out without job ID | Mark `unknown`, reconcile | Unconditionally retry POST |

`POST /api/v2/jobs/{id}/cancel/` requests cancellation, **not rollback**. A module already dispatched to a host may finish running even as AWX marks the job canceled. Application rollback requires dedicated playbooks/backups and procedures.

### 13.1. Correlation and event tracing

Minimal correlation chain in an orchestration system:

```text
SCM provider / repository / delivery ID
             |
             v
Gateway request ID ----- Approval / change ticket
             |
             v
AWX template ID + AWX job ID + SCM revision
             |
             v
Status / Health check / Audit record
```

In section 5's Python snippet, `change_ticket` links the job to an approved change. Production gateways should generate their own `request_id` and persist the correlation in the database before/after POST. If injecting `request_id` into jobs via Survey, confirm the template allows it and **never trust self-reported values from unverified webhooks**.

For **Workflow Job Templates**, `POST /api/v2/workflow_job_templates/{id}/launch/` creates a **workflow job**. Poll `/api/v2/workflow_jobs/{id}/`, then inspect child nodes/jobs. Never pass a workflow job ID to `/api/v2/jobs/{id}/` as if it were a single job.

## 14. End-to-end flow from CI/CD to production

Enterprise example with three tracks:

```text
Pull request / merge request
  → Lint + syntax check + test playbook against CI inventory

Merge to release branch
  → Gateway verifies webhook and deduplicates
  → Job Template deploy-staging with locked staging inventory
  → Check health and publish signed/authorized artifacts

Change request approved
  → Production workflow/approval
  → Gateway acquires lock app:production:cluster-a
  → Job Template deploy-production with locked production credential
  → Serial rollout, health checks, safe lock release
```

With this design, **a PR author does not automatically gain production deployment rights** just by pushing code to Git. CI tests and production deployments are separate jobs with distinct credentials and approvals. If both a PR webhook and a push webhook reference the same commit, gateway policy decides whether they are **two independent workflows** or duplicate requests; never blindly deduplicate all webhooks sharing a SHA.

## 15. Troubleshooting integration failures

| Symptom | Possible cause | Resolution |
|---|---|---|
| `401 Unauthorized` on GET/POST API | Missing, wrong, expired token, or invalid header | Check token source, TLS, and auth scheme; never log tokens |
| `403 Forbidden` on launch | Service account lacks Execute or related resource permissions | Inspect RBAC, template, inventory/credentials, and effective rights |
| Launch API reports missing inputs | Template requires launch-time credentials/survey/vars | Read `GET .../launch/` and configure template cleanly; avoid unnecessary fields |
| `extra_vars` ignored | `ask_variables_on_launch` off, Survey disallows, or field ignored | Check `ignored_fields`, Survey config, and effective job variables |
| POST succeeds yet no result immediately | Job is `pending`/`waiting`/`running` | Save job ID, poll `jobs/{id}`, do not launch again |
| One webhook spawns two jobs | SCM retry, missing gateway dedup, or dual launch paths | Inspect delivery IDs, unique constraint, and trigger topology |
| Two jobs run sequentially yet both apply | Disabling Concurrent Jobs only queues, never deduplicates | Add pre-launch deduplication and playbook idempotency |
| Two distinct templates modify same hosts | Lock keyed only by template ID, or no lock exists | Key resource locks by app/environment/resource scope |
| `Concurrent Jobs` off yet slices run in parallel | Job Slicing enabled | Review slicing behavior; avoid for globally ordered tasks |
| No status sent back to GitHub/GitLab | Event unsupported for status callback or missing Webhook Credential | Check PR/MR event type and status credential; job itself can still run |
| Webhook rejected after GitLab auth update | AWX/gateway lacks newer signing-token support or token mismatch | Verify exact AWX/GitLab versions and settings in staging; never disable TLS |
| Canceled job still modified host | Already-dispatched task finished; cancel does not roll back | Inspect host state and run approved rollback playbook if needed |
| Retry after timeout spawns extra job | Missing `unknown` state and reconciliation step | Keep durable ledger, query real job, require approval for new attempts |
| Job succeeded yet app broken | Playbook lacked health/integration verification | Add app verification, monitoring, and rollback; AWX status alone is insufficient |

## 16. Practice exercises and scenario questions

### Exercise 1 — Calling the API in an AWX lab

In an AWX lab, create a harmless Job Template running a playbook with only `debug` and `assert` against a local/lab inventory. Provision a least-privilege service token. Run `GET /api/v2/job_templates/{id}/launch/` to inspect requirements; then **in lab only** use a securely configured API client to launch a job, record the job ID, and track status via `GET /api/v2/jobs/{id}/`.

**Expected outcome:** clearly distinguish "POST launch succeeded" from "job completed successfully"; keep tokens and secrets out of lab outputs.

### Exercise 2 — Handling duplicate webhook deliveries

Suppose GitHub sends the same `X-GitHub-Delivery` twice because the gateway responded slowly the first time, and both requests hit two gateway replicas concurrently. Why is doing a `SELECT` then `INSERT` per replica insufficient? Describe the unique constraint and the response for the retry.

**Guided answer:** two replicas can both read "not found." Use a database unique constraint/atomic insert; the second request returns the existing `request_id` without calling AWX launch again.

### Exercise 3 — Distinguishing duplicate events from overlapping deployments

Two distinct deliveries both target `app:production:cluster-a`, carrying different commits A and B. Should you drop the second using the same `delivery_key`? How do you protect the cluster?

**Answer:** no, because these are two genuinely distinct events. Queue them under a resource lock and approval workflow; follow change management to pick which release proceeds or cancel the superseded one.

### Exercise 4 — Handling a POST timeout

The gateway called `POST .../launch/` and timed out before getting a response, while AWX may already have created Job 315. Propose the ledger state and exact reconciliation order before re-issuing an HTTP POST.

**Answer:** record `unknown` or `reconcile_required` while holding the lock; search AWX jobs by template, time window, and correlation data, saving the Job ID if matched; if still uncertain, escalate to operators instead of blindly retrying.

### Exercise 5 — Examining Concurrent Jobs

Send two distinct requests to one Job Template in lab. With **Concurrent Jobs disabled**, do they merge into one job? If the Job Template uses **slicing**, how does behavior change? Explain why two separate templates still need a shared resource lock when touching one system.

**Guided answer:** that setting controls concurrency, not deduplication. Job slicing can execute slices concurrently; separate templates can still collide unless coordinated by a shared orchestration lock.

## 17. Safe deployment checklist

- [ ] Every environment has isolated Job Templates, inventories, credentials, and permissions; production is protected independently.
- [ ] Project revisions, collections, and Execution Environments are selected/pinned to tested versions.
- [ ] REST API tokens belong to least-privilege service accounts, enforce HTTPS/TLS, and never enter logs.
- [ ] Webhook URLs/Keys are protected like secrets; GitHub/GitLab event types and repos/branches are allowlisted.
- [ ] Explicitly chose either **direct AWX webhook** or **gateway API launch**, avoiding double triggers.
- [ ] API launches check `GET .../launch/`, verify prompts/Surveys, and inspect `ignored_fields`.
- [ ] Durable delivery keys and unique constraints handle webhook retries.
- [ ] Resource locks/queues/approvals serialize distinct events touching shared hosts/services.
- [ ] Team understands disabling Concurrent Jobs **does not deduplicate jobs**, and slicing can run parallel slices.
- [ ] POST timeouts enter an `unknown` state with reconciliation instead of blind retries.
- [ ] AWX job IDs, terminal statuses, correlation IDs, and non-sensitive audit trails are persisted.
- [ ] Playbooks are appropriately idempotent with check/limit/serial, health checks, and rollback plans.
- [ ] Secrets are excluded from webhook payloads and stdout; notifications leak no sensitive data.
- [ ] Rehearsed retries, duplicate webhooks, timeouts, job cancellations, and failed deploys in an AWX lab before live use.

## Official documentation references

- [Ansible AWX — Job Templates](https://docs.ansible.com/projects/awx/en/latest/userguide/job_templates.html): template setup, Surveys/extra vars, Prompt on Launch, Webhooks, and Concurrent Jobs.
- [Ansible AWX — Working with Webhooks](https://docs.ansible.com/projects/awx/en/latest/userguide/webhooks.html): GitHub/GitLab webhooks, URL, Key, credentials, and `awx_webhook_payload`.
- [Ansible AWX — API Conventions](https://docs.ansible.com/projects/awx/en/latest/rest_api/conventions.html): `/api/v2/` paths, HTTP methods, and trailing slashes.
- [Ansible AWX — API Reference](https://docs.ansible.com/projects/awx/en/latest/rest_api/api_ref.html): Job Template launch, jobs, workflow jobs, status, and stdout endpoints.
- [Ansible AWX — API Authentication](https://docs.ansible.com/projects/awx/en/latest/rest_api/authentication.html): token-based authentication and client API usage.
- [Ansible AWX — Jobs](https://docs.ansible.com/projects/awx/en/latest/userguide/jobs.html): job states, events, and outcomes.
- [Ansible AWX — Job Slicing](https://docs.ansible.com/projects/awx/en/latest/userguide/job_slices.html): slices and impact on concurrent execution.
- [GitHub — Webhook events and payloads](https://docs.github.com/en/webhooks/webhook-events-and-payloads): `X-GitHub-Delivery`, `X-Hub-Signature-256`, and event names.
- [GitLab — Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/): secret/signing tokens, idempotency/delivery headers, retries, and replay defense by version.
