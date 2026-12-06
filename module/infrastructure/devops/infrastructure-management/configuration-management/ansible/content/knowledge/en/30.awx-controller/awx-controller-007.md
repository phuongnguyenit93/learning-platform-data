# Building Workflows with Success, Failure, and Approval Branches

An Ansible playbook can configure a server properly, yet when deploying across multiple environments, operators also have to decide **which step runs next on success**, **which step stops on failure**, and **who is authorized to approve production changes**. Burying those decisions in ad-hoc shell scripts makes them hard to observe, hard to restrict, and hard to trace.

In **AWX** and **Ansible Automation Controller**, a **Workflow Job Template** lets you wire multiple Job Templates and approval nodes into an execution graph. Transitions between nodes represent conditions such as **On Success**, **On Failure**, or **Always**. This enables teams to build pipelines from inventory checks, playbook execution, and result verification to change approvals and incident response.

This lesson belongs to the **AWX and Controller** chapter in the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module. Knowledge of inventory, SSH/WinRM connections, roles, collections, Vault, Jinja2 variables, and pre-change checks all feed into designing consistent infrastructure automation workflows.

After this lesson, you will be able to:

1. Distinguish **Workflow Job Template**, **Job Template**, **workflow node**, and **approval node**.
2. Design a flow **staging → verify → approval → production canary → post-check → rollout**.
3. Use **success, failure, and always** branches accurately without accidentally masking failures.
4. Govern **approvers, credentials, inventories, Execution Environments, revisions, and host scope**.
5. Test success cases, task failures, denied approvals, and timeouts; track evidence for rollback.

> **Version note:** Button names, action labels, and Workflow Visualizer layouts may differ across AWX/Automation Controller versions. The concepts and flows in this lesson are design-oriented; when working on a live system, cross-check the UI and capabilities of your deployed version.

## 1. What is a Workflow Job Template?

A **Job Template (JT)** defines how to run one specific Ansible task—such as which playbook in a project, which inventory, which Execution Environment, credentials, and execution limits. Launching a JT causes Controller to create a **job** recording that run's outcome.

A **Workflow Job Template (WJT)** defines **relationships and execution conditions across multiple nodes**. A node can reference a Job Template, another workflow, or an approval step, depending on platform and version capabilities. Launching a WJT causes Controller to create a **workflow job** tracking child jobs and branch transitions.

| Component | Role | Example |
| --- | --- | --- |
| **Project** | Holds playbooks and Git source | Ansible config repo |
| **Inventory** | Selects hosts and groups | staging, production |
| **Credential** | Grants SSH, become, Vault, or API access | staging machine credential |
| **Execution Environment** | Image with ansible-core, collections, SDKs | Tested EE |
| **Job Template** | Defines one specific task | preflight, deploy, verify |
| **Workflow Job Template** | Chains steps into a pipeline | Application release |
| **Workflow node** | One link in the graph | Deploy Canary job |
| **Approval node** | Waits for an authorized person's decision | Production approval |
| **Workflow job** | A single execution of a workflow | release run 1042 |

Workflows are typically represented as a **directed acyclic graph (DAG)**. A node does not merely have a "next step"; it can fan out into multiple branches, and branches can run in parallel when designed to do so.

### Why not use one giant Job Template?

A single playbook with many plays can still deploy in stages. However, when you need boundaries for **access control**, **environments**, **approvers**, **retries**, and **per-step traceability**, a workflow is usually a better fit:

- Staging JTs use staging inventory/credentials; production JTs use production inventory/credentials.
- If staging verification fails, the workflow never reaches production approval.
- Approvers can inspect results before authorizing production jobs to run.
- Each node's outcome is displayed and stored separately, speeding up root-cause identification.
- A failure branch can run a notification or evidence-gathering job without touching target hosts.

Workflows **do not substitute** for playbook quality: tasks still need idempotency, validated variables, protected secrets, and real post-checks.

## 2. Three transition types: Success, Failure, Always

This is the most important concept when designing graphs.

| Relationship type | When can the branch trigger? | Use cases |
| --- | --- | --- |
| **On Success** | Source node finishes with successful status | Run verify after deploy, open approval after staging passes |
| **On Failure** | Source node fails | Log errors, notify, transition to triage |
| **Always** | Source node finishes under always-run rules, regardless of success/failure per workflow mechanics | Gather metadata or send completion notice for the source node |

