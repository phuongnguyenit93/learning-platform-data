# User, Role, and Privilege Model in Nexus

## Lesson Objectives

Sonatype Nexus Repository manages artifacts shared across multiple teams and CI/CD systems. Developers may only need to download dependencies; release pipelines need to publish to a hosted repository; operators need to create repositories and roles; auditors need to view configurations without making changes. If permissions are granted directly, broadly, and without conventions, Nexus easily accumulates shared accounts, hard-to-understand roles, and overly broad global privileges.

Nexus Repository uses **Role-Based Access Control (RBAC)**: a privilege defines an allowed action on a resource, a role groups privileges into a job function, and a user/group is assigned one or more roles. This model manages permissions by job function rather than granting permissions individually per request.

This lesson belongs to the **Authorization** chapter in the Nexus Repository operations module for managing hosted/proxy/group repositories, Maven, npm, Docker registry, access control, and CI/CD. After this lesson, you will be able to:

- Explain the relationships between User, Role, Privilege, User Group, Default Role, and Anonymous Role.
- Distinguish repository content privileges, repository management privileges, and Nexus feature privileges.
- Design roles by responsibility: consumer, publisher, CI service account, repository admin, and security auditor.
- Grant browse/read/add/edit/delete with the right scope; understand the difference between browse and read.
- Understand that privileges are additive, and why a narrow permission cannot negate a broad permission already assigned.
- Distinguish permissions on a group endpoint from direct access permissions on each member.
- Use a Content Selector to restrict a namespace/path and attach the selector to a privilege and role.
- Safely manage anonymous access, Default Role, and security realms.
- Check effective permissions, audit users/roles, and troubleshoot 401/403 errors.
- Apply least privilege for CI/CD, tokens, offboarding, and periodic reviews.

> **Scope:** Nexus Repository 3.x and RBAC per current Sonatype documentation. Menu/UI names, security realms, API permissions, and certain behaviors vary by version/edition. The roles, repositories, and users in this lesson are examples. Verify privileges on your instance before production; do not infer permissions solely from display names.

## 1. Which Objects Make Up RBAC?

| Component | Role | Question It Answers |
|---|---|---|
| **User** | Human or service account identity logging into Nexus | Who is making the request? |
| **User Group** | Group of identities managed by Nexus or an identity provider | Which users share membership? |
| **Role** | Collection of privileges, which can include other roles | What job function does this principal perform? |
| **Privilege** | Specific permission on a repository, namespace, or Nexus feature | Which action is allowed? |
| **Security Realm / Identity Provider** | Where identities are authenticated and identities/groups are provided | Where is the identity authenticated from? |
| **Default Role** | Privileges automatically granted to every authenticated user | What baseline permissions does every authenticated user have? |
| **Anonymous Role** | Permissions for unauthenticated requests when anonymous access is enabled | What can unauthenticated users do? |

General relationships:

~~~mermaid
flowchart TD
    Identity["Identity Provider / Security Realm"] --> User["User"]
    Identity --> Groups["User Groups"]
    GroupRole["Group mapping"] --> Groups
    User --> Assigned["Assigned Roles"]
    Groups --> Assigned
    Default["Default Role"] --> Effective["Effective privileges"]
    Assigned --> Effective
    Privileges["Privileges"] --> Role["Role"]
    Nested["Included Roles"] --> Role
    Role --> Assigned
    Anonymous["Anonymous User + Anonymous Role"] --> Unauth["Unauthenticated request"]
    Unauth --> EffectiveAnon["Anonymous effective privileges"]
~~~

The diagram illustrates the conceptual structure. Specific configurations may come from the local realm, LDAP/AD, or a supported identity provider. A user can receive roles directly, through groups, and from the Default Role; when checking permissions, all of these sources must be accounted for.

### 1.1. User: Person or System Calling Nexus

A user can represent a developer logging into the UI, a CI service account publishing packages, a deployment agent downloading installers, an auditor reading information, or an administrator managing repositories/security.

Do not share a single user such as `build-bot` across all pipelines if those pipelines require different permissions and lifecycles. Separate identities help identify actions in logs, limit the blast radius if a token is leaked, rotate credentials, and offboard accurately.

### 1.2. User Group: Managing by Group

Example groups:

- platform-engineers
- payments-developers
- release-automation
- security-auditors

If using LDAP/Active Directory or an identity provider, membership can be managed outside Nexus. Sonatype recommends leveraging external identity management where appropriate to reduce manual user creation and maintenance. (https://help.sonatype.com/en/users.html)

Groups do not replace roles. An easy-to-manage model is assigning functional roles to groups, then updating membership in the identity provider. For example, `payments-developers` receives `payments-read`; `payments-release-ci` receives `payments-publish`.

### 1.3. Role: Grouping Permissions by Responsibility

A role is a set of privileges related to a responsibility. For example, `maven-consumer` has browse/read on a repository group; `npm-publisher` has permission to deploy to npm hosted; `repo-auditor` has permission to read configurations without modifying them.

A role can nest other roles for reuse. Check included roles to avoid inheriting overly broad permissions. A role is not a deny policy; it only adds privileges to effective permissions.

### 1.4. Privilege: Specific Execution Permission

Nexus has the following main privilege groups:

1. **Repository content privileges**: browse, read, add, edit, delete content.
2. **Repository management privileges**: create, read, update, or delete repository configurations.
3. **Application/function privileges**: access UI, security, tasks, scripts, logging, health checks, and administrative features.

Privileges are assigned to roles; roles are assigned to users/groups. (Sonatype: https://help.sonatype.com/en/access-control.html and https://help.sonatype.com/en/privileges.html)

## 2. Authentication and Authorization Flow

Two questions must be separated:

- **Authentication:** Nexus or a security realm determines which identity is calling.
- **Authorization:** Nexus computes the identity's effective privileges and decides whether the action is allowed.

~~~mermaid
sequenceDiagram
    participant Client as Developer / CI
    participant Realm as Security Realm / IdP
    participant Nexus as Nexus Repository
    participant RBAC as RBAC evaluator
    participant Repo as Repository
    Client->>Nexus: Request + credential/token
    Nexus->>Realm: Authenticate identity
    Realm-->>Nexus: User + groups
    Nexus->>RBAC: Load roles and privileges
    RBAC-->>Nexus: Effective permissions
    Nexus->>RBAC: Authorize action on repository/path
    alt Allowed
        RBAC-->>Nexus: Grant
        Nexus->>Repo: Execute request
        Repo-->>Client: Response
    else Denied
        RBAC-->>Nexus: Deny
        Nexus-->>Client: 401/403 (context dependent)
    end
~~~

For example, Maven deploy sends a request to a hosted repository. The realm authenticates the service account. Nexus computes the roles/privileges the account receives from direct assignments, groups, and the Default Role. Nexus then checks the permissions on the repository and the deploy operation.

Do not treat 401 and 403 as the same error:

- **401 Unauthorized** is usually related to missing, incorrect, or expired credentials, or an incorrect authentication scheme/realm.
- **403 Forbidden** usually indicates that the identity was recognized but lacks permission to perform the action.
- Some endpoints/proxies may return 404 to avoid disclosing resources or when a path/repository does not exist; inspect the status code together with Nexus logs and the actual request.

## 3. Repository Content Privileges: browse, read, add, edit, delete

| Action | Meaning | Example |
|---|---|---|
| **browse** | View/list components and assets via Browse/UI or browse functions | Viewing artifacts in a repository |
| **read** | Download/read components and assets | GET Maven JAR, npm tarball, Docker blob |
| **add** | Create content via the corresponding POST operation | Certain upload/client/REST operations |
| **edit** | Update/write content via the corresponding PUT operation | Most clients deploy using PUT |
| **delete** | Delete content | Deleting components/assets via supported requests |

### 3.1. Browse Does Not Equal Read

A user may need to view the artifact list without downloading files. In that case, a role can have browse without read, depending on the running version and API behavior. Consumers using Maven/npm/pip/Docker need read to download content; browse is useful for the UI but does not replace read.

Pay attention to search behavior across versions. Sonatype notes that Nexus 3.57.0 changed search to require read, but starting in **3.76.0** the behavior was restored so that search no longer requires read. If someone only needs to view search/browse results without downloading artifacts, use `nx-search-read` and the appropriate browse privileges, then test on the exact instance. (https://help.sonatype.com/en/privileges.html)

### 3.2. Add and Edit Differ by HTTP Method

Sonatype describes **edit** for HTTP PUT and **add** for POST. Many build clients deploy using PUT; some exceptions such as Python/Twine use POST. The REST API and UI component upload may also use POST. Therefore, a publisher may need both add and edit depending on the format/client. (Sonatype Support, updated 2026-02-18: https://support.sonatype.com/hc/en-us/articles/360013609554-What-is-the-difference-between-add-and-edit-privileges-for-repositories)

Do not grant add+edit to every user just because one tool fails occasionally. Identify the HTTP method and repository privilege required; test on staging, then grant the needed actions to the publisher identity.

### 3.3. Delete Should Be Separated from Publish

Normally, CI release only needs to publish new packages; deleting artifacts requires a separate permission and approval workflow. Separating `artifact-publisher` from `artifact-cleaner` reduces impact if a publish token is leaked or a pipeline runs by mistake.

A repository's Deployment Policy controls redeployment; privileges determine whether a user has permission to perform the action. Do not use delete/allow redeploy as a way to fix an already-released version if your process requires immutable artifacts.

## 4. Repository Privileges and Application Privileges

| Scope | Example | Purpose |
|---|---|---|
| Repository View | nx-repository-view-maven2-maven-public-read | Read a Maven group/repository |
| Repository View wildcard | nx-repository-view-*-*-read | Read multiple/all repositories via wildcard |
| Repository Content Selector | Selector + format/repository + actions | Restrict operations by content path/namespace |
| Repository administration | Privileges to create/read/update/delete repositories | Configuration administration |
| Security/Users/Roles | Privileges on users, roles, privileges | Identity and permission administration |
| Settings/Tasks/Scripts | Corresponding feature privileges | Nexus administrative operations |

Some privilege names depend on the format, repository name, and version. Select from the privilege list on the instance instead of typing unverified names. Nexus uses a wildcard permission model for some privileges; wildcards require special review because they can expand scope unexpectedly.

Do not grant `nx-all` to developers, build agents, or auditors just because they need a single UI operation. `nx-all` has a very broad administrative scope; service accounts must receive minimal privileges matching their tasks.

## 5. Privileges Are Additive, with No Deny

Nexus grants permissions by aggregating all of a user's privileges. If one role grants repository-wide read, adding a narrow selector role cannot revoke that broad permission. One privilege cannot negate another privilege.

Example:

~~~text
Role A: payments-read
  - read com/acme/payments/** in maven-internal

Role B: all-maven-read
  - read entire maven-internal

User: alex
  - Role A
  - Role B
~~~

Result: Alex can read both the Payments namespace and every other namespace in `maven-internal` because Role B still grants broad access. Role A does not narrow Role B's permissions.

**The proper design is to grant permissions from the start according to the required scope.** When a user no longer needs broad permissions, remove the broad role/privilege from all direct/group/default assignments; do not add a deny policy expecting it to override.

### 5.1. Default Role Affects Every Authenticated User

The Default Role is automatically assigned to all authenticated users. This role should contain shared baseline permissions, not write/admin permissions or wildcard read unless every user genuinely needs them.

Examples of baseline permissions may include minimal permissions to access the UI/health or public reads per organizational policy. Check the effective permissions of service accounts and users after changing the Default Role. (https://help.sonatype.com/en/access-control.html)

### 5.2. Anonymous Role Is a Separate Permission Source

The anonymous user is the identity for unauthenticated requests when anonymous access is enabled. Sonatype documentation describes the default role `nx-anonymous` as granting read/search/browse across all repositories. Sonatype recommends avoiding the default anonymous role in production if not needed. If public read is required, create a narrow role scoped to public repositories. (https://help.sonatype.com/en/anonymous-access.html)

Disabling anonymous access forces clients to authenticate. If a registry needs public read, grant anonymous browse/read only on specific public repositories; do not open wildcards across all formats/repositories. Test unauthenticated requests to ensure private hosted repositories are not exposed through a group.

## 6. Designing Roles by Responsibility

A good role describes a **job function** rather than an individual's name.

| Role | Typical Privileges | Should Not Have |
|---|---|---|
| maven-consumer | browse/read maven-public | add/edit/delete |
| npm-consumer | browse/read npm-public | publish |
| payments-publisher | add/edit or selector privilege on Payments hosted | delete, nx-all |
| release-auditor | read repository information needed for audit | write, delete, security admin |
| repository-operator | Manage permitted repositories/tasks | Full security administration if unnecessary |
| security-admin | User/group/role/privilege/realm per responsibility | Using token for routine pipelines |

Role names can follow team + responsibility + scope, such as `payments-maven-publish`. Descriptions should state the owner, repository, namespace, purpose, and request/review process.

### 6.1. Read-Only Consumer on a Maven Group

Suppose there is a hosted `maven-internal-releases`, a proxy `maven-central-proxy`, and a group `maven-public`. Consumers only need to download dependencies through the group:

- Create role `maven-public-consumer`.
- Assign browse/read on `maven-public`.
- Do not assign add/edit/delete.
- Assign the role to the `developers` group or consumer service account.

Group permissions allow accessing content through the group endpoint as a combined repository. According to Sonatype, group permissions do not automatically grant direct access permissions to member repositories. Users can read hosted artifacts via the group if the member is in the group and the group privilege allows it, without necessarily being able to access the direct hosted URL. (https://help.sonatype.com/en/privileges.html)

### 6.2. Write-Only Publisher to Hosted

Release CI publishes Maven artifacts to `maven-internal-releases`:

- Create role `maven-release-publisher`.
- Assign add/edit for the hosted repository to publish to, depending on the HTTP method/client.
- Do not assign read across the entire repository if the pipeline does not need it.
- Do not assign delete or repository administration.
- Only protected release pipelines receive the publisher token.

A deploy request may need to read metadata or check versions before uploading. If so, grant read on the specific repository after verification rather than granting wildcard read.

### 6.3. Separating Permissions by Service Account

| Service account | Read | Publish | Delete | Purpose |
|---|---|---|---|---|
| ci-pr-reader | Public/group + needed dependencies | No | No | PR build/test |
| ci-release-payments | Needed dependencies | Payments hosted | No | Protected release |
| ci-deploy-fetcher | Release repository | No | No | Download deployment artifacts |
| ci-cleanup | Needed metadata | No | Approved scope | Separate cleanup with approval |

Do not reuse publisher tokens for pull requests from forks or jobs running untrusted code. Build scripts can execute arbitrary code; publisher tokens should only exist in the upload step after release gates.

## 7. Content Selector: Restricting Permissions by Namespace/Path

Repository View privileges usually grant permissions across an entire repository. If multiple teams share one hosted repository but only need to write to their own namespaces, a Content Selector can restrict the content scope of a custom privilege.

Configuration chain:

~~~text
Content Selector
      ↓
Repository Content Selector Privilege
      ↓
Role
      ↓
User Group / User
~~~

Content Selectors use CSEL expressions to select paths/components. After creating the selector, create a **Repository Content Selector** privilege, choose the selector/repository/actions, and assign the privilege to a role. (https://help.sonatype.com/en/content-selectors.html)

Example Maven selector for the Payments namespace:

~~~text
path =^ "/com/acme/payments/"
~~~

Create a privilege only on the Maven hosted repository `maven-internal` with the required actions (e.g., add/edit, and read if the publisher needs to read), assign it to the `payments-publisher` role, and assign the role to the group/service account.

### 7.1. Selectors Do Not Grant Permissions on Their Own

Creating a selector does not mean a user is allowed to do anything. If the selector is not attached to a privilege, the privilege is not in a role, or the role is not assigned to an identity, no permission is granted.

### 7.2. Selectors Do Not Revoke Broad Permissions

If a user also has `nx-repository-view-*-*-read` or a role that reads the entire repository, a narrow selector cannot revoke that permission. Audit effective roles and the Default Role.

Sonatype recommends using Content Selectors primarily to grant write access to a team's namespace and avoiding negative/complex expressions. If private content requires a strict read boundary, separating hosted/private groups and granting read separately is usually easier to verify. (https://help.sonatype.com/en/administration-best-practices.html)

### 7.3. Testing Selectors

| Path | Expected for Payments Selector |
|---|---|
| /com/acme/payments/billing/1.2.0/billing-1.2.0.pom | Match |
| /com/acme/payments/api/2.0/api-2.0.jar | Match |
| /com/acme/payroll/service/1.0/service-1.0.jar | No match |
| /com/acme/analytics/report/3.1/report-3.1.jar | No match |

The trailing slash after the namespace prevents accidental prefix matches like `payments` matching `payroll`. Use the selector Preview and test with a publisher account on staging. Effective execution permissions depend on actions, repositories, roles, and other privileges.

## 8. Permissions on Groups and Member Repositories

A group repository is an aggregated endpoint of hosted/proxy members. Clients may only know the group URL; permissions accessed through the group therefore have distinct semantics.

| Granted Privilege | Actions User Can Perform |
|---|---|
| Read/browse on group | Read/browse content returned by the group from members |
| Direct read on hosted | Access the hosted URL directly |
| Read on proxy | Access the proxy URL directly |
| Group read without direct member privilege | Can read through the group, but cannot necessarily open the member endpoint directly |

For example, `maven-company` contains private hosted `maven-payments` and a public proxy. A user with read on the group can retrieve Payments packages through the group URL; this does not mean they have direct read on the hosted endpoint. Conversely, repository-wide wildcard read can expand scope unexpectedly.

**Security design:** do not place private members into groups granted to a public audience. Separate `maven-public` and `maven-payments-private`; only the private group contains private hosted repositories, and only the Payments role reads that group.

~~~mermaid
flowchart TD
    Central["maven-central-proxy"] --> Public["maven-public group"]
    Public --> Devs["General developers: read public"]
    PaymentsHosted["maven-payments hosted"] --> PaymentsGroup["maven-payments-private group"]
    PaymentsGroup --> Payments["Payments: read private"]
    ReleaseCI["Payments release CI"] -->|"Selector/add+edit"| PaymentsHosted
~~~

## 9. Anonymous Access, Default Role, and Security Realms

### 9.1. Anonymous Access

When anonymous access is enabled, unauthenticated requests are processed using the anonymous user and its corresponding role. This can be configured in:

- Nexus One UI: **Settings → Security → Anonymous Access**.
- Classic UI: **Settings → Anonymous Access**.

Enabling/disabling requires the appropriate settings read/update privileges. If your organization does not need public downloads or anonymous UI access, disable anonymous access to require authenticated requests. If public read is needed, create a custom role with browse/read only on public repositories. (https://help.sonatype.com/en/anonymous-access.html)

### 9.2. Default Role

The Default Role is granted to every authenticated user. This role should contain minimal shared permissions. Do not put wildcard read, write, or wildcard admin into the Default Role unless every user truly needs them.

When new users are created or group mappings change, evaluate the Default Role to understand the baseline permissions automatically received.

### 9.3. Security Realms and Identity Providers

Security realms determine the source of identities/groups. Nexus has a local user realm and supported identity management integrations. Best practice is to manage users/groups in an external identity provider when the organization already has standard onboarding/offboarding processes.

When configuring realms:

- Enable only the realms needed.
- Verify the authentication realm and authorization/group mapping.
- Ensure group memberships synchronize properly.
- Test login with both regular users and service accounts.
- Maintain a tested admin recovery procedure.
- When disabling a realm or offboarding a group, verify active tokens/sessions and remaining permissions according to policy.

Do not assume LDAP groups appear identical to local groups; verify the specific realm.

## 10. Creating Users, Roles, and Privileges in the UI

Menu names vary by Nexus UI/version, but the conceptual workflow is:

### 10.1. Create or Link a User

1. Open **Settings → Security → Users**.
2. Select the appropriate realm.
3. Create a local user if using the local realm, or verify the user/group from the identity provider.
4. Assign roles according to the onboarding workflow.
5. Do not share a single username across multiple people.

Local accounts require a password policy, owner, and expiry/rotation. Service accounts require an owner and the jobs using their tokens.

### 10.2. Create a Privilege

1. Open **Settings → Security → Privileges**.
2. Select **Create Privilege**.
3. Choose Repository View, Repository Content Selector, Application, or another type.
4. Select format/repository/action or selector in the form.
5. Give it a name/description reflecting its scope.
6. Save and verify the privilege in the role editor.

Create privileges per repository and required action. Repository-specific privileges are usually easier to review than wildcards.

### 10.3. Create a Role

1. Open **Settings → Security → Roles**.
2. Select **Create Role**.
3. Choose Nexus role if creating a manual role.
4. Enter Role ID, Role Name, and description.
5. Select **Edit Privileges** and add the required privileges.
6. Include other roles only if you understand all inherited permissions.
7. Save; check the actual list of privileges.

According to Sonatype, managing roles requires `nx-roles` or `nx-all`; creating/editing/deleting roles requires appropriate permissions such as `nx-privilege-read` or `nx-all`. Exact permissions depend on the version and operation. (https://help.sonatype.com/en/roles.html)

### 10.4. Assign a Role

Assign the role directly to the user or corresponding group. If using an external realm, map the group to the Nexus role via that realm's mechanism. After assignment, log in with a test user and verify effective permissions; do not rely solely on the displayed role list.

## 11. API for Managing Users, Roles, and Privileges

Nexus provides a REST API for security management. Your instance's API reference (usually under **System → API**) is the authoritative source for paths, schemas, authentication, and required permissions.

Example endpoints to list users and roles:

~~~bash
# Credentials retrieved from secret store
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_PASSWORD" \
  -H "accept: application/json" \
  "https://nexus.example.org/service/rest/v1/security/users"

curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_PASSWORD" \
  -H "accept: application/json" \
  "https://nexus.example.org/service/rest/v1/security/roles"
~~~

These are read-only examples. Do not leave real credentials in scripts, shell history, or output. The User API with external realms may return limited lists/different pagination by design. Check the instance's API docs before automating. (https://help.sonatype.com/en/security-management-api.html; https://support.sonatype.com/hc/en-us/articles/360049994094-How-to-create-a-list-of-users-and-permissions-in-Nexus-Repository-3)

Infrastructure as Code workflow:

1. Store the role/privilege design declaratively in Git with review.
2. Read the current configuration from the API and compare against desired state.
3. Validate that repositories/selectors exist before creating dependent privileges.
4. Apply using a restricted administrative service account.
5. Test permissions with separate consumer/publisher identities.
6. Save audit records, responses, and a rollback plan.
7. Do not automatically grant `nx-all` just so the script "runs safely".

## 12. Designing Authorization for CI/CD

### 12.1. Separating Pipelines by Need

| Pipeline | Permissions Needed | Identity |
|---|---|---|
| Pull Request build | Read dependencies | PR read-only |
| Main branch validation | Read dependencies, possibly read test artifacts | CI reader |
| Protected release | Read dependencies and publish to specific hosted | Release publisher |
| Deployment | Read release artifacts | Deploy consumer |
| Cleanup | Delete repositories/paths per policy | Separate cleanup account |
| Platform administration | Manage repositories/security | Controlled admin |

Do not grant publish tokens to forked PRs, untrusted jobs, or tests running arbitrary code. Service accounts need a name, owner, purpose, repository scope, expiry, rotation, and secret storage location.

### 12.2. Maven Publisher Example

Role `payments-maven-publisher` has add/edit on hosted `maven-payments-releases`; if the client needs it, add repository-specific read. Group `payments-release-ci` maps to the role. The service account only uses the token in the `mvn deploy` step of the protected pipeline.

### 12.3. npm Publisher Example

Role `web-platform-npm-publisher` has publish permission on `npm-web-hosted`; the consumer role only reads the `npm-public` group. Do not share the same write npm token across all developers if they only need `npm install`.

### 12.4. Docker Pull/Push Example

Separate the image pull role from the push role. Pullers need read on the Docker repository/endpoint. Publishers need the deploy actions corresponding to the Docker Registry API and Nexus format. Docker has separate connectors/realms/ports depending on configuration; test the exact endpoint and account rather than inferring from Maven privileges.

### 12.5. Rotating and Revoking Credentials

1. Identify all jobs/runners using the token.
2. Issue new credentials per process if needed to avoid downtime.
3. Update the secret store and verify the new job.
4. Revoke/disable the old credential.
5. Check audit/request logs after revocation time.
6. Record owner, timestamp, and incident/change ID.

Do not keep old credentials indefinitely out of fear of breaking builds; nor delete a user before understanding which jobs still depend on it.

## 13. Auditing and Testing Effective Permissions

Reading role configurations alone is not enough. Test actual behavior using each persona's identity.

### 13.1. Sample Permission Matrix

| Test | Identity | Expected Result |
|---|---|---|
| GET dependency from public group | ci-pr-reader | ALLOW |
| GET private Payments via private group | payments-consumer | ALLOW |
| GET private Payments via public group without private member | general-reader | DENY/404 depending on endpoint |
| Upload to Payments hosted | payments-publisher | ALLOW |
| Upload to Analytics hosted | payments-publisher | DENY |
| Delete release package | payments-publisher | DENY |
| Edit user/role | payments-publisher | DENY |
| Read repository settings | release-auditor | Per audit privilege |
| Unauthenticated request to private group | Anonymous | DENY |
| Read public artifact anonymously | Anonymous | ALLOW only if policy requires |

Actual results may be 401, 403, or 404 depending on the endpoint/configuration. The criterion is that an identity cannot perform out-of-scope actions.

### 13.2. Checking Every Role Grant Source

For a user, audit direct roles, group roles, nested roles, Default Role, Anonymous Role if unauthenticated, wildcard privileges, Content Selector privileges, and group memberships.

Look for `nx-all`, wildcard `*`, repository-wide read, add/edit/delete, and user/role management permissions. Ensure narrow roles are not broadened by another assignment.

### 13.3. Periodic Reviews

Review schedule per policy, e.g., quarterly and after team/role changes. Review items:

- Inactive users or users whose owner has left the organization.
- Service accounts without an owner or past their purpose.
- Unused tokens/passwords.
- Unassigned roles.
- Wildcard privileges without justification.
- Whether anonymous access is still needed.
- Whether the Default Role has overly broad baseline permissions.
- Group/member changes exposing private content through a broad endpoint.
- CI pipelines with out-of-scope publish/delete permissions.

Audits should record the owner, findings, exception expirations, and remediation tickets.

## 14. Common Errors and Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Login failed / 401 | Wrong password/token, wrong realm, expired credential | Verify realm, auth header, user state, and IdP |
| Login succeeds but GET 403 | Missing read privilege or role/group mapping | Check effective roles and repository privileges |
| Can browse but downloading artifact returns 403 | Has browse but missing read | Grant read if the task requires downloads |
| Not visible in search but direct GET URL works | Search privilege/behavior differs from direct read | Check nx-search-read, browse, and version |
| Maven/npm/Docker upload 403 | Missing add/edit or format-specific permission | Inspect HTTP method, repository privilege/client |
| PUT succeeds but POST fails | Has edit but missing add | Identify method, test on staging, grant required action |
| Narrow role yet user reads entire repo | Another role/Default Role/wildcard grants broad access | Audit all role assignments |
| User sees artifact via group but cannot access member URL | Has group permission, lacks direct member privilege | Group endpoint/member scope may be intentional |
| Anonymous reads private content | Anonymous wildcard read or group contains private member | Disable anonymous/custom role, split group |
| Role changed but behavior unchanged | Role via group/default/nested or permission cache/version | Compute effective roles, verify version, and re-test |
| Content Selector does not restrict user | Selector not attached to privilege/role or broad permission exists | Check selector chain and all roles |
| CI publishes to every repository | Overly broad wildcard/write privilege or admin token | Narrow role, rotate token, inspect logs |

### 14.1. Can Browse but Cannot Download

Browse and read are two different permissions. Consumers need read to download artifacts. If only UI browse/search is needed, do not automatically grant wildcard read; check behavior for your Nexus release because search privileges have changed across versions.

### 14.2. Has Read on Group but Cannot Read Member URL

This may be intended behavior: group permissions allow access via the group endpoint; group privileges do not automatically grant direct member access. Check the URL the client is using and the roles before changing configurations.

### 14.3. Content Selector Does Not Prevent Broad Permissions

Selectors only add content-restricted privileges; they do not deny. Find the other role or Default Role granting broad read and remove the inappropriate assignment. If data is genuinely private, separate repositories/groups along boundaries and grant read only to approved audiences.

### 14.4. Confusing Add/Edit with Deployment Policy

Add/edit controls HTTP operation permissions. Deployment Policy controls redeployment by path/version. If the goal is preventing release overwrites, configure Disable redeploy and test; do not use privileges as a substitute for Deployment Policy.

## 15. Hands-On Exercises

### Exercise 1 — Design Consumer and Publisher Roles

An organization has `maven-public` group, `maven-payments-releases` hosted, and `maven-analytics-releases` hosted.

1. Create `maven-public-consumer` with only browse/read on the public group.
2. Create `payments-publisher` with only add/edit on Payments hosted.
3. Assign roles to the corresponding groups.
4. Use test identities to verify GET/upload/delete.
5. Prove that the Payments publisher cannot publish to Analytics.

### Exercise 2 — Find the Privilege Leaking Private Packages

A user is designed to have only `payments-reader` yet can still download Analytics packages. Find all permission grant sources: Default Role, nested roles, group membership, wildcard repository privileges, anonymous role, or broad group read. Write a plan to remove inappropriate permissions.

### Exercise 3 — Content Selector for a Namespace

Create selector `/com/acme/payments/`, a privilege on Maven hosted, and assign it to the publisher role. Test Payments, Payroll, and Analytics paths; add a role with repository-wide read and observe why the selector does not revoke broad read.

### Exercise 4 — Add or Edit?

A Maven deploy pipeline uses PUT, while a Python upload uses POST. Explain which privileges may be needed for each request, why client method/version must be inspected, and the role of Deployment Policy in preventing redeploy.

### Exercise 5 — Anonymous Access

A public proxy lets unauthenticated developers download public packages; internal hosted repositories store confidential artifacts. Design a custom anonymous role with only read/browse on public repositories, ensure the public group contains no private hosted members, and test anonymous requests to private paths.

### Exercise 6 — Audit CI Credentials

A shared `ci-admin` token is used for PR, release, deploy, and cleanup. Design separate service accounts/roles/tokens for each job, and describe rotation/revocation and a test matrix.

## 16. Acceptance Checklist

- [ ] Every user/service account has a clear owner, purpose, and security realm.
- [ ] Group memberships and external identity mappings are verified.
- [ ] Roles are organized by responsibility, with descriptions and owners.
- [ ] Privileges include only the required repositories, namespaces, and actions.
- [ ] Read/browse are distinguished; consumers have read on the right repositories.
- [ ] Add/edit are chosen per HTTP method/client; not confused with Deployment Policy.
- [ ] Delete and administration are separated from publisher roles.
- [ ] No wildcards/`nx-all` outside approved exceptions.
- [ ] Default Role contains only baseline permissions for authenticated users.
- [ ] Anonymous access is disabled if unneeded; if needed, uses a custom repository-restricted role.
- [ ] No broad privileges override narrow selectors.
- [ ] Selectors are fully wired: selector → privilege → role → group/user.
- [ ] Group endpoints and direct member access are tested separately.
- [ ] Private hosted repositories are not unintentionally included in public groups.
- [ ] CI read, publish, deploy, and cleanup use separate identities.
- [ ] Tokens are not stored in Git/logs; expiry, rotation, and revocation procedures exist.
- [ ] ALLOW/DENY tested with each persona's identity.
- [ ] Users/roles/privileges audited periodically and after team/repository changes.
- [ ] Security API automation uses version-appropriate schemas, with review/audit/rollback.

## Official References

1. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): RBAC object model, privileges, content selectors, roles, default/anonymous roles, and least privilege.
2. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html): repository view/content selectors, browse/read, group privilege scope, and search version behavior.
3. [Sonatype — Users](https://help.sonatype.com/en/users.html): local users, realms, and external identity management.
4. [Sonatype — Roles](https://help.sonatype.com/en/roles.html): creating roles, including roles, and assigning privileges.
5. [Sonatype — Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): enabling/disabling anonymous access and privileges for the anonymous user.
6. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): CSEL, selector → privilege → role → user/group.
7. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): Default/Anonymous roles, least privilege, and complex selectors.
8. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): REST API for managing users, roles, and privileges.
9. [Sonatype Support — Difference between add and edit privileges](https://support.sonatype.com/hc/en-us/articles/360013609554-What-is-the-difference-between-add-and-edit-privileges-for-repositories): add corresponds to POST, edit corresponds to PUT, and deployment policy.
10. [Sonatype Support — List users and permissions in Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/360049994094-How-to-create-a-list-of-users-and-permissions-in-Nexus-Repository-3): API for listing users/roles and external realm limitations.
