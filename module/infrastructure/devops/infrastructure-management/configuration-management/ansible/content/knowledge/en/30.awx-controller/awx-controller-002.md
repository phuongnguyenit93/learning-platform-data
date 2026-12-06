# Organizing Organizations, Teams, and Users in AWX / Automation Controller

## 1. Why organizational structure matters in infrastructure automation

Ansible can manage inventories, SSH/WinRM connections, playbooks, roles, collections, and Jinja2 variables to configure many machines consistently. However, when multiple engineers share an automation deployment platform, the challenge is not just **having a working playbook**: who can view production inventory, who can edit job templates, who has permission to run playbooks with powerful credentials, who can grant additional access, and who is accountable when a job fails?

**AWX** is the open-source upstream project providing a web UI, REST API, scheduler, and access control (RBAC) for Ansible. **Automation Controller** is the execution orchestration component in **Red Hat Ansible Automation Platform (AAP)**; identity management and UI details may vary by AAP version. This lesson focuses on three foundational objects:

- **Organization:** logical administrative boundary for a set of users, teams, projects, inventories, and automation resources.
- **Team:** a group of members belonging to one organization, enabling permissions to be granted to an entire group rather than individually.
- **User:** login identity (human or technical identity per policy) with direct permissions and/or permissions inherited through teams.

These three objects combine with **role-based access control (RBAC)** to turn the policy of "which group can do what to which resource" into a platform configuration that can be managed, audited, and revoked. The goal is **least privilege**: granting only necessary permissions, in the right scope, for the right duration.

**After this lesson, you will be able to** design organizations/teams/users for two operations groups, explain the difference between membership and resource permissions, assign Execute/Use/Read/Admin roles appropriately, operate via the AWX UI or AAP 2.6, understand constraints when automating via API/collections, verify effective permissions, and build onboarding/offboarding processes.

> **Version scope:** AWX guidance is based on AWX community 24.6.1 documentation; the Red Hat AAP section uses AAP **2.6** documentation. Tab names, APIs, and roles may differ across installations or after upgrades. Always check the documentation for the exact running version before changing production permissions.

## 2. The three objects and their relationships

| Object | Purpose | Relationship | Avoid misunderstanding |
| --- | --- | --- | --- |
| `Organization` | Partition resource and permission administration by unit/operational context. | Contains/scopes teams and many automation objects like projects and inventories. | Does not automatically create network/VM isolation zones or completely separate execution infrastructure. |
| `Team` | Group users with shared responsibilities to inherit permissions. | Each team belongs to **one** organization; an organization has multiple teams. | Being a team member **does not automatically** mean being able to run every template. |
| `User` | Identity performing actions in the UI/API. | Can hold memberships and roles at scopes allowed by the system. | User existence does not imply read, run, or edit rights on resources. |
| `Resource` | Protected objects such as projects, inventories, job templates, credentials, workflows. | Can have role grants assigned to users/teams. | Being able to "view a credential" or "Use credential" does not mean viewing the secret value. |
| `Role / assignment` | A set of permissions applied at system/organization/team/resource scope. | Assigned directly to a user or to a team for member inheritance. | An RBAC role is **not** an Ansible role in a repository's `roles/` directory. |

Example structure for a payment application administration group:

```mermaid
flowchart TD
    P["AWX / Automation Platform"]
    P --> O1["Organization: payments"]
    P --> O2["Organization: analytics"]
    O1 --> T1["Team: payments-ops"]
    O1 --> T2["Team: payments-developers"]
    O1 --> T3["Team: payments-auditors"]
    O2 --> T4["Team: analytics-ops"]
    T1 --> U1["User: ops1"]
    T2 --> U2["User: dev1"]
    T3 --> U3["User: audit1"]
    O1 --> R["Projects / Inventories / Templates / Credentials"]
    T1 -. "Execute / Use / role-based administration" .-> R
    T2 -. "Execute lab template" .-> R
    T3 -. "Read / Auditor" .-> R
```

The diagram shows **logical relationships**, not automatic permission bindings. Creating team `payments-ops` does not yet grant the team access to inventory `payments-prod`; an administrator must **assign the appropriate resource roles**. A user can also be granted roles **directly** in addition to team-inherited permissions, so determining effective permissions requires checking both sources.

In AAP 2.6, there is a critical detail: **adding a user to a team does not automatically make that user a member of the team's parent organization**. Certain organization-level operations (such as creating resources in an organization) require explicit organization membership, even if the user already inherits roles through a team. Verify both membership types when encountering a "has team role but still denied creating resource" error.

## 3. Distinguishing RBAC from using an Ansible role in a playbook

The word `role` appears in two completely different places:

**Ansible role (automation content):** a set of `tasks/`, `handlers/`, `templates/`, `defaults/` implementing configuration logic. For example, role `nginx_baseline` uses `ansible.builtin.template` and `ansible.builtin.service` to keep Nginx in the desired state.

**RBAC role (platform permissions):** describes whether a user or team may read, run, edit, or manage an AWX/Controller object. For example, the `Execute` role on job template `Deploy Nginx - staging` lets granted users launch that template without automatically allowing them to edit the template or read credentials.

Two-sided example:

```yaml
# Playbook in Git: uses an Ansible role to execute configuration.
---
- name: Configure webservers
  hosts: webservers
  become: true
  roles:
    - nginx_baseline
```

