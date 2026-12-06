# Configuring Realms and Authentication Processing Order

> **Chapter:** Authentication  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across build/release pipelines; covering hosted/proxy/group repositories, Maven, npm, Docker registry, access control, retention, CI/CD, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Explain that a Security Realm is the component that recognizes and verifies credentials per authentication mechanism.
2. Distinguish authentication realms from identity sources, users/groups, and repository privileges.
3. Understand why the order of active realms matters when multiple realms can process requests or credentials.
4. Select appropriate realms for local users, LDAP, and Docker, npm, and NuGet token/API-key flows.
5. Modify active realms safely, verify ordering, and preserve administrative login paths.
6. Diagnose 401/403 errors, token failures, inconsistent logins, and issues after realm changes.

## 1. Where Do Realms Fit in the Authentication Chain?

Nexus Repository has multiple mechanisms for receiving credentials. A request may carry a username/password via HTTP Basic, a bearer token, an API key, or authentication information supplied by an external identity system. A **Security Realm** is the extension component Nexus uses to recognize and process those authentication styles.

Four concepts must be separated:

| Concept | Question Answered | Example |
| --- | --- | --- |
| Security Realm | Which authentication mechanism does the request use and how is the credential processed? | Nexus local realm, LDAP realm, Docker Bearer Token Realm |
| Identity source | Where are identities managed? | Nexus local users, LDAP directory |
| User/group/role | Which identity and groups is the request bound to? | `ci-publisher`, `platform-readers` |
| Authorization privilege | What is the identity allowed to do on repositories? | Read `maven-public`, publish `maven-releases` |

A user who authenticates successfully does not necessarily have permission to read or publish to a repository. Conversely, creating roles/privileges will not make an invalid credential valid.

~~~mermaid
flowchart TD
    A["Client sends request + credential"] --> B["Nexus receives request"]
    B --> C["Active realms process matching authentication mechanism"]
    C --> D{"Authentication succeeded?"}
    D -->|No| E["401 / challenge / deny"]
    D -->|Yes| F["Identify user and groups"]
    F --> G["Authorization checks privileges"]
    G --> H{"Permitted?"}
    H -->|Yes| I["Execute repository operation"]
    H -->|No| J["403 / deny"]
~~~

Actual HTTP status codes also depend on the endpoint, anonymous access, client, reverse proxy, and challenge type. The diagram shows the core logic, not a guarantee that every request returns a fixed status code.

## 2. What Is a Security Realm?

Nexus can activate multiple realms to support different protocols and identity sources.

| Realm / Mechanism | Role | Common Use Cases |
| --- | --- | --- |
| Nexus Authenticating Realm | Authenticates local accounts managed by Nexus | Local admins, developers, or service accounts |
| LDAP Realm | Integrates identity authentication via LDAP | Enterprise directory users |
| Docker Bearer Token Realm | Supports Docker Registry client bearer-token challenge/flow | docker login, image pull/push |
| npm Bearer Token Realm | Handles token flows used by npm clients with registries | npm install, npm publish |
| NuGet API-Key Realm | Handles API keys sent by NuGet clients to repositories | Pushing packages via NuGet CLI/dotnet |
| Other integrated realms | Supports specialized mechanisms by version/edition | Specific integrations or clients |

Display names and availability vary by Nexus Repository version/edition. Check **Security → Realms** on your running instance and corresponding documentation. Do not assume every realm in the table is present or supported identically across all builds.

### 2.1. Realms and Identity Sources Are Not the Same

The local realm handles local accounts; the LDAP Realm connects to a configured directory. After authentication, an LDAP user still needs to be mapped to appropriate Nexus roles/groups/privileges.

Token realms are also not necessarily where users are created. They can receive tokens from clients, verify them, and bind the request to the corresponding identity per Nexus mechanics.

### 2.2. A Realm Is Not a Repository

