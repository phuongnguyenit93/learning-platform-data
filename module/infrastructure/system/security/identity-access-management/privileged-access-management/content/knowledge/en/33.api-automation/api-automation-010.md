# Rotate integration credential

## Lesson objectives

A PAM integration can run reliably for months on an API key, client secret, or certificate configured at deployment time. That stability hides a risk: the longer a credential lives, the more chances it has to appear in config backups, test environments, logs, or operator machines.

**Rotating an integration credential** means replacing the credential one system uses to authenticate to another, verifying consumers have switched to the new credential, and then disabling the old credential. For PAM integrations, this must simultaneously protect privileged access and keep grant issuance, revocation, and audit evidence flows intact.

After this lesson, you will be able to:

- Distinguish credential rotation from changing identities, permissions, and session tokens.
- Inventory consumers using a PAM integration's credential.
- Design a workflow where two credentials remain valid during a controlled overlap period.
- Handle systems supporting only one credential, caches, infrequent jobs, and partial updates.
- Select tests capable of catching authentication errors, authorization flaws, and broken audit flows.
- Revoke old credentials, store audit evidence, and respond when credentials are exposed.

Content belongs to the **API and automation** chapter of the privileged access management module. Examples focus on service accounts and workloads performing PAM tasks: requesting JIT privileges, calling vault APIs, reading session status, and emitting audit events.

## 1. Which credential is being rotated?

Suppose a CI/CD workflow sends a temporary privilege request to PAM:

```text
CI/CD workload
    |
    | Authenticates using integration identity's credential
    v
PAM API
    |
    | Evaluates policy, approval, and lifetime
    v
Temporary privileges on target system
```

At least three distinct objects exist in this flow:

| Object | Role | Example |
|---|---|---|
| Integration identity | Identity on whose behalf API calls are made | Service principal of the deployment workflow |
| Integration credential | Proof used to authenticate that identity | Client secret or client private key |
| Privileged access managed by PAM | Privileges the workflow requests or uses after approval | Deploy privileges on a host group for 15 minutes |

Rotating the integration identity's client secret does not automatically rotate administrative passwords on target servers. Nor does it inherently revoke already-issued JIT privileges. Each type needs its own lifecycle policy and revocation mechanism.

### 1.1 Common forms

| Credential form | Points to check when rotating |
|---|---|
| API key | Can multiple keys coexist on one identity? Do keys carry separate scopes? |
| Client secret | Is there an overlap phase with two valid secrets? When do consumers fetch new access tokens? |
| Client certificate | Which certificate or CA does the server trust? Where is the new private key generated and protected? |
| Private key signing client assertions | Which verifiers publish and cache the new public key? |
| Refresh token | Does the provider rotate tokens upon use? Do consumers save replacement tokens atomically? |
| Legacy integration account password | Will password change break uninventoried services or scheduled tasks? |

Rotation should generate fresh authentication material through system-supported mechanisms. Renaming a secret, changing a vault path while keeping the same value, or merely restarting an app is not rotating a credential.

Do not store human account passwords in automation to avoid managing integration identities. A dedicated integration identity enables clear ownership, scope limits, and revocation without disrupting personal accounts.

### 1.2 Tokens remain alive after credentials are revoked

In token-issuance models, client secrets are usually used when obtaining access tokens. Resource APIs may keep accepting already-issued access tokens until expiration or until revocation mechanisms take effect.

Therefore check separately:

1. Can the old credential still obtain new tokens?
2. Can previously issued tokens still be used?
3. Are open sessions and already-granted PAM privileges affected?
4. Which actions require active revocation beyond rotating the secret?

Never conclude all access has ended solely from a successful "disable secret" step.

## 2. Safety goals and process invariants

Successful rotation must achieve both operational and security outcomes.

**Operational outcome:** all in-scope consumers continue performing required functions; no revocation requests are lost, auditing does not silently stop, and no retry storm occurs.

**Security outcome:** the new credential holds only required privileges and sits in the proper location; the old credential is unusable; evidence proves transition steps completed.

Invariants to verify throughout:

| Invariant | Practical meaning |
|---|---|
| Identity has clear owner | Accountable person handles errors and approves lifecycle |
| Scope does not grow unexpectedly | Rotation never becomes an excuse to add admin rights |
| Secrets never appear in logs | Track credential IDs and versions, not secret values |
| Each consumer has confirmation | Do not rely solely on a high-level summary dashboard |
| Rollback capability is time-bounded | Never keep old credentials indefinitely "just in case" |
| Revocation has its own test | "Config updated" differs from "old credential blocked" |
| Audit preserves identity linkage | Calls remain traceable before and after rotation |

