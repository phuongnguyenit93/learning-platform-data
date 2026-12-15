# Rotating Secrets, Disabling Clients, and Revoking Token Issuance

A service account can keep requesting access tokens as long as the client is permitted to use the grant and its authentication method remains valid. Therefore, the machine identity lifecycle must cover rotating credentials, blocking new token issuance, and handling previously issued access.

These three actions do not have the same effect. Rotating a client secret changes the client's authentication material; disabling a client blocks activity based on client state; while already-issued access tokens may continue to be accepted by APIs until they expire or until an appropriate verification/revocation mechanism takes effect.

This lesson focuses on the Client Credentials Flow in Keycloak, with procedures applicable to services and background jobs independent of implementation language.

## 1. Separating Three Layers of Revocation

```mermaid
flowchart LR
    C[Workload credentials] -->|Client authentication| K[Keycloak token endpoint]
    K -->|Issue new tokens| T[Issued access tokens]
    T -->|Bearer token| A[API verifies and enforces permissions]
```

| Layer | Example Change | Goal |
|---|---|---|
| Credential | Rotate secret, stop accepting old secret | Parties holding the old credential can no longer authenticate |
| Issuance capability | Disable client, turn off service account capability within scope to block | Stop issuing new tokens for the revoked flow |
| Token usability | Lifetime, status checks, or revocation mechanisms at API/infrastructure | Stop access using existing tokens |

A complete procedure must state which layer was addressed. Saying "we rotated the secret" is not enough to claim all old tokens are invalidated.

## 2. Client Secret Is Not the Access Token Signing Key

A client secret is used by the client to prove its identity to Keycloak under the configured authentication method. JWT access tokens are typically signed by Keycloak using the realm's signing key per token issuance configuration.

Therefore:

- Changing one client's secret does not invalidate signatures on already-issued tokens.
- APIs do not need the workload's client secret to verify JWTs issued by Keycloak.
- Rotating the realm signing key is a different change with a blast radius that can affect many clients.
- Do not rotate the entire realm's signing key as the default response to a single leaked client secret.

Also determine whether the client accepts any other authentication methods. If the integration allows client-signed JWTs, certificates, or another mechanism, changing one secret does not necessarily revoke those authentication paths.

## 3. Choosing Actions Based on the Goal

| Goal | Action to Evaluate | What to Verify |
|---|---|---|
| Routine credential rotation keeping workload running | Planned secret rotation | Dual-secret support, rollout to all instances, retiring old secret |
| Compromised secret | Stop trusting exposed credential; consider disabling client first per situation | Already-issued tokens and other authentication methods |
| Stop all client activity | Disable client | No new tokens issued on relevant paths; old tokens handled separately |
| Stop only client credentials | Turn off relevant service account capability | Should other flows still be permitted? |
| Reduce business permissions | Revoke roles/scopes at the proper source | New tokens change; old tokens may still carry old permissions |
| End machine identity lifecycle | Disable, revoke permissions/credentials, handle data before evaluating deletion | Audit, dependencies, and recoverability |

Do not use client deletion as the first step for an incident that can be handled with disabled status. Deletion can affect the service account, role mappings, associations, and audit reconciliation.

## 4. Preparing Before Rotating a Secret

Example client:

```text
Realm: automation
Client ID: inventory-sync-worker
Workload: three sync job instances
Audience: inventory-api
Role: stock-read
Credential source: deployment secret vault
```

Before changing it, know:

1. Which authentication method the client uses.
2. Which instances, pipelines, or scheduled jobs receive the credential.
3. Whether workloads read credentials at startup, by version, or hot-reload them.
4. Whether Keycloak supports overlapping acceptance of old/new secrets under the current configuration.
5. How long access tokens live and how workloads cache tokens.
6. If the cutover fails, which recovery conditions are still permitted.

A job that runs only at month-end might not report errors immediately after a secret changes. Inventories must include rarely active workloads, not just instances currently generating requests.

Identify credentials by secret-vault version ID or authorized management record IDs; never put secret values into deployment names, tickets, or logs.

## 5. Zero-Downtime Secret Rotation Requires True Overlap Capability

There are two main models.

### 5.1. System Supports Simultaneous Acceptance of Old and New Secrets

Some Keycloak deployments support secret rotation through relevant mechanisms/policies and configuration. Verify the exact version, time limits, and how the old secret is retired.

Desired model:

```text
Phase A:
  Keycloak accepts OLD.
  All workloads use OLD.

Phase B:
  Keycloak accepts OLD and NEW per supported mechanism.
  Roll out NEW to workloads.

Phase C:
  All workloads have proven successful use of NEW.
  Keycloak stops accepting OLD.

Phase D:
  Test that OLD fails and NEW succeeds.
```

Do not assume a **Regenerate** button always keeps the previous secret working for a grace period. The exact semantics of the action must be verified on the live deployment configuration before relying on it for a rolling update.

### 5.2. System Accepts Only One Secret