A realm is an authentication mechanism at the security layer. A repository is the target the request wants to access. The Docker Bearer Token Realm is not a Docker repository; activating the realm does not create a registry endpoint or grant permission to push images.

Similarly, the npm Bearer Token Realm does not replace npm hosted/proxy/group repositories. Clients still need the correct URL and a user/token with permissions on the target repository.

## 3. Active Realms and Processing Order

On the **Security → Realms** page, Nexus allows administrators to select active realms from available realms. When multiple authentication mechanisms are enabled, the ordering of the active list is part of the security configuration that must be managed deliberately.

Order matters because a request may be inspected by multiple mechanisms or supported realms. For example, a client sends an HTTP Authorization header; Nexus needs to recognize whether it is Basic or Bearer and apply the appropriate mechanism. A realm that handles the request successfully can establish the identity for the request; behavior when a realm does not recognize or cannot authenticate a credential depends on the realm type and version.

**Do not interpret order via simplistic rules like "the first realm always wins" or "Nexus always tries every realm until one succeeds".** Exact behavior depends on the realm type, credential scheme, version, and how the request is sent. When changing order, use real clients and a test matrix to prove the outcome.

### 3.1. Ordering Principles

- Enable only the realms clients actually need; do not enable all of them "just to be sure".
- Keep the realm that authenticates needed admin/local accounts for operations.
- Enable token/API-key realms for ecosystems that require them, such as Docker, npm, or NuGet.
- Keep directory-integration realms needed for enterprise users.
- Consider which realms handle general protocols and which serve specific clients/endpoints.
- Test Basic, Bearer/API key, anonymous, and revoked-user requests in a lab environment before applying to production.
- Document the list, order, rationale, and rollback procedure.

An order suitable for one Nexus instance may not suit another. Do not copy an active realm list from another environment without testing local protocols and user flows.

### 3.2. Realm Inventory Example

The table below is an inventory template, not a mandatory default order:

| Realm | Needs Enabling? | Consuming Clients | Required Tests |
| --- | --- | --- | --- |
| Nexus Authenticating Realm | Per local account model | UI/API and clients using local users | Local user login |
| LDAP Realm | If org uses LDAP | Directory users | Login, group mapping, LDAP outage |
| Docker Bearer Token Realm | If providing Docker registry auth | Docker/OCI | /v2/, challenge, login, pull/push |
| npm Bearer Token Realm | If providing npm auth tokens | npm CLI | npm view, install, and publish |
| NuGet API-Key Realm | If NuGet push flow is needed | NuGet CLI/dotnet | Restore and push via hosted |
| Anonymous access | Not a realm | Clients sending no credentials | Read only if policy allows; write must be blocked |

Anonymous access is an access/identity option and should not be mislabeled as a Security Realm.

## 4. Realm Groups and How They Interact

### 4.1. Local Authentication and LDAP

If an enterprise uses local Nexus users, the local authenticating realm must be configured. If using LDAP, Nexus needs directory connectivity and configured bind/search/group mappings.

For requests from an LDAP user:

1. The client sends credentials using a supported auth scheme.
2. The LDAP realm authenticates against the directory.
3. Nexus resolves user/groups per mappings.
4. Authorization checks privileges on the repository.

If an LDAP outage or group mapping error occurs, users may lose access even when Nexus repositories are healthy. Switching to local accounts should only be a controlled break-glass procedure, not a long-term fix for LDAP.

### 4.2. Docker Bearer Token Realm

Docker Registry clients typically access /v2/ and may receive a WWW-Authenticate challenge pointing to a token service. The token flow must stay consistent across the Docker client, Nexus, reverse proxy, and corresponding realm.

Checks:

- Docker Bearer Token Realm is enabled per version instructions.
- Challenges return a realm/service URL reachable by the Docker client.
- Reverse proxies preserve required headers like WWW-Authenticate and request authorization.
- Users/service accounts have pull or push permissions on the right repository.
- TLS certificates are valid on both registry and token endpoints.

