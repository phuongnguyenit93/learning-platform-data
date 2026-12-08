# Binding Identity and Authorization Context to Invocations in AOP

## 1. The Problem

**Aspect-Oriented Programming (AOP)** allows an **aspect** to apply a cross-cutting concern such as access control at **join points** selected by a **pointcut**. When a call is intercepted, **advice** can determine the caller, action, resource, and permission policy before transferring control to business logic.

The topic **"Binding Identity and Authorization Context to Invocations"** requires understanding one core point: **an authorization decision belongs to a specific invocation, with an authenticated identity and a specific resource at the relevant time**. You cannot simply ask "does this method require role ADMIN?" while ignoring tenant, resource ownership, delegation, and context lifecycle.

For example, `publish("doc-1")` may allow Alice, deny Bob, and also deny Alice if "doc-1" moves to another tenant. Marking a method as "requires publish permission" only identifies the **action**; principal and resource must still be verified.

Conceptual model:

~~~text
Trusted entry point
  -> verify caller identity
  -> create trusted invocation context
  -> Authorization aspect
       -> obtain subject + action + resource + environment
       -> evaluate policy before side effects
       -> DENY or proceed exactly once
  -> close/restore context scope
~~~

There is no single context-propagation mechanism for every architecture. What matters is a **trusted identity source, accurate scoping, no context leakage, and no bypassable authorization**.

## 2. Concepts That Must Be Distinguished

**Authentication**: verifies who the caller truly is, via tokens, certificates, or an appropriate authentication method. The result is an identity trusted according to policy.

**Authorization**: decides whether the authenticated subject is allowed to perform a specific action on a specific resource under current policies.

**Principal/subject**: the entity whose permissions are evaluated—a user, a service identity, or a validly delegated subject.

**Invocation context**: data attached to a single call occurrence, typically containing principal, tenant, permissions/scope, correlation ID, and required attributes. It is not identical to an HTTP request or a fixed thread.

**Join point**: an execution point where the AOP mechanism can intervene, such as method-call or method-execution. Which join points are supported depends on the weaving, proxy, or interceptor style.

**Pointcut**: the predicate selecting join points requiring access checks; for example, methods representing sensitive use cases.

**Advice**: code running before/after/around a join point; for active access control, checking logic usually must run **before proceed()**.

**Policy decision**: ALLOW or DENY after applying rules to subject, action, resource, and context. Having a principal in the context does not prove permission is granted.

| Question | Responsible Component | Example |
| --- | --- | --- |
| Who is calling? | Authentication | Alice, service-X |
| What do they want to do? | Operation/action metadata | document.publish |
| On what target? | Resource resolver | doc-1 |
| Within what scope? | Context + resource metadata | tenant-a, team-a |
| Is it allowed? | Policy evaluator | ALLOW/DENY |
| Did the call go through the check? | Pointcut + AOP interception | advice actually executes |
| Is the context still valid? | Scope/expiry/revalidation | token expiry, revoke |

A common pitfall: the **right role** does not guarantee the **right resource**, and the **right resource** at check time may no longer be valid at commit time if concurrent changes occur.

## 3. Starting from the Trust Boundary

A client may send subject, roles, tenant, or `isAdmin` in the payload, but those fields are only **claims from an untrusted source**. If advice trusts them directly, the caller can escalate their own privileges.

A sound processing pipeline typically looks like:

1. The entry point authenticates identity credentials.
2. Subject and scope info are derived from a **trusted source**, considering expiration and session state.
3. An immutable invocation context—or one that cannot be arbitrarily modified during processing—is created.
4. The aspect reads the context and basic-validated arguments, then queries policy logic.
5. Only for allowed operations is business logic invoked.
6. The invocation scope is torn down/restored both on success and when exceptions are thrown.

Do not derive permissions automatically from method names; annotations describe actions, they do not create credentials. Do not treat a correlation ID as authentication proof. When identity is forwarded by an upstream service, verify the upstream, delegation format/source, and corresponding trust boundary.

A scheduled service has no "current user" and must use an explicit **service/job principal**, rather than spoofing a privileged user's name.

## 4. Binding Permissions to the Exact Call Occurrence

A conceptual context might look like:

