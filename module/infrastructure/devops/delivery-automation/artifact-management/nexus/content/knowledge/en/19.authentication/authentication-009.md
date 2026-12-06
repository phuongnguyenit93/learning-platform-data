# Rotating, Revoking, and Verifying Credentials in Nexus Repository

## 1. Why Is Credential Rotation Part of Nexus Operations?

Sonatype Nexus Repository sits among build pipelines, developers, deployment systems, and upstream registries. Many tools use credentials to read or publish artifacts: Maven/Gradle, npm, Docker, NuGet, Ansible, Python, Terraform, and HTTP clients. A compromised credential can allow downloading private packages, publishing forged artifacts, modifying data, or accessing systems beyond the intended scope.

An operations team might share a long-lived user/password across multiple pipelines. When personnel change teams, a token is committed to Git, or a vendor account is revoked, the team needs to know precisely:

- Which credentials are in use?
- Does it belong to a user, a service account, or a format-specific token?
- What permissions does the credential have and where is it still used?
- Can a replacement credential be created before revoking the old one?
- How to confirm the old credential is invalidated and the new credential works properly?
- Which logs prove rotation/revocation without exposing secrets?

This lesson belongs to the **Authentication** chapter in the Sonatype Nexus Repository operations module for managing and controlling artifacts across build/release workflows. The direct topic is **rotating, revoking, and verifying credentials**.

After this lesson, you will be able to:

1. Distinguish passwords, user tokens, format-specific tokens, and service account tokens.
2. Choose appropriate credential mechanisms for users and automation workloads.
3. Build an inventory to identify which pipelines/clients use which credentials.
4. Rotate tokens/passwords per consumer and update secrets safely.
5. Revoke credentials in the right scope, including user-specific and service account tokens.
6. Distinguish revocation behavior by Nexus version and repository format.
7. Verify new/old credentials with controlled read/write requests.
8. Handle credential exposure incidents while preserving audit evidence and minimizing downtime.

> Example hostnames, usernames, roles, and tokens in this lesson are illustrative only. Nexus Repository has multiple generations of token features and reset behaviors that vary by version, edition, format, and authentication realm. Always check your running version and matching API Reference before running broad revocation operations. Never write real tokens/passwords into commands, logs, manifests, or learning materials.

## 2. Credential Types in Nexus

### 2.1. User Passwords

Passwords authenticate local users or are handled through an external identity provider/realm, depending on architecture. Users can hold roles and privileges to operate on repositories, Browse, administer, or use the REST API.

Passwords typically have broad scope covering all permissions assigned to the user. Using personal passwords in CI increases risk: pipelines may continue using credentials after the owner changes roles; secrets may exist across multiple projects; and it becomes hard to distinguish automation actions from human user actions.

Prefer dedicated identities per workload with least privilege. If a user password is exposed, handle it at the authentication source: change the password in Nexus local or the identity provider, disable the user/session per system capability, review related tokens, and inspect logs.

### 2.2. User Tokens

Nexus supports user tokens so clients/tools can authenticate without storing the primary account password. User tokens are bound to a user and governed by that user's permissions. Features, creation/display methods, and token resets depend on realm, version, and edition.

User tokens reduce distribution of personal passwords to tools, yet do not turn a user token into an independent workload identity. If multiple pipelines share the same user token, rotating or revoking it can disrupt all consumers using that token.

Some repository formats have dedicated credentials/tokens issued or stored per format mechanism. When resetting a user token, the impact scope on format-specific tokens changed in Nexus 3.99.0. Distinguish user tokens from format-specific tokens before taking action.

### 2.3. Format-Specific Tokens

Some clients have dedicated credential mechanisms, such as tokens/API keys for Docker, npm, NuGet, Conan, Hugging Face, OCI, or Terraform. Tokens can be generated per user and format, or clients use another mechanism such as Base64/username-password credentials.

Not every format's credentials are stored the same way by Nexus. Sonatype documentation notes that some formats use Base64 credential values—such as Ansible Galaxy and Pub—which are not stored as Nexus-side tokens under the format-token reset mechanism. In those cases, changing the user's password may be necessary to revoke password-derived credentials.

### 2.4. Service Account Tokens

