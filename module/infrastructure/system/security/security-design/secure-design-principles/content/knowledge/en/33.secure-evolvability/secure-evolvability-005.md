# Secure Credential Migration

> **Chapter:** Secure evolvability  
> **Lesson:** Secure credential migration  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES — applying least privilege, fail-safe defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction when evolving architectures.

## 1. Why Is Credential Migration a High-Risk Security Change?

A **credential** is evidence used to authenticate an entity or prove the right to use an identity. Depending on the system, a credential can be a password, secret key, passkey, security key, MFA factor, client certificate, API key, refresh token, or workload-issued authentication material.

**Credential migration** is the process of transitioning from a current credential mechanism, format, provider, policy, or storage/verification method to a new one while preserving identity correctness, access permissions, and operational continuity.

Common examples include:

- Upgrading password storage from a legacy hash function to a purpose-built password hashing scheme with stronger parameters.
- Allowing password-based accounts to enroll passkeys and progressively raising login assurance.
- Moving from SMS OTP to authenticator apps, hardware security keys, or passkeys per policy.
- Replacing long-lived API keys with short-lived, narrowly scoped credentials for apps and services.
- Migrating authentication from a custom-built system to an external identity provider while keeping account links and authorization intact.
- Rotating expiring client certificates or signing keys without disrupting dependent components.

The difficulty lies in the **transition state**: for a time, old and new credentials may coexist. If the legacy path is weaker yet grants identical privileges, attackers will target the legacy path. If cut off abruptly without handling dormant accounts, legitimate users can get locked out.

**Goal:** change authentication mechanisms without losing identity bindings, widening privileges, leaking secrets, opening weak bypasses, or stranding unmigrated users.

## 2. Distinguish Credential Types Before Designing a Migration

| Type | What Must the Server Store? | What to Preserve During Transition |
|---|---|---|
| Password | Password verifier, typically algorithm, parameters, salt, and hash output | Cannot recover plaintext passwords from hashes; update verifier only upon valid proof |
| Passkey/WebAuthn | Public key, credential ID, account binding metadata, and policy | Private keys never leave the authenticator; verify RP ID, origin, challenge, and policy flags |
| TOTP | TOTP secret and protective metadata | Do not automatically copy secrets to new devices; changing factors requires appropriate proof |
| Recovery code | Secure derivative of recovery codes, used state | Single-use codes; never store plaintext in logs or resend automatically |
| API key | Derived/key identifier, permission scope, owner, expiration | No permissions beyond intended purpose; individually rotatable and revocable |
| Refresh token | Protected identifier/value, session chain, rotation policy | Limit replay; track which sessions must be invalidated |
| Client certificate / workload identity | CA trust relationship, public key, workload identity, expiration | Map accurately to workload, environment, and permission scope |
| Login session | Session state or token with claims and expiration | Rules for keeping/revoking sessions on credential change must be unambiguous |

**Credential**, **identity**, and **authorization** are three distinct concepts. Replacing a credential must never implicitly create a new account, merge two accounts incorrectly, or alter a user's permissions.

For example, account `user_id=1729` may hold an old password, a new passkey, and invoice read permissions. After migration, `user_id` remains `1729`; adding a passkey must never grant admin rights, and removing passwords requires an equivalent recovery path.

## 3. Establish Security Invariants and Success Criteria

Before picking a technical solution, document what **must not change** during migration:

1. **Stable identity binding:** every credential binds to the right existing entity; never match by display name or unverified email.
2. **Never turn secrets into readable data:** never export passwords, private keys, or live tokens into reports, queues, logs, analytics events, or CSVs.
3. **Every credential has an owner and purpose:** never use human login credentials for service-to-service calls, nor test-environment keys in production.
4. **No unauthorized assurance downgrade:** users with strong MFA must not silently drop back to SMS or single-factor passwords due to migration bugs.
5. **No privilege expansion:** new tokens/keys receive only the scopes and permissions genuinely needed; migration never invents roles.
6. **Legacy paths do not live forever:** coexistence windows must have expiration dates, retirement criteria, and accountable owners.
7. **Revocation genuinely takes effect:** once an old key is revoked, every verification path stops accepting it under a consistent policy.
8. **Failure recoverability:** legitimate stranded users have a recovery path, never an unaudited bypass.
9. **Verifiable evidence:** track version, timestamp, policy, and verification basis without retaining plaintext secrets.
10. **Fail-secure behavior:** failures in the migration system never result in accepting unverified credentials.

