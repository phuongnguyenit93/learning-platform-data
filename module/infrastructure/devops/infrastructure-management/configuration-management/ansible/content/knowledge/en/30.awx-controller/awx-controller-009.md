# Role-Based Access Control for Viewers, Operators, and Administrators

An organization can use a single AWX or Automation Controller instance to manage hundreds of Linux hosts, Windows servers, network devices, and cloud services. However, someone who needs to **view job outcomes** does not necessarily need permission to **run playbooks**, and someone authorized to **run a verified job** does not necessarily need permission to **edit playbooks, change inventories, or view credentials**. If all staff receive administrative rights, misconfigurations or compromised accounts can impact the entire infrastructure.

**Role-Based Access Control (RBAC)** defines **who can perform which actions on which resources**. This lesson belongs to the **AWX and Controller** chapter of the Ansible infrastructure configuration automation track: inventories, connections, playbooks, modules, Jinja2 variables, roles/collections, Ansible Vault, and pre-run change verification. The focus here is designing **viewer – operator – administrator** permissions, combining **least privilege** with consistent multi-host operations.

> **Scope note:** AWX is the open-source upstream project; Automation Controller is the orchestration component of Red Hat Ansible Automation Platform (AAP). Role names, configuration screens, platform-level authorization mechanisms, and API paths can vary by version. This lesson uses RBAC concepts and policies that apply generally; when configuring a live system, cross-check the documentation and available permissions of **the exact AWX/AAP version in use**.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **authentication** (verifying identity) from **authorization** (permitting actions) in AWX/Automation Controller.
- Explain **User, Team, Organization, Resource, Role, and Role Assignment** and how permissions are granted on each resource.
- Build a permission matrix for **job viewers**, **Job Template runners**, **scoped resource administrators**, and **system administrators**.
- Constrain permissions on Projects, Inventories, Credentials, Execution Environments, Job Templates, Workflow Templates, Schedules, and API tokens.
- Spot **indirect privilege escalation paths**, such as a user able to edit playbook code and then run it with a privileged credential.
- Design positive and negative tests proving granted permissions are **accurate and stay within scope**, including via CI/CD.
- Establish processes for onboarding, periodic reviews, offboarding, and troubleshooting access issues.

## 2. RBAC answers three questions

RBAC is more than picking a label like "Viewer" or "Admin." Every permission must clarify:

1. **Who?** A user, team, service account, or identity coming from SSO.
2. **What can they do?** View, run, use, create, edit, delete, manage permissions, inspect history, approve, or schedule.
3. **On which object?** A specific Project, Inventory, Credential, Job Template, Workflow, Organization, or other resource.

Example policy:

~~~text
Principal : Team "web-operators"
Action    : Execute/Launch
Resource  : Job Template "Restart Web - Staging"
Scope     : Staging environment only
Result    : Permitted to run approved template
            Denied editing Project/Inventory/Credential
~~~

In a real system, permissions are granted through the roles/role assignments supported by your product version, rather than importing a YAML block like the one above. This is a **policy model for analysis**, not valid AWX/Controller import syntax.

### 2.1. Authentication differs from authorization

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the human or API caller? | Local login, LDAP, SAML/OIDC, or token |
| **Authorization** | Is that identity allowed to perform this action? | User has Job Read permission only, not Job Template Execute |
| **Execution privilege** | With what host privileges does the playbook execute? | Machine Credential, SSH user, WinRM account, `become` |
| **Change approval** | Has this change passed business/ops review? | Git review, workflow approval, change window |

**Do not conflate these four layers.** Successful login does not imply permission to run jobs. Execute rights in Controller do not mean the user can read the SSH password; yet an authorized job executes actions using **the job's credential and playbook code**. A workflow with an approval node still needs policy ensuring approvers cannot rubber-stamp their own changes.

## 3. Building blocks of RBAC

### 3.1. User, Team, and Organization

- **User:** an authenticated user identity. Depending on version and integration, it may come from an identity provider or be managed internally.
- **Team:** a group of users sharing responsibilities. Assigning permissions to teams cuts down per-user grants and simplifies offboarding.
- **Organization:** administrative scope grouping a unit's resources and teams. It helps separate privileges, yet should not be treated by default as an absolute isolation boundary for all data or execution nodes.
- **Service account / API identity:** an identity used by CI/CD or other automation; requires a clear owner, purpose, scope, secret storage, and token lifecycle.

Example:

~~~text
Organization: Platform Operations
  Teams:
    platform-viewers
    staging-operators
    production-operators
    platform-resource-admins

Organization: Network Operations
  Teams:
    network-viewers
    network-operators
    network-resource-admins
~~~

