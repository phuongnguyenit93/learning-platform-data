# Configuring Schedules, Notifications, and Retrieving Job History

As Ansible moves from manual execution to continuous infrastructure operations, DevOps teams routinely need to **run playbooks periodically**, **receive alerts when jobs hit issues**, and **trace which hosts a run affected**. AWX and Automation Controller platforms provide a UI, scheduler, notification integrations, RBAC, and execution history to meet those requirements.

This lesson belongs to the **AWX and Controller** chapter of the Ansible infrastructure configuration management track. It connects with inventories, connections, playbooks, modules, Jinja2, roles, collections, Ansible Vault, Execution Environments (EE), and pre-change checks for consistent multi-host operations. The focus is on **creating schedules for job templates**, **binding notification templates to events**, and **querying job details, stdout, and events** for verification, troubleshooting, and auditing.

> **Principle:** Schedules answer **when a job is created**; notifications answer **who needs to know the outcome**; job history answers **what actually happened**. The three components complement one another and are not interchangeable.

## 1. Learning objectives

After completing this lesson, you can:

- Distinguish **Job Template**, **Job**, **Workflow Job Template**, **Schedule**, and **Notification Template**.
- Configure one-time, daily, or recurring schedules in the AWX UI; understand timezones, UTC, and RRULEs.
- Verify `Next Run`, toggle schedules, prevent overlapping jobs, and select proper inventory/credentials/EE.
- Create Email, Slack, or Webhook notifications; attach them to **Started**, **Success**, and **Error** events.
- Know how to investigate failed notification deliveries **without confusing them with playbook failures**.
- Retrieve job history via the UI and REST API endpoints `/api/v2/jobs/`, `stdout`, and `job_events`.
- Distinguish logs, events, activity/audit trails, and data retention policies.
- Design a periodic check scenario that is monitorable, traceable, and leak-free.

## 2. What role does AWX/Controller play?

AWX is the open-source project providing an Ansible management and orchestration platform via UI and API. **Red Hat Ansible Automation Controller** is the product in the Automation Platform ecosystem; exact terminology, UI, and features may vary by release. In this lesson, **AWX/Controller** refers to the automation orchestration layer; step-by-step actions and illustrative endpoints use **AWX API v2**.

```mermaid
flowchart LR
    U["Operator / CI"] --> A["AWX/Controller<br/>RBAC + Schedules"]
    G["Git Project"] --> A
    I["Inventory + Credentials"] --> A
    EE["Execution Environment"] --> A
    A -->|"Scheduled time"| J["Job from Job Template"]
    J -->|"Ansible/EE"| H["Managed hosts / APIs"]
    J --> EV["Stdout + Job Events + Status"]
    EV --> N["Notifications<br/>Email/Slack/Webhook"]
    EV --> Q["UI / REST API<br/>Job history"]
```

| Component | Function | Example |
| --- | --- | --- |
| **Project** | Points to repository holding playbooks/roles/collections | Config Git repository |
| **Inventory** | Target hosts/groups and variables | `staging`, `production` |
| **Credential** | Auth to target hosts, SCM, APIs, or Vault | SSH key, machine credential |
| **Execution Environment** | Image containing `ansible-core` and job dependencies | EE with `ansible.posix`, `community.general` |
| **Job Template** | Recipe running a playbook with Project, inventory, credentials, options | `JT-Staging-Config-Audit` |
| **Job** | **One specific execution** from a template, with its own ID | Job ID `4821` (illustrative) |
| **Schedule** | Rule creating executions at specified times/intervals | Daily at a fixed hour |
| **Notification Template** | Reusable notification channel configuration | `Ops-Failure-Slack` |
| **Notification** | Record of one notification delivery attempt | A job-failed alert |

**Do not confuse Job Template with Job:** editing a template affects future launches, yet never turns a completed job into a new one. Schedules attach to a template/resource, while each execution gets its own ID, status, stdout, and events.

## 3. Minimum prerequisites before scheduling

Before creating a schedule, ensure:

1. **Project** reaches the actual playbook Git repository and has synced appropriate content.
2. **Inventory** selects the exact host group, avoiding `hosts: all` unless intentionally targeting every machine.
3. **Credentials** work and hold only necessary permissions for that environment; Vault passwords or secret backends are supplied securely.
4. **Execution Environment** has compatible `ansible-core`, collections, Python libraries, and system packages for the playbook.
5. **Job Template** has been manually tested in staging, with post-checks or `--check/--diff` where modules support them.
6. The schedule creator holds **permissions** on the template/resource and related objects under AWX RBAC.
7. AWX has an active scheduler and execution capacity, a verified timezone, and a ready notification backend.