An architectural requirement might read:

> Once an account is marked as having retired its legacy verifier, **every authentication attempt using the legacy verifier must be rejected**, even if stale data persists in caches or read replicas.

Success criteria must be measurable: percentage of migrated entities, authentication volume still hitting legacy paths, false-lockout rates, verification errors, latency, support ticket volume, and anomalous activity levels.

## 4. Map Trust Boundaries and Threat Actors

A migration typically crosses multiple boundaries:

| Boundary | Risk | Recommended Controls |
|---|---|---|
| User → login page | Phishing pages, confusion, credential stuffing | Trusted origin UI, abuse prevention, server-side verification |
| Login page → auth service | Parameter tampering, forced weak algorithms | Input validation, server-controlled algorithm configs; ignore client-sent `algorithm` |
| Auth service → verifier store | Secret read/write exposure, race conditions on update | Least privilege, transport encryption, controlled access, conditional updates |
| Auth service → identity system | Account mis-linking, group/role mapping errors | Immutable internal IDs, reconciliation, approval for sensitive edits |
| Support agent → recovery flow | Social engineering, unauthorized MFA swaps | Identity verification, RBAC, independent approval/logging where needed |
| Issuer → token verifier | Wrong acceptance scope, trusting expired keys | Key versioning, audience, issuer, signatures, lifetimes, and cache rules |
| Old system → new system | Secrets leaked in export/import, stale data | Protected transfer channels, controlled single-run jobs, provenance and conflict checks |

### Minimum Threat Model

Actors may include legitimate users, attackers holding old passwords, holders of leaked refresh tokens, already logged-in devices, un-upgraded client apps, operators, or overly privileged service accounts.

Attack vectors to consider:

- Forcing the system back onto a weak algorithm via client-controlled fields or parameters.
- Exploiting an account marked `migrated` that still retains an active legacy login endpoint.
- Registering a passkey under someone else's identity due to faulty account ID mapping.
- Using old and new credentials concurrently to evade hijack detection.
- Reusing unrevoked old tokens because verification caches failed to update.
- Abusing a "temporary" recovery flow to skip MFA or seize elevated privileges.
- Discovering passwords/API keys accidentally written to migration logs or staging tables.
- Causing denial of service by mass-triggering upgrade flows that lock out legitimate users.

The threat model must specify **when** legacy paths remain accepted, **for which accounts**, **where**, and **who** may alter the policy.

## 5. Audit Current State and Build a Migration Profile

You cannot design a migration simply by swapping library configs. You must know which credential types exist, their lifespans, and which applications depend on them.

Inventory using these fields:

| Attribute | Questions to Answer |
|---|---|
| Credential types and versions | How many hash formats, MFA methods, tokens, and certificates currently exist? |
| Owner and identity | Which user, service, workload, or third party owns each credential? |
| Verification points | How many services verify credentials? Are there standalone proxies or gateways? |
| Storage | Do verifiers live in databases, vaults, HSMs, KMS, or apps? |
| Access scope | What permissions does the credential hold, and can scope be narrowed? |
| Lifespan | Are there expirations, revocation mechanisms, and rotation cycles? |
| Operational constraints | How can dormant accounts, offline devices, or legacy clients be updated? |
| Recovery | How do users or services replace credentials when the old one is unavailable? |
| Monitoring | Can telemetry distinguish old vs. new auth flows without exposing secrets? |
| Critical constraints | Which flows cannot be interrupted, such as payments or administration? |

Inventory data sources must capture only necessary metadata—never collect plaintext credentials just for planning.