Think of links as **conditions on the source node's outcome**, not arbitrary expressions over variables. Playbook tasks using **failed_when**, **assert**, **ignore_errors**, or **rescue** affect final job status. If a playbook handles an error and exits successful, the workflow's **On Failure** edge will **not** trigger even though a task failed internally.

### Small example

~~~mermaid
flowchart TD
    A[Preflight production] -->|On Success| B[Deploy canary]
    A -->|On Failure| C[Record and alert failure]
    B -->|On Success| D[Verify canary]
    B -->|On Failure| C
    D -->|On Success| E[Continue rollout]
    D -->|On Failure| C
~~~

The **Preflight** step must genuinely fail when safety conditions are unmet. Putting **ignore_errors: true** on a mandatory check so the job succeeds can let the workflow march straight into an unwanted deployment.

### An Always branch does not mean "finally after the entire workflow"

For example, suppose **Deploy Canary** links both **On Success → Verify Canary** and **Always → Notify**: once Deploy Canary finishes, both branches become eligible to start **without waiting on each other**. A notification triggered on that Always branch only tells you **Deploy Canary finished**, not that **Verify Canary completed**.

If you want to report **the final result of the whole workflow**, use platform-supported workflow-level notifications or an explicit status-aggregation node; never treat an Always edge off an early node as a *finally* block across all steps.

## 3. Approval nodes: a real control gate

An **Approval node** pauses the workflow to wait for an authorized decision within a configured timeout. Distinguish these states:

- **Approved:** the approval node is accepted; flow proceeds along the appropriate success branch.
- **Denied:** the proposal is rejected; it must never transition to production.
- **Timed out / expired:** no decision arrived before the deadline; treat as **unapproved** and keep deployment blocked.
- **Canceled:** the workflow or step was canceled; never treat as implicit approval.

Denied/expired states must be wired per your Controller version's actual transition mechanics. At the design level, **deny, timeout, and cancel must all block production execution**.

### Approval differs from automated verification

An Approval node answers **"does an authorized owner accept this change?"**; it does not replace automated checks such as:

- Correct inventory, host scope, and effective variable values.
- Reviewed configuration release/commit.
- Successful staging deployment and post-check.
- Complete rollback plan and production safety guardrails.
- Production runners holding the right credentials and Execution Environment.

Conversely, even when every preflight and test passes, a system may still require human approval due to business risk or change-window schedules.

### Expiration and approvers

Production gates should enforce a **timeout** or validity window aligned with change policy. If a workflow waits too long, inventory, releases, or infrastructure state can drift; therefore **production preflight must re-run after approval**, right before apply.

Approval privileges should belong specifically to the team accountable for production, separate from those who edit playbooks or launch arbitrary Job Templates.

## 4. End-to-end scenario: releasing an app via AWX

Suppose application **example-app** runs in **staging** and **production**. Production has a small **canary** group and a **regular** remaining group. Every release passes through:

1. **Preflight Staging:** check variables, hosts, dependencies.
2. **Deploy Staging:** apply new configuration.
3. **Verify Staging:** confirm service and endpoint return the right release.
4. **Approval Production:** authorized owner approves after reviewing staging evidence.
5. **Preflight Production:** re-verify inventory, variables, revision, and host limits.
6. **Deploy Canary:** update small group.
7. **Verify Canary:** check application health on canary hosts.
8. **Deploy Remaining:** roll out remaining hosts if canary passes.
9. **Verify Production:** confirm entire production group and record trace evidence.
10. **Failure Handling:** log outcome, alert, or investigate; **never auto-rollback merely because a job failed**.

~~~mermaid
flowchart TD
    A[Preflight staging] -->|Success| B[Deploy staging]
    A -->|Failure| F[Failure report]
    B -->|Success| C[Verify staging]
    B -->|Failure| F
    C -->|Success| D{Approval production}
    C -->|Failure| F
    D -->|Approved / Success| E[Preflight production]
    D -->|Denied / Timeout| F
    E -->|Success| G[Deploy canary]
    E -->|Failure| F
    G -->|Success| H[Verify canary]
    G -->|Failure| F
    H -->|Success| I[Deploy remaining]
    H -->|Failure| F
    I -->|Success| J[Verify production]
    I -->|Failure| F
    J -->|Failure| F
    J -->|Success| K[Record success]
