# Semantic Dependencies Between Security, Transactions, and Logging When Coordinating Multiple Aspects

## 1. Why does aspect ordering change the outcome?

In **Aspect-Oriented Programming (AOP)**, a business method may simultaneously require three cross-cutting concerns:

- **Security:** authenticates the principal, checks authorization, and rejects unauthorized operations.
- **Transaction:** establishes a resource-work boundary with commit/rollback and data consistency.
- **Logging/Audit:** records attempts, allow/deny decisions, results, exceptions, and committed events.

An aspect has **pointcuts** to select **join points** and **advice** to add behavior before/after/around the selected point. Concerns may be described independently in source code, yet they are **not semantically independent when composed**.

Three nesting patterns:

~~~text
Security(Logging(Transaction(Business)))
Logging(Security(Transaction(Business)))
Transaction(Logging(Security(Business)))
~~~

These can produce different behaviors when receiving the same unauthorized request:

- Security outermost rejects before Logging or Transaction runs, so there may be **no denial log** from inner Logging.
- Logging outermost can record the attempt and denial while Transaction never starts.
- Transaction outermost may **open a transaction for a request that will be rejected**.
- For a valid request, if Logging sits **inside** Transaction, it may record success when Business returns **before actual commit occurs**.

Furthermore, if Logging catches and masks an exception, an outer Transaction may see a normal return instead of an error and make a different commit decision. If Retry wraps around Transaction, the number of transactions can exceed the number of requests. When transaction commit outcome is uncertain, logging success or retrying also requires caution.

**Key takeaway:** Advice ordering affects more than tracing and performance. It alters **the security contract, correctness of transaction outcomes, audit meaning, exception propagation, and observability**.

This covers foundational and advanced AOP in general; join point capabilities and precedence rules vary across languages and weavers. The Java 17 example below is a runnable program simulating **around composition**, not an actual aspect compiler.

## 2. Reviewing join points, pointcuts, advice, and precedence

| Concept | Meaning |
|---|---|
| **Join point** | An execution point recognizable by the AOP language, e.g., method call or method execution |
| **Pointcut** | Rule selecting the set of join points to which a concern applies |
| **Before advice** | Runs before the point; can throw an error to reject |
| **After returning** | Observes the enclosed join point completing normally |
| **After throwing** | Observes an exception escaping the enclosed join point |
| **After/finally** | Operates on exit paths if supported by the mechanism |
| **Around advice** | Wraps the entire continuation; may or may not forward execution |
| **Proceed** | Operation/contract transferring control to the next step |
| **Precedence/order** | Determines which aspect sits outside and which sits inside |

The notation **A(B(Core))** means the call enters A first, A can call next to B, and B calls Core. When Core returns normally, control unwinds from inside out:

~~~text
Caller
  -> A.before
       -> B.before
            -> Core
       <- B.after
  <- A.after
Caller receives result
~~~

An around advice can short-circuit without calling next. For example, Security rejecting immediately upon entering A prevents **any activity of B and Core**. Thus you cannot assume every advice matching the pointcut will definitely execute.

Never infer order from aspect names, declaration order, or file order. An AOP language may have different precedence rules, and before/after/around order can depend on how weaving works. **Establish or verify explicit precedence and verify with integration tests.**

### 2.1. Compare only at the same boundary

In this lesson, nested expressions assume wrappers enclose **the same operation**. If Security is woven at method execution, Logging at the call site, and Transaction on a proxy, those may be **different join points** whose ordering is determined by the execution path. Before choosing precedence, know which concern intercepts which join point kind and which layers the caller traverses.

## 3. Security: security encompasses multiple meanings

**Authentication** establishes an actor's identity and authenticity. **Authorization** determines whether the actor has permission to perform an operation on a specific resource/object.

A simple example:

~~~text
actor = admin  -> allow
actor = guest  -> deny
~~~

This is merely an illustrative policy. In real systems, permissions can depend on scopes, tenants, owners, balances, record states, versions, or external policies.

### 3.1. Security ordering and side effects

A fundamental safety condition is **unauthorized business side effects must not execute**. If Security sits outside Business and can reject before `proceed`, Business will not run on that path. However, if a caller has a direct path to the target that bypasses the proxy, a Security aspect on the proxy may never trigger.