A new credential can also be wrong: assigned to the wrong environment, granted overly broad scope, or distributed to out-of-scope systems. Thus "new key works" is only part of completion criteria.

## 3. Inventory before rotating

The hard part is often unknown consumers. One API key might serve a primary service, background workers, cronjobs, rollback pipelines, and recovery tools.

Before changing credentials, build a minimal map:

| Attribute | Illustrative example |
|---|---|
| Integration identity | `svc-deploy-pam-prod` |
| Business and technical owner | Deployment platform team |
| Credential issuer | Identity provider or PAM |
| Credential/token verifier | Token endpoint and PAM API |
| Consumers | Deployment gateway, background worker, scheduled reconciler |
| Environment | production |
| PAM functions | JIT requests, status queries, grant revocation |
| Secret reference | Vault path and version reference |
| Credential ID | Non-secret identifier |
| Loading method | At startup, per request, or TTL cache |
| Usage cadence | Continuous, hourly, month-end, recovery-only |
| Session termination behavior | Token expiry, session timeout, separate revocation |
| Rollback window | How long old credential stays valid; who may use it |
| Evidence channels | Audits from issuer, vault, PAM, and consumers |

Never place secret values into inventory tables, tickets, or runbooks.

### 3.1 Consumers are not just running processes

A new deployment may use the new credential while the following still point to the old one:

- Unrestarted replicas.
- Scheduled jobs that have not run yet.
- Images or deployment manifests for rollback versions.
- Temporary runners holding copied environment variables.
- Standby DR services powered off in a backup region.
- Incident tools run only a few times a year.
- Agents that read secrets once and cache them in memory.
- Sidecars or proxies separate from the main application.

For infrequent tasks, waiting "no errors seen for an hour" gives no reliable evidence. Run controlled verification tests, verify references, or record a formal decision retiring that consumer from inventory.

### 3.2 Avoiding circular dependencies

Consider a rotation controller that reads credentials from a vault, while the sole credential used to access that vault is itself being rotated by the controller.

If the controller loses read access mid-way, it cannot fetch the new credential to recover itself.

Designs need a tested, separately controlled administrative access path. The controller might use a workload identity independent of the rotated credential. Emergency recovery mechanisms must be protected, restricted, and audited—never a secret copied onto a personal laptop.

## 4. Choose mechanism before choosing schedule

Prefer mechanisms reducing long-lived secrets where platforms support them: workload identities, federation, or automatically cycled short-lived certificates/tokens. These still require managing trust, signing keys, policies, and revocation; they do not eliminate rotation entirely.

Where static credentials remain necessary, pick strategies matching issuer and consumer capabilities.

| System capability | Suitable strategy | Must verify |
|---|---|---|
| Two credentials valid on one identity | Create new, migrate consumers, revoke old | Both credentials share equivalent scope and are distinguishable in audits |
| Only one credential valid at a time | Coordinate cutover timing and consumer updates | Expected outage window; fail-closed and recovery behavior |
| Two identities usable | Gradually shift to replacement identity if allowed | Policies, ownership, approvals, and audits stay aligned |
| Dynamically issued short-lived credentials | Auto-reissue and test renewal paths | Renewal is bounded; issuance errors never fall back to static secrets |
| Client certificates | Distribute trust and keys in compatible order | Mutual auth, trust caches, and cert expiration |

Never assume every PAM API or identity provider supports the same model. Runbooks must state the actual capabilities of the deployed system.

## 5. Workflow with two concurrent valid credentials

Suppose an integration identity currently uses credential `C1`. The system allows adding `C2` during transition.

```mermaid
flowchart TD
    A[Inventory and scope approval] --> B[Create C2 with expected scope]
    B --> C[Store C2 in vault under new version]
    C --> D[Test auth and authorization using C2]
    D --> E[Migrate a canary group of consumers]
    E --> F[Migrate all consumers and confirm]
    F --> G[Revoke C1]
    G --> H[Test that C1 is denied]
    H --> I[Close rotation and store evidence]
```

### 5.1 Preparation

Confirm inventory, owner, current credential expiration, rotation execution permissions, and escalation channels on failure.

