# Recovery test — Testing secure account recovery workflows

> **Chapter:** Testing  
> **Topic:** Recovery test

**Recovery testing** is the verification that an account recovery workflow works properly under both normal and failure conditions without creating a backdoor for attackers to seize accounts. A recovery flow typically includes receiving the request, resolving the account, checking eligibility, verifying identity, obtaining approval if needed, issuing a recovery artifact, consuming the artifact, resetting credentials, revoking old sessions, and notifying the account owner. Any step can introduce security flaws or lock legitimate users out of their accounts.

In module **SECURITY_AUTHENTICATION_FUNDAMENTALS**, recovery ties directly to passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, tenant context, and account lifecycles. Testing must verify that recovery properly proves identity control, binds transactions to the right subject and purpose, prevents replay/races, maintains appropriate assurance, updates all related credentials/sessions, and produces investigable audit evidence.

A recovery flow is considered functionally successful when legitimate users regain access. However, it is only secure when attackers cannot exploit email enumeration, social engineering, token replay, helpdesk bypasses, tenant confusion, or synchronization bugs to take over accounts or retain old sessions.

## 1. Learning outcomes

After this lesson, learners can:

1. Model recovery flows and trust boundaries from initial request to completion.
2. Define security invariants for identity proofing, approval, recovery tokens, and credential replacement.
3. Design positive, negative, boundary, abuse, and failure-injection test cases.
4. Verify tokens/codes have proper entropy, TTL, purpose binding, subject binding, and one-time consumption.
5. Detect replay, brute force, enumeration, race conditions, and concurrent recovery issues.
6. Test recovery for passwords, MFA, passkeys, certificates, and federated identities.
7. Verify that old sessions, refresh tokens, API keys, and credentials are handled properly post-recovery.
8. Test helpdesk, administrator-assisted recovery, approvals, and break-glass procedures.
9. Evaluate tenant isolation, account linking, notifications, and auditing.
10. Build test automation, staging fixtures, chaos scenarios, and production acceptance checklists.

## 2. Recovery flow and testing scope

Recovery is a chain of security transactions, not a single endpoint. Each step has its own inputs, outputs, authority, expiry, and state transitions.

~~~mermaid
flowchart TD
    A["User requests recovery"] --> B["Resolve account and apply abuse controls"]
    B --> C["Identity proofing / factor verification"]
    C --> D{"Meets policy?"}
    D -->|"No"| E["Reject safely + audit"]
    D -->|"Yes"| F["Approval / cooldown if needed"]
    F --> G["Issue recovery transaction/token"]
    G --> H["User consumes token once"]
    H --> I["Set up new credential/factor"]
    I --> J["Revoke old credentials/sessions per policy"]
    J --> K["Notification + audit + monitoring"]
~~~

### 2.1. Components to test

- Recovery request API and UI;
- Account lookup and identifier normalization;
- Identity proofing and verification factors;
- Email/SMS/push notification providers;
- Recovery token/code issuer and verifier;
- Approval/helpdesk console;
- Credential enrollment service;
- Session/token revocation service;
- Tenant membership and identity mapping;
- Audit logs, event bus, and monitoring;
- Rate limiting, bot defense, and abuse detection.

### 2.2. Defining boundaries

The test plan must identify which component is the authoritative source for:
- Account identity and status;
- Recovery eligibility;
- Approval decisions;
- Recovery transaction state;
- Credential registry;
- Session/token families;
- Tenant membership;
- Notification delivery;
- Audit evidence.

Never treat the UI showing “Recovery complete” as proof that the backend revoked sessions or updated credentials.

## 3. Threat model for account recovery

Attackers often target recovery because it serves as an alternate path when primary credentials are unavailable.