Security coverage must be verified across direct calls, self-invocation, callbacks, and multiple proxies—not only the happy path.

### 3.2. Is checking before transaction always right?

Not always. If permissions depend on **mutable data**, checking too early can suffer from **TOCTOU** (*time-of-check to time-of-use*):

~~~text
T1 checks record.owner = Alice -> allow
T2 updates record.owner = Bob
T1 begins transaction and updates record
~~~

Then T1's decision may already be stale by the time of the update. A design may split this into:

1. **Coarse check** outside the transaction: identity, role, or scope independent of mutable records.
2. **Resource-level authorization** inside the transaction: checking owner/version/state on consistent data using appropriate isolation/locking/optimistic concurrency.
3. **Conditional updates** and database constraints protecting final invariants.

Merely moving the check inside the transaction **does not automatically prevent races**; proper isolation and conflict handling are still required. Hence “Security must always be outside Transaction” is not a universal law.

### 3.3. Must denials be audited?

If auditing all rejections is mandatory, placing Logging solely inside Security can prevent denials from ever reaching Logging. You can use a **safe request audit** outside Security or have Security emit a dedicated security-decision event.

When logging before authorization, **never log full request payloads, tokens, passwords, cookies, or sensitive information**. Log only the minimal data required for auditing, such as correlation ID, operation label, valid actor ID if available, decision code, and timestamp.

## 4. Transaction: return differs from commit

A conceptual transaction advice:

~~~text
BEGIN
    result = proceed()
    COMMIT if policy permits
    return result
on error:
    perform appropriate rollback handling
    rethrow error
~~~

This is pseudocode. Real transactions involve isolation, propagation, connection/resource state, rollback-only flags, nested/savepoint behavior, commit failures, and multiple exception kinds.

### 4.1. Do not call every return a success

Consider:

~~~text
Transaction(
    Logging(
        Business
    )
)
~~~

Business returns OK. Inner Logging records **SUCCESS**. Only afterward does outer Transaction **proceed to COMMIT**. If commit fails, the log may report success for a change that was never durably confirmed.

Distinguish:

- **BUSINESS_RETURNED:** the business method returned normally.
- **COMMIT_ATTEMPTED:** commit started.
- **COMMIT_CONFIRMED:** the transaction manager/storage reported commit succeeded.
- **ROLLBACK_CONFIRMED:** rollback was confirmed per API.
- **OUTCOME_UNKNOWN:** uncertain whether commit finished or not.

Logging outside Transaction can typically observe whether the transaction wrapper completed normally or threw an exception. However, when commit outcome is unclear, a throwing wrapper **does not prove rollback completed**.

### 4.2. Rollback by policy, not solely by exception type

There is no universal AOP rule that every `Throwable` rolls back:

- Some transaction policies roll back on a specific group of exceptions.
- Some checked errors may be handled while still committing.
- An advice in the same chain may swallow an exception and return a fallback.
- A rollback-only flag may be set even when an exception is caught.
- A commit failure can occur after the business method has finished.

Define **which errors roll back**, **which commit**, **which leave state unknown**, and **who is responsible for reporting to the caller**.

### 4.3. The catch-and-return trap

~~~text
Transaction(
    LoggingSwallows(
        Business throws
    )
)
~~~

If `LoggingSwallows` catches the error and returns a default value as a normal result, outer Transaction may think the operation succeeded. Unless the transaction was marked rollback-only by another mechanism, it may commit partial changes.

**Never use Logging advice to swallow business errors**, unless changing the exception contract is an intentional decision backed by corresponding transaction policy tests.

## 5. Logging: operational traces, audits, and committed events differ

Logging can emit records at different moments:

| Event | Question it answers |
|---|---|
| ATTEMPT | Has a request reached the boundary? |
| AUTH_ALLOWED/AUTH_DENIED | What was the allow/deny decision? |
| EXECUTION_STARTED | Has the business body started? |
| BUSINESS_RETURNED | Did the method return normally? |
| COMMIT_CONFIRMED | Was the transaction reported committed? |
| ROLLBACK/OUTCOME_UNKNOWN | Rolled back or uncertain outcome? |
| ERROR | Which error was observed at the boundary? |

