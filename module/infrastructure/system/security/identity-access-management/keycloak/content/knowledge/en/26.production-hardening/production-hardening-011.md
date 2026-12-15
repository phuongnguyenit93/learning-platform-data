# Disabling Unused Capabilities and Flows

A production Keycloak deployment should expose only the capabilities the system genuinely needs, with clear owners and usage scope. Every enabled grant, client, identity provider, or extension can introduce additional authentication paths, permissions, dependencies, and operational overhead.

Disabling unused capabilities is an evidence-backed reduction process. You must know whom a capability serves, which layer it lives at, whether tokens/sessions or data still depend on it, and how to test after disabling it. Randomly toggling off options or deleting built-in clients can cause outages without reducing the right risks.

This lesson belongs to the **Production Hardening** chapter and applies to Keycloak as a shared identity platform for web apps, mobile apps, APIs, background services, and OIDC/SAML integrations, independent of language or framework.

## 1. What Defines an "Unused Capability"?

A capability may appear rarely in logs yet remain vital for month-end jobs, standby systems, or account recovery flows. Conversely, a feature used long ago may have had no business need for ages while retaining credentials and privileges.

Determine status from at least three sources:

1. **Design and ownership:** who needs the function, why, and which environments use it.
2. **Actual configuration:** which client/realm/feature/provider enables it.
3. **Operational evidence:** requests, events, jobs, and tests demonstrating usage.

Do not treat absence of events over a short window as sole proof to delete something. Nor should you keep a capability forever just because "we might need it later." If something lacks an owner, route it through a clear verification and disposition process.

### Minimal Inventory Table

| Capability | Scope | Owner | Current need | Evidence | Decision |
|---|---|---|---|---|---|
| Authorization code | Web client | App team | User logins | Valid flows and traffic | Keep |
| Direct access grants | Web client | App team | None | No legitimate component uses it | Disable after testing |
| Service account | Sync client | Integration team | Background sync | Scheduled job | Keep, narrow privileges |
| Legacy social IdP | Realm | Unclear | Needs verification | Historical linked accounts exist | Investigate before disabling |
| Experimental custom provider | Server | Platform team | Trial ended | No remaining dependencies | Remove per process |

## 2. Distinguish Control Layers

A capability may be exposed across multiple layers. Disabling at the right layer keeps changes clearly scoped.

| Layer | Examples | Question to answer |
|---|---|---|
| Build / server feature | Optional or preview feature | Does the server need to provide this capability? |
| Realm | Self-registration, remember me, identity providers, auth flows | Does this realm need that behavior? |
| Client | Standard flow, implicit, direct access grants, service account | Which grants/flows may this client use? |
| Permissions & scopes | Service account roles, offline access, exchange rights | What can the principal do after authenticating? |
| Proxy / network | Admin paths, operational listeners, provider egress | Who can reach the serving points? |
| Extensions & artifacts | Custom providers, themes, dependencies | What code is actually deployed/running? |
| Lifecycle | Retired clients, old secrets, stale sessions | Have remaining artifacts been revoked? |

A feature disabled server-wide affects multiple realms. A grant disabled on a client narrows only that client's capabilities. Choose the smallest scope matching your objective while verifying no other config re-opens the same access path.

## 3. Minimize OIDC Client Grants and Flows

### 3.1. Standard Flow / Authorization Code

Interactive login apps generally require authorization code flow per chosen architecture. When needed, keep it and apply proper constraints such as narrow redirect URIs, transaction checks, and PKCE per client type/support.

A client using only `client_credentials` for background jobs may not need standard flow. Disabling unused flows prevents a machine-to-machine client from becoming an unintended interactive login path.

Do not assume disabling standard flow revokes all previously issued tokens or sessions. Handle existing lifecycle state according to the change objective.

### 3.2. Implicit Flow

If applications do not use implicit flow, do not enable it "just for compatibility." For new designs, prefer flows aligned with current security standards, typically authorization code with PKCE where applicable.