Capture baseline metadata: identity ID, credential ID, scope, audience, environment, secret reference, and consumer list. Never copy secret values into evidence.

Predefine:

- Criteria to advance to the next step.
- Error threshold requiring rollout halt.
- Deadline to revoke the old credential.
- Action if an infrequent consumer remains unverified.
- Point of no return after which reverting to old credential is disallowed.
- Handling for tokens or sessions outliving revocation.

Execute well before old credentials approach expiration with no recovery margin.

### 5.2 Creating and storing the new credential

Create `C2` for the exact identity, environment, and required privileges. Set expiration per organizational policy.

Write the new credential directly into the secret vault via a protected channel. Minimize terminal display, avoid secret command-line arguments prone to logging, and keep it out of CI outputs.

If the system displays secrets once and saving fails, treat the created credential as an uncontrolled un-distributed object. Revoke or recover it per runbook; never spam creating credentials repeatedly while forgetting earlier ones.

Record mapping:

```text
rotation_id: rot-demo-042
identity_id: svc-deploy-pam-prod
old_credential_id: cred-A
new_credential_id: cred-B
vault_version: version-B
phase: STAGED
```

This is illustrative metadata only. No field holds secret values.

### 5.3 Testing the new credential before broad distribution

Verify at least three layers:

1. **Authentication:** new credential authenticates at the right endpoint, issuer, and audience.
2. **Permitted privileges:** an allowed PAM operation succeeds on a test target.
3. **Prohibited privileges:** an out-of-scope operation is denied without unintended side effects.

For JIT flows, obtaining a token alone is insufficient. Test requesting grants, reading status, revoking grants, and observing audits. Use isolated test resources, short lifetimes, and post-test cleanup.

Never "bump to admin privileges and retry" to work around permission errors on a new credential.

### 5.4 Canary and rollout

Switch a small, representative consumer set: e.g., one replica or an authorized production test workflow.

Monitor auth failures, authorization denials, latency, retry queues, and audit streams. If criteria pass, switch remaining consumers.

Distinguish two operations:

- Updating the vault reference to the new version.
- Forcing consumers to actually reload the credential.

An alias named `current` pointing to the new version does not prove running processes dropped cached values. Know reload mechanisms and confirm per consumer.

### 5.5 Observing the transition phase

Monitor old credential usage if the platform distinguishes credential IDs. If audits show only identity, combine inventory, rollout confirmations, and fresh authentication tests; never claim proof consumers dropped the old credential using a signal the system lacks.

Lock the overlap window upfront based on:

- Time to update and reload all consumers.
- Config propagation latency.
- Execution cadence of background tasks.
- Related token and session lifetimes.
- Time needed to detect regressions.
- Severity of keeping the old credential valid.

This window must have a hard deadline. When a consumer cannot be verified, make an explicit decision instead of endlessly extending overlap.

### 5.6 Revoking the old credential

Once criteria are met, disable `C1` at the issuer or actual verifier. Deleting a copy from an application does not disable the credential server-side.

Perform a controlled negative test: old credential cannot perform fresh authentication or obtain new tokens. Results must state exact endpoint and tested action.

Continue checking old tokens, active sessions, or already-granted PAM privileges per real model. Without immediate revocation, record maximum expiration timestamp and compensating restrictions for the remaining window.

Finally, clean up obsolete references, update inventory, and dispose of old secret versions per retention policy. Never keep active secrets in deployment history as a default rollback plan.

## 6. When systems support only one credential

In this model, changing credentials server-side immediately breaks any consumer using the old value. Do not promise zero downtime if the protocol and platform cannot support compatible transitions.

Runbooks must specify a coordinated window:

1. Rehearse configuration update paths using appropriate test environments or resources.
2. Pause tasks that might emit unprocessable requests during the swap window.
3. Define handling for in-flight tasks and queues.
4. Change the credential on the issuing side via supported mechanisms.
5. Store the new version and update consumers in tested order.
6. Re-verify critical functions.
7. Resume workflows and monitor backlog queues.

If considering a replacement identity for gradual migration, verify equivalent policy, approval, ownership, and audit bindings. Nearly identical names do not guarantee identical permissions or constraints.

If workflows need to revoke PAM privileges while new issuances are paused, keep or prepare a protected revocation path. Never design a maintenance window where privilege expiry or revocation depends wholly on stopped consumers.

