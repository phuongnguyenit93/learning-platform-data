# Client Secret Rotation with a Grace Period

A client secret is a credential for a confidential client to authenticate with Keycloak. When a secret changes, any component still using the old value can lose the ability to call endpoints requiring client authentication. In a system with multiple replicas, background jobs, and multiple deployment regions, rotating a secret is therefore a change requiring coordination between the identity server and all credential consumers.

A **grace period** (transition window) is a controlled phase during which the new secret already works while the old secret remains accepted under policy. The goal is to migrate all workloads to the new credential, then explicitly terminate acceptance of the old credential.

This lesson belongs to the **Keys and Secrets** chapter and applies to Keycloak confidential clients such as server-side web applications, service accounts, gateways, and background services. The content does not depend on a specific programming language or framework.

After this lesson, learners can:

- Distinguish client secrets from realm signing keys and already-issued tokens.
- Design a secret rotation process with a transition window and exit criteria.
- Coordinate Keycloak policy, secret managers, and workload rollouts.
- Recognize failures when jobs, replicas, or environments still use the old secret.
- Handle emergency secret rotation when a secret is compromised.

## 1. What Does a Client Secret Protect?

A client secret proves a client's identity at endpoints and authentication methods configured to use it. The secret is not a user password, not an access token, and not the realm signing private key.

For example, a service using `client_credentials` can send its client ID and secret to the token endpoint. After authenticating the client and checking relevant conditions, Keycloak issues an access token containing permissions configured for the client/service account.

```mermaid
sequenceDiagram
    participant APP as Background service
    participant SM as Secret manager
    participant KC as Keycloak
    participant API as Business API
    APP->>SM: Read authorized credential version
    SM-->>APP: Client secret
    APP->>KC: Token request + client authentication
    KC-->>APP: Access token
    APP->>API: Call API with access token
    Note over APP,KC: Rotation changes client authentication credential
    Note over APP,API: Access tokens have a separate lifecycle
```

For web applications using authorization code flow, the client secret typically participates in the step exchanging the authorization code for tokens. Users may still appear logged in at the browser while the application fails when it needs to perform a code exchange or token refresh requiring client authentication.

### What Does Not Happen Automatically When Rotating a Secret?

| Item | Impact to understand |
|---|---|
| Already-issued access tokens | Do not automatically lose validity just because the client secret changed; depends on token validation method, expiration, and revocation policy |
| Refresh tokens | Continued usability depends on the refresh token, session, client, and active client authentication method |
| User SSO session | Not synonymous with application secret; users may still hold an SSO session while application client auth fails |
| Realm signing keys / JWKS | Not changed alongside client secret unless a separate action is taken |
| Client ID, roles, scopes | Need not change just to update a secret, though associated permissions must still be reviewed during incidents |
| Credential copies in workloads | Do not automatically update to new values in Keycloak or secret managers |

Accordingly, failures to get new tokens may appear later than the time the secret changed. A service still holding cached access tokens can still call APIs, then hit `invalid_client` only when requesting the next token.

## 2. Two Modes of Secret Replacement

### 2.1. Replace and Terminate Old Secret Immediately

Keycloak accepts the new secret, while the old secret immediately stops working. This approach can suit clients with few consumers or situations requiring emergency blocking of the old credential.

The operational risk is that workloads not updated simultaneously can suffer disruption. When using this mode, coordinate plans, control timing, and explicitly accept service impact.

### 2.2. Replace with a Grace Period

In Keycloak versions and configurations supporting a corresponding client secret rotation policy, both a current secret and a previous secret can remain valid for a limited duration. This capability must be configured and verified; do not assume every action generating a new secret keeps the old one working.

In documentation and operational models, these can be called:

- **S0:** old secret currently used by workloads.
- **S1:** new secret generated to replace S0.
- **T0:** time when S1 begins to be accepted.
- **Tend:** time when S0 actually stops being accepted per configuration and revocation action.

In the window from T0 to Tend, both S0 and S1 can authenticate the same client if the transition mechanism has been enabled properly.

```mermaid
flowchart LR
    A[Only S0 used] --> B[Create S1 and confirm grace period]
    B --> C[Both S0 and S1 accepted]
    C --> D[Migrate all workloads to S1]
    D --> E[Invalidate or wait for S0 expiry per plan]
    E --> F[Only S1 accepted]
```

Keeping two secrets valid extends the supported migration window while leaving an authentication path open via S0. The transition window must be sufficient for safe rollout yet have a clear end time and an owner responsible for confirming it.