For example, before changing password hashing, determine which hash formats exist, which services still check old hashes, and how dormant accounts will handle resets. Before retiring long-lived API keys, identify quarterly batch jobs, not just daily traffic.

## 6. Choosing a Transition Strategy

Four common strategies exist; real systems often combine them.

| Strategy | Mechanism | Best For | Limitations |
|---|---|---|---|
| **Opportunistic upgrade on login** | Verify old credential, then compute and store new verifier inline | Migrating password hash formats | Dormant accounts stay on old format |
| **Verified enrollment of new factor** | Authenticated user with sufficient session assurance enrolls new passkey/MFA | Changing auth methods | Cannot automatically "convert" passwords into passkey private keys |
| **Dual issuance with hard cutoff** | Issue new credential, allow bounded overlap window, then revoke old | API keys, client certificates, workload identities | Without a firm cutoff date, the old path becomes a permanent vulnerability |
| **Mandatory reset** | Force verification via independent channel or recovery, then issue new credential | Untrusted legacy paths, dormant accounts, identity changes | Increases friction and support load |

**Selection rule:** every strategy must prove the new credential goes **to the right entity**. Possessing a weak credential does not automatically justify receiving a higher-privilege credential, especially if compromise indicators exist.

### No "Decrypt-and-Rehash" for Password Hashes

If the server stores only password hashes, plaintext passwords cannot be recovered to compute new hashes. The proper approaches are:

- When a user logs in successfully with a password, take the password from **short-lived request memory**, compute the new policy verifier, and swap conditionally.
- For users who do not log in during the transition window, use password reset or appropriate independent verification flows.
- If the old mechanism is no longer trustworthy, shorten or remove automatic upgrades and require higher-assurance recovery based on risk.

Never email users asking them to "reply with your password" for migration.

## 7. Example 1 — Safely Upgrading Password Verifiers

Suppose a system stores multiple historical verifier formats and wants to standardize on Argon2id with infrastructure-tuned parameters, reviewed periodically. Algorithm names and formats are decided strictly by the **server**.

### Storing Versioned, Parameterized Records

```text
AccountCredential
  account_id           : stable internal identity
  type                 : password
  verifier_format      : approved explicit format/version
  verifier_value       : encoded algorithm + salt + parameters + result
  verifier_version     : monotonically increasing integer
  state                : active | reset_required | disabled
  created_at
  updated_at
```

Self-describing encodings may carry parameters and salts for verification, yet must enforce an explicit version **allowlist** and never trust arbitrary algorithm strings suggested by user input. Corrupted or unrecognized hashes must enter a fail-secure branch rather than guessing multiple algorithms.

### Upgrade Flow After Valid Login

```mermaid
flowchart TD
    A["User submits password over protected channel"] --> B["Load verifier record and server-side policy"]
    B --> C{"Format allowed?"}
    C -->|No| X["Fail-secure rejection<br/>Trigger recovery if appropriate"]
    C -->|Yes| D["Verify password with matching algorithm"]
    D -->|Incorrect| Y["Reject, rate-limit, and audit event"]
    D -->|Correct| E{"Meets new policy?"}
    E -->|Yes| F["Complete risk evaluation and MFA"]
    E -->|No| G["Compute new verifier in process memory"]
    G --> H["CAS update: match old version"]
    H --> I{"Swap succeeded?"}
    I -->|Yes| F
    I -->|No| J["Concurrent update detected<br/>Reload state, handle per policy"]
    J --> F
```

In this diagram, the "reload state" branch **does not unconditionally issue a session**: after a concurrent mutation (such as a password reset or account lock), re-check current state and allow or block per policy.

### Illustrative Pseudocode

