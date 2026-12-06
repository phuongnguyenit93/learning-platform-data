# Distinguishing Controller from Automation Hub and Event-Driven Ansible

## 1. One automation platform, three distinct responsibilities

Once you can write inventories, playbooks, roles, and collections to manage infrastructure with Ansible, the next question is **how to operate automation across a team**: who is allowed to run jobs, where content comes from, when tasks execute, and what triggers them? Within the AWX and Red Hat Ansible Automation Platform (AAP) ecosystem, three components frequently appear together yet **do not perform the same job**:

- **AWX / Automation Controller:** manages and orchestrates playbook runs. This is where you configure inventories, projects, credentials, job templates, workflows, schedules, RBAC, and inspect job results.
- **Automation Hub:** stores, governs, and distributes curated **automation content** such as collections; a private automation hub can also serve as a registry for **execution environment (EE) images**. It is not the primary engine that runs playbooks on managed nodes.
- **Event-Driven Ansible (EDA):** ingests events, evaluates conditions using **rulebooks**, and triggers appropriate actions—such as launching a **Job Template** in Automation Controller.

You can summarize them with three verbs: **Hub supplies content → EDA decides when to react → Controller organizes and executes work**. All three can operate independently in certain scenarios and do not always have to be deployed together.

Within the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module, this lesson connects inventory, connectivity, playbooks, modules, Jinja2, roles, collections, Vault, and pre-run change verification to an enterprise-scale multi-host operating architecture.

After this lesson, you can:

1. Explain how community AWX and Automation Controller in AAP are similar and how they differ.
2. Pick the right component for **running jobs**, **distributing content**, or **reacting to events**.
3. Distinguish Job Template, Workflow Template, Collection, Execution Environment, Decision Environment, and Rulebook Activation.
4. Trace a flow from a monitoring event to a diagnostic job on staging hosts with controlled inventory and credentials.
5. Identify trust boundaries across event sources, Hub, EDA, and Controller; design least privilege, auditing, and duplicate-run defenses.
6. Isolate faults across the three layers before debugging playbook code.

> **Core principle:** Never force one component to mechanically substitute for the other two. Controller knows **what to run, where, and with which credentials**; Hub governs **which code and runtimes are used**; EDA knows **which events qualify to trigger an action**.

## 2. High-level architecture map

```mermaid
flowchart LR
    DEV["Engineering team: Git, playbooks, roles"] --> CTRL["AWX / Automation Controller"]
    DEV --> BUILD["Build / test collections and EEs"]
    BUILD --> HUB["Automation Hub: collections + EE registry"]
    HUB --> EE["Approved Execution Environment"]
    EE --> CTRL
    CTRL --> JOB["Job on execution node / EE"]
    JOB --> HOST["Managed nodes: servers, cloud, network, containers"]

    MON["Monitoring, webhooks, message bus"] --> EDA["Event-Driven Ansible: sources + rules + activations"]
    HUB --> DE["Decision Environment / EDA content"]
    DE --> EDA
    EDA -->|"run_job_template / run_workflow_template"| CTRL
    CTRL --> AUDIT["Job results, history, and audit"]
    EDA --> EDALOG["Rule audit / activation logs"]
```

This is a **logical diagram**, not a literal pod, internal service, or network topology layout. In modern AAP, components can be accessed through a **platform gateway** and unified UI. The gateway provides unified access and identity; it **does not turn** Automation Hub into Controller or turn EDA into a general playbook runner.

Example of a manual deployment without EDA:

```text
Git/project → Job Template in Controller → EE → inventory/hosts
                     ^
                     |
       Curated collections and EE image from Hub
```

Example of automated incident triage:

```text
Alert → EDA Rulebook Activation → Controller Job Template → EE → host
              |                            |
       verifies conditions          inventory, credentials,
       and decides to trigger       RBAC, job result
```

In the second flow, EDA only **evaluates and requests the launch**, while actual execution rights and host connectivity remain governed by Controller and the Execution Environment.

## 3. AWX and Automation Controller: do not treat them as identical

### 3.1. What is AWX?

**AWX** is the community open-source project providing a web UI, REST API, and task engine for Ansible. AWX serves as one of the upstream projects for Red Hat Ansible Automation Platform. It lets teams share inventories, playbooks, credentials, schedules, and job history instead of individuals running `ansible-playbook` from personal laptops.

A simple contrast:

```text
ansible-playbook on terminal:
    the user manually picks command, inventory, vars, credentials

AWX / Automation Controller:
    the organization predefines run configs as Job Templates,
    grants Launch rights, and tracks outcomes in a shared system
```

### 3.2. What is Automation Controller in AAP?

