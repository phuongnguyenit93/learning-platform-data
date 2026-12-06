# Distinguishing Identity Authentication from Operation Authorization

## 1. Objectives and Scope

In **Sonatype Nexus Repository**, the question "can the user log in?" and "what is the user allowed to do?" are two different questions. **Authentication** verifies the identity or identity source of a principal; **Authorization** decides which operations the principal is allowed to perform on the system and repositories.

This lesson belongs to the **Authentication** chapter and focuses on distinguishing these two concepts in Nexus operations. The content progresses from the request flow, Security Realms, local users, LDAP/SAML, user tokens, and anonymous access to roles, privileges, content selectors, and the REST API. Examples use self-hosted Nexus Repository 3 as the baseline; Cloud limitations are noted separately.

After this lesson, you will be able to analyze a request from credential to principal/realm/role/privilege; distinguish authentication failures from missing permissions; choose between local authentication, LDAP, SAML/SSO, user tokens, or anonymous access; design read-only/publisher/admin roles following least privilege; use content selectors; manage tokens and offboarding; and perform positive/negative permission testing.

> **Reference baseline:** 30/11/2026. Features and editions reflect current Sonatype documentation as of this date. User Tokens require a licensed entitlement; Nexus Repository Cloud has Sonatype-managed realms and does not allow anonymous access. Verify the edition, license, and build on your instance before applying.

## 2. Authentication and Authorization Are Two Different Steps

### 2.1. Authentication — Verifying the Principal

Authentication answers: Who sent the request? Is the credential/token/session valid? Is the identity verified through a local realm, LDAP, SAML/IdP, or another appropriate method? Which user/principal is the request associated with?

Authentication information can be a username/password, an SSO session, a user token, or a mechanism configured via an authentication realm. The outcome is either an identified **principal** or an authentication error such as 401.

### 2.2. Authorization — Deciding Operation Permissions

Authorization answers which repositories the principal is allowed to browse/read, whether it can upload or overwrite assets, whether it can create/delete repositories or modify security realms/users/roles, and whether it can access a specific path/format.

Nexus uses **roles**, **privileges**, and, when needed, **content selectors** to describe permissions. A principal that has authenticated successfully can still be denied due to missing permissions. The result is typically 403 or an access denied message depending on the endpoint/client.

### 2.3. High-Level Request Flow

~~~mermaid
flowchart TD
    A["Client sends request + credential"] --> B["Authentication"]
    B --> C{"Verified by Realm / IdP?"}
    C -->|No| D["401 / challenge / login failure"]
    C -->|Yes| E["Principal identified"]
    E --> F["Authorization: roles + privileges"]
    F --> G{"Permitted for operation/resource?"}
    G -->|No| H["403 / access denied"]
    G -->|Yes| I["Nexus executes operation"]
~~~

This is a conceptual model. Some format clients have challenge/response, token exchange, or an anonymous principal; status codes also depend on the endpoint, reverse proxy, and format. Do not classify an issue solely based on the text "login failed" in the UI.

### 2.4. Practical Examples

| Scenario | Authentication | Authorization | Conclusion |
|---|---|---|---|
| Build bot enters wrong token | Failed | Permission check not reached | Check credential/realm/token |
| Developer logs in via SAML successfully but cannot read Maven Hosted | Succeeded | Missing repository read privilege | Add role/privilege with the right scope |
| CI has read access but npm push fails | Succeeded | Missing add/edit on Hosted | Grant separate publisher privilege |
| User has read permission but wrong repository URL | May succeed | Cannot access resource at URL | Fix URL/format/path |
| Anonymous pulls a public repository | No personal authentication; uses anonymous principal | Anonymous role allows read | Does not prove a user logged in |

**Diagnostic rule:** verify the principal first; then verify roles/privileges; only at the end conclude that the URL or repository content is wrong.

## 3. Security Model in Nexus Repository

