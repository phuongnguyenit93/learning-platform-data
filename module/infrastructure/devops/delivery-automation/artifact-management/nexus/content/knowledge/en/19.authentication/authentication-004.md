# Evaluating User Tokens or Token Mechanisms by Edition and Protocol

## 1. No Single Token Type Fits Every Client

Nexus Repository supports multiple authentication methods: local accounts, external identity providers/realms, policy-based anonymous access, user tokens, and protocol-specific tokens. The fact that a client can log in with a username/password does not mean it can send a Bearer token; a registry using a bearer challenge also does not mean every token goes directly into the Authorization header.

This lesson belongs to the **Authentication** chapter of the Sonatype Nexus Repository operations module. Its goal is to select user tokens or token mechanisms that fit your edition/license, Nexus version, and package manager capabilities. Before implementing, answer:

1. Does the token represent a human user or an independent automation workload?
2. Does your edition/license entitle you to the needed token feature?
3. Does your Nexus version support that feature?
4. Is the authentication realm activated?
5. Does the client support HTTP Basic, Bearer, or a proprietary flow?
6. Does the token have sufficient roles/privileges while still adhering to least privilege?
7. Are expiration, rotation, revocation, and auditing processes in place?

> **Principle:** Choose tokens based on the identity being represented and the protocol the client actually supports. User Tokens are convenient when replacing a user's credential; Service Account Tokens suit independent automation when supported by edition/version. Tokens do not grant repository permissions on their own: effective permissions are still governed by roles/privileges.

## 2. Distinguishing Authentication and Authorization

Nexus handles two different questions:

- **Authentication:** Which identity is the request coming from? E.g., local user, LDAP/SAML user, service account, or anonymous.
- **Authorization:** What is that identity allowed to do? E.g., browse, read, add, edit, delete components, or administer repositories.

~~~mermaid
flowchart TD
  A["Client sends request"] --> B["Authentication realm verifies credential/token"]
  B -->|Invalid| U["401 Unauthorized"]
  B -->|Valid| C["Nexus identifies identity"]
  C --> D["Apply roles and privileges"]
  D -->|Missing permission| F["403 Forbidden or access denied"]
  D -->|Sufficient permission| E["Repository/format processes request"]
~~~

For example, CI authenticates successfully but is still denied push because its role only has read permission. Switching to a new token will not fix an authorization error if the token remains bound to the old role.

| Symptom | Layer to Investigate |
|---|---|
| HTTP 401, invalid/expired token | Authentication, realm, credential format, expiry |
| HTTP 403, authenticated but forbidden | Role, privilege, repository scope, content selector |
| UI login works but Maven/Docker fails | Client protocol, endpoint, realm, credential config |
| GET works but upload is denied | Write privilege, deployment policy, publish endpoint |
| Docker login succeeds but pull fails | Docker token challenge/realm, content permissions, anonymous/token policy |

## 3. Authentication Mechanisms to Distinguish

| Mechanism | Identity Represented | Strengths | Limitations / Considerations |
|---|---|---|---|
| Local username/password | Nexus local account | Easy to start, compatible with many Basic clients | User credential; must be protected and rotated |
| LDAP/SSO/SAML or external realm | Identity in an identity provider | Centralized onboarding/offboarding | CLI clients may not do interactive SSO; requires client token mechanism |
| User Token | A Nexus/external realm user | Replaces username/password with token pair; useful for build tools | Licensed entitlement; per-user permissions; needs realm/expiry config |
| Service Account Token | Automation identity bound to a role | No personal credential needed; named, role-bound, with expiration | New in Nexus 3.97.0; requires entitlement and Service Account Realm |
| Format-specific token/realm | Protocol-based identity/token | Compatible with Docker, npm, OCI, Terraform, Conan flows... | Token acquisition/submission differs by format |
| Anonymous access | Anonymous user/role | Suits intentional public/read-only repositories | Unsuitable for publishing; content must be restricted |

A **Realm** is the mechanism Nexus uses to determine the source and method of identity verification. Realms can be enabled/disabled and ordered in the Security section on self-hosted deployments. Never remove all active realms; Sonatype documentation warns this can lock even administrators out of Nexus. In Cloud, Sonatype manages realms.

## 4. User Token: A Token Bound to a User

A User Token generates a two-part credential pair for a user so clients can use it instead of the account password. It is useful when users are managed by LDAP/SSO but build tools need non-interactive credentials to access repositories.

