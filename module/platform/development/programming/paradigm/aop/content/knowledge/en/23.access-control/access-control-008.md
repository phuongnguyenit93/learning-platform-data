# Preventing Unintentional Disabling of Security Aspects in AOP

## 1. Why Is This a Core Security Requirement?

Aspect-Oriented Programming (AOP) allows placing security policies at join points without repeating full permission-checking logic in every business method. An advice can intercept a call, verify identity, permissions, data objects, or session state, and allow the target method to execute only when permitted.

Yet a security policy is meaningful only if **every execution path needing protection is forced through an effective checkpoint**. If a method can be invoked via another route skipping advice, a pointcut configuration accidentally misses it, aspect ordering lets a cache return early, or interception misconfiguration skips the check, the system may operate as if no protection exists.

Two concepts must be distinguished:

- **Correctly written aspect:** the permission-checking code denies invalid calls whenever it actually runs.
- **Comprehensively enforced policy:** all paths reaching sensitive operations are compelled to cross an authoritative checkpoint, leaving no bypass routes for unauthorized callers.

Proving the first alone is insufficient. This lesson's goal is designing security boundaries under the **no unprotected paths allowed** (*fail closed*) principle, analyzing cases where AOP is unintentionally disabled, and verifying that sensitive calls cannot execute without authorization.

## 2. Nature of a Security Aspect

In general AOP:

| Component | Role in Security | Risk If Misused |
| --- | --- | --- |
| **Join point** | Where calls/executions can be governed | Access paths exist that do not trigger instrumented join points |
| **Pointcut** | Selects positions where advice applies | Pointcut too narrow, misnamed, or misses overloads |
| **Before advice** | Checks preconditions before execution | Does not necessarily control outcomes/continuation paths |
| **Around advice** | Can block `proceed()`, deny, or run target | Early branch invokes `proceed()` before checking |
| **Proxy/decorator** | Intercepts calls traversing the wrapper | Callers hold raw target references and call directly |
| **Weaving/instrumentation** | Inserts advice at tool-supported join points | Weaving config lost; classes remain uninstrumented |
| **Security policy** | Decides who may do what on which resource | Incomplete checks or reliance on untrusted metadata |
| **Trusted context** | Carries principal, tenant, scope, request attributes | Caller spoofs it or contexts bleed across threads |

Security advice can be expressed as a flow:

~~~text
Caller
   |
   v
[Trusted entry point]
   |
   v
[Security advice / policy enforcement point]
   |
   +--> Unauthenticated / insufficient permission / policy error
   |       |
   |       +----> DENY; target does not run
   |
   +--> Permitted by current policy
           |
           +----> proceed() ---> Target / resource
~~~

**Not allowing through when information is missing** differs from "just try running the target and see." For a sensitive operation, if principal cannot be identified, required policy cannot be read, or permission cannot be proven, the default must deny or follow an explicitly designed fallback—never skip the check.

A security aspect is solely a **policy enforcement point**. It does not automatically protect entry points, native calls, direct database access, or other execution paths that the AOP tool cannot intercept.

## 3. Forms of Unintentional "Disabling"

A security aspect may exist in source code yet fail to run on certain paths.

### 3.1. Calling the Target Object Directly, Bypassing the Proxy

If callers are handed both `secureProxy` and `rawTarget`, they can call `rawTarget.delete(...)` without entering the invocation handler. Proxies protect only calls routed through them.

~~~text
Caller ---> SecureProxy ---> Authorization ---> Target
   |
   +-------------------- directly ------------> Target
                          (BYPASS)
~~~

Prevention: constrain architecture so sensitive targets are created and kept within trusted scope; expose only protected interfaces. Never treat a wrapper as a security boundary if untrusted code holds direct references or permission to call underlying resources.

### 3.2. *Self-Invocation* Inside the Target Class

A method already entered via a proxy can call another method on itself using `this.otherMethod()`. If AOP intercepts only via the proxy, the internal call skips that proxy.

~~~java
class DocumentService {
    void listDocuments() {
        deleteDocument("doc-7"); // direct call on this
    }

    void deleteDocument(String id) {
        // Operation requiring delete permission
    }
}
~~~

This is an illustrative snippet, not a standalone program. If advice applies only to `deleteDocument` via proxy, calling it internally from `listDocuments` can skip the delete permission check. If execution-join-point weaving is properly applied, outcomes can differ; base conclusions on the actual platform's behavior.