**Automation Controller** is the execution orchestration component of Red Hat Ansible Automation Platform. It provides AWX's familiar core capabilities—job templates, projects, inventories, workflows, schedules, RBAC, API, and auditing—integrated into AAP's product suite, architecture, support policies, and release lifecycle.

Never assume **any community AWX version matches a commercial Automation Controller version 1:1**. Features, APIs, installation methods, and supportability vary across releases. For production, consult docs for **your exact deployed version**.

| Aspect | AWX | Automation Controller in AAP |
| --- | --- | --- |
| Nature | Community open-source project | Component of a Red Hat-provided and supported platform under product terms |
| Primary goal | Manage, run, and monitor automation jobs | Same orchestration responsibilities at enterprise scale |
| Release cadence | AWX community development | AAP release lifecycle and support policy |
| UI / API | Web UI and REST API | Integrated UI/API within AAP architecture, potentially behind platform gateway |
| Job config | Projects, inventories, credentials, templates, runtimes | Projects, inventories, credentials, templates, execution environments |
| Hub / EDA integration | Depends on integrations and version; does not ship full AAP suite by default | Integrated pathways with corresponding AAP components |

**Do not confuse with Ansible Tower:** Tower was Red Hat's legacy product name, now replaced by Automation Controller. When reading older Tower docs, check version alignment instead of copying legacy commands/APIs blindly.

## 4. Which objects does Controller actually manage?

A standard run in Controller typically combines:

| Object | What does it hold? | Example |
| --- | --- | --- |
| **Organization / Team / RBAC** | Who can view, edit, use, or launch which objects | Ops team can launch staging templates, barred from editing prod credentials |
| **Project** | Ansible code synced from SCM/Git or configured sources | Repository with `playbooks/diagnose.yml`, roles, and tests |
| **Inventory / Inventory Source** | Hosts, groups, variables, and optional dynamic sources | Group `web_staging` holding app VMs |
| **Credentials** | Platform-managed SSH, Vault, cloud/API, registry auth... | Staging-only SSH credential |
| **Execution Environment** | Image holding Ansible, collections, Python, system deps | Approved `ee-ops@sha256:<digest>` |
| **Job Template** | Run config binding a playbook with inventory, credentials, and EE | `JT - Diagnose catalog staging` |
| **Workflow Job Template** | Graph linking multiple jobs/templates and approval nodes | Preflight → canary → deploy → health check |
| **Schedules / Notifications** | Time-based triggers or job status alerts | Daily config audit |
| **Jobs / Job Events** | Run outcomes, host/task status, history, failure details | Job ID, started/finished, successful/failed |

### A Job Template is not a playbook

A playbook is a YAML file describing plays/tasks. A Job Template stores the orchestration configuration invoking that playbook. Example:

```text
Job Template: "JT - Diagnose catalog staging"
  Project:          platform-ansible
  Playbook:         playbooks/diagnose-catalog.yml
  Inventory:        staging
  Credentials:      ssh-staging-readonly
  Execution Env:    ee-platform-verified
  Limit:            web_staging
  SCM revision:     approved commit
  Prompt variables: alert_id only
```

This is a **configuration summary**, not Controller import syntax. The named project, inventory, and credential must exist in the live system. With Controller, users granted Launch on the template can execute a standardized task without seeing private keys or editing playbooks.

Main benefits:

1. **Reusability:** the same playbook runs under well-defined conditions.
2. **Access control:** users receive only necessary permissions on templates and linked objects.
3. **Traceability:** preserves job history, trigger actor/source, and execution events.
4. **Orchestration:** jobs can launch manually, via API, on schedule, or from workflows/EDA.

### When should you use a Workflow Job Template?

When a process spans multiple steps with success/failure conditions, e.g.:

```mermaid
flowchart TD
    A["Preflight & syntax check"] --> B{"Checks passed?"}
    B -- Yes --> C["Deploy canary"]
    C --> D{"Health check passed?"}
    D -- Yes --> E["Approval / Next batch rollout"]
    D -- No --> F["Rollback / notify"]
    B -- No --> G["Stop and open ticket"]
```

A **Workflow Job Template** fits better than a single Job Template. Workflows express relationships and conditional edges across jobs; they are not continuous **event-stream listeners** like EDA.

Controller can launch jobs via schedules, Launch buttons, APIs, or built-in webhooks. Hence, **having a webhook does not automatically require EDA**. Use EDA when you need diverse event sources, rule evaluation, filtering, event correlation, or long-lived rulebook listeners.

## 5. Automation Hub: governing and distributing content

### 5.1. What problem does Hub solve?

When multiple teams write Ansible, issues emerge: teams pull inconsistent collection versions, duplicate internal roles, lack clear module review ownership, and build EE images with mismatched dependencies.