| Component | Role | Question |
|---|---|---|
| **Identity Provider / User Store** | Stores or verifies identities: local Nexus, LDAP, or SAML/SSO | Who is requesting access? |
| **Security Realm** | Source Nexus uses to authenticate users | Which realm verifies the principal? |
| **User / Principal** | Verified identity or anonymous identity | Who does the request belong to? |
| **Role** | Collection of privileges, assigned directly or via group/role mapping | Which permission group does the user belong to? |
| **Privilege** | Specific permission on the system, repository, or content | What operations are allowed? |
| **Content Selector** | Condition restricting content by format/repository/path | Which subset of content can be operated on? |
| **Anonymous profile** | Principal for requests without credentials | What are unauthenticated requests allowed to do? |

An authentication source **does not automatically determine all permissions**. LDAP can authenticate a user, but Nexus still needs external role mapping or role/privilege mapping. SAML can create a session for the UI, but format clients require an appropriate credential.

### 3.1. Permission Flow Example

Suppose user `linh` belongs to LDAP group `artifact-publishers`. Nexus authenticates `linh` from LDAP; external role mapping binds that group to role `python-publisher`; the role has the privilege to upload to `pypi-internal` Hosted. Result:

1. LDAP verifies the username/password.
2. Nexus identifies principal `linh`.
3. LDAP group mapping places `linh` into role `python-publisher`.
4. The role's privilege allows publishing to `pypi-internal`.
5. The same user may not have permission to push to Docker Hosted or delete repositories.

This separates the **identity source** from the **operation policy** to make user offboarding easier and constrain permissions.

## 4. Security Realms: Authentication Sources in Nexus

Realms determine which sources Nexus can recognize users from. In self-hosted deployments, administrators go to **Settings → Security → Realms** to add realms to the **Active** list.

Sonatype warns: **do not remove all active realms**. If every realm is disabled, Nexus may fail to authenticate even the administrator. The order of active realms affects priority if the same identifier appears across multiple realms.

### 4.1. Local Authentication

The Local Realm stores users directly in Nexus. This is convenient for bootstrap, special service accounts, or small environments:

- Manage users in the Nexus UI or REST API.
- Users are assigned roles/privileges in Nexus.
- Change/reset/disable passwords in Nexus.
- Offboarding requires actions in Nexus and control over related credentials/tokens.

The drawback is fragmented user lifecycle across systems. In larger organizations, manually managing local accounts easily leads to orphaned users and role drift.

### 4.2. LDAP

LDAP integrates the organization's directory service for centralized authentication. Nexus supports LDAP authentication and external role mapping:

1. Enable the **LDAP Realm** in Active Realms.
2. Configure the LDAP server connection, bind account, and search base according to the directory.
3. Verify user search, group search, and group membership mapping.
4. Create external role mappings to map LDAP groups to Nexus roles.
5. Test with a user in the right group and a user not in the group.

Sonatype recommends delegating authentication to LDAP and authorization to LDAP groups because it reduces user administration overhead. Nexus maintains an authentication information cache to reduce requests to LDAP; when updating group membership, be aware of the cache/refresh behavior of the current build.

**LDAP authentication does not mean a user automatically has repository permissions.** If login succeeds but returns 403, check external role mapping and privileges rather than randomly changing the bind password or realm order.

### 4.3. SAML / Single Sign-On

SAML connects Nexus with an Identity Provider so users can log in to the UI via SSO:

- The user selects Single Sign-On on the login screen.
- The IdP authenticates the user and returns the result to Nexus.
- Nexus creates a session for the UI.
- Roles can be assigned/mapped by an administrator in Nexus.
- Users can create a User Token for client tooling authentication.

**Maven, Docker, and npm format clients do not perform SAML browser login directly.** These clients need a User Token or another credential method supported by Nexus and the client. Therefore, SSO for the UI does not automatically make `mvn deploy`, `docker push`, or `npm publish` work.