| Threat | Goal | What tests must prove |
| --- | --- | --- |
| Account enumeration | Discover existing accounts | Public responses do not disclose account state |
| Recovery token theft | Steal tokens from mailbox/device/logs | Tokens are not leaked, have TTL, and have purpose binding |
| Token replay | Reuse a consumed token | Succeeds only once |
| Brute force | Guess recovery codes | Sufficient rate limits and entropy |
| SIM swap/mailbox takeover | Hijack recovery channel | Channel is not treated as sole proof under high risk |
| Helpdesk social engineering | Convince support to reset an account | Proofing, approval, dual control, and audit |
| Recovery race | Two requests consume the same token | Atomic state transitions |
| Factor enrollment hijack | Add attacker's authenticator | Reauthentication/approval and notification |
| Session persistence | Keep attacker sessions after reset | Revocation per policy |
| Tenant confusion | Recover the wrong account/tenant | Subject + tenant binding |
| Identity linking abuse | Attach attacker's IdP to victim's account | Verify control over both identities |
| Notification suppression | Account owner misses suspicious recovery | Delivery/retries and audit |
| Insider misuse | Support/admin abuses privileges | Least privilege, purpose, approval, and review |

### 3.1. Abuse cases required in the test plan

Do not test only “forgot password succeeded.” Simulate non-owners, holders of old sessions, attackers controlling a recovery channel, under-privileged support agents, and two requests racing on the same transaction.

### 3.2. Impact classification

Recovery for standard users, admins, workload identities, and accounts holding sensitive data requires different assurance levels. Tests must verify policies for each class rather than testing only a single generic flow.

## 4. Security invariants of recovery

Invariants are conditions that must always hold regardless of UI, provider, or request order.

1. Recovery transactions bind to the right principal/account.
2. Transactions bind to a specific purpose, such as password reset or factor replacement.
3. Tokens/codes are valid only within TTL and consumed only once.
4. Recovery does not self-elevate assurance beyond the proof actually performed.
5. A recovery channel cannot be changed using only the channel being replaced without independent verification.
6. New credentials are registered only after proofing and approval satisfy policy.
7. Lost/compromised credentials are revoked per policy.
8. Old sessions/tokens are handled per published policy.
9. Tenant membership and resource authorization are rechecked.
10. All critical state transitions emit audit events.
11. Public responses do not create account enumeration beyond discoverability policy.
12. A notification failure never makes a transaction valid or leaks secrets.
13. Retries never allow multi-use tokens or duplicate side effects.
14. Helpdesk/admins cannot bypass proofing outside approved procedures.

## 5. Test fixtures and environments

Recovery tests can lock accounts, revoke sessions, or rotate credentials. Therefore, use dedicated sandbox data and providers.

### 5.1. Minimum fixtures

| Fixture | Purpose |
| --- | --- |
| Active account with password | Password reset happy path |
| Account with passkey and backup key | Authenticator recovery |
| Account with TOTP/recovery codes | MFA recovery |
| Account with certificate | Certificate replacement |
| Suspended/disabled account | Eligibility and policy |
| Non-existent account | Enumeration |
| Multi-tenant account | Tenant isolation |
| Admin account | High-assurance recovery |
| Workload identity | Machine credential rotation |
| Role-scoped helpdesk agent | Authorization and approval |
| Active session/token family | Revocation verification |
| Mail/SMS sandbox inbox | Notification verification |
| Fake clock/test clock | TTL, expiry, and boundaries |
| Audit/event collector | Evidence verification |

### 5.2. Environment isolation

- Use strictly synthetic accounts;
- Use email/SMS sinks or provider sandboxes;
- Never send recovery messages to real users;
- Never use production passwords, OTPs, tokens, or private keys;
- Never run brute-force tests against production;
- Never include real personal data in fixtures;
- Reset test state cleanly between cases;
- Record test run IDs and cleanup owners.

### 5.3. Test clocks

Use clock abstractions to test before, at, and after expiry without waiting in real time. Fake clocks must apply consistently across issuers and verifiers; integration tests with realistic clock skew are still needed.

## 6. Testing recovery requests

### 6.1. Happy path

1. Submit a recovery request with a valid identifier.
2. Verify the response contract.
3. Verify a transaction is created for the right account.
4. Verify a notification is enqueued.
5. Verify the transaction has TTL, purpose, and pending status.
6. Continue the flow with appropriate proof.

### 6.2. Invalid and edge cases

- Malformed identifier;
- Non-existent identifier;
- Unverified account;
- Disabled/suspended account;
- Account ineligible for recovery;
- Duplicate requests;
- Requests from throttled sources;
- Accounts with multiple identities/aliases;
- Identifiers differing by letter case or Unicode normalization;
- Phone numbers in varying international formats.