## 7. Safe rotation in automation

A controller should manage rotation as resumable state after failures, not a brittle script succeeding only without incidents.

### 7.1 Suggested state machine

```text
PREPARED
   -> NEW_CREATED
   -> NEW_STORED
   -> NEW_VALIDATED
   -> ROLLOUT_IN_PROGRESS
   -> CONSUMERS_CONFIRMED
   -> OLD_REVOKED
   -> CLOSED
```

Each step checks current state before causing side effects. If the controller crashes after `NEW_CREATED`, the next run must locate that rotation's credential rather than unconditionally creating another one.

Unknown outcomes on credential-creation requests require reconciliation. Retry creation only when API idempotency or status queries guarantee no uncontrolled duplicates arise.

### 7.2 Pseudocode

The snippet illustrates logic, not a specific product's API:

```text
rotate(integration, rotation_id):
    acquire_exclusive_lock(integration.identity_id)
    try:
        state = load_rotation_state(rotation_id)
        assert_inventory_is_complete(integration)
        assert_no_unresolved_rotation(integration.identity_id, rotation_id)

        if state.phase == PREPARED:
            new_id = create_or_reconcile_credential(
                rotation_id = rotation_id,
                identity = integration.identity_id,
                expected_scopes = integration.allowed_scopes
            )
            save_metadata(rotation_id, new_id, phase = NEW_CREATED)

        if state_not_at_least(NEW_STORED):
            store_new_secret_using_protected_channel()
            save_metadata(rotation_id, vault_version, phase = NEW_STORED)

        validate_fresh_authentication_with_new_credential()
        validate_allowed_and_denied_operations()

        rollout_to_canary()
        require_canary_acceptance()
        rollout_to_remaining_consumers()
        require_each_consumer_confirmation()

        revoke_old_credential()
        verify_old_credential_cannot_authenticate()
        evaluate_existing_tokens_sessions_and_grants()
        close_rotation_with_evidence()
    finally:
        release_exclusive_lock(integration.identity_id)
```

In real implementations, reload state after updates or manage consistently inside suitable transactions. Distributed locks need ownership-loss detection; a process holding an expired lease must not keep altering credentials.

### 7.3 Idempotency and retry bounds

Operations like "update consumer to version B" are generally repeatable if target checks confirm state. Operations like "create new secret" or "reset password" can mutate differently on each call.

Design retries by failure type:

| Error type | Action |
|---|---|
| Connection lost after side-effecting request | Query and reconcile outcome before retrying |
| Rate limit | Honor API retry policy; throttle with finite bounds |
| New credential rejected | Halt rollout, verify identity, scope, environment, and validity window |
| Consumer fails to confirm reload | Keep incomplete state; address specific consumer |
| Old revocation fails | Alert and continue treating as open risk |
| Mandatory audit fails to write | Do not mark rotation closed; apply flow's failure policy |

Avoid infinite retries. A failing rotation must never generate unbounded credentials, lock accounts, or overload PAM.

## 8. Caches, aliases, and rollback

### 8.1 Three commonly confused cache layers

```text
Vault secret version
        |
        v
Credential cache inside consumer
        |
        v
Access token or session cache
```

Switching vault versions touches only the top layer. Consumers may keep the old secret; even after reading the new secret, they may keep using old access tokens until expiration.

Post-rollout tests should force a fresh authentication through the new path while checking existing tokens/sessions. Never flush all production caches blindly just for a quick check.

### 8.2 Aliases do not guarantee atomic rollout

Aliases like `current` simplify reference management, yet flipping an alias does not switch all consumers simultaneously.

For strictly traceable rollouts, pin versions per wave, record which consumer runs which version, then update standard configs afterward. Alias vs. version-pinning strategies must match the platform's reload and rollback capabilities.

### 8.3 Rollback boundaries

Before revoking the old credential, rollback can switch consumers back to the prior version, provided that credential remains permitted and uncompromised.

Once the old credential is revoked, do not assume it can be restored. Recovery usually means issuing the next credential and moving consumers forward to valid state.

If rotation stemmed from suspected compromise, reverting to the old credential can reopen an attacker's access path. Prioritize isolation, fresh issuance, and controlled recovery.

Application rollbacks also need testing: older releases must not pull back an obsolete, removed secret reference.

## 9. Verification criteria and evidence

### 9.1 Minimum test matrix