```typescript
type VerifyResult = { ok: false } | { ok: true };

async function verifyAndMaybeUpgrade(
  accountId: string,
  suppliedPassword: string,
): Promise<VerifyResult> {
  // Conceptual example; brute-force protection, MFA,
  // error handling, and session issuance live in other layers.
  const current = await credentialStore.loadPasswordVerifier(accountId);
  if (!current || current.state !== "active") return { ok: false };

  const format = approvedPasswordFormats.get(current.verifierFormat);
  if (!format) return { ok: false };

  const valid = await format.verify(
    current.verifierValue,
    suppliedPassword,
  );
  if (!valid) return { ok: false };

  if (passwordPolicy.needsUpgrade(current)) {
    const replacement = await passwordPolicy.hash(suppliedPassword);
    const updated = await credentialStore.compareAndSwapPasswordVerifier({
      accountId,
      expectedVersion: current.verifierVersion,
      expectedState: "active",
      newFormat: replacement.format,
      newValue: replacement.encoded,
    });

    if (!updated) {
      // Concurrent change occurred: password may have been reset or account disabled.
      // Invoke conflict handler; never overwrite the newer verifier.
      return await handleConcurrentCredentialChange(accountId);
    }
  }

  return { ok: true };
}
```

Clarifying code boundaries:

- `suppliedPassword` exists only during the auth request; never write it to logs, telemetry, event buses, or queues.
- `compareAndSwapPasswordVerifier` must atomically check version and state; if another flow just reset the password, never overwrite it with the old password.
- The snippet **does not issue a session**. After password check, still verify MFA, account locks, risk signals, current state, and session policies.
- The conflict handler must re-verify authentication validity and never blindly return `ok: true`.
- If upgrading fails due to store outages, apply an explicit policy: fail securely when needed or limit legacy fallback strictly within the transition window. Never silently ignore errors indefinitely.
- Production code should use maintained password-hashing libraries, resource controls, and benchmarked parameters.

### Dormant Accounts

Login-time upgrades alone never reach 100%: some users stay away for a year. Set a clear deadline; upon cutoff, unmigrated accounts transition to `reset_required` or an approved recovery path. Never keep legacy verifiers forever "just in case they return."

## 8. Example 2 — Moving from Passwords/Legacy MFA to Passkeys

Passkeys rely on public-key authentication. A passkey is **not** a direct conversion of a password, TOTP seed, or OTP; it is a brand-new credential generated on an authenticator, verified against challenge, origin, and RP ID.

### Safe Steps

1. User logs in and completes the assurance level needed to modify security methods.
2. UI explains enrollment purpose and backup device/key options.
3. Server issues a WebAuthn registration request with an unpredictable, session-bound, time-limited challenge.
4. Authenticator generates a key pair and returns attestation/registration data; the private key stays inside the authenticator's boundary.
5. Server validates challenge, origin, RP ID, credential data, user presence/user verification flags, and required policy attributes.
6. Store credential ID and public key under the **exact internal account ID**, preventing duplicate or conflicting bindings.
7. Prompt user to test logging in with the new method where appropriate and enroll a backup method.
8. Downgrade or remove legacy methods only after assurance criteria, notices, recovery paths, and deadlines are met.

Some passkeys sync via platform providers; others remain bound to dedicated devices or hardware keys. Never assume every passkey backs up or roams across devices. UX and policies should reflect real capabilities.

### Avoiding Identity Mismatches on Account Binding

Email is not always a stable identifier. In multi-tenant environments, one email may map to distinct identities across tenants or providers. Bind WebAuthn credentials to the **internal account ID** within the exact tenant context, verify the authenticated actor performing the edit, and never rely solely on client-supplied emails.

### Properly Retiring Passwords

Do not remove passwords just because a user "clicked add passkey" if registration failed or no recovery path remains. Verify the new credential's active state, login viability, recovery options, and high-privilege account policies. When disabling password login, inspect every legacy endpoint—not just hiding UI buttons.

## 9. Example 3 — Rotating API Keys and Workload Credentials

For machine-to-machine services, "asking the user to log in again" is impossible. Systems may need to replace static API keys with new keys or move to workload identities with short-lived credentials.

### Controlled Issuance and Cutoff Process