~~~text
InvocationAccessContext:
    authenticated_actor = alice
    effective_subject = alice
    action = document.publish
    target_resource = doc-1
    trusted_tenant = tenant-a
    permission_scope = document.publish
    correlation_id = req-42
    authorization_expiry = <time>
~~~

This is illustrative data; not all fields should be logged. When changing the effective subject via delegation, the authenticated actor must still be preserved.

An invocation should not read a shared mutable `currentUser` instance across all requests. Two concurrent requests could overwrite each other, causing Alice to be evaluated under Bob's permissions or vice versa. Even thread-bound context does not automatically follow executors, callbacks, or calls crossing to another thread.

**One invocation, one well-defined scope**: specify creation time, retrieval method, and termination point. For nested invocations, restore the parent context; for async work, establish scope where the task actually executes.

## 5. Rules for Writing Authorization Advice

General pseudocode:

~~~text
around protectedOperation:
    context = requireTrustedContext()
    action = resolveActionFromMethodContract()
    resource = resolveResourceFromInvocationArguments()
    decision = policy.evaluate(context, action, resource)

    if decision != ALLOW:
        auditSanitizedDenial()
        throw AccessDenied

    return proceedExactlyOnce()
~~~

Key considerations:

- **Deny by default** if context is missing, principal is invalid, action is unclear, resource is undetermined, or policy denies it.
- Do not let policy server connection errors silently turn into ALLOW; fail closed for protected operations.
- Do not call `proceed()` before the policy check if doing so can cause side effects.
- Do not call `proceed()` twice, as side effects may be duplicated.
- Do not swallow business exceptions or replace results with fake successes.
- Do not automatically log args/return values because they contain sensitive data.
- Do not assume a proxy intercepts every call, especially self-invocation, direct target access, or alternate entry paths.
- If a method returns a result object representing an error, authorization policy enforcement still occurs **before** invocation; a business result is distinct from an authorization decision.

A security aspect should work alongside **business invariants**. If security relies entirely on a proxy while other code can easily call the target directly, the design must close bypass paths or enforce additional checks at the domain/storage boundary.

## 6. Combining Permissions, Tenants, and Resource Rights

Three common models:

**RBAC (role-based access control):** users have roles, and roles map to permissions. Suitable for defining responsibilities, but insufficient when individual documents have separate owners/tenants.

**ABAC (attribute-based access control):** evaluates attributes of subject, resource, action, and environment, such as document state, organization, sensitivity label, or time.

**Resource relationships:** allows access if the principal belongs to the team owning the document or has a valid share grant. Often combined with RBAC/ABAC.

Policy example:

~~~text
ALLOW document.publish WHEN
    subject.authenticated = true
    AND "document.publish" in subject.permissions
    AND subject.tenant = resource.tenant
    AND subject.team in resource.publisherTeams
    AND resource.status = DRAFT
~~~

Resource metadata must be checked from an **authoritative source**. Do not treat a client-supplied `tenantId` string as proof that the real resource belongs to that tenant. If the resource does not exist or is hidden from the caller, the response policy must avoid accidentally disclosing its existence.

A batch operation over multiple resources must clearly specify **all-or-nothing** vs. partial success; permission on the first resource does not authorize processing all remaining items.

## 7. Three Ways to Transport Context

### 7.1. Explicit Parameter Passing

~~~java
// Illustrative declaration only; AccessContext and Receipt must be defined.
Receipt publish(AccessContext context, String documentId);
~~~

Pros: identity dependency is explicit, easy to test, convenient to pass to tasks. However, if an untrusted caller can construct `AccessContext` themselves, it can still be spoofed; context construction and entry points must be governed at the proper trust boundary.

### 7.2. Thread-Scoped Context

Authenticated context can be bound to a `ThreadLocal` for synchronous calls. When a method returns or throws, **remove/restore in `finally`**. For nested scopes, remember the previous value to restore accurately.

Nothing in `ThreadLocal` guarantees that the principal was created by a trusted party—it is merely a carrier. Within the same process, code allowed to call an uncontrolled setter can set its own identity; restrict entry points and authoritative boundaries.

### 7.3. Asynchronous Task Scope

