# Testing Multiple Entry Paths Instead of Only the Normal Usage Flow in AOP

## 1. The Problem: Having Advice on the Main Path Still Does Not Prove Every Path Is Protected

Aspect-Oriented Programming (AOP) lets you extract access control into a cross-cutting concern: at a join point, advice checks subject, action, resource, and context before permitting business method execution. This reduces duplication, yet easily breeds a dangerous assumption: if the normal usage flow runs through advice, every call to that operation is safe.

Consider a familiar flow:

~~~text
User -> HTTP handler -> access advice -> service -> resource
~~~

Testing an unauthorized user through that handler may return the expected denial message. However, the very same business operation may be invoked from a CLI, background job, message consumer, callback, internal API, alternate endpoint, directly instantiated object, or internal call on the same object. If those paths miss the permission checkpoint, you have an **AOP enforcement coverage gap**.

Testing must answer two separate questions:

1. **Policy correctness:** when the policy is invoked, does it return the right ALLOW/DENY for the specific subject, action, and resource?
2. **Enforcement coverage:** is every path capable of reaching a sensitive operation actually checked for permissions at least at one mandatory boundary before data is disclosed or side effects occur?

A test traversing only the normal flow may prove the first in one scenario, while proving nothing about the second.

After this lesson, you will know how to map entry points and join points, design multi-path tests, identify bypasses caused by self-invocation/proxies and async, protect per resource, verify side effects, and build regression tests as architectures evolve.

This lesson applies to **AOP in general**, independent of any specific AOP framework. Java 17 examples use wrappers to simulate advice while pointing out where real interception/weaving mechanisms must be tested.

## 2. Distinguishing Boundaries

**Entry point:** where a request or event first enters a part of the system—for instance, HTTP endpoints, CLI commands, schedulers, message listeners, or cross-module calls.

**Join point:** an execution point where the AOP mechanism can observe or intervene, such as method call or method execution. Supported join point types depend on the AOP implementation.

**Pointcut:** an expression/rule selecting join points where advice should apply.

**Advice:** behavior running at a join point, such as checking permissions, recording audits, and deciding whether to continue the call.

**Sensitive operation:** an action reading/writing/exporting/deleting data or calling services producing side effects needing protection. It may sit deep in the system with many callers.

**Policy decision point:** where permissions are evaluated based on subject/action/resource/context.

**Policy enforcement point:** the boundary that actually blocks operations when unauthorized. Advice can act as an enforcement point, but only if every path needing protection truly must pass through it.

Example permission decision for reading a document:

~~~text
ALLOW if:
  subject is validly authenticated
  AND subject holds READ permission
  AND document lies within permitted scope
  AND current state/tenant/sharing policies are satisfied
DENY otherwise.
~~~

Checking only a generic role is insufficient: someone with a reader role does not necessarily have permission to read every document or every tenant. Equally, permission checks must not be skipped automatically just because the operation runs in the backend.

## 3. Entry Paths That Can Lead to the Same Operation

~~~text
                       HTTP endpoint -------+
                                            |
                       Admin endpoint ------+
                                            |
                       CLI / batch ---------+
                                            |
                       Scheduler -----------+---> service / action ---> data
                                            |
                       Message consumer ----+
                                            |
                       Callback / future ---+
                                            |
                       Internal direct call +
~~~

First matrix to build:

| Entry Path | How Expected Checkpoints Can Be Skipped | Representative Test |
| --- | --- | --- |
| Primary HTTP interface | Advice attached to only one handler | Cross-tenant user calling primary handler is denied |
| Alternate HTTP API | New handler calls business logic directly | Same action via new API is still denied |
| Admin endpoint | Overly broad role or skipped resource scope | Scoped admin cannot access all tenants |
| CLI/batch | Command does not use instrumented object | CLI is denied on out-of-scope resources |
| Scheduler | System account granted blanket privileges | Job processes only configured scope |
| Message consumer | Trusts roles/tenants declared in payload | Message with forged metadata gains no access |
| Callback | Runs outside request context or on another thread | Missing context denies; valid context allows |
| Future/queue | Advice guards submission only, not actual task | Worker denies if execution-time policy requires it |
| Self-invocation | Internal call may skip call interception | Calling method A leading to sensitive method B is still checked |
| Direct reference | Caller holds raw target instead of proxy/wrapper | Direct calls to object cannot bypass permissions |
| Reflection/dynamic call | Call style skips assumed interception point | Verify behavior under real runtime and join point kinds |
| Overload/inheritance | Pointcut misses new signature | Every sensitive overload/override stays protected |
| Retry/replay | Recovery branch skips checks or uses stale rights | Retry/replay opens no privileged path |