If generating a new secret immediately invalidates the old one, an overlap window cannot be achieved simply by stretching the workload deployment schedule.

Choose an appropriate approach, such as:

- A coordinated maintenance/cutover window.
- Transition features supported by the version and product.
- An alternative model designed specifically and thoroughly verified.

Creating a new client can be a migration option in some systems, yet it changes the machine identity, audits, roles, audience, and related policies. Do not treat it as equivalent to rotating a secret without assessing those consequences.

## 6. Runbook for Routine Secret Rotation

### Step 1: Lock Down Scope and Success Criteria

Record the client, owner, workloads, credential storage, and related APIs. Minimum success criteria include:

```text
NEW obtains tokens.
NEW tokens have the right audience and permissions.
API allows required operations and rejects unauthorized ones.
All active instances/jobs have received NEW.
OLD can no longer obtain tokens after revocation time.
```

### Step 2: Prepare the New Secret via Supported Mechanism

Generate the new credential in the right client or execute the configured rotation flow. Transfer the new secret directly into the secret management system in use, avoiding shared documents or command lines saved in history.

Do not simultaneously change unrelated permissions and mappers when the sole goal is credential rotation. Keeping changes focused helps isolate causes when failures occur.

### Step 3: Roll Out to Workloads

Update secret version references, reload, or restart according to known mechanisms. With multiple instances, roll out in batches and observe results.

Do not use "deployment succeeded" as sole evidence. Workloads may still be using cached old tokens and not yet actually requesting tokens with NEW.

### Step 4: Force Controlled Verification of the New Token Path

Trigger one token fetch using NEW in each instance group/deployment path to verify, or use an appropriate canary mechanism. Do not print tokens or secrets to logs.

Check the API as well, since a successfully issued token might still lack audience or roles due to other settings.

### Step 5: Stop Accepting OLD

Once sufficient evidence is collected, end the transition window via the supported mechanism. Even if the old secret has an automatic expiration timestamp, observe that the restriction actually takes effect.

### Step 6: Negative Testing and Config Cleanup

Confirm authentication requests using OLD fail to obtain tokens while NEW continues working. Clean up old secret references per retention policy and update governance records without storing secret values.

A controlled negative test is crucial evidence; seeing NEW work alone does not prove OLD has been revoked.

## 7. Disabling a Client to Block Token Issuance

Within the right realm and client, the **Enabled** status governs client operational capability. Disabling this state is a direct measure when a client needs to be halted as designed.

Before acting, confirm the exact client identity. Display names may not be unique or match the Client ID. With admin APIs, many endpoints use the client's internal ID rather than the Client ID string; avoid confusing those two values.

After disabling, verify:

- `client_credentials` requests no longer receive tokens.
- Related client authentication methods and issuance flows leave no unintended bypass paths.
- Workloads handle errors cleanly without infinite request loops.
- Applications/dependencies sharing the client have been identified.

Using a separate client per workload gives this action a cleaner blast radius. If multiple systems share a secret/client, disabling one client can halt several jobs simultaneously.

## 8. Disabling Service Account Capability and Reducing Permissions Are Other Options

If the goal is solely to stop a client from using the Client Credentials Flow, evaluate disabling the service account capability per supported configuration.

However:

- The client may still have other capabilities/flows enabled.
- Disabling a capability does not replace credential revocation if credentials were exposed.
- Already-issued tokens are not modified.
- Outcomes must be verified at the token endpoint rather than only inspecting UI toggles.

Similarly, revoking service account roles primarily affects permissions in newly issued tokens. If old JWT tokens still contain the roles and APIs verify only locally, those permissions may remain usable for the token's lifetime.

Choose actions aligned with the objective: stopping new issuance, reducing permissions, or stopping acceptance of old tokens.

## 9. Already-Issued Tokens Must Be Handled Separately

A JWT access token can be verified by APIs using a public key without calling back to Keycloak on every request. In that model, APIs can continue accepting valid unexpired tokens after:

- The client secret has been rotated.
- The client has been disabled.
- Service account roles have been removed in Keycloak.

This depends on the API's verification mechanism and policy; never promise immediate effect from a single client admin action alone.

### Controls to Evaluate

| Mechanism | Role | What to Verify |
|---|---|---|
| Appropriate access token lifetime | Caps how long tokens can be used | Actual lifetime, clock skew, and all acceptors |
| Appropriate introspection/status check | Can allow APIs to act on checked state | Which state is reflected, caching, latency, and failure behavior |
| Identity or token-level revocation/deny list at infrastructure | Blocks per deployed operational policy | Scope, matching criteria, and consistency |
| Not-before policies if properly integrated | Can reject tokens issued before a cutoff per design | Does the API actually read/enforce that policy? |
| Session/refresh token revocation if used by the model | Blocks continued token acquisition from related state | Actual session/token types and token endpoint behavior |

Do not assume a logout button or not-before policy takes effect automatically across all custom JWT APIs. You must know the exact mechanism the API uses.

