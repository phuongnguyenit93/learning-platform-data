# Distinguishing AWX and Automation Controller in Ansible Automation Platform

An Ansible playbook can run successfully from an engineer's terminal, but operating hundreds of machines, managing permissions across multiple teams, provisioning credentials securely, scheduling, tracking history, and approving deployments require an additional orchestration layer. **AWX** and **Automation Controller** solve many of these problems, yet they are **not completely synonymous names**. One is a community open-source project; the other is a product component provided by Red Hat in **Red Hat Ansible Automation Platform (AAP)**, with the ecosystem, lifecycle, and support scope of an enterprise product.

This lesson belongs to the **AWX and Controller** chapter in the Ansible infrastructure configuration automation track: managing inventory, connections, playbooks, modules, Jinja2 variables, roles and collections, protecting secrets with Vault, checking changes before running, and deploying consistently across multiple hosts. The focus is on **distinguishing concepts, shared capabilities, operational differences, and selection criteria**, rather than treating the UI or the ability to create Job Templates as a substitute for foundational Ansible knowledge.

## 1. Learning objectives

After this lesson, you can:

- Explain the relationship between **ansible-core/ansible-playbook**, **AWX**, **Automation Controller**, and **Ansible Automation Platform**.
- Distinguish an open-source upstream project from an enterprise product component, including release lifecycle, support, and deployment capabilities.
- Describe shared concepts such as **Organization, Project, Inventory, Credential, Execution Environment, Job Template, Job, Workflow, Schedule, and RBAC**.
- Design a controlled playbook execution flow via UI/API/CI, from a Git project and inventory to job results and post-checks.
- Recognize risks when migrating from AWX to Automation Controller, or when assuming API and version compatibility.
- Choose the right platform for labs, small teams, and systems requiring enterprise support.

## 2. Concept map: what is the execution tool, what is the orchestration platform?

~~~text
                 Operator / CI/CD / API
                           |
                 Select template, grant permissions,
                 schedule, monitor results
                           |
             +-------------+-------------+
             |                           |
             v                           v
      AWX (upstream)            Red Hat Ansible
     community project         Automation Platform
             |                           |
             |                   Automation Controller
             |                    + AAP components
             |                           |
             +-------------+-------------+
                           |
                  Job + Inventory + Credential
                       + Project + EE
                           |
                  ansible-core and collections
                           |
                   SSH / WinRM / API /
                     network_cli / ...
                           |
                 Linux, Windows, Network,
                   cloud, apps, APIs
~~~

The diagram only illustrates **logical roles**; it does not mean AWX and AAP share the same execution system or the same code version. How jobs are distributed to execution nodes, containers, and the control plane depends on the architecture and version of each product.

### 2.1. Ansible CLI / ansible-core

`ansible-core` contains the engine and tools like `ansible-playbook` to execute automation. An engineer can run:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/configure.yml \
  --check --diff
~~~

This command requires a playbook, inventory, variables, and appropriate authentication/connectivity. The CLI does not by itself provide a shared web portal with a user system, Job Templates, organization-based RBAC, schedules, auditing, or workflow approvals like an orchestration platform does.

**Core takeaway:** AWX/Automation Controller **do not replace the Ansible language and modules**. They orchestrate how projects are loaded, how inventories/credentials are retrieved, how execution environments are selected, how automation runs, and how results are stored.

### 2.2. What is AWX?

**AWX** is the open-source upstream project in the Ansible ecosystem, providing a web UI, REST API, and Ansible job orchestration capabilities. It is often used to experiment with orchestration flows, job management, schedules, workflows, and access control; AWX has its own community and development cadence.

Key points to remember:

- **Open-source, community-driven:** has source code and an upstream contributor ecosystem; does not equate to an enterprise support contract.
- **Deployment:** modern AWX architectures commonly use **AWX Operator** on Kubernetes/OpenShift, along with required operational components; specifics follow the documentation of the chosen AWX/Operator version.
- **Features, APIs, and versions:** a feature in an AWX branch does not necessarily appear identically in a released Automation Controller version, or vice versa.
- **Lifecycle:** the community change cadence may differ completely from Red Hat AAP's release, maintenance, security, and support policies.

AWX should not be interpreted as a "feature-limited trial version" of Automation Controller. It is an **upstream project** with its own purpose and operational model.

### 2.3. What is Automation Controller?

