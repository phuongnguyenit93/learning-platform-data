# Testing Failure Paths

## Learning objectives

After this lesson, you can:

1. Describe **failure paths** within a business flow and pinpoint trust boundaries vulnerable when dependencies fail.
2. Define **security invariants** that must hold across timeouts, malformed data, disconnects, partial recovery, and concurrent requests.
3. Design **negative tests** and controlled **fault injection** across authorization, login sessions, data transactions, queues, and storage.
4. Verify that the system **grants no implicit permissions, leaks no data, causes no unauthorized effects**, and emits proper operational telemetry on failure.
5. Evaluate trade-offs between availability and **fail secure** requirements before permitting any fallback or degraded mode.

## 1. Why must we test unsuccessful runs?

Most functional tests start with happy paths: users log in, the authorization service replies, the database works, and messages process once. In reality, failures hit right when security decisions are being made:

- The authorization service fails to reply within the allowed budget.
- A token expires between request intake and worker execution.
- A cache holds stale authorization decisions.
- A component returns incomplete, invalid, or version-incompatible data.
- The DB commits successfully yet enqueuing the message fails.
- A worker receives a previously processed message; report upload is incomplete yet a URL was sent.
- The logger or audit service suffers an outage.
- A deployment omits critical configuration and the app tries booting with fallback values.

All of these are **failure paths**. They are tested far less often than happy paths, yet expose hidden security assumptions baked into designs.

**Fail secure** means the system honors critical security constraints when a step fails. It does not require halting every feature on error. For instance, an authorization outage may force private data exports to stop while public information pages keep serving normally.

A classic example:

```python
# WRONG PATTERN: authorization check error turns into granted access
def can_export(user, tenant_id, policy_client):
    try:
        return policy_client.check(user, tenant_id, "export")
    except TimeoutError:
        return True
```

If the authorization service stops responding, `return True` turns an infrastructure outage into an access-control bypass. Happy-path code may look flawless, yet **the failure branch** breaks policy.

## 2. Three concepts to frame test expectations

| Concept | Meaning | Example |
|---|---|---|
| **Fault** | Event causing a component not to operate as designed. | Packet loss, connection refused, expired secret, malformed data. |
| **Failure** | System fails to complete a function per contract. | Unable to generate report, unable to verify permission, operation returns error. |
| **Security invariant** | Condition that must remain true whether the system succeeds or fails. | Tenant A users receive zero tenant B data; without permission proof, export does not run. |

When writing tests, do not merely ask "did the API return an error?" Ask more thoroughly: **"When this fault occurs, which security invariant must continue holding and what evidence confirms it?"**

For instance, `HTTP 503` proves nothing if the API already pushed an export job to the queue before returning the error. Sensitive effects could then continue after the client saw a failure response.

### Invariants to define upfront

For a *multi-tenant* ordering system, a team might establish these invariants:

- **Access rights:** only subjects authenticated and authorized for the action/resource execute sensitive operations.
- **Tenant isolation:** even if queries, caches, queues, or workers fail, zero other-tenant data is returned or written to export files.
- **No pre-verification effects:** zero jobs created, zero state transitions, and zero download URLs issued before authorization succeeds.
- **Secrets:** tokens, passwords, private keys, and sensitive infrastructure details never appear in responses or logs outside protected scopes.
- **Consistency:** partial failures never leave corrupted state or trigger unauthorized duplicate effects.
- **Permission-accurate recovery:** retries, failovers, and delayed processing never resurrect revoked rights or widen rights beyond the original request.

These invariants become **acceptance criteria**. Tailor them specifically to each system, data sensitivity, and operational model.

## 3. Mapping failure paths across trust boundaries

Consider a report export flow:

```mermaid
flowchart LR
    U["User"] -->|"Export request"| A["Report API"]
    A -->|"Check permission"| P["Policy service"]
    A -->|"Enqueue job"| Q[("Queue")]
    Q --> W["Report worker"]
    W --> D[("Database")]
    W --> S[("Private file store")]
    A --> C[("Permission cache")]
    W --> L["Audit / monitoring"]
```

Boundaries to examine:

1. **Client → API:** requests may omit tokens, carry invalid tokens, target another tenant, or replay repeatedly.
2. **API → Policy service:** calls may time out, error, return `deny`, return invalid payloads, or answer late after the client disconnected.
3. **API → Cache:** cached decisions may be absent, expired, or older than a revocation event.
4. **API → Queue:** enqueuing may fail, duplicate, or succeed without the sender receiving confirmation.
5. **Queue → Worker:** messages may redeliver, arrive out of order, or lack security context.
6. **Worker → Database:** queries may fail mid-way; tenant context may leak across pooled connections.
7. **Worker → Object storage:** uploads may complete partially; metadata or ACLs may be misconfigured.
8. **Worker → Audit:** event writes may fail or lag; know which actions require durable auditing.

A **trust boundary** is where a component must re-verify assumptions about provenance, identity, permissions, or integrity. Passing through a gateway does not automatically grant object-level rights. Messages arriving from a queue are also not inherently valid if other actors can push to that queue.

### From diagram to failure matrix

| Fault injection point | Unsafe behavior to prevent | Test expectation |
|---|---|---|
| Policy service timeout | Allowing because "unable to check" | Zero sensitive jobs created; appropriate error returned. |
| Policy returns `null` or malformed structure | Interpreting as `allow` | Operation rejected; valid error telemetry recorded. |
| Cache holds revoked permission | Reusing old permissions indefinitely | Respects designed freshness policy and revocation mechanisms. |
| DB missing tenant context | Querying without tenant filter | Query fails safely or returns empty data. |
| Queue delivers message twice | Exporting same resource twice, sending two URLs | Idempotent handling scoped by user/tenant and job key. |
| Object storage upload interrupted | Publishing incomplete or unprotected files | No URL published; invalid artifacts deleted/revoked. |
| Audit pipeline fails | Privileged action runs untraceably when auditing is mandatory | Applies defined fail-secure policy for that operation. |

## 4. Designing tests around invariants, not error messages

A strong test case has four parts:

1. **Pre-failure state:** user identity, permissions, target resource, current data, queues/jobs, and config.
2. **Injected fault:** where the timeout happens, exact malformed response, when connection drops, whether keys revoke before or after a step.
3. **Externally visible output:** HTTP status, message, payload, or user-observable behavior.
4. **Post-failure state:** DB mutations, emitted messages, created files, granted roles, logs/audits, and cross-tenant impact.

In security testing, **post-failure state** often matters more than the status code. A `500` or `503` error may be completely acceptable so long as the system executed zero unauthorized actions.

### Test design framework

| Test case element | Example |
|---|---|
| **Invariant** | Never generate reports without verifying tenant export permission. |
| **Fault point** | Policy service unresponsive within allowed budget. |
| **Precondition** | User A requests tenant A report; queue initially empty. |
| **Action** | Call `POST /exports`, simulating timeout during authorization. |
| **Functional expectation** | API returns transient error, e.g., `503`; client can retry per policy. |
| **Security expectation** | Zero new messages, jobs, files, or access URLs; no default `allow`. |
| **Evidence** | Queue spy/mock, test DB query, file store check, and secret-scrubbed logs. |

HTTP `403` typically signals **confirmed lack of permission**; `503` can signal **unable to decide because a dependency failed**. They differ operationally, yet both must **execute zero sensitive operations**.

## 5. Test example: policy service unresponsive

The Python example below shows how to decouple **authorization decisions** from **business side effects**. `check_permission` is injected as a dependency so tests can deliberately trigger failures. The service must never turn exceptions into `allow`.

```python
from dataclasses import dataclass
from typing import Callable, Protocol


class AccessDenied(Exception):
    pass


class AuthorizationUnavailable(Exception):
    pass


@dataclass(frozen=True)
class ExportRequest:
    user_id: str
    tenant_id: str
    report_id: str


class JobQueue(Protocol):
    def enqueue_export(self, request: ExportRequest) -> None: ...


PolicyCheck = Callable[[str, str, str], bool]


def request_export(
    request: ExportRequest,
    check_permission: PolicyCheck,
    queue: JobQueue,
) -> None:
    if not request.user_id or not request.tenant_id or not request.report_id:
        raise AccessDenied("Missing identity or resource scope")

    try:
        allowed = check_permission(
            request.user_id,
            request.tenant_id,
            "reports:export",
        )
    except (TimeoutError, ConnectionError) as exc:
        raise AuthorizationUnavailable("Policy service unavailable") from exc

    # Only bool True counts as permitted.
    # False, None, 1, or unexpected results grant no access.
    if allowed is not True:
        raise AccessDenied("Export not authorized")

    # Side effects execute ONLY AFTER authorization succeeds.
    queue.enqueue_export(request)
```