Meanwhile in AWX/Controller, team `payments-developers` can be granted **Execute** on the job template running this very playbook on staging. A team member can click Launch within their permission scope, yet cannot necessarily edit the Git playbook, modify production inventory, or view the SSH private key.

**Conclusion:** Ansible roles do work *on managed nodes*; RBAC roles control *who can instruct the controller to run automation and interact with administrative resources*.

## 4. Why distinguish AWX from AAP Automation Controller 2.6?

Although general concepts are similar, **where users/teams/organizations are managed differs by product and version**:

| Aspect | AWX community (referencing 24.6.1 user guide) | Red Hat AAP 2.6 |
| --- | --- | --- |
| Management UI | Organizations, Teams, Users menus in AWX UI. | **Unified UI → Access Management → Organizations / Teams / Users**. |
| Identity/membership | AWX manages objects and roles within the AWX system. | **Platform gateway** is the central place managing shared identities/permissions across components. |
| Assigning resource permissions | AWX RBAC, Team Access/User Access, or corresponding permission screens. | Select roles in the right **component context** (e.g., Automation Execution vs Automation Decisions). |
| API for user/team/organization | AWX/controller API, typically under `/api/v2/` for AWX installs. | Prefer **platform gateway API** or Unified UI to keep components synchronized. |
| Upgrade cases | RBAC/API may change across AWX releases. | IAM moved to platform gateway; using legacy controller API may delay sync with components like Event-Driven Ansible. |

AAP 2.6 documentation recommends managing **users, teams, and organizations via Unified UI or platform gateway API** so changes synchronize promptly. Using the legacy automation controller API can cause propagation delays to the Event-Driven Ansible controller and lead to temporary authentication errors for new users/teams. Do not take an AWX `/api/v2/users/` API example and assume it is the primary IAM API to use across all AAP 2.6 setups.

For multi-component AAP 2.6 environments, a role with the same name like `Read` or `Admin` can exist across different resources/components. **You must pick the exact resource and component** when granting permissions; never rely solely on short role names.

## 5. Designing organization boundaries before creating teams

An organization should represent an **administrative scope requiring separation of permissions and responsibilities**, not always a business unit or a single environment. For example:

- Separate `payments` and `analytics` when both teams have independent lifecycles, owners, inventories, and credentials.
- Keep staging and production in **one organization**, while separating inventories/job templates/credentials and roles, when the same platform group is responsible and only per-resource granularity is needed.
- Only split staging/prod into separate organizations when there are clear governance, tenant boundary, or audit requirements. Splitting by organization **does not automatically isolate instance groups, networks, or cloud IAM**.

A structure should specify at least:

| Organization detail | Example for `payments` | Reason |
| --- | --- | --- |
| Stable name | `payments` | Easy to find in UI/API and avoids ambiguity. |
| Description | "Automation for payment services; owner: platform-payments" | Supports onboarding and auditing. |
| Owner / admin group | `payments-platform-owners` | Clarifies who approves permissions and changes. |
| Inventory scope | `payments-staging`, `payments-production` | Separates targets before running jobs. |
| Shared accounts | Dedicated service account and token process | Avoids sharing administrator passwords for CI. |
| Execution environment | Version-controlled image | Ensures consistent collection/module dependencies. |
| Instance group/scheduling | Allowed execution groups | Capacity allocation is not equivalent to RBAC. |

**Naming convention:** use specific, consistent names to make searching/mapping with IdP groups easier, such as `org-payments`, `team-payments-ops`, `jt-payments-staging-deploy`. AWX allows flexible naming depending on version, but an internal convention prevents misassigning permissions when templates share names across different organizations.

Within an organization, a user may belong to multiple teams if they hold multiple duties. This makes permissions the **union** of effective grants. Therefore, avoid creating too many overlapping teams, especially teams holding `Admin` or `Use` on powerful credentials.

## 6. Designing teams around operational capabilities, not people lists

A good team describes **permitted duties**, rather than people's names or short-term staffing rosters.

| Sample team | Duty | Suggested permissions | Should not grant by default |
| --- | --- | --- | --- |
| `payments-owners` | Design, approve, manage resources within org scope. | Organization Admin for a small accountable set; review periodically. | Platform-wide System Administrator. |
| `payments-operators` | Run maintenance jobs and monitor failures. | Execute on approved job templates; Read on appropriate resources. | Admin on all projects/inventories/credentials. |
| `payments-developers` | Run staging deploys and check results. | Execute staging templates, Read needed projects. | Execute production templates if unapproved. |
| `payments-auditors` | Review history, permissions, and changes. | Read/Auditor per audit scope. | Execute or Use credentials unless specifically justified. |
| `payments-ci` (automation identity) | Pipeline launches designated templates. | Token/service identity with Execute on required templates. | System-wide Admin or a departed engineer's personal token. |

A team belongs to an organization, yet **roles are assigned to the team per specific resource**. Adding `dev1` to `payments-developers` does not allow `dev1` to run `jt-payments-staging-deploy` unless that team is granted `Execute` on the template.

**Do not use teams as a substitute for Git source control groups.** Having Execute on a template does not automatically grant permission to merge playbooks; Git, AWX/Controller, and cloud/SSH permissions are independent layers that must align with the change approval workflow.

## 7. Common roles and their proper scopes

The role names below describe common AWX/Controller concepts; exact displayed roles vary by resource and version, so pick from the actual list in the UI/API.