**Console logs are not equivalent to durable audit logs.** An operational logger may write to disk, stdout, a queue, or a collector with its own semantics. Security/compliance auditing usually requires durability, access control, retention, and tamper evidence.

### 5.1. Logging outside Security

Advantage: sees attempts rejected by Security as well, and avoids opening a Transaction if Security rejects before `proceed`.

Risk: logging too early can record untrusted data, leak information, or create overhead under attack traffic. **Redaction, policy-based rate limiting, data minimization**, and clearly structured log messages are needed.

### 5.2. Logging inside Transaction

If Logging only prints to console or sends a remote message, that message **does not automatically roll back with the database**. If Logging inserts an audit row in the same transaction, that row can roll back along with business work, meaning denial or failure records get lost.

Advice position alone does not determine **record durability**; it also depends on the sink and which transaction the sink participates in.

### 5.3. Logging outside Transaction

Logging outside Transaction can tell whether the continuation committed per API or threw on commit failure. Yet writing to the log sink can still fail after the database has committed. Hence there is no **default atomicity** between a business DB commit and external logging.

## 6. Three typical orders and their differences

Notation:

- S = Security
- L = Logging
- T = Transaction
- B = Business

| Composition | Denial | Transaction opened on deny? | Denial logged by L? | Success log before or after commit wrapper? |
|---|---|---|---|---|
| **S(L(T(B)))** | S denies before proceed | No | No | L after T if allowed |
| **L(S(T(B)))** | L sees attempt then S denies | No | Yes | L after T if allowed |
| **T(L(S(B)))** | T begins, L attempt, S denies | Yes | Yes | L before T.commit |

These are results under a **same-boundary wrapper model**, where S throws on deny, T begins before proceed, and L logs on entry/exit. They are not the default order of any arbitrary AOP engine.

### 6.1. S(L(T(B))) — Security outermost

~~~text
Request denied:
    Security.check -> DENY -> Caller
    Neither inner Logging nor Transaction runs
~~~

Efficient early rejection, yet fails denial audit requirements if Logging exists only inside Security.

Success path:

~~~text
Security.check
-> Logging.attempt
-> Transaction.begin
-> Business
-> Transaction.commit
-> Logging.success
-> Caller
~~~

### 6.2. L(S(T(B))) — Logging outermost

~~~text
Request denied:
    Logging.attempt
    -> Security.check -> DENY
    -> Logging.failure
    -> Caller
~~~

Does not open a transaction on denial while still recording the rejection if Logging catches/observes the exception. However, **safety of logged data must be designed**.

Success path:

~~~text
Logging.attempt
-> Security.check
-> Transaction.begin
-> Business
-> Transaction.commit
-> Logging.success
~~~

### 6.3. T(L(S(B))) — Transaction outermost

~~~text
Request denied:
    Transaction.begin
    -> Logging.attempt
    -> Security.check -> DENY
    -> Logging.failure
    -> Transaction.rollback-attempt
    -> Caller
~~~

May open unnecessary transactions. On success, Logging inside T can report business success **before** commit. That should not be labeled **committed success**.

### 6.4. There is no single universally optimal order

If permissions depend on database data, a multi-layered approach may be better:

~~~text
Safe request audit
    -> Coarse authentication/authorization
        -> Transaction
            -> Resource-level authorization
                -> Business update
~~~

Verify pointcuts, consistency, isolation, and audit durability. This is a mental model, not a requirement that every system use it.

## 7. Runnable Java 17: simulating three orders and two failure types

The program uses **plain Java 17**, simulating wrapping around an operation via **wrapper functions**. It does not run an AOP compiler or create a real database transaction. Its purpose is clarifying **precedence semantics**, short-circuiting, and exception flow.

The wrappers:

- Security checks `actor == admin` and throws `SecurityException` if invalid.
- Transaction prints `begin`, executes continuation, prints `commit` if error-free; on error prints **rollback-attempt** and rethrows.
- Logging prints `attempt`; on success prints `success`; if continuation throws, prints `failure` and rethrows.
- Business prints `core: execute` and can throw a simulated error.
- Includes a simulated commit error to distinguish body return from transaction completion.

Create the file **AspectSemanticsDemo.java**:

~~~java
public class AspectSemanticsDemo {
    record Request(String actor, boolean failBody, boolean failCommit) {}