### 6.3. Account enumeration

Compare status, body, response schema, redirects, and timing between existing and non-existent accounts. Public responses must stay consistent per privacy policy. Do not require sending real emails to prove parity; inspect queue side effects inside the test harness.

## 7. Testing identity proofing

Identity proofing determines whether the requester has sufficient evidence to recover the account. Distinguish proofing from merely checking a contact channel.

### 7.1. Factor verification

Test scenarios:
- Current password still works;
- Backup passkey/security key;
- Valid/invalid TOTP;
- Valid/already-used recovery code;
- Email or SMS verification;
- Certificate or smart card;
- IdP assertion/federated proof;
- Helpdesk identity proofing.

### 7.2. Independence between proof and destination

If a user changes an email and then uses the new email to verify that very email change, the flow proves itself using attacker-controlled data. Tests must ensure a new recovery destination cannot serve as the sole proof of owning the existing account.

### 7.3. Assurance mapping

Each proofing method must map to policy:
- Previously registered factor vs. newly supplied factor;
- Whether it is phishing-resistant;
- Whether it binds to a device/channel;
- Whether it is vulnerable to relay or SIM swap;
- Whether approval/cooldown is needed;
- Which actions are permitted after proof.

Never assign higher assurance simply because a factor is labeled “MFA” or “verified.”

## 8. Testing recovery tokens and codes

Recovery artifacts may be link tokens, numeric codes, recovery codes, or transaction handles. They must be protected as credentials.

### 8.1. Required properties

- Sufficiently high entropy for the artifact type;
- Generated by a cryptographically secure random generator;
- Subject/account binding;
- Purpose binding;
- TTL;
- One-time consumption;
- Appropriate server-side state or verifier;
- Never logged to logs/analytics;
- Never placed in referrers or third-party resource requests;
- Revocable if the transaction cancels or account state changes.

### 8.2. Token storage

If a token can be used directly, consider storing only a server-side verifier/hash. Use constant-time comparison where appropriate. Never store raw tokens in databases/logs unnecessarily. Recovery URLs must avoid collection by analytics, proxy logs, browser history, or `Referer` headers.

### 8.3. Purpose binding

A password reset token must not be accepted to add a passkey, change an email, or link an IdP. If a transaction permits multiple steps, each step requires separate state and authorization.

### 8.4. TTL boundaries

Test:
- Token safely within validity period;
- Token exactly at expiry boundary;
- Token just expired;
- Token expired because transaction was canceled;
- Token revoked after account suspension;
- Token superseded by a newer transaction.

Do not merely check that the token carries an `exp` field; the verifier must actually enforce expiry per clock policy.

## 9. Testing one-time use and replay

One-time use must be guaranteed server-side via atomic state transitions.

### 9.1. Basic tests

- First token consumption: succeeds;
- Second consumption: rejected;
- Using token for another purpose: rejected;
- Using token with another account: rejected;
- Using revoked token: rejected;
- Using token in an already-completed transaction: rejected;
- Using token from a client/session failing binding rules: rejected if required by policy.

### 9.2. Replay across different endpoints

If the same token can be submitted to both password-reset and MFA-enrollment endpoints, tests must prove only the intended endpoint/purpose accepts it.

### 9.3. Atomic consumption

Two concurrent requests may both read a token in `pending` state. The verifier must perform compare-and-set or an equivalent transaction so only one request transitions `pending` to `consumed`. Verify with concurrency tests, not just two sequential requests.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Recovery store
    A->>S: Consume transaction T
    B->>S: Consume transaction T
    S-->>A: Atomic transition pending -> consumed
    S-->>B: State already consumed
~~~

## 10. Testing rate limits and brute-force resistance

Recovery codes typically carry lower entropy than long tokens, so attempt limits are essential.

Verify:
- Limits per transaction/token reference;
- Limits per account pseudonym;
- Limits per source/network/client;
- Progressive delays or challenges;
- Attackers cannot lock victims out merely by requesting recovery;
- Counters do not reset simply by creating a new transaction;
- Multiple endpoints do not maintain independent counters that allow exceeding thresholds;
- Alerts fire when patterns of guessing multiple codes appear;
- Attempts from multiple IPs targeting the same transaction/account.