Nexus Repository **3.97.0** introduced Service Account Tokens in documented supported products/editions. A service account token is a named Bearer token bound to a role with an optional expiration date. It is the choice for applications, automation, and CI/CD, separating workload identities from personal accounts.

To use service account tokens on self-hosted, an administrator must enable the Service Account Realm under Security > Realms. On Nexus Repository Cloud, Sonatype manages the realm. When a token is created, its value is shown only once; save it into a secret manager immediately upon issuance.

Tokens can authenticate via:
- Basic authentication: username is the service account name, password is the token with the sat prefix.
- Bearer authentication: Authorization header carries the token value, if supported by the format/client.

The role bound to the service account determines effective permissions. Service account tokens do not elevate permissions beyond the assigned role. Official documentation: https://help.sonatype.com/en/service-account-tokens.html

### 2.5. Quick Comparison

| Credential Type | Identity | Permission Scope | How to Rotate/Revoke |
| --- | --- | --- | --- |
| User password | User | Per user roles/realm | Change in Nexus or identity provider; check related sessions and tokens |
| User token | User | Per user permissions and token mechanism | Reset/delete user token per API/UI and version |
| Format-specific token | User + format | Per format/token mechanism | Reset individually by format from supported versions; behavior depends on version |
| Service account token | Service account + role | Per role bound to service account | Create replacement token, update consumers, revoke old token |
| Upstream credential | Identity on remote system | Per upstream permissions | Rotate upstream then update proxy secret in Nexus |

## 3. Identifying Nexus Version and Capabilities Before Rotating

### 3.1. Key Milestones

| Milestone | Change to Know |
| --- | --- |
| Nexus Repository 3.97.0 | Service Account Tokens introduced in Sonatype-listed editions/deployments |
| Nexus Repository 3.99.0 | Resetting a user token also revokes supported format-specific tokens per current docs |
| Nexus Repository Pro 3.99.0 | Bulk resetting user tokens also revokes supported format-specific tokens |
| Self-hosted prior to 3.98.0 | Some legacy reset endpoints only deleted the user token as delete behavior, per API notes |
| Nexus Cloud | Certain realms are Sonatype-managed; UI/API capabilities follow Cloud releases |

Do not assume an endpoint in newer documentation has the same effect on an older Nexus version. User Tokens and User Tokens API documentation specify version notes. Before executing, cross-check your version:

- Nexus version and edition.
- Self-hosted or Cloud.
- User's authentication realm: Nexus local, LDAP, SAML, or other realm.
- Format token to revoke.
- Whether the token belongs to a user or a service account.
- Required API endpoints and privileges.

References:
- https://help.sonatype.com/en/user-tokens.html
- https://help.sonatype.com/en/user-tokens-api.html
- https://help.sonatype.com/en/service-account-tokens.html
- https://help.sonatype.com/en/realms.html

### 3.2. Realms Determine Authentication Sources

Realms determine where Nexus obtains identities. A user can be a local user or authenticated via LDAP/SAML/external identity provider. Realms are managed in Settings/Security depending on version; Nexus Cloud may manage realms on behalf of operators.

When rotating passwords, act at the authoritative place:
- Local user: manage via Nexus.
- LDAP/IdP: change or disable identity at the source system.
- Service account token: manage in Nexus's Service Account Tokens page/API.
- Upstream proxy credential: change at the remote registry/vendor, then update Nexus proxy configuration.

Do not change passwords in Nexus if passwords are managed in LDAP/IdP without an appropriate sync mechanism.

### 3.3. Never Disable All Active Realms

Nexus needs realms to recognize users. Sonatype documentation warns against removing all realms from the Active list because it can lock out all users, including administrators. When toggling realms, assess impacts on Maven/npm/Docker flows and UI/API. Never use realm manipulation as a way to revoke an individual token.

## 4. Building a Credential Inventory Before Changes

### 4.1. Why Inventory Matters

If the same token is used in ten pipelines, revoking it breaks all ten pipelines. Without knowing which tokens live in runners, Docker credential stores, Maven settings, or secret managers, a team might think rotation is finished while old clients keep sending requests.

An inventory should describe credentials without storing secret values.