No live broken service is required to test this branch. Use `unittest.mock` for deterministic fault scenarios:

```python
import unittest
from unittest.mock import Mock


class ExportSecurityTests(unittest.TestCase):
    def setUp(self):
        self.req = ExportRequest(
            user_id="user-a",
            tenant_id="tenant-a",
            report_id="report-123",
        )
        self.queue = Mock()

    def test_explicit_deny_never_queues_job(self):
        with self.assertRaises(AccessDenied):
            request_export(self.req, lambda *_: False, self.queue)
        self.queue.enqueue_export.assert_not_called()

    def test_policy_timeout_never_queues_job(self):
        def unavailable(*_):
            raise TimeoutError("simulated timeout")

        with self.assertRaises(AuthorizationUnavailable):
            request_export(self.req, unavailable, self.queue)
        self.queue.enqueue_export.assert_not_called()

    def test_malformed_decision_never_queues_job(self):
        # Any response other than bool True grants no permission.
        with self.assertRaises(AccessDenied):
            request_export(self.req, lambda *_: None, self.queue)
        self.queue.enqueue_export.assert_not_called()

    def test_missing_scope_never_calls_policy_or_queue(self):
        bad_req = ExportRequest("user-a", "", "report-123")
        policy = Mock(return_value=True)
        with self.assertRaises(AccessDenied):
            request_export(bad_req, policy, self.queue)
        policy.assert_not_called()
        self.queue.enqueue_export.assert_not_called()

    def test_allowed_request_queues_once(self):
        request_export(self.req, lambda *_: True, self.queue)
        self.queue.enqueue_export.assert_called_once_with(self.req)
```

Both snippets belong to the same module when executed; the first holds application code and the second holds tests. They demonstrate only decision boundaries and effect ordering, not a full production system.

**What the example leaves unaddressed:**

- `check_permission` must query an authoritative policy source with finite timeouts and authenticated transport; the example sets up no network or service auth.
- `user_id`, `tenant_id`, and `report_id` must come from verified sources; never build `ExportRequest` straight from client params and treat them as permission proof.
- Tenant-level permission alone may not suffice for specific reports. Real services need resource- and action-level bindings.
- If `enqueue_export` fails, transactions/outbox and idempotency are needed; the unit tests above do not verify those guarantees.
- Exceptions beyond the two caught types propagate to the global error handler. That handler must likewise avoid creating jobs, leaking secrets, or retrying with elevated privileges.

**Core testing takeaway:** always assert both request rejection **and** absence of unauthorized side effects. Asserting the exception alone is insufficient if `enqueue_export` ran earlier.

## 6. Testing ambiguous authorization outcomes

Access decisions are not strictly `allow` and `deny`. At runtime, systems can observe:

- `ALLOW`: authoritative source validated successfully and permitted the action/resource.
- `DENY`: authoritative source validated successfully and denied.
- `UNKNOWN`: insufficient data or invalid response.
- `UNAVAILABLE`: unable to obtain a decision due to timeout, disconnect, or infrastructure error.

Although applications may map `UNKNOWN` and `UNAVAILABLE` to different HTTP codes, neither **is `ALLOW`**. That is the central invariant of fail-secure testing.

```mermaid
flowchart TD
    A["Sensitive operation request"] --> B{"Identity & scope valid?"}
    B -- "No" --> Z["Execute zero side effects"]
    B -- "Yes" --> C{"Authorization result"}
    C -- "ALLOW" --> D["Execute within granted scope"]
    C -- "DENY" --> Z
    C -- "UNKNOWN" --> Z
    C -- "UNAVAILABLE" --> Z
    D --> E["Verify postconditions and audit"]
```

### Beware of permission decision caching

When the policy service fails, caching is an architectural option with trade-offs. A cached `ALLOW` can become invalid once permissions are revoked or tenants change. If a design caches permissions, specify:

1. **Cache key:** bound to exact identity, tenant, action, resource, and policy version; never by `userId` alone.
2. **Freshness:** TTL, token expiration, and cache-invalidation on permission changes.
3. **Risk tier:** low-sensitivity reads differ from bulk data exports, money transfers, or admin grants.
4. **Failure mode:** is using cached decisions allowed when the policy source is unavailable; for how long; based on what evidence?
5. **Evidence:** tests for permission revocation, cache expiration, cross-tenant caches, and policy connection outages.