| Role / permission | Example scope | What does it allow? | Risk when over-provisioned |
| --- | --- | --- | --- |
| **System Administrator** | Platform-wide | Broad management of system objects/settings. | Can impact all organizations and the entire platform. |
| **Organization Admin** | One organization | Manage members, teams, and resources within allowed scope. | Can grant broad permissions across many objects in the organization. |
| **Team Admin** | One team | Manage team info and membership per permissions. | Incorrect membership causes unintended permission inheritance. |
| **Member** | Organization or team | Records membership; prerequisite for certain actions. | *Does not* mean permission to Launch every job. |
| **Read** | Project, Inventory, Template... | View metadata/objects within scope. | May expose hostnames, system descriptions, or job outputs containing sensitive data. |
| **Execute** | Job Template/Workflow | Launch the defined automation. | Job may use privileged credentials or alter production. |
| **Use** | Inventory/Credential or supported resource | Use the resource in a job via controller mechanisms. | Can affect systems using credentials without reading secrets. |
| **Update** | Project/inventory source where supported | Sync SCM or inventory sources per permissions. | May pull unintended changes if the source is uncontrolled. |
| **Admin** | A specific Project/Inventory/Template/... | Edit and manage that specific resource. | User could alter targets, parameters, or automation behavior. |
| **Auditor** | System or organization depending on version | View info across audit scope, typically read-only. | Can still access confidential info in logs/metadata. |

**Minimal example:** team `payments-operators` only needs `Execute` on `jt-payments-prod-restart` to run the approved restart procedure; it does not need `Admin` on the job template, `Admin` on the inventory, or `Use` on all production credentials. Execute on a pre-configured template can suffice to launch with the template's linked credential, depending on template settings and the running RBAC version.

**Special scenario:** if a template allows inputting extra variables, limit, inventory, or credentials at launch time, a user with Execute can alter job scope within those allowed prompts. For production job templates, control prompt-on-launch, surveys, allowed variables, inventory limits, and approvals so you do not accidentally create a privilege escalation path.

## 8. Membership and inherited permissions: how are effective permissions calculated?

A user's effective permissions can come from multiple paths:

```mermaid
flowchart LR
    U["User: dev1"] --> M1["Member of org payments"]
    U --> M2["Member of team payments-developers"]
    U --> D["Directly assigned role"]
    M2 --> TR["Role assigned to team"]
    TR --> JT["Execute staging template"]
    D --> R["Read project"]
    M1 --> O["Holds organization membership"]
    JT --> EF["Effective permissions"]
    R --> EF
    O --> EF
```

What to verify when a user cannot perform an expected action:

1. **Identity:** does the user exist, is it enabled, and are they logging in via the right identity provider?
2. **Organization membership:** is the user a member of the right organization, especially on AAP 2.6?
3. **Team membership:** is the user in the right team, and does the team actually belong to the designed organization?
4. **Role assignment:** does the team or user hold the role on the **exact resource ID**?
5. **Component context:** on AAP, was the role chosen under Automation Execution if this is a Controller job template?
6. **Resource readiness:** is the project synced, does the inventory have hosts, and do the credential and execution environment exist?
7. **Launch-time constraints:** does the template have surveys, required variables, inventory limits, or approval/workflow gates?

**Membership is not total permission.** Being a member of `payments` does not guarantee seeing private projects or launching templates without role grants. Conversely, removing a user from a team revokes permissions inherited **from that team**, yet they may still retain **directly assigned roles** or permissions from another team. Offboarding must inspect all assignments, not just one member list.

## 9. Workflow using the AWX community UI

This section applies to **AWX community** with navigation structure close to AWX 24.6.1 documentation. Some button/tab labels change across releases; the focus is on *sequence of actions and permission evidence*, not memorizing button locations.

### 9.1. Preparation before creating permissions

On an authorized AWX lab with admin access, you need:

- List of real users or approved test accounts (e.g., `dev1`, `ops1`, `audit1`).
- Target organization (`payments`) and owner description.
- Existing resources: project `payments-playbooks`, inventory `payments-staging`, job template `jt-payments-staging-deploy`. If missing, create them per the corresponding Project/Inventory/Template lessons.
- Required role list: team `payments-developers` needs Execute on the staging template, team `payments-operators` needs Execute on another ops template, auditor is read-only.
- Admin permissions sufficient to create organizations/teams and grant roles, **not** using a shared system admin account for routine work.

### 9.2. Creating an organization

1. Log in to AWX with a user permitted to create organizations.
2. Open **Organizations** and choose create organization.
3. Enter `Name: payments` and a `Description` stating scope and owner.
4. If the form shows execution environment/instance groups/Galaxy credentials, only select resources verified by the platform team; these settings govern execution, not membership.
5. Save and verify the organization appears in the list.

AWX may create a default organization during installation. **Do not delete or use as a sandbox** a default organization holding production resources. Renaming or deleting an organization can impact linked projects/inventories/roles; follow a dedicated change process.

### 9.3. Creating or verifying users

1. Open **Users** and search by username/email.
2. If managing local users and local creation is allowed, create the user with required info and user type **Normal** when system admin access is unnecessary.
3. If your organization uses SSO/LDAP/OIDC/SAML, verify the identity from the IdP through the integrated mechanism; do not manually create duplicate users or assign local passwords that drift from the identity source.
4. Confirm the user exists before adding to a team or assigning roles.

Never grant **System Administrator** as a quick fix for a resource "permission denied" error. Diagnose specific memberships and roles first.