| Phase | Action | What to Monitor |
|---|---|---|
| Prepare | Catalog all clients, key locations, scopes, and run schedules | Are there unowned clients or monthly-only jobs? |
| Issue new | Generate new key ID; show secret once over a protected channel | Does the new key have least-privilege scope and expiration? |
| Deploy | Store key in a secret manager or equivalent protected store | Did it leak into CI logs, command history, or artifacts? |
| Pilot | Allow old/new keys concurrently for a bounded window | Are requests tagged by key ID to track usage? |
| Shift traffic | Migrate all clients to the new key; watch errors | Have infrequent jobs and offline clients been handled? |
| Revoke | Disable the old key across all verifiers; flush caches | Do any requests still authenticate using the old key? |
| Audit | Revoke redundant copies; close out logs and owners | Any bypasses or orphaned keys remaining? |

**Never share one secret across all clients** if individual client attribution and revocation are needed. Each key needs an ID, owner, scope, issue/expiry dates, and status for reconciliation without logging secret values.

When migrating to short-lived tokens, validate signatures, issuer, audience, time bounds, key ID, and permissions at every receiving service. For reference tokens, keep introspection and revocation caches consistent. Signed unexpired tokens can stay valid after shutting down an issuer if verifiers still trust the old key; actively design lifetimes and trust retirement.

### Limits of "Zero Downtime"

Not every migration should accept two credentials indefinitely. Overlap windows must let clients update while enforcing a **firm end date and narrow scope**. During key compromise incidents, fast revocation outweighs uptime continuity, and emergency procedures must be planned ahead.

## 10. State-Driven Migration Architecture

Instead of scattering date-based conditionals across code, manage an explicit state machine per credential alongside a centralized server policy.

```mermaid
stateDiagram-v2
    [*] --> LegacyActive
    LegacyActive --> UpgradePending: eligible and initiated
    UpgradePending --> DualValid: new issued and verified
    DualValid --> NewPrimary: traffic and authz checks complete
    NewPrimary --> OldRevoked: legacy mechanism revoked
    OldRevoked --> [*]
    UpgradePending --> LegacyActive: safely canceled within window
    LegacyActive --> RecoveryRequired: expired or high risk
    RecoveryRequired --> NewPrimary: controlled recovery completed
    DualValid --> RecoveryRequired: conflict or suspected compromise
```

Not every credential type permits `DualValid`. For instance, a password change following account takeover should revoke the old credential immediately per policy. Tailor the state machine to credential type and risk tier.

### State-Based Permission Matrix

| State | Auth via Old Credential | Auth via New Credential | Allowed Actions |
|---|---|---|---|
| `legacy_active` | Yes, within policy and deadline | Not yet | Enroll/upgrade with valid proof |
| `upgrade_pending` | Yes, or temporarily restricted per policy | Not yet trusted | Verify new credential |
| `dual_valid` | Yes, strictly within short defined window | Yes | Complete cutover; notify and prepare revocation |
| `new_primary` | Per defined transition rules | Yes | Manage new credential |
| `old_revoked` | No | Yes | Normal login/usage |
| `recovery_required` | No, or tightly restricted per threat model | Not yet | Controlled recovery only |

A boolean flag like `isMigrated = true` loses critical context. State records should capture purpose, deadline, credential ID, verification time, actor, and policy version—while **never storing secrets**.

### Conditional Updates and Idempotency

Migration requests may retry on timeout; two sessions may try upgrading concurrently. The system needs:

- Logical locks or compare-and-swap per credential/account to prevent overwriting newer changes.
- Idempotency keys on retryable issuance, revocation, or state-change operations, bound to request and principal.
- Consistency between credential issuance, state updates, and notifications—e.g., transactions plus an outbox.
- Out-of-order event handling so a delayed `enable_legacy` event never reopens legacy paths after `old_revoked`.
- Server-side authorization checks at every endpoint, never trusting UI state.

Illustrative conditional state update:

```sql
UPDATE credential_migrations
SET state = 'old_revoked',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE migration_id = :migration_id
  AND state = 'new_primary'
  AND version = :expected_version
  AND cutover_approved = TRUE
RETURNING migration_id;
```