These names are illustrative. Policy must define who belongs to which team and which resources belong to which scope, never granting system-wide admin merely because someone is a technical lead.

### 3.2. Resource and Role Assignment

Resources in AWX/Controller can include:

| Resource | Function | Risk when over-provisioned |
| --- | --- | --- |
| **Project** | Links and syncs playbook/role code from SCM | Running unreviewed code or swapping repositories/revisions |
| **Inventory** | Defines hosts, groups, variables, dynamic sources | Hitting production by mistake or altering target variables |
| **Credential** | Supplies auth to machines, APIs, Vault | Leveraging strong privileges to affect target systems |
| **Execution Environment** | Supplies runtime/collections/dependencies | Running untrusted images or mismatched versions |
| **Job Template** | Defines playbook and inputs for a job | Running sensitive tasks or altering limits/extra vars |
| **Workflow Job Template** | Chains jobs, conditions, and approvals | Bypassing test gates or invoking out-of-scope jobs |
| **Schedule** | Auto-launches at scheduled times | Running outside change windows or continuing after creator offboarding |
| **Notification** | Sends events/results to external systems | Leaking metadata and logs to unintended channels |
| **Organization / Team** | Governs user groups and resources | Propagating broad privileges to many objects |

A role is generally assigned **to a principal on a resource** or within a defined scope. Exact role names and permission actions can vary across AWX, Automation Controller, and newer AAP versions with centralized identity/gateways. Never assume identically named roles carry identical permissions everywhere.

## 4. Three operator personas and their scopes

### 4.1. Viewer (*Read-only*)

Primary need: track which jobs ran, `successful`/`failed` results, changed host counts, timestamps, launchers, and permitted evidence.

**Should have:** read permission on the specific Job Templates, Jobs, Inventories, or Projects being monitored; access to dashboards/logs protected per role and policy.

**Should not have:** Execute permission unless required; editing variables/inventories/SCM, managing credentials, altering workflows, or granting permissions to others.

**Note:** reading job history or output **can still expose sensitive data** if playbooks write plaintext, `debug` prints secrets, output leaks tokens, or logs contain internal hostnames/IPs. Therefore, never assume `Read` is completely risk-free.

### 4.2. Operator (*Execute*)

Primary need: launch one or more **administrator-standardized Job Templates** using the organization's approved inventories, credentials, and EEs.

**Should have:** Execute/Launch on specific templates; job status visibility per policy; host limits or survey selection **only when vetted**.

**Should not have:** editing Projects/SCM, swapping Machine Credentials, picking other production inventories, changing EEs, or altering playbook content without review.

**Note:** Execute permission means **triggering the job's capabilities**, not just clicking a button. If a job deletes data or uses a domain-admin credential, an Execute user can trigger that impact without knowing the password. Thus combine RBAC with **least-privilege target credentials** and playbook logic reviews.

### 4.3. Resource / Organization Administrator

Primary need: create and maintain Projects, Inventories, Job Templates, workflows, schedules, team access, and related settings within **the assigned scope**.

**Should have:** explicit management rights over resources belonging to the services/organization they own, accompanied by review and audit duties.

**Should not have by default:** rights to administer every Organization or platform, manage all credentials, alter global auth backends, or disable production controls.

**Note:** distinguish **Resource Admin**, **Organization Admin**, and **System/Platform Administrator**. Their scopes and inheritance rules differ by version and are not interchangeable.

### 4.4. Platform Administrator (*System/Platform Administrator*)

The broadest scope generally covers system-wide settings, auth policies, platform-level user/role assignments, connections, installations, and global resources. Grant only to a small set of controlled operational accounts protected by MFA/SSO, break-glass procedures, and proper auditing.

Never use a platform admin account as the credential for routine pipelines, and never treat "needs to run one template" as a reason to grant system admin.

## 5. Reference permission matrix

This is a **desired policy matrix**, not guaranteed built-in role names across every AWX/AAP release.

| Action | Viewer | Staging operator | Production operator | Resource admin | Platform admin |
| --- | :---: | :---: | :---: | :---: | :---: |
| View permitted jobs/logs | Yes | Yes | Yes | Yes | Scoped yes |
| Launch staging verification template | No | Yes | As needed | If delegated | Per policy |
| Launch production change template | No | No | Yes, after gate | Only if delegated | Only via procedure |
| Change inventory/limit out of scope | No | No | No | Only within managed scope | Yes, audited |
| Edit playbooks in Git | Not via Controller RBAC | Not via Controller RBAC | Not via Controller RBAC | Per separate Git permissions | Per separate Git permissions |
| Edit Project / Job Template | No | No | No | Yes within scope | Per duties |
| Grant / edit credentials | No | No | No | Only assigned objects | Per policy |
| Assign team permissions | No | No | No | Within permitted scope | Platform scope |
| Change global identity settings | No | No | No | Usually no | Yes |