| Field | Example |
| --- | --- |
| Credential ID/name | ci-billing-read-2026 |
| Credential type | Service account token |
| Principal | ci-billing-reader |
| Nexus version | 3.97.x |
| Role | billing-artifact-read |
| Repository/format | Maven group and Raw downloads |
| Consumer | billing-release pipeline |
| Secret location | CI secret store / project variable |
| Created/expiry | Issue date and expiration date |
| Owner | Platform team |
| Last verified | Date and test result |
| Rotation window | Scheduled timeframe |
| Revocation status | active/revoked |

Never enter actual tokens or passwords into the inventory. A Secret ID/reference is enough to locate the credential in the secrets management system.

### 4.2. Finding Consumers

Check configurations of:

- Maven/Gradle: settings.xml, Gradle properties, and secret variables.
- npm: .npmrc and CI secret variables.
- Docker: credential helpers/stores, image build pipelines, and Kubernetes imagePullSecrets.
- NuGet: NuGet.Config, credential providers, and pipeline variables.
- Ansible/Python: ansible.cfg, pip config, and keyring/secret stores.
- Raw HTTP: curl/wget scripts, environment variables, and deployment agents.
- Nexus REST API: automation scripts and integration accounts.
- Proxy remotes: remote usernames/tokens saved in repository configurations.

Focus on finding secret references, not printing credential values. Check forks/pull requests, CI templates, shared runners, caches, pipeline artifacts, and old logs.

### 4.3. Assigning an Owner to Each Credential

Credentials without an owner or clear consumer are candidates for investigation. Do not revoke a token solely because Last Used is old: monthly/quarterly scheduled pipelines or DR scenarios may not run weekly. Cross-check schedules, run history, dependencies, and owners before retiring a credential, unless an incident demands immediate revocation.

## 5. Safe Rotation Workflow

### 5.1. Zero-Downtime Rotation

For credentials where a replacement can coexist (such as service account tokens or replacement user tokens), follow this sequence:

~~~mermaid
flowchart TD
  A["Inventory credentials and consumers"] --> B["Create new credential with least privilege"]
  B --> C["Save to secret manager"]
  C --> D["Update one canary consumer"]
  D --> E{"Read/write test passes?"}
  E -->|"No"| F["Keep old credential; investigate and fix"]
  F --> D
  E -->|"Yes"| G["Update remaining consumers"]
  G --> H["Monitor requests and pipelines"]
  H --> I["Revoke old credential"]
  I --> J["Verify old credential is denied"]
  J --> K["Close inventory and save audit record"]
~~~

Steps:

1. Confirm owner, consumers, scope, and change window.
2. Create the new credential; keep roles/privileges strictly at needed levels.
3. Write the new secret to the secret manager; never send via chat or commit to Git.
4. Update one canary consumer.
5. Run corresponding read or write tests.
6. Update all remaining consumers and monitor logs.
7. Revoke the old credential only after confirming no legitimate consumers still use it.
8. Verify the old credential is denied and the new credential still works.
9. Record timestamp, operator, token ID/name, consumers, and outcome.

### 5.2. If a Credential Is Compromised

During an incident, prioritize containment:

1. Identify the credential type and its maximum permissions.
2. Revoke/disable as quickly as possible via supported mechanisms.
3. Create a replacement credential for legitimate workloads.
4. Update secrets and verify essential pipelines.
5. Inspect request logs, audit events, published artifacts, and modified permissions.
6. Inspect packages/artifacts published during the exposure window.
7. Revoke other related credentials if evidence shows reuse or shared secrets.
8. Preserve secret-scrubbed logs and close the incident per procedure.

During an incident, do not delay revocation just to guarantee zero downtime. If a compromised credential could publish forged artifacts, lock down write paths or the corresponding identity immediately per incident response policy.

### 5.3. Rotation and Rollback

Rollback never means restoring a compromised credential. If a new credential fails, you may temporarily revert consumer configuration only while the old credential remains safe and unrevoked. Once an old credential is compromised, never re-enable it just to make pipelines green; fix consumers and issue another fresh credential.

## 6. Service Account Tokens Since Nexus 3.97.0

### 6.1. Prerequisites and Realm

Service Account Tokens were introduced in Nexus Repository 3.97.0 across Sonatype-listed products/editions. On self-hosted, an administrator enables **Service Account Realm** in Security > Realms. This action requires realm management permissions. On Cloud, Sonatype manages the realm.