For executors or callbacks, create an immutable context snapshot from a trusted source and pass it via arguments or a propagation mechanism designed for tasks. The worker attaches its own scope and closes it on the worker:

~~~text
Caller:
  verifiedContext = trustedSource()
  snapshot = immutableSubset(verifiedContext)
  submit(task, snapshot)
  closeCallerScope()

Worker:
  attachTaskScope(snapshot)
  try:
      recheckPolicyIfRequired()
      performWork()
  finally:
      detachTaskScope()
~~~

This is pseudocode, not a standalone program. Do not assume `ThreadLocal` automatically follows new threads. Do not pass a thread-affine scope from the caller expecting a callback on another thread to close it. Long-lived tasks need their own expiry/revocation policy rather than retaining permissions indefinitely based on submission-time tokens.

## 8. Java 17 Example: Binding Subject, Action, and Resource at Invocation

The runnable example uses a **JDK dynamic proxy** to simulate AOP at an interface boundary. The program assumes two pre-authenticated principals; it illustrates permission checks, tenant/team restrictions, and context cleanup, and **does not implement a complete authentication system**.

Create **InvocationAuthorizationDemo.java**:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.Supplier;

public final class InvocationAuthorizationDemo {
    record Identity(String subject, Set<String> permissions,
                    Set<String> teams) {
        Identity {
            if (subject == null || subject.isBlank()) {
                throw new IllegalArgumentException("subject required");
            }
            permissions = Set.copyOf(Objects.requireNonNull(permissions));
            teams = Set.copyOf(Objects.requireNonNull(teams));
        }
    }

    static final class Scope {
        private static final ThreadLocal<Identity> ACTIVE =
                new ThreadLocal<>();

        static Identity current() {
            return ACTIVE.get();
        }

        static <T> T call(Identity identity, Supplier<T> operation) {
            Objects.requireNonNull(identity);
            Objects.requireNonNull(operation);
            Identity previous = ACTIVE.get();
            ACTIVE.set(identity);
            try {
                return operation.get();
            } finally {
                if (previous == null) {
                    ACTIVE.remove();
                } else {
                    ACTIVE.set(previous);
                }
            }
        }
    }

    interface DocumentService {
        String publish(String documentId);
    }

    static final class DocumentServiceImpl implements DocumentService {
        @Override
        public String publish(String documentId) {
            return "PUBLISHED:" + documentId;
        }
    }

    static final class AccessAdvice implements InvocationHandler {
        private final DocumentService target;
        private final Map<String, String> ownerTeam;

        AccessAdvice(DocumentService target,
                     Map<String, String> ownerTeam) {
            this.target = Objects.requireNonNull(target);
            this.ownerTeam = Map.copyOf(ownerTeam);
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            if (method.getName().equals("publish")) {
                Identity identity = Scope.current();
                String documentId = (String) args[0];
                String team = documentId == null
                        ? null : ownerTeam.get(documentId);

                boolean allow = identity != null
                        && team != null
                        && identity.permissions().contains("document.publish")
                        && identity.teams().contains(team);

                if (!allow) {
                    System.out.println("DENY action=document.publish");
                    throw new SecurityException("access denied");
                }
                System.out.println("ALLOW action=document.publish");
            }
            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException wrapped) {
                throw wrapped.getCause();
            }
        }
    }

    public static void main(String[] args) {
        Identity alice = new Identity("alice",
                Set.of("document.publish"), Set.of("team-a"));
        Identity bob = new Identity("bob",
                Set.of("document.read"), Set.of("team-b"));

        DocumentService service = (DocumentService) Proxy.newProxyInstance(
                DocumentService.class.getClassLoader(),
                new Class<?>[] { DocumentService.class },
                new AccessAdvice(new DocumentServiceImpl(),
                        Map.of("doc-1", "team-a", "doc-2", "team-b"))
        );

        String result = Scope.call(alice,
                () -> service.publish("doc-1"));
        System.out.println("result=" + result);

        try {
            Scope.call(bob, () -> service.publish("doc-1"));
        } catch (SecurityException ex) {
            System.out.println("bob_denied=true");
        }

        try {
            Scope.call(alice, () -> service.publish("doc-2"));
        } catch (SecurityException ex) {
            System.out.println("wrong_team_denied=true");
        }

        System.out.println("scope_cleared="
                + (Scope.current() == null));
    }
}
~~~