Rate limits must not reveal account existence. If requests are throttled, responses must match privacy contracts and headers must not leak account state.

## 11. Testing password reset

Password reset modifies a credential capable of direct authentication.

### 11.1. Positive path

- Recovery proof satisfies policy;
- Token matches subject/purpose;
- New password satisfies length/quality policy;
- Password verifier updates securely;
- Old sessions/tokens are handled properly;
- Notification goes to verified channels;
- Audit records actor, reason, and transaction reference.

### 11.2. Negative path

- New password duplicates current or appears on breached-password lists per policy;
- Wrong/expired/already-used token;
- Account disabled mid-flow;
- Proofing insufficient;
- Password update races with another recovery;
- Database update succeeds yet session revocation fails;
- Notification provider failure;
- Client retries after timeout.

### 11.3. Never log passwords

Test log redaction across application logs, reverse proxies, APM, exceptions, audits, and support tooling. Passwords must never appear in request dumps or test reports.

## 12. Testing MFA recovery

MFA recovery can directly impact an account's assurance level.

### 12.1. TOTP

- Valid TOTP within time step;
- Wrong code;
- Out-of-window code;
- Reused code if verifier enforces replay prevention;
- Clock skew within bounds;
- Clock skew beyond bounds;
- Secret rotation;
- Removal of old authenticator after replacement.

### 12.2. Recovery codes

- Valid, one-time code;
- Already-consumed code;
- Revoked code;
- Repeated wrong codes;
- Code belonging to another account;
- Code set rotation;
- Never disclose remaining code counts before proper proof.

### 12.3. Push MFA

- User denies;
- User times out;
- Push provider outage;
- Repeated prompts;
- Number matching mismatch;
- Approval from inappropriate device;
- Challenge unbound to login transaction.

Never treat a push timeout as successful proof. Tests must confirm an old push cannot approve a new transaction.

## 13. Testing passkey/WebAuthn recovery

### 13.1. Adding a new passkey

Recovery flows may let users register a new passkey after proofing. Test:
- Reauthentication/step-up per policy;
- Fresh challenge and TTL;
- Exact origin and RP ID;
- User verification when required;
- Credential ID/public key stored for the right account;
- Cannot add credentials if the transaction expired;
- Cannot add passkeys to another tenant/account;
- Notifications and audits emitted.

### 13.2. Old credentials

If a device is lost or compromised:
- Revoke the credential ID at the RP;
- Verify assertions from the old credential are rejected;
- Verify related sessions/tokens per policy;
- Never assume the RP can remotely delete private keys on devices;
- Handle ecosystem-synced passkeys through dedicated procedures.

### 13.3. Attestation and device policy

If the organization requires managed authenticators, test attestation trust policies, metadata, and privacy behavior. Never treat attestation as human identity proofing.

## 14. Testing certificate and workload credential recovery

### 14.1. Client certificates

- New certificate issued to the right principal;
- SAN/EKU/key usage comply with policy;
- Chain reaches trust anchor;
- Old certificate is revoked;
- Expired certificate is rejected;
- Private key is not exported if required by policy;
- Certificate-to-account mappings do not mix up.

### 14.2. Workload identities

- Workload receives new credentials via the control plane;
- Old credentials expire/revoke;
- Services do not use shared static secrets as bypasses;
- Audience and scopes match target services;
- mTLS peer identity matches the workload;
- Rotation overlaps are time-bounded;
- Identity control plane outages do not cause verifiers to accept untrusted certificates.

### 14.3. Avoiding disruption to other workloads

In staging, verify rotating one workload does not affect other service identities. Shared certificates or shared keys must be flagged because they widen blast radius.

## 15. Testing sessions and tokens post-recovery

Successful recovery does not guarantee attackers lost access if old sessions remain valid.

### 15.1. Session inventory

Create test fixtures containing:
- Browser sessions;
- Mobile sessions;
- Refresh token families;
- Remembered devices;
- API keys;
- Personal access tokens;
- Federated sessions;
- Workload credentials if recovery involves services.

### 15.2. Revocation policies