**Two critical points not to miss:**

1. The row "Edit playbooks in Git" **is not controlled by AWX/Controller RBAC alone**. Git repositories enforce their own access and review controls. If someone holding only Execute can push to a branch auto-synced by a Project, they can alter the executed code.
2. Log visibility and credential usage can derive from **multiple inherited roles, teams, and assignments**. Always evaluate **effective permissions** across all grants rather than checking a single direct role.

## 6. Designing staging vs. production separation

A practical policy separates two boundaries:

- **Environment boundary:** staging differs from production in hosts, secrets, deploy groups, and gates.
- **Functional boundary:** viewing jobs, running approved jobs, and configuring jobs are distinct roles.

Conceptual diagram:

~~~text
                 SSO / Identity Provider
                           |
                           v
                       Users/Teams
                           |
          +----------------+-----------------+
          |                |                 |
          v                v                 v
      Viewers       Staging Operators   Production Operators
          |                |                 |
          |           Execute only      Execute only,
          |           staging jobs      after approval
          |                |                 |
          v                v                 v
      Read Jobs       Staging Templates  Production Templates
                         |                 |
                  Staging Inventory    Prod Inventory
                  Staging Credential   Prod Credential
                         |                 |
                         +---------+-------+
                                   |
                             Reviewed Project
                             Pinned EE image
                                   |
                              Managed Hosts

     Resource Admins: maintain a scoped set of templates/inventories
     Platform Admins: administer platform, never used for routine CI
~~~

**You do not always need two separate Controllers** just because you have two environments: one Controller can manage separate Inventories, Job Templates, and roles. However, for strict isolation requirements, organizations may deploy separate instances/tenants or control planes. Decide based on threat model, org structure, account compromise blast radius, and compliance rules.

### 6.1. Partitioning resources

| Resource | Staging | Production |
| --- | --- | --- |
| Project | Same repo, reviewed revision | Same revision promoted forward |
| Inventory | `web-staging` | `web-production` |
| Credential | `ssh-staging`, staging secrets | `ssh-production`, production secrets |
| EE | Tested image/digest | Same approved image/digest |
| Apply template | `Apply Web - Staging` | `Apply Web - Production` |
| Verify template | `Verify Web - Staging` | `Verify Web - Production` |
| Execute role | Team staging-operators | Team production-operators |
| Approval | Per lab process | Gated by authorized approvers |

Never use an `all` inventory and let operators pass arbitrary `--limit` values as environment separation. If a Job Template can reach every host, limit is merely **a selector field**, not a hard security boundary if launchers can alter it.

## 7. Simulated practice: three account types and two Job Templates

Suppose an operations team manages a sample web service. Two jobs:

- `Verify Web - Staging`: read-only check of Nginx status and HTTP health; Viewers may read results, Staging Operators may launch.
- `Apply Web - Production`: modifies web configuration on production hosts; only Production Operators may launch **after** an approval gate.

### 7.1. Minimal Ansible repository

~~~text
web-automation/
├── playbooks/
│   ├── verify-web.yml
│   └── configure-web.yml
├── inventories/
│   ├── staging/hosts.yml
│   └── production/hosts.yml
└── requirements.yml
~~~

Example staging inventory in `inventories/staging/hosts.yml`:

~~~yaml
---
all:
  children:
    web_servers:
      hosts:
        web-stage01.example.invalid:
          ansible_host: 192.0.2.41
        web-stage02.example.invalid:
          ansible_host: 192.0.2.42
~~~

`192.0.2.0/24` addresses and `.invalid` domains are documentation placeholders. Substitute real authorized lab hosts; never use these examples against production.

### 7.2. Read-only playbook for testing Execute rights

~~~yaml
# playbooks/verify-web.yml
---
- name: Check web service status in lab
  hosts: web_servers
  gather_facts: false

  tasks:
    - name: Gather service status
      ansible.builtin.service_facts:

    - name: Confirm Nginx is running
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - "ansible_facts.services['nginx.service'].state == 'running'"
        fail_msg: "Nginx is not running"

    - name: Check local HTTP health endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: true
        timeout: 5
      register: health
      changed_when: false
      retries: 3
      delay: 3
      until: >-
        (health.status | default(0)) == 200 and
        (health.content | default('') | trim) == 'ready'
~~~

This playbook **assumes** Nginx runs on systemd Linux on port 8080 with an endpoint returning `ready`. It neither installs nor configures the service. For Windows or network OS targets, swap in platform-appropriate modules; do not assume `service_facts` or `uri` works on every managed node.