~~~

This is a **logical design**, not a promise that every node state and convergence behavior in every Controller version behaves identically to the diagram. When building in the UI, confirm edges match exact types and verify how **Denied/Timed Out** transitions work in your version.

**Safety boundary:** only **Success** from Verify Canary leads to Deploy Remaining; failure paths go strictly to reporting/triage and never connect onward to production rollout.

## 5. Preparing Job Templates before drawing the workflow

Never draw a workflow before defining **the input and output contract of every Job Template**. Use a design table:

| JT | Inventory | Playbook | Credential | PASS criteria |
| --- | --- | --- | --- | --- |
| **JT-Preflight-Staging** | staging | preflight.yml | staging read access | Variables/schema/scope valid |
| **JT-Deploy-Staging** | staging | deploy.yml | staging write access | Deployment tasks complete |
| **JT-Verify-Staging** | staging | verify.yml | staging read access | Health, release, and config pass |
| **JT-Preflight-Prod** | production | preflight.yml | production read access | Inventory/revision/variables right |
| **JT-Deploy-Canary** | production | deploy.yml | production write access | Only canary hosts modified |
| **JT-Verify-Canary** | production | verify.yml | production read access | Canary healthy, right release |
| **JT-Deploy-Remaining** | production | deploy.yml | production write access | Only remaining group modified |
| **JT-Verify-Prod** | production | verify.yml | production read access | All scoped hosts PASS |
| **JT-Failure-Report** | control/reporting scope | report_failure.yml | minimal reporting rights | Failure evidence logged |
| **JT-Record-Success** | control/reporting scope | report_success.yml | minimal reporting rights | Manifest stored post-verify |

JT names are illustrative; create matching objects in AWX. Playbooks like **report_failure.yml** illustrate internal reporting hooks; you do not need a dedicated JT if built-in notifications/monitoring suffice.

### What should each JT configure?

Verify at minimum:

- **Project:** controlled repository or SCM project.
- **Playbook:** actual relative path in the project.
- **Inventory:** right environment; avoid making wrong selections easy at launch.
- **Execution Environment:** pinned, tested image with needed ansible-core/collections/SDKs.
- **Credentials:** host, Vault, cloud, or service credentials scoped to the task.
- **Instance group / runner:** has needed reachability while restricting network and privileges.
- **Limit / Tags / Variables:** fixed or strictly validated if prompted at launch.
- **Job slicing / concurrency:** prevent unintended parallel edits to many hosts or overlapping deployments.

For **JT-Deploy-Canary**, fix **limit** to the canary group and confirm that group exists in inventory. For **JT-Deploy-Remaining**, fix it to the remaining group. If enabling **Prompt on Launch** for Limit or Inventory, enforce strict input validation, as an unintended pick could break workflow scope boundaries.

## 6. Preflight playbooks must genuinely block bad configs

A reliable preflight requires **`assert` tasks** that return FAILED when mandatory conditions fail. Example **preflight.yml** comparing an inventory environment variable against an independently supplied deployment target:

~~~yaml
---
- name: Verify pre-deployment conditions
  hosts: app
  gather_facts: false

  tasks:
    - name: Validate environment and schema
      ansible.builtin.assert:
        that:
          - deploy_environment is defined
          - expected_environment is defined
          - deploy_environment == expected_environment
          - app_port is defined
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_tls_enabled is boolean
        fail_msg: >-
          Inventory or variables for {{ inventory_hostname }}
          do not satisfy environment requirements.

    - name: Confirm release ID is present
      ansible.builtin.assert:
        that:
          - requested_release is defined
          - requested_release is string
          - requested_release | length > 0
        fail_msg: Valid release ID not provided.
~~~

In this example:

- **deploy_environment** identifies the environment from the reviewed inventory.
- **expected_environment** is supplied separately by the launch/workflow source, e.g., **staging** or **production**.
- **requested_release** is the approved release version/digest, never derived from a health check response.

Never set `expected_environment` from `deploy_environment` itself; otherwise a misselected inventory would still PASS. In production, add checks for host lists, allowlists, secret sources, required privileges, and critical Jinja2/role variables right before making changes.