Design solutions should not rely on "tricking a proxy into calling itself." For sensitive operations, extract them to a separate service with only protected entry points, or place checks inside business/resource layers that internal calls cannot skip.

### 3.3. Incomplete Pointcut Coverage

Suppose a pointcut selects only methods carrying `@RequiresRole`. A new sensitive method is added, yet the author forgets the marker; that method escapes advice selection. Similarly, renaming packages, adding overloads, changing visibility, or refactoring interfaces can alter the join point set without causing compile errors in advice code.

Countermeasures:

- Define the **set of sensitive operations needing protection** explicitly from the business permission model.
- Use an **allowlist**: sensitive methods lacking a policy must be denied or prevent startup, rather than running freely.
- Run configuration/coverage checks at bootstrap or in tests; do not test only annotated methods.
- Check overloads, inherited methods, bridge methods, generic type erasure, package/signature changes, and pointcut precedence.
- Never treat "advice found in metadata" as sufficient proof; prove advice executes on **real calls**.

### 3.4. Platform Unable to Intercept That Join Point

Different AOP techniques carry distinct constraints:

| Technique | Common Scope | Risk |
| --- | --- | --- |
| Manual decorator | Calls passing through wrapper | Raw object can be called directly |
| Interface dynamic proxy | Methods called via interface proxy | Non-interface methods or direct target calls go unintercepted |
| Subclass proxy | Overridable methods called via proxy | `final`, `private`, constructors, `static`, or visibility block interception |
| Compile/load-time weaving | Supported and configured weaver join points | Build/load missing weaving, class-loading order, or other classloaders |
| Runtime instrumentation | Points with valid hooks/bytecode transforms | Module access, unloaded agent, untransformed classes, retransform errors |

Actual limits depend on the AOP engine and language; there is no rule saying "having an aspect intercepts every method." Reflection invoked on the **raw object** can still bypass a proxy. Runtime-controlled reflection does not conjure a proxy onto that call path either.

## 4. Security Is an Invariant Over the Call Graph

Instead of asking "was the advice written?", trace paths from *entry points* to sensitive actions:

~~~text
HTTP/CLI/Message/Job/Plugin entry
             |
             v
     Identity/context validated
             |
             v
      Authorization check
             |
             v
       Protected operation
             |
             v
       Data/resource write
~~~

A sound requirement takes the form: **for every path that can reach a protected operation, a valid policy check must have run for the right principal, action, and resource before any side effect occurs**, except explicitly authorized internal maintenance paths constrained by dedicated privileges.

Think of this as *complete mediation*: every resource access must be controlled at an effective choke point. Inserting an aspect on a few service methods does not prove the invariant if other APIs, background jobs, callbacks, maintenance tools, or direct resource accesses remain open.

Commonly missed paths:

- New endpoints or CLI commands going straight to repositories/resources.
- Scheduled jobs running under system identities without proper authorization scoping.
- Message consumers invoking implementations directly.
- Unit tests/bootstrap code creating objects via `new` without production proxies.
- Callbacks running after the initial call ended while still touching resources.
- Batch processors performing identical operations through a separate API.
- Dynamically loaded plugins/modules holding raw service references.

For sensitive operations, checking **where data/resources are actually touched** or at a trusted boundary traversed by all paths is far more reliable than relying solely on method shapes.

## 5. *Fail-Closed* Design and Policy Allowlists

A dangerous design:

~~~text
if policyExistsFor(method):
    checkPolicy(method)
return proceed()
~~~

When someone adds a new method and forgets a policy, calls succeed by default. For sensitive APIs, replace it with:

~~~text
policy = resolvePolicy(method, resource, action)

if policy missing:
    deny("Unmapped protected operation")

identity = readTrustedIdentity()
if identity missing:
    deny("Unauthenticated")

decision = authorize(identity, action, resource, policy)
if decision != ALLOW:
    deny("Forbidden")

return proceed()
~~~

This is pseudocode, not a standalone Java API. Three rules:

1. **Default deny:** new methods or unmatched metadata never implicitly gain access.
2. **Never execute then check:** authorization must complete **before side effects**. After-returning advice is unsuitable for preventing unauthorized actions.
3. **Never turn check failures into allow:** missing principals, policy resolution exceptions, policy source timeouts, or inability to prove permission must never reach `proceed()`.

If resources belong to a specific tenant or object, generic roles may not suffice. Policies must recognize **action** (read/update/delete), **resource ID**, **owner/tenant**, data scope, and request attributes per contract.