This makes a safer Execute-test template than one that deletes files or alters networking. Still, a read-only check uses network reachability and credentials, so run it only in authorized labs with access-controlled visibility.

### 7.3. An apply playbook illustrating privilege differences

~~~yaml
# playbooks/configure-web.yml
---
- name: Ensure web configuration marker file is deployed
  hosts: web_servers
  become: true
  gather_facts: false
  serial: 1

  tasks:
    - name: Create config metadata directory
      ansible.builtin.file:
        path: /etc/web-automation
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Write revision provided by inventory or pipeline
      ansible.builtin.copy:
        dest: /etc/web-automation/revision
        content: "{{ configuration_revision }}\n"
        owner: root
        group: root
        mode: "0644"
~~~

This snippet illustrates **host file-write privileges** without configuring real Nginx. Running it requires defining `configuration_revision`, a credential with `become` rights, and a suitable Linux host. In production workflows, pull revision from a verified commit, validate type/length, and run post-checks. Someone holding only Execute on `Verify Web` **needs no launch rights** on this apply playbook.

**Security lesson:** hiding a password from operators **does not render a credential harmless**. If an operator can create/edit Job Templates or alter a Project to run a different playbook, they can leverage the host privileges held by that credential.

### 7.4. Assigning permissions via version-appropriate UI

In an AWX/Controller lab, follow these **conceptual** steps:

1. Create the target Organization; connect SSO or create approved test accounts.
2. Create three Teams: `web-viewers`, `web-staging-operators`, and `web-resource-admins`.
3. Create the Project pointing to the test repository, Inventory `web-staging`, a lab Machine Credential, and a tested EE.
4. Create Job Template `Verify Web - Staging` pointing to `playbooks/verify-web.yml` with staging inventory and credential.
5. Grant Team `web-viewers` **read-only access** to permitted results/resources.
6. Grant Team `web-staging-operators` **Execute/Launch on the verify Job Template**, without granting Edit Project or inventory/credential management rights.
7. Grant Team `web-resource-admins` **scoped** admin rights to maintain assigned staging Projects/Job Templates, avoiding system administrator unless truly required.
8. Log in as each persona to test both permitted actions **and** denied actions.

Permission screens may be labeled **Roles**, **Access**, **Users/Teams**, or **Role Assignments**, varying across AWX/Controller/AAP gateway. Select roles based on **the exact permissions and scope displayed in your live install**, never guessing menu positions or default labels.

## 8. Permission test matrix: test denials as well as grants

An RBAC policy is verified only when covered by **positive tests** and **negative tests**. Lab example:

| Test case | Viewer | Staging operator | Staging resource admin |
| --- | --- | --- | --- |
| Log in with own identity | Allow | Allow | Allow |
| View Jobs for `Verify Web - Staging` in scope | Allow | Allow | Allow |
| Launch `Verify Web - Staging` | **Deny** | Allow | Allow if delegated |
| Edit Git Project URL/revision in Controller | **Deny** | **Deny** | Allow within scope |
| Edit Inventory source / host vars | **Deny** | **Deny** | Only if delegated |
| View plaintext Machine Credential | **Deny** | **Deny** | Not permitted by default |
| Create arbitrary Job Template using strong credential | **Deny** | **Deny** | Requires separate policy |
| Launch `Apply Web - Production` | **Deny** | **Deny** | **Deny** if staging-only admin |
| Grant System/Platform Admin role | **Deny** | **Deny** | **Deny** |

"Allow" cells reflect **expectations after assigning proper roles**, not AWX/AAP defaults. Never widen a user's permissions merely to make a failing test pass; fix the role/scope to match approved policy.

### 8.1. Manual testing flow

1. Log in as viewer: open a permitted Job page and read results; attempt launching verify and confirm denial.
2. Log in as operator: launch verify-only in lab and record Job ID; attempt editing Inventory, Project, and Credential and confirm denial.
3. Log in as resource admin: edit one property on an **in-scope lab resource**, confirm audit entry; verify out-of-scope grants fail.
4. Log in as a user in another Team: confirm no visibility into sensitive data/Jobs of other orgs unless policy allows.
5. Test a user belonging to **two Teams**; verify combined effective permissions do not exceed intent.
6. After revoking a membership/role, confirm prior actions fail, including via API and active sessions/tokens per version behavior.

**Never test permissions by launching a Job Template capable of deleting live data.** Use read-only test templates, lab environments, or dedicated RBAC test resources. For API tests, never send mutating requests to production just to see whether an error comes back.

### 8.2. Testing via API

The UI is not the only entry point. A user missing a Launch button in the UI might still try calling the API with a token. The system must **enforce permissions server-side**.

Conceptual example using a **read-only** endpoint and a test account token:

~~~bash
# Illustrative path for deployments supporting /api/v2.
# Actual endpoint depends on AWX/AAP/gateway version.
# Supply USER_TOKEN via secret manager; never print tokens in logs.
curl --silent --show-error \
  --header "Authorization: Bearer $USER_TOKEN" \
  "https://controller.example.invalid/api/v2/job_templates/42/"
~~~

ID `42` and `.invalid` hostnames are placeholders. Being able to read template metadata when a role allows **does not imply** Execute permission. To test denials on side-effect actions, use a **verify-only lab Job Template** and isolated test accounts/roles, recording HTTP status, response, and audit ID. Also note APIs may return `403`, `404`, or other responses when hiding unauthorized resources; the core check is **unauthorized action was blocked**, not expecting one rigid HTTP status code.

## 9. Five indirect privilege escalation paths to audit

### 9.1. Editing source code while holding only Execute in Controller

An Operator barred from editing a Job Template can push code to the branch auto-synced by its Project. They swap a benign task for one calling sensitive APIs or reading files accessible to the Job's credential.

**Mitigation:** protect Git branches, require pull request reviews, pin revisions for production, separate SCM write rights from launch rights, and monitor Project syncs. Controller RBAC **does not automatically protect Git repositories**.

### 9.2. Picking a different Inventory or overriding launch-time variables

A Job Template defaults to staging Inventory, yet launchers are allowed to swap Inventory or enter arbitrary `extra_vars`; the playbook uses those variables to choose hosts, URLs, file paths, or `state: absent`.

**Mitigation:** enable only necessary prompts/surveys, validate inputs with `assert`/argument specs, lock or constrain inventories, separate production templates, and never treat `--limit` as a standalone security boundary.

### 9.3. Attaching overly powerful credentials to jobs taking flexible inputs

A Machine Credential with broad `sudo` or a high-privilege Windows account attached to a Job Template can execute user-influenced commands.

**Mitigation:** scope target host rights on credentials, use dedicated service accounts, constrain runnable playbooks/roles, review templates, and sanitize inputs. Credential objects mask passwords yet **cannot restrict what actions the target OS account itself is permitted to perform**.

### 9.4. Editing Workflows, Schedules, or Notifications

Someone barred from running production directly can edit a workflow or schedule wired to a production template, achieving equivalent impact indirectly.

**Mitigation:** review edit rights on Workflow Job Templates and Schedules, protect approval nodes, and restrict who can modify execution graphs. Lock down Notification endpoints too, since job logs/metadata could be exfiltrated to unwanted destinations.

### 9.5. Using untrusted Execution Environments or plugins

An EE image containing custom code (collections, callbacks, dependencies) gains access to injected secrets and network paths during job execution. If users can swap image registries/tags freely, the same playbook executes different code.

**Mitigation:** pin EE image digests, enforce trusted registries, lock down EE edits, review collections/plugins, and promote identical tested images from staging to production.

**Conclusion:** RBAC audits must examine **indirect permission paths across Projects, Inventories, Credentials, Job Templates, Workflows, Schedules, EEs, Git, and API tokens**.

## 10. Permissions for Credentials and Ansible Vault

Authentication data is especially sensitive. In typical AWX/Controller workflows:

- Admins permitted to create/grant credentials within scope may never need to view plaintext secrets again after saving.
- Users launching a pre-configured template can **exercise the credential's capability** through the job without receiving the raw password.
- Any job executing tasks controlled by the launcher or code editor must be treated as capable of exercising that credential's full reach.
- Vault Credentials (or product-supported Vault password inputs) decrypt `!vault` values or encrypted files at runtime, yet do not replace `no_log` and log controls.

Example secret task in a playbook:

~~~yaml
- name: Render config file containing token in authorized location
  ansible.builtin.template:
    src: templates/widget-secrets.ini.j2
    dest: /etc/widget/secrets.ini
    owner: root
    group: widget
    mode: "0640"
  no_log: true
~~~

This is an illustrative Linux task assuming the `widget` group and directories/roles/templates already exist. `no_log: true` reduces task output leaks, **yet cannot stop leaks** via target applications, output files, custom callbacks, backups, EEs, or users able to modify playbook code.

### 10.1. Secret access principles

| Persona | Should be granted | Should not be granted |
| --- | --- | --- |
| Viewer | Operational job status/metadata | Credential values or secrets via job logs |
| Operator | Execute on vetted templates | Swapping credentials or picking arbitrary prod secrets |
| Credential manager | Managing assigned credentials | Broad edit rights over all projects/jobs unless needed |
| Production approver | Reviewing evidence and approving | Root/Domain Admin passwords just to approve |
| CI service account | Calling exact environment workflows/templates | System admin or unmonitored long-lived tokens |