**Automation Hub** handles **discovering, publishing, storing, and distributing automation content**. Within AAP, you may use:

- **Automation Hub on Red Hat Hybrid Cloud Console:** access Red Hat-certified or validated content per applicable programs and subscriptions.
- **Private Automation Hub:** an organization-managed repository to curate, mirror, approve, permission, and distribute internal collections or vetted content; it can also host EE container images.

Exact capabilities and content catalogs depend on Hub type, version, and entitlements. **Never equate** every collection on Hub with "security-audited for my specific environment."

### 5.2. How Hub differs from Ansible Galaxy

| Criterion | Public Ansible Galaxy | Automation Hub |
| --- | --- | --- |
| Purpose | Share and discover community Ansible content | Manage/distribute content within AAP or organizational environments |
| Quality / approval | Quality varies per community project | Provides certified/validated content tiers and private hub curation flows |
| Internal release control | No built-in organizational approval workflow | Private hub supports staging/approval/publication workflows and RBAC |
| EE images | Not an organizational EE container registry | Private hub can act as a container registry for EEs |
| Playbook execution | No | **No** — Hub is not a job runner/Controller |

**Pitfall to avoid:** never embed SSH passwords, cloud tokens, sensitive inventories, or Vault passwords inside a collection for "packaging convenience." Collections should hold reusable modules, roles, plugins, and logic; inject credentials at execution time with separate access governance.

### 5.3. Controlled content release pipeline

```mermaid
flowchart TD
    A["Collection source in Git"] --> B["Review + sanity/integration tests"]
    B --> C["Package versioned collection"]
    C --> D["Upload to private Automation Hub"]
    D --> E{"Approved?"}
    E -- No --> X["Do not distribute"]
    E -- Yes --> F["Publish collection to authorized users/CI"]
    F --> G["Build EE: pin ansible-core, collections, deps"]
    G --> H["Sign/scan and push EE image to registry"]
    H --> I["Controller runs jobs using approved EE"]
```

Signing, vulnerability scanning, and approvals are **essential organizational controls**; exact automation features depend on your Hub and CI pipeline. A signed artifact in Hub does not eliminate the need for functional testing and behavioral verification.

### 5.4. Collections and Execution Environments are distinct objects

| Concept | Nature | Example |
| --- | --- | --- |
| **Collection** | Ansible package holding modules, roles, plugins, docs | `community.general`, `ansible.netcommon`, internal team collection |
| **Execution Environment (EE)** | Container image holding `ansible-core`, collections, Python/system deps | `registry.example.invalid/team/ee@sha256:...` |
| **Automation Hub** | Repository governing/distributing collections and, for private hub, optional EE image registry | Artifact source for building EEs or pulling EE images in Controller |
| **Automation Controller** | System combining EEs and projects to execute jobs | Job Template selects a compatible EE image |

To make a new module available to a job, you normally **build or select an EE** containing that collection and its dependencies, or use a supported project dependency mechanism. **Uploading a new collection to Hub does not magically inject that module into jobs running in an older EE.** Version, rebuild, and re-publish runtimes deliberately.

## 6. Event-Driven Ansible: the event evaluation engine

### 6.1. What problem does EDA solve?

Controller schedules work well for "check backups daily at 01:00." Yet many operational actions react to unexpected events:

- Monitoring alerts on service outage or HTTP 5xx spikes.
- ITSM tool updates a ticket status to approved.
- Cloud emits a configuration drift or resource change event.
- Message bus signals queue backlog or lost backend connectivity.

For these cases, **Event-Driven Ansible** continuously ingests events, evaluates conditions written in **rulebooks**, and triggers an **action**. In AAP, managing rulebook activations typically lives in the **Event-Driven Ansible controller**, which is **distinct** from Automation Controller running Job Templates.

### 6.2. Building blocks of a rulebook

| Component | Function | Example |
| --- | --- | --- |
| **Event source** | Ingests payloads from webhooks, Kafka, monitoring, queues... | `ansible.eda.webhook` or configured event stream |
| **Event** | Incoming payload carrying incident details | `severity: critical`, `environment: staging` |
| **Rule / condition** | Matches events qualifying for a response | Critical alert for `catalog` service in staging |
| **Action** | Operation invoked when a rule matches | `run_job_template` or `run_workflow_template` |
| **Rulebook** | YAML defining event sources and rule/action pairs | `rulebooks/catalog-alerts.yml` |
| **Decision Environment (DE)** | Container image for the EDA engine, sources, filters, dependencies | Approved DE containing `ansible.eda` and source plugins |
| **Rulebook Activation** | Managed instance running/listening with a rulebook | Activation in Running state |
| **Rule Audit / logs** | Trail of received events, matched rules, and triggered actions | Event alert-102 triggered diagnostic job |