The realm supports authenticating Docker requests; it does not create connector ports, virtual hosts, Docker hosted/proxy/group repositories, or repository privileges.

### 4.3. npm Bearer Token Realm

The npm CLI can store and send tokens bound to registry URLs in .npmrc. When using tokens, Nexus must have the realm supporting that flow.

Credentials must match the right host/path; read tokens target groups, publish tokens target hosted repositories. When npm ci succeeds but npm publish is denied, compare endpoints and permissions before altering realm order.

### 4.4. NuGet API-Key Realm

NuGet clients can send an API key during push operations per the NuGet protocol. Nexus needs the appropriate realm/mechanism to recognize that request. An API key is not automatically equivalent to an admin password; how Nexus verifies and maps credentials depends on configuration and version.

Verify specifically:

- Whether the client uses NuGet v2 or v3 endpoints.
- Push URL points to a hosted repository.
- API key/credential is passed properly.
- The user has publish privileges on the hosted repository.
- Restore sources/groups and push endpoints are separated.

## 5. Active Realm Order and Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Local user cannot log in | Local realm inactive or request handled by another mechanism | Active list, auth logs, test lab local account |
| LDAP user login fails | LDAP realm/connection/group mapping error | Directory connectivity, bind/search, and mappings |
| Docker returns repeated 401s | Missing Bearer realm, wrong challenge/token URL, or proxy drops headers | /v2/, WWW-Authenticate, realm and proxy logs |
| npm token rejected | npm Bearer Token Realm disabled or wrong token path/scope | Active realms, .npmrc, token host/path |
| NuGet push auth error | API-Key Realm/endpoint/client flow incompatible | NuGet client version, push URL, auth logs |
| Login succeeds but pull/push returns 403 | Authentication succeeded but missing privilege | Roles, repositories, and required actions |
| One client works, another fails after change | Realm order or auth schemes handled differently | Compare headers/client versions and test each flow |
| Anonymous can read unexpectedly | Broad anonymous access/repository privileges | Anonymous user, repository privileges |
| Admin UI/API breaks after removing realm | Removed realm still needed for that user flow | Restore configuration per rollback |

### 5.1. Do Not Use Status Codes as the Sole Diagnosis

- 401 Unauthorized usually relates to missing/wrong credentials or challenges, though proxies/clients can alter behavior.
- 403 Forbidden usually indicates the user was identified but the action is not permitted; verify identity and privileges.
- 404 Not Found may be a wrong path/repository/package or a response used to avoid disclosing resources.
- 5xx may come from Nexus, LDAP, token service, reverse proxy, or upstream.

Inspect Nexus request/auth logs alongside reverse proxy and client logs. Never write raw tokens/passwords into investigation logs.

## 6. Safe Procedure for Changing Active Realms

Changing realms can break administrative login or disrupt active clients. Before editing production, prepare:

1. **Client inventory:** Maven, npm, Docker, NuGet, UI/API, and active integrations.
2. **Identity source inventory:** local users, LDAP users/groups, service accounts, tokens, and anonymous behavior.
3. **Snapshot current config:** list of active realms and order; record timestamp/operator.
4. **Identify request flows:** whether clients send Basic, Bearer, API keys, or other credentials; check challenges.
5. **Prepare test identities:** local reader, LDAP reader, service account publisher, and anonymous test if applicable.
6. **Change within an approved window:** enable needed realms or adjust order one change at a time.
7. **Test immediately:** admin UI/API, local/LDAP login, Docker /v2/, npm read/publish, NuGet restore/push.
8. **Monitor logs:** spikes in 401/403, login failures, token challenges, repository requests, and latency.
9. **Rollback:** restore the prior list/order if essential flows fail.

Do not delete users or reset credentials when the actual issue is realm order. Do not change multiple realms and privileges simultaneously because it makes pinpointing regressions difficult.