### 9.4. Creating teams and adding members

1. Open **Teams** and create team `payments-developers`.
2. Select **Organization: payments** and add a description.
3. Create remaining teams per design, such as `payments-operators` and `payments-auditors`.
4. Inside the team, use the version-appropriate **Users/Access** section to add `dev1` to `payments-developers` and `ops1` to `payments-operators`.
5. Review the list: was the user added to the right team, and was anyone added by mistake?

Adding members only establishes a membership relationship. Operators still cannot run job templates until the team receives execution permissions.

### 9.5. Assigning resource permissions to a team

In AWX 24.6.1, permissions on projects, inventories, templates, and other resources can be managed from the resource itself or from the team via **Team Access/Roles/Permissions** screens depending on UI version.

For example:

1. Open `jt-payments-staging-deploy`.
2. Open the **Team Access** section and add team `payments-developers`.
3. Choose the **Execute** role for **that exact job template**.
4. Save and verify the permission appears on the resource.
5. Repeat for `payments-operators` on permitted operational templates.
6. Grant `Read`/`Auditor` to `payments-auditors` within needed scope; do not grant Execute just so they can view logs.

Finally, log in or test under the `dev1` identity: **Launch staging** must succeed, while editing the job template or launching production (if ungranted) must be denied. Looking solely at the admin screen is insufficient to prove RBAC configuration is effective.

## 10. Workflow on Red Hat Ansible Automation Platform 2.6

With **AAP 2.6**, use **Unified UI** or the **platform gateway API** as the source for managing users, teams, and organizations. AWX commands/APIs used for AWX community should not be assumed to write IAM directly into legacy automation controller on AAP 2.6.

### 10.1. Creating an organization and team

1. Log in to AAP with an authorized admin role.
2. Open **Access Management → Organizations** and create organization `payments` with appropriate name/description/settings.
3. Open **Access Management → Teams**, create `payments-developers`, and select organization `payments`.
4. Create `payments-operators` and `payments-auditors` if required by workflow.
5. Verify the teams appear under the right organization, avoiding name collisions with teams in other tenants.

Depending on the platform, the organization form may require or allow assigning execution environments, instance groups, Galaxy credentials, and host limits. These affect execution capacity or quotas, not user permissions.

### 10.2. Creating and adding users to an organization

1. Open **Access Management → Users**, create local users when local identity is allowed by policy; if using an IdP, follow configured provisioning/mapping procedures.
2. Open **Access Management → Organizations → payments → Users** and add `dev1` and `ops1` as **organization members**.
3. Grant **organization admin** only to those who genuinely need to administer organization scope.
4. Check the assigned component role (e.g., Automation Execution) to avoid mistakenly granting an Automation Decisions role.
5. Confirm the membership state is saved.

**AAP 2.6 specificity:** placing a user into a team **does not automatically** add them to the team's organization. For creating resources inside an organization, AAP may require explicit organization membership. Thus you must check both **organization membership** and **team membership**, not just the team list.

### 10.3. Adding users to teams and granting resource permissions

1. Open **Access Management → Teams → payments-developers → Users** and add `dev1`.
2. In **Teams → Roles**, grant necessary resource roles on inventories/projects/templates; roles granted to a team are inherited by members.
3. Or open **Automation Execution → Templates → jt-payments-staging-deploy → Team Access**, add team `payments-developers`, and grant **Execute**.
4. Under **Organizations → payments**, when granting an **organization-level role** to a team, use the organization's **Teams** tab per AAP 2.6 guidance; do not assume selecting a team role inside the team screen alone attaches the team to an organization.
5. Cross-check from both the user and resource views, especially when multiple roles are assigned across different teams.

Because AAP spans multiple components, role labels can look identical while applying differently to **Automation Execution** vs **Automation Decisions**. Verify the right component context when choosing roles.

**Sync warning:** AAP 2.6 recommends Unified UI/platform gateway API so user/team/organization changes propagate consistently across components. Legacy controller APIs can introduce sync lag and temporary auth failures with Event-Driven Ansible. Avoid running legacy IAM automation against AAP 2.6 without evaluating compatibility.

## 11. Permission matrix for staging and production environments

An organization may require two engineering groups to share a playbook repository with different execution scopes. The following matrix is a **recommended design**, not permissions AWX assigns automatically:

| Identity / team | Staging job template | Production job template | Production inventory | Production credential | Organization administration |
| --- | --- | --- | --- | --- | --- |
| `payments-developers` | Execute | No | No | No | No |
| `payments-operators` | Execute per ops duty | Execute approved maintenance templates | Read when needed | No Admin; Use only when workflow requires and is approved | No |
| `payments-platform-owners` | Admin within delegated scope | Administer per policy | Admin within scope | Admin/Use only for designated personnel | Organization Admin for a select few |
| `payments-auditors` | Read / audit access | Read / audit access | Read when needed | No | Auditor / Read |
| `payments-ci` | Execute pipeline templates | Not by default | No | Not by default | No |

Production permission example:
- `jt-payments-prod-patch` runs a patch playbook from a reviewed project, fixed `payments-production` inventory, controller-selected credential, and an approval workflow.
- The operations team receives **Execute** on that template, without **Admin** on the template to alter playbook path or inventory.
- Do not enable unrestricted prompt-on-launch for extra vars or inventory if an Execute user could use those variables to expand behavior beyond policy.
- Pipeline accounts only have permission to call specific job templates. Never use a System Administrator token in CI "for convenience."