Zero returned rows must be handled as a conflict or unmet precondition—never assume success. This SQL updates metadata only; actual credential state must be propagated so **every verifier** rejects the legacy path.

## 11. Phased Rollout, Observability, and Stop Conditions

### Phase 0 — Design and Rehearsal

- Define target policies, trust boundaries, dependency owners, and acceptance criteria.
- Build representative test fixtures: new/old accounts, dormant accounts, multiple tenants, lost MFA, active sessions, offline clients.
- Rehearse rollbacks and recovery in staging; verify legacy accounts have no bypasses.
- Prepare user, support, and operations communications.

### Phase 1 — Deploy Support for the New Format

- Verifiers recognize the new format; issuance continues following current policy until migration activates.
- Decouple algorithm selection from client inputs; store format and policy versions.
- Add telemetry tracking credential types used without logging secrets.
- Monitor errors, latency, and CPU/memory impact when upgrading password hashing.

### Phase 2 — Canary and Controlled Expansion

Pick small cohorts with appropriate risk profiles and expand via **server-side** feature flags. Watch both success rates and attack indicators. Pause new issuance if error rates climb; never disable verification checks just to "keep graphs green."

### Phase 3 — Cut Off the Legacy Path

Cutoff criteria may include:

- Critical clients migrated, or formal exceptions approved for remaining outliers.
- Telemetry confirms legacy usage hit target thresholds across **full usage cycles**, including infrequent batch jobs.
- Notices, support, and secure recovery exist for un-upgraded entities.
- Every gateway, verifier, cache, mobile backend, and failover system enforces revocation.
- Compromise-response procedures have been tested.

Post-cutover, disable the legacy path **at the authentication point**, not merely in UI or docs.

### Phase 4 — Cleanup and Post-Migration Review

Purge old verifiers per retention policies; delete dead code, expired flags, and unneeded service permissions. Reconcile migrated accounts, support tickets, and security alerts; update runbooks so future migrations carry lower risk.

## 12. Observability Must Never Leak Credentials

Metrics should answer **which mechanism is still used, by whom in aggregate, in what state, and with what errors**, without needing secrets.

| Signal | Safe Telemetry Examples | Data Never to Collect |
|---|---|---|
| Authentication | Outcome, verifier version, normalized error codes, aggregated tenant | Passwords, OTPs, tokens, full reset URLs |
| Migration | Before/after state, policy version, internal request ID, timestamp | Plaintext API keys, TOTP seeds, private keys |
| Client adoption | Counts of clients per old/new key ID, scope, app type | Full `Authorization` headers, secret configs |
| Errors | Version conflicts, timeouts, dependency errors | Request payloads containing credentials |
| Security | Replay attempts, downgrade attempts, policy-violating edits | Details enabling credential reuse |

Even password hashes are sensitive data: never copy verifiers casually into logs or data lakes. Key IDs enable reconciliation without exposing secrets; enforce role-based log access, retention limits, and purpose restrictions.

**Useful alerts:** surge in legacy credential usage post-cutoff; legacy credentials still accepted; burst of passkey enrollments for one account; spike in MFA or recovery failures; a key ID used from an anomalous origin.

## 13. Safe Rollback: Restore Service Without Reopening Vulnerabilities

Migration rollbacks exist at multiple layers:

1. **UI rollback:** hide new UX if frontend bugs appear.
2. **Issuance rollback:** pause issuing the new credential format if processing fails.
3. **Verification rollback:** revert software while continuing to verify validly issued new credentials.
4. **Account state rollback:** execute only with evidence, audit trails, and without re-enabling risk-revoked credentials.

"Rollback" never means skipping signatures, accepting deprecated algorithms, or reactivating confirmed compromised keys. If older software cannot read the new format, ensure compatibility or deploy a patch before migrating data.

### Failure Decision Matrix