Compile and run:

~~~bash
javac InvocationAuthorizationDemo.java
java InvocationAuthorizationDemo
~~~

Stdout output:

~~~text
ALLOW action=document.publish
result=PUBLISHED:doc-1
DENY action=document.publish
bob_denied=true
DENY action=document.publish
wrong_team_denied=true
scope_cleared=true
~~~

### Why Did Each Call Produce That Result?

- **Alice + doc-1:** has publish permission, belongs to team-a, and doc-1 is owned by team-a. Advice allows it, and the target runs exactly once.
- **Bob + doc-1:** Bob only has read permission, so he is denied before business logic runs.
- **Alice + doc-2:** has publish permission but is not in team-b, so she is denied by resource scope.
- **After every call:** `Scope.call` restores the previous context or removes the `ThreadLocal` in `finally`, avoiding retaining the principal on the thread after the scope ends.

**Demo limitations:** `Identity` and `Scope` are educational code running in a single process; a caller able to execute Java code within the same trust boundary can construct `Identity` and call `Scope.call`. In a real system, principal creation, target objects, and scope-attaching APIs must be governed at the authentication boundary. The document ownership map in the demo is assumed immutable trusted data, whereas real data must be looked up with tenant isolation and consistent policies. The proxy protects only calls going through it: calling `DocumentServiceImpl` directly bypasses the advice. `ThreadLocal` suits synchronous demos and does not automatically protect background tasks. Real systems should use structured auditing/logging and thoroughly tested policy services/logic.

## 9. Nested Calls and Scope Stacking

One invocation can call another invocation. If a delegated context needs to be used temporarily, the right behavior is to **restore the parent invocation's context**:

~~~text
outer invocation: subject Alice
    inner invocation: delegated subject Service-X
    inner ends -> restore Alice
outer ends -> remove context
~~~

Calling `remove()` in the inner invocation without restoring leaves the outer invocation without a principal. Conversely, forgetting `remove()` after the outer invocation leaks context to the next task on the same pooled thread.

However, pushing/popping a principal does not create delegation authority on its own. Delegation scope, actor, effective subject, expiry, and resource must all be verified. **Do not allow switching the principal to admin simply by calling a helper**.

## 10. Delegated Authority and Confused Deputy

Distinguish:

- **Authenticated actor:** the entity genuinely authenticated at the entry point (e.g., `report-service`).
- **Effective subject:** the subject on whose behalf the policy is evaluated (e.g., Alice).
- **Delegation:** valid evidence that the actor is allowed to perform a specific action for the subject.
- **Resource scope:** permitted resources, which may be narrower than the actor's default permissions.
- **Audit identity:** retain both the real actor and the acted-for subject, if appropriate under security policy.

Example:

~~~text
actor = report-service
effective_subject = alice
delegated_action = report.export
delegated_resource = report-17
delegation_expiry = 2026-10-20T03:00:00Z
~~~

Do not use a highly privileged service account to automatically approve every caller request; this creates a **confused deputy** risk where a privileged component is used to perform work the caller has no right to do. Delegated capabilities must restrict action, resource, tenant, and duration.

## 11. Permissions Can Change Between Check and Use

**TOCTOU (time-of-check to time-of-use)** occurs when an ALLOW check becomes stale before side effects occur:

~~~text
T1: advice verifies Alice can publish doc-1
T2: permission is revoked or doc-1 changes owner
T3: business logic publishes based on the stale ALLOW
~~~

Depending on the system, you may need to:

1. Read authoritative resource state and write within the same appropriate transaction/snapshot.
2. Check version on update/commit, not only at entry.
3. Re-authorize before side effects after a long wait.
4. Limit validity duration or policy version of authorization decisions.
5. Establish clear rules for tasks scheduled before permissions were revoked.
6. Distinguish permission to **submit a job** from permission to **execute a job**.

Around advice checking at method entry **does not automatically solve all race conditions** in databases or distributed workflows. Resource security invariants must be upheld at the authoritative update point where needed.

## 12. Asynchronous Workflows and Permission Lifecycle

