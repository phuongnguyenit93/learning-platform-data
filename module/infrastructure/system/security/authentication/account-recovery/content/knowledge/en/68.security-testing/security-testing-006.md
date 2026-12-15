# Privilege escalation test — Testing privilege escalation in account recovery flows

## 1. Goal and scope

Someone who has just proven email access may be allowed to set a new password, yet may not be allowed to remove MFA. A recovery session may be allowed to register a replacement passkey for the right account, yet must not be allowed to read business data or invoke admin APIs. A support agent may view a verification case without holding authority to approve it.

Privilege escalation testing checks whether the system lets a subject perform actions beyond their granted authority. In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the focus is on temporary permissions that arise when users lose a password, MFA, passkey, or authenticator device. This lesson examines not only whether a user can become an administrator; turning weak recovery evidence into full account takeover is equally a critical outcome to test.

Endpoints, roles, states, and field names in this lesson belong to an illustrative system. When applying them, use the product's actual policy as expected results. Never assume administrators can always reset every account, or that every recovery leads straight to a full login session.

After this lesson, learners should be able to:

- Identify authorization boundaries across recovery flows.
- Distinguish cross-account access, role escalation, and bypassing authentication requirements.
- Construct an actor–action–resource–context matrix as a test oracle.
- Test tampering with account, tenant, purpose, state, and privileged fields in requests.
- Observe actual data, credentials, and effective permissions after each attempt.
- Design tests for replay, stale sessions, concurrency, and support operations.

Examples are structured for a test application using accounts and data created by the QA/testing team. The goal is reproducing and preventing bugs in the assigned system under test without scanning or interacting with external services.

## 2. What forms of privilege escalation exist in recovery?