**Scope caveat:** a standalone preflight JT may not see **`vars_files`, role vars, `include_vars`, or `set_fact`** produced only inside the deploy JT. For critical values, place assertions inside the deployment playbook/role right after loading variable sources and before changing tasks, or ensure both JTs share the exact same variable contract and data sources.

## 7. Post-checks must inspect real state, not just recap

**JT-Deploy** returning Success only means Ansible tasks finished as written in the playbook. It **does not prove** the application is ready, running the right release, or properly configured. Therefore, wire **Deploy → On Success → Verify**.

Assume **example-app** runs via systemd and exposes an HTTP **/ready** endpoint returning JSON:

~~~json
{
  "status": "ok",
  "version": "1.8.3"
}
~~~

Example **verify.yml**:

~~~yaml
---
- name: Verify application after deployment
  hosts: app
  gather_facts: false
  become: true

  tasks:
    - name: Read service status
      ansible.builtin.service_facts:

    - name: Service must be running
      ansible.builtin.assert:
        that:
          - "'example-app.service' in ansible_facts.services"
          - "ansible_facts.services['example-app.service'].state == 'running'"
        fail_msg: example-app.service is not running.

    - name: Wait for readiness endpoint to respond
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: ready_result
      until: ready_result.status | default(0) == 200
      retries: 10
      delay: 3
      changed_when: false

    - name: Verify readiness payload and version
      ansible.builtin.assert:
        that:
          - ready_result.json is defined
          - ready_result.json.status | default('') == 'ok'
          - ready_result.json.version | default('') == requested_release
        fail_msg: Application is unhealthy or running wrong release.
~~~

These assertions apply only when the service exposes the assumed endpoint and JSON structure. If an app lacks a version endpoint, observe another source such as package version or artifact/image digest.

**Expected outcome:** if the service is stopped, endpoint unreachable, JSON malformed, or version mismatched, JT Verify must FAIL. Consequently, the workflow **does not fire On Success** toward the next rollout stage.

For detailed config verification, you can add **ansible.builtin.stat** to capture the rendered file's SHA-256 checksum and compare against a host baseline. A playbook's Git commit **does not equal** the host's config checksum: Jinja2 templates render differently depending on `group_vars`, `host_vars`, Vault, and facts.

**Safety tip:** a shared endpoint behind a load balancer might return 200 from an untouched host. When verifying canary, query the exact modified host directly, and add end-to-end user-path smoke tests as needed.

## 8. Building a Workflow Job Template in the UI

Conceptual UI sequence (exact menu labels vary across versions):

1. **Prepare resources:** ensure Projects, Inventories, Credentials, Execution Environments, and individual Job Templates exist and were tested standalone in a non-sensitive environment.
2. **Create workflow:** open **Templates**, create a **Workflow Job Template**, name it e.g. **WF-App-Release**, and configure allowed settings (organization, survey, notifications, options).
3. **Open Workflow Visualizer:** add root node **JT-Preflight-Staging**. Confirm it is the **root node** starting the workflow.
4. **Add success chain:** from Preflight Staging add **JT-Deploy-Staging** via **On Success**, then **JT-Verify-Staging** via **On Success**.
5. **Add approval:** connect **Verify Staging — On Success → Approval Production**. Configure description, authorized approver users/teams, and timeout per Controller version.
6. **Connect production stages:** from the approved branch connect **JT-Preflight-Prod**, then **JT-Deploy-Canary**, **JT-Verify-Canary**, **JT-Deploy-Remaining**, **JT-Verify-Prod**, and finally **JT-Record-Success**; these operational links are **On Success**.
7. **Add failure branches:** from critical nodes, wire **On Failure** to notification/triage or approved handling. For approval nodes, verify denied/expired branch behavior in your exact version.
8. **Save graph and review:** inspect every edge, JT, inventory, credential, limit, and launch permissions before running the workflow.

Not every system supports identical node types, relationships, or permissions. If an option does not appear in the UI, **never assume naming a node creates that behavior**; verify actual capabilities on your running AWX/Controller version.

### Naming conventions

Node names should clearly express impact and scope:

| Clear name | Ambiguous name |
| --- | --- |
| **Prod / Preflight / Read-only** | Check |
| **Prod / Canary / Apply** | Run Playbook |
| **Prod / Canary / Verify** | Test |
| **Prod / Approval / Owner** | Continue |
| **Failure / Triage / No auto-rollback** | Fix |
| **Prod / Remaining / Apply** | Deploy All |

Node names are not a security control, yet they help approvers quickly see whether a node will **read**, **write**, **delete**, or **approve**.

## 9. Designing failure branches without swallowing FAILED outcomes

A common mistake is wiring **JT-Notify-Failure** onto an On Failure edge, seeing the notification job turn green, and **assuming the workflow recovered**. In reality, a sent alert **does not mean** infrastructure is healthy again.

Distinguish three categories of action:

| Category | Purpose | Does it make production safer on its own? |
| --- | --- | --- |
| **Notification** | Send alert and job link | No |
| **Diagnostics / evidence collection** | Record error, inspect host, save redacted logs | Adds context, yet does not fix state |
| **Rollback / remediation** | Restore config/version per procedure | Can repair state, yet also carries new risk |

An On Failure branch should at minimum:

- Identify **which node** failed and **which hosts** were affected.
- Record **workflow job ID, job ID, commit SHA, inventory, release, and verification result**.
- Never print Vault passwords, SSH keys, or sensitive data to output.
- Alert accountable owners and **halt subsequent production steps**.
- Define explicitly whether rollback requires approval or uses a pre-tested automated rollback mechanism.

### Why not auto-rollback every failure?

A verification check can fail due to a transient network blip, or because a database migration already altered schemas. **Pushing old code back** may be incompatible with the new schema. Additionally, a rollback job itself could fail to reach hosts if firewall/SSH rules changed.

If implementing automated rollback, require **explicit triggers, tight scope, retry caps, a known-good prior state, and post-rollback verification**. Never wire rollback blindly from every Failure edge just to make the graph look "fault-tolerant."

### How to read overall workflow status

Final workflow and child node statuses depend on **graph shape, edge types, and convergence rules**. A green failure-notification node does not mean the deployment succeeded; conversely, do not ignore a failed node just because another branch turned green.

During audits, **always inspect every node along the main deployment path and all acceptance criteria**, rather than trusting a single workflow icon. Test your exact AWX/Controller version to observe its final aggregate status behavior.

## 10. Parallel branches, convergence, and Always: ordering traps

AWX/Controller graphs are not limited to straight lines. Parallel branches speed up independent checks, yet introduce pitfalls when convergence is misunderstood.

### Parallel verification example

~~~mermaid
flowchart TD
    A[Deploy staging] -->|Success| B[Verify HTTP]
    A -->|Success| C[Verify database integration]
    B --> D{Convergence}
    C --> D
    D --> E[Approval production]
~~~

Mandatory question: **does E trigger only when BOTH B and C succeed, or as soon as either finishes?** Different versions/node options provide **All** vs **Any** convergence. For production gates, the conservative rule is **proceed only when all required checks finish and PASS**.

Whenever a node receives multiple incoming edges, verify its **convergence setting** and test workflow behavior in a lab. Never assume converging arrows on a diagram automatically wait for all parents.

### "Always" from multiple parents does not create a synchronization barrier

A node receiving Always links can fire under graph dependency rules without guaranteeing "all prior branches completed." When you need to **finalize** based on overall workflow outcome, consider:

- Using **workflow-level notifications** for supported terminal workflow states.
- Using an aggregator node with explicit convergence that **independently verifies** all mandatory steps' outcomes.
- Querying child job outcomes via authorized API/monitoring if exact aggregated reporting is needed.
- Avoiding merging outputs from parallel jobs without clear conflict-resolution rules.

**Recommendation for beginners:** for production deployment paths, favor a clear linear verification chain. Introduce parallelism only when genuinely needed and after testing convergence behavior.

## 11. Passing variables, surveys, and artifacts between nodes

Workflows must know **which release** is being deployed. Data comes from several places:

- Variables from inventory / `group_vars` / `host_vars`.
- Job Template extra vars.
- Variables passed at workflow launch via **surveys** or allowed launch parameters.
- Data emitted by an earlier job for downstream nodes, within AWX/Controller's supported mechanics.