**Credential Use does not mean reading secret values.** Controller can execute a job with credentials attached to a template without revealing the password/SSH private key to the launcher. Still, running an authorized job can exert powerful impact on target hosts. Protecting templates and user-supplied variables is just as important as encrypting secrets with Vault.

## 12. Automating org configuration with `awx.awx`: limits to understand

AWX offers a REST API and the `awx.awx` collection to manage many objects. Modules like `awx.awx.organization`, `awx.awx.team`, and `awx.awx.role` are helpful for defining configs of **a compatible AWX/controller** with Ansible.

**Do not use the examples below as default AAP 2.6 IAM management code:** `awx.awx` mainly calls legacy controller APIs; on AAP 2.6 prefer Unified UI or platform gateway API per the running version's docs. Even within AWX, RBAC has newer generation APIs, so check collection and endpoint support when upgrading.

Check on your control node:

```bash
ansible-galaxy collection list awx.awx
ansible-doc awx.awx.organization
ansible-doc awx.awx.team
ansible-doc awx.awx.role

# If missing on a learning controller:
ansible-galaxy collection install awx.awx
```

Ansible documentation notes that `awx.awx` **is not included in ansible-core** and is planned for removal from the `ansible` meta-package starting in Ansible 14, though it can still be installed manually via Galaxy where appropriate. Manage collection versions independently and assess server compatibility.

### 12.1. Preparing a lab controller and identity

Suppose you have an authorized AWX lab `https://awx-lab.example.test`, with existing user `dev1` and job template `jt-payments-staging-deploy`. The operator holds an API token with **sufficient permissions** to create organizations, teams, and assign roles on test resources.

Store connection info/tokens in a secret store or Ansible Vault. The examples below pull `awx_lab_token` from a securely provided variable; **never** put real tokens in playbooks, command lines, or public Git inventories.

### 12.2. Example creating an organization and team

```yaml
---
- name: Manage compatible AWX lab organization/team
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    controller_url: https://awx-lab.example.test

  tasks:
    - name: Ensure payments organization exists
      awx.awx.organization:
        name: payments
        description: "Payments automation - lab"
        state: present
        controller_host: "{{ controller_url }}"
        controller_oauthtoken: "{{ awx_lab_token }}"
        validate_certs: true
      no_log: true

    - name: Ensure payments-developers team exists
      awx.awx.team:
        name: payments-developers
        description: "Staging deploy operators"
        organization: payments
        state: present
        controller_host: "{{ controller_url }}"
        controller_oauthtoken: "{{ awx_lab_token }}"
        validate_certs: true
      no_log: true
```

This is **illustrative code for an authorized AWX lab**, not an instruction to auto-run on production. `state: present` expresses desired state and avoids duplicating existing resources when the plugin/server behaves as expected. `validate_certs: true` enforces TLS verification; if using an internal CA, the controller must trust the CA instead of disabling certificate validation. `no_log: true` protects data that might appear in admin task logs.

### 12.3. Assigning team membership and job template permissions

`awx.awx.role` 24.6.1 documentation supports `users`, `target_teams`, `teams`, `job_templates`, and `lookup_organization`. Continue with two tasks **after the user and template already exist**:

```yaml
- name: Add dev1 to payments-developers team
  awx.awx.role:
    users:
      - dev1
    target_teams:
      - payments-developers
    role: member
    state: present
    controller_host: "{{ controller_url }}"
    controller_oauthtoken: "{{ awx_lab_token }}"
    validate_certs: true
  no_log: true

- name: Allow team to run staging job template
  awx.awx.role:
    teams:
      - payments-developers
    job_templates:
      - jt-payments-staging-deploy
    lookup_organization: payments
    role: execute
    state: present
    controller_host: "{{ controller_url }}"
    controller_oauthtoken: "{{ awx_lab_token }}"
    validate_certs: true
  no_log: true
```

These `awx.awx.role` tasks are API/collection examples for a compatible AWX/controller. In environments where team names repeat across organizations, bare names may be ambiguous; use IDs/named URLs or version-supported lookup mechanisms to avoid assigning roles mistakenly. **Before running for real**, verify fields and APIs on your exact AWX version via `ansible-doc` and a canary organization. Do not assume they fit AAP 2.6 platform gateway IAM.

**Permission note:** adding a user to a team does not replace organization roles in AAP 2.6; this is another reason **not** to copy legacy AWX calls into a multi-component AAP platform.

## 13. AWX API: read configuration before modifying

AWX provides a REST API to manage resources. On AWX versions with newer RBAC endpoints, role assignment uses `role_definitions` and `role_team_assignments`/`role_user_assignments` rather than always going through legacy role endpoints.

Examples of **read-only API paths** for AWX (not applicable as AAP 2.6 platform gateway APIs):

```http
GET /api/v2/organizations/
GET /api/v2/teams/
GET /api/v2/users/
GET /api/v2/job_templates/
GET /api/v2/role_definitions/?content_type__model=jobtemplate
GET /api/v2/role_team_assignments/?object_id=<template_id>&content_type__model=jobtemplate
GET /api/v2/role_user_assignments/?object_id=<template_id>&content_type__model=jobtemplate
```

In some AWX versions with the new RBAC model, assigning a role to a team sends a body with team ID, role definition, and object ID. Illustrative **data payload**:

```json
{
  "team": 25,
  "role_definition": 4,
  "object_id": "10"
}
```