The Client Credentials Flow typically does not need refresh tokens in simple models. If a deployment enables refresh capabilities or creates related session state, include them in the revocation inventory rather than ignoring them because "service accounts have no user".

## 10. Measuring Time to Access Termination Properly

A procedure can record timestamps:

```text
T0: revocation action begins in Keycloak
T1: all blocked token issuance paths reject new requests
T2: latest time a token could have been issued before the block took effect
T3: all APIs stop accepting tokens within the revoked scope
```

Do not assume T0 and T1 are necessarily identical in a multi-node deployment or when requests are in flight. Account for in-flight requests and observe consistency across live access paths.

If relying solely on JWT expiration, a bounding estimation model is:

```text
Time acceptance stops
  depends on last issued token
  + relevant maximum lifetime
  + allowed clock skew and actual verification policy.
```

This is not an automatic guarantee; verify lifetimes and verifiers across APIs. If revocation must happen faster than that bound, a blocking/status-check mechanism meeting the requirement is necessary.

## 11. Runbook for Suspected Secret Exposure

Unlike routine rotation, secret exposure should not prolong acceptance of OLD merely for convenient cutover.

A sample procedure:

1. **Determine scope.** Exact client, realm, sharing workloads, permissions, and APIs reachable by tokens.
2. **Block continued token issuance.** Disable the client or stop accepting the exposed credential via a verified path, depending on goals and urgency.
3. **Evaluate issued tokens.** Identify time window, audience, permissions, and API mechanisms to stop acceptance if necessary.
4. **Replace credential over a protected channel.** Never distribute NEW through the same path suspected of leaking OLD.
5. **Fix the leak source.** Source code, pipeline, logs, images, config variables, or secret distribution system.
6. **Controlled restoration.** Re-enable only required client/flows after NEW is properly provisioned and the risk is addressed.
7. **Preserve evidence and review activity.** Cross-check token issuances and API actions, not just failed logins.

Never use a suspected-compromised credential as a rollback option to keep a service running. Select mitigations appropriate for incident scope and service requirements.

## 12. Rollback for Routine Rotation

Rollback may be permissible when there are no signs of compromise and OLD remains protected and still allowed by policy. First establish:

- Is OLD still accepted by Keycloak?
- Does the old secret still reside in the managed vault and can it be distributed safely?
- Can all instances roll back uniformly?
- Is there a policy preventing re-activation of revoked credentials?

Do not assume you can always re-enter an old secret or extend its lifetime under every rotation mechanism. If the product does not support it, recovery may mean issuing another credential and redeploying.

Rollback must have stop conditions. Repeatedly rotating secrets without knowing which instance runs which version increases errors and prolongs retention of unnecessary credentials.

## 13. Verification Matrix

The table below is a test plan, not executed test results:

| Case | Outcome to Verify |
|---|---|
| Valid NEW and client enabled | Token obtained with expected audience/permissions |
| OLD after transition ends | Fails to obtain token |
| Wrong secret | No token issued |
| Client disabled | No new tokens issued through blocked flows |
| Service account capability turned off | Client credentials stops working without unexpected paths |
| One instance still holds OLD | Monitoring detects it; rollout is not marked complete |
| Workload still holds cached token | Distinguish successful API calls from successful auth with NEW |
| Old token after secret change | Observed per verification mechanism; not assumed invalidated |
| Old token after disabling client | Observed at API and time to stop acceptance measured |
| Role revoked | New tokens lose permission; old tokens handled per policy |
| Another auth method still enabled | No token-issuance path left open within revoked scope |
| Client restored | Only approved flows, roles, and credentials work |

Negative tests should be bounded to avoid causing continuous workload retries or unnecessary audit noise. Do not record secret values or access tokens in test evidence.

## 14. Operational Observability and Evidence

Useful details may include:

- Exact realm and Client ID / internal identifier.
- Credential version in the secret vault, not the credential value.
- Timestamp of change and actor/process performing it.
- Workloads/instances that have loaded the new version.
- Token retrieval results and categorized error types.
- Audience, permissions, and correlation IDs within permitted logging scope.
- Timestamp when new token issuance stopped and timestamp when API stopped accepting access.

An authentication error response may come from wrong client, wrong credentials, disabled client, or mismatched method. Do not infer cause solely from a generic message; cross-check using controlled configuration and logs.

A solid procedure produces positive and negative evidence: NEW operates with proper permissions, OLD can no longer obtain tokens, and already-issued tokens are handled within the defined revocation timeframe.

## 15. Decommissioning a Client

When a workload is retired, handle it as a machine identity lifecycle:

1. Confirm no active dependencies or infrequent jobs remain.
2. Disable the client as planned.
3. Stop provisioning/distributing credentials and revoke needed permissions.
4. Handle remaining tokens and access as required.
5. Preserve audits and required configuration records per policy.
6. Evaluate deleting the client only after understanding impacts on the service account and associations.

Rotating secrets, disabling clients, and revoking tokens are three tools with distinct scopes. Service account lifecycle design must coordinate them to both block new token issuance and know precisely when access via old tokens ends.