A common way to pass **non-sensitive metadata** from a playbook is **`ansible.builtin.set_stats`**, which workflows can carry as job artifacts:

~~~yaml
- name: Publish release metadata
  ansible.builtin.set_stats:
    data:
      verified_release: "{{ requested_release }}"
      verified_environment: "{{ deploy_environment }}"
    per_host: false
    aggregate: false
~~~

Values from **set_stats** can be picked up by Controller as **artifacts** and forwarded down workflow branches depending on version capabilities. However, **never assume arbitrary variables or `register` outputs automatically flow to other Job Templates**. Test how your Controller version merges workflow extra vars, artifacts, surveys, and colliding keys.

### Variable sourcing rules

| Variable type | Recommended source | Example |
| --- | --- | --- |
| Target environment | Approved workflow/JT configuration | production |
| Host scope | Fixed or strictly controlled Inventory and Limit | app_canary |
| Release ID | Approved artifact/build metadata | 1.8.3 |
| Config revision | Pinned Project SCM revision or manifest | Git SHA |
| Test result metadata | `set_stats` or reporting system | verified_release |
| Passwords / tokens | Credential manager / Vault | Never place in surveys or `set_stats` |

`requested_release` can be passed via survey, yet callers should not be allowed to type arbitrary unreleased versions. Cross-check it against approved artifacts/commits.

**Never use `set_stats` to share secrets.** Artifacts can appear in job metadata, APIs, logs, or downstream nodes. Sensitive credentials must be scoped and injected per Job Template and environment.

### Overridden variables can defeat a check gate

Suppose the production inventory sets `deploy_environment: production`, yet a user can override `deploy_environment` via a survey. Review **variable precedence**, restrict survey-exposed variables, and establish an independent source of expectation. If both `expected_environment` and `deploy_environment` come from the same unverified caller, a simple assertion can falsely PASS.

## 12. Permissions: who can create, launch, approve, and view results?

AWX/Controller lets you manage users, teams, organizations, and permissions across inventories, credentials, Job Templates, and workflows. Exact RBAC configuration depends on version and organizational structure, while the guiding principle remains **least privilege**.

| Operational role | Required permissions | Should not receive by default |
| --- | --- | --- |
| Developer | View/test playbooks and lab workflows, open PRs | Manage production credentials |
| Release operator | Launch authorized workflows, monitor progress | Edit arbitrary Projects or secrets |
| Production approver | Approve per policy | Arbitrarily edit playbooks or grant themselves credentials |
| Platform admin | Audited controller/EE/credential administration | Use admin for routine daily deployments |
| Auditor | View appropriate metadata, results, history | Decrypt Vault or read SSH keys |

**An approval node does not protect a production JT that anyone can launch directly.** Audit launch permissions on **JT-Deploy-Canary**, **JT-Deploy-Remaining**, workflow edit rights, credentials, and inventories. If an operator can bypass Approval by running the production JT directly, the workflow is no longer a mandatory gate.

Effective safeguards:

- Restrict workflow editing to process administrators.
- Configure authorized approver groups matching production accountability.
- Separate staging and production credentials; never reuse overly broad accounts.
- Constrain host groups and prompts (Inventory, Credentials, Limit, Job Tags, Variables).
- Maintain audit trails of who launched, who approved/denied, when, and for which revision.
- Enforce code review on Project SCM, roles, playbooks, and Execution Environments.
- Never assume Controller permissions replace target-side IAM/SSH/sudo/RBAC; govern both layers.

### Approvals should never become rubber stamps

Information presented before approving should include:

- PR/change request and business objective.
- **Project SCM commit** or release manifest locked against changes during approval.
- Inventory, expected host list, canary/remaining groups.
- Staging and preflight results, plus safe check/diff plans.
- Credential/Execution Environment IDs/sources (no secrets displayed).
- Rollback plan and on-call responder.

If that evidence has gone stale, re-run drift-sensitive checks after approval before applying changes.

## 13. Notifications, workflow visibility, and evidence retention

A workflow is useful only when operators can find **which node is running**, **which node failed**, **why**, and **which jobs actually touched hosts**.

In the AWX/Controller UI, inspect:

- **Workflow job status:** high-level run state.
- **Graph / Visualizer runtime:** which nodes succeeded, failed, were canceled, skipped, or await approval.
- **Child job details:** redacted stdout, tasks/modules, hosts, changed/failed/unreachable.
- **Job events:** exact failures, affected hosts, timestamps.
- **Approval event:** decision maker, timestamp, and outcome.
- **Notifications:** alerts emitted on configured workflow/job completion states.

### Minimum rollout record

| Field | Value to capture |
| --- | --- |
| Workflow job ID | Run identifier |
| Project revision | Commit used by critical nodes |
| Inventory / revision | Host list and variable sources |
| Execution Environment | Tested image/version or digest |
| Requested release | Approved version or artifact digest |
| Approval | Approver, status, timestamp |
| Host scope | Canary and remaining |
| Post-check | Health, version, config checksum |
| Failure handling | Failed node, triage/rollback status |
| Final decision | Passed / failed / canceled / manual intervention |

Never store **Vault passwords**, SSH keys, tokens, or secret-bearing config outputs in manifests or notifications. Configure retention and access controls on artifacts and job history per organizational policy.

### Notifications do not replace monitoring

A **JT-Notify-Failure** node might not run if the Controller or notification channel fails. For critical environments, add out-of-band monitoring for controller/runner health, stalled workflows, and overdue approvals. Never equate "no failure alert arrived" with "deployment succeeded."

## 14. Testing graphs in a lab before production

Never test workflow failure paths for the first time in production. Build a lab workflow using **mock Job Templates** that touch zero real infrastructure to verify graph transitions.

### 14.1. Mock success node

A harmless assertion-only playbook:

~~~yaml
---
- name: Simulate a successful node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Confirm lab mode is active
      ansible.builtin.assert:
        that:
          - lab_mode | default(false) | bool
        fail_msg: Run test workflow only when lab_mode=true.
~~~

### 14.2. Mock failure node

~~~yaml
---
- name: Simulate a controlled failing node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Intentionally fail
      ansible.builtin.fail:
        msg: SIMULATED_FAILURE_ONLY
~~~

This is strictly test code; never wire this JT into production deployment workflows.

### 14.3. Test matrix

| Scenario | Expected result | What to verify in the UI |
| --- | --- | --- |
| Preflight PASS | Lab deploy triggers | Only Success branch runs |
| Preflight FAIL | Lab deploy does not trigger | Failure branch runs, rollout stops |
| Deploy PASS, Verify FAIL | Does not proceed | Verify FAILED and failure report runs |
| Approval APPROVED | Protected step becomes eligible | Approver trail recorded |
| Approval DENIED | Production does not run | Denied branch handles per policy |
| Approval TIMEOUT | Does not auto-approve | Pending/expired state handled properly |
| Always link from one node | May run once source node finishes | Do not confuse with waiting for whole workflow |
| Two parents | Convergence behaves as All/Any per design | Critical step does not open early |
| Failure handler PASS | Do not assume rollout PASSED | Aggregate and child statuses cross-checked |
| Canceled workflow | No unexpected apply jobs continue | Cancel mechanics and in-flight jobs checked |

**Only once branches behave as expected** should you promote the design to impactful environments. Testing a lab graph also surfaces AWX/Controller version quirks around approvals, convergence, and final status.

## 15. Common design mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Wiring Deploy Remaining directly from Deploy Canary Success | Rolls out before canary is verified | Route through Verify Canary Success |
| Wiring production from an Always branch | Runs even if staging/preflight failed | Require Success from mandatory gates |
| Placing Approval after Deploy Production | Approval no longer blocks changes | Place before any production write job |
| Leaving approver permissions unconfigured | Unauthorized users could approve | Audit RBAC, policies, and decision logs |
| Allowing direct launch of production JTs | Bypasses workflow approval | Restrict launch permissions at JT and workflow levels |
| Treating Failure handler Success as deployment Success | Masks failure of primary node | Separate alert job status from infrastructure state |
| Leaving project revision unpinned | Nodes run mismatched source commits | Pin and verify SCM revisions/releases |
| Leaving Limit unlocked on canary JT | Can affect all of production | Lock host scope and verify `--list-hosts` |
| Letting survey accept arbitrary extra vars | Overrides critical variables/policies | Narrow surveys and validate at preflight |
| Sharing staging/prod credentials | Breaks environment isolation | Separate credentials, inventories, and runners |
| Using parallel branches without checking convergence | Approval may open prematurely | Choose All/Any intentionally and test in lab |
| Long-waiting approval followed by stale preflight | Inventory/secrets drifted | Re-run production preflight after approval |
| Unlimited retries or `ignore_errors` on gates | Hides errors or stalls rollout | Keep FAIL loud and bound retries |
| Secrets printed in job stdout | Data leak via Controller | `no_log`, Vault, and restricted job-event read access |
| Auto-rolling back every failure | Can corrupt data/stateful services | Design conditional rollback with post-checks |
| Checking only final node color | Misses failed child jobs/hosts | Inspect full graph and verification evidence |