| Test | Expected result | Safe evidence |
|---|---|---|
| Fresh auth with new credential | Succeeds under right identity | credential ID, correlation ID, timestamp |
| Call in-scope operation | Succeeds on test resource | action, resource ID, outcome |
| Call out-of-scope operation | Denied, no changes made | policy decision and event code |
| Consumer loads new version | Per-consumer confirmation | deployment ID, secret version, reload time |
| Revoke test JIT privilege | Grant loses effect per designed mechanism | grant ID, state, and matching check |
| Audit flow post-rollout | Events reach store and link to identity | event ID, destination, timestamp |
| Old credential post-revoke | Cannot perform fresh authentication | negative test result at exact endpoint |
| Old tokens/sessions | Handled per defined policy | expiry, revocation, or session state |
| Infrequent jobs and DR | Proactive verification or disposition decision | test run ID or reference check outcome |

A successful response can stem from caching or incomplete asynchronous tasks. For async tasks, track until relevant terminal states and verify desired effects.

### 9.2 Rotation record

A useful record might contain:

```yaml
rotationId: rot-demo-042
identityId: svc-deploy-pam-prod
reason: scheduled
oldCredentialId: cred-A
newCredentialId: cred-B
newSecretVersion: version-B
scopeCheck: passed
consumerCoverage:
  expected: 3
  confirmed: 3
oldCredentialRevocation:
  serverSide: confirmed
  freshAuthenticationDenied: confirmed
existingTokenHandling: recorded-separately
auditVerification: passed
outcome: closed
```

The above uses mock lesson data. Real environments need timestamps, executing person or workload, approval/change references, and appropriate evidence links.

Never store client secrets, access tokens, refresh tokens, private keys, `Authorization` headers, or credential-bearing bodies in records.

## 10. Observability and alerting

Useful metrics include:

- Time from creating new credential to revoking old credential.
- Overdue rotations or rotations stuck in intermediate states.
- Consumers not yet confirming the new version.
- Authentication and authorization failures per integration.
- Old credential usage past the cutover deadline.
- Credentials nearing expiration with no scheduled valid rotation.
- Concurrent active credentials per identity.
- Audit event lag and missing events in PAM flows.
- Backlog in privilege issuance/revocation queues during rotation windows.

Not all platforms distinguish credential IDs per request. Where that signal is missing, document the limitation and use supplementary verification; never build metrics creating false certainty.

Avoid metric labels containing secrets. Also restrict cardinality and metadata visibility since integration identities, resource names, and environment structures can be sensitive.

Alerts need owners and concrete runbooks. "Rotation failed" missing integration, phase, and affected consumer usually prolongs recovery.

## 11. When a credential is compromised

Scheduled rotation prioritizes smooth transition. Compromise-driven rotation prioritizes cutting unauthorized access commensurate with incident severity.

A response sequence may include:

1. Identify affected credential and identity, privilege scope, and locations where it appeared.
2. Isolate exploited consumers or access paths if needed.
3. Revoke compromised credentials early per response plan, accepting controlled disruption when necessary.
4. Review tokens, sessions, grants, and other credentials the identity could access or created.
5. Issue fresh credentials over clean channels and update remediated consumers.
6. Inspect audits for unusual access, grants, policy edits, and secret reads.
7. Preserve evidence, purge exposure sources, and confirm operational recovery.

Never distribute fresh secrets into an already-compromised environment and declare the incident over. Fix exposure root causes like logging, overly broad vault read access, compromised runners, or config-leaking artifacts.

If secrets entered Git, logs, or artifacts, deleting visible traces does not replace revoking credentials at the issuer. Copies may exist outside your control.

## 12. Practical scenario

A system has three consumers sharing one integration identity:

- `deploy-gateway`: calls PAM upon deployment requests.
- `grant-reconciler`: reconciles and revokes grants every 20 minutes.
- `recovery-runner`: runs only during DR drills.

Credential `C1` expires in a few days. The platform allows two simultaneously valid credentials.

Operations creates `C2`, updates the vault alias, and sees the gateway working normally. They prepare to revoke `C1`.

### 12.1 What remains unproven?

The gateway might still be using previously issued access tokens. The reconciler might read secrets once at startup. The recovery runner has not executed and still holds old config.

Thus there is insufficient proof all three consumers can use `C2`.

### 12.2 How to proceed