**Automation Controller** is the job orchestration component in **Red Hat Ansible Automation Platform**; previously, the related product line was commonly known as **Ansible Tower**. Controller provides familiar orchestration concepts such as projects, inventories, credentials, job templates, workflows, scheduling, RBAC, API, and execution history within an enterprise platform framework.

Differences from AWX:

- Released, documented, and supported according to the **AAP version** as well as the applicable subscription entitlements.
- Has **deployment, upgrade, and operational** requirements and options aligned with the officially supported architecture of the chosen AAP version.
- Integrates with other AAP components such as **private automation hub**, **execution environments**, **automation mesh**, and related platform capabilities depending on the release.
- Follows maintenance, security update, compatibility, and support processes governed by product policy, rather than relying on source code similarity to upstream.

In newer AAP versions, users may pass through a **platform gateway / unified platform UI** before reaching Controller orchestration features. Therefore, **URLs, login methods, and API paths** may differ from older AWX/Tower guides. Do not assume every screen in AWX and Automation Controller looks the same.

### 2.4. Ansible Automation Platform is larger than Automation Controller

**Red Hat Ansible Automation Platform (AAP)** is the **product platform**, while **Automation Controller** is **one component** of the platform. Other parts may include:

- **Execution Environments (EE):** container images containing ansible-core, collections, and dependencies needed for jobs, helping stabilize the execution runtime.
- **Private Automation Hub:** manages/distributes organization-approved automation content and collections.
- **Automation Mesh / execution nodes:** provides execution capacity across multiple network zones and controls how jobs are distributed.
- **Event-Driven Ansible:** processes rulebooks and events to trigger actions, according to supported components and architectures.
- **Platform administration capabilities:** identity, operations, observability, access control, and other integrations depending on the AAP version.

Therefore, saying "having Controller means having all of AAP" is usually **inaccurate**. You need to clarify whether you are referring to the **entire product**, the **Controller component**, **a specific deployment**, or **specific usage entitlements** in the organization.

## 3. Comparison table: AWX vs. Automation Controller

| Criterion | AWX | Automation Controller in AAP |
| --- | --- | --- |
| Nature | Open-source upstream project | Commercial product component of Red Hat AAP |
| Development driver | Community and upstream contributors | Product release roadmap, testing, and support |
| License / usage rights | Under the project's and dependencies' open-source licenses | Under applicable AAP subscription/entitlement terms |
| Incident support | Docs/community; third-party support if separately contracted | Official support per Red Hat's published tier and scope |
| Deployment method | Commonly via AWX Operator/Kubernetes, depending on release | Deployment methods supported by that AAP version |
| Upgrades | Per AWX/Operator docs; community/operator handles operations | Per AAP upgrade docs and support matrix |
| Job Template, Inventory, Credential, API | Has corresponding orchestration concepts | Present, within the Controller product |
| EE and dependencies | Can use EE depending on architecture and release | EE is a core part of the AAP operational model |
| Governance | Self-built standards, auditing, backups, policies | Platform governance mechanisms and enterprise processes depending on release |
| Typical fit | Labs, learning, community testing, self-operated environments | Organizations needing support commitments, lifecycle, compliance, and controlled scaling |
| Compatibility level | No guarantee of parity across every release | Not "AWX with a different logo" or a direct AWX upgrade |

**Version warning:** This table describes general nature, not an official support matrix for a specific release. For real deployments, cross-check the documentation for the **exact versions of AWX, Automation Controller, AAP, ansible-core, collections, and OS/Kubernetes platform**.

## 4. Similarities in the orchestration experience

Users familiar with AWX often encounter familiar concepts in Automation Controller. However, menu locations, permission scopes, configuration fields, and authentication flows may change by version.

| Concept | What is it used for? | Design question |
| --- | --- | --- |
| **Organization** | Group administrative objects / operational units | Which team manages projects, inventories, and credentials? |
| **User / Team / Role** | Define who can view, edit, run, or manage | Who can launch production, who can approve? |
| **Project** | Pull automation content from Git/SCM or supported sources | Which revision is run? Which repo is trusted? |
| **Inventory** | Define hosts, groups, variables, and inventory sources | Running against staging or production? |
| **Credential** | Provide authentication for SCM, hosts, cloud/APIs | How and when are secrets stored and injected? |
| **Execution Environment** | Provide the runtime for jobs | Which image and collection versions are used? |
| **Job Template** | Package a reusable configuration for a run | What are the playbook, inventory, credential, limit, and EE? |
| **Job** | A specific launch instance with status/logs | Who ran it, when, with which revision and variables? |
| **Workflow Job Template** | Chain multiple jobs/approvals/conditional branches | Which gates must pass before production deployment? |
| **Schedule** | Trigger runs on a schedule | Which tasks recur and who owns them? |
| **Notification** | Report results/events | Who needs to know when a job fails? |
| **API / Webhook** | Let CI/CD or external systems control workflows | What are the token permissions, event sources, and audit trail? |