If the template still requires interactive inputs missing at runtime, an **unattended schedule** can fail to launch. Inspect **Prompt on Launch**, surveys, credentials, inventory, limit, tags, and extra variables carefully before enabling a schedule.

### Read-only playbook example for practice

Suppose the staging inventory has a `staging` group of authorized Linux hosts; playbook `playbooks/staging-connectivity.yml`:

```yaml
---
- name: Check connectivity to staging hosts
  hosts: staging
  gather_facts: false
  tasks:
    - name: Verify Ansible can run module on Linux
      ansible.builtin.ping:
      register: ping_result
      changed_when: false

    - name: Confirm host responded
      ansible.builtin.assert:
        that:
          - ping_result.ping == "pong"
        fail_msg: "Host did not reply to Ansible ping as expected"
```

`ansible.builtin.ping` tests module execution over the Ansible connection, **not ICMP ping**. It requires connectivity and a compatible Python on the Linux managed node. For Windows, use appropriate modules and connections such as `ansible.windows.win_ping` rather than reusing this snippet verbatim.

This example checks only connectivity; it does not evaluate whether application configs are right or services are healthy. Real configuration audits require application-specific assertions.

## 4. Setting up the Job Template before creating a Schedule

In the AWX UI, exact navigation may vary slightly by version. A common sequence:

1. Go to **Resources → Templates**, create or open a **Job Template**.
2. Give it a clearly scoped name, such as `JT-Staging-Connectivity-Check`.
3. Select the proper **Job Type** (`Run` for normal execution; `Check` to simulate when supported by the playbook).
4. Select the Project and playbook `playbooks/staging-connectivity.yml`.
5. Select the **staging** inventory, proper credentials, execution environment, and scope limits (`Limit`, `Job Tags`, `Verbosity`) if needed.
6. Check **Prompt on Launch** fields; supply fixed defaults or survey data suitable for unattended runs.
7. Save the template and **Launch manually** in the test environment to confirm connectivity, permissions, and output.

A Job Template must be treated as a **privileged operation**. Even if a schedule runs daily, if the playbook contains state-changing tasks, every scheduled run can modify target hosts. Distinguish clearly between **audit/read-only**, **check mode**, and **apply configuration** templates.

## 5. Creating a schedule in the AWX UI

In the AWX UI, you typically **create a schedule from the target resource itself**: Job Template, Workflow Job Template, Project, or Inventory Source. The global Schedules screen lets you view/edit/toggle schedules; UI layouts vary by AWX version.

### Steps to schedule a Job Template

1. Open **Templates → JT-Staging-Connectivity-Check**.
2. Open the **Schedules** tab → **Add**.
3. Enter **Name**, e.g., `Daily-Staging-Connectivity`.
4. Choose **Start Date**, **Start Time**, **Local Time Zone**, and **Repeat Frequency**.
5. If the UI offers launch parameter overrides, fill in only variables/credentials/inventory permitted by the template and access controls.
6. Review **Schedule Details** and upcoming preview occurrences; confirm timezone, target resource, and recurrence count.
7. Save; check whether the record is `Enabled` and inspect **Next Run**.

Target example: check staging **daily at 09:00 Asia/Ho_Chi_Minh**. Confirm which timezone the UI is using; never assume browser time, controller server time, and form input time match. If avoiding local DST shifts, configuring in UTC is often simpler.

### Resources that can be scheduled

| Resource | What does the schedule do? | Example |
| --- | --- | --- |
| Job Template | Launches a playbook via template | Check staging config every morning |
| Workflow Job Template | Launches an entire workflow with conditional nodes | Check → approve → apply per design |
| Project | Runs an SCM source update | Sync Git into AWX |
| Inventory Source | Refreshes inventory from a dynamic source | Sync hosts from cloud |
| Selected system/management jobs | Runs AWX maintenance tasks | Purge old records per retention policy |

**Project Update schedules differ from Job Template schedules.** A Git sync schedule does not run playbooks, and a playbook schedule does not always guarantee Git/inventory synced right beforehand. Check launch-time update options or build an explicitly ordered workflow if fresh data is required.

## 6. RRULE, UTC, and actual execution times

AWX represents schedules using **RRULE** syntax based on RFC 5545 with additional rules. When using the UI, you do not have to hand-write RRULEs; when calling the REST API or automating definitions, knowing the syntax prevents misaligned runs.

### Simple RRULE

```text
DTSTART:20300115T020000Z RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7
```

Meaning:

- `DTSTART:20300115T020000Z`: start time **January 15, 2030 at 02:00 UTC** (future example date).
- `FREQ=DAILY`: daily recurrence.
- `INTERVAL=1`: once every day.
- `COUNT=7`: maximum of seven occurrences under this rule.