Current Sonatype documentation describes User Tokens in Nexus Repository Pro, Pro+, Enterprise Sonatype Cloud, and licensed self-hosted entitlements. It is not a default feature of every Community instance.

### 4.1. How User Tokens Work

A User Token typically has two parts:

- **Name code:** used as the username.
- **Pass code:** used as the password.

With HTTP Basic, the client sends the name code/pass code pair. The Nexus User Token Realm recognizes the credential and maps the request to the corresponding user identity. Users can still use account credentials to log in to the UI depending on configuration; tokens are created to avoid storing account passwords in build/client files.

### 4.2. Enable User Tokens and Require User Tokens

On self-hosted deployments, an administrator needs the appropriate privilege to enable User Tokens under Settings → Security/User Token. When enabled, Nexus automatically adds and activates the **User Token Realm**.

There are two separate options:

1. **Enable User Tokens:** allows users to create and use user tokens.
2. **Require User Tokens for Repository Authentication:** requires repository content requests to use tokens instead of regular username/password.

The second option affects both reading and writing artifacts via repository/group URLs. It does not alter how UI login works. When enabled, Docker has a confusing edge case: logging in with regular credentials may succeed, yet subsequent content requests fail unless the required token is used. Require User Tokens is also incompatible with Allow anonymous Docker pull.

### 4.3. User Token Expiration

Sonatype documentation notes User Token Expiration was introduced in Nexus 3.69.0. When enabled, the default lifetime is 30 days and can be configured from 1 to 999 days. An important point when enabling it on an existing instance: the new expiry policy also applies to existing tokens; token age is calculated from creation time, so old tokens may expire immediately upon enabling the policy.

Before enabling:

- Audit the age of existing tokens and active clients.
- Communicate the cutover time to teams.
- Prepare ways to generate new tokens and update secrets.
- Test Maven, npm, Docker, and relevant clients.
- Monitor 401 responses after the change.
- Have a rollback plan for the setting if pipelines break.

### 4.4. Creating and Using User Tokens

Users need the `nx-usertoken-current` privilege to access their own tokens. Menus may vary between Nexus One UI and Classic UI, typically located under Account Settings or the profile's User Token page.

Upon viewing the token, save the name code and pass code immediately. Never place token contents in tickets, chat, source control, or pipeline logs.

Curl example with placeholders:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER_TOKEN_NAME:$NEXUS_USER_TOKEN_PASSCODE" \
  "https://nexus.example.org/repository/maven-public/"
~~~

This uses HTTP Basic authentication. Always use HTTPS; Base64 in Basic is only encoding, not encryption.

### 4.5. npm and User Token Considerations

Nexus User Token name codes can contain Base64 characters. The npm client restricts usernames to lowercase letters and digits; placing the name code directly in the username position may cause npm authentication to fail.

Sonatype documentation recommends putting the Base64 value of the nameCode:passCode pair into .npmrc using the _auth mechanism, instead of assuming the token username satisfies npm's rules. Do not mistakenly convert a User Token to the _authToken syntax meant for bearer tokens.

~~~ini
registry=https://nexus.example.org/repository/npm-group/
always-auth=true
//nexus.example.org/repository/npm-group/:_auth=BASE64_OF_NAMECODE_COLON_PASSCODE
~~~

The Base64 value should be generated in pipelines or a secret manager; never commit real credentials to source control.

## 5. Service Account Token: Identity for Automation

A Service Account Token is a named token bound to a role and optional lifetime. It is designed for applications, automation tools, and CI/CD to avoid using personal credentials.

Per current Sonatype documentation, **Service Account Tokens are new in Nexus Repository 3.97.0** and belong to Pro, Pro+, Enterprise Sonatype Cloud, and corresponding self-hosted entitlements. If an instance is below the required version or lacks the licensed feature, check the product matrix rather than treating a missing menu as a client bug.

### 5.1. Characteristics

- Each token has a name and description.
- The token is bound to a single role; effective permissions derive from that role.
- At creation, you can choose 30 days, 60 days, 90 days, 1 year, or Never.
- The token secret is displayed only once upon creation; the value cannot be read back later.
- The management page shows name, role, creator, expiration, and last used time.
- Tokens can be revoked; once revoked, a token can no longer authenticate requests.

Service Account Tokens suit CI publishers, deployment pullers, metadata-reading automation, or repository sync bots. Create separate tokens per job/service with minimal roles rather than a single token shared across all pipelines.

### 5.2. Enablement Prerequisites on Self-Hosted