A **Job Template** is a configuration that can be run multiple times; a **Job** is the result of **one specific execution**. Modifying a template does not alter the history of past jobs. Similarly, a **Workflow Job Template** is the process graph, while a **workflow job** is one run of that graph.

## 5. Workflow from Git to a job

~~~text
              Git repository
           (playbooks, roles, ...)
                     |
                Project sync
                     |
                     v
                   Project
                     |
      +--------------+----------------+
      |              |                |
      v              v                v
  Inventory       Credential     Execution Environment
  + variables     + access       + collections
      |              |                |
      +--------------+----------------+
                     |
                     v
                 Job Template
                     |
            Launch / Schedule / API
                     |
                     v
                    Job
                     |
            ansible-core + plugins
                     |
           Linux / Windows / Network
                     |
                     v
           Job events + logs + status
~~~

The operational sequence typically includes:

1. **Sync project:** the system reads playbooks/roles from the SCM source with appropriate access. Which content is pulled depends on project settings, branch/revision, and sync timing.
2. **Determine inventory:** select the right hosts/groups and required variables. Dynamic inventories may need refreshing from cloud/CMDB before running.
3. **Provide credentials:** select the appropriate SSH/WinRM/cloud/API or Vault credential; do not paste passwords into extra vars.
4. **Select EE:** the image containing ansible-core, collections, and libraries needed for the running modules.
5. **Configure template:** playbook, project, inventory, credentials, EE, limit, tags, verbosity, and allowed inputs.
6. **Launch:** via UI, schedule, or API; the system creates a job with the run details.
7. **Collect results:** monitor status, stdout/events, host failures, changed tasks, and perform post-job business verification.

**Crucial point:** Controller/AWX orchestrates **jobs**; a job's `successful` status does not automatically guarantee that the application, network, or infrastructure is healthy. Playbooks should include functional checks, or the workflow must run a separate post-check job and halt if it fails.

## 6. Self-contained example: using the same playbook in AWX or Controller

Suppose the operations team needs to verify that Nginx is installed and the web service on a Linux host group is working. The following code does not depend on AWX or Automation Controller: it is a **standard Ansible playbook**.

### 6.1. Repository structure

~~~text
ansible-service-ops/
├── inventories/
│   └── lab/
│       └── hosts.yml
├── playbooks/
│   └── verify-web.yml
└── requirements.yml
~~~

Example inventory for lab use only:

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    web_servers:
      hosts:
        web01.example.invalid:
          ansible_host: 192.0.2.31
        web02.example.invalid:
          ansible_host: 192.0.2.32
~~~

`.invalid` hostnames and `192.0.2.0/24` addresses are for documentation, not real infrastructure. Replace them with an authorized inventory and appropriate connection/credential settings.

### 6.2. Service post-check playbook

~~~yaml
# playbooks/verify-web.yml
---
- name: Verify HTTP service on each host
  hosts: web_servers
  gather_facts: false
  become: true
  serial: 1

  vars:
    web_port: 8080
    health_path: /health
    expected_health_body: ready

  tasks:
    - name: Gather service status
      ansible.builtin.service_facts:

    - name: Confirm Nginx service is running
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - "ansible_facts.services['nginx.service'].state == 'running'"
        fail_msg: "Nginx is not running on host"

    - name: Wait for HTTP listener
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ web_port }}"
        timeout: 30

    - name: Check HTTP status and body
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ web_port }}{{ health_path }}"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: local_health
      changed_when: false
      retries: 5
      delay: 3
      until: >-
        (local_health.status | default(0)) == 200 and
        (local_health.content | default('') | trim) == expected_health_body
~~~