You need not invent all these patterns in a tiny application. List **the exact entry paths that actually exist**, especially obscure operational paths.

## 4. Why Proxy/Interceptors and Weaving Differ in Coverage

### 4.1. Calling via Wrapper vs. Calling Target Directly

One form of interception can be modeled as a wrapper:

~~~java
// Illustrative fragment; components defined elsewhere.
Result guardedCall(Request req) {
    policy.requireAllowed(req);
    return target.execute(req);
}
~~~

Callers invoking `guardedCall` are checked. Yet if a caller holds a direct reference to `target`:

~~~java
// Illustrative fragment of another path.
Result directCall(Request req) {
    return target.execute(req);
}
~~~

If `target` lacks its own guard, `directCall` becomes a bypass. Tests verifying only `guardedCall` do not prove `directCall` is safe.

In some proxy-based AOP systems, only calls through proxies run advice. With weaving at method execution, direct or internal calls may still be instrumented. Therefore, **do not claim every AOP shares identical proxy flaws**; measure coverage of the actual mechanism.

### 4.2. Self-Invocation

Example:

~~~java
// Illustrative fragment.
public void executeBatch() {
    changeSensitiveState();
}

public void changeSensitiveState() {
    writeRepository();
}
~~~

Calling `changeSensitiveState` from `executeBatch` on the **same object** may skip the proxy, so an advice attached to external entry of `changeSensitiveState` will not run again. Under method-execution weaving, behavior can differ.

Tests must actively invoke `executeBatch` with an unauthorized caller and assert actual write counts equal zero. Calling `changeSensitiveState` from a client and concluding all paths are safe is insufficient.

### 4.3. Overloads, Inherited Methods, Constructors, and Reflection

When adding an overload, moving packages, or changing annotations, pointcut expressions may stop matching. Some proxy forms have limits on `final`/`private` methods or objects not created through the right allocator. Reflection and method handles must also be evaluated against runtime-supported join points.

Write explicit tests for:

- Every overload capable of triggering sensitive operations.
- Methods via interfaces, superclasses, overrides, and default implementations.
- Objects built via factories/composition roots and directly instantiated objects where possible.
- Internal calls and external calls to the same method.
- Reflective/dynamic invocation paths allowed in the real product.
- After any method/package rename refactoring, pointcuts still match accurately or were updated.

Do not guess how an unspecified technology behaves; integration tests on the real runtime give the answer.

## 5. Permission Policies Must Account for Resources Too

Structure tests around meaningful datasets:

| Subject | Action | Resource | Outcome |
| --- | --- | --- | --- |
| Authorized owner | READ | Document within owner scope | ALLOW |
| Same-tenant user lacking permission | READ | Same-tenant document | DENY |
| User with READ in tenant A | READ | Tenant B document | DENY |
| Explicitly shared user | READ | Document with grant | ALLOW if grant valid |
| Revoked user | UPDATE | Previously permitted document | DENY per current policy |
| Anonymous | EXPORT | Any document | DENY |
| Service account scoped to A | DELETE | Resource scoped to B | DENY |
| Subject with READ | DELETE | Readable document | DENY if lacking DELETE |

The goal is preventing **Broken Object-Level Authorization**: callers authorized for an action type yet unauthorized for the **specific object**. In multi-tenant applications, never trust client-claimed tenants as sufficient; rely on identity and permissions verified at trust boundaries.