Do not confuse Service Account Realm with Docker Bearer Token Realm or LDAP realm. It supports service account token authentication.

### 6.2. Token Management Permissions

Current documentation lists these privileges:
- nx-sa-viewer: view service accounts and tokens.
- nx-sa-admin: create, view, and revoke service account tokens.
- Users creating/managing tokens via UI also need nx-roles-read to list assignable roles during creation.

Creating a token requires choosing a name, role, and expiration. Documented expiry choices include 30 days, 60 days, 90 days, 1 year, or Never. Limit use of Never expire; choose a lifetime suited to the workload lifecycle and rotation schedule.

### 6.3. Creating and Storing Tokens

In the UI, Settings > Security > Service Account Tokens:

1. Select Create Token.
2. Give a workload-descriptive name, e.g., ci-billing-publisher.
3. Select the reviewed role.
4. Select an expiration.
5. Write a secret-free description.
6. Create the token.
7. Copy the once-displayed value and store it immediately in a secret manager.

The token value cannot be viewed again after closing the dialog. If lost, create a new token and revoke the old one after identifying consumers.

### 6.4. Using Tokens with Clients

Basic auth:

~~~text
Username: ci-billing-publisher
Password: sat.<token-value>
~~~

Bearer auth, if supported by format/client:

~~~http
Authorization: Bearer sat.<token-value>
~~~

Not every client/format supports Bearer. Most formats use Basic with the service account name as username and the token as password; check format-specific documentation. Never put a service account token into the NuGet API key field, --api-key, or X-NuGet-ApiKey. Use the token as the password when NuGet clients authenticate with Basic per Sonatype guidance.

### 6.5. Monitoring and Revoking

The token management page can display name, role, creator, expiration date, and Last Used. When a token expires or is no longer needed, revoke it via the action menu. Sonatype documentation notes revoked tokens can no longer authenticate; audit events are generated for create/revoke and expiration cleanup. The expired-token cleanup task runs daily by default; Never expire tokens are excluded from cleanup.

Token values are not displayed again. After revocation, audit logs serve as the durable record of the token per current guidance. Store necessary metadata (ID, name, owner, timestamp) in change records without storing the token value.

## 7. User Tokens and Format-Specific Tokens: Scoped Resets

### 7.1. Resetting Tokens for One User

Current User Tokens documentation notes that starting in Nexus Repository **3.99.0**, resetting a user token also revokes supported format-specific tokens. Reset tokens become invalid. User tokens must be manually regenerated; replacement format tokens can be regenerated when requested by the user/client.

Resetting a user token does not affect passwords or service account tokens. Therefore, if the compromised credential is a service account token, resetting a user token will not revoke it.

### 7.2. Resetting a Token for One Specific Format

Starting in Nexus Repository **3.99.0**, the API supports resetting a user's token for a single format, revoking Docker/npm/NuGet/Hugging Face/OCI/Terraform/Conan tokens without affecting the user token or other formats' tokens.

Endpoint published in API docs:

~~~http
DELETE /service/rest/v1/security/users/{userId}/{realm}/format-tokens/{format}
~~~

Path parameters include userId, realm, and format. For local users, realm may be NexusAuthenticatingRealm; for LDAP users, it may be LdapRealm per docs. Valid realm IDs and format values must be taken from the running Nexus version's API Reference.

This is an impactful revocation operation. Before calling:
- Verify exact userId and realm.
- Confirm the format to reset.
- Identify which clients depend on that token.
- Have a plan to obtain replacement tokens.
- Record change/incident ID and response status.
- After resetting, verify the old token no longer works.

### 7.3. Resetting Tokens for All Users

Current APIs include the endpoint:

~~~http
DELETE /service/rest/v1/security/user-tokens
~~~

Starting in Nexus Repository Pro **3.99.0**, this operation also revokes supported format-specific tokens for all users. Prior to this version on self-hosted, it revoked only user tokens. It does not affect passwords or service account tokens.

This is a broad operation that can break pipelines, CLI builds, and automation. Use only when required by an incident/policy and after confirming exact version/edition behavior. Never include bulk reset commands in routine daily rotation.

### 7.4. Formats Using Base64 Credentials Are Not Reset Like Tokens

