# Client Secret Management and Safe Rotation

A client secret is a confidential client's authentication credential to Keycloak. If the secret is exposed, anyone holding it can attempt to authenticate as that client at relevant endpoints, within the configured flows and permissions. If the secret is changed without coordinating with consuming applications, the system can break logins, token refreshes, or service token issuance.

Therefore, secret management must encompass protecting the value, provisioning to workloads, rotation, post-change verification, and incident response. Clicking to generate a new secret once is not a complete replacement workflow.

This lesson belongs to the **Client Registration** chapter and applies to Keycloak as a centralized identity platform. Guidance applies to diverse backends and services, independent of programming language or security framework.

## 1. What Does a Client Secret Authenticate?

A client secret proves the caller possesses the credential issued to the client under the configured method. It is not:

- An end user's password.
- The realm's access token signing key.
- Proof that a user completed MFA.
- Automatic Keycloak administrative privileges.
- An encryption mechanism for all issued tokens.

A client can use a secret when exchanging an authorization code, requesting tokens via client credentials, or calling endpoints requiring client authentication per configuration. Business permissions continue to depend on roles, scopes, audiences, and resource policies.

### 1.1. Use Only Where Secrets Can Be Kept

A confidential client's secret must stay on a backend or organization-controlled workload. Do not put a secret into JavaScript, mobile apps, or desktop installers as a shared value and rely on it to authenticate a trusted client.

If the frontend executes OIDC directly, a public client with code flow and PKCE is far more appropriate than embedding a secret. If the backend executes the protocol, the secret must remain on the backend.

### 1.2. Authentication Method Must Match Configuration

For example, with `client_secret_basic`, the client sends credentials via HTTP Basic at the appropriate endpoint. Base64 does not encrypt secrets; HTTPS remains essential.

With `client_secret_post`, the secret resides in the body per the configured and supported method. Do not send secrets via query strings. Regardless of method, request logs, proxies, and observability tools must avoid recording raw values.

If the client uses JWTs signed with a private key, that is a separate key management lifecycle. Regenerating a shared secret does not replace rotating a private key.

## 2. Blast Radius When a Secret Is Exposed

Impact depends on the client's configuration:

| Configuration Used | Capabilities to Assess Upon Secret Exposure |
|---|---|
| Client credentials and service account | Holder of secret can request tokens under machine identity with granted permissions |
| Authorization Code | Secret is one component of code exchange; does not mean knowing codes or all user passwords |
| Refresh tokens when used by flow | Assess whether refresh tokens were also exposed and endpoint authentication conditions |
| Introspection/revocation if used | Assess calling permissions and impact within permitted endpoint scope |
| Secret shared across multiple workloads | Hard to pinpoint call sources and scope of systems needing updates |

Do not conclude secret exposure automatically compromises all user accounts. Also do not dismiss a secret as unimportant just because the client mainly uses code flow. You must inventory all flows, service accounts, and actual client permissions.

## 3. Lifecycle Management from Client Creation

### 3.1. Creation and Provisioning

Use Keycloak's credential generation mechanism or a validated process. Do not set short, predictable secrets or reuse human passwords.

After creation, store the value in the organization's secrets management system. Workloads must receive read permissions scoped by identity and environment. Never treat repositories, documentation files, or chat history as official distribution channels.

### 3.2. Separating Identities and Environments

Example:

```text
catalog-sync-dev
catalog-sync-staging
catalog-sync-prod
```

Each environment has its own credentials. Workloads with different permissions or owners should also consider separate clients.

One secret shared across services may reduce initial configuration count, yet increases blast radius and complicates replacement. If you do not know who still uses a secret, you lack the information to schedule safe revocation.

### 3.3. Tracking via Metadata

Manage:

- Client ID, realm, and environment.
- Application owner and operational contact.
- Authentication method.
- Workloads actively using it.
- Secret version in the secrets manager.
- Creation time, rotation time, and expiration deadline if policy dictates.
- Rollout status and verification results.

There is no need to record secret values in inventory sheets. Version IDs and secrets store references are usually sufficient for coordination.

## 4. Storage and Usage on Workloads

A secrets manager or infrastructure secrets mechanism helps control distribution, but the application must still consume it properly.

Check:

- Is the secret loaded at startup or is there a reload mechanism?
- Is the value pinned to a fixed version or referencing the current version?
- Do workers, cron jobs, and long-running processes share the same update mechanism?
- Are credentials cached in memory?
- Can error logs, debug endpoints, or crash dumps contain the value?