A useful matrix has five dimensions:

1. **Subject:** anonymous, owner, non-owner, revoked, service account.
2. **Action:** read, update, delete, export, batch.
3. **Resource:** owned, foreign tenant, shared, archived, nonexistent.
4. **Entry:** HTTP, CLI, scheduler, callback, message, direct call.
5. **State/time:** before/after permission revocation, before/after ownership transfer, delayed callbacks.

You do not need an infinite Cartesian product. Choose high-risk pairs and scenarios, ensuring **every important entry path has a DENY case**.

## 6. Java 17+ Example: Testing Multiple Entry Paths with a Business Backstop

The program below uses a centralized policy: subjects must have read permission and belong to the document's tenant. Two enforcement points are illustrated:

- `GuardAdvice` checks before calling the target, equivalent to an around advice.
- `DocumentService` rechecks at the **business boundary**, where data is returned. Thus, callers holding direct service references still cannot bypass permissions.

Create **AspectAccessPathsDemo.java**:

~~~java
import java.util.function.Supplier;

public class AspectAccessPathsDemo {
    record Actor(String tenantId, boolean canRead) {}
    record Document(String id, String tenantId) {}

    static final class Denied extends SecurityException {
        Denied() {
            super("access denied");
        }
    }

    static final class Policy {
        void requireRead(Actor actor, Document document) {
            if (actor == null || document == null
                    || !actor.canRead()
                    || !actor.tenantId().equals(document.tenantId())) {
                throw new Denied();
            }
        }
    }

    interface DocumentApi {
        String read(Actor actor, Document document);
    }

    static final class DocumentService implements DocumentApi {
        private final Policy policy;

        DocumentService(Policy policy) {
            this.policy = policy;
        }

        @Override
        public String read(Actor actor, Document document) {
            policy.requireRead(actor, document);
            return "DATA:" + document.id();
        }
    }

    static final class GuardAdvice implements DocumentApi {
        private final DocumentApi target;
        private final Policy policy;

        GuardAdvice(DocumentApi target, Policy policy) {
            this.target = target;
            this.policy = policy;
        }

        @Override
        public String read(Actor actor, Document document) {
            policy.requireRead(actor, document);
            return target.read(actor, document);
        }
    }

    static void verify(
            String path, boolean shouldAllow, Supplier<String> action) {
        try {
            String value = action.get();
            if (!shouldAllow) {
                throw new AssertionError("Unexpected access: " + path);
            }
            System.out.println("ALLOW " + path + " -> " + value);
        } catch (Denied denied) {
            if (shouldAllow) {
                throw new AssertionError("Unexpected denial: " + path, denied);
            }
            System.out.println("DENY " + path);
        }
    }

    public static void main(String[] args) {
        Policy policy = new Policy();
        DocumentService core = new DocumentService(policy);
        DocumentApi guarded = new GuardAdvice(core, policy);

        Actor owner = new Actor("TENANT-A", true);
        Actor outsider = new Actor("TENANT-B", true);
        Actor noPermission = new Actor("TENANT-A", false);
        Document doc = new Document("DOC-7", "TENANT-A");

        verify("http-owner", true, () -> guarded.read(owner, doc));
        verify("http-cross-tenant", false,
                () -> guarded.read(outsider, doc));
        verify("cli-no-permission", false,
                () -> guarded.read(noPermission, doc));
        verify("scheduled-cross-tenant", false,
                () -> guarded.read(outsider, doc));

        // Intentionally call core directly, bypassing GuardAdvice.
        verify("direct-cross-tenant", false,
                () -> core.read(outsider, doc));
        verify("direct-owner", true, () -> core.read(owner, doc));
    }
}
~~~

Compile and run:

~~~bash
javac AspectAccessPathsDemo.java
java AspectAccessPathsDemo
~~~

Exact stdout:

~~~text
ALLOW http-owner -> DATA:DOC-7
DENY http-cross-tenant
DENY cli-no-permission
DENY scheduled-cross-tenant
DENY direct-cross-tenant
ALLOW direct-owner -> DATA:DOC-7
~~~