IDs `25`, `4`, and `10` are illustrative only—**do not call verbatim**. Before POSTing, look up real resource/role definition IDs and verify matching resource types. Role assignment creation APIs can differ across AWX, legacy Controller, and platform gateway. Never test POST/DELETE against real environments without verifying endpoints and permissions.

When using an API browser or client for GET requests, authenticate over proper TLS, use tightly scoped OAuth tokens/service identities, never print Authorization headers in logs, and keep tokens out of shell history. You can periodically export **non-sensitive metadata only** for audit comparisons of owners, memberships, and effective permissions.

## 14. SSO, LDAP, OIDC, and identity lifecycle

With hundreds of users, creating local accounts and manually adjusting memberships creates permission drift. You can connect the platform to a central identity source like LDAP, SAML, or OIDC via supported AWX/AAP mechanisms, then map IdP groups to organizations/teams/roles per policy.

Intended flow:

```mermaid
flowchart LR
    I["Identity Provider (IdP)"] -->|SSO / group membership| A["AWX or AAP Gateway"]
    A --> O["Organization membership"]
    A --> T["Team membership"]
    T --> R["Resource roles"]
    R --> J["Projects, Inventories, Templates"]
    A --> L["Audit logs / job history"]
```

Design and testing checkpoints:

- **User source of truth:** who provisions/revokes accounts? AWX local accounts or the IdP? Avoid maintaining unsynchronized passwords in two places.
- **Group mapping:** which IdP groups grant organization membership, which grant team permissions? Mapping rules may execute on login, sync, or admin action.
- **Role changes and offboarding:** when a user leaves an IdP group, are AWX/AAP permissions revoked properly? Do existing tokens/sessions remain active until expiry?
- **SSO and emergency accounts:** define break-glass privileges with auditing, credential rotation, and policies forbidding daily use of emergency accounts.
- **Direct permissions:** if a user holds direct roles outside teams, removing IdP membership may not revoke all roles. Check remaining grants.
- **Migration:** when upgrading to AAP 2.6, verify users/teams/organizations and role assignments synced to the gateway; do not assume legacy Controller data is immediately uniform across all components.

Never map vague IdP group names to automatically grant `System Administrator` or Organization Admin. Every privileged mapping requires an owner, approval flow, and test-account verification.

## 15. Onboarding, role changes, and offboarding

A reliable RBAC system does not stop at clicking "Add user." It needs consistent procedures for three cases.

### 15.1. Onboarding a new engineer

1. Verify request from service owner, team, allowed environments, and permission duration.
2. Check user in IdP/AWX/AAP; create a local user only when allowed as an identity source.
3. Add **organization membership** at the platform level when needed.
4. Add user to the matching functional team; avoid assigning multiple direct roles when a team suffices.
5. Cross-check team roles against specific resource IDs; never grant by guessing names.
6. Test as the user: permitted to view/run approved resources, denied everything else.
7. Record approval ticket, permission groups, and approver for auditing.

### 15.2. Team transfer or scope change

1. Identify old teams/roles and new teams/roles before making changes.
2. Add newly approved permissions within the exact scope.
3. Revoke obsolete team memberships, direct permissions, and credential access.
4. Check inherited permissions from other teams, especially Organization Admin and credential Use.
5. Confirm the user can perform newly authorized tasks and can no longer act in the old scope.

### 15.3. Offboarding or account revocation

1. Disable/revoke login at the central identity source.
2. Revoke OAuth/API tokens or user-owned service credentials per organizational process.
3. Remove unnecessary team memberships and direct role assignments; evaluate organization membership too.
4. Audit job schedules, webhooks, pipelines, or integrations using that user's token; migrate to a managed service identity before revocation to preserve service continuity.
5. Check audit/job history and security alerts per retention policy.
6. If the user knew shared secrets, evaluate **rotating actual secrets** (SSH keys, cloud tokens, Vault passwords)—deleting the user from AWX alone is not enough.

Do not rashly delete AAP's default system administrator account. AAP 2.6 docs note a default admin account used for setup/operations; handling that account must follow product support procedures. Protecting and governing break-glass accounts differs from deleting a regular user.

## 16. Testing RBAC effectiveness with real accounts

Never conclude permissions are right just because **Save** succeeded. A test matrix must include both **allowed actions** and **actions that must be denied**:

| Persona | Test scenario | Expected result |
| --- | --- | --- |
| `dev1` in `payments-developers` | Open `jt-payments-staging-deploy` and Launch with allowed values. | **Allow**, creates job in staging scope; no private key leaked. |
| `dev1` | Edit `payments-production` inventory. | **Deny**, lacks appropriate Admin role. |
| `dev1` | Launch ungranted production template. | **Deny**, cannot bypass by altering URL/API resource ID. |
| `ops1` in `payments-operators` | Launch approved production maintenance template. | **Allow** per policy; verify workflow permissions and approval. |
| `ops1` | Edit credential containing production SSH private key. | **Deny** unless granted credential Admin. |
| `audit1` in `payments-auditors` | View job history and role assignments in audit scope. | **Allow** per granted Read/Auditor role. |
| `audit1` | Launch deployment or edit team membership. | **Deny**. |
| Transferred user | Access template belonging to old team. | **Deny** if no direct grants or other teams confer permission. |
| User with team membership only, lacking organization membership (AAP 2.6) | Create new resource in organization. | May be **Deny**; add organization membership if process requires. |