If legacy integrations remain, document who uses them, the risks, and a migration plan. A configuration toggle existing is not a reason to leave it enabled on all clients.

### 3.3. Direct Access Grants

Direct access grants typically involve applications sending user credentials directly to the token endpoint via password grant where supported. This creates a special relationship: the application handles user passwords and may bypass desired interactive authentication steps.

Without an evaluated requirement, disable this capability on clients. Never enable it just so a test script can log in conveniently or to test tokens without opening a browser.

For integrations still using it, establish a migration plan. Never push machine-to-machine tasks onto real human accounts with password grant when a service account is the appropriate model.

### 3.4. Service Accounts / Client Credentials

Enable service accounts only when a client requires a machine-to-machine identity. Service accounts carry credentials and privileges; if unneeded, those credentials and roles are unnecessary assets.

When keeping a service account:

- Grant only necessary roles and scopes.
- Check whether composite roles and default roles expand permissions.
- Manage credentials and rotation with clear ownership.
- Never share the same client/secret across services lacking a shared trust boundary.

Disabling a service account does not replace checking issued tokens or credentials still stored in consuming systems.

### 3.5. Device Flow, CIBA, and Other Grants

Enable specialized flows only when matching devices/apps and operational procedures exist. Depending on version, some capabilities also depend on features or extra settings.

A flow meant for browserless devices should not be enabled on a web client just in case it is needed later. Each authentication path must be tested for authorization behavior, expiration, rejection, and abuse handling.

### 3.6. Token Exchange and Delegation Paths

If your configuration/version supports token exchange or related delegation features, restrict exact clients, subjects, audiences, and permitted rights. A client with no exchange need should not hold that capability.

Do not assume all variants of exchange, impersonation, or delegation share the same permission model. Inspect the active model and avoid retaining broad admin rights just to make an exchange integration work.

## 4. Minimal Configuration Examples by Client Purpose

The table below reflects design intent, not an import file or rule for every built-in client:

| Capability | Web app with OIDC backend | Public browser app | Machine-to-machine sync service |
|---|---|---|---|
| Authorization code | Needed per design | Needed per design | Usually unneeded |
| PKCE | Apply per design/capability | Required per chosen model | Not applicable to client credentials |
| Implicit | Disabled unless valid integration exists | Disabled unless valid integration exists | Disabled |
| Direct access grants | Disabled unless specifically justified | Disabled unless specifically justified | Disabled |
| Service account | Disabled if no machine tasks | Never embed secret to mimic confidential client | Enabled with least privilege |
| Client authentication | Yes, using protected credential method | Public clients cannot safely hold embedded secrets | Yes, per chosen method |
| Offline access | Grant only with evaluated need | Grant only with evaluated need | Do not add just to extend access tokens |
| Device / specialized flows | Disabled if unused | Disabled if unused | Enable only for matching device/integration model |

A public client without a secret is not "disabling auth to reduce surface." It is a client type with matching protocol constraints. Never disable client authentication on a confidential client to work around a secret error.

If one client currently serves both web logins and background sync tasks, consider splitting client identities so permissions, credentials, flows, and lifecycles are easier to manage.

## 5. Disabling a Flow Does Not Mean Blocking the Whole Token Endpoint

Multiple grants share the token endpoint. If the system still needs authorization code exchange, refresh, or client credentials, blocking the entire token endpoint at the proxy will break valid flows.

```mermaid
flowchart LR
    CODE[Authorization code exchange] --> TOKEN[Token endpoint]
    REFRESH[Refresh token] --> TOKEN
    MACHINE[Client credentials] --> TOKEN
    UNUSED[Disallowed grant] --> POLICY[Client / grant policy]
    POLICY -->|Reject| DENY[No token issued]
    TOKEN --> CHECK[Verify client, grant, and permissions]
```