Assuming Vietnam time (UTC+07:00) remains unchanged, `02:00 UTC` corresponds to **09:00 local time**. This is illustrative only; before creating live schedules, calculate against your real timezone and verify **Next Run** after saving.

Example Monday-to-Friday schedule:

```text
DTSTART:20300114T020000Z RRULE:FREQ=WEEKLY;INTERVAL=1;BYDAY=MO,TU,WE,TH,FR
```

Start date and weekday list must align with the goal. Schedules without `COUNT` or `UNTIL` can repeat indefinitely until disabled or deleted.

### Specifying timezone in DTSTART

AWX supports explicit timezone forms:

```text
DTSTART;TZID=Asia/Ho_Chi_Minh:20300115T090000 RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7
```

In timezones observing Daylight Saving Time, time conversion can get subtle. AWX documentation warns that schedules are processed in UTC and recurring rules pinned to a local wall time may shift relative to UTC across DST transitions. For critical operational windows, use **schedule preview** or inspect occurrences in both local time and UTC around DST changes.

### RRULE limits to know

- Must specify `DTSTART` with an explicit timezone: `Z` suffix for UTC or a valid `TZID`.
- Must include at least one `RRULE` and `INTERVAL`.
- Do not use `FREQ=SECONDLY`; complex recurrence combinations have limits.
- Never combine `COUNT` and `UNTIL` in the same rule.
- After editing an active schedule, re-check **Next Run** and upcoming occurrences.

Do not copy RRULE snippets here straight to production without checking your exact AWX version's constraints.

## 7. Enabling, disabling, editing schedules, and avoiding overlapping jobs

Once created, the **Schedules** list or a resource's Schedules tab shows name, target object, enabled toggle, and **Next Run**. Operational notes:

- **Disable** stops future runs from that schedule; it **does not automatically cancel an already running job**.
- **Enable** resumes upcoming future occurrences; never assume AWX backfills missed runs from while it was disabled.
- To shift run times, edit the schedule cleanly and verify local/UTC times post-save.
- If a job runs longer than its interval, **queuing or overlap** risks arise depending on **Allow Simultaneous Jobs**, capacity, and template type.
- Avoid two logically overlapping schedules on the same template unless intentional; check other launch sources too (API, manual users, workflows).

Example: a configuration job takes 45 minutes while scheduled every 30 minutes. Letting two runs modify the same hosts can cause lock contention, repeated service restarts, or indeterminate state. Mitigate by widening intervals, enforcing idempotency, restricting concurrency, or moving to an ordered workflow.

**Never use schedules to bypass production change approval.** Approvals belong in workflows/roles/permissions and change policies; a schedule is strictly a timer trigger.

## 8. Reading schedules via REST API

AWX provides REST API v2. Common endpoints:

| Action | Endpoint | Purpose |
| --- | --- | --- |
| List schedules | `GET /api/v2/schedules/` | View schedules, enabled status, next run, and metadata |
| Read one schedule | `GET /api/v2/schedules/{id}/` | Inspect rule and linked resource |
| List schedules on a Job Template | `GET /api/v2/job_templates/{id}/schedules/` | Identify schedules bound to a template |
| Create schedule on Job Template | `POST /api/v2/job_templates/{id}/schedules/` | Create a schedule (requires permission) |
| Edit/disable schedule | `PATCH /api/v2/schedules/{id}/` | Update attributes such as enabled |
| Preview occurrences | `POST /api/v2/schedules/preview/` | Compute occurrence timestamps from an RRULE |

These paths follow documented AWX endpoints; replace `{id}` with real IDs **on systems you are authorized to access**. Do not treat sample URLs as live AWX servers.

### Preparing connection variables safely

Bash example for an authorized AWX environment:

```bash
# Example URL: replace with your own AWX HTTPS endpoint.
AWX_URL="https://awx.example.test"

# AWX_TOKEN must be injected by CI/secret manager or secure session.
# Never hardcode literal tokens in docs, Git, or shell history.
test -n "$AWX_TOKEN" || { echo "Missing AWX_TOKEN"; exit 1; }
```

Use least-privilege tokens and valid TLS. In `curl` examples, the token expands in a header argument; **on shared hosts, process arguments may be visible** even when shell history hides variable expansion. For sensitive workflows, prefer approved CLI/SDK tools or secret handling, keeping tokens out of command history, tracing, and logs.

### Listing existing schedules (read-only)

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/schedules/?page_size=20&order_by=-id"
```

Reading schedules for Job Template ID `42` (**illustrative ID**):

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/job_templates/42/schedules/"
```