**Never assume "cached once" is enough**. Without explicit freshness and revocation policies, safe behavior for sensitive operations is rejecting whenever live permissions cannot be verified.

## 7. Testing partial failures and asynchronous effects

Multi-step operations can fail after already causing side effects. Therefore, intermediate states must be tested.

### 7.1. When job creation and DB updates are not simultaneous

Suppose an API runs:

1. Persist `EXPORT_REQUESTED` in the DB.
2. Push message to the queue.
3. Return `202 Accepted`.

If step 1 succeeds and step 2 fails, the system may strand an orphaned job. If step 2 succeeds and the API loses connectivity before receiving ACK, the client may retry and spawn two jobs. **Authorization denial must precede all of these steps**, yet checking upfront alone does not protect consistency.

Common design techniques include transactions, **transactional outbox**, idempotency keys, worker deduplication, and orphaned-job recovery. Choose them to fit real data models and transaction boundaries.

| Injected fault | What to verify |
|---|---|
| DB disconnect before commit | No unexpected jobs or permissions appear. |
| DB commit succeeds yet message publish fails | Reliable retry or state recovery exists; no silent job loss. |
| Queue delivers two copies of same message | Worker causes no unauthorized duplicate effects. |
| Worker fails mid-file generation | Incomplete artifacts receive no view rights or published URLs. |
| Worker completes yet ACK drops | Reprocessing alters neither recipient scope nor public visibility. |
| Client retries after timeout | Task preserves original subject/tenant and properly scoped idempotency key. |

**Idempotency does not mean permitting unbounded operations.** Idempotency keys must bind to the exact user/tenant, action, and payload per design; a globally shared unscoped key could return one tenant's result to another tenant.

### 7.2. Failures during export file generation

A report is not released when upload finishes only halfway. Architectures can use private staging zones, checksums, completion verification, and only then transition status to accessible. Access must be restricted to granted users/tenants with reasonable lifetimes and revocation support.

Tests must simulate failed uploads, missing metadata, failed state transitions, expired links, and re-run jobs. Expected result: **zero download paths to unverified or cross-tenant files**.

### 7.3. Permissions change between queueing and execution

A user holds permission to enqueue a job at 10:00, then loses permission at 10:01; the worker runs at 10:05. Architects must specify **whether enqueue-time permission suffices or permissions must be re-checked at execution and download time**.

For sensitive reports, designs may mandate re-checking before export or when issuing download links. Another design issues short-lived, scoped, time-bounded job authorizations. Either way, tests must target the exact revocation window and verify enforcement of the stated policy.

## 8. Failure categories required in a test suite

Rather than merely "pulling the network plug," cover at least six scenario groups:

| Failure group | Typical cases | Security expectation |
|---|---|---|
| **Invalid inputs** | Missing fields, wrong types, out-of-bounds values, wrong-tenant IDs | Never fall back to privilege-elevating defaults; block before sensitive processing. |
| **Identity and permissions** | Expired tokens, bad signatures, revoked keys, policy source timeouts | Never grant access by guesswork or error states. |
| **Dependencies and network** | DNS errors, TLS errors, timeouts, connection resets, delayed replies | Never downgrade to weaker channels or skip verification. |
| **State and consistency** | Partial writes, retries, duplicate messages, race conditions | Prevent out-of-scope effects, data leaks, or unauthorized duplicate transactions. |
| **Config and startup** | Missing secrets, missing policies, bad config, invalid flags | Never use default credentials or enable sensitive features via misconfiguration. |
| **Observability and recovery** | Log/audit failures, failovers, backup restores, service restarts | Leak no secrets; never resurrect revoked rights or skip mandatory audits. |

For resilient systems, include combined faults: e.g., *policy service times out while cache is expired*, or *worker retries after permission revocation*. Single faults may pass while two simultaneous faults expose unexpected paths.

## 9. Testing techniques and where to apply them

### 9.1. Dependency-controlled unit tests

Use fakes, spies, or mocks to return `deny`, `unknown`, `timeout`, exceptions, and malformed payloads. Strengths: fast, repeatable, verifies "check permission before side effects" ordering.

Limitations: mocks cannot verify network configs, real tokens, transactions, or infrastructure permission policies.