Administrators must activate the **Service Account Realm** under Settings → Security → Realms. On self-hosted, move ServiceAccountRealm into Active; Sonatype documentation states the change takes effect immediately without restart. On Nexus Repository Cloud, the realm is pre-activated by Sonatype.

Token administration privileges:

| Privilege | Capability |
|---|---|
| `nx-sa-viewer` | View service accounts and tokens |
| `nx-sa-admin` | Create, view, and revoke tokens |
| `nx-roles-read` | Required for the UI to list assignable roles when creating tokens |

A token's repository permissions are determined by the role bound to the token, not by whether the token creator has admin rights.

### 5.3. Creating a Service Account Token

1. Open Settings → Security → Service Account Tokens.
2. Select Create Token.
3. Name it after the workload, e.g., `ci-billing-publisher`.
4. Choose the minimum required role.
5. Choose an expiration.
6. Add a description with owner, pipeline, or purpose.
7. Create the token and copy the secret immediately to a secret manager.
8. Verify initial usage and actual permissions with a client.

Token names have a 128-character limit using letters, digits, hyphens, and underscores. Descriptions have a 256-character limit. Do not put secrets or personal data in names.

## 6. Basic and Bearer: Choosing by Client

A Service Account Token can be sent in two ways:

- **Basic:** username is the service account name; password is the token sat.<value>.
- **Bearer:** header Authorization: Bearer sat.<value>.

Not every format/client supports both. Sonatype documentation provides a table for standard client tools. When Bearer is No, configure the token via Basic; when Basic is No, the client must send Bearer via its dedicated mechanism.

### 6.1. Matrix for Common Formats

The table below is the **Service Account Token** matrix per current Sonatype documentation. Columns describe standard client tool capabilities for SAT, not a claim that every authentication flow of the protocol uses only one method.

| Format | Basic | Bearer | Practical Implementation |
|---|---:|---:|---|
| Docker | Yes | No | Use service account name/token as Basic credential; Docker still performs registry bearer challenge/token exchange |
| Maven | Yes | Yes | Basic in server settings or Authorization header |
| npm | Yes | Yes | _auth Basic or _authToken Bearer |
| Raw | Yes | Yes | HTTP Basic or Authorization Bearer |
| NuGet | Yes | No | Token used as password; do not enter into API-key field |
| PyPI | Yes | No | Use Basic per client |
| OCI | Yes | No | Use Basic for SAT; OCI Bearer Token Realm still serves OCI registry flow |
| Terraform | No | Yes | Bearer only via credentials block |
| Go | Yes | Yes | Basic via netrc; Bearer requires GOAUTH/compatible client |
| Cargo | Yes | Yes | Client configures token per Basic/Bearer scheme |
| Helm | Yes | No | Use Basic |
| Conan | Yes | No | Use Basic for SAT; Conan has its own realm/protocol token |
| Composer | Yes | Yes | Configure auth.json per hostname |
| Git LFS | Yes | Yes | netrc or Authorization header |
| Swift | Yes | Yes | netrc with appropriate credential format |
| Hugging Face | Yes | Yes | HF_TOKEN for Bearer if client supports |

**Special note for Docker:** A "No" in the Bearer column does not mean the Docker Registry protocol does not use bearer tokens. Docker clients normally receive a WWW-Authenticate challenge and obtain a registry bearer token. The SAT table describes how the client sends the *Service Account Token* to authenticate with Nexus; Docker Bearer Token Realm remains required for Docker repositories.

### 6.2. Format-Specific Realms

| Realm | Role |
|---|---|
| Docker Bearer Token Realm (DockerToken) | Required for Docker clients/container image managers and anonymous Docker pull |
| npm Bearer Token Realm (NpmToken) | Supports npm bearer tokens and npm login/adduser |
| OCI Bearer Token Realm (OciBearerToken) | Required for OCI authentication |
| Terraform Realm (TerraformToken) | Authenticates tokens embedded in Terraform URLs per protocol |
| Ansible Galaxy Bearer Token Realm | Authenticates collections |
| Conan Bearer Token Realm | Supports Conan uploads and tokens used by conan user |
| User Token Realm | Authenticates user tokens |
| Service Account Realm | Authenticates service account tokens |

Specific realms must be enabled according to format guides. Do not enable or remove realms arbitrarily to fix 401 errors; identify the flow first before changing anything.

## 7. Service Account Token Configuration Examples by Client