    @FunctionalInterface
    interface Work {
        String run(Request request);
    }

    static Work core() {
        return request -> {
            System.out.println("core: execute");
            if (request.failBody()) {
                throw new IllegalStateException("business-failed");
            }
            return "OK";
        };
    }

    static Work security(Work next) {
        return request -> {
            System.out.println("security: check");
            if (!"admin".equals(request.actor())) {
                throw new SecurityException("denied");
            }
            return next.run(request);
        };
    }

    static Work transaction(Work next) {
        return request -> {
            System.out.println("tx: begin");
            try {
                String result = next.run(request);
                if (request.failCommit()) {
                    throw new IllegalStateException("commit-failed");
                }
                System.out.println("tx: commit");
                return result;
            } catch (RuntimeException e) {
                System.out.println("tx: rollback-attempt");
                throw e;
            }
        };
    }

    static Work logging(Work next) {
        return request -> {
            System.out.println("log: attempt");
            try {
                String result = next.run(request);
                System.out.println("log: success " + result);
                return result;
            } catch (RuntimeException e) {
                System.out.println("log: failure " + e.getMessage());
                throw e;
            }
        };
    }

    static void scenario(String name, Work pipeline, Request request) {
        System.out.println("=== " + name + " ===");
        try {
            System.out.println("caller: " + pipeline.run(request));
        } catch (RuntimeException e) {
            System.out.println("caller: " + e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        Request denied = new Request("guest", false, false);
        Request success = new Request("admin", false, false);
        Request businessFail = new Request("admin", true, false);
        Request commitFail = new Request("admin", false, true);

        Work securityOuter = security(logging(transaction(core())));
        Work loggingOuter = logging(security(transaction(core())));
        Work transactionOuter = transaction(logging(security(core())));

        scenario("SEC-LOG-TX denied", securityOuter, denied);
        scenario("LOG-SEC-TX denied", loggingOuter, denied);
        scenario("TX-LOG-SEC denied", transactionOuter, denied);
        scenario("LOG-SEC-TX success", loggingOuter, success);
        scenario("SEC-LOG-TX body failure", securityOuter, businessFail);
        scenario("LOG-SEC-TX commit failure", loggingOuter, commitFail);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AspectSemanticsDemo.java
java AspectSemanticsDemo
~~~

**Stdout verified with Java 17:**

~~~text
=== SEC-LOG-TX denied ===
security: check
caller: SecurityException
=== LOG-SEC-TX denied ===
log: attempt
security: check
log: failure denied
caller: SecurityException
=== TX-LOG-SEC denied ===
tx: begin
log: attempt
security: check
log: failure denied
tx: rollback-attempt
caller: SecurityException
=== LOG-SEC-TX success ===
log: attempt
security: check
tx: begin
core: execute
tx: commit
log: success OK
caller: OK
=== SEC-LOG-TX body failure ===
security: check
log: attempt
tx: begin
core: execute
tx: rollback-attempt
log: failure business-failed
caller: IllegalStateException
=== LOG-SEC-TX commit failure ===
log: attempt
security: check
tx: begin
core: execute
tx: rollback-attempt
log: failure commit-failed
caller: IllegalStateException
~~~

### 7.1. Why does order change denial logs?

In **SEC-LOG-TX denied**, Security throws before calling Logging, so there is no attempt/denied log.

In **LOG-SEC-TX denied**, Logging prints `attempt`, Security throws, Logging catches and prints `failure denied`. Transaction does not run.

In **TX-LOG-SEC denied**, Transaction begins before the permission check, so `rollback-attempt` appears even though business work never executed.

### 7.2. Success must come after the transaction wrapper

In **LOG-SEC-TX success**, the sequence is:

~~~text
Logging.attempt
Security.check
Transaction.begin
Business
Transaction.commit
Logging.success
~~~

In continuation terms, Logging outside T observes that the commit wrapper completed. However, this console log **is not an audit record atomic with the DB commit**.

### 7.3. Body failure differs from commit failure

In **body failure**, Core throws `IllegalStateException` before finishing; the transaction wrapper prints `rollback-attempt`, then Logging prints `failure`.

In **commit failure**, Core already returned OK, yet the wrapper hit an error at the simulated commit step, so outer Logging only sees failure. In a real database, a commit error **can have an unknown outcome**, and `rollback-attempt` does not prove rollback succeeded.

### 7.4. Limitations of the demo

There is no database, broker, distributed transaction, bytecode weaver, or real pointcut engine. Measured results demonstrate **wrapper ordering and exception propagation**, not atomic commit/rollback or default precedence of an AOP tool.

## 8. A logger placed before commit can report the wrong outcome

Consider:

~~~text
Transaction(
    Logging(
        Business
    )
)
~~~

Business returns OK -> Logging logs success -> only then does Transaction commit. If commit throws, the success log happened **too early**.

Therefore, a log schema should distinguish:

~~~text
ATTEMPT
BUSINESS_RETURNED
COMMIT_ATTEMPTED
COMMIT_CONFIRMED
COMMIT_FAILED
OUTCOME_UNKNOWN
~~~

Never name an event **TRANSACTION_COMMITTED** in an advice that only sees Business returned. Never confuse a business method's after-returning advice with “after commit” when Transaction is another wrapper on the outside.

### 8.1. Which log sinks can roll back?

- Console/file: usually outside database transactions.
- Remote log collector: can persist or fail independently.
- Database audit row in the same transaction: can roll back with business updates.
- Message sent directly to a broker: is not automatically rolled back by DB.
- Outbox row in the same database transaction: can commit/roll back together with business rows when truly participating in the same transaction.

If rollback also deletes a security-denial audit row, the denial recording policy can be violated. If a remote log survives rollback, an early “business success” record becomes false.

## 9. Transactional outbox: tying events to commit

When a transaction modifies business data and must send an audit/business event to another system, there are two failure windows:

**Send after commit:**

~~~text
UPDATE database -> COMMIT -> PUBLISH event
~~~

The process can crash between commit and publish; data changed, yet no event exists.

**Send before commit:**

~~~text
PUBLISH event -> UPDATE database -> COMMIT
~~~

If the database rolls back, the event may describe data that was never committed.

**Transactional outbox** writes the business update and an outbox row within **the same database transaction**:

~~~text
BEGIN
    resource authorization
    update business rows
    insert outbox event with stable event ID
COMMIT
    |
    v
relay reads committed outbox rows
    |
    v
publish (with retry)
    |
    v
idempotent/deduplicating consumer
~~~

Within the same transaction, the outbox row does not commit if the business update rolls back. The relay may publish duplicates if it crashes after sending and before acknowledgment. Therefore **outbox does not guarantee end-to-end exactly-once**; consumer idempotency and deduplication remain necessary.

**Distinguish** security denial auditing from committed business events: denials may need a separate audit channel not rolled back by business transactions, whereas business events usually need atomicity with data changes.

## 10. TOCTOU: authorization and transactions must coordinate

If resource ownership or quotas change over time, a permission decision can become invalid between check and update. Conceptual flow:

~~~text
Safe attempt logger
  |
  v
Authentication + coarse permission
  |
  +-- DENY -> safe audit, do not enter business transaction
  |
  v
Transaction begin
  |
  v
Read resource under intended consistency/isolation
  |
  v
Resource-level authorization
  |
  +-- DENY -> handle transaction, audit denial per policy
  |
  v
Conditional update + outbox record
  |
  v
Commit
~~~

Specify isolation, optimistic locking, row locks, or constraints. A transaction can still experience concurrency anomalies if isolation is insufficient. **AOP precedence does not automatically replace database consistency design**.

### 10.1. What if security policy sits outside the transaction?

That can suit claim/token checks or relatively immutable information. However, permissions based on mutable records may require **revalidation** right at update time. Designs that check only once on the outside must prove the absence of TOCTOU under their threat model.

## 11. Exception propagation and rollback decisions

Nested layers can throw, catch, transform, or swallow exceptions.

**Security throws:** if Security is outside T, T has not run; if T is outside Security, T already began and can see the exception.

**Business throws:** Transaction receives the error if the exception passes through unswallowed. Rollback behavior depends on policy.

**Logging throws:** an operational logger can replace the original exception or cause outer Transaction to roll back, even though Business succeeded. Have an intentional policy: fail-open for non-essential observability, or fail-closed for mandatory auditing.

**Swallowed exception:** Logging inside T catching the error and returning a fallback can make outer T think the continuation succeeded. Never let a logging advice become a place that ambiguously decides business outcomes.

**Commit throws:** Logging inside T already ran before commit, so it cannot automatically observe commit failure; Logging outside T receives the wrapper error without automatically knowing durable status.

### 11.1. Preserving original errors and recording secondary errors

When logging failure itself errors, avoid accidentally masking the original exception. An operational policy might record the logger error via a backup channel, attach a suppressed exception where appropriate, or return a clearly structured error. For mandatory security auditing, rejecting the operation may be required, yet that decision must be designed and tested—not arbitrary.

## 12. After advice and observation boundaries

Business **after returning** only knows the Business method returned. It **does not know the outermost transaction committed**.

**After throwing** only sees exceptions escaping the enclosed join point; if another interceptor catches and returns a fallback, it will not necessarily see that error.

**After/finally** can run whether continuation returns or throws; yet a `finally` advice can also throw and mask the original error.

**Around** sees the entire continuation it encloses. To observe normal completion of the transaction wrapper, Logging around must sit outside the transaction boundary or register an after-commit callback provided by the transaction mechanism if available.

**Do not let advice type names substitute for determining the exact intercepted point and execution order.**

## 13. Retry, idempotency, and multiple transactions

Suppose we add **Retry**:

~~~text
Logging(Retry(Transaction(Business)))
~~~

Outer Logging can record one request attempt, while Retry creates multiple transaction attempts.

~~~text
Retry(Logging(Transaction(Business)))
~~~

Logging inside Retry can record one attempt/failure for each try.

~~~text
Transaction(Retry(Business))
~~~

Retrying inside a transaction may hit a transaction already marked rollback-only and hold locks longer than needed. There is no universal “safe” order without knowing error types and side effects.

When commit outcome is uncertain, retrying can create duplicate records, payments, or sent messages. You need **idempotency keys**, database constraints, or reconciliation to detect already-processed requests. Transactions do not automatically roll back previously sent emails, HTTP requests, or published events.

Logs should distinguish **request ID** and **attempt ID**. One request with three attempts is not three new business requests.

## 14. Async and context propagation

An aspect can start a transaction on thread A while Business offloads work to thread B.

~~~text
Caller thread:
    Security -> Transaction begin -> schedule async task -> return
    Transaction commit/close

Worker thread:
    async operation still running
~~~

If the method returns a future/task handle, Logging after returning may see **scheduling success** rather than business completion. The caller's transaction may not cover work executing on another thread.

Do not assume thread-local security/transaction context automatically transfers across async workers. Know whether the tool provides context propagation, which data may be propagated, when the future completes, and where each piece of work's transaction starts and ends.

If an operation is genuinely asynchronous, define events as **task accepted / task completed / task failed** and test completion rather than applying generic success to every step.

## 15. Multiple join points and double logging

Security may intercept execution, Transaction attach at a proxy, and Logging select the call site. One request can then generate multiple join points:

~~~text
Caller [call-site logging]
   |
   v
Proxy [authorization]
   |
   v
Woven target execution [transaction + logging?]
   |
   v
Business method
~~~

If both call-site Logging and execution Logging record “operation success” indistinguishably, metrics can double-count. If target calls another method on itself with execution advice, internal events also appear.

Log **join point kind, method signature, correlation ID**, and count requests, attempts, transactions, and target executions separately. Event ordering must be checked on **the actual runtime path**, not merely the list of advices.

### 15.1. Proxy bypass

A Security aspect attached only to a proxy may not run if the caller holds a direct target reference and calls directly, or if target calls another method on itself without going through the proxy. For mandatory security policies, verify coverage across direct/self-invocation/callbacks or choose a suitable instrumentation mechanism.

## 16. Controlling log durability and safety

A trustworthy audit pipeline must ask:

1. Who is permitted to create audit records?
2. Are rejected requests required to be recorded?
3. What metadata is sufficient? Does it leak secrets?
4. Is the record an attempt, authorization decision, business return, or commit outcome?
5. Does the sink belong to the same DB transaction or act independently?
6. Can records be lost on process crash / network partition?
7. Can duplicates arise from retries/outbox relays?
8. Are retention, access control, and tamper evidence appropriate?
9. Where are correlation/request/attempt/event IDs generated?
10. When the audit sink fails, is it **fail-open** or **fail-closed**?
11. Is there log-flood throttling on denied requests?
12. Can events be linked to policy version or transaction outcome?

Never log raw credentials, session tokens, authentication secrets, or uncontrolled `object.toString()`. Audit data and access permissions to audit logs are also part of security design.

## 17. Operational cost: every order has a price

- Transaction outside Security can start unnecessary transactions for denied requests.
- Logging outside Security can absorb heavy rejected-request traffic and must redact/rate-limit.
- Resource-level authorization inside a transaction may add queries or locks, which is the cost of ensuring consistency.
- Synchronous remote audit writes can increase latency and become a failure point.
- Outbox adds tables, relays, retention, and deduplication, yet enables durable coupling with commits.
- Retry opening multiple transactions can increase lock contention and risk duplicate side effects.

Never pick precedence solely for fewest advice calls. **First define invariants and audit requirements**, then measure throughput, p95/p99 latency, transaction duration, queue lag, and error rate.

## 18. Precedence design checklist

1. **Invariant:** Never update data without authorization; never record commit success prior to commit.
2. **Audit semantics:** Do denials/attempts need durability?
3. **Data minimization:** Is Logging outside Security safe?
4. **Authorization inputs:** Do permissions depend on mutable database records?
5. **Transaction isolation:** Does it prevent TOCTOU/races as required?
6. **Composition:** Which aspect is outer, which is inner, and how is precedence declared/tested?
7. **Rollback policy:** Which exceptions roll back, which do not, and what if errors are swallowed?
8. **Commit outcome:** Are confirmed/failed/unknown distinguished?
9. **External side effects:** Are outbox, idempotency, and retry policies in place?
10. **Async:** Do transaction/security contexts follow the operation properly?
11. **Logging failure:** Can it mask original errors or alter business outcomes unintentionally?
12. **Coverage:** Are there direct calls/proxy bypasses/nested join points?
13. **Diagnostics:** Are request ID, attempt ID, and policy ID traceable?
14. **Test cases:** Denials, business failures, commit failures, logger failures, and concurrency are all verified.

## 19. Minimum test matrix

| Scenario | What must be verified |
|---|---|
| Unauthorized request | Business does not execute and causes no side effects |
| S(L(T(B))) denied | L/T do not run if S short-circuits |
| L(S(T(B))) denied | L safely logs denial, T does not begin |
| T(L(S(B))) denied | T begins before S; rollback policy is clear |
| Authorized success | Commit/success log order matches definition |
| Business body throws | T rolls back per policy; failure log accurate |
| Commit fails | No committed success logged; unknown outcome handled |
| Logger throws | Clear exception policy, does not accidentally mask business error |
| Inner advice swallows error | T does not commit erroneously on seeing normal return |
| Permission changed concurrently | Resource-level authorization free of TOCTOU |
| Outbox transaction rolls back | No committed event row exists |
| Relay publishes twice | Consumer is idempotent |
| Async task fails after return | No premature completion success logged |
| Retry on uncertain commit | Side effects are not duplicated |
| Proxy bypass/self-call | Whether security policy remains covered |
| Multiple logging join points | Avoid metric double-counting |
| Denied request with secrets | Audit does not record tokens/passwords |
| Audit sink outage | Fail-open/closed per requirement |

## 20. Common mistakes

**Mistake 1 — Treating aspect order as merely a performance concern.** It can alter security coverage, transactions, and outcome logs.

**Mistake 2 — Assuming Security must always sit outside Transaction.** Permissions depending on mutable data may require rechecking inside the transaction.

**Mistake 3 — Placing Transaction outside everything “just to be safe”.** Can open transactions for denied requests.

**Mistake 4 — Logging inside T records success before commit.** That success only means Business returned, not committed.

**Mistake 5 — Logging outside T is always an atomic audit.** DB commit and an independent log sink can fail at two different points.

**Mistake 6 — Audit in a DB transaction always retains denials.** Rollback can delete the audit row in the same transaction.

**Mistake 7 — `rollback-attempt` proves rollback completed.** Outcome may be unknown.

**Mistake 8 — Every exception automatically rolls back.** Depends on transaction policy.

**Mistake 9 — Swallowing exceptions in Logging is harmless.** It can cause an outer Transaction to commit erroneously.

**Mistake 10 — Logger failures cannot change business results.** A throwing advice can affect caller/rollback.

**Mistake 11 — Logging all arguments before security is normal.** Can leak sensitive data.

**Mistake 12 — Retrying unconditionally on commit failure.** Can create duplicate side effects.

**Mistake 13 — Outbox guarantees system-wide exactly-once.** Relays/consumers still need deduplication and idempotency.

**Mistake 14 — Async method returning normally means work is done.** It may only have scheduled the task.

**Mistake 15 — All aspects share the same point and emit one event.** Call/execution, proxies, and retries can generate multiple events.

**Mistake 16 — Default precedence can be inferred from file names.** Check tool semantics and test.

## 21. Self-check questions and answers

**Question 1.** With `S(L(T(B)))`, rejected before `proceed`, does L run?

**Answer:** No in this model; S short-circuits before L.

**Question 2.** With `L(S(T(B)))`, does a denied request enter a transaction?

**Answer:** No if S throws before calling T; L can record the denial.

**Question 3.** With `T(L(S(B)))`, can a denial open a transaction?

**Answer:** Yes because T begins before S.

**Question 4.** Logging inside T records success after Business returns; has the DB committed yet?

**Answer:** Not necessarily; `T.commit` still sits on the outside.

**Question 5.** Logging outside T sees T return; is durable logging guaranteed?

**Answer:** No; the log sink can still fail independently of the database.

**Question 6.** Why might authorization need to be checked inside a transaction?

**Answer:** When permissions depend on mutable state requiring isolation/version validation to prevent TOCTOU.

**Question 7.** Should coarse role checks run before a transaction even when a resource check is needed inside?

**Answer:** Can help reject early; resource-level checks are still required for mutable data.

**Question 8.** If an interceptor catches a business error and returns a fallback, what might outer T do?

**Answer:** It may commit if policy relies on normal return and no rollback-only flag was set.

**Question 9.** Does a commit failure guarantee rollback succeeded?

**Answer:** No; outcome may be unknown, requiring idempotency/reconciliation.

**Question 10.** Does outbox solve denial auditing?

**Answer:** Not by default; denials may have no committed business transaction or the outbox row may roll back, requiring an appropriate channel.

**Question 11.** Why are separate request IDs and attempt IDs needed?

**Answer:** One request can be retried multiple times, producing multiple transaction/advice events.

**Question 12.** An async operation was scheduled but has not finished; is logging completion success right?

**Answer:** No; log scheduled/accepted unless completion itself is observed.

**Question 13.** When Security sits on a proxy, can target self-invocation bypass it?

**Answer:** Yes in some proxy models; test the exact mechanism.

**Question 14.** Is there one Security/Transaction/Logging order always right for every system?

**Answer:** No. Base it on invariants, authorization inputs, audit durability, transaction scope, and join points.

## 22. Summary diagram

~~~text
                      REQUEST
                         |
                         v
                Safe request logging
                         |
                         v
               Coarse security check
                  |             |
                DENY           ALLOW
                  |             |
                  v             v
              Safe audit    Transaction begin
                                 |
                                 v
                      Resource authorization
                                 |
                        +--------+--------+
                        |                 |
                      DENY               ALLOW
                        |                 |
                 error/rollback      Business update
                                          |
                                          v
                                  Outbox record
                                          |
                                          v
                                    Commit attempt
                                      |       |
                                      v       v
                                  Confirmed  Unknown/failed
                                      |       |
                                      v       v
                                 Durable     Reconciliation/
                                 delivery    error policy
~~~

**Conclusion:** Security, Transaction, and Logging are three cross-cutting concerns with **clear semantic dependencies**. Security decides permissions and stopping points, Transaction defines consistency/commit/rollback boundaries, and Logging must accurately name the events it truly knows while protecting recorded data. Choose precedence from **security invariants and data correctness**, verify along error/retry/async/commit paths, and only then optimize overhead.

## References

- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): join points, pointcuts, around advice, and precedence in a specific AOP language.
- [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): exception propagation, cause, and suppressed exceptions.
- [Java Language Specification — Exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html): exception semantics.
- [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html): persisting an outbox row alongside a database transaction and relaying events.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data logging, security events, and audit reliability.