Changing a value in the secrets manager does not guarantee every running process has updated. Process environment variables generally do not change automatically just because an external config source updated. Reloading config or rolling out instances may be required.

A successful API check using an old access token also does not prove the workload is using the new secret: the app might not have requested a new token yet.

## 5. Replacing Secret, Revoking Secret, and Revoking Tokens Are Three Different Actions

| Action | Primary Effect | What Must Not Be Assumed Automatically |
|---|---|---|
| Generate new secret | Creates replacement credential per version/policy mechanism | That old secret is definitely still valid or definitely invalidated |
| Expire/revoke old secret | Blocks further authentication with that secret per applied scope | That all already issued access tokens are deleted or lose signatures |
| End session or handle refresh tokens | Limits ability to continue sessions/issue tokens per corresponding mechanism | That every API verifying JWTs locally knows immediately |
| Revoke access at resource | Blocks access per API or enforcement point design | Replaces protecting client credentials |

Already signed access tokens do not change automatically when a secret is rotated. If APIs verify JWTs locally only, old tokens may still be accepted until expiration or additional revocation mechanisms take effect.

When refresh tokens exist, post-rotation impact also depends on flow, authentication method, and endpoint checks. Test actual behavior; do not assume changing the secret always invalidates all refresh tokens or leaves them unaffected.

## 6. Two Main Replacement Models

### 6.1. With an Overlap Window

In a configuration supporting secret rotation with a transition period, the new secret is accepted while the previous secret remains valid within a defined scope and window.

```text
Before replacement:
  S_old valid

Transition period:
  S_new valid
  S_old still valid with limits

After completion:
  S_new valid
  S_old revoked or expired
```

Some Keycloak versions/configurations provide secret rotation via client policies and related settings. Retention of rotated secrets, lifetimes, and enforcement behavior must be confirmed on the operating version.

Do not assume clicking regenerate always creates a two-secret phase. Nor assume an arbitrary number of old secrets can be kept; a subsequent rotation may affect an existing transition window.

### 6.2. Without an Overlap Window

If generating a new secret immediately invalidates the old secret, coordinate changes in Keycloak and all consumers. A maintenance window or alternative replacement design may be needed.

Zero downtime cannot be guaranteed merely by changing values quickly across two systems. There remains a window where one side uses old info while the other accepts only new info.

Options to consider by architecture:

- Short, controlled maintenance window with clear recovery criteria.
- Adding overlap-capable rotation if supported by version and policy.
- Planned migration to a new client with separately verified identity, permissions, and audience.

A new client is not a transparent secret swap: Client ID, service account, related token values, and policies may change. Do not copy all old permissions to a new client without review.

## 7. Preparing a Scheduled Rotation

Before making changes, build a complete consumer inventory:

```text
Client: catalog-sync-prod
Consumers:
- persistent worker: 6 instances
- scheduled job: runs nightly
- recovery tool managed by operations team
Auth method: client_secret_basic
Target API: course-api
```

Check further:

1. Does an actual overlap mechanism exist?
2. What are the lifetimes of the current and rotated secrets?
3. How do workloads reload values?
4. How will rarely run jobs be verified before revoking the old secret?
5. Who is authorized to generate, read, and revoke secrets?
6. If the secret-generation response is lost, how is state recovered?
7. What criteria allow ending the transition?

Only one coordinator or responsible operator should execute secret generation during a single rollout. Two processes regenerating concurrently can cause rollouts to use different generations.

## 8. Runbook for Replacement with Overlap

### Step 1: Confirm State and Policy

Cross-check exact realm, Client ID, and internal client ID. Confirm the overlap mechanism in an equivalent test environment before applying in production.

Record the current secret version via metadata; do not copy the secret value into notes.

### Step 2: Generate New Secret and Store Immediately in Secrets Store

Execute via supported UI or API. Handle the response through a secure channel to store the new secret, avoiding printing the response to CI logs or centrally collected terminal histories.

Do not generate a new secret and send it through multiple manual channels to different teams. Use one managed version that all consumers can reference.

### Step 3: Verify the New Secret Works

Use a test or canary consumer to perform real client authentication and obtain fresh tokens per the appropriate flow. Verify tokens have the right issuer, audience, and permissions.

If the design requires overlap, confirm the old secret is still accepted within the defined window using controlled testing. Do not infer this solely from a UI label.

### Step 4: Roll Out Consumers