Logging out of Nexus does not necessarily log out of the IdP. Similarly, disabling a user in the IdP prevents subsequent SAML logins, but tokens already created in Nexus may still exist; tokens must be revoked according to procedure.

### 4.4. OpenID Connect and External Realms

Current Authentication documentation lists external authentication integrations; self-hosted can configure external realms according to supported features/editions, while Cloud integrates Identity Providers through my.sonatype.com. OIDC or SAML configuration must follow release/deployment-specific guides; do not treat all IdP protocols as interchangeable.

### 4.5. Nexus Repository Cloud

| Item | Self-hosted | Nexus Repository Cloud |
|---|---|---|
| Realm management | Admin configures Active Realms | Sonatype-managed; users do not configure the realm list |
| Identity provider | LDAP/SAML/external realm per entitlement | Connected via my.sonatype.com / tenant's IdP |
| Anonymous access | Can be enabled/disabled and assigned roles | Not available |
| User Token | Per license entitlement | Supported per Cloud entitlement |
| Local user/security settings | Corresponding parts can be administered | Some functions are managed by Sonatype |

Do not apply self-hosted Active Realm modification instructions to a Cloud tenant.

## 5. User Tokens: Credentials for Format Clients

A User Token is a two-part token pair (token name and token passcode) that lets users use a token instead of plain username/password when tools connect to Nexus. This is a safer option than storing reusable personal passwords in Maven settings.xml, npmrc, Docker config, or pipelines.

### 5.1. Entitlement and Enablement

According to current documentation, User Tokens are only available in eligible licensed Nexus entitlements, such as Pro/Pro+ and Cloud. Administrators need the `nx-usertoken-settings` privilege to enable the feature under Settings → User Token.

When enabled, Nexus automatically adds and activates the **User Token Realm**. By default, this realm is placed at high priority; tokens are used first if there is a name collision between realms.

Additional options can be enabled:

- **Require User Tokens for Repository Authentication:** requires tokens for repository content access, both read and write.
- **User Token Expiration:** limits how many days a token remains valid. Documentation notes a default of 30 days and a range of 1–999 days; the feature was introduced in 3.69.0.

When enabling expiration on an existing deployment, the setting may also apply to existing tokens; previously created tokens may already be past the expiration limit measured from their creation date.

### 5.2. Format Clients and Tokens

| Client | Where is the token used? | Example location |
|---|---|---|
| Maven | Server credentials in settings.xml | ~/.m2/settings.xml |
| npm | Credentials/token per registry | User/project .npmrc |
| Docker | Docker login to registry host/port | Docker credential store/config |
| pip/Twine | HTTP auth suitable for the tool | .netrc/.pypirc or secret mechanism |
| Gradle | Maven repository credentials | CI secret/project configuration |

Each format client has its own rules for encoding and endpoints. Do not copy the raw token pair into an unsupported location.

### 5.3. Creating a Token in the UI

**Nexus One UI:**

1. Open **Account Settings → Tokens and Keys** from the user menu.
2. Select **User Token**.
3. Select **Generate Token**.
4. Save both parts of the token in a secret manager immediately after creation.

**Classic UI:**

1. Select the username in the top corner.
2. Open the **User Token** tab.
3. Select **Access User Token**.
4. Re-authenticate as prompted.
5. Back up the token name/passcode securely.

Users need the `nx-usertoken-current` privilege to view/access their own user token. Do not send tokens via email/chat/tickets; do not paste them into consoles with command tracing enabled.

### 5.4. Require User Tokens and the Characteristic 401 Error

If an admin enables **Require User Tokens for Repository Authentication**, repository content requests using plain username/password may return:

~~~text
401 Content access is protected by token
~~~

This does not necessarily mean the password is wrong; it may be a policy enforcing token name/passcode. Check the exact message, User Token configuration, and client credentials. **Docker nuance:** requiring tokens for repository authentication does not take effect if the Docker repository has Allow anonymous Docker pull enabled; design both settings consistently.

### 5.5. Rotate, Expire, and Revoke