This sample is **read-only/verification only**; it does not install Nginx or create `/health`. The lab must have Nginx running on port 8080 with an endpoint returning `ready` as the illustrative contract. In real applications, add TLS, readiness, version, and business endpoint checks at the right observation points.

### 6.3. Running from CLI to understand the core

~~~bash
ansible-playbook -i inventories/lab/hosts.yml playbooks/verify-web.yml \
  --syntax-check

ansible-playbook -i inventories/lab/hosts.yml playbooks/verify-web.yml
~~~

The command works when the control node has ansible-core, connection access, and a real inventory. Controller/AWX uses **the same playbook logic**, but configures the project source, inventory, credentials, and EE through platform objects instead of assembling every parameter on the CLI.

### 6.4. Creating orchestration objects in the UI

Conceptual workflow applicable to **both AWX and Automation Controller**; menu labels may vary by version:

1. Create or select an appropriate **Organization** to group administrative resources.
2. Create a **Project** pointing to the Git repo containing `playbooks/verify-web.yml`; attach an SCM credential if the repo is private. Sync the project and verify the exact revision.
3. Create an **Inventory** containing the `web_servers` group or configure an inventory source pulling from an authorized source. Cross-check host count and management addresses.
4. Provide a **Machine Credential** for Linux hosts with least privilege. If `become` is needed, control privileges and authentication data; never store passwords in Git.
5. Select an **Execution Environment** with the ansible-core/collections/dependencies matching the playbook.
6. Create a **Job Template**: name it `Verify Web - Lab`, select the Project, playbook `playbooks/verify-web.yml`, lab Inventory, Credential, and EE.
7. Grant **Execute/Launch** permissions only to users or service accounts that need to run the template.
8. Launch with a test host limit; inspect the event stream, job status, host failures, and post-check output.

If using a workflow, you can chain an **Apply Configuration** Job Template to **Verify Web** via a branch that continues only when apply succeeds. Note that **apply successful** is still insufficient for production; the post-check job itself must have clear functional criteria.

## 7. Execution Environment and why the same playbook can produce different results

A playbook may work on a laptop yet fail in Controller/AWX because the job runs in a different **Execution Environment**:

- Missing collection required for an FQCN, such as `ansible.windows` or `cisco.ios`.
- Missing Python SDK on the controller/EE side, such as a cloud provider client library.
- Different ansible-core or collection versions, causing module parameters or behavior to differ.
- Missing `ansible.cfg`, templates, files, or custom plugins in the project/repository.
- The EE lacks CA certificates, DNS, proxy settings, or network routes to the APIs being called.
- The job's inventory and credentials differ from the laptop CLI command.

Example dependency file for a project targeting Windows and network devices (illustrative only):

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.windows
  - name: ansible.netcommon
  - name: cisco.ios
~~~

In real operations, pin tested collection/EE versions. Having a `requirements.yml` file in the repo **does not automatically guarantee** the running EE image already contains those collections: you need an EE build/publish pipeline or dependency installation via the platform's supported mechanism.

**Reproducibility principle:** record the Git revision, EE image digest or managed tag, collection versions, inventory snapshot/data source, and input variables (without exposing secrets). This matters in both AWX and Automation Controller.

## 8. Job Templates, Workflows, and CI/CD

### 8.1. Job Templates fit single tasks

For example: a Job Template `Configure NTP - Staging` applies NTP configuration, and a Job Template `Verify Time Sync` checks the service and time drift. Both can run via UI or API if permissions are granted.

A Job Template should fix or constrain:

- Allowed Project/revision and playbook.
- Corresponding Inventory/environment, credentials, and EE.
- Inputs the launcher is allowed to change (limit, tags, prompt/survey, variables per policy).
- Timeout, verbosity, and appropriate check/approval requirements.

**Do not enable arbitrary extra vars or inventory editing** for users whose sole responsibility is running automation. Variable overrides can unexpectedly alter target hosts, paths, URLs, or task behavior.

### 8.2. Workflow Job Templates fit multi-step processes

~~~text
         Reviewed source revision
                    |
                    v
             Static checks
                    |
                    v
             Staging apply
                    |
                    v
           Staging post-check
                    |
                PASS?
              /       \
             No       Yes
             |         |
             v         v
        Stop/alert   Approval
                       |
                       v
                 Production pre-check
                       |
                       v
                   Canary apply
                       |
                       v
                  Post-check
                       |
                       v
                Continue / stop rollout