## 3. Keycloak Policy and Points to Verify

Keycloak provides client policies and policy executors related to secret rotation in supported versions. Specific options and procedures must be checked against the running version.

Before scheduling rotation, answer these questions in a test environment:

1. Which authentication method does the client use? `client_secret_basic`, `client_secret_post`, or another method?
2. Is the client actually within the rotation policy's scope? Do client selection conditions match accurately?
3. What action actually generates a new secret? Editing a policy or setting lifetimes does not automatically give workloads a new secret.
4. Is the old secret retained as a rotated/previous secret or invalidated immediately?
5. How do separate lifetimes for the current secret and rotated secret work?
6. How is the end of S0 acceptance calculated under actual configuration?
7. Is there an action to invalidate the rotated secret early, and has it been tested?
8. If rotating again before the previous cycle finishes, how many secret generations does the system retain?

Do not assume you can accumulate S0, S1, S2, and many generations simultaneously valid. A mechanism holding only the current secret and one previous secret can cause a subsequent rotation to invalidate a credential a workload is still using.

### Three Easily Confused Lifetimes

| Lifetime | What does it govern? | What does it not replace? |
|---|---|---|
| Current secret lifetime | Limits usage of the current credential under applied policy | Workload rollout duration |
| Previous secret lifetime | Limits acceptance of the old credential during transition | Revocation of already-issued access tokens |
| Access token lifecycle | How long a token may be accepted under relevant checks | Client secret lifetime |

Timestamps recorded in a secret manager may be purely internal metadata. They do not automatically change Keycloak's credential acceptance state. Similarly, switching a `current` label in the secret manager does not mean running processes have reloaded the value.

### When the Environment Does Not Support the Needed Grace Period

A coordinated credential replacement can be performed with a clear maintenance window. If considering using a second client to migrate, separately evaluate client identity, service account, audience, roles, scopes, redirect URIs, and permissions of both clients.

A second client is not a transparent clone of the old client. Switching clients can change `azp`, `client_id`, the service account's subject, and API-side policies. Do not create temporary clients just to simulate two secrets while ignoring those differences.

## 4. Designing the Grace Period from Real Workload Behavior

A "24-hour" milestone is meaningful only if all consumers can finish migrating within that time. Before picking a transition window, inventory:

- Application replicas, deployment regions, and host groups.
- Scheduled jobs, queue workers, and tasks running only end-of-day or weekends.
- Operational tooling and disaster recovery procedures.
- Standby environments that might be activated if primary systems fail.
- Partners or other teams sharing the client credential.
- Config files, environment variables, secret mounts, and credential reload mechanisms.

A process reading secrets at startup can hold S0 in memory even though the secret store already holds S1. Secrets mounted as files also do not guarantee applications re-read them or authentication libraries swap credentials automatically.

### Estimating Required Duration

A planning model can be used:

```text
W_planned >= T_distribution + T_rollout + T_verification + B_contingency
```

Where:

- `T_distribution`: time to deliver S1 to the right secret management systems and regions.
- `T_rollout`: time to update/reload/restart all necessary workloads.
- `T_verification`: time to force critical usage paths to perform client authentication with S1.
- `B_contingency`: approved buffer for resolving deployment errors.

This is a planning model, not a formula Keycloak automatically enforces. Use the verified system timestamp when S0 stops being accepted as the execution boundary.

For weekly jobs, there are two clear choices: run a controlled test of the job within a shorter window, or schedule a long enough transition window with accepted risk. Never leave old credentials alive indefinitely merely because an infrequent workload has not been observed.

## 5. Managing Secrets During Distribution

Separate the **secret value** from **non-secret configuration versions**. For instance, a workload can report it loaded version `credential-v42` without logging the client secret.

A deployment model:

```text
Keycloak:         S0 = previous, S1 = current
Secret manager:   credential-v41 = S0, credential-v42 = S1
Deployment:       target version = credential-v42
Workload health:  loaded credential-v42, obtained token successfully
```

This model is just management labeling. Labels must map accurately to generated values and the right client/realm, avoiding cases where a new label is applied while still deploying S0.

### Distribution Principles

- Store S1 in an appropriate secret manager, granting read access per workload and environment.
- Never put secrets into Git, images, public manifests, tickets, or screenshots.
- Restrict who can create, read, and invalidate secrets; audit these operations.
- Transfer credentials through controlled channels rather than pasting into chat.
- Track stale copies in pipelines, fallback configurations, and recovery procedures.