Sonatype documentation notes that Ansible Galaxy and Pub use Base64 credentials under a mechanism that does not store Nexus-side tokens like format-specific tokens. Resetting user tokens/format tokens does not automatically revoke those credentials. To invalidate them, change the user password or take appropriate action at the authentication source.

This is an important distinction: the same user can simultaneously have:
- A password.
- A user token.
- Docker/npm/NuGet format tokens.
- Base64 credentials derived from username/password.
- Independent service account tokens.

One reset operation does not necessarily revoke all of the above credentials.

Detailed references: https://help.sonatype.com/en/user-tokens.html and https://help.sonatype.com/en/user-tokens-api.html

## 8. Verifying Credentials After Rotation

### 8.1. Bidirectional Verification

A good test must prove:
1. The new credential authenticates.
2. The new credential has only permitted permissions.
3. The old credential has been revoked.
4. No credentials leak into outputs/logs.
5. Legitimate consumers have switched to the new credential.

Testing login alone is insufficient. A credential can authenticate successfully yet lack read/write privileges or possess excess permissions.

### 8.2. Read Verification

Using a read-only account on the repository, test:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.internal/repository/maven-public/"
~~~

The URL here is an example. Endpoints may return different content depending on path. Test with a specific known asset; never print credentials. The expected outcome is that the new consumer can read artifacts within the role's scope.

### 8.3. Write Verification

For publishers, use a test artifact and a lab hosted repository. Example Raw upload:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file smoke-test.txt \
  "https://nexus.example.internal/repository/raw-staging/credential-rotation/smoke-test.txt"
~~~

Verify the file uploaded, then delete it using a separate operator/test cleanup identity if policy allows. A publisher does not need delete privilege just to prove write works.

### 8.4. Negative Tests

| Test | Identity/Credential | Action | Expected Result |
| --- | --- | --- | --- |
| A | New read-only token | GET permitted artifact | 200/valid response |
| B | New read-only token | Upload to hosted | 403 or denied |
| C | New publisher token | Upload to assigned hosted | Succeeds |
| D | Revoked old token | GET private resource | 401 |
| E | Revoked old token | Publish asset | 401 |
| F | Anonymous | GET private artifact | Denied |
| G | Publisher | Delete unassigned asset | Denied |

Specific HTTP codes may vary due to reverse proxies or security policies. Inspect responses and Nexus audit/access logs rather than relying on a single status code.

### 8.5. Verifying from Real Clients

Beyond curl, run commands from the ecosystems in use:
- Maven/Gradle: resolve dependencies from the exact hosted/group.
- npm: install from group and publish to hosted if permitted by role.
- Docker: login/pull/push on corresponding endpoints.
- NuGet: restore/push using credential provider.
- Ansible: install collection from Galaxy endpoint.
- Python: pip install from Simple API endpoint.
- Raw: download/upload assets over HTTP.

Clients may cache credentials or use credential helpers. To verify old tokens, use a clean profile/container/credential store in a lab. Do not delete Docker credentials or secrets actively used by other machines just to create a test.

## 9. Updating Secrets in CI/CD

### 9.1. Separating Secrets by Workload

Do not use a single global NEXUS_TOKEN variable across all projects if projects have different permissions. Use names reflecting workload and permissions:

~~~text
NEXUS_BILLING_READ_TOKEN
NEXUS_BILLING_PUBLISH_TOKEN
NEXUS_PLATFORM_IMAGE_PULL_TOKEN
NEXUS_RELEASE_OPERATOR_TOKEN
~~~

Variable names are examples. Each secret needs a clear owner, scope, expiry, environment, and pipeline consumer.

### 9.2. Rollout Sequence

1. Create the new credential.
2. Write to the secret store/new environment.
3. Deploy a canary job using the new credential.
4. Run restore/pull/download tests.
5. Run a publish smoke test in a staging repository.
6. Switch remaining pipelines.
7. Search logs for requests from the old credential.
8. Revoke the old credential.
9. Run negative tests and monitor 401/403 errors.
10. Close the change and update the inventory.

### 9.3. Preventing Secrets in Pipeline Output

Avoid:
- echoing tokens or printing the entire environment.
- shell tracing around commands using secret variables.
- writing tokens into workspace files that end up in build artifacts.
- committing settings.xml, .npmrc, NuGet.Config, or .pypirc with passwords/tokens.
- storing tokens in Docker image layers.
- passing secrets via command lines if runners display process arguments.