Token processes should have a clear owner and consuming application for each token; scheduled expiration/rotation; secret store replacement of old tokens via zero-downtime deployment procedures; revoking old tokens after verifying new clients work; and handling lost runners, user offboarding, or suspected credential exposure.

Admins can manage user tokens via the UI or the User Tokens API if entitlements/privileges allow. The API supports creating, retrieving metadata, listing, and deleting tokens; the passcode is only shown at creation time, so it must be stored immediately in a secret manager.

## 6. Anonymous Access: Requests Without Credentials

Anonymous Access allows unauthenticated requests to use the anonymous user profile and role. This is a dedicated principal; unauthenticated requests are granted the privileges of the anonymous user.

In self-hosted deployments, Nexus One UI typically has this at **Settings → Security → Anonymous Access**; Classic UI has the corresponding section. `nx-settings` read/update privileges are required to view and change the configuration.

### 6.1. Default Anonymous Role

Sonatype documentation describes the default `nx-anonymous` role as read-only, typically including:

- `nx-healthcheck-read`
- `nx-search-read`
- `nx-repository-view-*-*-read`
- `nx-repository-view-*-*-browse`

The default role can open read/browse across many repositories. If only certain public packages should be downloaded anonymously, create a custom role with minimal scope instead of opening everything.

### 6.2. When to Enable Anonymous Access

It may be appropriate when public artifacts need to be downloaded without issuing identities to every consumer, for package mirrors serving only trusted networks without private artifacts, or for approved public-read endpoints with controlled content.

Do not enable it just to fix 401/403 errors. Before enabling, evaluate which repositories will become public, whether search/browse exposes metadata, and whether anonymous Docker pull is needed.

### 6.3. Docker Has Its Own Anonymous Setting

Global Anonymous Access governs many anonymous actions across formats. Docker pull additionally requires **Allow anonymous Docker pull** on each Docker repository. Therefore, enabling global anonymous access does not guarantee Docker pull works; enabling Docker anonymous without managing global permissions also does not replace role policy.

### 6.4. Cloud

Nexus Repository Cloud **does not provide anonymous access**. All client access requires authentication; do not use self-hosted anonymous examples in Cloud.

## 7. Authorization: Roles and Privileges

Nexus uses RBAC to assign permission sets to users/groups. A **Role** is a collection of privileges; a **privilege** represents a specific scoped action or access right.

### 7.1. Common Privilege Groups

| Group | Example | Used for |
|---|---|---|
| Repository view | read, browse | Downloading assets or viewing lists/content |
| Repository edit | add, edit, delete | Uploading, modifying, or deleting components depending on format |
| Repository administration | nx-repository-admin-*-* | Managing repository configuration |
| Search | nx-search-read | Querying via Search API/UI |
| User/security | nx-users, nx-roles, nx-ldap-all, nx-settings | Managing users, roles, realms/settings |
| System/task | nx-tasks, health/system privileges | Administering tasks and system status |

Privilege names and semantics can vary by version/format. Create privileges from the UI or the API docs of the server itself; do not hardcode wildcards without understanding their meaning.

### 7.2. Repository Privileges: Read, Browse, and Write

- **Read:** allows accessing/downloading protected assets or content.
- **Browse:** allows browsing/viewing metadata/listings depending on the API/UI.

A consumer may need both if the tool reads listings before downloading; do not assume one privilege covers all cases. Verify with the actual client/workflow.

Write permissions typically include add/edit/delete depending on operation and format. A CI publisher does not need system-wide browse/search permissions or permission to delete repositories.

### 7.3. Job-Based Role Models

| Role | Typical Privileges | Do Not Grant |
|---|---|---|
| maven-consumer | Read/browse on Maven Group | Add/edit/delete |
| maven-publisher | Add/edit on specific Maven Hosted | Repository admin, full-repo delete |
| docker-puller | Read/browse on Docker Group | Push |
| docker-publisher | Add/edit on Docker Hosted | System admin |
| repo-auditor | Search/read/browse | Configuration changes |
| repo-operator | Manage repositories within assigned scope | Default nx-admin |