## 7. Separating Realms from Roles and Privileges

After authentication, Nexus checks permissions. Design roles by job function:

| Group | Illustrative Permissions | Do Not Grant |
| --- | --- | --- |
| Developer | Read group repositories | Repository admin |
| CI consumer | Read dependencies/images from groups | Write/delete |
| CI publisher | Add/publish to assigned hosted repos | Admin, full-repo cleanup |
| Repository operator | Manage repositories per duties | Shared credentials with builds |
| Nexus administrator | Security, realms, and instance config | Credentials used in routine jobs |

For example: enabling the Docker Bearer Token Realm allows Docker requests to authenticate per protocol flow; service account ci-image-publisher still needs push privileges on the Docker hosted repository. If the account only has read on a group, pushes will fail even with a valid token.

The same applies to npm and NuGet: token realms do not replace roles, and roles do not replace correct endpoints.

## 8. Client Testing Examples

### 8.1. Local Users and LDAP

Test from UI/API or organization-supported tools, recording:

- The user identity recognized by Nexus.
- Which realm/identity source processed the request per available logs.
- User/group mapping and read privileges on a lab repository.
- Result when the user is disabled or credentials expire.

Do not test with the primary admin account in repeated bad-login tests; use a lab account and avoid lockouts.

### 8.2. Docker

~~~bash
curl -i https://docker.example.com/v2/
docker login docker.example.com
docker pull docker.example.com/team/base-image:1.0.0
~~~

/v2/ may return 401 with a challenge when anonymous access is off; that can be a normal step of the bearer flow. Proceed to check the token realm, login, and pull with a user holding read permissions.

### 8.3. npm

~~~bash
npm whoami --registry=https://nexus.example.com/repository/npm-all/
npm view @example/ui-kit version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

npm whoami depends on endpoint/client support; if unavailable, verify package read requests and auth logs. Test publishing a test package/version to npm hosted using a lab publisher account.

### 8.4. NuGet

~~~bash
dotnet nuget list source
dotnet restore Sample.sln --configfile NuGet.Config
~~~

Restore uses the appropriate source/group; test pushing a lab package to NuGet hosted using the upload endpoint/API key published by Nexus. Never assume a group can be used as a push target.

## 9. Observability and Auditing

Monitor these metrics/events after realm changes:

- Login failures/401 counts by client and repository.
- 403 rates by user/role, helping identify missing privileges.
- Token challenge requests and token exchange errors.
- LDAP bind/search/group mapping failures.
- Active realm changes and who made them.
- Credentials/tokens created, rotated, and revoked per supported audit workflows.
- CI pull/push success rates and recovery time after changes.

Not every Nexus edition/version exposes identically named metrics. You can combine request logs, audit logs, reverse proxy logs, and CI telemetry. Mask or strip Authorization headers, API keys, passwords, and tokens from centralized logs.

### 9.1. Change Record Template

| Field | Content |
| --- | --- |
| Purpose | Which client/flow requires the realm |
| Nexus version | Version/edition |
| Prior state | Active realms + order |
| Change | Realm added/removed/moved |
| Test identities | Local, LDAP, read-only, publisher |
| Tests | UI, API, Docker, npm, NuGet |
| Result | Status and secret-sanitized log references |
| Rollback | Previous order config and operator |
| Monitoring | 401/403, auth errors, CI failures |

## 10. Practice Lab: Ordering Realms for Multiple Ecosystems

**Context:** A Nexus instance serves local administrators, LDAP developer accounts, Docker registry, npm registry, and NuGet hosted. CI needs to pull dependencies/images and publish packages using service accounts.

### Task A — Inventory

List available and active realms on the lab instance. Document each client, auth scheme, and identity source. Flag realms with no active clients for evaluation rather than disabling automatically.

### Task B — Build a Justified Order