Prefer secret masking, credential helpers, and temporary files with restricted permissions; delete temporary files after the job. Remember masking is not an absolute guarantee: encoded/transformed values in logs may not be masked properly.

### 9.4. Updating Kubernetes and Runners

Image pull credentials may live in Kubernetes imagePullSecrets, secret managers, or service account integrations. When rotating:
- Update the new Secret via GitOps/secret controller mechanisms.
- Confirm the right namespaces/workloads use the secret.
- Restart/recreate pods when needed so workloads pick up the new config, per deployment strategy.
- Never store plaintext tokens in Git YAML.
- Check node image caches: pods can still start from cached images even when the new credential is wrong. Test pulls from a node/runner without the image or with an uncached image in a lab.

## 10. Scenario-Based Revocation

### 10.1. Employee Departure

- Disable the user at the appropriate identity source.
- Check issued user tokens and format tokens.
- Reset/revoke tokens if supported by process and Nexus version.
- Check service account tokens created or managed by the user.
- Rotate shared credentials the user may have known.
- Review role memberships and audit events.

Disabling an LDAP/SAML identity does not necessarily delete every token issued in Nexus. Sonatype documentation warns tokens may persist; revoke separately via supported mechanisms.

### 10.2. Token Committed to Git

1. Revoke the token immediately by scope and token type.
2. Do not merely delete the secret line in a new commit: Git history and forks/caches may retain it.
3. Identify consumers using the token and issue a new token.
4. Inspect access logs starting from when the token was first exposed.
5. Review artifact publishes, user/role changes, and repository settings.
6. Follow secret scanning and history cleanup procedures per policy.
7. Never put the exposed token into incident reports; record token ID/name or a non-authenticating fingerprint.

### 10.3. Upstream Proxy Credential Expiry

If clients can read cached artifacts yet cache misses fail, the credential may sit in remote proxy configuration. Rotate at the upstream first, update remote authentication in Nexus, then test fetching an uncached artifact. Do not rotate client consumer tokens when the fault is Nexus-to-upstream.

### 10.4. Ownerless Service Account

If the owning team disbands or a job is retired:
- Check Last Used, pipeline schedules, repository logs, and find a replacement owner.
- Verify the token is not used by DR/rollback workloads.
- Open a decommission ticket.
- Revoke unneeded tokens.
- Delete or disable the service account per supported lifecycle.
- Check audit events and close the inventory entry.

## 11. Audit Trail and Post-Rotation Monitoring

### 11.1. Events to Record

| Event | Evidence |
| --- | --- |
| New token created | Token name/ID, role, creator, expiry, change ID |
| Secret updated | Secret reference/version, consumer, timestamp |
| New credential tested | Test identity, endpoint, action, status |
| Old token revoked | Token ID/name, revoker, timestamp |
| Old token verified | Denied request, status/log |
| Role changes | Role diff and approval |
| Incident review | Suspicious requests, affected artifacts, remediation |

Never log token/password values. Store only credential-identifying metadata.

### 11.2. Signals to Watch Post-Rotation

Monitor:
- Increase in 401s after cutover: consumers still using old secret or wrong new secret.
- Increase in 403s: credential authenticates but role/privileges are missing.
- Publish fails while read succeeds: new role has only read or pipeline hits wrong endpoint.
- Cache hits work, cache misses fail: upstream credential/network.
- Some runners succeed, others fail: secret rollout incomplete or stale credential helper.
- Repeated requests from a revoked token: un-updated client or retry loop.

### 11.3. Distinguishing 401 and 403

401 usually indicates a request lacks valid credentials or has an invalid/expired/revoked token. 403 usually indicates the identity was recognized yet lacks permission for the action. However, reverse proxies, anonymous policies, and security configs can alter responses. Always cross-check logs alongside endpoints.

## 12. API and Automation for Token Management

### 12.1. REST API for Service Account Tokens

Sonatype documentation publishes service account token APIs under path:

~~~text
/v1/security/service-account-tokens
~~~

Methods listed in current documentation include GET to read, POST to create, and DELETE by token ID to revoke. Corresponding permissions include service-accounts read/create/delete in the API reference. Exact payloads and API paths must be pulled from your running Nexus version's API Reference.