Depending on recovery type:
- Password reset may revoke all sessions or untrusted sessions;
- MFA factor removal may revoke risky sessions;
- Passkey compromise requires revoking the credential and related sessions;
- Email/phone changes require step-up and notification;
- Account takeover recovery typically requires revoking all sessions/token families;
- Workload key rotation requires revoking old credentials.

Policies must be defined beforehand. Tests must not assume all recovery types share identical behavior.

### 15.3. Races and propagation

Verify:
- Session store receives revocations;
- API gateway and backend update caches;
- Refresh token rotation rejects old tokens;
- Event bus drops no revocation events;
- In-flight requests follow policy;
- Logout/revocation takes effect across regions.

## 16. Testing approvals and helpdesk recovery

Human-assisted recovery carries social engineering and insider misuse risks.

### 16.1. Role-based authorization

- Unauthorized agents cannot initiate recovery;
- Agents cannot self-approve their own requests;
- Tenant support operates only within assigned tenants;
- High-privilege admins require dual control per policy;
- Expired approvals cannot be used;
- Departing agents have privileges revoked;
- Support actions require a case/purpose.

### 16.2. Separation of duties

Test that requester, verifier, and approver are distinct roles when required by policy. Never permit one person to execute an entire high-risk flow.

### 16.3. Audit and notification

Record agent ID, approver ID, case ID, subject reference, tenant, purpose, timestamp, and decision. Notify account owners via verified channels. Never place recovery tokens or secrets inside tickets.

### 16.4. Never trust public information

Test that helpdesk rejects requests backed only by names, birthdates, job titles, public emails, or online-searchable data. Proofing must follow approved procedures.

## 17. Testing tenant isolation and identity linking

### 17.1. Multi-tenant accounts

- Recovery requests for tenant A must never alter credentials of another principal in tenant B;
- Revoked memberships must never be restored automatically;
- Suspended tenants must not bypass policy;
- Support for tenant A cannot reset accounts belonging to tenant B;
- Client-supplied tenant IDs never override server-side mappings.

### 17.2. Identity linking

- Never link an IdP solely due to matching emails;
- Verify control over both existing and new identities;
- Tokens/assertions must pass issuer, audience, nonce, and validity checks;
- External subjects already linked to another account must be handled safely;
- Unlinking an IdP must not eliminate all recovery methods if backups are required by policy;
- Audits record the actor and both identity references.

### 17.3. Account merging

Account merging is sensitive. Test permissions on both accounts, resource ownership, tenant memberships, credential migrations, session revocations, and rollback capability. Never merge accounts automatically based on identical email addresses.

## 18. Notifications, privacy, and account enumeration

### 18.1. Public responses

Existing and non-existent accounts should share a consistent response contract when privacy policy requires it. Compare:
- HTTP status;
- Body/schema;
- Headers;
- Redirects;
- Timing distributions;
- CAPTCHA/rate-limit behavior.

### 18.2. Notification delivery

- Valid recovery requests enqueue exactly one notification;
- Retries do not send infinitely;
- Provider outages use bounded retries;
- Never send to an address just changed by an attacker without verification;
- Keep tokens out of analytics/logs;
- Users can report recoveries they did not initiate;
- Notifications do not leak sensitive data in subjects/previews.

### 18.3. Privacy and retention

Recovery events may contain identifiers, sources, devices, and proofing context. Store only necessary data, restrict access, and enforce retention. Test support/analyst access controls and audit logging when opening evidence.

## 19. Fault injection and resilience testing

Recovery relies on multiple services. Test partial failures to prevent half-committed states.

| Failing component | Behavior to verify |
| --- | --- |
| Email/SMS provider outage | Transaction does not self-complete; bounded retries; public response stays safe |
| Recovery store timeout | Never partially consume tokens or create wrong sessions |
| Database failover | Consistent state transitions, no duplicate credentials |
| Audit pipeline outage | Sensitive actions follow fail policy; never silently drop evidence |
| Session store outage | Never skip session validation |
| Token revocation outage | Degraded mode or fail closed per risk |
| IdP outage | Use only trusted alternate issuers or reject |
| Clock skew | Expiry and one-time policies remain consistent |
| Queue redelivery | Notifications/jobs cause no duplicate side effects |
| Region partition | A transaction is consumed only per consistency policy |
| Approval service outage | Never automatically treat approvals as granted |
| Rate limiter outage | Fallback limit or fail closed for sensitive flows |
| Credential registry outage | Never enroll credentials when account state cannot be verified |