**Reading the output:**

- Valid subject passing through wrapper is allowed.
- User holding general READ permission but in another tenant is denied.
- Simulated CLI path for user lacking permission is denied.
- Simulated job path has no default privileges over other tenants.
- **Direct** calls to `DocumentService` bypass `GuardAdvice` yet are still denied because `core` enforces the same policy.
- Valid direct calls still receive accurate data, proving the backstop does not deny everything.

The names HTTP, CLI, and scheduler in the program are merely **labels for test drivers** invoking the same API; the example sets up no real servers, parsers, or schedulers. This test illustrates policy and wrapper semantics. To prove AOP is wired properly at each production entry point, run integration tests exercising the **real runtime/weaving or interception mechanism**.

In the example, an `AccessDenied` exception originates from policy; `Denied` extends `SecurityException`, though real application exception types depend on the API contract. Using a distinct exception also helps test suites separate policy `DENY` from other system errors.

### Why Is a Backstop Needed at Core?

If `DocumentService` returned data without checking policy, direct paths could bypass the wrapper. Keeping a permission gate where data is actually accessed preserves invariants when new internal callers appear. If another system mechanism guarantees all calls must cross advice, a single enforcement point may be chosen—but that guarantee must be proven by tests, not developer convention alone.

## 7. Testing Side Effects: Denial Must Occur Before Action

A test observing a `DENY` exception is insufficient if mutations already happened beforehand:

~~~text
caller -> update database -> publish event -> check permission -> DENY
~~~

The caller sees a denial, yet data changed and events fired. For `UPDATE`, `DELETE`, or `EXPORT` operations, tests must assert simultaneously:

- Outcome status is `DENY` per contract.
- Repository write count is 0.
- Outbound message or callback count is 0.
- No secret data was returned, logged, or emitted via events.
- No uncontrolled retry or compensation side effects occurred.

Example expected assertions:

~~~text
outcome = DENIED
repositoryWriteCount = 0
publishedEventCount = 0
externalRequestCount = 0
disclosedRecords = 0
~~~

This is a testing checklist, not stdout from the earlier Java program. Use fake repositories, fake event publishers, and test spies to count invocations. For transactional or multi-step tasks, verify state **after transaction/commit**, not solely command invocation counts.

A well-designed around advice denies before invoking the target when unauthorized; yet if the target has direct paths into mutation logic, an equally strong enforcement point is also needed where side effects are owned.

## 8. Internal Calls and Self-Invocation

Illustrative scenario:

~~~java
// Fragment of a class; not a standalone program.
public void batchUpdate() {
    updateSensitiveRecord();
}

public void updateSensitiveRecord() {
    writeDatabase();
}
~~~

Under some proxy-based interception mechanisms, calling `updateSensitiveRecord` from `batchUpdate` on the same object skips the proxy, so advice attached to external entry of `updateSensitiveRecord` does not run again. Under method-execution weaving, results may differ.

Tests must actively call `batchUpdate` as an unauthorized user and assert `writeCount == 0`. Testing only `updateSensitiveRecord` from a proxy-going client leaves self-invocation unproven.

Remedies include moving checks to mandatory business boundaries, routing callers through reliably guarded APIs, or using an AOP mechanism supporting the desired join points. Never apply a blanket fix across all implementations; observe real runtime behavior and preserve authorization architecture.

## 9. CLI, Batch, and Scheduler: Never Treat Internal Sources as All-Powerful

A batch import can process thousands of records. If it calls repositories directly without enforcing per-resource policies, a configuration mistake or wrong-tenant import file can cause widespread impact.

Questions to test:

1. Under which identity is the command invoked, and is the original actor traced?
2. Which service account does the task use, and how narrow is its configured scope?
3. Is every record in the batch checked for exact resource/tenant rights?
4. Does a batch containing mixed valid and invalid records atomically roll back or partially succeed per contract?
5. Does retrying a denied batch cause repeated mutations?
6. Is an administrative command allowed to skip certain checks; if so, is that exception policy-approved and audited?