1. Ensure a local or break-glass admin path is verified.
2. Activate realms needed for local/LDAP users.
3. Activate Docker/npm/NuGet token/API-key realms only when repositories/clients actually use them.
4. Record the active order per the actual UI.
5. Explain why each realm is needed and which requests will use it.
6. Choose a test order in the lab; do not assume a sample order is the default for all versions.

### Task C — Test Matrix

| Test | Client / Identity | Operation | Outcome to Verify |
| --- | --- | --- | --- |
| A | Lab local admin | UI/API login | Administration continues working |
| B | LDAP developer | Read lab repository | Auth and group mapping work |
| C | Docker read user | /v2/, login, pull | Bearer flow and read privilege work |
| D | Docker publisher | Push lab image to hosted | Write privilege works |
| E | npm read user | npm view via group | Token recognized, read works |
| F | npm publisher | Publish lab package to hosted | Token and write privilege work |
| G | NuGet consumer | Restore via group | Source/auth work properly |
| H | NuGet publisher | Push lab package to hosted | API key/auth and write privilege work |
| I | Anonymous | Request per policy | Only permitted actions succeed |
| J | User lacking privilege | Attempt write to hosted | Denied at authorization layer |

### Task D — Rollback Drill

In the lab, remove a realm that a test client depends on, observe the symptoms, then restore the previous list/order. Document the difference between auth errors and privilege errors. Never perform this drill on a live production instance serving users.

### Acceptance Report

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Active realms | Realm names in exact UI order |
| Identity sources | Local/LDAP/SSO |
| Clients | Maven, npm, Docker, NuGet, UI/API |
| Auth schemes | Basic, Bearer, API key, or other mechanism |
| Roles | Read/publish/admin per duty |
| Tests | Login, challenge, pull, push, restore |
| Audit | Timestamp/operator of realm change and sanitized logs |
| Rollback | Pre-change configuration and recovery result |

### Self-Assessment Questions

1. How does a Security Realm differ from an identity source?
2. Why does enabling Docker Bearer Token Realm not automatically create a Docker repository?
3. How can realm order affect requests when multiple authentication mechanisms are enabled?
4. Why shouldn't you say "the first realm always wins" without verifying version behavior?
5. How does authentication differ from authorization?
6. Why can a valid token still receive 403 when publishing?
7. When do you need Nexus Authenticating Realm vs. LDAP Realm?
8. Which client flows do Docker/npm/NuGet token realms handle?
9. Before changing active realms in production, what must you inventory and keep for rollback?
10. Why shouldn't you enable every realm just in case a new client arrives?
11. How do you distinguish 401, 403, wrong endpoint, and upstream failures?
12. What information must be recorded in a change record after modifying realms?

## 11. Takeaways

- **Realms are protocol-based credential authentication mechanisms; roles/privileges are the authorization layer.** The two layers relate but do not replace each other.
- Nexus can use local authentication, LDAP, and token/API-key realms for Docker, npm, NuGet, or other supported clients. Names and availability vary by version/edition.
- Active realm lists and their order must be managed intentionally. Behavior depends on realm, auth scheme, and version; do not apply a "first realm wins" rule to every case.
- Enable only the realms clients actually use; maintain a verified admin/local or break-glass login path.
- Test Basic/Bearer/API keys, local/LDAP, anonymous, read-only, and publisher flows separately. After authentication, verify privileges on the target repository.
- When making changes, snapshot the prior configuration, change one step at a time, run the client matrix, monitor auth logs, and keep a rollback ready.
- Never log tokens/passwords; manage service accounts, rotate/revoke credentials, and audit realm changes per procedure.

## References

- [Sonatype — Security in Nexus Repository](https://help.sonatype.com/en/security.html)
- [Sonatype — Realms](https://help.sonatype.com/en/realms.html)
- [Sonatype — LDAP Configuration](https://help.sonatype.com/en/ldap.html)
- [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-registry.html)
- [Sonatype — npm Repositories](https://help.sonatype.com/en/npm-registry.html)