These roles are examples; exact privileges must be confirmed per format and API action.

### 7.4. Least Privilege

Following the **Principle of Least Privilege**, each user, process, and build job receives only the minimum permissions needed to complete its work:

- Pull request pipelines only read dependencies and push images to a sandbox Hosted repository if approved.
- Release pipelines publish to a specific Hosted repository.
- Developers read via a Group and do not use a publisher account to install packages.
- Nexus administrators use dedicated accounts with MFA/SSO and do not use them for routine scripts.
- The anonymous role only has read permission on truly public repositories.

## 8. Content Selectors: Restricting Content Deeper Than Repositories

Repository-level privileges can be too broad when multiple teams share a Hosted repository. **Content Selectors** allow filtering content by repository, format, path, or attributes supported by Nexus; roles/privileges combine with selectors to scope permissions.

For example, a team may only need packages under namespace/path `com/acme/team-a/` in a Maven repository. A selector can restrict the privilege to that content group rather than the entire repository. Selector syntax and available attributes depend on format/version; test on staging.

A Content Selector is not an authentication method. It only affects authorization after the principal has been identified. An incorrect or overly broad selector can cause users to lose valid access or see unintended content.

### 8.1. Selector Design Workflow

1. Identify the repository and format to restrict.
2. Identify the paths/coordinates/content belonging to the team.
3. Create the selector via UI/API using supported syntax.
4. Bind the selector to a privilege with the right operation type.
5. Assign that privilege to a role.
6. Test with a user inside the team and a user outside the team.
7. Test both read and write; a read selector does not implicitly restrict other privileges.

Do not use selectors as a substitute for namespace governance or dependency source verification. For Maven/npm with overlapping package names, control Group member order, upstream sources, and dependency confusion policies.

## 9. REST API and Permission Operations

Nexus provides the Security Management API for users, roles, privileges, content selectors, and certain external authentication configurations. Detailed endpoints/payloads may vary by version; check **System → API** on your instance for the matching OpenAPI/Swagger specification.

### 9.1. Listing Users and Roles

Common endpoint examples in Nexus Repository 3:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/users"

curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/roles"
~~~

Sonatype Support notes that querying users in external realms such as LDAP is limited to returning 100 users by design to avoid memory pressure. Do not treat the first list result as a full export of a large directory.

### 9.2. Controlling REST API Usage

- Use a service account with the necessary read permissions for auditing.
- Only security administrator roles may modify users/roles/realms.
- Do not put literal passwords in scripts; use a credential manager/CI secret.
- Record audit logs/change tickets for every permission mutation.
- Run negative tests after changes.

Do not send POST/PUT/DELETE requests in production based solely on examples; verify payload schemas in the instance's API Reference and obtain approval for permission-changing operations.

## 10. SSO, SCIM, and User Lifecycle

### 10.1. SSO Does Not Equal User Provisioning

SAML/SSO handles login, but Sonatype notes that **SCIM is not directly supported** in Nexus Repository. User provisioning/deprovisioning and group membership changes from the IdP do not automatically synchronize completely into Nexus. External role mappings and user/role management still need to be handled manually or via governed API integrations.

This means:

- Disabling a user at the IdP can block subsequent SAML logins.
- User tokens already created in Nexus can remain until revoked/expired.
- Group membership changes on the IdP side may require syncing external role mappings/identity state through supported means.
- Do not assume deleting a user in the IdP deletes every credential/token in Nexus.

### 10.2. Controlled Offboarding

1. Disable the identity in the IdP/LDAP per HR/security procedures.
2. Revoke the user's tokens in Nexus, including tokens used by build runners.
3. Check local users, service accounts, and role assignments if applicable.
4. Rotate relevant shared secrets.
5. Check access logs, last activity, and jobs using tokens.
6. Verify the user can no longer log in to the UI or access repository content.