Similarly, relying solely on a WAF to block a `grant_type` string does not replace Keycloak configuration. Backends might be reached via alternate paths or requests might use representations that filtering layers parse inconsistently.

Use supported client/realm controls to disable capabilities. Proxies/networks add architectural path restrictions rather than replacing protocol decisions at the identity server.

## 6. Minimize Capabilities at the Realm Level

### Account Self-Registration

If accounts come from internal provisioning or designated identity sources, the realm may not need public self-registration. Disabling unused registration reduces out-of-process account creation paths.

If self-registration is needed, design appropriate verification steps, abuse limits, and lifecycle management. Never disable it simply to avoid evaluating a real business requirement.

### Remember Me

Remember-me functionality affects session duration and persistence per configuration. Keep it only when appropriate for the audience, devices, and risk profile.

Disabling remember me does not replace configuring idle/max session timeouts or handling existing sessions. Test impact on users and related session policies.

### Password Reset and Account Recovery

If users manage passwords in an external system or the realm does not support local passwords, local reset flows may be unnecessary. However, account recovery is usually critical; have a clear alternative before disabling it.

Do not turn minimization into stripping all recovery mechanisms, forcing users onto uncontrolled privileged admin interventions.

### Identity Providers and User Federation

Removing or disabling unneeded providers shrinks trust relationships and credential dependencies. Before doing so, check:

- Which users can authenticate only via that provider.
- Whether linked accounts have suitable login/recovery alternatives.
- Whether first-login/broker flows and account-linking policies depend on it.
- Whether imported data, caches, or local credentials affect post-disable behavior.
- Whether provider secrets and rights on external systems have been revoked.

Disabling a provider does not automatically delete all imported accounts or all sessions created through it. Verify behavior on the running configuration.

### Custom Authentication Flows

Keep only flows and executions with a clear current purpose. A flow not bound as the main flow may still exist in configuration for client overrides or specialized workflows.

Before deleting, search for all references within managed configurations. When changing flows, test MFA, required actions, identity brokering, re-authentication, and error paths; do not test only one successful password entry.

## 7. Unused Clients, Scopes, and Permissions

### Retired Clients

A client no longer used by any application yet left enabled can still hold secrets, service accounts, redirect URIs, and permissions. Follow a decommissioning workflow:

1. Confirm with owners and check infrequently running workloads.
2. Disable the client per plan if appropriate.
3. Remediate related tokens/sessions, credentials, and permissions per objective.
4. Monitor impact over a chosen window.
5. Delete or archive secret-free configuration per policy once criteria are met.

Disabling before deletion helps catch overlooked dependencies, though it should not turn into an indefinite temporary state.

### Client Scopes and Mappers

An unnecessary scope/mapper can cause tokens to carry extra claims or permissions beyond actual need. Review both default and optional scopes, along with roles influencing token contents.

Removing unnecessary sensitive claims reduces distributed data. However, scopes/mappers may also serve other applications sharing them; evaluate scope before editing.

### Offline Access

Offline access is a distinct capability requiring justification. When no longer needed, address permissions/scopes for new grants alongside existing offline sessions/tokens per policy.

Removing a scope from configuration alone is insufficient to conclude all prior offline tokens stopped working. Test refresh behavior and corresponding session states.

### Built-In Clients and Roles

Default clients or roles for account management, administration, brokering, or automation may serve internal roles. Do not delete them just because their names do not look like business apps.

Understand their function, dependencies, and supported hardening approaches. Restricting admin paths, permissions, or flows appropriately usually makes more sense than deleting components you do not yet understand.

## 8. Server Features and Extensions

### Optional / Preview Features

Avoid enabling features en masse just to get one experiment working and leaving them on into production. Every enabled feature needs version support, an owner, a rationale, and an update process.

Some features may be selected at build time or require rebuild/redeploy rather than just runtime config changes. Check how your running version applies them and confirm the final artifact carries the exact intended feature set.