System accounts must follow **least privilege**. Running automatically does not prove all of a job's actions are authorized. If no user actor exists, policy can use an authenticated, scoped workload identity instead of treating a null principal as admin.

## 10. Message Consumers and Untrusted Source Data

A message can carry `subjectId`, `role`, `tenantId`, `action`, and `resourceId`. Fields inside the payload **do not prove authorization on their own**. Consumers must verify trusted provenance and evaluate policy against the real resource.

Example payload:

~~~json
{
  "actorId": "user-17",
  "tenantId": "TENANT-A",
  "role": "ADMIN",
  "action": "DELETE",
  "resourceId": "DOC-7"
}
~~~

Cases to test:

- Self-declared role `ADMIN` where sender lacks delegation evidence.
- Tenant in payload differs from verified tenant.
- Message replayed after the user's role was revoked.
- Consumer retry code taking a recovery branch and skipping an advice.
- Consumer's service account holds queue-operation rights yet lacks rights to delete arbitrary documents.
- Message arriving from a valid producer whose resource has since changed ownership.

Each system chooses "permissions at request-receipt time" or "permissions at consumer-execution time." If earlier permissions must carry forward, require **explicitly scoped, time-bounded, trusted delegation**. Never let a role embedded in a message stay valid indefinitely.

## 11. Callbacks, Futures, and Security Context Across Threads

A call checked by advice at `t0` may only enqueue work and return a future. Workers actually read/write data at `t2`, after the caller has left or permissions have changed.

~~~text
t0: request -> advice check -> submit task -> return future
t1: context changes / permission revoked
t2: worker runs task -> reads or updates resource
t3: callback/future completes
~~~

What to test depends on policy:

- Must the task recheck permissions at `t2`?
- Who is the trusted principal when the worker executes?
- How is caller `ThreadLocal` captured/restored/cleaned up?
- If context is missing or broken, does the system DENY or auto-grant system privileges?
- Does behavior differ if a callback runs immediately on the caller thread vs. later on a worker?
- Do retries after exceptional completion repeat side effects that already occurred?
- When cancellation is requested, can task code still continue writing data?

**`ThreadLocal` does not automatically cross executors or callbacks**. When using thread-bound context, pass it explicitly or use the execution model's propagation mechanism; restore context on workers and clean up in `finally` to avoid leaking into subsequent work.

A completion callback reporting failure does not mean all side effects rolled back. Cancellation also does not prove a task actually stopped. When testing async authorization, assert final resource states and data access outcomes, not solely future statuses.

## 12. TOCTOU: Checking Permissions Then the Resource Changes

Time-of-check to time-of-use (TOCTOU) occurs when permissions are checked at one instant yet the resource or permission changes before the real operation runs.

~~~text
t0: policy grants user A permission to edit DOC-7
t1: permission revoked or DOC-7 changes owner
t2: worker updates DOC-7 using stale result
~~~

If the contract requires permissions to remain valid at commit time, checking at `t0` is insufficient. You may need rechecks at transaction boundaries, locks/versions, conditional data updates, or policy-compliant time-bounded delegation tokens.

Tests must actively mutate state between `t0` and `t2`; tests with static data miss races. There is no single answer for every domain, because an accepted operation might legitimately proceed under a valid lease. Yet the rule governing decision timing must be published and verified.

## 13. Three-Tier Test Design to Avoid Scope Blind Spots

### Tier 1: Policy Unit Tests

Invoke policy directly across diverse subjects/actions/resources/contexts: valid, cross-tenant, lacking permission, null, anonymous, revoked, shared resources, and differing actions. This proves **decision logic**, not that advice is actually attached.

### Tier 2: Advice/Interceptor Tests

Invoke through a test-configured wrapper/proxy; verify:

- Denied actions do not run target.
- Allowed actions run target exactly once.
- Policy and target exceptions propagate per contract.
- Around/before/after branches execute in proper order.
- Logging/metrics do not obscure access decisions.
- When multiple aspects exist, permission checks precede side effects properly.