Examples use dummy tokens and illustrative hostnames. Production must pull secrets from a secret store, never committed to configuration files.

### 7.1. Maven Basic

In ~/.m2/settings.xml, match the server ID to the repository ID Maven uses:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus</id>
      <username>ci-billing-publisher</username>
      <password>sat.REPLACE_WITH_SECRET</password>
    </server>
  </servers>
</settings>
~~~

Maven uses username/password for Basic. Protect the settings file. For Maven Bearer, configure the Authorization header; **do not simultaneously populate username/password in the server entry** because Maven may fall back to that credential and mask Bearer token rejection.

~~~xml
<server>
  <id>nexus</id>
  <configuration>
    <httpHeaders>
      <property>
        <name>Authorization</name>
        <value>Bearer sat.REPLACE_WITH_SECRET</value>
      </property>
    </httpHeaders>
  </configuration>
</server>
~~~

### 7.2. npm Bearer

~~~ini
registry=https://nexus.example.org/repository/npm-group/
//nexus.example.org/repository/npm-group/:_authToken=sat.REPLACE_WITH_SECRET
~~~

npm Basic uses _auth containing Base64 of the service-account-name:sat.<value> pair. Never put an SAT into a NuGet API key or confuse a User Token pair with an SAT.

### 7.3. Docker Basic Credential

~~~bash
printf '%s' "$NEXUS_SERVICE_ACCOUNT_TOKEN" |
  docker login registry.example.org:18443 \
    --username "$NEXUS_SERVICE_ACCOUNT_NAME" \
    --password-stdin
~~~

Docker Registry still executes the protocol's challenge/token exchange. Verify the Docker Bearer Token Realm, hostname/connector, pull/push permissions, and credential store.

### 7.4. Raw with Curl

~~~bash
curl --fail --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT_NAME:$NEXUS_SERVICE_ACCOUNT_TOKEN" \
  "https://nexus.example.org/repository/raw-releases/release/manifest.json"
~~~

Use Basic if the client supports username/password. If using Bearer, set the Authorization header with proper syntax. Never enable curl verbose on runners storing public logs because headers may contain tokens.

### 7.5. Terraform: Bearer Is Mandatory for SAT

Terraform and OpenTofu use a credentials block in ~/.terraformrc or terraform.rc on Windows:

~~~hcl
credentials "nexus.example.org" {
  token = "sat.REPLACE_WITH_SECRET"
}
~~~

Per the current SAT matrix, Terraform does not use Basic username/password. Never embed tokens into module/provider URLs or commit credentials files. Supply configuration files via a secret manager and protect read permissions.

### 7.6. Go

Go uses Basic via netrc with GOAUTH=netrc. Bearer requires Go 1.24 or newer and a helper via GOAUTH that prints the URL prefix along with the corresponding Authorization header. Headers are sent only over HTTPS; if using HTTP, Go may not send credentials and requests will return 401.

## 8. Evaluating Entitlement and Version

| Mechanism | Scope per Sonatype Documentation | Key Prerequisites |
|---|---|---|
| Local username/password | Local realm available per feature matrix | Local realm active, user exists, roles/privileges |
| LDAP/external realm | Per deployment model and edition | Identity provider, realm, and role mapping |
| SAML/OAuth2 | Conditional by edition | IdP configured and compatible client flow |
| User Tokens | Licensed entitlements such as Pro/Pro+/Enterprise Cloud/self-hosted | Enable User Token and User Token Realm |
| Service Account Tokens | Pro/Pro+/Enterprise Cloud and matching self-hosted entitlements | Nexus 3.97.0+, Service Account Realm active |
| Format-specific realms | Per protocol/format | Specific realm and client config |

Do not decide solely from the edition name. Check the **actual license/entitlement**, Nexus version, deployment model (Cloud or self-hosted), feature matrix, and realm list.

### 8.1. Preflight Checklist

- Identify Nexus version and build.
- Check current edition/license.
- Determine whether the token represents a user or a workload.
- Confirm User Tokens or Service Account Tokens are included in the entitlement.
- Verify required realms are active.
- Look up Basic/Bearer support for the format and standard client.
- Check minimum client version if using Bearer/special helpers.
- Verify the role has read/write permissions on the right repository.
- Check that reverse proxies do not strip Authorization headers or log secrets.
- Prepare expiry/rotation/revocation and test with a lab token.

## 9. Rotation, Expiration, and Revocation

Tokens are credentials that can be compromised. Each token needs an owner, purpose, role, expiry, secret storage location, and revocation method.