Results are typically paginated JSON with `count`, `next`, `previous`, and `results`. Never conclude "there are only 20 schedules" if `next` is non-null. Audit scripts must follow pagination and filter using official API fields for your running version.

### Previewing run times from an RRULE

Sample request body for the preview endpoint (for practicing in an authorized lab):

```json
{
  "rrule": "DTSTART:20300115T020000Z RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7"
}
```

AWX returns upcoming local and UTC timestamps so operators can double-check before creating the schedule. If an environment does not expose the preview endpoint as shown, consult the live API browser at `/api/` on your deployed AWX instance.

### Schedule creation API example (write operation — authorized lab only)

Illustrative payload:

```json
{
  "name": "Lab-Daily-Staging-Check",
  "enabled": false,
  "rrule": "DTSTART:20300115T020000Z RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7",
  "extra_data": {}
}
```

You can submit this JSON via `POST /api/v2/job_templates/42/schedules/` if permitted. Setting `enabled: false` creates a draft that **will not auto-run**; only enable the schedule per process after verifying the target resource, occurrences, and launch fields.

Note: schedule creation can fail if permissions or required template launch fields are missing. **Do not blindly run POSTs against a live AWX from this lesson**; use this strictly to understand the API shape.

## 9. How Notification Templates differ from Notifications

A **Notification Template** defines how messages are sent: SMTP server, recipients, Slack channel, Webhook URL, and security options. A **Notification** is the record of one AWX delivery attempt using that template when an event fires.

```mermaid
flowchart LR
    J["Job / Workflow / Project Update"] --> E{"Event"}
    E -->|"Started"| S["Started notification templates"]
    E -->|"Success"| U["Success notification templates"]
    E -->|"Error / Failed"| F["Error notification templates"]
    S --> N["Notification records"]
    U --> N
    F --> N
    N --> O["Email / Slack / Webhook"]
    N --> A["Delivery status<br/>successful or failed"]
```

Common channels:

| Channel | Typical configuration fields | Things to check |
| --- | --- | --- |
| Email | SMTP server, port, TLS, credentials, recipients | Test send, spam filters, SMTP authentication |
| Slack | Token/endpoint and channel | Channel permissions, token, bot/webhook integration |
| Webhook | HTTPS URL, headers, payload body | Receiver returns valid HTTP status, auth checks, no data leaks |
| PagerDuty / Mattermost and others | Integration settings supported by AWX | Alert routing rules and recipient permissions |

**A failed notification does not flip a Job Template from `successful` to `failed`.** AWX tracks notification delivery status as a separate object. Always check **both job status and notification status** when validating monitoring flows.

## 10. Creating and attaching notifications in the AWX UI

### Create a Notification Template

1. Open **Notifications** in AWX administration/resources.
2. Click **Add** and enter a descriptive name, e.g., `Ops-Staging-Job-Error`.
3. Choose Organization and Type, such as **Email** or **Webhook**.
4. Fill in channel fields using managed credentials/tokens; never paste secrets into descriptions.
5. Save the template. Use **Test** to verify delivery if supported by your UI version.

### Attach the template to Job Template events

1. Open **Templates → JT-Staging-Connectivity-Check**.
2. Open the **Notifications** tab.
3. Toggle or attach the notification template for desired events:
   - **Started:** alerts when the job starts.
   - **Success:** alerts when the job completes successfully.
   - **Error:** alerts when the job fails or encounters an error trigger.
4. Save changes; launch a test job and inspect **job → notifications** in AWX.

Operational example: staging sends only **Error** to the team channel; production sends **Started** and **Error** to the on-call channel, while **Success** feeds summary reports. This avoids alert fatigue that causes operators to ignore real incidents.

**The UI may label "Failure" instead of "Error" depending on version or distribution**, yet in the AWX API the relationship is commonly named `notification_templates_error`. When automating via API, always check official endpoint names.

## 11. Notification inheritance and avoiding duplicate alerts

AWX supports **notification inheritance** across resources:

- A Job Template receives notifications attached directly **and** inherited from its Project/Organization.
- Project Updates can use notifications attached to the Project and Organization.
- Inventory Updates relate to an Organization and can inherit org-level notifications.
- Workflows and child job templates can both emit notifications when executed.

Consequently, enabling `Started` on a Workflow Job Template *and* on every child Job Template causes recipients to receive **multiple notifications** from a single workflow run. This is not necessarily a backend duplicate-send bug; those notifications reflect **distinct objects and events**.

Checklist when seeing too many alerts:

1. Identify whether Notification Templates sit at **Organization, Project, Job Template, Workflow**, or multiple levels.
2. Inspect which `Started`, `Success`, and `Error` triggers are enabled at each level.
3. Cross-check parent/child job IDs and job types inside payloads.
4. Consider keeping consolidated alerts on the workflow or only on critical stages depending on triage needs.
5. For webhook receivers, handle retries/duplicates cleanly using event/job IDs rather than assuming exactly-once delivery.

## 12. Customizing notification messages safely

AWX supports **custom notification messages** using Jinja2 over published context fields such as `job.id`, `job.name`, `job.status`, and related metadata. A concise message template might be:

```jinja2
AWX job {{ job.id }} ({{ job.name }}) finished: {{ job.status }}
```

Messages render inside AWX's **notification context**, not the playbook variable scope. Never assume `group_vars` or `hostvars` are accessible in notification Jinja2; follow AWX's **Supported Attributes** list.

What to include:

- Job name, ID, and resource/job template type.
- Status and timestamps.
- Environment/inventory if provided and permitted by policy.
- Link directing authorized staff to the Job Details page.

What to exclude:

- Decrypted Vault values, passwords, tokens, or private keys.
- Full `extra_vars`, inventories, lengthy stdout, or internal sensitive logs.
- Webhook URLs containing embedded query-string tokens.

Channel types structure bodies differently: email uses multi-line text/HTML, while webhooks usually need structured JSON payloads. Test against a **sandbox** receiver before enabling in production.

## 13. Checking notification status via API

Useful endpoints:

| Action | Endpoint |
| --- | --- |
| List Notification Templates | `GET /api/v2/notification_templates/` |
| Read one Notification Template | `GET /api/v2/notification_templates/{id}/` |
| List actual notifications | `GET /api/v2/notifications/` |
| Read one notification | `GET /api/v2/notifications/{id}/` |
| Notifications for a job | `GET /api/v2/jobs/{id}/notifications/` |
| Job Template Error notifications | `GET /api/v2/job_templates/{id}/notification_templates_error/` |
| Job Template Success notifications | `GET /api/v2/job_templates/{id}/notification_templates_success/` |
| Job Template Started notifications | `GET /api/v2/job_templates/{id}/notification_templates_started/` |

**Read-only** examples:

```bash
# Uses securely provisioned AWX_URL and AWX_TOKEN.
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/notifications/"

curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/notifications/?page_size=20&order_by=-id"
```

Job ID `4821` is illustrative. If the list is empty, check whether notifications are attached at the right event/level, whether the event actually occurred, and whether the API caller can view the object. If a notification record exists with an error, inspect the notification's own **delivery status/diagnostic**, not just the job status.

### Testing a notification template does not test the full job flow

Clicking **Test** on a Notification Template verifies only that a test message can reach the backend in a basic context. It does not prove Job Template triggers are enabled or that custom Jinja2 fields resolve cleanly during real jobs. Run a controlled test job and inspect its Notification record end-to-end.

## 14. What information does job history store?

Whenever a Job Template launches manually, on schedule, via workflow, or via API, AWX creates a **job instance with a unique ID**. Under **Jobs** in the UI or a template's **Completed Jobs** tab, operators can check statuses and open detail pages.

| Data group | Examples | Purpose |
| --- | --- | --- |
| Identifiers | Job ID, name, job type | Distinguish execution runs |
| Launch source | Scheduled, manual, workflow, API | Answer who/what triggered the job |
| Timestamps | Created, started, finished, elapsed | Measure timing, queue lag, and duration |
| Target objects | Job Template, Project, Inventory | Identify what playbook ran where |
| Source / runtime | SCM revision, Execution Environment | Support reproducibility and traceability |
| Authorization | Credentials, launcher, organization | Audit permission scope and accountability |
| Overall result | Successful, Failed, Running, Canceled,… | Run outcome |
| Detailed output | Stdout, task events, host summaries | Pinpoint failing or changed tasks/hosts |
| Notifications | Notification records and delivery status | Confirm whether alerts delivered |

A `successful` job means Ansible/AWX finished under the job's criteria; **it does not prove business requirements were met** if the playbook lacked necessary health checks and assertions.

## 15. Distinguishing job statuses in history

Common statuses:

| Status | Operational meaning |
| --- | --- |
| `new` / `pending` | Job created, awaiting required prerequisites |
| `waiting` | Job queued waiting to execute |
| `running` | Playbook actively executing |
| `successful` | Completed cleanly per Ansible/AWX |
| `failed` | Execution did not succeed |
| `error` | Orchestration/execution-layer error; inspect details per case |
| `canceled` | Job was canceled |

**A delayed start does not mean the schedule is broken.** If `Next Run` passed yet the job sits in `pending`/`waiting`, inspect the scheduler, execution capacity, instance groups, dependency jobs, concurrency limits, and currently running jobs. Schedules submit run requests; **they do not guarantee sub-second execution start times**.