~~~

Both AWX and Automation Controller have workflow concepts, however **node types, approvals, inventory/credential prompts, UI, and error-handling behavior depend on the release**. Approval processes also depend on enterprise policy; an approval button in the UI does not replace permission checks, change windows, and staging evidence.

### 8.3. Triggering from CI via API or webhook

CI/CD can instruct AWX/Controller to launch a job after a commit is approved. Best practices:

1. CI pins the **Git SHA** to be deployed.
2. The orchestration system confirms the Project/SCM revision has synced accurately (or binds the job to the revision per platform capabilities).
3. CI calls the API/webhook with a credential having **just enough permission to launch that template**, not system-wide admin.
4. CI monitors **Job** status and proceeds only if post-checks pass; do not treat an HTTP 2xx on the launch request as job success.
5. Record Job ID, revision, inventory, EE, approval, and status for traceability.

API example in deployments supporting the **Controller-compatible `/api/v2` API**:

~~~bash
# HTTP interface example, not a complete command for every release
# AUTH_TOKEN must be provisioned securely, never logged or committed to Git.
curl --request POST \
  --url "https://controller.example.invalid/api/v2/job_templates/42/launch/" \
  --header "Authorization: Bearer $AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{}'
~~~

`42` is an **illustrative ID**. Actual APIs, token types, and paths may vary across AWX, Automation Controller, or AAP with a platform gateway. Check the API reference for the exact release and endpoint deployed by your organization, and inspect the response for the Job ID/run identifier. Never put tokens in committed scripts or verbose logs.

## 9. Dynamic inventory, syncing, and scope drift risks

A major strength of orchestration platforms is managing multiple inventories/sources and updating from cloud, CMDB, or other systems. However, source data can change between review and launch.

For example:

- Yesterday's job ran on 10 hosts; today a source sync added 3 hosts.
- A misapplied cloud tag causes a production machine to appear in the staging inventory.
- A host's group vars changed and it receives an inappropriate credential/endpoint.

Necessary safeguards:

1. Inspect the **final host list** before applying high-risk changes.
2. Use `limit` and canary/batches; consider topology/HA, not just host count.
3. Control schedules for Project syncs and Inventory source syncs.
4. Validate host labels, environment, and critical variables in a pre-check step.
5. Store evidence per Job run, including timestamp, revision, and inventory source/host scope.

A properly configured Job Template does not mean the inventory is always right: **inventory data** is also a release input that requires review.

## 10. Credentials, Vault, RBAC, and security responsibilities

AWX/Automation Controller help **store, grant, and pass credentials** to jobs using platform mechanisms. However, having a credential object does not automatically make every operation safe.

| Risk | Mitigation |
| --- | --- |
| User with job launch permission can load untrusted code | Restrict Project/SCM edit rights, review code, and lock down templates |
| SSH/WinRM/Vault passwords appear in output | Use proper credential types, `no_log: true`, and protect job logs |
| Staging job uses production credentials | Separate inventories/credentials/permissions by environment |
| API token has overly broad permissions | Grant least privilege, appropriate expiration, store in a secret manager |
| Modifying extra vars to alter scope | Restrict surveys/prompts and validate input variables |
| Controller backups contain sensitive data | Encrypt, restrict access, enforce retention, and test restores |
| EE image contains secrets | Never bake secrets into images; inject at runtime |
| Worker/execution node in an untrusted network | Secure transport, runtime, registry, and connectivity to target hosts |

### 10.1. Distinguishing platform credentials from Ansible Vault

- An AWX/Controller **Credential object** is how the platform manages login data or tokens for a job.
- **Ansible Vault** is a mechanism for encrypting sensitive variables/files in the source of truth; decrypting at runtime still requires providing the right **Vault password**.
- The two mechanisms can **work together**: a Vault-type credential is attached to a Job Template to decrypt encrypted data.
- With multiple Vault IDs, supply the correct password sources for the secrets the job actually reads, based on the configuration capabilities and version of the system in use.

Do not store Vault passwords in plaintext `group_vars` files just because jobs run through an authenticated UI. Likewise, do not treat `no_log: true` as proof that every leak vector is blocked: debug tasks, callbacks, custom modules, templates, command output, and target applications still need scrutiny.

### 10.2. RBAC does not mean absolute isolation