When a method returns a `Future`/`CompletionStage` or merely enqueues work, the invocation returns before the task finishes. A context attached to the caller thread has usually closed before the worker runs.

**Do not:**

- Use the caller's `ThreadLocal` inside an executor without propagating context.
- Capture a mutable request/session and hold it for hours.
- Keep the caller's scope open until a callback runs on another thread.
- Trust a permissions snapshot forever even if tokens expire or policies change.
- Use a service admin broader than the scope needed for a task.

**Do:**

- Capture an immutable context snapshot from a trusted source, retaining only truly needed fields.
- Pass it explicitly to tasks/callbacks.
- Attach/detach on the worker inside `try/finally`.
- Define policy check points: at submission, at execution, and at commit depending on risk.
- Apply least privilege, expiry, revocation, and appropriate actor/subject auditing.
- Check cancellation and timeouts: a timed-out handle does not prove the background task has stopped and finished cleanup.

Note that a `CompletionStage` may complete exceptionally after the method returns: the decision **allowed to submit work** does not mean the work **succeeded**. Authorization logs and business outcome logs must be kept distinct.

## 13. Policy Decisions with Caching and Missing Data

If the authorization service, principal data, permissions, or resource metadata are unavailable, an **unable to confirm permission** state should be handled as fail-closed for protected operations. Do not default to allowing access just to reduce latency.

Caching authorization decisions requires keying by subject, action, resource, tenant, policy version, and relevant attributes. A cache key containing only the resource ID is dangerous: Alice's ALLOW could be wrongly reused for Bob. Caches must have TTL and invalidation upon permission revocation.

When policies depend on resource status, tenant, or owner, cached snapshots must be fresh enough per safety requirements. **Authentication caches** and **authorization caches** have different purposes/lifecycles; a valid token does not guarantee resource permissions still remain.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting unverified roles/tenants in payload | Caller escalates privileges | Take only from trusted authentication/identity sources |
| Checking only `principal != null` | Any user can access | Check action + resource + policy |
| Checking permission while ignoring tenant | Cross-tenant access | Resource-scoped authorization |
| Storing context in global mutable variables | Identity mix-ups across requests | Per-invocation scope |
| Not cleaning up `ThreadLocal` | Thread pool retains old principal | `try/finally`, restore/remove |
| Assuming `ThreadLocal` propagates across async | Worker has missing or wrong context | Pass snapshot, attach on worker |
| Proxy has bypass paths | Calls run without going through advice | Check all entry paths; domain invariants |
| Accepting old ALLOW indefinitely | Permission revocation has no effect | Expiry/revalidation/version check |
| Allowing on policy service error | Undetermined permission becomes ALLOW | Fail-closed appropriately |
| Switching principal to internal admin | Confused deputy | Scoped and audited delegation |
| Checking only one item in a batch | Unauthorized access to other items | Check every resource |
| Logging full tokens and context | Credential and sensitive data leaks | Audit allowlist, redaction, access control |

## 15. Auditing Access Decisions Without Leaking Secrets

An aspect can record a decision, but must distinguish:

- **Authorization decision:** ALLOW or DENY at evaluation time.
- **Invocation execution outcome:** whether the business method succeeded or failed.
- **Durable business change:** whether the change committed, which may happen later.

An ALLOW decision is **not** a "document published" event. If business logic later fails, the audit should accurately reflect both milestones.

Example sanitized event:

~~~json
{
  "event": "authorization_decision",
  "operation": "document.publish",
  "outcome": "deny",
  "reason_code": "RESOURCE_SCOPE_MISMATCH",
  "correlation_id": "req-42"
}
~~~

Do not log passwords, bearer tokens, private keys, authorization headers, or entire request objects. Subject IDs can also be personal data; apply appropriate access control, retention, and masking. When auditing has mandatory completeness requirements, design dedicated storage and consistency; advice calling an ordinary logger does not automatically provide transactional guarantees.

## 16. Advice Ordering and Different Call Paths

A call chain might look like:

~~~text
TracingAdvice
   -> AuthorizationAdvice
       -> TransactionAdvice
           -> businessOperation
~~~