### 19.1. Partial commits

For example, password verifier updated yet session revocation failed. The system requires transactions/outboxes/reconciliation to bring related steps to a consistent state. Tests must confirm retries do not reset passwords repeatedly or leave old credentials active outside policy.

### 19.2. Compensation

Some steps cannot be fully rolled back, like emails already sent or credentials already created. Design compensating actions: revoke new credentials, cancel transactions, notify owners, and trigger investigations.

## 20. Concurrency, race conditions, and idempotency

Concurrent requests frequently occur from double-clicks, client retries, or attackers firing tokens in parallel.

Test:
- Two requests consuming the same token;
- Two password resets for the same account;
- Two helpdesk agents approving the same case;
- Factor enrollment racing with factor removal;
- Recovery concurrent with account suspension;
- Recovery concurrent with session revocation;
- Revocation events arriving before/after session creation;
- Retries after client timeouts when the server already committed.

Use idempotency keys and state machines with atomic transitions. Never rely on frontend disabled buttons to protect one-time operations.

## 21. Test automation and testing layers

A recovery test suite should span multiple layers:

| Test layer | Scope | Objective |
| --- | --- | --- |
| Unit | Token verifiers, state machines, policy functions | Boundaries, purpose, TTL, and state transitions |
| Component | Recovery service + fake database/queue | Persistence, idempotency, and rollback |
| Integration | IdP, email/SMS sandbox, session service | Trust, tokens, notifications, and revocation |
| End-to-end | Browser/mobile flows | UX, accessibility, and complete journeys |
| Security negative | Replay, tampering, wrong subject/purpose | Bypass resistance |
| Concurrency | Parallel consume/approve/update | Atomicity and races |
| Resilience/chaos | Timeouts, outages, partitions, redelivery | Failure safety |
| Regression | Known vulnerability scenarios | Prevent bug recurrence |

### 21.1. Deterministic tests

Use fake clocks, seeded test data, isolated namespaces, and deterministic provider stubs. Never depend on long sleeps or live internet providers for unit tests.

### 21.2. Property-based tests

Generate combinations of:
- Token states;
- Account states;
- Purposes;
- Subjects;
- Expiries;
- Retry counts;
- Tenants;
- Concurrent requests.

Key property: no input sequence can ever revert a `consumed` transaction back to `pending` or allow another subject to use an artifact.

### 21.3. Contract tests

Verify API schemas, status semantics, event schemas, notification contracts, and error mappings across the recovery service, IdP, gateway, helpdesk, and session service.

## 22. Pseudocode for a safe recovery transaction

~~~text
complete_recovery(token, requested_change, request_context):
    transaction = load_recovery_transaction(token_reference(token))
    require transaction exists
    require transaction.status == PENDING
    require now < transaction.expires_at
    require transaction.purpose == requested_change.purpose

    account = load_account(transaction.subject_id)
    require account exists
    require account.status permits recovery

    verify_token_secret(token, transaction.token_verifier)
    verify_subject_binding(transaction, account)
    verify_proofing_and_approval(transaction)
    enforce_recovery_risk_policy(account, request_context)

    atomically:
        require transaction.status == PENDING
        transaction.status = CONSUMED
        apply_credential_change(account, requested_change)
        record_recovery_audit(account, transaction, requested_change)
        enqueue_session_revocation(account, transaction.policy)
        enqueue_owner_notification(account, transaction)

    return recovery_completed_without_disclosing_secrets()
~~~

This is conceptual pseudocode. Real implementations need transaction boundaries, outboxes, idempotency, concurrency controls, secure token comparisons, password KDFs, vetted WebAuthn/PKI libraries, and partial-failure handling. Never implement cryptographic algorithms yourself.