### 9.1. Overlap Rotation

1. Create a new token with an equivalent role and appropriate lifetime.
2. Update the secret store/pipeline variable.
3. Smoke-test reading and writing the right repository.
4. Confirm jobs use the new token via last-used/audit evidence.
5. Revoke the old token.
6. Monitor 401/403 errors and dependent jobs after revocation.

Do not revoke the old token before confirming consumers have received the new credential, unless handling a compromised token requiring immediate containment.

### 9.2. Service Account Token Lifecycle

SATs have expiration options, and the management page displays Last Used. Sonatype records audit events when tokens are created, revoked, or removed by expiration cleanup. The expired-token cleanup task runs daily by default; Never expire tokens are excluded from that cleanup.

Prefer tokens with expiration dates. Only use Never with an operational justification, owner, and periodic review.

### 9.3. User Token Lifecycle

User Token expiration can be configured in User Token settings. If enabled on an existing deployment, assess existing tokens because expiry is calculated from creation date. Tokens can be reset/recreated through supported workflows. The User Token API lets administrators create, view metadata, list, or delete tokens by user/realm.

### 9.4. Revoking Compromised Tokens

1. Identify the token/user/service account and its current permissions.
2. Revoke/reset via supported UI or API.
3. Remove the token from CI secret stores, runner caches, and credential stores per policy.
4. Check audit logs, request logs, and Last Used.
5. Create a new token with least-privilege roles if the workload still needs access.
6. Consider rotating related credentials if the token was reused outside scope.

Deleting a token from a pipeline variable does not revoke the token in Nexus; the credential remains usable until revoked/expired.

## 10. Managing Tokens via REST API

The User Token API and Service Account Token API are different:

| API | Purpose |
|---|---|
| User Token API | Create/read metadata/list/delete tokens bound to users and realms |
| Service Account Token API | Create/list/view/revoke tokens bound to roles |

User Token API path examples:

~~~http
POST /service/rest/v1/security/users/{userId}/{realm}/user-token
GET  /service/rest/v1/security/users/{userId}/{realm}/user-token
DELETE /service/rest/v1/security/users/{userId}/{realm}/user-token
~~~

Service Account Token API root endpoint:

~~~text
/v1/security/service-account-tokens
~~~

SAT operations have separate permissions for read, create, and delete/revoke. API schemas vary by version; consult your exact instance's API Reference. Secrets are typically returned only upon creation; do not assume APIs can read back plaintext tokens.

## 11. Format-Based Troubleshooting

| Symptom | Causes to Check |
|---|---|
| User Token rejected | Feature disabled, User Token Realm inactive, token expired, or wrong name/pass code |
| 401 "Content access is protected by token" | Require User Tokens enabled but client sends regular username/password |
| Docker login succeeds but pull fails | Content requests require user token; Docker realm/anonymous policy or role wrong |
| npm 401 with User Token | Token username has characters outside npm rules; .npmrc uses wrong _auth/_authToken |
| SAT menu missing | Version below 3.97.0 or ineligible license/entitlement |
| SAT gets 401 | ServiceAccountRealm inactive, token expired/revoked, or wrong scheme |
| SAT gets 403 | Role bound to token lacks repository privilege |
| Terraform auth fails | Client uses Basic while SAT requires Bearer credentials block |
| Maven Bearer rejected | Server entry has username/password causing fallback or header stripped by proxy |
| Docker SAT auth fails | Sending SAT Bearer directly while standard Docker client needs Basic per SAT matrix |
| NuGet push/restore fails | Putting SAT in API key field instead of password/Basic credential |
| Format supports Basic but not Bearer | Standard client does not send Bearer; use Basic per matrix |
| 401 after enabling expiry | Existing tokens already exceed new policy age |
| 401 after rotation | Runner still caches old credential or secret not updated |
| 403 after role change | Role/token privilege lacks appropriate read/add/edit |

### 11.1. 401/403 Investigation Workflow

1. Record status, endpoint, HTTP method, timestamp, and client version; strip Authorization headers from evidence.
2. Identify whether the client uses a User Token, SAT, format-specific token, or plain credential.
3. Check Nexus version and license/feature availability.
4. Verify required realms are active.
5. Check whether the client sends Basic or Bearer per the format matrix.
6. Check expiration, revocation status, and secret rotation.
7. Check roles/privileges of the user or service account.
8. Check repository endpoints, group/member access, and content selectors.
9. Check whether reverse proxies preserve Authorization/challenges properly.
10. Test with a fresh credential against a read-only endpoint; only test publishing on a lab repository.