| Incident | Initial Response | What Never to Do |
|---|---|---|
| New hash verifier errors on one node | Halt rollout, shift traffic to vetted build, preserve state | Accept passwords when verifier errors |
| WebAuthn service fails registrations | Pause new enrollments, keep existing valid auth working | Auto-bind passkeys to accounts by email alone |
| Client still uses legacy API key past deadline | Identify owner, assist upgrade, process formal exception | Reopen old keys globally indefinitely |
| Legacy credential leak detected | Scoped revocation, assess sessions/tokens, notify and recover | Extend overlap window to preserve uptime |
| Version conflict during password change | Reload current state, require re-verification if needed | Overwrite the newly changed password |
| New identity provider outage | Activate tested fallback design with necessary scope limits | Open unauthenticated login or bypass MFA |

A feature flag is an operational switch, **not** a license to lower assurance. Separate emergency migration-stop switches from anything that re-enables insecure authentication.

## 14. User Experience, Support, and Special Accounts

Migrations can fail due to human factors even when algorithms are sound: users ignore notices, lack secondary devices, mistake messages for phishing, lose hardware keys, or face slow enterprise approval chains.

### Clear Guidance

Example in-app notice:

> **Sign-in Update**  
> Your account supports our new sign-in method. Sign in as usual, review your active devices, and add a backup method. You can view the retirement date for the legacy method under Account Security. We will never ask you to send passwords or verification codes to support staff.

Anchor notices inside official product surfaces; never force users to email credentials or use unverified forms. For users with accessibility needs, provide screen-reader-friendly guides, keyboard navigation, and accessible fallback factors.

### Recovery Is Part of the Migration Plan

Plan ahead for users losing MFA mid-transition to passkeys: rely on recovery codes, secondary devices, or support verification carrying commensurate assurance. Never allow a "bypass MFA during migration" button backed only by a password.

### Accounts Requiring Special Handling

- **Admin accounts:** may require stronger auth, independent approval, and staged privilege transitions.
- **Unowned service accounts:** track down owners or revoke per policy; never keep orphaned keys forever because no one claims them.
- **Offline devices:** enforce clear update schedules and expirations; prevent indefinite fallbacks.
- **Users lacking access to legacy channels:** provide recovery matching required assurance, including refusing immediate recovery when proof is insufficient.
- **Multi-organization accounts:** separate global credentials from per-tenant authorization; never conflate them during migration.

## 15. Testing and Verification

### Functional Tests

- Valid old credentials work strictly inside the transition window; rejected at every verifier post-revocation.
- New credentials bind to the exact account/workload ID, tenant, and scope.
- Dormant accounts follow proper reset or recovery flows.
- Legacy devices/clients obey policy; errors never trigger silent assurance downgrades.
- UI notices are clear and never ask users to share secrets with staff.

### Adversarial Tests

- Submit client-chosen versions/algorithms to force weak verifiers.
- Replay old tokens or use revoked API keys against obscure endpoints or stale caches.
- Attempt registering a passkey for a duplicate email across two tenants; verify account ID isolation.
- Race two concurrent password changes or key revocations; confirm zero lost updates.
- Trigger recovery without sufficient proof; verify MFA cannot be bypassed.
- Inject mid-flight failures while creating credentials and updating state; never mark "migrated" if unverified.
- Inspect traces, audit logs, request dumps, crash reports, and notifications for leaked secrets.
- Rehearse rollback against realistic staged data; confirm reverted software does not lock out all accounts.

### Operational Tests

- Load-test new password hashing to verify CPU/RAM stay bounded without causing denial of service.
- Verify revocation propagation across all instances and deployment regions.
- Rehearse data sync pauses, delayed notifications, IdP disconnects, and queue replays.
- Test supporting users who lost all factors mid-migration; track resolution times and valid rejections.
- Verify post-cutover access with both old and new credentials across all permitted entry points.

### Post-Migration Metrics

| Metric | Intended Use |
|---|---|
| Share of credentials using new format | Adoption progress by cohort |
| Requests still hitting legacy paths | Identify unmigrated dependents and attack probes |
| Legacy credentials accepted post-cutover | Immediate investigation; indicates policy failure |
| Legitimate access lockouts | Evaluate accessibility and recovery quality |
| Upgrade errors or transaction conflicts | Monitor system consistency |
| Leak/downgrade/replay incidents | Assess real-world security effectiveness |
| Auth latency and resource usage | Identify operational cost and bottlenecks |