**Distinguish DE and EE:** a Decision Environment runs **event evaluation via `ansible-rulebook`**; an Execution Environment runs **the job's Ansible playbook**. Both are container images, yet never assume a DE works as an EE for all jobs or vice versa.

### 6.3. Does EDA always have to call Controller?

No. The rulebook engine also supports actions such as `run_module`, `set_fact`, `post_event`, or `print_event` depending on version and deployment mode. `run_job_template`/`run_workflow_template` is chosen when **delegating playbook/workflow execution to Controller**.

A frequent pitfall: `run_playbook` works when running **`ansible-rulebook` via CLI**, yet is **not supported inside AAP's Event-Driven Ansible controller** per current documentation. In AAP EDA controller, use supported actions like `run_job_template` with authenticated Controller credentials.

## 7. End-to-end example: monitoring alert → staging diagnostic job

Suppose an ops team runs service `catalog` in staging. When monitoring emits an event with `severity: critical`, EDA launches a **read-only** Job Template in Controller. The template locks inventory to staging and group `web_staging`. Never auto-redeploy or auto-restart without verification and remediation policies.

### 7.1. Preparing Project, Inventory, and Job Template

In AWX/Automation Controller, create illustrative objects:

```text
Organization:  PlatformOps
Project:       platform-ansible
SCM:           Reviewed repo holding playbooks/diagnose-catalog.yml
Inventory:     staging
Group:         web_staging
Credential:    ssh-staging-readonly
Execution Env: ee-platform-verified
Job Template:  JT - Diagnose catalog staging
Playbook:      playbooks/diagnose-catalog.yml
Limit:         web_staging
```

Note that "read-only" in the credential name reflects **design intent**; to truly enforce read-only access, lock down the target OS account/SSH privileges. If an account holds `sudo ALL` and playbooks run arbitrary commands, the credential's name does not protect the host.

The Job Template should enable **Prompt on launch** solely for required inputs such as `alert_id` via Survey or Extra Variables. Never allow callers/events to alter `Inventory`, `Credential`, `Limit`, or `Execution Environment` beyond approved scope.

### 7.2. Non-mutating diagnostic playbook

File `playbooks/diagnose-catalog.yml`:

```yaml
---
- name: Check catalog service readiness in staging
  hosts: web_staging
  gather_facts: false
  serial: 1

  pre_tasks:
    - name: Validate incoming alert ID
      ansible.builtin.assert:
        that:
          - alert_id is defined
          - alert_id is match('^[A-Za-z0-9_-]{1,80}$')
        fail_msg: "Invalid alert_id"

  tasks:
    - name: Query HTTP readiness locally on backend
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        method: GET
        status_code: [200, 503]
        timeout: 5
      register: readiness
      changed_when: false

    - name: Log non-sensitive check result
      ansible.builtin.debug:
        msg: >-
          alert={{ alert_id }}
          host={{ inventory_hostname }}
          readiness_status={{ readiness.status }}

    - name: Fail diagnostic job if backend is not ready
      ansible.builtin.assert:
        that:
          - readiness.status == 200
        fail_msg: "Backend not Ready; further investigation required"
```

This playbook has no config edits, restarts, or `become`. It runs sequentially across `web_staging`, checks HTTP from **each target host** (since `127.0.0.1` runs on the managed node by default), and marks the job failed if readiness fails. If your lab service listens elsewhere, adjust the endpoint. In production, local readiness alone does not prove load balancer paths or user traffic work; add metrics and external checks.

### 7.3. Rulebook listening for events

File `rulebooks/catalog-alerts.yml`:

```yaml
---
- name: React to critical staging alerts
  hosts: all
  sources:
    - ansible.eda.webhook:
        host: 0.0.0.0
        port: 5000
  rules:
    - name: Diagnose catalog on critical alert
      condition: >-
        event.payload.service == "catalog" and
        event.payload.environment == "staging" and
        event.payload.severity == "critical"
      action:
        run_job_template:
          name: JT - Diagnose catalog staging
          organization: PlatformOps
          include_events: false
          job_args:
            extra_vars:
              alert_id: "{{ event.payload.alert_id }}"
```

This rulebook defines a lab **webhook source** and one rule. On match, it asks Controller to launch `JT - Diagnose catalog staging` inside organization `PlatformOps`. `include_events: false` avoids injecting the entire raw event payload into the job, passing only `alert_id`. The Job Template must allow receiving Extra Variables/Survey inputs for `alert_id`, and EDA's Controller credential must hold launch rights on that template.