Never hardcode tokens or call APIs from unguarded scripts. Automation must:
- Validate token ID/account before revoking.
- Validate role/expiry before creating.
- Use a separate admin automation identity with token-management permissions.
- Require approval or allowlists for bulk operations.
- Store response/audit references, never secrets.
- Execute canary and negative verification.

### 12.2. User Token API

Current API documentation provides user token management endpoints, including get/create/delete/reset. Format-specific token reset endpoints exist since Nexus 3.99.0, alongside bulk user token deletion with version/edition behavioral differences.

APIs may require specific realm IDs. Never copy a realm identifier from another environment. Check Available Realms/API Reference on your instance and confirm exact userId before operating.

### 12.3. Dangerous Bulk Operations

Bulk revocations can impact many pipelines simultaneously. Before running:
1. Export inventory metadata (never export token values).
2. Classify user tokens, format tokens, and service account tokens.
3. Verify Nexus version/edition.
4. List consumers and owners.
5. Send maintenance/incident notices per organizational process.
6. Create replacement credentials if the situation permits.
7. Revoke and measure rejected request counts.
8. Run read/write tests and restore services.
9. Monitor audit logs and complete the incident/change record.

## 13. Troubleshooting Rotation and Revocation

| Symptom | Causes to Check | Evidence |
| --- | --- | --- |
| New token returns 401 | Wrong token copied, expired, realm inactive, or wrong client auth scheme | Token metadata, realm, request format |
| New token returns 403 | Role lacks privileges | Role assignment and endpoint permissions |
| Old token still works | Wrong token/realm/format revoked or request uses another credential | Token inventory, client config, and audit log |
| Multiple old pipelines break at once | Shared credential revoked before rollout | Consumer mapping, 401 logs |
| Password changed yet pipelines still run | Clients use separate user/format tokens | Token inventory and client config |
| Resetting user token leaves service account untouched | Expected behavior by design | Token type and version docs |
| Format token not revoked | Nexus version/operation unsupported or format uses different credential | Version, realm, format, and API result |
| Ansible/Pub still authenticates after token reset | Base64 credentials are not Nexus-stored format tokens | User password and client credential config |
| Service account token shows no roles | Manager lacks nx-roles-read | UI/API permissions |
| Cannot view token value after creation | Tokens are shown only once | Create new token and revoke old token |
| Revoked token still sees incoming requests | Client retries/cached secrets or uses different credential | Access logs, token ID, runner config |
| Docker pull still succeeds after revoke | Image already in node cache or anonymous access | Test on clean node, anonymous role |
| Upstream proxy cache hit works but miss fails | Remote credential expired | Proxy logs, upstream auth |
| Mixed 401 and 403 responses | Some consumers updated secrets, others did not | Request identity, timestamp, endpoint |

### 13.1. Quick Investigation Runbook

1. Determine whether the failing request is client-to-Nexus or Nexus-to-upstream.
2. Record Nexus version/edition and format.
3. Identify credential type, owner, realm, role, and expiry.
4. Check which secret reference the client actually uses.
5. Confirm whether the client sends Basic or Bearer per format.
6. Check token status: active, expired, revoked.
7. Check permissions on repository/action.
8. Test the new credential on a canary.
9. Test the old credential from a clean client.
10. Cross-check audit/access logs and finalize inventory.

Never ask users to send tokens/passwords in chat for debugging. Only token ID/name, timestamp, userinfo-stripped endpoint, authentication type, and HTTP status are needed.

## 14. Practice Lab: Zero-Downtime Service Account Token Rotation

### 14.1. Lab Context

A Nexus lab supports Service Account Tokens. There is a service account:

~~~text
ci-billing-reader
Role: billing-artifact-read
Consumer: billing-release pipeline
~~~

The pipeline can read a Maven group and a Raw download repository. The old token is nearing expiry. The objective is to create a new token, update the secret, verify read-only access, revoke the old token, and prove the old token no longer works.

### 14.2. Part A — Inventory

Record:
- Nexus version/edition.
- Whether Service Account Realm is active.
- Service account name, role, and expiry.
- Token name/ID (do not record token value).
- CI secret reference and consumer.
- Repository endpoints permitted for reading.
- Endpoints/operations the identity is forbidden from writing to.

### 14.3. Part B — Create New Token