Credential permissions must never be evaluated apart from who controls **code** and **job inputs**. If someone can edit a Project running with strong credentials, audit that right on par with direct access to target systems.

## 11. RBAC in CI/CD: who runs, who approves?

A configuration rollout flow may look like:

~~~text
Developer edits playbook via pull request
                  |
                  v
           Code review / lint
                  |
                  v
            Staging Apply Job
                  |
                  v
            Staging Verify Job
                  |
              PASS ?
               / \
             No   Yes
             |     |
             v     v
           Stop  Production Approval
                         |
                         v
                  Prod Pre-check Job
                         |
                         v
                  Prod Canary Job
                         |
                         v
                  Post-check / rollout
~~~

Role separation:

1. **Developer** updates Git via PR/review; this grants zero rights to launch production.
2. **Staging operator / CI account** holds Execute on required staging templates.
3. **Approver** inspects staging evidence, change scope, and rollback plan to authorize production; does not automatically gain credential edit rights.
4. **Production operator / CI account** launches approved production templates in canary/batch scope.
5. **Resource admin** maintains templates/workflows in scope, while **platform admin** manages platform settings and broad permissions under separate audits.

**An approval node alone does not prove separation of duties.** If the workflow launcher can edit the approval node, self-approve, or swap credentials, enforce additional permission, policy, or independent approval controls. How workflow approvals/RBAC behave varies by version, so test that exact scenario.

### 11.1. Pipeline API tokens

CI/CD tokens must:

- Belong to dedicated identities with clear owners and purposes.
- Hold Execute rights strictly on permitted templates/workflows and read status as needed.
- Live in secret managers or protected CI variables; never commit to Git.
- Have bounded lifetimes/rotation schedules and revocation procedures.
- Lack permission to edit Projects, Credentials, RBAC, identity backends, or out-of-scope production inventories.

An API returning HTTP 2xx when **creating a launch request** does not mean the Job succeeded. Pipelines must poll **the Job ID until terminal status** and verify application/network post-checks.

## 12. Requesting, verifying, and auditing permissions

Organizations can track access requests inside change management or IAM tools:

~~~yaml
# Illustrative access-record metadata; NOT AWX/AAP role import syntax
access_request:
  principal: "team:web-staging-operators"
  resource_type: job_template
  resource_name: "Verify Web - Staging"
  requested_action: execute
  environment: staging
  business_owner: "web-platform"
  approver: "web-platform-lead"
  justification: "Post-release verification on staging"
  review_cadence: quarterly
~~~

When approving access, record:

- **Principal:** which user or team receives access?
- **Resource and scope:** which resource/organization and environment?
- **Action/role:** read, launch, use, modify, or administer?
- **Justification and owner:** which duty requires this permission?
- **Approver:** independent and authorized approver?
- **Timestamps:** effective date, expiration if temporary, review cadence.
- **Evidence:** positive/negative test results and audit events.

Do not save just a single role-assignment screenshot. Maintain visibility into a user's **effective permissions** summed across all teams and roles.

### 12.1. Events to audit

| Activity | Why track it |
| --- | --- |
| User logins and auth failures | Detect anomalous access |
| Team membership additions/removals | Permissions can shift indirectly |
| Role assignment grants/revocations | Identify who granted or removed access |
| Project / SCM URL / branch edits | Can swap executed code |
| Inventory / variable / source edits | Can alter host scope and inputs |
| Credential or secret-source edits | Affects target system/API reach |
| Job/Workflow Template, Schedule edits | Can change job power or run timings |
| EE image / registry edits | Can swap dependencies or runtime code |
| Job Launch/Cancel, approval actions | Correlate actor, timestamp, and outcome |
| API token creation/revocation | Govern automation credential lifecycles |

AWX/AAP offers job history and admin audit tools depending on version, yet **does not automatically** retain everything forever or ship to your SIEM by default. Design retention, SIEM forwarding, and log protection per organizational rules.

## 13. Onboarding, role transfers, and offboarding

### 13.1. Initial access provisioning

1. Verify the person's duties and required environments.
2. Assign via functional Teams rather than individual direct grants when policy allows.
3. Pick the narrowest role fulfilling the job; avoid granting Admin to fix missing Execute.
4. Run positive and negative tests with an equivalent test account.
5. Record approver, justification, owner, and review date.

### 13.2. Role changes

When a staging operator moves to production:

- Do not just **add** the production Team; re-evaluate staging Team membership and obsolete direct grants.
- Check remaining inherited permissions or Role Assignments.
- Review API tokens, schedules, and related credentials.
- Re-test allow/deny cases against the new effective permissions.

### 13.3. Leaving the team or offboarding