## 12. Practice Lab: Selecting Tokens by Edition and Protocol

### Exercise A — Evaluate Entitlement

1. Record Nexus version, edition, and deployment model.
2. Check if the User Token feature is licensed.
3. Check if Service Account Tokens are available; if needed, verify version 3.97.0+.
4. Record active realms and realms required for formats.
5. Conclude which mechanisms are available.

### Exercise B — Compare Identities

Create two lab workloads: one developer operation needing to represent an LDAP/SSO user; one CI job publishing images/packages needing an automation identity. Propose a User Token for the first when clients need a user-bound token; SAT for automation when entitlement/version supports it. Compare lifecycle, roles, expiry, and auditing.

### Exercise C — Protocol Matrix

For Maven, npm, Docker, Raw, and Terraform:

1. Record Basic/Bearer support for SAT per Sonatype docs.
2. Configure the client with the right method.
3. Test the read endpoint.
4. Test writing to a lab hosted repo if granted by role.
5. Test the wrong scheme and record the response.
6. Explain why Docker bearer exchange differs from SAT Bearer support.

### Exercise D — Rotation and Revocation

1. Create a lab token with expiry.
2. Put the token into a test secret store.
3. Authenticate with the client and check audit/Last Used.
4. Create a new token, update CI.
5. Verify the new job runs.
6. Revoke the old token and confirm old requests return 401.
7. Confirm the new token still works.

### PASS Criteria

| Criterion | Evidence |
|---|---|
| Edition/version | Documented available features |
| Identity | Chose user or service identity with rationale |
| Realm | Required realms active |
| Protocol | Basic/Bearer matches standard client |
| Authorization | Role matches read/write scope |
| Client | Maven/npm/Docker/Raw/Terraform tested per format |
| Lifecycle | Expiry, rotation, revocation tested |
| Security | Secrets absent from source/logs |
| Audit | Token activity or requests located |

## 13. Self-Check Questions

1. **How do authentication and authorization differ?** One verifies identity; the other checks permissions.
2. **Who does a User Token represent?** A Nexus user/external user.
3. **Who does a Service Account Token represent?** An automation identity bound to a role.
4. **From which Nexus version were SATs introduced?** 3.97.0 per current documentation.
5. **Are SATs in every Community instance?** No; depends on entitlement.
6. **Is User Token a free feature in every edition?** No; requires licensed entitlement.
7. **Do SATs use Basic and Bearer for every format?** No; depends on each format's standard client.
8. **Which scheme does Docker SAT use per the client table?** Basic; Docker protocol still has its own bearer challenge/token exchange.
9. **Which scheme does Terraform SAT use?** Bearer via credentials block; does not use username/password.
10. **What must be noted for Maven Bearer config?** Do not include username/password if avoiding fallback.
11. **Why can npm fail with User Tokens?** Token usernames may contain characters npm rejects.
12. **What does Require User Tokens affect?** Repository content read/write must use tokens, not just UI login.
13. **Why does a new token still return 403?** Roles/privileges may be missing.
14. **What should be done on a compromised token?** Revoke/reset in Nexus, update secrets, and investigate audits.
15. **Should one token be used for all pipelines?** No; separate by workload/role/owner and lifetime.

## Official References

- [Authentication](https://help.sonatype.com/en/authentication.html): authentication methods and realms.
- [Realms](https://help.sonatype.com/en/realms.html): active realms, priority order, and format realms.
- [User Tokens](https://help.sonatype.com/en/user-tokens.html): enabling User Tokens, Require User Tokens, expiry, creating and using tokens.
- [User Tokens API](https://help.sonatype.com/en/user-tokens-api.html): managing user/realm-bound tokens.
- [Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): entitlement, Nexus 3.97.0, roles, expiry, Basic/Bearer, format matrix, and lifecycle.
- [API Reference](https://help.sonatype.com/en/api-reference.html): verify version-specific schemas/endpoints.
- [401 Content access is protected by token](https://support.sonatype.com/hc/en-us/articles/360049469534-401-Content-access-is-protected-by-token-when-accessing-repositories): diagnosing User Token requirements for repository content.

*Token names, hostnames, roles, and credentials in examples are illustrative. Feature availability, realms, and protocol support may vary by Nexus version, edition, deployment model, and client version. Verify licenses, active realms, and standard client behavior before changing production authentication.*