## 16. Practice exercises

**Exercise 1 — Reading branches.** A Workflow has **Preflight — Success → Deploy**, **Preflight — Failure → Notify**, and **Preflight — Always → Audit**. If Preflight FAILS, which nodes may run and which must not? Why does Audit not prove the entire workflow finished?

**Exercise 2 — Release design.** Sketch a Workflow with Deploy Staging, Verify Staging, Approval, Preflight Prod, Deploy Canary, Verify Canary, Deploy Remaining, Verify All, and Failure Report. Label every edge explicitly with **Success/Failure**.

**Exercise 3 — Approval.** Approval opens at 10:00 and receives no response before expiring. Determine which production steps are permitted, how to handle the timeout, and why preflight must re-run after a long wait.

**Exercise 4 — Flawed preflight.** A preflight playbook sets **ignore_errors: true** on an assert task, causing the job to succeed. Analyze why the Failure branch did not run and fix the design so the pipeline fails on bad production variables.

**Exercise 5 — Convergence.** Staging runs two parallel checks: Verify HTTP and Verify Database. Propose a convergence rule before Approval and explain the consequence of choosing Any-parent PASS.

**Exercise 6 — RBAC.** An operator lacks approval rights yet can launch **JT-Deploy-Remaining** directly. Propose RBAC adjustments across workflow, Job Template, inventory, credentials, and runners so approval cannot be bypassed.

**Exercise 7 — Artifacts and versions.** A staging job uses **set_stats** to publish **verified_release**. Design a production job check verifying the release matches the approved artifact rather than reading its expectation from the app's own runtime version.

**Exercise 8 — Failure branch.** Verify Canary FAILS with HTTP 503, yet JT-Failure-Report sends the alert cleanly. Explain why the flow must not move to Deploy Remaining and list what evidence to record for triage or rollback.

**Exercise 9 — Post-approval drift.** Between approval and production execution, `group_vars` changes. List which steps must re-run and how Git commit, inventory revision, and EE digest keep verification meaningful.

**Exercise 10 — Graph testing.** Use mock success/failure playbooks in a lab to test branches and approval timeouts. Build a PASS/FAIL table per scenario and define criteria to promote the workflow to production.

## 17. Key takeaways when designing AWX/Controller workflows

- **Job Templates run a single job; Workflow Job Templates orchestrate jobs via a conditional graph.**
- **On Success** advances when gates pass; **On Failure** handles errors; **Always** does not automatically act as a workflow-wide "finally."
- **Approval must precede production write jobs**, with RBAC and timeouts; deny, timeout, and cancel never count as approval.
- **Post-deploy Verify is a mandatory gate.** Playbook Success does not prove the app is healthy, running the right version, or properly configured.
- **A successful failure-report job does not erase a failed deployment.** Inspect the full graph, child jobs, and business criteria.
- **Production preflight must run close to apply time**, especially after approval waits, against controlled inventories, host scopes, commits, and variables.
- **Enforce RBAC across Job Templates, workflows, credentials, and runners.** Never let direct launch rights bypass approval gates.
- **Use Vault and credential managers**; never pass secrets via surveys, `set_stats`, logs, or manifests.
- **Test success/failure/approval/convergence branches independently in a lab** before applying to live environments.

When built cleanly, AWX/Controller workflows turn scattered Ansible commands into a controlled chain with checks, approvals, clear scopes, and traceable evidence. The goal is not merely "finishing the playbook," but **advancing to the next step only after safety conditions and real outcomes are verified**.