**Security warning:** checking `event.payload.environment == "staging"` **is not authentication**. Untrusted senders can forge `environment`, `severity`, and `alert_id`. Before production use, authenticate event sources (e.g., auth/signatures/HMAC via event streams or protected ingress), restrict network origins, rate-limit, and enforce replay protection. Never expose an unauthenticated lab webhook on port 5000 directly to the public Internet.

### 7.4. Sample incoming event

Illustrative payload sent by monitoring:

```json
{
  "service": "catalog",
  "environment": "staging",
  "severity": "critical",
  "alert_id": "alert-102",
  "summary": "Readiness error rate exceeded threshold"
}
```

Depending on the source plugin or event stream, actual payloads may nest under `event.payload` or another key. Read plugin documentation and inspect **live received events in a lab** before finalizing conditions. If an event fails to match, Controller creates zero jobs—which may be intended rulebook filtering rather than a connectivity failure.

### 7.5. Creating a Rulebook Activation in AAP

Following AAP 2.6 organization, logical steps are:

1. Place the rulebook in an EDA **Project** (same repo or a separate governed repo).
2. Create a **Decision Environment** containing the rulebook's source/filter plugins and dependencies.
3. Configure an **Event Stream** or appropriate webhook route, authenticating senders and mapping sources for the activation when needed.
4. Provide an **Automation Controller credential** for actions launching Job Templates, scoped down to specific templates.
5. Create a **Rulebook Activation** selecting project, rulebook, decision environment, credentials, and restart policy.
6. Enable the activation, confirm **Running** state, send a test event, and verify **Rule Audit → Job ID/Job Events**.

Menu locations may vary by AAP version. With Event Streams, the platform gateway can terminate ingress and forward events to activations without exposing port 5000 of the DE directly.

### 7.6. What if the rule matched yet no job ran?

Check in order:

- Is the Activation Running? Did the Decision Environment pull cleanly and load the source plugin?
- Did the event reach the right source with expected `event.payload` structure? Did the condition actually match?
- Did EDA authenticate with Controller? Does the credential hold launch permission on that Job Template in that Organization?
- Does the template permit `alert_id` via Survey or Prompt on Launch Extra Variables?
- Are Controller's Project, Inventory, Execution Environment, and Machine Credential ready?
- Was a new Job ID created? If yes, failure happened inside Controller/EE/SSH/playbook rather than event matching.

This is the key distinction: **an accepted event does not mean an action launched; a launched job does not mean the playbook finished; a successful playbook still does not replace end-to-end system health checks**.

## 8. Distinguishing four "templates" and "environments"

Similar names make system architectures easy to muddle:

| Object | Component | Primary contents | Lifecycle |
| --- | --- | --- | --- |
| **Ansible playbook** | Source code in Project | Plays, tasks, roles, variables | Reviewed, versioned, run on demand |
| **Job Template** | Controller | Playbook + inventory + credentials + EE + options | Run manually, via API, schedule, or EDA |
| **Workflow Job Template** | Controller | DAG of jobs/workflows/approvals | Orchestrates multi-step flows when triggered |
| **Rulebook** | EDA | Sources + conditions + actions | Loaded by the rulebook engine |
| **Rulebook Activation** | EDA controller | Rulebook + decision environment + event sources + credentials | Long-lived listener in Running state |
| **Execution Environment (EE)** | Controller job runtime | `ansible-core`, `ansible-runner`, collections, Python/system deps | Container spawned per playbook execution |
| **Decision Environment (DE)** | EDA runtime | `ansible-rulebook`, sources, filters, rule engine, dependencies | Container running rulebooks/activations |
| **Collection** | Ansible content, typically from Hub | Modules, roles, plugins, docs | Versioned artifact installed into runtimes |

Note that a **Rulebook Activation** is not a **schedule**. Activations maintain persistent listeners processing event streams, whereas schedules trigger jobs at set times.

## 9. Access control and trust boundaries across components

Each component exposes different users, assets, and attack surfaces:

### 9.1. Controller: automation execution rights

Users or service accounts launching Job Templates should only access inventories, credentials, and EEs permitted by policy. Never reveal raw SSH passwords to callers; Credentials are centrally managed and **injected** at runtime by platform mechanics, never baked plaintext into playbooks or images.

Audit specifically:

- **Use** permissions on credentials, inventories, execution environments, and **Launch/Execute** on templates.
- **Prompt on launch** exposure for inventory, limit, extra vars, credentials, or SCM branches.
- Whether EDA/event variables can override sensitive values or redirect targets.
- Staging/production isolation and approval gates.

**Dangerous example:** a Job Template allows arbitrary `limit` and `ansible_become_password` via Extra Variables while EDA/API callers go unauthenticated. A forged event could push tasks onto unintended machines. Lock inventory/limit and accept only strictly validated parameters.