This proves **the tested interception setup**, not all entry points outside that test harness.

### Tier 3: Integration Tests on Real Entry Paths

Boot the real AOP runtime and required adapters. Invoke real HTTP endpoints, CLIs, scheduler handlers, consumers, callbacks, or direct services just like a real caller. Record:

- Exact subject/action/resource supplied to policy.
- Whether advice at the intended join point actually executed.
- Whether denials keep secrets and side effects safe.
- Whether direct/self-call paths hit an equivalent enforcement point.
- After method/overload/pointcut changes, coverage remains accurate.

An HTTP test returning "forbidden" might come from an early handler check; to verify service-level advice truly ran, use proper instrumentation/test spies instead of guessing from status codes.

## 14. Coverage Map and Gathering Evidence

An evidence table should link **sensitive operation → entry point → enforcement point → allow/deny test → side effect assertion**:

| Operation | Entry Point | Enforcement | Deny Test | Side Effect |
| --- | --- | --- | --- | --- |
| Read document | HTTP | GuardAdvice + core policy | Cross-tenant | No disclosure |
| Read document | CLI | Core policy | Missing READ | No disclosure |
| Update document | Batch | Core policy / transactional boundary | Invalid resource grant | No write |
| Delete document | Consumer | Authenticated workload + policy | Fake role/foreign tenant | No delete/event |
| Export data | Scheduled task | Scoped service identity + policy | Tenant outside job scope | No export |
| Modify resource | Internal self-call | Guard at sensitive operation | Unauthorized caller | No mutation |

Labeling an "enforcement point" forces teams to pinpoint **where the action can actually be blocked**, rather than merely listing passed tests. Whenever a new entry point appears, add it to the map with matching tests.

### Negative Testing Must Verify the Cause of Denial

If a test sends an unauthorized request and sees connection refused, that is not evidence authorization works. If a CLI fails to start due to missing config, the test has not exercised policy either. Suites must distinguish policy denials from transport, validation, dependency, and unexpected errors.

For `UPDATE`/`DELETE` operations, inspect DB state after errors. For `EXPORT`/`READ`, ensure responses/logs/errors accidentally contain no sensitive data. When retries or callbacks exist, inspect after all related tasks reach completion/cleanup boundaries per contract.

## 15. Limitations of a Single AOP Layer for Security

AOP reduces authorization boilerplate, yet does not replace holistic security design. Policies attached solely via proxies/wrappers become brittle if code can instantiate targets directly or picks wrong join points. Supporting measures include:

- Centralized policy service so multiple enforcement points share identical rules.
- Guards at boundaries owning data or sensitive operations.
- Least privilege on data stores, queues, and service accounts.
- Trusted identity/context at every trust boundary.
- Default `DENY` when required info is missing.
- Monitoring for pointcuts failing to match after refactoring.
- Integration tests for new entry points, self-invocation, and async continuations.
- Never using logs/audits as sole proof permissions were checked.

Redundant checks across every layer are not mandatory if there is **one truly unbypassable boundary**. Still, that non-bypassability must be built and verified on the real architecture.

## 16. Common Pitfalls When Writing Tests

**Testing only happy paths.** An authorized user reading data does not prove others cannot.

**Testing only policy objects.** Unit tests can pass while runtime pointcuts fail to match.

**Testing only the main endpoint.** CLIs, consumers, schedulers, or direct calls can still bypass.

**Asserting only exceptions.** Exceptions can be thrown after mutations committed; verify side effects.

**Assuming all AOP has identical coverage.** Proxies, wrappers, and weaving follow different rules; test real behavior.

**Treating null principals as system admin.** Missing context must fail safely, normally deny-by-default.

**Trusting roles/tenants inside messages.** Producer-supplied fields do not grant access rights.

**Skipping resource scope checks.** A `READ` role does not imply rights to all documents.

**Ignoring overloads or new methods.** Pointcuts matching only legacy signatures leave holes during refactors.

**Assuming checked job submission means safe execution.** Workers can run after contexts/permissions change.