Never assume every `failed` status is an SSH error: failures come from syntax/runtime bugs, credentials, inventories, task assertions, modules, project syncs, or capacity. Use stdout and events to localize the cause.

## 16. Retrieving job history in the AWX UI

Workflow to inspect a scheduled staging check:

1. Open **Jobs** and filter by template name, status, time range, or ID as supported by your UI version.
2. Open the specific job and check **Details**: status, inventory, project, playbook, credentials, execution environment, and timings.
3. Open **Output / Stdout** to trace play/task progression; look for `FAILED`, `UNREACHABLE`, or error lines.
4. Use **Events** filters to narrow down hosts and event types (failed, unreachable, skipped, changed).
5. Click individual event rows to view host, task, module, and structured details captured by AWX.
6. For environment-wide status, review **host summaries** and `ok/changed/failed/unreachable` counts.
7. Check linked **Notifications** to verify alerts sent cleanly.
8. Compare the latest run with the last passing run: what changed across **SCM revision, EE image, inventory, variables, credentials, or timing**?

Do not merely download giant raw logs and scan by eye: output can hold thousands of events, hit UI display caps, and contain sensitive data. AWX event filters reduce noise and prevent unnecessary log sharing.

## 17. REST API endpoints for listing and reading jobs

Common API v2 endpoints:

| Need | Endpoint |
| --- | --- |
| List all playbook jobs | `GET /api/v2/jobs/` |
| Single job by ID | `GET /api/v2/jobs/{id}/` |
| Jobs from a Job Template | `GET /api/v2/job_templates/{id}/jobs/` |
| Job stdout | `GET /api/v2/jobs/{id}/stdout/` |
| Task/host events for a job | `GET /api/v2/jobs/{id}/job_events/` |
| Host summary counts | `GET /api/v2/jobs/{id}/job_host_summaries/` |
| Job notifications | `GET /api/v2/jobs/{id}/notifications/` |
| Related activity stream | `GET /api/v2/jobs/{id}/activity_stream/` |
| Workflow jobs | `GET /api/v2/workflow_jobs/` |

### List recent jobs

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/?page_size=20&order_by=-id"
```

If `jq` is installed locally:

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/?page_size=20&order_by=-id" \
  | jq '.results[] | {id, name, status, launch_type, started, finished, elapsed}'
```

`jq` runs **on the API client host**, not on AWX. Returned `results` depend on the token's RBAC rights; follow `next` across pages when needed.

### Read a specific job and its events

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/"

curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/job_events/?page_size=50&order_by=counter"

curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/job_host_summaries/"
```

`counter` sorts events sequentially where supported by your API version. When inspecting high-volume jobs, paginate and filter server-side instead of dumping every event into CI logs.

### Read plaintext stdout

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/stdout/?format=txt"
```

`stdout` shows the Ansible stream, yet **is not the sole source** for notification delivery status, template metadata, or activity streams. For structured task/host parsing, query `job_events` and `job_host_summaries`.

**Security note:** avoid redirecting live stdout to shared files, CI artifacts, or public tickets. Although AWX masks some fields, unprotected debug/template tasks can still print secrets. Use `no_log: true` on sensitive tasks and audit plugin logging behavior.

## 18. Job history, events, and activity streams differ

Three data sources answer different questions:

| Source | Answers | Example |
| --- | --- | --- |
| **Job record** | Which run, what status, when, which template? | Job ID 4821 failed |
| **Job stdout / events** | Which task/host succeeded, changed, or failed? | Task `Copy config` failed on `staging-02` |
| **Activity stream / audit trail** | Who created/edited/deleted AWX config objects? | User changed a schedule, linked credential, or template |

Suppose a daily schedule starts failing Monday morning. Job history points to the failing job ID, events identify the host connection failure, while activity stream and project revision data show whether someone altered the inventory/template or pushed a Git change beforehand.

**Never conclude solely from the activity stream** that a Git change was deployed. Git commit, Project Sync, Job launch, and task execution are separate events; correlate them by timestamps, IDs, revisions, and execution evidence.

## 19. Job history retention and data protection

AWX includes cleanup/management jobs and data governance controls configured per version and organizational policy. Once jobs/history are purged, associated stdout and events may no longer be available for later investigation.

Questions to settle before configuring retention:

- How long must records be kept for audit, security, and regulatory rules?
- Which jobs should forward stdout/events outside AWX into an access-controlled central log store?
- Might logs hold internal IPs, secrets, command output, or personal data?
- What backup/restore policy governs AWX data?
- How rapidly does database storage grow with job and task-event volume?
- Are history viewers scoped properly to their Organization/Inventory?