### 9.2. Automation Hub: content publishing rights

Permission to publish or overwrite a collection or EE image affects **every job consuming that artifact**. Verify provenance, signatures/hashes where supported, tests, and separate import/publish rights from content consumers.

Grant read/pull rights only to Controller and build pipelines as needed; deny write access to curated content for ordinary users. Pin collection versions and image digests so new uploads never silently alter running jobs.

### 9.3. EDA: event ingestion and trigger rights

Event payloads are **untrusted input** until sender authenticity is verified. A rulebook can request launching a Job Template, yet must not freely invoke every job or supply production credentials arbitrarily.

Enforce:

- Authenticated webhooks/event streams accepting only authorized monitoring sources.
- Explicit rulebook conditions allowlisting services/environments, never taking `hosts`/`limit` from unverified events.
- EDA credentials holding **only launch rights** on required templates, never system admin.
- **Deduplication**, debounce/throttle, or correlation so event floods cannot spawn hundreds of jobs.
- Real-state verification inside playbooks rather than mutating systems purely because an event claimed an outage.

### 9.4. Platform Gateway does not replace per-component RBAC

In modern AAP, the platform gateway and unified UI provide single sign-on, routing, and shared resource management. Being able to log into the gateway **does not prove** permission to publish collections, manage activations, or launch production jobs. Object-level and target-host permissions must be configured and verified independently per AAP version.

## 10. Picking components for common scenarios

| Requirement | Primary component | Supporting components | Why? |
| --- | --- | --- | --- |
| Run upgrade playbook nightly at 01:00 | **Controller** | Hub for EE/collections | Schedules and Job Templates suffice for time triggers |
| Engineers run controlled health checks | **AWX/Controller** | Hub | RBAC, inventory, and job logs give traceability |
| Share a web config role across teams | **Automation Hub** | CI + Builder + Controller | Need versioned artifact management, not job execution |
| Distribute EEs pinning Ansible and Python SDKs | **Private Automation Hub / registry** | Builder, Controller | Hub stores/distributes images; Controller consumes them |
| Receive alerts and auto-run diagnostic jobs | **EDA + Controller** | Hub for DE/EE | EDA evaluates events; Controller runs diagnostics |
| Receive event and log/forward a simple alert | **EDA** | Possibly no Controller needed | Rulebook actions like `print_event` or `post_event` may suffice |
| App rollout: staging → approval → production | **Controller Workflow Template** | Hub; EDA if event-triggered | Workflows orchestrate stages and approvals |
| Event-driven remediation with health gates & rollback | **EDA + Controller Workflow** | Hub + monitoring | Needs listeners, rules, orchestration, gates, and auditing |
| Curate community collections through approval | **Private Automation Hub** | CI / public Hub / Galaxy | Vet content before internal consumption |

Without event-driven needs, deploying EDA solely to run a nightly playbook adds unnecessary complexity. Likewise, spinning up extra Controllers does not solve versioned collection distribution. Match tools to capabilities, not product buzzwords.

## 11. Difference between Event-Driven Ansible and direct Controller webhooks

**Controller** can launch jobs from APIs/webhooks in supported scenarios. Consider three complexity tiers:

| Tier | Example | Better choice |
|---|---|---|
| Single job with fixed config | CI pipeline triggers Job Template post-merge | Controller API/webhook |
| Multi-step chain with approvals | Build → staging → verify → approval → production | Workflow Job Template |
| Multi-source event stream with rule evaluation | Critical alert + service catalog + verified event → diagnostic job | EDA Rulebook Activation → Controller |

Never cram dozens of incident-branching rules into one giant playbook driven by raw webhook parameters. Separating **event-based decision logic** from **infrastructure change execution** keeps governance and auditing clean.

## 12. Pre-integration technical checks in a lab

These commands illustrate local prep **on a host with Ansible/CLI**, requiring no production access:

```bash
# Check Ansible runtime and installed collections.
ansible --version
ansible-galaxy collection list

# Check diagnostic playbook syntax.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/diagnose-catalog.yml --syntax-check

# Verify target host group resolution.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/diagnose-catalog.yml --list-hosts
```

In `diagnose-catalog.yml`, `alert_id` is supplied by EDA at launch, so syntax-check succeeds without it. When testing manually at runtime, pass a synthetic well-formed `alert_id`; never use real alerts carrying personal data or tokens.

### Architectural test sequence