Never chase "100% migrated" blindly at the expense of anomalous edge cases. Accounts lacking proof must stay fail-secure; unowned legacy keys require explicit governance decisions.

## 16. Practice Scenario: E-Learning Platform Migrating Three Credential Types

**Context:** an online learning platform serves learners, instructors, and school integration apps. Some learners still have legacy password hashes; instructors use password + TOTP; partner apps call APIs with long-lived keys. The platform wants higher assurance without disrupting ongoing exams.

### Design Tasks

1. Tabulate personas, current credentials, permissions, and compromise risks.
2. Select migration strategies per group: opportunistic upgrade, passkey enrollment, or API key rotation.
3. Identify trust boundaries and any legacy endpoints allowed to accept credentials post-cutover.
4. Propose credential states and concurrency controls for state transitions.
5. Design notices and recovery paths for single-device learners, instructors, and unowned service accounts.
6. Plan canaries, pause criteria, acceptance evidence, and rollbacks that never reopen weak paths.
7. Write test cases: concurrent password edits, dormant API clients, cross-tenant passkey binding, lost TOTP, and stale verifier caches.

### Sample Solution Outline

- **Learners:** allow legacy-policy password login within a bounded window and upgrade verifiers upon valid auth; provide password resets for dormant accounts. Encourage backup factors without blocking single-device students from studying.
- **Instructors:** require high-assurance auth before editing MFA or adding passkeys, test new login, keep controlled recovery; review grade-editing rights and active sessions.
- **Partner apps:** issue narrower-scoped new keys with owners and key IDs, run dual-validity on an approved schedule; watch infrequent jobs before revoking old keys.
- **System-wide:** verifiers share one policy and explicit state machine, emit secret-free events, reconcile cutover thresholds, and enforce revocation across all instances. If an old key is compromised, bypass normal overlap windows and invoke emergency revocation.

**Thought question:** An instructor enrolled a passkey yet keeps logging in with password + TOTP via an old API. Should the account be marked `migrated`? **Never mark migrated based solely on passkey creation.** Verify the policy actively disables or restricts legacy paths across every verifier, backup methods exist, and sensitive actions enforce desired assurance.

## 17. Pre-Expansion Rollout Review Checklist

- [ ] Credential, identity, authorization, and migration scope are accurately defined.
- [ ] Inventory lists owners, storage, verification points, dependent clients, and revocation paths.
- [ ] Threat model covers the coexistence window for both mechanisms.
- [ ] Security invariants and per-account-type assurance policies are defined.
- [ ] Passwords, OTPs, private keys, seeds, and live tokens never appear in logs or exports.
- [ ] All new credentials bind strictly to account/workload ID, tenant, and scope.
- [ ] Concurrency, retries, idempotency, and stale data are handled.
- [ ] Password upgrades occur only after valid verification via conditional updates.
- [ ] New passkeys/MFA are enrolled and verified per policy before removing old methods.
- [ ] Legacy API keys/refresh tokens/certificates have cutoff dates and effective revocation.
- [ ] Feature flags, canaries, metrics, and alerts introduce no authentication bypasses.
- [ ] Plans exist for dormant accounts, lost devices, and offline clients.
- [ ] Rollbacks never re-enable revoked credentials or untrusted algorithms.
- [ ] Post-cutover testing covers every verification point, including gateways and caches.
- [ ] Operational docs specify decision-makers, stop criteria, and post-rollout ownership.

## 18. Takeaways

Secure credential migration is a **controlled trust-protocol transition**. New mechanisms deliver value only when identity and authorization stay intact, legacy paths close on schedule, intermediate states create no bypasses, and legitimate users have viable recovery paths. An architecture built for secure evolvability simultaneously **raises protection levels** and **preserves changeability** through clear policies, state machines, observability, drills, and verifiable retirement of legacy mechanisms.