Controlled execution steps:

1. Use dedicated test accounts or owner-authorized users; do not impersonate real users.
2. On a lab system, use a **read-only** job template or run an `ansible.builtin.debug`/`ansible.builtin.assert` playbook to test Launch permissions without modifying infrastructure.
3. Record resource ID, user/team, assigned role, action, HTTP/UI result, and timestamp.
4. Test permissions via the **UI** and, when permitted, via the **API** using a read-only account.
5. If unexpected permissions appear, trace direct grants, team memberships, organization-level roles, SSO group mappings, and system-level roles.
6. Save sanitized audit results. Do not put access tokens, SSH passwords, secret-bearing job outputs, or unnecessary user data in reports.

A job may report `failed` due to SSH timeout, role error, or empty inventory even when RBAC allowed Launch. Conversely, HTTP 403 or a missing Launch button stems from **missing permissions**, not a playbook bug. Distinguish **Authorization** from **execution outcomes**.

### Why test denied permissions?

Verifying only that an operator can Launch staging is insufficient: if that user can also Launch production or edit credentials, the access policy has failed. Negative tests confirm scope isolation and reduce the risk of misusing elevated privileges.

## 17. Organizational audits and periodic permission reviews

AWX/Automation Controller keeps action and execution history; depending on version, it also includes audit/activity streams. However, logs are only useful when access-controlled, preserved, and retained per policy.

A monthly or per-change-cycle review process may cover:

| Review item | Check question | Evidence |
| --- | --- | --- |
| Organization ownership | Does every organization have an active owner and backup? | Organization description, Admin list, and approval tickets. |
| Team membership | Do members match current functional groups? | Team/user lists, IdP sync results, and approvals. |
| Direct roles | Do users hold unnecessary direct grants? | Direct role assignment list and justification. |
| Privileged roles | Are there too many System Administrators or Organization Admins? | System-wide / per-org role report. |
| Template Execute | Can users/teams Launch only approved jobs? | Resource-level permissions, RBAC negative tests. |
| Credential access | Who has Use/Admin on sensitive SSH/cloud/Vault credentials? | Credential permissions, rotation logs, and review results. |
| Service accounts/tokens | Do tokens have owners, purposes, scopes, review/revocation dates? | Token, secrets, and access management systems. |
| Team change / offboarding | Have direct roles and team/SSO rights of former staff been revoked? | Offboarding tickets, effective permission checks. |
| Automation changes | Which jobs modified production, with which project version and identity? | Job history, SCM revision, approval/audit logs. |
| Environment separation | Do any roles accidentally span staging/production? | Resource role matrix, inventory/job template settings. |

Rule for reducing permission drift: treat RBAC config as **desired state**; change permissions via tickets and review, tracking drift between actual state and the approved matrix. If combining SSO/LDAP sync with API automation, establish which source of truth is allowed to write so two automations do not overwrite memberships against each other.

### Protecting audit data

Audit accounts can view hostnames, variables, commands, project info, or job outputs. Even without Execute permission, job output can still expose sensitive data if playbooks lack `no_log`. Secret management requires combining Ansible Vault, controller credentials, log-read permissions, and retention policies.

## 18. Troubleshooting common organization and permission issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| User logs in but sees no organization | Missing organization membership or read role; SSO mapping not updated. | Check user, membership, IdP source, and actual roles. |
| User is in team but cannot Launch job | Team lacks Execute on the exact template; wrong resource ID/scope. | Check template Team Access and team roles. |
| User in team on AAP 2.6 cannot create resource in org | Missing separate organization membership. | Add organization member via UI/gateway; not just team. |
| User retains permissions after team removal | Still holds direct role or rights from another team/org/system role. | Check all effective assignments and revoke from the right source. |
| Team cannot be moved between organizations as intended | Each team belongs to one organization; moving may be restricted. | Create team in target org and migrate members/permissions cleanly. |
| User has Execute yet template still fails | Playbook, credential, inventory, execution environment, or host connection error. | Separate 403 Authorization from job failed; inspect Job Events. |
| Operator can use unexpectedly strong credentials | Credential role, template Admin, prompt-on-launch, or unrestricted workflow. | Review Use/Admin roles, template edit rights, and input variables. |
| After AAP upgrade, roles out of sync across components | Managing IAM via legacy Controller API instead of platform gateway. | Use Unified UI/gateway API per installed version; verify sync. |
| `awx.awx.role` errors or role grant missing | Collection/API incompatible with newer AWX RBAC or AAP gateway. | Check docs/module version and use supported API/UI; do not guess endpoints. |
| Duplicate team or template names cause wrong grant | Lookup by name only instead of organization/resource ID. | Use resource IDs/named URLs or supported organization lookups. |
| User granted System Administrator to fix 403 | Misdiagnosis or unclear permission process. | Revoke broad privilege; identify exact missing action/resource role. |
| Departed user still triggers pipelines | CI still uses personal token or copied credentials. | Switch to service identity, revoke token, audit schedules, rotate secrets. |
| Menus/permissions differ from tutorial screenshots | AWX vs AAP or UI version differences. | Follow exact product and version docs; open corresponding Access Management/AWX screen. |

**Never use admin rights as a temporary workaround.** Doing so may make a demo run, yet turns a minor membership misconfiguration into a platform-wide security risk. Identify the exact allowed resource and role instead.

## 19. Practice exercises

### Exercise 1 — Design organization and team structure