1. Verify the playbook succeeds **on staging** with scoped credentials. Inspect job outputs and connection behavior.
2. Create Project/Inventory/EE/Job Template in AWX/Controller. Launch manually before hooking up EDA.
3. Confirm required collections/EE synced from Hub or an approved registry. Cross-check module versions in the runtime.
4. Create a DE and Rulebook Activation in EDA. Send a verified sample event via the test source.
5. Check Rule Audit for rule matches, then correlate Job ID and status in Controller.
6. Send a **non-matching** `severity: info` event and confirm zero Job Templates fire.
7. Send repeated critical events in lab and confirm flood/dedup protections work.
8. Only after verifying sources, permissions, scopes, logs, and rollback should you expand to approval-gated production.

## 13. Fault isolation across components

| Symptom | Component to inspect first | Resolution hint |
|---|---|---|
| Job Template missing new playbook after commit | **Controller Project** | Check SCM sync, revision, repo permissions, and project layout |
| Job missing module from newly uploaded collection | **EE / Project / Hub** | Check actual EE for collection/deps and versions; rebuild/pull if needed |
| Cannot pull EE image | **Hub registry / Controller** | Check registry URL, image digest, credentials, and network reachability |
| User denied launching Job Template | **Controller RBAC** | Check organization, execute/launch rights, and linked object use permissions |
| Job launched yet cannot SSH to hosts | **Controller Credential / Inventory / Network** | Check SSH identity, host key, network, and target user |
| Event sent yet activation does not run | **EDA / Event Stream** | Check source connection, authentication, Running activation, and DE |
| Activation Running yet does not trigger job | **EDA Rulebook** | Check event schema, condition, rule audit, and action |
| EDA rule matched yet Controller rejects launch | **EDA → Controller RBAC/API** | Check EDA credential, organization, template name, and launch permissions |
| EDA launches job yet lacks `ansible_eda` or `alert_id` | **Controller Template** | Check Prompt on launch/Survey and `job_args.extra_vars` |
| Dozens of diagnostic jobs spawned in seconds | **Event Source / EDA** | Check event floods, retries, dedup, debounce, and job limits |
| Workflow follows wrong branch or skips approval | **Controller Workflow** | Check DAG edges, success/failure conditions, approvals, and RBAC |
| Rulebook works on CLI yet fails in EDA controller | **EDA action type / DE** | Check CLI-only `run_playbook` action, dependencies, and rulebook version |

### Fast triage flow

```text
Did the event reach EDA?
  ├─ No: check source / event stream / ingress
  └─ Yes
      └─ Did a rule match?
          ├─ No: check payload and condition
          └─ Yes
              └─ Does Controller have a Job ID?
                  ├─ No: check launch rights, template, API, extra_vars
                  └─ Yes
                      └─ Did the Job succeed?
                          ├─ No: check project, EE, inventory, SSH/API, task
                          └─ Yes: verify real health and business outcomes
```

A "job succeeded" status proves only that the playbook finished per Ansible's rules. It does not prove the root cause of an alert is resolved—for instance, load balancer 5xx rates may still be rising. Attach independent verification and owner alerts.

## 14. Designing reliable operations

### 14.1. Sources of truth and versioning

Playbooks/roles/rulebooks belong in reviewed Git repositories. Collections and EE/DE images require clear provenance and controlled versions/digests. Never let a newly uploaded Hub collection silently mutate running jobs without going through EE release control.

### 14.2. Least privilege

Enforce least privilege across **three layers**:

- **Controller users/service identities:** launch only required templates against approved inventories/credentials.
- **Hub users/pipelines:** publish/approve collections or EEs only inside owned namespaces/repos, separating read from publish rights.
- **EDA identities:** ingest only valid event sources and launch only process-approved templates; never default to admin.

On managed nodes, SSH/cloud/API credentials still need real target-side restrictions; Controller RBAC does not replace `sudoers`, IAM, or Kubernetes RBAC.

### 14.3. Auditing and sensitive data

Correlate **event ID → rulebook/activation → Job Template → Job ID → commit/image digest → host result**. Event payloads, job stdout, and inventory data can carry hostnames, tokens, or sensitive config details; restrict log visibility and apply `no_log: true` where required.

Never dump full raw event payloads to production stdout for debugging. In the example, only `alert_id` is forwarded while `limit` remains locked.

### 14.4. Loop prevention and limiting blast radius

A persistent outage can fire hundreds of alerts. If every event triggers a mutating remediation playbook without guardrails, you risk a **remediation loop** or worsening the outage.

Production designs require:

- Deduplication by alert ID/host/service, time windows, or action locks per engine capabilities.
- Real-state checks inside playbooks before mutating anything; idempotent tasks.
- Bounded `serial`, concurrency, inventory/limit, and short credential TTLs.
- Approvals for destructive/risky actions; halting auto-remediation above failure thresholds.
- Monitoring activation restarts, event rates, and job success/failure ratios.

## 15. Practice exercises

### Exercise 1 — Pick the right component