### 10.3. LDAP → SAML Migration

Sonatype provides guidance for migrating user tokens from LDAP to SAML under certain conditions, including compatible username/role/group mappings; a built-in task was introduced in 3.80.0. Do not manually edit the token database or run outdated scripts for the wrong version. Test on staging, back up, and follow the release's runbook.

## 11. Permissions Cache

Starting in **Nexus Repository 3.89.0**, Sonatype added a permissions cache to store computed permissions per user and reuse them across checks, reducing recomputation. The cache automatically clears on security changes such as user roles or authorization settings.

Operational points:

- After changing roles/privileges via UI/API, Nexus handles the cache automatically through supported mechanisms.
- If permissions do not update, record the timestamp and change, verify the node/build, and inspect logs first.
- For HA/multi-node setups, check propagation and per-node status per documentation.
- Do not restart or delete data/cache manually as a first reflex.

Documentation notes it can be disabled via the property `nexus.security.principal.permissions.cache.enabled=false` in nexus.properties, but this is an operational configuration intervention; only consider it when requested by Sonatype support/runbook and after evaluating performance impact.

## 12. Authentication and Authorization Test Matrix

Every security change should have both **positive** and **negative tests**. Do not just verify that an admin can log in.

| Principal | Authentication test | Authorization test | Expected |
|---|---|---|---|
| LDAP Developer | UI login or client token | Read Group, cannot push Hosted | Read passes, write denied |
| CI publisher | Valid user token | Upload to target Hosted, cannot upload elsewhere | Scoped write passes |
| Anonymous | Request without credential | Read only approved public repo | Public read passes; private denied |
| Auditor | Login/local/SSO | Browse/search within scope | Cannot modify config |
| Disabled user | Old credential | Repository access | Login/token denied or token revoked |
| Expired token | Use expired token | Read/write content | Authentication denied |
| User outside LDAP group | LDAP login succeeds | Read/write protected repo | Lacks corresponding privilege |

### 12.1. Diagnosing Status Codes and Messages

| Signal | Check First | Do Not Infer |
|---|---|---|
| 401 Unauthorized | Credential, active realm, token realm, token expiry, auth challenge | Do not assume missing read privilege |
| 401 Content access is protected by token | Require User Tokens setting, client using plain password | Not necessarily wrong token passcode |
| 403 Forbidden | Whether principal is identified; role/privilege/selector | Do not change realm to grant permissions |
| 404 Not Found | Repository URL, format/path, Group member, content | Endpoint may hide unauthorized resources; check logs |
| UI login passes but Maven/Docker/npm fails | Client SSO/token support, registry host/realm, credential format | Do not assume SSO cookie is used by CLI |
| Anonymous read too broad | Anonymous role and repository exposure | No need to grant admin to investigate |
| New user has auth but no permissions | LDAP group mapping/SAML role assignment | Do not add nx-admin as a workaround |

## 13. Security Design Checklist

- [ ] Identify the principal source for each user/service account group.
- [ ] Active Realms are intentionally ordered; never disable all realms.
- [ ] LDAP/SAML/SSO configured per official IdP guidance and fallback tested.
- [ ] Authentication and authorization documented separately in the design.
- [ ] Roles contain only required privileges; never grant nx-admin out of habit.
- [ ] Read, browse, add, edit, delete, and repository admin are properly separated.
- [ ] Content Selectors tested positively/negatively when path restrictions are needed.
- [ ] User Tokens enabled only when license/entitlement allows; tokens protected with expiry/rotation.
- [ ] SAML/format clients have dedicated token mechanisms; do not expect Maven/Docker/npm browser SSO.
- [ ] Anonymous access disabled if unnecessary; if enabled, custom role reads only public scope.
- [ ] Docker anonymous pull additionally evaluated at repository-level.
- [ ] Cloud tenants are not designed around anonymous access or self-hosted Realm manipulation.
- [ ] SCIM is not assumed available; offboarding/token revocation processes exist.
- [ ] Permissions cache behavior known for the build; do not arbitrarily delete cache/database.
- [ ] REST API mutations have schema validation, auditing, and change control.
- [ ] Positive/negative tests run after every permission change.