## 23. Comprehensive test case matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| REC-001 | Valid account requests recovery | Pending transaction and notification created |
| REC-002 | Non-existent identifier | Indistinguishable public response |
| REC-003 | Suspended account | Recovery does not complete outside policy |
| REC-004 | Valid proof | Next step permitted |
| REC-005 | Wrong proof | Rejected and audited |
| REC-006 | Proof from unverified new channel | Insufficient alone |
| REC-007 | Token with right subject/purpose | Accepted if unexpired |
| REC-008 | Token with wrong subject | Rejected |
| REC-009 | Token with wrong purpose | Rejected |
| REC-010 | Expired token | Rejected |
| REC-011 | Revoked token | Rejected |
| REC-012 | Token replay | Consumed only on first use |
| REC-013 | Two concurrent consume requests | Only one succeeds |
| REC-014 | Brute force recovery code | Rate limit/challenge |
| REC-015 | Valid password reset | Verifier updated, audited, and revoked per policy |
| REC-016 | Password reset after account disabled | Rejected |
| REC-017 | Already-used recovery code | Rejected |
| REC-018 | Out-of-window TOTP | Rejected |
| REC-019 | Old MFA push approved | Does not complete new transaction |
| REC-020 | Add passkey after recovery | RP/origin/challenge/UV follow policy |
| REC-021 | Assertion from wrong origin | Rejected |
| REC-022 | Untrusted certificate | Rejected |
| REC-023 | Workload credential rotation | New credential works, old handled |
| REC-024 | Old sessions after account takeover recovery | Revoked per policy |
| REC-025 | Old refresh token reused | Rejected/alerted |
| REC-026 | Helpdesk agent lacking role | DENY |
| REC-027 | Requester self-approves | DENY if separation required |
| REC-028 | Expired approval | Rejected |
| REC-029 | Wrong-tenant support | DENY |
| REC-030 | Identity link on matching email | Never auto-linked |
| REC-031 | Email provider outage | No false completed state created |
| REC-032 | Audit store outage | Sensitive actions follow fail policy |
| REC-033 | Session revoke service outage | Outbox/retry or degraded policy |
| REC-034 | Queue redelivery | No infinite side effects |
| REC-035 | Client retry after timeout | Idempotent result |
| REC-036 | Account suspension race | Does not complete if disallowed by policy |
| REC-037 | Revoked tenant membership | Membership privileges not restored |
| REC-038 | Recovery notification | Sent to verified channel |
| REC-039 | Log inspection | No passwords/tokens/OTPs |
| REC-040 | Recovery complete | Credential/session/audit state consistent |

## 24. Measuring recovery quality

Beyond pass/fail tests, measure quality and operational impact.

| Metric | Meaning |
| --- | --- |
| Recovery completion rate | Proportion of valid flows completing |
| Recovery abandonment | Where users drop off |
| Proofing failure rate | Proportion of proofs failing |
| Recovery latency | Time from request to completion |
| Token replay rejections | Number of replays blocked |
| Recovery abuse rate | Proportion of requests flagged as abuse |
| False rejection rate | Legitimate users wrongly denied |
| Session revocation latency | Time for revocation to reach services |
| Notification delivery rate | Proportion confirmed by providers |
| Helpdesk override rate | Proportion needing human overrides |
| Cross-tenant deny count | Cross-tenant attempts blocked |
| Audit completeness | Proportion of recovery transactions with full evidence |

Never optimize completion rate by weakening proofing. Balance user recovery, account security, and support cost.

## 25. Common testing mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only happy paths | Misses replays/races/bypasses | Negative, abuse, and concurrency suites |
| Testing tokens only sequentially | Misses double consumption | Parallel race tests |
| Testing only the UI | APIs can be bypassed | API/component/integration tests |
| Using live providers | Flaky tests and real messages sent | Sandboxes/stubs |
| Not checking old sessions | Attackers retain access | Session/token inventory tests |
| Not testing tenants | Cross-tenant recovery | Subject + tenant binding tests |
| Not testing notifications | Owners miss unauthorized recoveries | Delivery/retry/privacy tests |
| Logging raw tokens to debug | Recovery secrets leaked | Redaction assertions |
| Relying on frontend disabled buttons | Parallel requests still consume | Server-side atomic state |
| Not testing outages | Inconsistent partial states | Fault injection and compensation |
| Testing production accounts | Risk of locking/altering real credentials | Isolated staging fixtures |
| Not cleaning up fixtures | Subsequent tests depend on stale state | Reset and cleanup owners |
| Not testing clock boundaries | Broken token expiry | Fake clocks + boundary integration |
| Not reviewing dispositions | Failing to learn from defects | Test reports and incident mapping |