RBAC can control who edits projects, launches templates, manages inventories, or attaches credentials. However, **job code** remains a critical trust boundary: if someone can modify a playbook attached to a privileged credential, they can write tasks that perform actions beyond the intended goal or attempt to exfiltrate runtime data.

In enterprise deployments, you need to:

- Review and approve SCM changes; restrict branches/tags used for production.
- Separate who **writes code**, who **grants permission to run production**, and who **manages credentials** when policy requires.
- Restrict automation service accounts, tokens, and network access paths.
- Maintain controlled audit trails; never mix credentials across environments.
- Test permission-denied scenarios as part of security verification.

## 11. Where do deployment and operational architectures differ?

### 11.1. AWX

Modern AWX is typically deployed with **AWX Operator** onto a Kubernetes/OpenShift cluster. You must manage:

- Cluster, operator, and image capacity and versions.
- Database, persistent storage, secrets, ingress/TLS, and network policies.
- Backup/restore, upgrades, and high-availability configuration suited to the release.
- EE registry, image pull permissions, and connectivity from jobs to target hosts.
- Logging/monitoring, capacity, and incident response processes in a self-operated environment.

**Do not treat an old AWX version tutorial as a supported installation procedure for the current release.** Match the AWX version, Operator version, and Kubernetes platform with dependencies. AWX does not automatically gain a Red Hat SLA simply by running on OpenShift.

### 11.2. Automation Controller in AAP

When deploying AAP, topology/installer/operator choices must follow the **methods supported by Red Hat for the specific AAP version**. The architecture may include gateway, controller, execution nodes/mesh, private automation hub, and management components as needed.

Common requirements:

- Organization-approved subscriptions/entitlements and support scope.
- Certified/supported OS, database, Kubernetes/OpenShift, or deployment platform matrix.
- Separating control plane/execution capacity by network zone and governance requirements.
- Backup/restore, upgrade, security maintenance, and platform monitoring procedures.
- Integration with identity systems, credential/secret managers, and audit policies.
- Consistent EEs between staging and production; managing content through a controlled registry/hub.

Do not assume AWX backup configs or operational docs apply verbatim to AAP. **Sharing the Job Template concept does not mean sharing database schemas, endpoints, backup methods, upgrade procedures, or support policies.**

## 12. Comparison by organizational needs

| Decision question | AWX is usually a fit when... | Automation Controller/AAP is usually a fit when... |
| --- | --- | --- |
| Primary goal | Learning, upstream experimentation, self-operated automation | Standardizing enterprise operations with supported processes |
| Operations team | Capable of self-managing Kubernetes/operator and troubleshooting | Needs a product, lifecycle, and official subscription support |
| Change policy | Accepts community cadence with internal testing | Requires release/support cycles per selected version |
| Audit/compliance | Can build integrations and compliance evidence in-house | Needs to evaluate AAP features/entitlements against internal policy |
| Automation content | Self-manages collections, images, and quality | Wants the content ecosystem, hub, and support provided in AAP |
| Critical systems | Accepts risk and designs own recovery paths | Needs commercial commitments, supported architecture, and corresponding SLA |

This does not mean AWX **cannot be used in production**, nor does buying AAP **automatically guarantee zero downtime**. The choice depends on accepted risk, self-operation capability, security/compliance requirements, and the value of support. Distinguish **technical capability** from **product support commitments**.

## 13. Moving from AWX to Automation Controller: do not treat it as a one-step upgrade

If an organization already has many AWX Job Templates, inventories, and credentials and wants to move to AAP, it needs a **migration** plan—not simply pointing the operator at a differently named image.

### 13.1. Assess the source

Inventory objects and constraints:

- Organizations, users/teams, RBAC, and SSO systems.
- Projects, SCM credentials, branches/revisions, webhooks.
- Inventories, inventory sources, host/group vars, and dynamic updates.
- Credentials, Vault IDs, and links to secret managers.
- Job Templates, Workflow Templates, schedules, and notifications.
- Execution Environments, registries, collections, custom plugins.
- CI/CD API integrations, callback/launch tokens, and how job results are fetched.
- History/logs/metadata required for operational or audit retention.

Parts can be recreated via API or appropriate tools, but do not assume everything exports/imports cleanly—especially **secrets**, **job history**, permissions, schemas, or APIs from a different version.

### 13.2. Assess the target