Checking before `TransactionAdvice` can avoid opening a transaction for a denied command. However, actual ordering depends on configuration and AOP mechanism. If retry advice wraps outside authorization, each attempt may be evaluated; if authorization wraps outside retry, permissions may only be checked once. For long-latency operations or mutable permissions, choose appropriately and test.

Questions to ask:

- Does the pointcut select the right methods with side effects, or miss overloads?
- Do internal calls within the same object go through the proxy?
- Do batch endpoints, jobs, message listeners, or CLIs call the target directly?
- Are annotations placed on interfaces found on implementations under the current mechanism?
- For sensitive permissions, which invariants must be checked near storage commit?
- Could a policy denial be retried infinitely by another retry layer?
- Do error response codes accidentally disclose whether a resource exists or which tenant owns it?

Pointcut design must be accompanied by test coverage, not merely reliance on class names or annotations.

## 17. Testing Meaningful Cases

| Scenario | Expectation |
| --- | --- |
| Valid principal, right action and resource | Target called exactly once |
| Principal lacking permission | DENY, target not called |
| Right permission but wrong tenant/owner | DENY, target not called |
| Missing context | DENY |
| Expired/revoked context | DENY or re-authorize per policy |
| Policy service failure | Never accidentally ALLOW |
| Business logic throws exception | Advice preserves exception, cleans up scope |
| Two concurrent callers with different principals | Contexts do not mix |
| Nested invocation with delegated subject | Restores parent context |
| Thread pool reuse | No old principal leakage |
| Async task starting after caller returns | Correct snapshot and separate worker scope |
| Resource changes owner between check and update | Anti-TOCTOU policy is not bypassed |
| Batch containing a forbidden resource | Whole invalid batch is not authorized |
| Direct call bypassing proxy | Call path is protected |
| Input containing forged role/tenant | Not promoted into trusted context |
| Access decision logged | Contains no tokens or secret data |

A particularly useful test is a spy counting target invocations. In DENY cases, the count must be **0**; normal ALLOW must be **1**. Beyond advice unit tests, run integration tests over real entry paths and multiple threads to detect bypasses, lost context, or context leaks.

## 18. Implementation Workflow

**Step 1. Identify trust boundaries:** who authenticates identities? Which modules are allowed to create/attach contexts and receive delegations?

**Step 2. Enumerate protected operations:** each action corresponds to a clear business operation and resource resolver; mark sensitive side effects.

**Step 3. Design the authorization model:** subject, permissions, tenant/resource metadata, state, delegation scope, and temporal conditions.

**Step 4. Choose context transport:** explicit parameters when appropriate; thread scope with restore/remove for synchronous processing; task-scoped immutable snapshots for async.

**Step 5. Order advice properly:** authorization before side effects, proceed exactly once; coordinate retry/transaction/audit semantically.

**Step 6. Ensure full enforcement:** inspect proxy/weaving and all entry points; keep appropriate domain/storage checks where invariants must be protected.

**Step 7. Design revocation, expiry, and TOCTOU handling:** policy caches do not live forever; re-check at appropriate points, especially in long-running workflows.

**Step 8. Test behavior and operations:** allow/deny, nested calls, concurrency, thread reuse, async, direct calls, policy failures, and sensitive data auditing.

## 19. Takeaways

- Identity must come from a **trusted authentication source**, not from caller-supplied parameters.
- Context must bind to **a single invocation**, including specific principal, action, and resource.
- AOP helps enforce checks consistently, but you must verify **every call path is protected**.
- **Deny by default** when permission cannot be proven; policy errors must not become ALLOW.
- For resource-level permissions, **permissions do not replace tenant/owner checks**.
- Scopes must have a **clear lifecycle** and clean up even on exceptions; async needs its own task-scoped context.
- Delegation must preserve **the real actor, effective subject, and delegation limits**, avoiding confused deputy.
- Permissions can expire or be revoked; authorization at method entry does not automatically fix races at commit.
- ALLOW/DENY logging must be distinguished from business outcomes and protect sensitive data.

**When identity and permissions are accurately bound to each invocation**, aspects can protect many use cases uniformly. Correctness comes from combining trusted context sources, resource-based policies, strict invocation lifecycles, and hard-to-bypass enforcement points.