Never copy a feature list from a different version without verifying. Ignored, renamed, or unsupported options can cause disabling intent not to take effect as expected.

### Custom Providers and Dependencies

Removing unused extensions reduces deployed code and security patching surface. Before removing, check whether realm/client configs reference them and identify needed migrations.

Deleting a setting from the UI does not necessarily remove the artifact from the image. Conversely, removing an artifact before migrating config can prevent startup or break flows.

### Themes

Legacy themes, unnecessary frontend libraries, and third-party assets increase maintenance burden. Retain only genuinely used themes and include post-update testing.

Never rely on hiding UI buttons as a substitute for disabling server-side capabilities. Callers can still hit endpoints directly if the feature remains permitted.

## 9. Things You Should Not Disable Just Because Few People See Them

Functional minimization does not mean turning off essential protective or observability layers.

| Component | Appropriate handling |
|---|---|
| Audit / admin events | Keep needed observability; limit sensitive data and retention |
| Brute-force protection and abuse controls | Tune to model/risk rather than disabling to silence alerts |
| Health / readiness | Protect access paths; use for orchestration and recovery properly |
| Metrics | Restrict access sources and published data |
| MFA / re-authentication | Keep per privilege requirements and sensitive actions |
| TLS, issuer, audience validation | Fix failure root causes rather than disabling checks |
| CSP, CSRF, and flow bindings | Do not remove just to make broken themes or integrations work |

An endpoint needed for monitoring may not belong on the public Internet, but that is an access-path restriction problem. Disabling it entirely strips operational signals without fixing the architecture.

## 10. Disabling New Issuance vs. Handling Existing Assets

Every change must answer two separate questions:

1. After the change, can tokens, sessions, accounts, or credentials still be created via that path?
2. What effect do assets created before the change still have?

Example:

| Change | New issuance | Existing assets to evaluate |
|---|---|---|
| Disable a grant | No longer accepts grant per config | Already-issued access tokens, refresh tokens, and sessions |
| Disable federated provider | Stops new logins via provider per new state | Existing sessions, already-imported/linked accounts |
| Remove offline access | Restricts new offline access grants | Existing offline sessions and tokens |
| Disable service account/client | Blocks activity per supported behavior | Tokens still accepted locally by APIs |
| Revoke permissions | New tokens reflect updated permissions | Old tokens still carrying old claims/roles unless recipients add checks |

An API validating JWTs strictly locally may not realize an admin change just occurred in Keycloak. Never report "all access blocked" solely because a config toggle was switched off.

During incidents, you may need to address sessions, credentials, trust, or API policies concurrently. Scope depends on the actual risk type.

## 11. Controlled Change Workflow

### Step 1: Lock Scope and Owner

Specify the exact capability to disable, affected realms/clients, and rationale. Avoid vague requests like "disable whatever is insecure" lacking evaluation criteria.

### Step 2: Verify Dependencies

Cross-check design docs, app configurations, jobs, and operational telemetry. Cover infrequent flows, failover, and account recovery appropriately.

### Step 3: Select Enforcement Layer

Use supported client/realm/feature settings. When adding proxy or network rules, document them as complementary layers and confirm no backend bypass paths exist.

### Step 4: Prepare Rollback Plan

Store needed configuration in appropriate change management without putting secrets in tickets or Git. Know clearly what can be re-enabled versus what was deleted/revoked and should not be casually restored.

If a capability was disabled due to compromised credentials or providers, rollback must not simply restore the exploited path.

### Step 5: Test Before Broad Rollout

Verify both disabled flows and flows that must stay active. For server feature or extension changes, test builds, startup, replicas, and recovery/failover within scope.

### Step 6: Deploy and Observe

Roll out across appropriate scope, monitor errors, and confirm effective configuration. Updating one replica while another retains old configuration causes erratic behavior.

### Step 7: Clean Up Credentials and Dependent Config