1. Pin or verify the new version for gateway, force a controlled fresh token acquisition, test a request, and revoke a test grant.
2. Update reconciler, trigger reload via supported mechanism, and run a test reconciliation cycle.
3. Verify recovery runner's secret reference and run an isolated verification test.
4. Verify `C2`'s scope, including confirming out-of-scope operations are denied.
5. Confirm audit trails for all three flows.
6. Revoke `C1`, attempt fresh authentication with `C1`, and record the expected failure.
7. Address remaining tokens/sessions, inspect queues, and close the record.

### 12.3 Errors emerging after revocation

If the reconciler errors after `C1` is revoked, do not automatically re-enable the old credential. Determine why it did not switch: undeployed config, cache, missing read permission on the new version, or token endpoint errors.

Recover using valid credentials and fix the distribution path. Meanwhile, monitor expiring grants and use prepared revocation paths if needed.

The lesson from this scenario is verifying each function and consumer individually, especially consumers handling privilege revocation or system recovery.

## 13. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Creating new key without revoking old key | Expands number of active access paths | Make revocation a closing condition of rotation |
| Treating vault alias swap as completion | Consumers keep using stale caches | Confirm reloads and fresh authentication |
| Testing only token retrieval | Permission or revocation bugs go undetected | Test PAM functions and negative cases |
| Swapping secret and widening scope simultaneously | Hard to isolate bugs and risks over-privilege | Check scope separately; log intentional changes |
| Ignoring infrequent jobs | Outages surface days later | Inventory and proactively test |
| Infinite credential reset retries | Continuously desynchronizes consumers | State machines, reconciliation, bounded retries |
| Logging full requests during debugging | Exposes fresh credential right after rotation | Mask sensitive data and audit logging configs |
| Reusing old credentials after compromise | Reopens access for unauthorized actors | Recover with clean credentials |
| Deleting secret from vault without server revocation | Copied credentials stay active | Disable at issuer/verifier |
| Forgetting rollback and DR pipelines | Recovery pulls broken credentials | Verify configs along all recovery paths |

## 14. Operational checklist

Before starting:

- Correct integration identity, owner, environment, and scope.
- Consumer list includes scheduled tasks, DR, and rollbacks.
- Secret loading, caching, token, and session mechanisms are understood.
- Multi-credential capability, overlap duration, and rollback limits are defined.
- Protected recovery path exists without circular dependency on the rotated credential.

During transition:

- New credential stored via protected channel.
- Authentication, permitted operations, and prohibited operations all tested.
- Canary passes criteria before expanding rollout.
- Each consumer confirms new version or authentication path.
- Audits, errors, queues, and privilege revocation functions are monitored.

Before closing:

- Old credential disabled server-side.
- Fresh authentication test using old credential fails as denied.
- Remaining tokens, sessions, and grants evaluated and handled.
- Stale references and recovery configs updated.
- Record holds complete evidence without secret values.
- No intermediate states or unaddressed consumers remain.

## 15. Self-check questions

**1. The new secret was written to the vault. Why can't we mark rotation successful yet?**

Because consumers may not have reloaded, may still use old tokens, or a consumer may remain un-updated. Old credentials may also remain active server-side.

**2. Does a successful request with an old token after revoking a client secret necessarily prove revocation failed?**

No. Distinguish credentials used to fetch tokens from already-issued tokens. Test fresh authentication capability and mechanisms handling unexpired tokens.

**3. Can overlap be extended indefinitely to keep a fallback?**

No. That keeps the old credential alive as an access path. Overlap needs a hard deadline and disposition decisions for unmigrated consumers.

**4. When a credential-creation API returns a timeout, should we call it again immediately?**

Reconcile state or use supported idempotency mechanisms first. The previous request may have created the credential even though the client missed the response.

**5. Does revoking the old credential guarantee all previously granted JIT privileges are revoked?**

No. Integration credentials, tokens, sessions, and grants have separate lifecycles. Inspect and handle them per actual PAM mechanisms.

**6. What is the clearest sign the process is truly complete?**

Evidence shows every in-scope consumer uses the new authentication path with proper permissions, the old credential can no longer authenticate anew, existing tokens/sessions/grants are addressed, and audits remain intact.

Rotating an integration credential is a coordinated change across identity issuer, secret vault, consumers, and PAM. Automation's value lies in verifiable transition, resumability after failures, and ending by eliminating old access paths.