If secrets are passed via environment variables, understand readability by administrators, crash dumps, and diagnostic tools. Avoid printing the full environment when gathering information on rotation errors.

### Backups and Deployment Rollbacks

An application rollback may bring back a reference to S0. If rolled back after Tend, the old application version loses client authentication capability.

A better design lets application versions and credential versions be selected independently when appropriate. At minimum, rollback procedures must confirm they continue using S1 rather than restoring an entire configuration containing S0.

## 6. Rotation Procedure with a Grace Period

### Step 1: Prepare Inventory and Success Criteria

Specify realm, client ID, client authentication method, owner, affected workloads, and expected timeframe.

Example inventory:

| Component | How secret is read | Update method | Required evidence |
|---|---|---|---|
| Web backend, 6 replicas | Read at startup | Rolling restart | All replicas load new version; code exchange for token succeeds |
| Worker, 3 replicas | Read from secret agent | Tested reload mechanism | New token request with S1 succeeds |
| Nightly batch job | Read at job startup | Update secret reference | Controlled test run with S1 |
| Standby cluster | Deployment config | Sync and test | No S0 reference remains in active config |

Success criteria must include confirming S0 is rejected post-cutover. "No users have complained" is insufficient evidence.

### Step 2: Confirm Transition Mechanism Before Creating the Secret

In a test environment, confirm the same client type and policy can:

1. Authenticate with S0 before rotation.
2. Generate S1 using the chosen operation.
3. Authenticate with S1 after rotation.
4. Continue authenticating with S0 during the configured transition window.
5. Reject S0 once the previous secret expires or is proactively invalidated.

If step 4 fails, do not deploy assuming a grace period exists. Fix the plan before executing in production.

### Step 3: Generate S1 and Record Timestamps

Generate the new secret via Keycloak's supported mechanism and verified policy. Record when S1 begins acceptance, when S0 is expected to stop being accepted, and the operator.

Do not print S0/S1 values into automation logs. If an admin API returns the secret in a response, handle that response as sensitive data with appropriate access controls and retention.

### Step 4: Distribute S1 and Deploy in Batches

Put S1 into the secret manager, then roll out batches of workloads. Start with a representative group to catch wrong client, wrong realm, wrong auth method, or secret-read errors.

Once the first group succeeds, continue with remaining replicas, regions, jobs, and standby clusters. If a restart is required to reload secrets, perform it rather than only editing the secret store.

Do not implement a mechanism that tries S1 and silently falls back to S0 indefinitely. Such fallback can mask broken S1 deployment and cause the system to fail only when S0 expires. If temporary fallback exists, it must have clear observability, removal conditions, and an expiration deadline.

### Step 5: Force Verification of New Token Acquisition Paths

Observing business APIs return `200` does not prove S1 works, because applications may be using cached access tokens.

Verify with an operation genuinely requiring fresh client authentication matching the client's flow:

- For `client_credentials`, execute a new token request using S1 from a representative workload.
- For web apps, test authorization code exchange on a fresh login session.
- For refresh flows, test token refresh with the new credential per client configuration.
- For other endpoints requiring client authentication, test that exact path if in scope.

Do not alter production grants or add extra permissions solely to create a convenient test. Choose tests aligned with actual configuration.

### Step 6: Terminate S0

Once all components have evidence of migrating to S1, invalidate the previous secret via supported mechanisms or let it expire at the verified milestone, depending on the plan.

After this point, check:

- S1 still authenticates successfully.
- S0 is rejected at the token endpoint and related client authentication paths.
- All nodes/regions serving requests behave consistently.
- Infrequent workloads have been verified or blocked from using S0.

Then remove S0 copies from places where retention is no longer required by policy. Deleting a secret version in the secret manager does not automatically invalidate a value still accepted by Keycloak; those two actions serve different purposes.

### Step 7: Monitor Over an Appropriate Operational Cycle

Continue monitoring client authentication errors, code-exchange errors, refresh errors, and job failures. The monitoring window should cover important inventoried behaviors rather than just a few minutes of interactive traffic.

If a workload still uses S0 after closure, migrate it to S1 and find why it was missed. Never extend or restore an old secret while bypassing risk assessment and incident status.

## 7. Testing Without Exposing Credentials

The example below is pseudocode using abstract functions to avoid passing secrets on command lines or printing token-bearing responses:

```text
s1 = secret_manager.read(client_secret_version_new)

result_new = token_endpoint.authenticate(
    issuer = expected_issuer,
    client_id = expected_client_id,
    client_secret = s1,
    flow = configured_client_flow
)

assert result_new.is_success
record("new_credential_authentication", "PASS", workload_id)

# Run old credential test only within authorized scope.
# After transition ends, result must be client authentication failure.
s0 = restricted_incident_store.read(previous_secret_reference)
result_old = token_endpoint.authenticate(
    issuer = expected_issuer,
    client_id = expected_client_id,
    client_secret = s0,
    flow = configured_client_flow
)

assert result_old.is_client_authentication_failure
record("previous_credential_rejected", "PASS", verifier_endpoint)

# Never log s0, s1, Authorization headers, access tokens, or refresh tokens.
```

Distinguish "credential rejected" from "request failed for another reason". A request with the wrong grant, wrong redirect URI, or connection error does not prove S0 lost validity. Tests must use valid syntax, right endpoint, and right flow for results to be meaningful.

When testing lifecycle rotation, the following result table can be recorded:

| Phase | S0 | S1 | What to prove |
|---|---|---|---|
| Before creating S1 | Succeeds | Does not exist | Baseline for right client and flow |
| During transition | Succeeds | Succeeds | Dual-credential acceptance works |
| Post-closure | Auth failure | Succeeds | Old credential removed; service stays healthy |

Depending on policy, the transition window may close early. Expected results must then track the actual selected state rather than continuing to expect S0 to work.

## 8. Observability and Troubleshooting

Monitor both the Keycloak side and workload side:

- Successful/failed token requests by client and environment.
- Client authentication errors, refresh errors, and authorization code exchange errors.
- Which configuration version each replica/job is running.
- Timestamp of last successful authentication with the new credential per group.
- Admin activities creating/invalidating secrets and changing client policies.

Do not assume Keycloak logs always explicitly state whether a request used the current secret or previous secret. Observability depends on version, event type, and configuration. Combine workload version metadata with active tests; never add secrets to logs to tell them apart.

| Symptom | Possible cause | How to isolate |
|---|---|---|
| Some replicas get `invalid_client` | Have not loaded S1, wrong secret reference, or incomplete rollout | Check non-sensitive credential version and restart/reload time |
| All replicas fail right after creating S1 | S0 invalidated immediately or S1 misdistributed | Verify transition policy and run controlled test with S1 |
| API keeps working then fails after minutes | Old cached access tokens expired | Check fresh token acquisition requests, not just API requests |
| Web fails only on new logins | Callback code-exchange path uses old credential | Check backend configuration handling callbacks |
| Nightly job fails while web works | Job uses copy of S0 or different secret environment | Reconcile inventory and job secret references |
| S0 still authenticates past expected Tend | Wrong policy, wrong client/realm, not invalidated, or miscalculated time | Read live state and check relevant nodes/endpoints |
| S1 succeeds in staging but fails in prod | Different client policy, auth method, or secret content | Diff relevant configs without printing secret values |

`invalid_client` errors must be interpreted in context of server responses and logs. Do not deduce every token endpoint failure stems from a wrong secret.

## 9. Rollback During and After the Grace Period

Rollback is not merely reverting application code. It must preserve a combination of application, configuration, and credentials accepted by Keycloak.

### During the Grace Period, Old Secret Not Considered Compromised

If the new application release has bugs, you can roll back application code while retaining S1 in configuration, provided the old app version supports the same authentication method. If temporarily reverting to S0 is needed, confirm S0 remains valid and Tend still allows completing rollout again.

Do not reflexively generate S2 when S1 has not yet been distributed properly. A subsequent rotation can alter which secret is kept as previous and cause S0 to stop working earlier than expected.

### After S0 Has Been Invalidated

The preferred remediation is fixing credential references, reloading/restarting workloads, or correcting configuration to use S1. Never assume the old secret can be restored or that clicking "generate" returns the old value.

If a subsequent credential is needed, treat it as a new rotation cycle with its own plan. Before generating S2, assess impact on workloads still using S1 and on previous-secret retention mechanics.

### When S0 Is Compromised

Never use S0 as a rollback path to restore service. Choose redeploying the application with a safe credential, shifting traffic, temporary feature degradation, or another evaluated recovery plan.

Operations must separate application release bugs from credential management errors. A business bug in a new release is never a reason to re-trust a compromised secret.