Update secret references or redeploy workloads per configuration reload mechanisms. Monitor every instance group and scheduled job.

```mermaid
sequenceDiagram
    participant O as Rotation Coordinator
    participant K as Keycloak
    participant S as Secrets Store
    participant W as Workloads
    O->>K: Generate new secret per overlap policy
    K-->>O: Result with new credential
    O->>S: Save new version via secure channel
    O->>W: Rollout or reload configuration
    W->>S: Read designated version
    W->>K: Authenticate and issue new token
    W-->>O: Verification status and metadata
    O->>K: Revoke rotated secret when criteria met
    O->>K: Verify old secret is rejected
```

The diagram illustrates coordination, not implying Keycloak and the secrets manager share a database transaction.

### Step 5: Verify All Consumers Have Switched

Do not check only services actively serving traffic. A cron job that did not run during the replacement batch may still carry the old secret.

Evidence should include the secret version loaded by workloads, time of fresh authentication/token issuance, and outcome of permissioned actions. If telemetry does not distinguish secret generations on Keycloak's side, use workload metadata and controlled tests instead of guessing.

### Step 6: Revoke or Expire the Old Secret

Once all consumers have switched and criteria are met, revoke the rotated secret via the supported mechanism or confirm it expired per policy.

Overlap windows should be finite. Leaving old secrets valid indefinitely merely adds another credential rather than completing replacement.

### Step 7: Post-Revocation Checks

Confirm:

- The new secret still authenticates successfully.
- The old secret is rejected at endpoints and contexts being tested.
- Instances and background jobs show no spike in authentication errors.
- APIs continue enforcing proper permissions.
- No late-discovered consumer is using the old version.

## 9. Runbook When There Is No Overlap

If the environment does not support or is not configured to retain the prior secret:

1. Choose an approved outage timing and impact scope per operational procedures.
2. Prepare rollout mechanisms and storage for the new version in advance.
3. Pause or control jobs that may fail mid-run if needed.
4. Regenerate the secret on the exact client.
5. Save and deploy the new version to consumers.
6. Force fresh token issuance in a controlled manner rather than relying only on token caches.
7. Resume traffic or jobs, monitor errors, and reconcile retries.

Recovery plans should not assume the exact old secret can be restored or that the old secret remains valid. That capability depends on version, permissions, and credential management methods. In many cases, the remediation path is completing rollout of the new secret.

If the organization mandates zero downtime, solve transition capability in design prior to the replacement window, rather than promising a sequence of manual steps will eliminate every error gap.

## 10. Operating via Admin Console and Admin REST API

### 10.1. Admin Console

Select the right realm and client, confirm client authentication and active credential method. For shared secrets, the credentials section typically provides view or regenerate actions depending on permissions and version.

Before choosing regenerate, explicitly confirm behavior for the active secret: immediate invalidation vs. becoming a time-bounded rotated secret. Do not experiment in production to discover this behavior.

### 10.2. Look Up the Right Client ID

The examples below illustrate API shapes only. Do not execute verbatim and never place real values in documentation.

```http
GET /admin/realms/{realm}/clients?clientId=catalog-sync-prod HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Verify the result and take the internal `id` for `{client-uuid}`. Do not use Client ID in place of internal ID on endpoints requiring the internal ID.

### 10.3. Read or Regenerate Secret

Read secret details when authorized:

```http
GET /admin/realms/{realm}/clients/{client-uuid}/client-secret HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Regenerate secret:

```http
POST /admin/realms/{realm}/clients/{client-uuid}/client-secret HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Responses may contain sensitive credentials. Tooling must deliver the value where needed without printing the full response into logs.

### 10.4. Rotated Secret When Supported by Version/Config

Some versions provide dedicated endpoints for the prior secret:

```http
GET /admin/realms/{realm}/clients/{client-uuid}/client-secret/rotated HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Revoke rotated secret per endpoint capabilities:

```http
DELETE /admin/realms/{realm}/clients/{client-uuid}/client-secret/rotated HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

The existence of an endpoint does not prove the realm has the desired overlap policy enabled. Check version, client policy, lifetimes, and actual authentication behavior.

### 10.5. Do Not Blindly Retry Regenerate

POST to regenerate a secret is a state-mutating operation. If a timeout occurs, Keycloak may have created the new secret while the response was lost. Retrying can generate yet another generation and affect any secret in transition.

Re-read state using appropriate permissions and reconcile with the coordination ledger before deciding how to proceed. If the two sides do not share a transaction, design must handle the state where creation succeeded but saving to the secrets manager failed.

## 11. Replacing Secrets Across Multiple Instances and Regions

A client may be used by multiple instances or workloads across multiple regions. Rotation must cover all consumers, not just the newly deployed cluster.

Consider:

- Long-lived instances rarely restarted.
- Workers spinning up only when queues have items.
- Rarely run scheduled jobs.
- Disaster recovery environments.
- Configs pinned to an old secret version.
- Token caches masking secret errors initially.

Rollout status should be tracked by consumer group:

| Consumer | Target Version | Loaded New Version? | Requested Fresh Token? |
|---|---|---|---|
| Region A workers | `credential-v2` | Yes/No | Yes/No |
| Region B workers | `credential-v2` | Yes/No | Yes/No |
| Nightly job | `credential-v2` | Yes/No | Yes/No |
| Recovery tool | `credential-v2` | Yes/No | Yes/No |

Version labels are metadata, not secrets. Revoke the old secret once sufficient evidence exists per process, not merely when a new deployment reports healthy.

## 12. Handling Secret Exposure Incidents

Scheduled rotation and secret exposure response have different timing goals. Once exposure is confirmed, the window allowing the old secret to continue working must be decided based on impact severity, not kept long by default like a maintenance schedule.

Reference procedure:

1. Identify the exact client, realm, environment, and scope of exposed info.
2. Inventory flows, service accounts, and permissions potentially usable.
3. Revoke or invalidate exposed credentials per incident response procedures.
4. Provision and roll out replacement credentials through controlled channels.
5. Assess already issued tokens, sessions, and API access.
6. Inspect token issuance logs and related business actions.
7. Remove the cause of leakage from source code, pipelines, logs, or config endpoints.

If a secret entered a public bundle or repository history, deleting it from the current version does not make it secret again. Replace credentials and handle affected artifacts per system procedures.

Do not rotate the entire realm's token signing key merely to replace a client secret. Those are two key types with different impact scopes. If already issued tokens must be blocked, use revocation or resource-side enforcement suited to the incident.

## 13. Diagnosing Post-Rotation Errors

| Symptom | Points to Check |
|---|---|
| Some instances report auth errors | Consumers did not reload secret, wrong version, or incomplete rollout |
| API keeps working yet fresh token issuance fails | Unexpired token caches masking credential errors |
| Job only fails the following night | Scheduled task not tested during rollout |
| New secret works in a tool but not in the app | Auth method, encoding, trailing newlines, or value loading |
| Old secret still works after replacement | Rotated secret not expired or revocation step incomplete |
| Both secrets fail | Wrong client/realm, mismatched method, client status, or another regeneration occurred |
| Unexpected multiple generations | Concurrent coordination or uncontrolled operation retries |
| Client authenticates yet API returns 403 | Roles, scopes, audience, or resource conditions, not necessarily the secret |

Do not enable logging of full request bodies to debug an `invalid_client` error. Cross-check metadata, endpoints, and authentication methods; if deep inspection is needed, keep sensitive data within protected tools and scope.

## 14. Testing a Replacement Process

Before production, use a test client with an equivalent configuration:

1. Authenticate with the current secret and issue a fresh token.
2. Generate a new secret per expected policy.
3. Confirm the new secret works.
4. Confirm behavior of the old secret during the transition window.
5. Roll out multiple consumers with real config-loading mechanisms.
6. Test an un-updated consumer to observe expected failure.
7. Revoke or wait for the old secret to expire per policy.
8. Confirm the old secret is rejected and the new secret keeps working.
9. Test pre-rotation access tokens separately to understand revocation limits.
10. Simulate timeout or secrets manager save failure in a controlled environment.

Do not re-test secret-generating operations in production merely to verify documentation. A validated runbook and one clear coordination owner are required.

## 15. Completion Criteria

A client secret replacement batch is considered complete when:

- The right client and right environment were processed.
- The new secret is stored and distributed via secrets management.
- All consumers in scope have loaded and authenticated using the new version.
- The old secret is invalidated per policy, not merely removed from a config file.
- Required flows and API permissions continue operating properly.
- Relevant tokens/sessions were handled per the replacement's requirements.
- Adequate metadata and verification evidence exist without unnecessarily storing secret values.

Managing client secrets is managing an application identity across its entire operational lifecycle. Generating a strong secret is only the starting point; safe replacement requires understanding Keycloak's transition capabilities, how consumers receive configs, and the distinction between client credentials and already issued tokens.