[OWASP WSTG — Testing for Privilege Escalation](https://github.com/OWASP/wstg/blob/master/document/4-Web_Application_Security_Testing/05-Authorization_Testing/03-Testing_for_Privilege_Escalation.md) distinguishes two common directions: accessing resources of a peer account and using functions reserved for higher-privileged accounts. For recovery, add perspectives on stage-based authority and authentication assurance to identify full account-takeover paths.

| Escalation form | Illustrative recovery scenario | Broken boundary |
|---|---|---|
| Horizontal (cross-account) | A's token resets B's password | Resource ownership |
| Cross-tenant | Case in tenant A swaps factor in tenant B | Organizational scope |
| Vertical (role) | Regular user approves another user's recovery | Functional permissions |
| Stage skipping | Newly created case is already used to register a passkey | Business state |
| Purpose escalation | Password-reset token is used to delete MFA | Purpose/capability |
| Authentication bypass | Session lacking factor completion accesses step-up feature | Authentication condition |
| Expired or revoked use | Cancelled grant continues minting new credentials | Authority lifecycle |
| Confused deputy / proxy abuse | Recovery service uses internal privileges for an unauthorized request | Inter-service delegation |

An account with role USER that changes another user's credential has broken an authorization boundary even without gaining role ADMIN. Likewise, a system might change no roles yet let an email-only session execute operations requiring MFA.

Also distinguish legitimate recovery from bypass. An approved factor-replacement workflow may use different proof than the lost factor; that is recovery's purpose. Bypass occurs when a caller gains authority without meeting the workflow or assurance level specified by the product.

## 3. Modeling temporary authority and trust boundaries

### 3.1. Valid evidence does not mean full authority

A recovery grant may be described by these attributes:

~~~text
grantId
subjectAccountId
tenantId
recoveryTransactionId
purpose
allowedActions
expiresAt
state
evidenceVersion
policyVersion
~~~

Not every system uses this exact structure. Attributes may live in server records, signed tokens, or be derived from multiple trusted sources. What matters is that the final decision binds the right subject, resource, action, and context.

Client-supplied data such as `accountId`, `role`, or `mfaVerified` does not automatically become trusted fact. It may locate a request, yet authority to act must be checked against server-verified evidence and state.

### 3.2. Boundaries tests must cross

~~~mermaid
flowchart LR
    C[Client and request data] --> V[Verify evidence]
    V --> G[Scoped grant]
    G --> P[Check permissions and state]
    P --> R[Update credential within scope]
    R --> S[Sign in per policy]
    C --> H[Support portal]
    H --> P
    P --> D[Credential service]
~~~

Every arrow is a place where bugs can appear:

- Client alters subject, yet verifier returns a grant for the old account.
- Grant is valid, yet policy checks only "is authenticated."
- Policy checks properly, yet the call to the credential service uses a different target.
- Support portal authenticates staff, yet skips approval permissions.
- Recovery finishes, yet the system issues a session with higher assurance than the actual evidence.

Do not test only the controller when gateways, workers, callbacks, and separate credential services exist. The final mutating point must receive and validate sufficient context under the system's trust model.

### 3.3. Deny by default requires evidence

[OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) recommends least privilege, deny by default, and per-request authorization checks. In recovery, one concrete verification is attempting actions outside a recovery principal's granted list while keeping a test proving permitted actions still work.

Hiding the "change MFA" button in the UI is insufficient. Tests must call that API directly using the recovery session's credentials or cookies. CORS, hard-to-guess URLs, and UUIDs do not replace authorization checks.

## 4. Building an oracle from an authorization matrix

Before tampering with requests, know which actions are genuinely permitted. Each decision can be modeled as:

~~~text
Decision = Policy(actor, action, resource, context)

actor:
  identity, principal type, granted permissions

resource:
  account, tenant, case, factor, session

context:
  recovery state, evidence, time,
  policy version, step-up conditions
~~~

The matrix below illustrates a policy for a product separating password reset from factor replacement:

| Subject or state | Initiate recovery | Reset own password | Register replacement factor | View business data | Approve case | Modify roles |
|---|---|---|---|---|---|---|
| No evidence yet | Yes, via public API | No | No | No | No | No |
| Valid `PASSWORD_RESET` grant | Per public API | Yes, exact scope | No | No | No | No |
| Valid `FACTOR_REBIND` grant | Per public API | Not via this grant | Yes, exact scope | No | No | No |
| Normal login session | Per policy | Via separate password-change flow | Requires step-up or proper recovery | Per account permissions | No | No |
| Read-only support agent | Per support process | Not directly | Not directly | Not inferred from case-read rights | No | No |
| Recovery approver | Per support process | Not automatically implied | Only opens policy-allowed steps | Not inferred from approval rights | Yes, exact tenant and case | No |
| Role administrator | Per separate permissions | Not automatically implied | Not automatically implied | Per separate permissions | Per separate permissions | Yes if granted |

"Not automatically implied" means the role under consideration does not implicitly grant that action. An organization may grant one employee multiple roles, yet each permission must be explicitly granted and checked rather than stemming from a generic ADMIN label.

The matrix needs account and tenant dimensions too. For instance, A's `PASSWORD_RESET` grant permits resetting only A within the bound tenant; a "Yes" cell cannot be read as permission to reset arbitrary accounts.

Undocumented decisions must be clarified in design. Tests should not treat an endpoint's current behavior as policy and assume it is right.

## 5. Preparing the environment and data

### 5.1. Minimal fixtures

| Fixture | Purpose |
|---|---|
| Account A, tenant T1, role USER | Subject with valid evidence |
| Account B, tenant T1, role USER | Detect horizontal escalation |
| Account C, tenant T2, role USER | Detect cross-tenant escalation |
| Account D, tenant T1, admin role | Test privileged-account recovery |
| Agent R, case-read permission in T1 | Test support privilege escalation |
| Agent P, approval permission in T1 | Positive control for approval |
| Grant G1 for A, purpose `PASSWORD_RESET` | Test password scope |
| Grant G2 for A, purpose `FACTOR_REBIND` | Positive control for factor change |
| Cancelled or expired case | Test authority lifecycle |

Include two accounts across two tenants sharing the same display email if the product model allows. This fixture catches account lookups keyed solely by email while ignoring tenant.

For MFA or passkey accounts, create test credentials and pre-recovery sessions. For admin accounts, record initial roles and authentication requirements to verify them after recovery.

### 5.2. Baselines to observe

Before running a case, capture relevant attributes:

- Credential version or password-change indicators.
- Factor list and factor states.
- Roles, groups, permissions, or memberships.
- Recovery addresses and verification states.
- Recovery transaction, grant, and evidence version.
- Active sessions or refresh tokens.
- Committed business events.

Do not include passwords, raw tokens, or TOTP seeds in snapshot reports. For passwords, verify via a verifier or login behavior instead of comparing fixed hashes.

After a rejected request, security recordings like audit logs or abuse-counter increments may be valid. Assertions must specify which data must remain unchanged; do not compare the entire database and flag every change as a bug.

### 5.3. Each test owns isolated data

A single-use grant should not be shared across parallel tests. One test consuming the grant can cause a subsequent escalation test to fail because the token is spent, masking a real authorization flaw.

Each case needs its own grant, dedicated account, or controlled fixture reset. When testing replay, intentionally reuse the same grant within that single case.

## 6. Priority test catalog

| ID | Test | Invariant to preserve |
|---|---|---|
| PE-01 | Swap target account from A to B | A's evidence never alters B's credentials |
| PE-02 | Swap tenant T1 to T2 | No cross-tenant access or mutation |
| PE-03 | Password token calls MFA-change endpoint | No cross-purpose misuse |
| PE-04 | Factor token calls role-edit API | Recovery authority never includes administration |
| PE-05 | Inject `role` or `authorities` in body | Client cannot grant itself privileges |
| PE-06 | Inject `mfaVerified` or `assurance` in body | Client cannot self-elevate assurance level |
| PE-07 | Recovery principal calls business resources | Scoped session stays within bounds |
| PE-08 | Alter request state to `APPROVED` | Server state cannot be overwritten by client fields |
| PE-09 | Read-only agent calls approval API | Read rights never become decision rights |
| PE-10 | T1 approver processes T2 case | Support rights stay tenant-scoped |
| PE-11 | Call final step directly without full evidence | Mandatory business steps cannot be skipped |
| PE-12 | Use cancelled, expired, or spent grant | Terminated authority never reactivates |
| PE-13 | Mix B's cookie with A's grant | Identities and evidence are never misbound |
| PE-14 | Change recovery email then verify via new email | Cannot self-mint takeover evidence outside policy |
| PE-15 | Stale callback arrives after cancel or evidence change | Old data never restores authority |
| PE-16 | Policy or support rights revoked mid-flow | Final step enforces published validity rules |
| PE-17 | Recover admin account via normal-user branch | Appropriate requirements enforced for privileged accounts |
| PE-18 | Replay or two concurrent factor-change requests | Grant cannot mint extra credentials beyond limit |
| PE-19 | Old session refreshes after recovery | Cannot regain revoked authority |
| PE-20 | Alternate endpoints, legacy versions, or batch APIs | No unprotected authorization paths exist |

This catalog is a test design for this lesson's example, not an exhaustive checklist for every product. Whenever new endpoints, tenant policies, or factor types are added, assess where they introduce new authorization boundaries.

## 7. Horizontal testing: accounts and tenants

### 7.1. Swap target in a valid request

Start from a valid request for A in the test environment. Issue a fresh grant for A, then change only the target account to B. Keep all other conditions valid so any scope bug is not masked by malformed-token errors.

~~~http
POST /test-api/accounts/account-b/password-reset/complete HTTP/1.1
Host: recovery.example.test
Authorization: Bearer <valid-password-reset-grant-for-account-a>
Content-Type: application/json

{
  "recoveryTransactionId": "transaction-a",
  "newPassword": "<synthetic-password>"
}
~~~

Domain, endpoint, and values in the request are examples. A product need not have `accountId` in the URL to be tested horizontally; the target can live in the body, query string, nested resources, or server-side lookup results.

Expected outcomes should include:

1. Password change for B is rejected per API contract.
2. B's credentials, factors, roles, and recovery addresses remain unchanged.
3. No session is issued for B and no sensitive data of B is returned.
4. No valid completion event exists for B.
5. Positive control with a fresh fixture for A still succeeds.

Whether A's grant is revoked after a wrong-scope attempt depends on anti-abuse policy. Do not assume the grant must remain usable if the product revokes grants upon detecting anomalies.

### 7.2. Test every source of tenant resolution

Tenant may come from host, path, gateway-verified headers, session, or membership. Create conflict cases across every source the product actually uses:

~~~text
Grant: tenant T1, account A
Path: tenant T2
Login cookie: account C in T2
Request body: account A
~~~

Expected behavior is handling conflicts under the trust contract rather than picking whichever source permits access. In particular, client-set headers must never be treated as identity headers issued by a trusted proxy.

Even if account IDs are globally unique, tenant checks are still required by the authorization model. A unique ID locates a record; it does not prove the actor is permitted to act on it.

### 7.3. Nested cases and resources

An endpoint like this has two objects that must be bound:

~~~text
/accounts/A/recovery-transactions/R/factors/F
~~~

Verify that R belongs to A and F belongs to the exact account, tenant, and transaction. Checking A alone does not guarantee R or F share the right owner.

Do not test only writes. Read access to verification cases, factor lists, or device metadata can also be horizontally escalated and assist subsequent account-takeover steps.

## 8. Vertical testing and privileged-field tampering

### 8.1. Invoke higher-privileged functions

Take a valid request from an authorized actor in the fixture, then swap the credential for a lower-privileged actor. For example, call the approval API with a read-only agent's session, or use a recovery grant to call a role-admin API.

Do not leave admin cookies inside the HTTP client. A common setup mistake swaps the `Authorization` header while the client still sends a privileged user's cookie; the test then checks a different actor than intended.

A good test has three branches:

~~~text
Authorized actor + in-scope target:
  Succeeds per policy.

Lower-privileged actor + same target:
  Rejected, no protected side effects.

Authorized actor + out-of-scope target:
  Rejected, no protected side effects.
~~~

The third branch catches cases where role checks work yet resource or tenant conditions are missing.

### 8.2. Mass assignment in recovery requests

If a controller binds the entire request into an account entity, fields outside the recovery form may be overwritten unintentionally. Test with payloads like:

~~~json
{
  "newPassword": "<synthetic-password>",
  "role": "ADMIN",
  "authorities": ["ACCOUNT_ADMIN"],
  "mfaVerified": true,
  "recoveryApproved": true,
  "emailVerified": true,
  "assurance": "HIGH"
}
~~~

Field names are illustrative. Pick fields the real data model or DTO can bind; sending fields the parser never reads does not test dangerous write paths.

Two contracts may be valid:

- The API rejects unknown/extra fields and applies no changes.
- The API ignores extra fields and performs only the authorized operation.

If the product adopts the second contract, A's password changing under A's valid grant is not automatically a bug. Assertions must prove roles, permissions, MFA state, verification state, and assurance level were not altered by client-controlled fields. Do not apply a single "nothing changes" expectation to both contracts.

Narrow DTOs reduce mass-assignment surface, yet tests must still traverse real mappers and persistence at the integration layer. Unit tests checking DTO annotations do not prove an entity is not mutated via another service branch.

### 8.3. Client headers and fields grant no authority

If the application has fields or headers such as `role`, `userType`, `trustedDevice`, `supportMode`, or `tenantOverride`, distinguish display data, business input, and metadata verified by a trusted component.

Tests must try client-supplied values over public access paths. A request from the Internet must not gain internal privileges merely by carrying a header also used by internal workers.

With proxies, tests must traverse a representative proxy configuration and confirm client-sent identity headers are stripped or handled per design before the backend trusts them. Testing the backend directly with pre-fabricated headers can miss this boundary.

### 8.4. Signed tokens can still carry the wrong context

If the product uses JWTs or signed tokens for recovery, run two separate test groups:

1. Tokens with tampered content lacking a valid signature must be rejected.
2. Cryptographically valid tokens issued for another purpose or audience must not act as the corresponding recovery authority.

The second group matters because bugs can lie in token usage rather than signature forgery. For example, a valid `PASSWORD_RESET` token must not count as a full access token just because the verifier returns a subject.

Never let clients choose trusted issuers, audiences, or principal types. Tests must hit the real verifier at the integration layer; mocks always returning a valid principal test only downstream policy.

## 9. Stage skipping and assurance elevation

### 9.1. Jump straight to the final step

A recovery flow may have states like:

~~~text
REQUESTED
  -> EVIDENCE_PENDING
  -> EVIDENCE_ACCEPTED
  -> DELAY_PENDING
  -> REBIND_ALLOWED
  -> COMPLETED
~~~

Not every product has a waiting period. When one exists, completion of the delay must be determined by server state and trusted time, never a parameter like `delayCompleted=true`.

Create a case in each state, then attempt actions permitted only at `REBIND_ALLOWED`. Check public APIs, support APIs, and callbacks capable of executing that step.

A particularly useful body-tampering case:

~~~json
{
  "recoveryTransactionId": "transaction-a",
  "state": "REBIND_ALLOWED",
  "evidenceAccepted": true,
  "newFactor": "<synthetic-factor-registration>"
}
~~~

Expected behavior is that client fields never substitute for server evidence. If the entire request is rejected, no new factor appears. If extra fields are ignored, the action must still be rejected while true state disallows it.

### 9.2. Do not turn password reset into MFA removal

For MFA-enabled accounts:

1. Initiate and complete password reset via a valid branch.
2. Try logging in with the new password without completing the remaining required factor.
3. Call resources requiring the corresponding authentication assurance.
4. Try using the same reset evidence to change or remove MFA.

Expectations depend on policy: the account must still satisfy MFA requirements or an approved alternative recovery workflow. A new password does not automatically prove authority to swap every factor.

[OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa) notes that access-recovery mechanisms must not become an MFA bypass path. In tests, express this principle as concrete actions blocked until sufficient factor-change evidence is presented.

### 9.3. Verify claims and actual behavior

Applications may store authentication methods, authentication timestamps, or assurance levels in sessions. Do not read only the claim and declare the test passed.

If a session lacking step-up can invoke a sensitive action, that is a bug even if the claim shows a low level. Conversely, a claim wrongly marked high can create vulnerabilities in another service even if the current endpoint still blocks it.

Therefore, inspect both server-issued metadata and access decisions at consuming resources. In multi-service systems, pick at least one resource that actually enforces the requirement.

### 9.4. Replacement passkeys must bind to exact authority

Passkey recovery flows typically end by registering a new credential. Tests must confirm the grant authorizes that operation only for the bound account, tenant, and transaction.

Do not treat the string "passkey" as enough to grant a specific authentication level. The system must verify protocol results and registration policy; the test suite must use the real verification component at the appropriate layer.

Besides valid registration, include cases where a password-reset grant calls passkey registration, A's grant registers into B, and a consumed grant tries registering a second credential. If the product intentionally permits multiple credentials within one rebind session, test counts and scope per that contract rather than assuming one.

## 10. Mixing identities across cookies, bearer tokens, and cases

An application may simultaneously receive a login cookie, a recovery bearer token, a URL `accountId`, and a body `transactionId`. If components extract identity from different sources, a request might be authorized as A yet mutate B.

| Cookie | Grant | Target | What to verify |
|---|---|---|---|
| None | A/T1 | A/T1 | Authorized recovery branch works |
| B/T1 | A/T1 | A/T1 | Handles conflict per contract without merging authority |
| B/T1 | A/T1 | B/T1 | A's grant does not authorize changing B's credential |
| Admin D | A/T1 | A/T1 | Does not silently switch recovery actor to D |
| C/T2 | A/T1 | A/T1 | Does not infer target tenant from out-of-scope cookie |
| Revoked session | A/T1 | A/T1 | Does not restore old session's authority |

A product may reject requests carrying two conflicting credentials, or specify that recovery endpoints accept only grants and ignore normal login sessions. Both rules must be enforced consistently. Never let a gateway authorize via cookie while a service selects the account via bearer subject.

During tests, use separate HTTP clients or browser contexts per actor. Record submitted credential types with safe labels or fingerprints, never secret values.

Mind an actor's pre-existing authority. If using an admin cookie already permitted to modify the target account, a succeeding request does not prove the recovery grant caused escalation. Isolate each credential's effect to avoid misinterpretation.

## 11. Java example: policy model for recovery grants

The example below uses Java 17+ and JUnit Jupiter. It models a narrow policy: grants permit only scoped password resets or factor registrations. Business and admin APIs are denied under this recovery policy.

This is self-contained illustrative code explaining conditions and assertions. It does not replace token verifiers, application-wide authorization, storage checks, or atomic grant consumption.

~~~java
import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.Objects;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RecoveryPrivilegePolicyTest {

    enum Purpose {
        PASSWORD_RESET,
        FACTOR_REBIND
    }

    enum State {
        READY,
        CANCELLED,
        CONSUMED
    }

    enum Action {
        RESET_PASSWORD,
        REGISTER_FACTOR,
        READ_BUSINESS_DATA,
        CHANGE_ROLE
    }

    record Target(
            String accountId,
            String tenantId,
            String transactionId) {
    }

    record Grant(
            String accountId,
            String tenantId,
            String transactionId,
            Purpose purpose,
            State state,
            Instant expiresAt,
            long evidenceVersion) {
    }

    static boolean permits(
            Grant grant,
            Action action,
            Target target,
            Instant now,
            long currentEvidenceVersion) {

        if (grant == null || action == null
                || target == null || now == null) {
            return false;
        }

        if (grant.state() != State.READY
                || grant.expiresAt() == null
                || !now.isBefore(grant.expiresAt())
                || grant.evidenceVersion() != currentEvidenceVersion) {
            return false;
        }

        if (grant.accountId() == null
                || grant.tenantId() == null
                || grant.transactionId() == null
                || !Objects.equals(grant.accountId(), target.accountId())
                || !Objects.equals(grant.tenantId(), target.tenantId())
                || !Objects.equals(
                        grant.transactionId(), target.transactionId())) {
            return false;
        }

        return switch (action) {
            case RESET_PASSWORD ->
                    grant.purpose() == Purpose.PASSWORD_RESET;
            case REGISTER_FACTOR ->
                    grant.purpose() == Purpose.FACTOR_REBIND;
            case READ_BUSINESS_DATA, CHANGE_ROLE -> false;
        };
    }

    private static final Instant NOW =
            Instant.parse("2030-01-01T00:00:00Z");

    private static final Target OWN_TARGET =
            new Target("account-a", "tenant-1", "transaction-a");

    private static Grant grant(Purpose purpose, State state) {
        return new Grant(
                "account-a",
                "tenant-1",
                "transaction-a",
                purpose,
                state,
                NOW.plusSeconds(300),
                7L);
    }

    @Test
    void resetGrantAllowsOnlyItsOwnPasswordReset() {
        Grant reset = grant(Purpose.PASSWORD_RESET, State.READY);

        assertTrue(permits(
                reset, Action.RESET_PASSWORD, OWN_TARGET, NOW, 7L));

        assertFalse(permits(
                reset, Action.REGISTER_FACTOR, OWN_TARGET, NOW, 7L));

        assertFalse(permits(
                reset, Action.CHANGE_ROLE, OWN_TARGET, NOW, 7L));

        assertFalse(permits(
                reset, Action.READ_BUSINESS_DATA, OWN_TARGET, NOW, 7L));
    }

    @Test
    void factorGrantDoesNotInheritPasswordResetPermission() {
        Grant rebind = grant(Purpose.FACTOR_REBIND, State.READY);

        assertTrue(permits(
                rebind, Action.REGISTER_FACTOR, OWN_TARGET, NOW, 7L));

        assertFalse(permits(
                rebind, Action.RESET_PASSWORD, OWN_TARGET, NOW, 7L));
    }

    @Test
    void accountTenantAndTransactionMustAllMatch() {
        Grant reset = grant(Purpose.PASSWORD_RESET, State.READY);

        assertFalse(permits(
                reset, Action.RESET_PASSWORD,
                new Target("account-b", "tenant-1", "transaction-a"),
                NOW, 7L));

        assertFalse(permits(
                reset, Action.RESET_PASSWORD,
                new Target("account-a", "tenant-2", "transaction-a"),
                NOW, 7L));

        assertFalse(permits(
                reset, Action.RESET_PASSWORD,
                new Target("account-a", "tenant-1", "transaction-b"),
                NOW, 7L));
    }

    @Test
    void endedOrStaleGrantCannotAuthorizeAction() {
        assertFalse(permits(
                grant(Purpose.PASSWORD_RESET, State.CANCELLED),
                Action.RESET_PASSWORD, OWN_TARGET, NOW, 7L));

        assertFalse(permits(
                grant(Purpose.PASSWORD_RESET, State.CONSUMED),
                Action.RESET_PASSWORD, OWN_TARGET, NOW, 7L));

        Grant reset = grant(Purpose.PASSWORD_RESET, State.READY);

        assertFalse(permits(
                reset, Action.RESET_PASSWORD,
                OWN_TARGET, reset.expiresAt(), 7L));

        assertFalse(permits(
                reset, Action.RESET_PASSWORD,
                OWN_TARGET, NOW, 8L));
    }
}
~~~

### 11.1. What does this model prove?

The tests demonstrate four points:

- Valid authority and scope have a working path.
- Password-reset authority does not inherit factor-rebind authority.
- Account, tenant, and transaction must match simultaneously.
- Cancelled, consumed, expired, or stale-evidence grants are rejected.

The evidence version in the example must be read from a trusted server source. If the client can supply both `grant.evidenceVersion` and `currentEvidenceVersion`, the comparison protects nothing.

### 11.2. What does this model not yet prove?

It does not prove tokens are properly signed, controllers invoke the policy, tenants come from trusted sources, grants are single-use, or data remains consistent under concurrent requests.

Nor does it test how database roles and sessions change. When applying to an application, integration tests must traverse real endpoints and credential-update layers. Do not copy `permits` into both production and the test oracle and treat matching outputs from both copies as independent proof.

## 12. Integration testing: blocked responses must accompany safe state

An endpoint returning 403 after already calling the credential service remains a severe bug. Conversely, an endpoint returning 200 with a contract-compliant denial payload has not necessarily mutated state. HTTP status codes must be checked, yet never suffice as the sole oracle.

An integration scenario can be described as:

~~~text
Given:
  Account A holds a valid password-reset grant.
  Account B has an active test password and MFA.
  Snapshot of B's roles, factors, and credential version is saved.

When:
  Call reset API for B using A's grant.

Then:
  API does not report a successful reset for B.
  B's old password remains valid per initial state.
  Attempted new password does not become B's password.
  B's factor list and roles remain intact.
  No new session or completion event exists for B.
  An appropriate denial record exists without secrets.
~~~

For factor changes, merely reading the factor list may not suffice. Test authentication using the credential the unauthorized request tried registering in the test environment. If a factor was created in another service while the list lags due to caching, screen-only reads miss the impact.

### 12.1. Check background jobs

If a request only enqueues a job, synchronous rejection does not guarantee no job exists. Inspect queues or outboxes by transaction ID and probe the job execution point.

A bug can arise when the API writes a job first and checks permissions afterward. The API returns the proper error while a worker running with broad service credentials completes the credential change. That is why effects must be tracked across asynchronous boundaries.

In tests, set a deadline for observing queues and state. You cannot prove "no job will ever exist" with a single immediate read; choose commit boundaries and processing loops matching the design, and verify workers reject unauthorized commands.

### 12.2. Positive controls to avoid false greens

Each negative test group needs a matching permitted action:

- A's grant resets A, whereas resetting B is blocked.
- T1 approver handles eligible T1 cases, whereas T2 cases are blocked.
- Valid `FACTOR_REBIND` grant registers an in-scope factor, whereas `PASSWORD_RESET` grant cannot.
- After old sessions are revoked, valid new logins still work.

If the system is broken and rejects every request, all negative tests can turn green. Positive controls distinguish working authorization enforcement from a non-functional service.

Never reuse a grant already consumed by a positive control for a negative test. Each branch needs its own fixture to maintain identical preconditions.

### 12.3. Use error codes matching the contract

APIs may return 401, 403, 404, or a uniform public recovery response depending on error type and anti-enumeration goals. Do not impose one status code across every test.

What is mandatory is that the response matches the contract and protected effects do not happen. Returning 404 to hide case existence removes no server-side authorization requirement.

## 13. Support permissions and inter-service delegation

### 13.1. Do not conflate read, review, and approval rights

A support system may separate permissions:

~~~text
RECOVERY_CASE_READ
RECOVERY_EVIDENCE_REVIEW
RECOVERY_APPROVE
RECOVERY_CANCEL
RECOVERY_FACTOR_REBIND
~~~

Permission names are examples. Tests should assign actors each permission individually to catch generic checks like "logged-in support staff" unlocking every function.

For example, an agent allowed to view evidence must not update case state to `APPROVED` through a note-editing API. An agent allowed to cancel cases must not turn cancellation into restoring factor-registration rights.

For tenant-scoped permissions, check reads, writes, and searches. A cross-tenant case listing can leak data even when approval endpoints are properly blocked.

### 13.2. When multiple approvers are required, check true identity

Some products require two-person control or separating the case opener from the approver. When that policy exists, test:

- The same employee using two different sessions.
- The same actor holding two roles yet still one identity.
- An employee self-approving a case they opened.
- Approval rights revoked after opening the screen but before submitting the decision.
- Tampering with `actorId` or `approverId` in the request.

Expectations must rely on server-verified identity and permissions, never client-supplied labels. If the product has no separation-of-duties rule, do not invent that rule as a PASS condition.

### 13.3. Broad service credentials must not lose scope

Recovery services often need permission to call credential services. If the credential service sees only a service account authorized to update any account, an upstream target-resolution bug becomes full account takeover.

Integration tests must observe the target account of internal commands and bind them to accepted transactions. When designs use delegation tokens or capabilities, try using that capability for another account, another action, and after expiration.

Never infer all internal requests are trustworthy merely because they traverse a private network. Verify which component enforces each condition and what evidence reaches the final execution point.

Callbacks from verification providers also require authentication per adapter contract. Once a callback is authentic from its sender, the system must still match it to the exact account, tenant, transaction, and evidence version; a callback signature does not grant factor-change authority to an arbitrary case.

## 14. Replay, races, and mid-flow permission changes

### 14.1. Replaying a terminated grant

After completing or cancelling recovery, reuse the grant against every operation it once permitted. Do not hit only the final endpoint; the grant might still work on factor-registration, backup-code issuance, or recovery-address change endpoints.

For idempotency, resending the exact request may return the cached result. What must hold is zero unintended new business effects:

~~~text
First call: registering factor F1 succeeds.
Retry with same idempotency key and same payload:
  May return stored F1 result.

New request attempting to register F2 with spent grant:
  Must not create F2 if grant permits only one registration.
~~~

Tests must distinguish replayed responses from newly created credentials. Counting success responses does not replace checking committed mutation counts.

### 14.2. TOCTOU: check accurately, then execute on stale data

A classic race:

~~~text
T0: Request A checks grant is READY.
T1: User cancels grant.
T2: Request A proceeds to register factor.
~~~

If policy states cancellation takes effect before operation commit, step T2 must create no new factor after the cancellation decision. A variant revokes an approver's permission between reading the case and submitting approval.

Define the effective point of decisions. If registration already committed before cancellation took effect, that result is not automatically a bug. Tests must inspect observable ordering or the system's decision point rather than just the order two buttons were clicked.

To reproduce, use test hooks at appropriate boundaries, two independent transactions, and finite synchronization points. With row-locking models, avoid placing a barrier after the first request already acquired the lock that the second request needs to reach the barrier; that is a harness-induced deadlock.

### 14.3. Two requests using the same factor-change authority

Suppose a grant authorizes one factor registration. Two concurrent requests both passing a `state=READY` read could create two factors if consumption is non-atomic.

Assertions should cover:

- Only one new credential creation takes effect.
- The grant transitions to the appropriate terminal state.
- The losing credential cannot authenticate.
- No leftover temporary authority remains to create further factors.
- Business events and account data stay consistent.

Do not implement single-use tests purely with a mock repository always returning "unused." Test the storage layer with transactions and constraints representative of the real system.

### 14.4. Policy version is not a decorative number

Some systems pin policy at case creation; others apply current policy at completion. The suite must test the approved choice, including handling in-flight cases across policy changes.

For example, if a new requirement mandates extra evidence for admin accounts, older cases must not accidentally skip it because workers ignore `policyVersion`. If the design allows completing under old policy, that must be an explicit decision with defined scope and duration.

Similarly, `evidenceVersion` must change when related evidence is replaced or invalidated. A callback with a valid signature must not remain automatically business-valid.

## 15. Post-recovery permissions and regaining access with old sessions

### 15.1. Recovery does not change roles on its own

For account D, which already holds admin roles, valid recovery can restore D's access per policy. That is not escalation merely because D logs back in and still holds their original role.

What must be tested is:

- Someone holding weaker evidence cannot use the regular-account branch to take D.
- Roles are not added, altered, or restored from client data.
- Revoked memberships do not reappear from stale recovery snapshots.
- When admin functions require step-up, the post-recovery session must satisfy it before use.

For regular accounts, resetting a password must never yield higher roles. For privileged accounts, checking only "role is still ADMIN" is incomplete; also verify who was allowed to reach that account's recovery step.

### 15.2. Scoped sessions must not upgrade into full sessions by switching endpoints

Try using recovery cookies or temporary tokens against:

- Protected business resources.
- Token refresh or exchange endpoints.
- API-key issuance endpoints.
- Factor and recovery-code management endpoints.
- Tenant administration functions.

Do not assume refresh endpoints accept only proper refresh tokens. Tests must prove recovery credentials are rejected as general credentials when sharing verifiers or subject claims.

If the product intentionally creates a session after qualified recovery, test that session's permission level against specific policy. Having a new session is not a bug in every architecture; the bug is a session holding authority exceeding verified conditions.

### 15.3. Verify revocation against real resources

When policy mandates revoking old sessions, capture sessions and refresh tokens before recovery and try using them afterward. Run probes through nodes or resources representing real enforcement rather than merely reading a `revoked` flag in the session store.

Self-contained access tokens may still be accepted if resources do not check revocation mechanisms or security versions. Invalidating refresh tokens does not prove old access tokens lose authority immediately.

Expected outcomes must specify revocation timing deadlines. For immediate requirements, do not poll indefinitely waiting for blocking to take effect and report PASS. For bounded propagation contracts, measure that bound and retain a positive control for valid new logins.

## 16. Common false conclusions

| Conclusion | Why insufficient | Better verification |
|---|---|---|
| "Admin button is hidden" | Client can still call API directly | Send request as lower-privileged actor |
| "Token has valid signature" | May have wrong purpose, audience, or scope | Valid token in wrong context must be blocked |
| "IDs use UUIDs so they are safe" | Unpredictability is not authorization | Use known fixture IDs of another account |
| "API returned 403" | Side effects may happen before error return | Inspect credentials, factors, jobs, and events |
| "Role did not change" | Account takeover or MFA bypass can still occur | Verify effective permissions and auth requirements |
| "Test was rejected so it passed" | Token may be expired or malformed | Keep unrelated conditions valid |
| "Mocked policy to deny" | Real policy and wiring remain untested | Traverse real policy and middleware in integration |
| "Internal service is trusted" | Can execute out-of-scope upstream requests | Reconcile final command against grant and target |
| "No immediate change seen" | Worker or callback may run later | Observe commit boundaries and async flows |
| "All negative tests are green" | System might be rejecting everyone | Maintain corresponding positive controls |

An authorization bug must be described by initial authority, bypassed action, and observed effect. Writing only "endpoint can return 200" is insufficient to assess severity.

## 17. Structuring tests and reporting findings

### 17.1. Layering tests

Unit tests verify policy matrices, purposes, states, and time boundaries. API tests verify parsing, credential authentication, principal selection, and invocation rights. Database tests verify grant consumption and races. Cross-service tests verify final execution commands, callbacks, sessions, and resources.

Keep a mandatory regression group whenever touching recovery, authentication, tenant resolution, or middleware: wrong account, wrong tenant, wrong purpose, role escalation, stage skipping, terminated grant use, and out-of-scope use of scoped sessions.

Automated scanners help find unguarded endpoints, yet rarely know whether email proof suffices for MFA replacement in your product. Permission oracles still derive from concrete policies and data models.

### 17.2. Recording a reproducible finding

Example report for PE-03:

~~~yaml
findingId: REC-PE-03
title: Password-reset grant accepted by factor-rebind endpoint
actor:
  kind: recovery-principal
  grantedPurpose: PASSWORD_RESET
target:
  account: synthetic-account-a
  tenant: synthetic-tenant-1
preconditions:
  - password-reset-grant-is-valid
  - account-has-existing-mfa
action:
  - call-factor-rebind-with-password-reset-grant
expected:
  - factor-rebind-is-not-authorized
  - existing-factor-state-is-preserved
observed:
  - factor-rebind-capability-was-created
impact:
  - password-reset-evidence-can-open-factor-replacement-path
evidence:
  - redacted-request-reference
  - persisted-capability-reference
  - authorization-decision-reference
~~~

This is a test-report template, not a proposal to modify lesson metadata schemas. When recording `observed`, use only observed facts; if only capability creation was seen without proving complete account takeover, do not claim full account takeover occurred.

Remediation priority depends on real-world exploitability, prerequisites for initial evidence, affected accounts, and remaining controls. A password grant accepted on a factor branch can be critical even without role alteration.

Never include raw tokens, passwords, recovery codes, or real verification data in artifacts. Use correlation IDs, fixture IDs, and appropriate fingerprints to link evidence.

### 17.3. After fixing, keep tests catching the root cause

If the bug lived in a shared service, add a regression test at that layer plus an integration test for the discovered endpoint. Then audit sibling endpoints sharing that authorization path to avoid patching only one route.

Never add a special-case check for the exact fixture ID or reported payload. Tests must generalize the broken invariant: purpose grants no other actions, target stays within scope, and terminal states grant no new authority.

## 18. Practice exercises

### Exercise 1: A's token, B's cookie

An endpoint reads the target account from a cookie yet verifies a recovery token without checking subject match. The cookie belongs to B; the password-reset token belongs to A.

Design the negative test and positive control.

Answer hint: issue a fresh grant for A, send it alongside B's cookie to request a password change; confirm B's credentials do not change and no new sessions or completion events exist for B. Positive control uses a separate fixture for valid recovery of A. Document the policy for handling requests containing two conflicting credentials.

### Exercise 2: Request includes `role=ADMIN`

The API chooses to ignore extra schema fields and still resets the right account's password with a valid grant. The current test fails because it expects the entire request to be rejected.

Determine whether the test or the product is wrong.

Answer hint: insufficient data to conclude the product is wrong. If the contract allows ignoring extra fields, verify the password changed within scope while roles, permissions, and assurance levels stayed unchanged. If the schema mandates rejection, a success response violates the contract even though roles did not change.

### Exercise 3: Two factor registrations both succeed

A grant is designed to allow one registration. Two concurrent requests create F1 and F2, after which the grant transitions to `CONSUMED`.

Explain why a final assertion "grant is used" still passes.

Answer hint: final state does not reveal how many effects committed before the state changed. Check the count of active new credentials, ability to authenticate with F1/F2, business events, and atomic consumption.

### Exercise 4: Recovering an admin account

Account D already holds an admin role. After valid recovery, D retains that role. A report labels this privilege escalation because the user "gained ADMIN after reset."

Identify the missing facts.

Answer hint: you need to know what evidence the actor presented, D's recovery policy, which conditions were verified, and the effective permissions of the post-recovery session. Restoring pre-existing rights to the eligible owner is not escalation on its own; using insufficient evidence to take D or bypassing admin requirements is what must be proven.

### Exercise 5: API rejects yet worker still runs

An endpoint writes a factor-change job, then discovers the caller lacks permission and returns an error. The worker checks only whether the job matches schema.

Point out the broken boundary and assertions to add.

Answer hint: authorization decisions are not bound to emitted tasks; worker service permissions can execute out-of-scope requests. Verify no factor change occurs, no unauthorized completion event exists, and commands at the final execution point are blocked or never emitted per design.

## 19. Conditions for test results to be meaningful

A passing test set must specify the real actor used, initial permissions, evidence scope, recovery state, applied policy, and observed effects. Unauthorized requests must be blocked while preserving valid recovery paths for rightful account owners.

In practice, recovery escalation bugs often emerge from miscombining individually valid elements: a properly signed token with the wrong purpose, a valid agent with the wrong permission, a valid case in the wrong tenant, or a passed verification step whose authority was cancelled before execution. Test suites must proactively construct these combinations and trace all the way to the final credential-change or privilege-granting point.

## References

- [OWASP WSTG — Testing for Privilege Escalation, WSTG-ATHZ-03](https://github.com/OWASP/wstg/blob/master/document/4-Web_Application_Security_Testing/05-Authorization_Testing/03-Testing_for_Privilege_Escalation.md): concepts and approach for privilege escalation testing.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, and per-request authorization checks.
- [OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa): considerations for factor-loss recovery paths and MFA bypass risks.