With *attribute-based access control* (ABAC), evaluate against trusted context from authentication; never accept `isAdmin=true` from an untrusted caller parameter as the final permission verdict.

## 6. Standalone Java 17 Example: Default-Deny Proxy

This example uses `java.lang.reflect.Proxy` to implement security advice on an interface. For methods lacking a policy in the lookup switch, the handler throws `SecurityException`. `erase` requires `ADMIN`; `view` requires `READER`. This is an educational model: principals come from an `AtomicReference` to simulate caller switches in a single-threaded program—**not** a secure authentication mechanism for production.

Create **`SecureAspectBoundaryDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

public class SecureAspectBoundaryDemo {
    enum Role { READER, ADMIN }

    record Caller(String name, Set<Role> roles) {
        Caller {
            roles = Set.copyOf(roles);
        }
    }

    interface DocumentApi {
        String view(String id);
        String erase(String id);
    }

    private static final class DocumentStore implements DocumentApi {
        @Override
        public String view(String id) {
            System.out.println("[target] view " + id);
            return "document:" + id;
        }

        @Override
        public String erase(String id) {
            System.out.println("[target] erase " + id);
            return "erased:" + id;
        }
    }

    static DocumentApi secure(Supplier<Caller> currentCaller) {
        DocumentApi target = new DocumentStore();

        return (DocumentApi) Proxy.newProxyInstance(
                DocumentApi.class.getClassLoader(),
                new Class<?>[] { DocumentApi.class },
                (proxy, method, args) -> {
                    Role required = switch (method.getName()) {
                        case "view" -> Role.READER;
                        case "erase" -> Role.ADMIN;
                        default -> throw new SecurityException(
                                "Unmapped protected operation");
                    };

                    Caller caller = currentCaller.get();
                    if (caller == null || !caller.roles().contains(required)) {
                        System.out.println("[guard] deny " + method.getName());
                        throw new SecurityException("Access denied");
                    }

                    System.out.println("[guard] allow " + method.getName());
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException error) {
                        throw error.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        AtomicReference<Caller> identity =
                new AtomicReference<>(new Caller(
                        "alice", Set.of(Role.READER)));

        DocumentApi api = secure(identity::get);
        System.out.println("view=" + api.view("doc-7"));

        try {
            api.erase("doc-7");
        } catch (SecurityException error) {
            System.out.println("blocked=" + error.getMessage());
        }

        identity.set(new Caller(
                "root", Set.of(Role.READER, Role.ADMIN)));
        System.out.println("erase=" + api.erase("doc-7"));
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac SecureAspectBoundaryDemo.java
java SecureAspectBoundaryDemo
~~~

Output:

~~~text
[guard] allow view
[target] view doc-7
view=document:doc-7
[guard] deny erase
blocked=Access denied
[guard] allow erase
[target] erase doc-7
erase=erased:doc-7
~~~

**What the example proves:**

- When the principal holds only `READER`, `view` proceeds to `DocumentStore`, while `erase` is denied **before the target runs**. No `[target] erase` line appears after the denied attempt.
- Once the principal holds `ADMIN`, `erase` is permitted and the target prints `[target] erase`.
- If a method is added to the interface while forgetting to add a rule to the switch, the handler throws "Unmapped protected operation"—implementing **default deny** at the proxy.
- `DocumentStore` is `private` and instantiated inside `secure(...)`; callers in the example receive only the `DocumentApi` proxy. This architectural pattern curbs exposing raw targets externally.
- The handler unwraps `InvocationTargetException` so business exceptions are not hidden by reflection wrappers; this is never an excuse to catch permission errors and permit access.

**Guarantee limits:** the example proves checks on calls **going through the proxy**. It does not turn dynamic proxies into a security sandbox against untrusted code in the same JVM, does not prove storage is protected from direct paths, does not enforce per-document ownership/tenant policies, and lacks real identity authentication. Production requires complete policies (principal + action + resource), trusted boundaries, and testing across all entry paths.

## 7. Why Relying Only on Annotations Is Unsafe

Markers, annotations, or metadata are ways to declare policies, not enforcement mechanisms. An annotation like `@Restricted` takes effect only when:

1. Metadata is present where the interceptor can read it.
2. The pointcut selects the exact method/join point carrying metadata.
3. The AOP platform actually installed the aspect on the right call path.
4. Advice genuinely executes before dangerous operations.
5. Advice holds accurate identity and policy data to decide.
6. The deny branch does not call `proceed()`.
7. No sensitive execution path bypasses that entire mechanism.

Clearly determine whether metadata belongs on interfaces or implementations, how inheritance/overrides behave, runtime annotation visibility, bridge methods, and overloads. Do not assume a runtime proxy reads implementation annotations if the handler receives an interface `Method`.

**Good verification rule:** an unprotected sensitive method should be an explicit startup/test failure, rather than implicitly treating "annotation not found as public." For genuinely public methods, declare an explicit `PUBLIC` policy in trusted config to avoid confusing "unlabeled" with "anyone may call."

## 8. Aspect Ordering Can Disable Protection

Suppose a call has both a security aspect and a caching aspect.

~~~text
A. Security outside cache:

security {
    cache {
        target
    }
}

B. Cache outside security:

cache {
    security {
        target
    }
}
~~~

In approach A, whether hit or miss, every call passes through `security`. In approach B, an outer cache hit can return data immediately without invoking inner advice—meaning **security does not run**. When cached content depends on caller permissions or permissions change, this can be a critical vulnerability.

Similarly, evaluate ordering relative to:

- **Retry:** must each attempt re-evaluate permissions, or can an authorization decision established at the boundary be reused? The rule must be explicit.
- **Fallback/circuit breaker:** a fallback returning data from another source must still obey the same policy if data is sensitive.
- **Transaction:** authorization should complete before side effects. If data authorization depends on mutable DB state, design consistency and anti-race protections.
- **Rate limit/quota:** if placed inside cache, cache hits may skip quota consumption even if policy demands limiting every request.
- **Audit:** logging once per caller access must hold on both cache hits and fallbacks.
- **Exception handler:** never convert `SecurityException` into a "success" value or generic error that lets the caller continue via another branch.

Performance optimization must never relocate security boundaries without security analysis. Choosing an order solely because it is "faster" is flawed.

## 9. Identity, Tenants, and Invocation Context

A security aspect typically depends on **who is calling**, **what they are permitted to do**, **on which resource**, and **in what context**:

~~~text
AuthorizationDecision =
    policy(principal, action, resource, tenant, context)
~~~

Principals must come from authenticated sources, not directly from untrusted caller-declared parameters. Under role-based access control (RBAC), an `ADMIN` role does not automatically grant access across all tenants or all objects; add appropriate ownership/tenant rules.

When using thread-bound contexts like `ThreadLocal`:

- Executors/callbacks can run on different threads and **do not automatically inherit** the caller's context.
- Thread pools reuse threads; contexts not properly cleaned up expose old identities to subsequent requests.
- A callback continuing after a request may run with an expired identity or revoked permissions.
- When security context is missing, never assign a privileged role just to "let the job run."
- Context propagation must be performed by trusted components with explicit lifetimes and delegation scopes.

For legitimate background tasks, use a system identity with **least privilege** tailored to that job and purposefully granted. Never copy the caller's privileges onto workers indefinitely without considering expiration, scope, or revocation.

## 10. Data-Aware Authorization: Preventing *Time-of-Check to Time-of-Use*

Suppose advice verifies the caller can edit a document, and then the target performs lengthy work before writing data. Meanwhile, ownership/permissions may change. This is *time-of-check to time-of-use* (TOCTOU).

~~~text
T0: advice checks caller has permission on document X
T1: permission/owner of X changes
T2: target writes X based on stale decision
~~~

There is no single universal fix across all systems. For data requiring strong consistency, evaluate permissions within the same protecting data boundary using version checks, transactions, or conditional updates. Specify whether policies allow **permissions at request start** or require **permissions at commit time**.

Thus, an advice checking roles only at method entry is often **insufficient** when authorization depends on concurrently mutable resource state. AOP helps centralize policies, yet decision placement must align with data semantics.

## 11. Security Error Handling and Fail-Closed Rules

A dangerous implementation bug:

~~~java
try {
    verifyPermission();
} catch (Exception error) {
    log(error);
}
return proceed(); // Still executes target when check errors.
~~~

This is illustrative code, not a standalone program. If `verifyPermission()` fails due to unreachable policies or identity, execution falls through to `proceed()`, causing unintentional *fail open*.

A safer design:

~~~text
try:
    decision = evaluatePermission(trustedIdentity, action, resource)
catch policyFailure:
    recordFailureSafely()
    deny()

if decision != ALLOW:
    deny()

return proceed()
~~~

This too is pseudocode. In systems with rich decision models (`PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`), only valid `PERMIT` proceeds per policy. Never equate `NOT_APPLICABLE` or `INDETERMINATE` with public access.

If required policies cannot be read, define clear denial behavior, record the incident, and handle per severity. On system errors, return suitable responses without leaking policy details, other identities, or internal structure to callers.

### Errors Thrown Inside Targets Differ from Authorization Errors

If authorization succeeded and the target then throws a business error, advice should not swallow it and return arbitrary data. Preserving causes and error paths prevents callers from mistakenly thinking an operation succeeded. Conversely, if a caller lacks permission, **never invoke the target to trigger an error and use that error as authorization**.

Distinguish audits for "unauthorized request denied" from "method executed and failed"; they are distinct security events.

## 12. Asynchronous Paths, Callbacks, and Post-Return Execution

A method returning `CompletionStage<T>` may simply schedule work and return immediately. Even if advice checks permissions before returning, actual work runs later on another executor.

Mandatory questions:

1. Is authorization at `T0` sufficient per contract, or must the worker recheck permissions when touching the resource?
2. Does the worker receive identity/tenant scope through a trusted mechanism?
3. Can permissions be revoked before the worker runs?
4. Could results/callbacks send sensitive data to another subscriber?
5. If the future is canceled, are already-emitted side effects handled properly?
6. If a stage completes exceptionally, could fallback branches emit unauthorized data?

An advice at method return **does not automatically intercept every continuation**. With `Flow.Publisher<T>` or lazy streams, actual operations may start only upon subscription, and one publisher can serve multiple subscriptions. Choose proper authorization boundaries at subscription/resource access and govern permissions/tenants per execution per contract.

Avoid caching a `CompletionStage` or publisher holding tenant-specific data and sharing it across tenants just because business parameters match. Never treat a normally returned future as proof the task was safe or succeeded.

## 13. Bypasses Outside AOP: Resource Boundaries and Least Privilege

Even if every method on an interface carries security advice, any component with direct access to databases, filesystems, network clients, or process memory can affect resources without crossing that interface. Therefore:

- Limit leaking target references and resource handles.
- Grant component/resource permissions by **least privilege**; read-only code must not automatically hold delete rights.
- Place policies at boundaries covering all entry paths, not solely UI/transport layers.
- Use resource-native access controls where possible, especially for multi-tenant data or dangerous actions.
- Separate public APIs from internal APIs; require explicit authorization for internal paths with special privileges.
- Never rely on renaming methods/packages or hiding annotations as security barriers.

Java code running inside the same process with full privileges has many alternate access paths; dynamic proxies are not isolation sandboxes against arbitrary malicious code. Security AOP excels at enforcing application policies and curbing programming errors, when paired with sound architecture and resource-level permissions.

## 14. Verifying That Security Aspects Cannot Be Skipped

Security testing is more than "advice was called" or "one unauthorized request was blocked." Verify **uncovered paths**, **new methods**, **cache hits**, **self-invocation**, and **policy engine failures**.

| Test Case | Outcome to Prove |
| --- | --- |
| Authorized caller via proxy | Advice allows and target executes accurately |
| Unauthorized caller via proxy | Denied **before** side effects; target execution count stays 0 |
| Missing identity | Denied; never auto-selects a privileged principal |
| Insufficient role on resource/tenant | Denied, even when same method/input is cached |
| New sensitive method lacking policy | Startup fails or default-denies; never runs unguarded |
| Self-invocation from low-privilege method to sensitive method | No bypass path; boundary or verified real weaving blocks it |
| Direct call to implementation/raw target | Unreachable from untrusted code or resource still enforces permissions |
| Cache hit / fallback | Mandatory policies still evaluated |
| Multiple aspects present | Ordering guarantees permission checks run before any short-circuit |
| Policy source error/timeout | Fail closed; never proceeds |
| Proxy/weaving not activated | Health/startup check fails or tests catch it immediately |
| Callback / executor / scheduled job | Accurate identity and permissions where real operation runs |
| Permission revoked mid-processing | Behavior matches consistency policy |
| Exception from target | Business error never masked as fake authorization success |
| Overloaded/inherited/bridge method calls | Coverage matches protected operations list |

Ideally maintain a **permission matrix** across every action/resource with corresponding negative tests; use counters or real data assertions to confirm targets do not execute on denial. For operations with side effects, logging denial is insufficient if the side effect already occurred before logging.

### Build/Startup Checks

If a system maintains a registry of protected operations, fail-fast checks can be used:

~~~text
for each exposed operation:
    if operation requires protection:
        assert interceptable(operation)
        assert policyMapped(operation)
        assert targetNotExposedThroughUncheckedPath(operation)

assert securityAdviceRegistered()
assert aspectOrderSatisfiesPolicy()
assert policyRepositoryReachableOrFailClosed()
~~~

This is pseudocode expressing verification invariants. Determining global "unchecked paths" may require integration tests, architectural analysis, and code reviews; a simple reflection loop cannot prove the entire call graph by itself. Even so, fail-fast checks effectively catch common misconfigurations before production handles traffic.

### Runtime Observability

Track allow/deny counts and policy error categories via proper audit records while avoiding logging tokens, secrets, or sensitive details. Monitor anomalies: sensitive operations succeeding without corresponding authorization traces. However, telemetry is a detection signal; **it never replaces enforcement**. If auditing fails, policy must dictate whether that blocks execution or only logs an observability error, based on business and compliance needs.

## 15. Common Mistakes and Remedies

| Mistake | Why Dangerous | Proper Design |
| --- | --- | --- |
| Treating annotations as proof of protection | Annotations do not self-intercept | Verify proxy/weaving and protected call paths |
| Creating target and handing out both raw target and proxy | Callers gain direct paths | Expose only protected interfaces, govern resources |
| Forgetting self-invocation | `this.method()` calls can skip proxies | Move enforcement to firm boundaries or use supporting weaving |
| Pointcuts matching only a few method names | New/renamed methods go unchecked | Allowlist/fail-fast coverage |
| On policy error, logging then calling `proceed()` | Fail open | Deny whenever permission cannot be proven |
| Cache placed outside security | Hits skip inner security advice | Ensure authorization sits on always-executed paths |
| Checking roles only, ignoring tenant/resource | Allows reading/modifying others' resources | Policies using principal/action/resource/context |
| Passing identity via global variables | Context bleeds across requests | Scoped trusted context and cleanup |
| Assuming `ThreadLocal` follows callbacks | Workers may miss or see stale context | Propagate context safely, re-verify at resource if needed |
| Checking after calling target | Side effects already happened | Authorize before execution |
| Testing only for "deny log" | Target may still have run | Verify side effects and execution counts |
| Defaulting to "public" when policy missing | Missing metadata becomes a bypass | Default deny or explicit `PUBLIC` declarations |
| Treating proxies as absolute security sandboxes | Same JVM has other access paths | Least privilege and resource-level enforcement |
| Ignoring TOCTOU | Permissions change between check and write | Consistent policy at resource boundaries |
| Testing only HTTP paths | Jobs/consumers/CLIs can bypass | Test every entry path |

## 16. Implementation Checklist

Before trusting a security aspect to guard sensitive operations, answer:

1. Which **actions/resources require protection**, including background tasks and internal entry points?
2. Do all execution paths reaching the action pass a policy enforcement point? If not, what checkpoint remains at the resource?
3. Do pointcuts match the exact methods/interfaces/overloads and proxy/weaving technique in use?
4. Are there `final`/`private` methods or self-invocation paths preventing advice from running?
5. Are raw targets/resources exposed to unauthorized code?
6. When policy/identity is absent, errored, or unknown, does the system **deny by default**?
7. Does only authoritative `ALLOW` reach `proceed()`, prior to side effects?
8. Are permissions bound to exact principal, tenant, action, resource, and versioned data?
9. Do caches/fallbacks/retries and aspect ordering ever skip security?
10. For callbacks/async/publishers, are policies checked at actual access times and threads?
11. Are fail-fast checks run when adding sensitive methods or changing interception config?
12. Have negative tests proven **targets do not execute** and data remains unaltered on denial?
13. Do audits/metrics help detect un-authorized paths without leaking sensitive data?
14. Are resource permissions constrained to limit blast radius if AOP coverage ever errs?

## 17. Conclusion

Security aspects can centralize access-control policies, yet their effectiveness depends on **call paths truly being intercepted**, **complete pointcuts**, **advice ordering**, **trusted identity context**, and **default denial when policies or data are missing**. A call bypassing a proxy, a new method lacking metadata, or a cache hit occurring before security checks can all unintentionally disable an aspect.

A resilient design places authorization at a boundary every sensitive operation must cross, avoids exposing direct paths to targets/resources, runs fail-fast checks and negative tests across all entry paths, and maintains permission controls at appropriate resource layers. **A security aspect protects only the calls it genuinely controls**, making coverage guarantees and fail-closed principles just as important as writing accurate permission-checking logic.