## 26. Production acceptance checklist

1. **Flow model:** Are the recovery state machine and trust boundaries documented?
2. **Eligibility:** Are account state and recovery policies checked server-side?
3. **Proofing:** Do factors and identity proofing meet the action's assurance?
4. **Subject binding:** Are recovery transactions bound to the right principal/account?
5. **Purpose binding:** Are tokens usable only for their intended purpose?
6. **Entropy:** Do tokens/codes have suitable entropy and secure generation?
7. **TTL:** Is expiry enforced by both issuer and verifier?
8. **One-time:** Do atomic consumption and replay rejection work?
9. **Abuse:** Are multi-dimensional rate limits in place without lockout DoS?
10. **Enumeration:** Do public responses avoid leaking account state?
11. **Credential update:** Are passwords/passkeys/MFA/certificates updated properly?
12. **Revocation:** Are old credentials/sessions/tokens handled per policy?
13. **Tenant:** Are memberships and resource authorizations rechecked?
14. **Helpdesk:** Are RBAC, purpose, approval, separation of duties, and audits enforced?
15. **Notification:** Sent to verified channels, idempotent retries, and no leaked secrets?
16. **Privacy:** Are logs, APM, tickets, and analytics redacted?
17. **Resilience:** Are outages/partial commits/retries/queue redeliveries handled?
18. **Concurrency:** Are parallel consumes/approvals/changes prevented from breaking the state machine?
19. **Observability:** Are metrics in place for abuse, completion, revocation latency, and audit completeness?
20. **Test evidence:** Are test reports, fixture cleanups, and owner sign-offs complete?

## 27. Case study exercise

A learning platform lets users reset passwords via an email link. The recovery token has a 24-hour TTL and is stored raw in the database. The endpoint checks only whether the token matches, without checking purpose or account status. After changing passwords, sessions on old devices remain active. Helpdesk staff can add a new passkey if callers supply a name and email. Some tenants have policies requiring phishing-resistant MFA for instructors and admins.

**Requirements:**

1. Identify at least **ten vulnerabilities** in the recovery flow.
2. Redesign the token with entropy, verifier storage, TTL, subject/purpose binding, and one-time consumption.
3. Write tests for replay, concurrent consumption, account suspension, and token purpose mismatch.
4. Determine which credentials/sessions/tokens must be revoked after password reset and passkey replacement.
5. Design helpdesk proofing, approvals, and tenant-scoped authorization.
6. Ensure recovery never downgrades admin/instructor assurance to email-only.
7. Write tests for notifications, enumeration, log redaction, and provider outages.
8. Propose metrics to track completion, abuse, false rejections, and revocation latency.

**Reference guide:** Tokens need verifiers, short TTLs, subject/purpose binding, and atomic one-time use; password resets must handle old sessions; helpdesk requires proofing and separation of duties; tenant policies dictate assurance; audits and notifications must protect secrets.

## 28. Key takeaways

- **Recovery testing** verifies both recovery functionality and resistance to account takeover via recovery paths.
- Recovery is a stateful security transaction spanning proofing, approval, artifacts, credential updates, revocation, notifications, and auditing.
- Tokens/codes require entropy, TTL, subject binding, purpose binding, one-time consumption, and replay protection.
- Concurrency tests must prove only one request consumes a transaction; frontends cannot protect state machines.
- Password, MFA, passkey, and certificate recovery each have distinct policies and failure modes.
- Successful recovery must handle old sessions, refresh tokens, API keys, and credentials according to risk.
- Helpdesk/admins require least privilege, purpose, approval, separation of duties, and auditing.
- Tenant memberships and identity linking must be verified; never auto-merge accounts by email.
- Fault injection, queue retries, partial commits, and provider outages must be tested.
- Test fixtures must be isolated; never use production credentials or user data.
- Quality metrics must track completion, abuse, false rejections, latency, and revocation propagation.

Recovery is secure when **legitimate owners can regain access using appropriate evidence, while every token, credential, session, and support action remains bound to the right account, purpose, validity period, and policy**.