A company has two products: `payments` and `analytics`. Each product has developers, operators, and auditors. Draw the organization/team tree, define owners, and decide whether staging/production should split by inventory/template or by organization. Explain your reasoning instead of defaulting to one organization per environment.

**Expected outcome:** A structure with clear responsibility boundaries, minimal overlapping teams, named resources, and a reviewable permission matrix.

### Exercise 2 — Minimal onboarding in an AWX lab

On a modifiable AWX lab, create organization `payments`, team `payments-developers`, and user `dev1` (or an existing test user). Add the user to the team and grant Execute on a read-only staging template. Verify the user can Launch the template but lacks Admin/Execute on a production template.

**Expected outcome:** Evidence of both positive and negative permission tests. Do not use a system admin account as the test identity.

### Exercise 3 — Distinguish membership from role assignment

Remove the Execute role from the team while keeping `dev1` as a team member. Observe whether the user can still Launch the template; if so, locate the direct role or other team conferring permission. Then restore the approved matrix.

**Expected outcome:** Ability to explain inherited permissions, direct permissions, and how to check effective permissions.

### Exercise 4 — AAP 2.6 and platform gateway

On an AAP 2.6 lab environment, create team `payments-operators` under organization `payments`; add a user to the team. Verify separate organization membership for the user. Grant the resource role in the exact **Automation Execution** component and test launching an approved template. Do not use the legacy controller API to create users/teams in this exercise.

**Expected outcome:** Clear distinction between team membership and organization membership, and proper selection of AAP 2.6 IAM UI/API.

### Exercise 5 — Test automated permissions in AWX community

If your AWX lab and `awx.awx` collection are compatible, use `awx.awx.organization`/`awx.awx.team` with `state: present` from section 12. Re-run to observe idempotency; apply role assignments only after users/resources exist and changes are authorized. Verify an unauthorized account cannot arbitrarily escalate privileges.

**Expected outcome:** Secret-free logs, accurately named resources, and no permissions granted outside the matrix.

### Exercise 6 — Safe offboarding

Suppose `ops1` transfers to another team after having Execute on maintenance templates and an API token tied to a pipeline. Build a checklist to revoke team/direct roles, migrate personal tokens to a service identity, keep pipelines running, and confirm the user has no remaining production permissions.

**Expected outcome:** Beyond deleting memberships, the plan audits tokens, direct roles, other teams, and post-revocation operational continuity.

### Self-assessment questions

1. How do organization, team, and user differ in scope of responsibility and relationships?
2. Why is an Ansible role in `roles/` different from an RBAC role on a job template?
3. Does being a team member automatically grant Execute on every job template in the organization?
4. A user was removed from a team yet can still Execute a template: which permission sources must be checked?
5. On AAP 2.6, why can managing IAM via the legacy controller API cause issues?
6. Why should a team belong to only one organization, and why does a user need separate organization membership for certain AAP 2.6 actions?
7. How does `Execute` differ from `Admin` on a job template? Why does prompt-on-launch change risk?
8. Does Credential `Use` mean a user can read the password/private key? Why is this permission still sensitive?
9. What evidence does a negative RBAC test provide that testing only allowed actions misses?
10. What steps are required when an engineer or CI account is no longer permitted to access production?

## 20. References

The following links help cross-check exact behavior by **product/version**. For RBAC management on AAP 2.6, prioritize Red Hat documentation for that version over legacy Controller examples.

- [AWX Community Documentation — Organizations](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/organizations.html): role of organizations, creating organizations, and managing permissions.
- [AWX Community Documentation — Teams](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/teams.html): teams, membership, and resource permissions.
- [AWX Community Documentation — Users](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/users.html): user lifecycle, organization/team/roles tabs.
- [AWX Community Documentation — RBAC](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/rbac.html): distinguishing legacy RBAC and newer role assignment endpoints.
- [AWX OpenAPI Reference](https://docs.ansible.com/projects/awx/en/latest/open_api/explorer.html): checking resource IDs, role definitions, and API endpoints.
- [Red Hat AAP 2.6 — Access management and authentication](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/secure-assembly_gw_managing_access): managing organizations, teams, users, and permissions via platform gateway.
- [Red Hat AAP 2.6 — Manage access to organizations](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/secure-con_controller_access_organizations): organization membership and permissions inherited through teams.
- [Red Hat AAP 2.6 — Get started as a platform administrator](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/get_started-assembly_gs_platform_admin): using Unified UI/gateway for IAM management.
- [Ansible — `awx.awx.organization`](https://docs.ansible.com/projects/ansible/13/collections/awx/awx/organization_module.html): configuring organizations with the collection on compatible Controller APIs.
- [Ansible — `awx.awx.team`](https://docs.ansible.com/projects/ansible/13/collections/awx/awx/team_module.html): creating teams and assigning organizations.
- [Ansible — `awx.awx.role`](https://docs.ansible.com/projects/ansible/13/collections/awx/awx/role_module.html): granting/revoking AWX/controller roles per collection version.

**Key takeaway:** `Organization` defines the logical administrative scope, `Team` groups users for permission inheritance, and `User` is the acting identity; **RBAC resource roles** determine who can view, run, or edit resources. Creating a team does not grant Execute, removing team membership does not guarantee revoking all direct grants, and AAP 2.6 requires identity governance through Unified UI/platform gateway. A solid design includes a least-privilege matrix, Allow/Deny tests, periodic reviews, and an evidence-backed revocation process.