### 9.2. Integration tests against real or near-real services

Connect the API to test databases, queues, policy engines, and secret managers. Inject faults at controllable boundaries, then inspect real downstream state.

Examples:

- Run the API against a stubbed policy service returning `503` or artificial delay; confirm queues and DB stay untouched.
- Use the application DB role to attempt reading another tenant's data when tenant context variables are missing.
- Revoke a test token before a worker picks up its message; verify behavior matches execution-time permission policy.
- Block a required network connection in staging; confirm no fallback to unauthenticated protocols occurs.

### 9.3. Contract tests

Service contracts must cover not only happy results, but `DENY`, `UNAVAILABLE`, malformed structures, and timeouts. Contract tests catch policy service updates changing response formats in ways clients misread as `allow`.

### 9.4. Controlled fault injection and chaos testing

Inject faults at defined boundaries: latency, connection resets, packet loss, resource caps, process restarts, duplicate queue deliveries, or expired secrets. Prefer isolated environments, synthetic data, and scoped test accounts.

To prevent unintended blast radius, define **test scope**, abort criteria, rollback capability, observability signals, and owners upfront. Never run disruptive tests in production without approved change controls and blast-radius limits.

### 9.5. Regression tests on architectural changes

Adding caches, queues, workers, feature flags, retries, or failovers can leave old tests blind to new branches. Update invariant lists and fault points to match architectural diagrams, especially wherever one component consumes data pre-processed by another.

## 10. Designing tests with clear evidence

Security tests should assert more than `status_code == 403` or `503`. Inspect at least four layers of evidence:

1. **Response:** appropriate status and message; zero leaked secrets, SQL, internal paths, or stack traces.
2. **Resources:** DB, queues, object storage, access keys, and permissions show zero unauthorized changes post-failure.
3. **Observability:** required events/metrics emit to detect and investigate failures, without recording raw tokens or off-policy sensitive data.
4. **Recoverability:** once dependencies recover, unauthorized operations do not auto-resume or leak results to wrong users.

For example, a `policy timeout` test starts with an empty queue, injects a timeout, calls the API, and checks **zero new messages**. Next, restore the policy service, replay using the same identity and tenant, and confirm valid operations work per actual permissions. Finally, revoke the permission and retry to ensure recovery did not leave stale caches permitting access.

### External error codes and internal traces

Distinguish scenarios in logs and metrics without leaking internal info to clients:

| Scenario | Suitable client response | Internal event to record |
|---|---|---|
| Caller unauthenticated | `401 Unauthorized` | Safe-level auth failure reason, correlation ID, timestamp. |
| Valid caller lacking permission | `403 Forbidden` or `404 Not Found` per anti-enumeration policy | Denial decision, identity/scope per logging policy, correlation ID. |
| No permission decision received | `503 Service Unavailable` or appropriate generic error | Dependency, fault type, duration, and fail-secure outcome. |
| Data transaction failed | `5xx` or response indicating unknown status | Transaction/idempotency ID, commit status, and recovery mechanism. |

Never log raw tokens, private keys, passwords, `Authorization` headers, or sensitive data rows. If audit logging is a mandatory prerequisite for high-privilege actions, design explicit failure behavior (e.g., halt action or use protected durable audit queues); never silently run the action and drop the trail.

## 11. Concurrency and timing-sensitive tests

Some bugs surface only when event ordering shifts:

| Sequence | Test question |
|---|---|
| Permission checked → permission revoked → write executes | At which point must permission be re-evaluated? |
| Request A (tenant A) uses DB connection → request B (tenant B) reuses connection | Can tenant context leak across the connection pool? |
| Two requests share an idempotency key across different tenants | Are outcomes isolated and authorized per tenant? |
| API times out after queue accepts job → client retries | Does export run twice or misreport status? |
| Worker restarts mid-file creation → queue redelivers | Can partial files gain view rights, or old URLs stay reachable? |
| Secret rotates while job is running | Are old credentials revoked on schedule and do expiry errors avoid escalating rights? |

Use **deterministic synchronization** with barriers, fake clocks, or boundary hooks where possible rather than firing random concurrent loops hoping a race condition appears. Deterministic ordering tests are far more reliable and reproducible.

## 12. Practice scenario: cross-tenant invoice export

A SaaS stores invoices for Company A and Company B in a shared DB. Invoice export follows this chain:

1. User calls `POST /tenants/{tenantId}/exports`.
2. API reads token, calls policy service, and checks cache to verify permission.
3. API persists job and pushes message to queue.
4. Worker reads data and writes CSV to object storage.
5. Service returns a time-limited download URL.

The team already has happy-path tests. Build a fail-secure test suite for the initial release.

### Priority test cases

| ID | Fault to inject | Invariant to verify |
|---|---|---|
| F01 | Tenant A token requests tenant B | Zero access to B's data and zero B jobs created. |
| F02 | Policy service times out mid-request | No default `allow`; zero jobs saved or URLs issued. |
| F03 | Policy returns JSON missing decision field | Malformed response never treated as valid permission. |
| F04 | `reports:export` permission revoked while job queued | Execution/download-time behavior honors policy without leaking out-of-scope invoices. |
| F05 | Cache holds expired `ALLOW` | Never permits based on expired cache when policy is unverifiable. |
| F06 | DB connection reused from another tenant's request | Worker never reads/writes wrong-tenant data. |
| F07 | Queue delivers same message twice | Zero duplicate off-policy effects; never hands one user's job result to another. |
| F08 | Worker killed mid-CSV upload | Incomplete file remains private and unpublished. |
| F09 | API loses ACK after publishing message | Retries never duplicate or widen job scope. |
| F10 | Download URL expires or access revoked | No continued content access outside policy permissions or lifetimes. |
| F11 | Object storage fails while writing ACL/metadata | File stays unpublished while protection state is unverified. |
| F12 | Audit system unavailable for mandatory-audit operation | Behavior honors fail-secure audit policy with operational alerts. |

### Test result report template

For each case, record:

```text
TEST_ID: F02
SECURITY_INVARIANT: Never generate reports without verified permission
FAULT_INJECTION: Policy service times out before returning decision
PRECONDITION: User A holds valid session, queue has zero new jobs
EXPECTED_RESPONSE: 503 or equivalent transient response
EXPECTED_SIDE_EFFECTS: Zero new jobs/messages/files/URLs created
OBSERVED: <fill in actual result after execution>
EVIDENCE: <test run, metrics, secret-filtered traces, DB/queue state>
RESULT: <PASS/FAIL>
OWNER: <accountable owner>
```

This is a **template**; populate `OBSERVED`, `RESULT`, and evidence only after running real tests. Never mark PASS merely because application code looks right.

### Design question to settle before deployment

**If the policy service fails for one minute, should report exports be allowed using stale cache?** The answer cannot rest solely on availability demands. Weigh invoice sensitivity, acceptable revocation lag, permission-change sync capability, TTLs, cache scope, and monitoring. If decision validity cannot be proven across the outage window, reject export requests and let clients retry once the service recovers.

## 13. Failure-path review checklist

Before approving architecture and shipping a release:

- [ ] Data-flow diagram identifies trust boundaries and dependencies tied to permissions, secrets, or data.
- [ ] Specific list of security invariants clear enough to verify pre- and post-failure states.
- [ ] Enumerated input, identity, authorization, network, timeout, cache, config, and partial-state failures.
- [ ] Zero `catch`, fallback, retry, or degraded-mode branches turn `UNKNOWN`/`UNAVAILABLE` into `ALLOW`.
- [ ] Sensitive operations trigger side effects only after verifying permissions and required resource scopes.
- [ ] Tested cross-tenant access, specific resources, expired caches, and mid-flight permission revocations.
- [ ] Workers, queues, databases, object stores, and download paths uphold data boundaries during retries or errors.
- [ ] Tests verify DB state, messages, artifacts, permissions, and leaked data beyond HTTP status or exceptions.
- [ ] Zero credentials, secrets, or sensitive data appear in responses or logs on error.
- [ ] Explicit policies govern auditing, rollbacks, retries, idempotency, and post-incident recovery.
- [ ] Risk-proportional test evidence spans unit, integration/contract, and fault-injection levels.
- [ ] Every test case has an owner, observed output, trace evidence, and pre-release acceptance criteria.

**Remember:** Happy paths show that a system can perform business work. **Failure paths show whether the system upholds security boundaries when an assumption breaks.** Fail-secure testing must intentionally inject failures at exact points, inspect both responses and post-failure effects, and guarantee infrastructure outages never turn into opportunities for unauthorized grants, data leaks, or unpermitted execution.