In the Service Account Tokens UI:
1. Create Token.
2. Name reflects rotation, e.g., billing-reader-2026q4.
3. Select exact role billing-artifact-read.
4. Select appropriate expiry.
5. Create token and save immediately into the secret manager.
6. Do not copy the token into terminal history, tickets, or chat.

### 14.4. Part C — Canary Testing

Update one canary instance of the pipeline to use the new token. Test GET on a known asset:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_SERVICE_ACCOUNT:$NEXUS_NEW_TOKEN" \
  "https://nexus.example.internal/repository/raw-downloads/releases/demo/1.0.0/manifest.json"
~~~

Next, attempt uploading to a staging repository if the identity is read-only. The result must be denied. If the upload succeeds, the role is broader than expected; halt rollout and fix permissions.

### 14.5. Part D — Rollout and Revocation

1. Update remaining consumers via the secret manager.
2. Run build/install/download tests from a clean runner.
3. Observe logs to confirm the new token is being used.
4. Revoke the old token in Service Account Tokens.
5. Verify old token metadata shows revoked.
6. From a clean credential store/profile, test a request using the old token and confirm 401.
7. Repeat GET with the new token and confirm success.
8. Record audit reference, operator, and timestamp.

Do not delete the old token before canary/required consumers have switched, unless this is an incident requiring immediate containment.

### 14.6. Part E — Fault Simulation

In the lab, one by one:
- Use a wrong or revoked token to verify 401.
- Use the read-only identity to upload and confirm denial.
- Assign a role missing read permission to distinguish authentication vs. authorization errors.
- Rotate the secret in one pipeline but not another, observing the stale consumer fail.
- Test one machine with an old credential helper and one clean runner.
- Record the difference between a cache hit and an actual request to Nexus.

### 14.7. Evidence Form

~~~text
Nexus version/edition:
Authentication realm:
Credential type:
Service account/user:
Token name/ID:
Role:
Expiry:
Secret manager reference:
Consumer pipelines:
Read test endpoint/result:
Write negative test/result:
Old token revoke timestamp:
Old token negative test:
New token positive test:
Audit event/reference:
401/403 observations:
Credential stores updated:
Owner/reviewer:
~~~

### 14.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Credentials classified | Password/user token/format token/service token |
| Version verified | Correct API and UI behavior |
| Consumer inventory complete | Owner, secret reference, expiry, and usage |
| New credential has proper role | Least privilege |
| Secret stored securely | No value in Git/logs/chat |
| Canary succeeded | Real client accesses successfully |
| Read/write separated | Read succeeds, out-of-scope action denied |
| Consumers rolled out | No pipelines left using valid old secret |
| Old token revoked | Status/audit event |
| Negative verification | Old token returns auth error from clean client |
| Secret rotation owned | Expiry/rotation schedule and accountable person |
| Logs clean | No Authorization/tokens/passwords stored |
| Rollback/incident plan | Procedure ready if consumers fail |

## 15. Self-Assessment Questions

1. How does a user token differ from a service account token in identity and purpose?
2. Why shouldn't personal passwords be used in CI/CD?
3. From which Nexus Repository milestone were Service Account Tokens introduced?
4. How must Service Account Realm be configured on self-hosted?
5. Why is a service account token shown only once and must be saved immediately?
6. How do Basic and Bearer authentication use service account tokens?
7. Which format tokens are affected by resetting a user token since Nexus 3.99.0?
8. Does resetting a user token revoke passwords or service account tokens?
9. Why might Ansible Galaxy/Pub credentials require changing the password instead of only resetting format tokens?
10. When should you reset a format-specific token instead of bulk-resetting all tokens?
11. Why should the old credential be revoked after consumers switch to the new token during routine rotation?
12. During a compromised-token incident, why might you need to revoke immediately even while pipelines are running?
13. How do you distinguish 401 from a revoked token versus 403 from missing permissions?
14. Why might a successful Docker pull fail to prove a new token is valid if an image is already cached?
15. Which data should go into audit records and which data must never be recorded?

**Completion criteria:** learners can inventory and classify Nexus credentials, choose the exact rotation/revocation method by version, realm, and format, update secrets for consumers via canary rollout, verify both permitted rights and denied actions, confirm old credentials are invalidated, and store audit evidence without leaking secrets.