Revoke Team memberships, role assignments, sessions/tokens via product mechanisms alongside SCM/SSO/secret manager permissions. Check whether the account owns active Schedules, webhooks, or automation jobs requiring handover; avoid breaking production automation without a transition plan.

**Revoking one role does not automatically sever all access** if the identity still holds API tokens, access via another team, or external credentials outside Controller. Follow a cross-system checklist.

## 14. Common RBAC troubleshooting issues

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| Viewer cannot see a needed Job | Missing Read role in right scope, or job belongs to another resource | Check organization, template, inventory, and role assignments |
| Operator sees template yet cannot launch | Holds Read without Execute, or lacks prerequisite permission | Inspect actual roles and template/credential settings |
| Operator accidentally launches production | Misassigned role, prompted inventory, or overly broad workflow | Narrow assignments/prompts; trace indirect paths |
| UI denies user yet API still succeeds | Wrong assumption about effective permissions or endpoints | Test server-side and audit; check tokens and team roles |
| Execute-only user alters job code | Indirect Git/Project/Workflow edit rights | Audit SCM permissions, Project sync, template edit rights |
| User retains access after direct role removal | Permissions inherited from another Team/Organization | Evaluate full effective permissions |
| Job fails with `permission denied` on host | Credential/SSH user lacks OS privileges on target node | Separate Controller RBAC errors from host `become`/sudo/WinRM errors |
| Job succeeds yet log leaks secrets | Playbook prints sensitive vars, callback logs, broad Read access | Fix task, `no_log`, log policies, and viewer scope |
| Role menus differ from old tutorials | Different AAP/gateway UI version | Follow exact release docs and role-assignment model |
| CI gets HTTP 2xx yet pipeline fails | API only queued launch; job or post-check failed | Poll Job ID to terminal status and verify health |
| Workflow approval can be bypassed | Edit workflow rights, direct node launch, lax policy | Audit bypass paths and direct template permissions |
| Schedule keeps running after offboarding | Schedule bound to service identity or unhanded-over config | Audit owners, tokens, runtime rights, and schedules |

**Diagnostic tip:** always identify **principal**, **role assignment**, **resource**, **action**, and **invocation channel** (UI/API/Schedule/Workflow). Then separate **AWX/Controller permission errors** from **target-host auth/OS privilege errors** and **EE dependency errors**.

## 15. Real-world scenario: Execute rights turned into production control

An enterprise manages 60 Linux hosts and several network devices. Team `web-operators` holds Execute on Job Template `Deploy Web`, whose Machine Credential has `sudo` on production. For flexibility, the template enables arbitrary `extra_vars` and tracks Project branch `main`.

An operator lacking template Edit rights still has direct push rights to `main`. They add a task writing a sensitive config file, then launch the template. Although AWX/Controller never displays the SSH password, the job runs with the privileged credential and executes the new task. This is a **systemic design flaw**, not merely a role-screen issue.

### 15.1. Analysis

| Component | Flaw |
| --- | --- |
| Git | Allows unreviewed pushes to a branch deployed to production |
| Project | Syncs a mutable branch without pinning approved commits |
| Job Template | Allows more input flexibility than needed |
| Credential | Broad `sudo` across all of production |
| RBAC | Governs launch without considering control over launched code |
| Pipeline | Lacks staging/post-check/independent approval gates |

### 15.2. Improved design

1. Protect Git branches, require PR/review, pin production execution revisions.
2. Split Job Templates by purpose: verify-only, staging apply, production apply; separate Inventories and Credentials.
3. Grant Execute only to Teams needing **that exact template**; withhold Edit on Projects, Inventories, or Workflows unless required.
4. Restrict surveys/prompts and validate Jinja2/input variables with `assert` or argument specs.
5. Minimize Machine Credential OS rights on hosts using dedicated service accounts and tight sudo/WinRM rules.
6. Enforce staging validation, approvals, and canary/serial production; check app health, services, and user paths post-job.
7. Enable/collect audits on Project syncs, role assignments, job launches, workflow approvals, and resource edits.

Intended result: operators still accomplish **legitimate work**, yet cannot turn an approved template into arbitrary code execution on production.

## 16. Pre-rollout RBAC design checklist

### 16.1. Identity and group policy

- Every person has an individual identity with MFA/SSO per policy.
- Teams are named by duty and environment; no shared admin accounts.
- Owners and approvers documented for critical Teams/roles.
- CI service accounts/tokens separated from human accounts.
- Revocation and schedule-handover procedures established.

### 16.2. Resource policy