**Never purge history solely to reclaim disk space without assessing audit impact.** At the same time, never keep secret-bearing logs indefinitely. Balance required records, access controls, retention windows, and redaction.

In operational playbooks, avoid `debug` on secrets; for tasks handling passwords/tokens:

```yaml
- name: Configure application credentials
  ansible.builtin.template:
    src: app-secret.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

`no_log: true` suppresses task output in Ansible; `diff: false` prevents diff mode from displaying sensitive file contents. Neither replaces filesystem permissions, Vault security, secret managers, or external log/plugin controls.

## 20. Operational scenario: morning staging check

Suppose a team operates 30 Linux staging hosts and wants daily connectivity checks before business hours. Requirement: if any host is unreachable, on-call staff receive an alert and can trace the job ID, failing host, and executed commit.

### Design

| Component | Illustrative configuration |
| --- | --- |
| Project | Git repository containing `playbooks/staging-connectivity.yml` |
| Inventory | `inventory-staging`, group `staging` |
| Credential | Machine credential scoped strictly to staging checks |
| EE | Image with Python, `ansible-core`, and needed collections |
| Job Template | `JT-Staging-Connectivity-Check` |
| Schedule | `Daily-Staging-Connectivity`; runs daily at a fixed hour |
| Notification | `Ops-Staging-Job-Error` enabled on **Error** |
| Job history | Records ID, `launch_type`, revision, status, started/finished, failed/unreachable hosts |

### Ordered verification steps

1. Test the Job Template manually on a few staging hosts; verify `--list-hosts`/inventory scope and zero unexpected changes.
2. Create a Notification Template with a test channel; test delivery before attaching to the job.
3. Attach the notification to the Job Template's **Error** event.
4. Create the Schedule initially **disabled**; check `Next Run` and verify local/UTC alignment.
5. Enable the Schedule per approval and observe a lab/staging run; do not deliberately break production hosts just to test notifications.
6. Locate the **new job ID** from the Job Template, inspect status and `launch_type`, and verify started/finished times, revision, and inventory.
7. On failure, inspect job events/host summary for the failing host, and inspect notifications to confirm alert delivery.
8. Once verified, write a brief ops note: job ID, run time, status, failure reason, responder, and internal link to the job.

Notice a job can be **successful with zero notifications sent** when only Error alerts are attached—which is intended. Conversely, **job failed + notification failed** are two distinct incidents to resolve separately.

## 21. Common errors and diagnostic guide

| Symptom | Check first |
| --- | --- |
| Cannot create schedule | RBAC permissions, resource type, required fields, prompts/surveys, and API validation |
| Schedule exists yet does not fire | `enabled`, `Next Run`, scheduler health, UTC conversion, target resource still exists |
| Job created yet stuck `pending`/`waiting` | Capacity, instance groups, execution nodes, dependencies, concurrency limits |
| Runs at wrong hour | Timezone at creation, UTC conversion, DST, recurrence, and system clock |
| Job runs an outdated Git revision | Project sync settings, SCM update history, revision used by the job |
| Job hits unexpected hosts | Inventory, `hosts:`, limit, variables, template prompts/surveys |
| Job succeeds yet no email/Slack arrives | Success trigger unattached, backend untested, notification failed |
| Duplicate notifications received | Inheritance from Project/Organization or both workflow and child job templates enabled |
| Test notification works yet real jobs send nothing | Trigger/attachment misconfigured or job never hit that event |
| Notification failed while job succeeded | Independent delivery failure; inspect Notification object |
| API returns 401 or 403 | Missing/expired token, insufficient RBAC permissions |
| API returns 404 | Wrong ID/endpoint, deleted object, or token lacks read visibility on resource |
| Job events missing after time passes | Retention/cleanup policy, permissions, or migration/upgrade |
| Stdout contains secrets | Unmasked playbook/plugin logs; audit `no_log`, diff, artifacts, and rotate exposed secrets |

### Diagnosing from schedule down to host

```text
No new job created?
    → Check Schedule (enabled, next_run, timezone)
    → Check scheduler, permissions, and target resource

Job exists yet hasn't run?
    → Check pending/waiting, capacity, dependencies

Job running/failed?
    → Open Job Details
    → Inspect inventory, SCM revision, credentials, EE
    → Inspect stdout, job_events, host summaries

Did the job create a notification?
    → Inspect notification record and delivery status
    → On failure: check Email/Slack/Webhook backend