Select a supported AAP release, design the gateway/authentication, Controller topology, EEs, inventory sources, and corresponding credential model. Consult **version-specific** docs on migration/upgrades, API endpoints, permissions, and compatibility.

### 13.3. Test migration in an isolated environment

1. Stand up or provision a test Controller environment.
2. Sync projects and inventories into staging/lab scope; do not attach production credentials early.
3. Map users, teams, RBAC, and secret sources.
4. Cross-check Job Templates, prompted variables, and workflow branch behavior.
5. Test representative jobs: Linux, Windows, network, cloud, Vault, specialized collections.
6. Compare outcomes and runtimes with the source environment; document differences in EE, API, and connectivity.
7. Prepare a cutover plan, freeze, rollback, and steps to revoke old tokens/credentials.

Do not delete AWX the moment the first job on AAP succeeds; verify that schedules, webhooks, notifications, and API callers have genuinely switched over. If both systems automate the same host, prevent **concurrent configuration writes** from the old AWX and the new Controller.

## 14. Common misconceptions

**Misconception 1: "AWX is the free version but identical to Controller."** No. AWX is an upstream project without guaranteed release/feature/API parity with a specific enterprise AAP version.

**Misconception 2: "Automation Controller is the entire Ansible Automation Platform."** No. AAP includes other components and functions beyond Controller.

**Misconception 3: "Having a UI means you don't need to understand Ansible."** False. Inventories, variables, roles, collections, idempotency, check mode, and module failures still determine whether a job is correct.

**Misconception 4: "Job successful means production is working."** False. You must add post-checks, user-path checks, version checks, dependency checks, and metrics.

**Misconception 5: "The same project and playbook run identically everywhere."** No. EEs, inventories, secrets, networks, APIs, and sync timing can differ.

**Misconception 6: "Credentials in Controller can never be leaked."** False. RBAC and secret injection reduce risk, but code/EE/jobs/logs are still inside the trust boundary and must be protected.

**Misconception 7: "Moving from AWX to AAP just requires importing the database."** Never assume that. Check migration support, schemas, APIs, and methods supported by the target version.

**Misconception 8: "Automation Controller is just a cron scheduler."** No. It manages automation objects, access control, credentials, inventories, workflows, job events, APIs, and other orchestration activities.

**Misconception 9: "If AWX has a feature, every AAP version has it too."** No. Always check the exact release, subscription, and supportability.

**Misconception 10: "Because we have Controller, we don't need CI/CD or Git."** No. Git review, linting, testing, version pinning, artifact provenance, and approvals remain vital promotion gates.

## 15. A real-world operational scenario

A DevOps team manages 120 Linux/Windows hosts and several routers. Initially, everyone runs playbooks from personal laptops, making it hard to tell who changed configs, which inventory was used, and whether post-deployment checks ran. The team evaluates AWX and Automation Controller.

### 15.1. Experimenting with AWX

The team deploys AWX in a lab, connects a Git project, creates inventories by machine group, provisions test credentials, configures an EE with Windows/network collections, and runs Job Templates. Through this, the team learns how to:

- Manage a shared playbook source.
- Assign users/teams Execute permission on test templates.
- Store job history and inspect failed hosts/tasks.
- Chain apply and verify into a workflow, test host limits, report errors, and halt rollout.

The team also takes responsibility for operator/upgrades, database protection, backups, incident handling, and tracking upstream release changes.

### 15.2. Evaluating AAP for production operations

When rolling out organization-wide, the team adds requirements for official support, long-term maintenance, internal compliance, image/collection management, and scaling across network zones. They evaluate Automation Controller **within the broader AAP context**, rather than just comparing UI buttons. The final decision also depends on licensing/subscriptions, the chosen supported architecture, operational model, and team capability.

### 15.3. Common process regardless of product choice

~~~text
Review Git change
      |
      v
Build/test EE + static checks
      |
      v
Staging job -> functional verify
      |
      v
Production approval + pre-check
      |
      v
Canary job -> verify -> rollout
      |
      v
Record Job ID + Git SHA + inventory + EE + result
~~~

The main value of AWX/Controller here is **orchestration and process governance**; deployment quality still rests on playbooks, accurate inventories, proper credentials, functional verification, and recovery plans.

## 16. Practical implementation checklist

### 16.1. Choosing the tool