## 14. Practice Lab: User Can Log In but Cannot Publish

**Context:** An organization runs self-hosted Nexus. Developer `minh` logs in to the UI via SAML successfully. However, Maven deploy to Hosted returns 403. An admin considers adding the Administrator role as a quick fix.

### Task A — Analyze the Flow

1. Which step does SAML success prove?
2. Can the Maven command use the SAML browser session?
3. Does 403 more likely belong to Authentication or Authorization?
4. Which credential is suitable for the Maven client?
5. Which roles/privileges should be checked before granting additional access?

### Task B — Fix with Least Privilege

1. Confirm `minh` is a principal from the SAML realm.
2. Create/assign a User Token per entitlement and policy.
3. Configure Maven settings.xml using the token in a secret store.
4. Create role `maven-publisher-team-a` with add/edit on the assigned Maven Hosted repository.
5. Do not grant delete, repository admin, or nx-admin unless the workflow requires it.
6. Test deploying to the in-scope Hosted repository.
7. Test deploying to another team's Hosted repository; it must be denied.
8. Test downloading from the Group using a read role.

### Task C — Handle Offboarding

Suppose `minh` leaves the team:

1. Disable the account in the IdP.
2. Revoke the token in Nexus.
3. Remove role mapping/team assignment per procedure.
4. Rotate pipeline tokens if secrets were shared.
5. Verify old requests no longer have access.

### Guided Answers

- SAML login proves the IdP authenticated the user and Nexus created a session; it does not prove publish permission.
- Maven format client does not use SAML browser SSO directly; use a user token or supported auth method.
- 403 leans toward Authorization; check role/privilege/repository mapping.
- User Tokens require an eligible entitlement; it is not a default feature in every Community installation.
- A publisher role only needs add/edit on the target Hosted repository; it does not need Administrator.
- Disabling a user in SAML does not automatically revoke Nexus user tokens; handle tokens separately.

**Pass criteria:** able to explain auth vs authorization, pinpoint the failure point, configure client credentials properly, grant least privilege, and demonstrate a negative access test.

## 15. Official References

1. [Sonatype — Authentication](https://help.sonatype.com/en/authentication.html): authentication methods, realms, local/anonymous/user tokens.
2. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): Active Realms, priority order, and Nexus Cloud limitations.
3. [Sonatype — LDAP](https://help.sonatype.com/en/ldap.html): LDAP authentication, external role mapping, and group mapping.
4. [Sonatype — SAML](https://help.sonatype.com/en/saml.html): SSO, format client user tokens, revoking access.
5. [Sonatype — User Tokens](https://help.sonatype.com/en/user-tokens.html): enablement, entitlement, token generation, expiration, and User Token Realm.
6. [Sonatype — Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): anonymous role, permissions, and Docker-specific setting.
7. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): roles, privileges, least privilege, and permissions cache.
8. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): users, roles, privileges, content selectors, and external auth.
9. [Sonatype — User Tokens API](https://help.sonatype.com/en/user-tokens-api.html): create, list, metadata, and revoke user tokens.
10. [Sonatype — Migrating User Tokens from LDAP to SAML](https://help.sonatype.com/en/migrating-from-ldap-to-saml.html): token migration and built-in task since 3.80.

**Takeaway:** Authentication identifies a principal via realm/IdP/credential; Authorization decides what the principal can do using roles, privileges, and content selectors. Successful login does not automatically grant publish permission. SAML for the UI does not mean Maven/Docker/npm clients use SSO directly; format clients need compatible credentials/tokens. Secure Nexus design separates read/write/admin, tightly controls anonymous access and user tokens, and tests both allowed and denied permissions.