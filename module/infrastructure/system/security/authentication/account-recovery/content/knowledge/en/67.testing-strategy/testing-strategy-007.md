# Recovery test data

## 1. What threats must test data represent?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, tests must evaluate the ability to recover access when users lose a password, MFA, passkey, or authentication device. Test data must make clear who the system allows to change what, based on which evidence, within which time window, and with what impact on credentials or sessions.

A single sample account with one unexpired token only suffices for a very narrow happy path. It does not catch reusable tokens, accepted cross-tenant evidence, cancelled requests still changing MFA, or passwords changed while an attacker's session remains usable.

Recovery test data is a dataset designed to establish meaningful states and operation sequences against those threats. It encompasses not only database rows, but also test time, actor identities, verification provider outputs, device states, sessions, messages, and deliberately induced faults.

This lesson focuses on building, classifying, and using such data. Schemas, class names, and examples below illustrate a test harness; they are not requests to modify lesson metadata structures or descriptions of existing project components.

## 2. Start from invariants and observable outcomes

Every dataset group must tie to a security invariant. Without defining an oracle—the basis for concluding a result is right—even a large fixture set might only verify HTTP status codes.

| Invariant to protect | Data to create | Outcome to observe |
| --- | --- | --- |
| Token is single-use | One valid token and two uses | Only one change applied; replay creates no new authority |
| Recovery grant matches purpose | Password reset token sent to MFA reset | Out-of-purpose effect rejected |
| No cross-tenant boundary crossing | Two tenants with easily confused data | Tenant A cannot change credentials or view tenant B's requests |
| Lifetime enforced at decision point | Tokens before deadline, at deadline, and after deadline | Behavior matches published comparison rule |
| Decisions do not rely on client-asserted data | Payload says `verified=true` without valid evidence | No permission granted to change credentials |
| Sessions handled per policy | Multiple sessions before and after change | Sessions within mandatory scope lose access |
| Failures leave no false success | Error after token consumption or before commit | State accurately reflects committed effects and pending work |
| No account enumeration via initiation responses | Existing and non-existing identifiers | Public response contract consistent per design |
| No secret leakage in observability | Distinctive synthetic tokens | Logs, events, reports, and traces contain no raw secrets |

A rejection may still increment attempt counters, write audits, or emit metrics. Therefore, "no data modified" must be stated accurately: protected credentials, permissions, and sessions do not change outside policy; permitted observability or anti-abuse side effects may still occur.

For anti-enumeration responses, checking status and body is necessary yet insufficient to prove the absence of timing, size, or operational leakage channels. Datasets should establish two comparison groups; evaluating side channels requires dedicated measurement methodology and environments.

## 3. Minimum data model for a scenario

A self-contained scenario must tell readers the actor, subject, and state of relevant permissions. Never rely on a shared account accidentally pre-configured by earlier tests.

| Data group | Useful attributes |
| --- | --- |
| Tenant and account | Tenant ID, account ID, active/locked status, verified contact channels |
| Actor | Unauthenticated user, user with restricted session, support agent, workload |
| Credential | Usable password, enrolled MFA, passkey, device status or revoked credentials |
| Recovery request | Purpose, state, generation, created/expiration timestamps, policy version |
| Evidence | Verification source, assurance level, binding, lifetime, verified or undetermined outcome |
| Token/challenge | State, properly formatted digest, lifetime, attempt budget, request binding |
| Risk decision | Decision ID, allow/deny/step-up outcome, policy version, validity window |
| Session | Account owner session, suspected-compromised session, refresh token, auth version |
| Manual support | Agent permissions, tenant scope, ticket, required approvals |
| Delivery/event | Send intent, outbox, message ID, inbox, pending or applied state |
| Environment | Clock, run scope, fake provider, notification sink, and fault schedule |

Not every test needs every group. A unit test verifying a lifetime predicate needs only relevant fields. An integration test proving token consumption alongside credential change needs a real database within that scope and corresponding relations. An end-to-end test must genuinely traverse the authorization path under evaluation, rather than pre-seeding the final state and calling a status-read API.

### 3.1. Distinguish actor and subject

In self-service recovery, the actor may lack a normal session. In manual support, the actor is an agent while the subject is the customer account. If fixtures reuse the same ID for both across every test, bugs that log the wrong operator or authorize the wrong target can go undetected.

Include at least one case where actor and subject differ, one case where the actor belongs to a different tenant, and one case where the actor has permission to read tickets but lacks permission to replace MFA. Never assume every account with a support role holds full recovery authority.

### 3.2. Valid baseline data first, intentional invalid variants second

Baseline fixtures should satisfy foreign keys, states, and timestamps. From there, each test intentionally breaks one condition or group of conditions. If a token is simultaneously expired, wrong tenant, wrong digest, and wrong purpose, a rejected test reveals nothing about which check was actually enforced.

Data intentionally violating constraints is a separate category for persistence or migration testing. Never disable constraints to insert impossible rows to prove a normal API flow is safe, unless the test explicitly simulates corrupted data.

## 4. Building a data matrix by state and trust boundaries

You do not need the Cartesian product of every attribute. Start from critical scenarios, then add high-risk interactions.