## 10. Routine Rotation and Emergency Rotation Have Different Priorities

| Aspect | Routine rotation | Compromised or suspected abused secret |
|---|---|---|
| Immediate goal | Reduce credential age, maintain continuity | Block client impersonation as soon as possible |
| Transition window | Sized to measured rollout duration with clear limits | Shorten or eliminate if risk requires |
| Accepting S0 | Temporary per plan | Every minute S0 remains accepted keeps the exploit path open |
| Permission check | Periodic review | Immediately audit grants/permissions that could be abused |
| Issued tokens | Follow normal policy | Must assess tokens, sessions, and resulting actions |
| Investigation | Change audit | Add access scope, request origins, and business impact |

When S0 is compromised, merely changing the secret does not guarantee ending all access. An attacker may have obtained valid access tokens, refresh tokens in eligible flows, or created business changes and other credentials.

At minimum, evaluate:

- Grants and service account permissions the client can use.
- Related tokens and sessions that may require revocation within system capabilities.
- Whether locally validating access-token APIs recognize revocations.
- Privileged actions, data access, or config changes within the exposure window.
- Whether the leak vector could still expose S1 after it is created.

If the root cause was a compromised pipeline or secret store, pushing S1 through the same unrecovered distribution path can expose the new secret too.

## 11. Implementation Example with Concrete Timestamps

A learning platform has client `grade-sync` using a service account to sync grades. The client is used by four workers and an aggregation job running at 23:00.

Routine rotation plan:

| Time | Activity | Evidence |
|---|---|---|
| 09:00 | Generate S1; confirm S0 remains accepted in transition | Both client auth checks succeed |
| 09:10 | Store S1 as new version in secret manager | Audit shows version saved and right read permissions |
| 09:20 | Update one representative worker | New token request using S1 succeeds |
| 09:40 | Complete all four workers | All workers report new credential version and succeed obtaining new tokens |
| 10:00 | Run controlled test of aggregation job | Job loads S1 and authenticates |
| 10:30 | Invalidate S0 once criteria are met | S0 fails auth; S1 continues succeeding |
| Afterward | Monitor across normal run schedule | No auth errors from missed S0 copies |

The key decision is proactively testing the job rather than leaving S0 until night solely because the job had not run yet. If the job cannot be safely tested, reschedule timing and windows per operational needs while documenting the risk of retaining S0 longer.

In another scenario, if S0 appears in a public repository at 09:00, the schedule above must not be followed mechanically. Responders must prioritize blocking S0 and the leak source, coordinating fast rollout, accepting necessary disruption, and assessing tokens/actions the attacker may have performed.

## 12. Common Design Mistakes

### Assuming Setting Expiration Automates System-Wide Rotation

Expiration only acts per configured mechanisms. Applications do not automatically learn S1 without a process to create, distribute, and update credentials.

### Keeping the Old Secret Indefinitely for Rollback Safety

This turns the transition window into a permanent state. The system must continue protecting both credentials, while misconfigured workloads may never be discovered.

### Testing Only User Logins or APIs with Cached Tokens

Those operations may not traverse fresh client authentication. Test at the exact point where the secret is used.

### Rotating Repeatedly When Suspecting the Previous Run Failed

Another secret generation can alter which credential is kept as previous. Read state and diagnose failures before creating another secret generation.

### Sharing One Client Credential Across Too Many Services

More parties require coordination, and permissions and incident scopes become hard to isolate. Define client identities along appropriate boundaries so each credential has a clear owner and permission set.

### Deleting S0 in the Secret Manager and Calling It Revoked

Workloads may already hold S0 in memory, while Keycloak still accepts it. Ending old credential usage must happen at the authenticating server, followed by cleaning up distributed copies.

## 13. Completion Criteria for a Rotation Cycle

A rotation cycle with a grace period is complete only when:

- S1 is created via a verified mechanism and stored/distributed securely.
- All in-scope workloads, including jobs and standby clusters, have migrated to S1.
- There is proof of successful fresh client authentication, not merely API calls using old tokens.
- S0 is no longer accepted and an accurate test confirmed rejection.
- Rollback procedures do not inadvertently restore S0 configuration.
- Unneeded copies of S0 have been removed per policy.
- Monitoring and auditing are sufficient to catch missed components.

Grace periods are useful because they allow orderly rollout. The security value of rotation is realized only when old secret usage truly ends and every consumer has moved to the new credential.