```

## 22. Self-check exercises

**Q1.** AWX schedules a Job Template daily at 09:00. By 09:05 no hosts have been checked, yet a job sits in `waiting`. Can you conclude the schedule failed?

**A:** No. The job was created and is waiting on execution capacity or dependencies. Check queues, instance groups/capacity, and running jobs; schedules do not guarantee exact-second start times.

**Q2.** The job is `successful` yet the Webhook Notification reports `failed`. Must the playbook be re-run?

**A:** Not solely because of the notification failure. These are separate outcomes: the playbook succeeded while the Webhook delivery failed. Investigate the webhook endpoint, auth, and retry delivery per procedure rather than carelessly re-launching a state-changing job.

**Q3.** Why can a single workflow emit three `Started` notifications?

**A:** Both the workflow and child job templates may have `Started` enabled, or notifications are inherited from Project/Organization levels. Inspect attachment levels and job IDs before assuming AWX sent duplicates.

**Q4.** Which API reads Ansible console output for job `4821`, and which reads per-task/host events?

**A:** `GET /api/v2/jobs/4821/stdout/?format=txt` reads stdout, and `GET /api/v2/jobs/4821/job_events/` reads job events. This is an example ID; replace with a real one.

**Q5.** You schedule a job that has a "Prompt on Launch" field requiring user input. Will the schedule definitely run just like clicking Launch in the UI?

**A:** Not guaranteed. Scheduled runs have no human at the keyboard to supply inputs. Provide valid values in the schedule/survey or adjust the template so all required parameters resolve non-interactively.

**Q6.** Job history shows `successful`, yet the application returns HTTP 500. What must be improved?

**A:** The playbook needs real post-condition/health checks using assertions or HTTP check modules. AWX only reports success based on what the playbook actually verifies.

## 23. Checklist for periodic AWX operations

- [ ] Job Template tested in staging with matching inventory, credentials, and EE.
- [ ] Schedule bound to the right resource, timezone, recurrence, and `Next Run`.
- [ ] Every schedule has a clear name, owner, purpose, and environment scope.
- [ ] Prompt on Launch/survey fields resolve validly for unattended execution.
- [ ] Considered job duration, concurrency limits, capacity, and overlap risks.
- [ ] Notification Template tested through an approved channel.
- [ ] Notifications wired accurately to Started/Success/Error without noisy inheritance duplicates.
- [ ] Secrets, internal inventories, and raw stdout excluded from public notifications.
- [ ] Able to query job ID, template, SCM revision, timestamps, status, and launch type.
- [ ] Able to inspect job events, host summary, and stdout for diagnostics.
- [ ] RBAC and retention policies defined for job history, events, and audit trails.
- [ ] API tokens follow least privilege; commands/log files never expose credentials.
- [ ] Procedures exist to disable schedules, halt rollouts, and respond to production incidents.
- [ ] Verified behavior after every schedule/notification edit or AWX upgrade.

## Key takeaways

- **Schedules** spawn executions on time; **Job Templates** define how runs execute; each **Job** holds its own ID and status.
- **Notification Templates** define delivery channels; **Notifications** track each send attempt. Alert delivery failure does not mean the playbook failed.
- **Timezones/RRULE/UTC** govern real run times; always verify `Next Run` and preview occurrences.
- **Job history** should be read alongside `stdout`, `job_events`, `job_host_summaries`, Git revisions, and activity streams for complete investigations.
- **Automated schedules do not replace RBAC, safety checks, or production approvals**. Govern secrets, capacity, idempotence, and retention.

### References

- [AWX User Guide — Schedules](https://docs.ansible.com/projects/awx/en/latest/userguide/scheduling.html): UI schedule creation, timezones, UTC, toggling schedules, and Next Run.
- [AWX User Guide — Notifications](https://docs.ansible.com/projects/awx/en/latest/userguide/notifications.html): Notification Templates, inheritance, Started/Success/Error, and delivery status.
- [AWX User Guide — Job Templates](https://docs.ansible.com/projects/awx/en/latest/userguide/job_templates.html): Notifications, Completed Jobs, and template settings.
- [AWX User Guide — Jobs](https://docs.ansible.com/projects/awx/en/latest/userguide/jobs.html): job status, stdout, host events, filters, and job details.
- [AWX REST API Reference](https://docs.ansible.com/projects/awx/en/latest/rest_api/api_ref.html): Job Templates, Schedules, Jobs, and Notifications endpoints.
- [AWX OpenAPI Explorer](https://docs.ansible.com/projects/awx/en/latest/open_api/explorer.html): browsing endpoints, fields, permissions, and REST examples by version.
- [AWX — Scheduled Jobs / RRULE](https://github.com/ansible/awx/blob/devel/docs/schedules.md): RRULE, timezones, and schedule preview for APIs.
- [Ansible — Validating tasks with check/diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits of dry-run simulation before applying.