- Project source/branch/revision reviewed and protected from arbitrary edits.
- Staging/production inventories strictly separated; dynamic source updates controlled.
- Machine/Cloud/Vault Credentials access-controlled individually, never broadly shared.
- EE images come from trusted registries with environment-appropriate versions/digests.
- Job Templates align playbooks, inventories, limits, and inputs with operator duties.
- Workflows and Approvals guarded against edits and direct-launch bypasses.
- Schedules and Webhooks treated as real launch vectors, never harmless side settings.

### 16.3. Operational policy

- Viewers see only required data and redacted/protected logs.
- Operators Execute only standardized jobs.
- Resource admins manage only assigned scopes; platform admins strictly limited.
- Positive/negative permissions verified via UI and API in lab.
- Effective permissions audited for users in multiple Teams.
- Audit event capture/retention configured with periodic access reviews.
- Re-assess execution risk whenever roles, tokens, Git rules, or EEs change.

## 17. Practice exercises

1. **Diagram an RBAC model.** With two Organizations `Platform` and `Network`, diagram Users, Teams, Projects, Inventories, Credentials, and Job Templates. Draw Execute and Read grants per resource.
2. **Build a permission matrix.** Cover Viewer, Staging Operator, Production Operator, and Resource Admin. Define who can view Jobs, launch staging, launch production, edit Projects, edit Credentials, and assign roles.
3. **Lab configuration.** Create a verify-only Job Template over mock hosts; grant Viewer Read and Operator Execute. Log in as each account and record positive/negative test results.
4. **Audit indirect permissions.** Put one user into two Teams (one holding Read, the other Execute). Determine **effective permissions** and explain why inspecting only one role is insufficient.
5. **Test Git policy.** Simulate a user with Execute plus push rights to a Project branch. Describe the escalation path and show how branch protection/commit pinning blocks the risk.
6. **Review surveys.** Design a Job Template with `target_environment` and `dry_run`. Decide which inputs operators may change and how to constrain/validate them against unintended production runs.
7. **Safe API test.** Use two test tokens holding Read and Execute on a verify-only template; record allowed/denied actions against your version's API.
8. **Onboarding/offboarding.** Write a grant/revocation checklist for someone moving from staging to production covering Teams, direct roles, API tokens, Schedules, Git, SSO, and credentials.
9. **Workflow design.** Sketch `staging apply → verify → approval → production canary → post-check`. Label who can run, approve, and edit each node.
10. **Security review.** Inspect a hypothetical playbook printing `db_password` via `debug`; explain why a Viewer reading logs exposes secrets and propose fixes at the proper layers.

## 18. Self-check questions

**Q:** What is the core difference between a Viewer and an Operator?

**A:** A Viewer primarily views data/jobs in granted scope; an Operator can **launch an authorized Job Template**. Execute rights can modify live managed nodes, so code, credentials, and inputs must be protected.

**Q:** Does holding Execute mean knowing the Machine Credential password?

**A:** Not necessarily. The platform can inject credentials during execution without displaying plaintext. However, anyone able to control sensitive code or inputs can leverage **the credential's capabilities**, requiring least privilege and SCM controls.

**Q:** Is a Resource Admin a System Administrator?

**A:** Not by default. Resource Admins hold rights on specific resources or scopes; System/Platform Administrators hold broader administrative control depending on product and version.

**Q:** Why might revoking a user's direct role still leave them with access?

**A:** They may still receive permissions through Teams, Organizations, other roles, or external tokens/identities. Evaluate **effective permissions** across all paths.

**Q:** When a job fails with `permission denied` on a Linux host, must you add more roles in AWX/Controller?

**A:** No. The error may lie in the SSH user, `sudo/become`, filesystem permissions, or network on the managed node. Distinguish orchestration-layer permissions from execution-layer permissions before making changes.

**Q:** What risk arises if an Execute-only user can push to a production Project's Git branch?

**A:** They can swap the playbook executed under privileged credentials, creating an indirect privilege escalation path. Enforce branch protection, reviews, pinned revisions, and restricted runner privileges.

**Q:** Why must negative tests also run via API?

**A:** Hiding a button in the UI does not prove the server blocks the request. APIs and other launch channels must enforce the same RBAC policy; controlled testing catches over-privileged grants.

**Q:** If a workflow includes an approval node, can role separation be skipped?

**A:** No. Audit workflow edit rights, approver rights, direct launch rights on production child jobs, and self-approval policies.

**Key takeaway:** RBAC in AWX and Automation Controller must be designed across **identity × action × resource × scope**. **Viewers only read**, **Operators run standardized jobs**, **Resource Admins administer within scope**, and **Platform Admins stay tightly restricted**. Never judge permissions from a single UI screen: inspect Git, Projects, Inventories, Credentials, EEs, Workflows, APIs, and managed-node privileges together, and verify with both allow and deny tests before production rollout.