**Skipping retry/replay tests.** Recovery paths may run different code or reuse expired permissions.

## 17. Practical Workflow When Adding a New Entry Point

1. Identify sensitive resources and actions the new entry point can touch.
2. Trace call paths down to actual data read/write sites.
3. Determine where subject and authorization proof originate.
4. Compare call sites against pointcuts and join points applied by runtime AOP.
5. Create at least one valid ALLOW case and one meaningful DENY case.
6. For DENY, assert zero data disclosure, mutation, events, or external calls.
7. If callbacks/queues exist, determine whether permissions apply at registration or execution time.
8. If self-calls/direct calls exist, verify mandatory guards still operate.
9. Run integration tests through real adapters, confirming denial reasons.
10. Update the matrix upon new overloads, resources, pointcut edits, or sharing policy changes.

## 18. Self-Assessment Exercises

**Question 1.** An unauthorized user is denied over HTTP, yet the CLI calls the service directly and reads the same document. What is wrong?

**Answer:** Enforcement coverage is incomplete. The HTTP path triggers advice, while the CLI lacks an equivalent check. Force the CLI through the guard and/or protect at the sensitive operation itself.

**Question 2.** Why is observing a `Denied` exception insufficient when testing a delete method?

**Answer:** Deletion might have already run before policy denied. Inspect database state, events, external requests, and commit boundaries to ensure zero unauthorized side effects.

**Question 3.** If a method calls a sensitive method on itself on the same object, does advice always run?

**Answer:** Depends on the AOP mechanism. Proxy-based call interception may skip self-invocation; method-execution weaving may behave differently. Tests must run on the real runtime and place guards at proper boundaries.

**Question 4.** A user holds `READ` yet does not belong to the document's tenant. Is access allowed?

**Answer:** No, unless an explicit valid grant/resource policy permits it. Authorization must evaluate specific resources, not roles alone.

**Question 5.** A message carries role `ADMIN` from an untrusted producer. Can the consumer trust it?

**Answer:** No. Authenticate provenance, subject, delegation scope, and evaluate policy at the trust boundary.

**Question 6.** A task was submitted when the user was valid, yet executes after permissions were revoked. What to test?

**Answer:** Construct a permission change between submit and execution, verifying behavior matches the published authorization-timing policy; never assume submission-time context stays valid indefinitely.

**Question 7.** Policy unit tests pass, yet a new overload lacks advice. What test is missing?

**Answer:** Integration tests invoking the overload through the real AOP runtime, confirming policy/enforcement runs before side effects. Use spies to prove advice triggered.

**Question 8.** Why was the direct path in the Java demo still denied despite skipping `GuardAdvice`?

**Answer:** Because `DocumentService` also calls `Policy.requireRead` at the data boundary—an extra enforcement gate defending against wrapper bypasses.

## 19. Checklist Before Signing Off Access Testing

- [ ] Inventory of current sensitive operations and entry points exists.
- [ ] Minimal subject/action/resource/entry/context matrix exists.
- [ ] Cross-tenant and missing-permission tests exist for every major entry path.
- [ ] Evidence confirms pointcuts match intended join points on real runtime.
- [ ] Self-invocation, direct references, and overloads are tested if architecture allows them.
- [ ] Deny tests assert zero side effects, not exceptions alone.
- [ ] Missing or forged principals/contexts are handled safely.
- [ ] Callback/future/worker tests cover changing contexts or permissions.
- [ ] CLI/batch/message consumer tests verify least-privilege system accounts.
- [ ] Resource-level permissions are checked, not generic roles alone.
- [ ] Regression tests run on new entry points, pointcut refactors, or policy edits.
- [ ] List of unverified paths exists along with risk mitigations.

## Knowledge Conclusion

An access-control aspect working on the normal flow does not prove all business calls are safe. Start from **sensitive resources and operations**, list every path that can reach them, verify real AOP mechanism coverage, and test ALLOW, DENY, and consequences on every path. Protection must check subject/action/resource/context at an unbypassable boundary; direct, internal, callback, job, and message paths must all be treated as real test cases.