| Scenario ID | Primary variant | What must be proven |
| --- | --- | --- |
| `PW_VALID` | Lost password, right token, eligible | Password changed per policy, token consumed, sessions handled |
| `TOKEN_USED` | Already-consumed token | No new credential modification occurs |
| `TOKEN_REVOKED` | Revoked token still within lifetime | Revocation takes effect independently of expiration |
| `TOKEN_WRONG_PURPOSE` | Password reset token sent to MFA reset | Purpose binding is checked |
| `TOKEN_WRONG_ACCOUNT` | Another account's token in same tenant | Does not merely match digest and trust client-supplied account ID |
| `TOKEN_WRONG_TENANT` | Same local account ID in two tenants | Does not confuse tenant boundaries |
| `REQUEST_CANCELLED` | Cancelled request, unused token | Cannot proceed on closed request |
| `PROOF_STALE` | Verification decision expired at grant-use time | No authority granted from stale evidence |
| `RISK_DENIED` | Valid token but risk policy denies | Token does not override risk decision |
| `MFA_LOST` | Existing MFA device unavailable | Traverses alternate proof flow; does not assume old OTP available |
| `PASSKEY_LOST` | Private key of lost passkey unavailable | Never uses a still-working credential to simulate total loss |
| `SUPPORT_SCOPE_DENIED` | Agent has insufficient permissions or wrong tenant | No out-of-scope credential changes |
| `PROVIDER_UNKNOWN` | Verification provider times out | Undetermined never treated as verified |
| `SESSION_PENDING` | Credential changed, session revocation unmet | Does not declare completion prematurely |

Prioritized interactions include tokens expiring while waiting on locks, resends racing with consumption, cancellations racing with finalization, and two recovery requests targeting the same account. Pairwise generation can expand routine data, but cannot replace combinations chosen from threat modeling.

## 5. Time is part of the fixture

### 5.1. Pick a fixed anchor and define boundaries

Suppose the token rule is `expires_at > checked_at`, meaning at equality the token is expired. Set a fixed test anchor:

```text
T0 = 2026-11-24T00:00:00Z

TOKEN_BEFORE_EXPIRY: expires_at = T0 + 1 second
TOKEN_AT_EXPIRY:     expires_at = T0
TOKEN_AFTER_EXPIRY:  expires_at = T0 - 1 second

Decision evaluation point: checked_at = T0
```

Intervals in the example merely construct test boundaries, not production TTL recommendations. Choose resolution matching storage: if the database rounds or truncates timestamps to microseconds, a variant differing by one nanosecond may become identical once persisted.

| Time category | Data to test |
| --- | --- |
| Token lifetime | Before, at, and after `expires_at` |
| Request lifetime | Unexpired token while parent request has expired |
| Effective start | Before, at, and after `not_before` if system has this field |
| Support approval | Right-purpose approval that expires before execution |
| Cooldown/resend | Just before and at resend-allowed boundary |
| Waiting period | Data valid when enqueued but expired before authorization check |

Separate authorization time, effect-application time, and event-emission time. A token expiring after valid consumption does not make the committed change vanish. Fixtures must describe operation order, not merely an `expired=true` flag.

### 5.2. Application clocks do not automatically control database clocks

Unit tests can use `Clock.fixed(...)` or a step-advancing clock. If production SQL uses database time, changing the clock in Java does not alter the database's `now()`. Integration tests must identify the exact time source actually governing decisions.

You can use timestamps relative to database time, or a design accepting trusted time from a controlled layer where appropriate. Never add a public header letting clients arbitrarily set "current time" for testing. Test seams must never become lifetime-bypass capabilities in real environments.

In lock-wait tests, determine whether time is captured before or after waiting and ensure the right contract is tested. Using a single `sleep` hoping a token expires creates slow, flaky tests; prefer controllable clocks or explicit synchronization points.

## 6. Synthetic data and test secrets

### 6.1. Never copy real recovery data

Never use real users' passwords, recovery tokens, OTPs, recovery codes, session cookies, private keys, or verification records. Changing emails in a dump does not make the remaining data safe: digests, support histories, devices, IPs, and references can still link back to real users.

Every account, action, and piece of evidence used in fixtures should be synthetically generated. When testing identity provider integrations, use provider-supplied sandbox datasets with appropriate permissions and environment configurations; never use real identity documents to make tests "realistic".

### 6.2. Dummy addresses do not replace blocking real delivery

You can use emails like `learner-a@example.invalid` to signify synthetic data. However, decisive controls remain mock mail transports, test sinks, and outbound blocking configurations. Never rely on an address looking fake to guarantee every provider or delivery route stays safe.

For SMS, never pick seemingly random digit strings because they might belong to real people. Unit tests can use symbolic references with fake providers; format tests use purpose-built data; provider integration tests use sandbox numbers provisioned for testing.

Synthetic addresses and channels need explicit verified/unverified states. Never assume every fixture-created contact is trusted enough for recovery.

### 6.3. Separate business determinism from secrets

Account IDs, timestamps, and fake risk results can be generated deterministically for easier debugging. Recovery tokens need a separate mechanism. Tests must exercise real codec paths using synthetic tokens generated and encoded in a production-compatible manner with test-only keys.

Never seed raw tokens from account IDs and let that factory leak into production paths. Fixed strings suit only isolated tests and defined seams; they do not test random generator quality. Token-generator tests must invoke the exact generator under evaluation rather than a fixture generator.

Test secrets should exist only where needed to issue requests and perform controlled comparisons. On failures, print case IDs, secret references, or designed safe fingerprints—never raw values. Prevent default `toString()` methods on records/DTOs or assertion messages from leaking full secrets into CI reports.