Once criteria are satisfied, revoke unneeded credentials, purge stale pipeline/secret references, and update inventories. Do not merely disable a capability while leaving full-privilege credentials scattered across vaults.

## 12. Test Matrix

| Category | Test | Expected result |
|---|---|---|
| Disabled grant | Syntactically valid request, valid client, disallowed grant | Rejected due to matching policy |
| Retained grant | Valid request following required flow | Succeeds with exact permissions |
| Web login | Login, MFA, required actions, callback | Unchanged outside intended scope |
| Machine-to-machine | Job fetches fresh token and calls API | Works for retained service accounts |
| Token cache | Force fresh token request | Do not merely observe cached old access tokens still working |
| Federation | Accounts with/without alternate login methods | Behaves per plan when provider is disabled |
| Offline access | Test both new issuance and old tokens/sessions | Meets chosen revocation objective |
| Admin | Console and valid admin automation | No accidental dependency removal |
| Cluster | Requests across replicas/regions | Same effective policy |
| Recovery | Standby config / backup re-applied | Does not re-enable removed capabilities |

Never use a wrong-password or malformed request to prove a grant was disabled. It may be rejected before reaching the policy check you intended to verify.

Likewise, a page no longer displaying a button does not prove the backend endpoint is disabled. Testing must observe server decisions and resource state.

## 13. Example: Trimming a Learning Realm

A realm has three integration groups:

- The learning portal uses authorization code.
- A grade-sync service uses client credentials.
- A legacy tool used password grant but has since been replaced.

Review findings:

| Component | Finding | Change |
|---|---|---|
| Learning portal client | Implicit and direct access grants enabled though app does not use them | Disable both; test required login/MFA/refresh/logout |
| Grade-sync client | Standard flow enabled despite using only service account | Disable standard flow; keep service account with narrowed roles |
| Legacy tool client | No active owner; secret still sits in old pipeline | Disable per plan, revoke/clean credentials, handle related tokens/sessions |
| Experimental social provider | Previously linked accounts exist | Verify alternate login methods and sessions before removal |
| Preview feature | Used only for one demo | Remove from config/artifact after build and startup tests |

After deployment, the team forced workloads to request fresh tokens. Observing only that APIs still returned success could mask a worker running on cached tokens while a needed flow was accidentally broken.

Baseline configs and restore procedures were updated too. Otherwise, rebuilding an environment from an old template could re-enable the very grants just removed.

## 14. Maintaining Minimal State Over Time

Required capabilities evolve alongside the product. Establish regular checkpoints:

- When creating clients: choose flows by purpose, never enable all.
- When granting permissions: specify needed roles/scopes and owners.
- When retiring apps: disable/remove clients, credentials, URLs, and dependencies per workflow.
- When upgrading Keycloak: review features, defaults, and related extensions.
- When restoring/failing over: re-apply disablements/revocations newer than the snapshot.
- During incidents: evaluate alternative paths attackers might use.

Policies can be checked for configuration drift, such as production clients unexpectedly enabling direct access grants or unowned service accounts. Checks must reflect documented intent per client group rather than blunt rules breaking valid functionality.

Never include secrets in config-diff tool outputs. Reviewers need status and permissions, not credential values, to decide whether a grant is necessary.

## 15. Completion Criteria

Disabling unused capabilities or flows is complete when:

- An inventory of need and ownership exists for all retained capabilities.
- Unneeded grants, clients, providers, and extensions have been handled at the right layer.
- Disabled flows are genuinely rejected by the server, not merely hidden in UI.
- Valid flows, infrequent jobs, and required admin paths remain operational.
- Pre-existing tokens, sessions, credentials, and permissions have been evaluated.
- Replicas, deployment templates, and recovery procedures preserve the same config intent.
- Auditing, monitoring, and essential protective layers remain intact.

The goal is a system with minimal unnecessary access paths and permissions, where every retained capability has a justification, is tested, and has an accountable lifecycle owner.