Given requirements: (a) view past job history, (b) publish a reviewed collection, (c) listen to alert webhooks, (d) run a playbook at 02:00, (e) build and store an EE image in a registry, (f) orchestrate multi-step approval/rollback. Choose AWX/Controller, Automation Hub, or EDA as the primary component for each and explain why.

### Exercise 2 — Distinguish AWX from Controller in AAP

Create a table listing at least three shared traits (UI, REST API, inventories/Job Templates) and three points needing separate verification (release lifecycle, product support, gateway/Hub/EDA integration). Do not treat every AWX and AAP version as identical.

### Exercise 3 — Create a read-only staging Job Template

In an AWX/Controller lab, create an inventory with `web_staging`, a Git project holding `diagnose-catalog.yml`, a scoped SSH credential, and an EE with needed collections. Build `JT - Diagnose catalog staging` with a locked limit, launch manually with `alert_id=alert-102`, and verify logs leak no secrets.

### Exercise 4 — Send events into EDA

In a lab with a matching rulebook and DE, send a `critical` event for `catalog/staging` and confirm Controller creates a Job ID. Send `info` or `production` events and ensure the staging template does not fire. Analyze what must be added if the event source lacks HMAC/token auth.

### Exercise 5 — Troubleshoot an uploaded collection missing at runtime

Suppose private Automation Hub has a new collection, yet a job fails with `couldn't resolve module/action`. Inspect the Job Template's EE image, collection version, and dependencies. Outline the workflow to rebuild the EE, push the approved image, and update the Job Template.

### Exercise 6 — Safe incident-response architecture

Design the chain `monitoring → EDA → Controller Workflow → staging diagnosis → approval → production remediation`. Mark where event authentication, RBAC, inventory limits, Vault/secret injection, readiness checks, deduplication, and auditing belong.

### Self-assessment questions

1. Does Automation Hub directly orchestrate playbooks on managed servers like Controller does?
2. Why is a Job Template distinct from a Collection or a Rulebook?
3. Why does EDA need a Decision Environment while Controller uses an Execution Environment?
4. How do `run_job_template` and `run_playbook` differ in supported environments?
5. Is an event carrying `environment: staging` sufficient proof that the sender is authorized to trigger a job?
6. If an event matches yet the Job Template misses `alert_id`, what settings must be checked?
7. Does pushing a collection to private Hub automatically make it available inside a job's existing EE?
8. Why does a multi-step workflow not necessarily require EDA?
9. Does the platform gateway merge all three components into one identical duty?
10. Why must Rule Audit be correlated with Job IDs and post-job health checks?

## 16. Conclusion and quick selection rules

When building an organizational Ansible platform, start from **the nature of the requirement**:

- Need to **launch, access-control, orchestrate, schedule, and audit playbook runs**? Choose **AWX / Automation Controller**.
- Need to **store, curate, and distribute collections or EE images**? Choose **Automation Hub**, especially private hub for internal content.
- Need to **listen to events, evaluate conditions, and decide actions**? Choose **Event-Driven Ansible** with rulebooks, decision environments, and activations.

In a multi-component architecture, Hub distributes vetted content and runtimes; EDA evaluates events and asks Controller to run jobs; Controller binds inventories, credentials, and EEs to execute playbooks on target hosts and logs outcomes. Keeping responsibilities distinct simplifies maintenance, security, and auditing while keeping infrastructure configuration automation consistent.

### References

- [Red Hat AAP 2.6 — Ansible components](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/discover-ansible_components)
- [Red Hat — Automation Controller overview](https://www.redhat.com/en/technologies/management/ansible/automation-controller)
- [AWX Community Documentation](https://docs.ansible.com/projects/awx/en/latest/)
- [AWX upstream repository](https://github.com/ansible/awx)
- [Red Hat AAP 2.6 — Create Job Templates](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/develop-proc_controller_create_job_template)
- [Red Hat AAP 2.6 — Launch Job Templates](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/develop-proc_controller_launch_job_template)
- [Red Hat AAP 2.6 — Automation Hub namespaces and collection approval](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_working_with_namespaces)
- [Red Hat AAP 2.6 — Execution and Decision Environments](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/get_started-con_gs_execution_env)
- [Red Hat AAP 2.6 — Event-Driven Ansible overview](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_eda_user_guide_overview)
- [Red Hat AAP 2.6 — Rulebook Activations](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_eda_rulebook_activations)
- [Ansible Rulebook Documentation — Actions, including `run_job_template`](https://docs.ansible.com/projects/rulebook/en/latest/actions.html)
- [Ansible Rulebook Documentation — Variables and passing event data](https://docs.ansible.com/projects/rulebook/en/v1.2.0/variables.html)