1. Does the organization need a self-operated upstream project or a supported component within the AAP product?
2. Have audit, compliance, lifecycle, availability, and support response requirements been defined?
3. Does the team have the capability to manage Kubernetes/operators, databases, image registries, backups, and upgrades?
4. Is the planned AWX/AAP version compatible with the OS, cluster, collections, EEs, and API integrations?
5. Have total costs of ownership—infrastructure, operations, support, training, and process changes—been evaluated?

### 16.2. Standardizing automation content

1. Playbooks/roles/templates live in Git; reviewed and tested before deployment.
2. Record Git SHA, image digest, collection versions, and critical inputs.
3. Separate staging/production inventories and control inventory syncs.
4. Separate credentials/Vault IDs and RBAC by role/environment.
5. Use trusted EEs with appropriate dependencies and connectivity.
6. Define Job Templates with input validation, limits, and safe verbosity.

### 16.3. Operations and monitoring

1. Inspect Job events, host failures, module errors, and post-check results.
2. Configure failure notifications and on-call owners by impact level.
3. Protect logs, databases, backups, and API tokens.
4. Test Controller/AWX recovery in a controlled environment.
5. Verify staging/approval/production workflows and rollback procedures.
6. Monitor job/execution capacity, network reachability, and EE stability.

## 17. Practice exercises

1. **Draw a concept diagram:** distinguish `ansible-core`, AWX, Automation Controller, AAP, EE, inventory, and credentials; label the playbook execution engine, orchestration component, and platform management component.
2. **Compare selection criteria:** build a decision table for a 10-host lab, a 40-host startup, and an organization requiring support/compliance; justify the choice beyond license cost alone.
3. **Create a Job Template in lab:** use the `verify-web.yml` playbook, Git project, inventory, and test machine credential; run the job and inspect status/host events.
4. **Simulate an EE error:** use a playbook requiring a collection missing from the test EE; record the error and propose how to add the collection and pin its version.
5. **Access control:** create a group allowed only to Execute a staging Job Template. Explain why you should not simultaneously grant Edit Project or production credentials.
6. **Design a workflow:** describe the gates `staging apply → staging verify → approval → production canary → verify`, including failure states and how to halt rollout.
7. **Verify reproducibility:** for an executed Job, list the data needed for investigation: commit, EE digest, inventory source, credential type, job ID, verify result, and timestamp.
8. **Plan a migration:** suppose an existing AWX has two Organizations, 30 Job Templates, and API webhooks. Identify what must be inventoried and what must be tested before moving to AAP.

## 18. Self-check questions

**Q:** Are AWX and Automation Controller just two differently named UIs for the same installation?

**A:** No. AWX is an open-source upstream project; Automation Controller is a product component of Red Hat AAP. Both share similar concepts, but lifecycles, support, deployment methods, and version compatibility are not necessarily identical.

**Q:** Does having Automation Controller mean you have the entire Ansible Automation Platform?

**A:** No. Controller is one component; AAP also includes components for EEs, content, execution topology, event-driven automation, and platform administration depending on the version.

**Q:** How does a Job Template differ from a Job?

**A:** A Job Template is the configuration for reusable executions; a Job is a specific run with its own timestamp, inputs, and result.

**Q:** Why can the same Git playbook succeed from a laptop yet fail on AWX/Controller?

**A:** EE, ansible-core/collections, inventory, credentials, network, CA/proxy, or source revision may differ. You must compare the exact execution environment and inputs.

**Q:** Should a Job's success be treated as proof that the application is healthy?

**A:** Not enough. You should verify services, ports, readiness, versions, functional APIs, and user paths according to application requirements.

**Q:** Can you directly import an AWX database into AAP and treat it as a supported upgrade?

**A:** Never assume that. You must follow the migration/upgrade guide for the target version and evaluate compatibility of data, permissions, credentials, APIs, and EEs.

**Q:** Do RBAC and a credential store eliminate the need to review playbooks in Git?

**A:** No. Anyone able to modify code executing with privileged credentials can still cause unintended changes or data leaks. Code review, least privilege, and environment separation always matter.

**Key takeaway:** **AWX is the open-source upstream project for Ansible orchestration; Automation Controller is the orchestration component in Red Hat Ansible Automation Platform**, with enterprise product lifecycle and support. Both build on playbooks, inventories, credentials, EEs, Job Templates, and Jobs, but choosing between them must rest on **operational, support, security, reproducibility, and verification requirements**, not just UI similarity.
