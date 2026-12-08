# Do Not Infer Permissions Solely from Method Names or Parameter Types in AOP

## 1. The Security Problem to Solve

**Aspect-Oriented Programming (AOP)** is often used to place access control at shared execution points. A *pointcut* identifies the *join points* to intercept; an *advice* checks permissions before allowing the underlying operation to run. This approach is helpful when many methods share a need for consistent authentication and authorization.

However, there is a dangerous mistake: **treating a method name or parameter type as proof that the caller is authorized to execute the operation**. Names such as `getUser`, `readPublic`, `adminUpdate`, `deleteById` and types such as `AdminRequest`, `UserId`, `DocumentDto` only describe software structure. They do not prove an authenticated identity, a valid role, permission on the target resource, or runtime usage conditions.

For example, two calls both taking the form `readDocument(String documentId)` might access two documents belonging to different owners or tenants. Within the very same method, document A may be permitted while document B must be denied. Conversely, a method named `getSecret` may return accessible data to an authorized subject. The decision depends on **actor – action – object – context**, not on the superficial appearance of the function name.

Core principle:

> **Names/types provide information to identify points needing protection or how to extract data under a verified contract; they do not themselves become a source of authorization.**

In this lesson, "inferring permissions" means taking a structural signal that is untrusted regarding authority and concluding `allow` / `deny`. Using a method name to **locate an explicitly declared policy** is valid; using a rule like "methods starting with `get` can be called by anyone" to **decide whether access is granted** is unsafe.

## 2. Structure of a Proper Authorization Decision

An access control decision typically requires at least four elements:

| Element | Question | Example |
| --- | --- | --- |
| **Subject / principal** | Who is requesting? Is the identity authenticated? | User `alice` belonging to `tenant-1` |
| **Action / permission** | What operation do they want to perform? | `document.read`, `document.publish` |
| **Resource / object** | Which specific object does the operation affect? | Document `doc-7` owned by `alice` |
| **Context / environment** | What conditions must hold at check time? | Tenant match, step-up authentication, document status, permission expiry |

A policy can be expressed as:

`allow = policy(principal, action, resource, context)`

Inputs must come from appropriately trusted origins:

- **Principal** comes from a trusted authentication boundary; usernames, roles, tenants, or step-up flags sent by the client are not proof.
- **Action** is mapped explicitly from the protected operation to a business permission; do not guess from method name prefixes/suffixes.
- **Resource** must be identified per the API contract, and its authorization attributes retrieved from an authoritative data source. `String documentId` is only a lookup key, not evidence of caller permission.
- **Context** includes session conditions, organizational policies, time, state, tenant scope, or step-up auth evidence; it must be protected against tampering and updated appropriately.

An allow rule could be:

`canPublish = authenticated && sameTenant && isOwner && strongAuthenticationVerified`

The system must also define what happens when attributes are absent, no policy is declared, the authorization backend fails, or the caller has no identity. The safe default is **deny by default / fail closed** at boundaries requiring authorization. Errors while fetching policy data must never turn into allow.

### Authentication, Authorization, and Validation Are Not the Same Task

- **Authentication:** identifies and verifies the caller's identity.
- **Authorization:** decides whether that identity may perform a *specific action on a specific resource*.
- **Validation:** checks whether input data conforms to format/range constraints, e.g., non-empty ID, positive amount, valid payload.

A parameter of type `AdminRequest` can pass validation and still fail authorization. Likewise, an `ADMIN` role inside a token still requires verifying signature, issuer, audience, expiration, scope, and usage conditions per the authentication system; seeing the string `ADMIN` is not enough to trust it.

## 3. Very Common Wrong Inferences

### 3.1 Guessing Permissions from Method Names

An illustrative **unsafe counterexample**:

~~~java
// UNSAFE: solely to illustrate a policy mistake.
boolean canInvokeByName(String methodName) {
    return methodName.startsWith("get")
        || methodName.startsWith("list")
        || methodName.contains("Public");
}
~~~

A method named `getPayroll` or `listCredentials` may access sensitive data; starting with `get` does not make it public. A method named `deleteExpiredCache` may be a legitimate background task needing no user permission at the application layer; starting with `delete` is also insufficient to determine the exact rule. Renaming a method or creating an alias can accidentally change security outcomes if policies are inferred from names.

Writing hundreds of regexes on names does not solve the problem: overloads share names, names change during refactoring, wrappers/decorators may use different names, and resource-level authorization remains missing.

### 3.2 Guessing Permissions from Parameter Types

An **unsafe counterexample**:

~~~java
// UNSAFE: Class<?> does not say who has been granted permission.
boolean isPrivilegedByParameterType(Class<?> type) {
    return type.getSimpleName().equals("AdminRequest")
        || type.getSimpleName().endsWith("TrustedInput");
}
~~~

A caller can construct an `AdminRequest` from JSON or call the constructor directly if the class is not restricted; a data class bearing a privileged name is not proof the caller was granted privileges. `String`, `UUID`, `long`, or `DocumentDto` can carry resource IDs belonging to anyone. Generic types also undergo `type erasure` at runtime, making inference from incomplete reflection data even less sound.

Similarly, a parameter named `ownerId` does not prove that ID is the authenticated subject; accepting `userId` from a request and comparing it against another field can open identity-spoofing vulnerabilities. Obtain resources, owners, and tenants only from verified sources.

### 3.3 Superficially Inferring Permission from Annotations or Role Names

An annotation like `@RequiresPermission("document.read")` can serve as an **explicit policy lookup key**. However, the annotation itself does not prove the principal is allowed. Advice must still evaluate the policy against the actual principal and resource.

Role-based access control (RBAC) expresses permissions by role; attribute-based access control (ABAC) adds attributes of subject, resource, and context. Often RBAC and ABAC are combined. Regardless, both models require **trusted attribute provenance** and policy evaluation at the right time.

## 4. The True Role of Pointcuts and Advice in Access Control

An AOP design should clearly separate two steps:

1. **Select points to protect:** pointcuts identify join points based on software structure, annotations, or an explicitly declared list of operations.
2. **Decide permission:** advice retrieves the principal from a trusted context, resolves the action from policy binding, locates the resource, and evaluates permission. Only when permitted does it execute the original behavior.

Overview:

~~~mermaid
flowchart TD
    A[Request enters system] --> B[Authenticate at trust boundary]
    B --> C[Execution point via AOP pointcut]
    C --> D[Resolve action from explicit mapping]
    D --> E[Resolve resource and real context]
    E --> F{Policy allows?}
    F -->|No or missing data| G[Deny, do not run business logic]
    F -->|Yes| H[Execute business logic once]
    H --> I[Return original result or error]
~~~

**Advice responsibilities:**

- Deny when a protected operation lacks a policy binding, or the mapping is broken.
- Do not take an "authenticated" principal from caller-chosen parameters.
- Do not blindly trust permission attributes passed in DTOs/HTTP bodies.
- Ensure `proceed` or the original business call executes only after authorization is granted and is not invoked repeatedly.
- Preserve business results and errors once execution is permitted.
- Distinguish access-denial errors from business errors; do not expose sensitive info in exception messages.
- Do not let telemetry/auditing turn a deny decision into allow; handle observability failures under a separate policy.

**A limitation to state clearly:** AOP is a way to *apply* policies at join points; it does not supply an identity provider, policy store, transactional consistency, or security boundary for every call path. If a call bypasses the interception point, this mechanism cannot protect that path.

## 5. Standalone Java 17+ Example: Explicitly Declared Actions, Resource-Dependent Permissions

This example illustrates a `Documents` interface protected by a JDK dynamic proxy and a `@Guarded` annotation. The annotation **specifies the action key**; the advice does not infer "allowed" from the names `read`/`publish` or the `String` parameter type. The policy reads real document info, the current principal, and step-up authentication status.

The program uses a simulated `ThreadLocal` context **solely to emulate a completed authentication boundary**. In a real system, the principal must be set by a trusted authentication component, and untrusted code must never be allowed to call `withUser` arbitrarily to spoof identity. The proxy in the example also does not replace protecting all data-store access paths; later sections explain how to secure real boundaries.

**File: `ExplicitPolicyAspectDemo.java`**

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Map;
import java.util.Set;
import java.util.function.Supplier;

public class ExplicitPolicyAspectDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Guarded {
        String value();
    }

    record User(String id, String tenant, boolean mfa, Set<String> roles) {}
    record Document(String id, String tenant, String owner, String body) {}

    static final class AccessDenied extends RuntimeException {
        AccessDenied() {
            super("Access denied");
        }
    }

    interface Documents {
        @Guarded("document.read")
        String read(String documentId);

        @Guarded("document.publish")
        String publish(String documentId);
    }

    static final class Repository {
        private final Map<String, Document> data = Map.of(
            "doc-7", new Document(
                "doc-7", "tenant-A", "alice", "draft contents"
            )
        );

        Document find(String id) {
            return data.get(id);
        }
    }

    static final class DocumentOperations implements Documents {
        private final Repository repository;

        DocumentOperations(Repository repository) {
            this.repository = repository;
        }

        @Override
        public String read(String id) {
            return repository.find(id).body();
        }

        @Override
        public String publish(String id) {
            // Write operation represented by a deterministic result in the demo.
            return "published " + repository.find(id).id();
        }
    }

    static final class Policy {
        static boolean isAllowed(User user, String action, Document doc) {
            if (!user.tenant().equals(doc.tenant())) {
                return false;
            }

            return switch (action) {
                case "document.read" ->
                    user.id().equals(doc.owner())
                    || user.roles().contains("reviewer");

                case "document.publish" ->
                    user.id().equals(doc.owner()) && user.mfa();

                default -> false;
            };
        }
    }

    // In the demo, calling withUser in main simulates authenticated input.
    // Production must obtain identity from a trusted authentication boundary.
    private static final ThreadLocal<User> CURRENT = new ThreadLocal<>();

    static void withUser(User user, Runnable work) {
        User old = CURRENT.get();
        try {
            CURRENT.set(user);
            work.run();
        } finally {
            if (old == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(old);
            }
        }
    }

    static Documents secured(Documents target, Repository repository) {
        InvocationHandler advice = (Object proxy, Method method,
                                    Object[] args) -> {
            if (method.getDeclaringClass() == Object.class) {
                // Safe behavior of the proxy object itself.
                return switch (method.getName()) {
                    case "toString" -> "SecuredDocumentsProxy";
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "equals" -> proxy == args[0];
                    default -> throw new UnsupportedOperationException();
                };
            }

            Guarded binding = method.getAnnotation(Guarded.class);
            User user = CURRENT.get();

            if (binding == null || user == null || args == null
                || args.length != 1 || !(args[0] instanceof String id)) {
                throw new AccessDenied();
            }

            // Use parameter position/type per API contract only to extract the ID.
            // The String type is never a basis for granting permission.
            Document doc = repository.find(id);
            if (doc == null
                || !Policy.isAllowed(user, binding.value(), doc)) {
                throw new AccessDenied();
            }

            try {
                // Forward exactly once only after permission is granted.
                return method.invoke(target, args);
            } catch (InvocationTargetException error) {
                throw error.getCause();
            }
        };

        return (Documents) Proxy.newProxyInstance(
            Documents.class.getClassLoader(),
            new Class<?>[] { Documents.class },
            advice
        );
    }

    static void check(String label, Supplier<String> action) {
        try {
            System.out.println(label + "=" + action.get());
        } catch (AccessDenied denied) {
            System.out.println(label + "=DENIED");
        }
    }

    public static void main(String[] args) {
        Repository repository = new Repository();
        Documents documents = secured(
            new DocumentOperations(repository), repository
        );

        withUser(new User("alice", "tenant-A", false, Set.of()), () -> {
            check("alice-read", () -> documents.read("doc-7"));
            check("alice-publish-no-mfa", () -> documents.publish("doc-7"));
        });

        withUser(new User("alice", "tenant-A", true, Set.of()), () ->
            check("alice-publish-mfa", () -> documents.publish("doc-7"))
        );

        withUser(new User("bob", "tenant-A", false,
                          Set.of("reviewer")), () ->
            check("bob-read", () -> documents.read("doc-7"))
        );

        withUser(new User("eve", "tenant-B", true,
                          Set.of("reviewer")), () ->
            check("eve-read", () -> documents.read("doc-7"))
        );

        check("anonymous-read", () -> documents.read("doc-7"));
    }
}
~~~

Run command with JDK 17+:

~~~bash
javac ExplicitPolicyAspectDemo.java
java ExplicitPolicyAspectDemo
~~~

Deterministic stdout:

~~~text
alice-read=draft contents
alice-publish-no-mfa=DENIED
alice-publish-mfa=published doc-7
bob-read=draft contents
eve-read=DENIED
anonymous-read=DENIED
~~~

**Explanation of each decision:**

1. `alice` belongs to `tenant-A` and owns document `doc-7`, so `document.read` allows it.
2. When `alice` lacks `mfa`, `document.publish` is denied **even for the same person and same document**.
3. Once `alice` has valid `mfa` in the simulation, `document.publish` is allowed.
4. `bob` has the `reviewer` role in the same tenant, so reading is allowed; this role does not include publish permission.
5. `eve` has the `reviewer` role but in a different tenant; tenant checks run first and reading is denied.
6. When `CURRENT` holds no principal, the outcome is deny.

In the example, `String` only helps locate the ID within the declared operation's arguments. Read/write permissions come from `Guarded` and `Policy`, combined with owner/tenant retrieved from `Repository`. If a new method is added to the interface without `@Guarded`, the proxy **denies** rather than allowing by default.

**Guarantee scope:** This is a simulation of policy and forwarding via a *dynamic proxy*, not a complete authentication system. `withUser` is called directly in `main` to test scenarios and does not produce real authentication evidence. `DocumentOperations` and `repository` can still be called directly if the application accidentally exposes references; proxy enforcement alone does not protect all access paths. In a real application, block relevant boundaries and protect data at the resource-owning layer.

## 6. Designing Explicit Policy Bindings Without Accidentally Opening Access

### 6.1 Each Operation Has a Policy Descriptor

In a large codebase, explicit mappings can be configured:

~~~text
operation: documents.read
permission: document.read
resourceResolver: documentId -> trustedDocumentRepository
rule: sameTenant AND (owner OR reviewer)

operation: documents.publish
permission: document.publish
resourceResolver: documentId -> trustedDocumentRepository
rule: sameTenant AND owner AND verifiedStrongAuthentication
~~~

This is a **conceptual configuration**, not syntax for a specific library. The key is that every operation states the action and how to identify the resource. The resolver must never "see a `String` type and assume it is a `documentId`" across all APIs; extracting IDs by parameter position must rely on a known, tested contract.

A missing annotation or mapping should result in a **configuration error or deny**, accompanied by a deployment warning, rather than opening access. Inspect renamed or re-signed methods so bindings are not missed.

### 6.2 Policy Engine Independent of Method Names

A policy engine can accept a normalized structure:

~~~text
principal:
  id: alice
  tenant: tenant-A
  permissions: [document.read]
resource:
  type: document
  id: doc-7
  tenant: tenant-A
  owner: alice
action: document.read
environment:
  strongAuthentication: false
~~~

The sample data above **merely illustrates the inputs**, not facts proven by method signatures. The policy engine can use role permissions, ownership relationships, tenant, resource state, temporal conditions, confidentiality classifications, or delegated permissions. AOP's responsibility is to supply properly sourced, verified data and forward only after an `allow` decision.

A high role does not automatically bypass all tenants or classifications. If policy truly permits cross-tenant administrative access, declare and test that exception explicitly—never infer it from the word `Admin` in a method name or DTO.

### 6.3 Resource Ownership and Horizontal Access Control

A common faulty pattern:

~~~text
GET /documents/doc-of-bob
authenticatedUser = alice
method = getDocument(String)
authorization = "method starts with get"
result = allow   <-- exposes Bob's document
~~~

A proper design looks up `doc-of-bob` from a trusted source and checks the relationship between the caller and that document. Being allowed to **view one's own documents** does not grant permission to view all documents of the same type. This class of vulnerabilities is commonly known as *broken object-level authorization*.

**Field-level authorization** must also be controlled: the same resource may allow reading the title while forbidding reading personal IDs, salaries, or secret keys. If an API returns a DTO with mixed fields, checking only "allowed to call the read method" at the method level may be insufficient. Policies may need to select an allowed data projection or govern how sensitive fields are serialized.

## 7. Paths That Bypass Pointcuts or Proxies

### 7.1 Direct Calls to the Underlying Object

An interface proxy intercepts only calls **passing through the proxy itself**. If a caller holds a reference to the target and calls `target.read(...)` directly, advice will not execute. Therefore:

- Do not expose targets or repositories to unauthorized code.
- Design control points at boundaries that every access path is forced to cross.
- For highly sensitive data, additional controls may be needed at the storage layer, in transactions, or in the data-handling operation itself—not solely at the outer API layer.

### 7.2 Self-Invocation and Internal Calls

If `serviceA` is proxied, yet a method inside the target calls `this.sensitiveOperation()` directly, the internal call may skip the proxy. Exact behavior depends on the AOP mechanism; never assume all calls are intercepted.

Solutions must match the actual architecture: move permission-requiring operations to a separately protected boundary, or use a weaving mechanism that genuinely captures the desired join points. Never choose an approach merely because it looks "automatic"; verify actual access paths.

### 7.3 Reflection, Callbacks, and Indirect Calls

Calls via reflection, method handles, event consumers, background jobs, RPC handlers, or tasks running on executors may appear outside declared pointcuts. Reflection does not automatically bypass all protections, but **a pointcut that does not select that path** will not run advice. Map all entry points and verify every path handling sensitive resources.

### 7.4 Overloads, Bridge Methods, Interfaces, and Annotation Inheritance

Signatures like `load(String id)` and `load(long id)` share a name yet may be processed differently; generic parameters may be erased/generate bridge methods, and annotations on interfaces/implementations may not be visible via the same reflection calls. A proxy may receive a `Method` describing the interface method, whereas weaving may see the implementation method. Therefore, the policy resolver must resolve annotations/mappings **using the exact semantics of the chosen mechanism**, test overloads, inherited methods, default methods, and generic bridges, and deny when mapping is ambiguous.

Never write a rule `if annotation not found then allow` to avoid configuration errors: that is fail-open.

### 7.5 Object Methods and Side Channels

`toString()`, `equals()`, and `hashCode()` sometimes pass through a proxy. If forwarded verbatim to a business object, a `toString()` returning sensitive data could expose information unprotected by policies. The sample code handles them neutrally and never uses those method names to determine business permissions.

Do not allow serializers, debuggers, or loggers to invoke sensitive methods without policy evaluation. Debug information can itself require separate protection.

## 8. Where to Obtain Principals and How to Propagate Context Across Async

**Principals must not be self-asserted by request parameters.** For example, a client sends:

~~~json
{
  "userId": "administrator",
  "tenant": "tenant-A",
  "resourceId": "doc-7"
}
~~~

The `userId` and `tenant` fields in the body are not enough to establish a privileged identity. The authentication component must verify appropriate evidence (session, verified token, or channel identity) before constructing a trusted context. Username and tenant from the payload may serve as the **requested object** or business data, never as a substitute for the actor's identity.

In Java, `ThreadLocal` can conveniently pass context **within the same thread and a managed scope**, but it does not automatically cross new threads, executors, reactive callbacks, or completion handlers. Threads in a pool are also reused for other requests. Failing to close/restore context leaks the previous principal to subsequent requests, creating a severe vulnerability.

In asynchronous processing:

1. Authenticate the caller at a trusted boundary.
2. Capture an immutable/well-scoped context and pass it to delegated tasks via an appropriate propagation mechanism.
3. Restore or close context in `finally`/managed scopes.
4. Re-evaluate policies where the resource is used when conditions can change (revoked permission, changed owner, locked tenant).
5. Avoid falling back to `allow` simply because a callback cannot find context; missing info is a denial or configuration error.

Do not assume "originally permitted caller" means a task running hours later is still permitted. For long-running operations or background queues, define whether policy uses submission-time or execution-time permissions and verify validity per the threat model.

## 9. Time-of-Check to Time-of-Use (TOCTOU)

Even when advice evaluates policy accurately at check time, data can change **between check and use**:

~~~text
T1: Advice reads document.owner = alice
T2: Policy grants alice publish permission
T3: Another task transfers owner to bob
T4: Business logic publishes document without rechecking
~~~

Authorization can then become stale. If this is a sensitive operation, you may need to place checks and state mutations within the **same transaction**, use versioning/optimistic locking, perform conditional checks at the data store, or enforce permissions in the resource-owning layer itself. Policies may require "conditions at commit time" rather than "conditions at method entry."

Conceptual approach when storage supports conditional updates:

~~~sql
UPDATE documents
SET published = TRUE
WHERE id = :document_id
  AND tenant_id = :authenticated_tenant
  AND owner_id = :authenticated_user
  AND status = 'DRAFT';
~~~

This SQL illustrates binding resource constraints directly into the update operation. In a real system, additional checks such as step-up auth, version, organizational entities, inherited permission rules, and special privileges remain necessary. `:authenticated_user` must come from a trusted authentication context.

## 10. Authorization and Security Observability Must Not Be Mixed Up

AOP may apply multiple aspects to one join point: authorization, metrics, tracing, retry, transactions, or auditing. Execution order matters.

- Authorization needs to run **before sensitive side effects begin**.
- Retries can cause an operation to run multiple times. Policies must define whether permissions are checked per attempt or per logical request; permissions may change between attempts.
- Transactions can determine when data is read, locked, and committed. If atomicity is required, authorization/check design must align with transactional boundaries.
- Logging must not directly dump arguments containing tokens, passwords, private data, or whole documents merely because advice sees them.
- If metrics or auditing fail, the application needs a clear policy on whether to proceed or block; mandatory audit requirements may differ from operational telemetry.
- Aspect composition order may depend on configuration or weaving. Never rely on guessing order; verify with integration tests.

One distinction to maintain: an **authentication aspect** may check that the caller is logged in, while an **authorization aspect** must still check permission for the specific action + resource. "Logged in" does not mean "allowed to view all data."

## 11. Designing Default Deny Without Breaking Operations

"Deny by default" does not mean every method must carry the exact same permission annotation pattern. Truly public operations like health checks or informational pages needing no identity can be assigned a **separately declared and tested public policy**, such as `PermitAnonymous` for approved endpoints.

What matters is:

- **Every access point to protected resources is covered by a defined policy.**
- States like "rule not found," "principal not found," "resource unknown," or "policy engine unresponsive" must never turn into allow.
- Protect uncommon entry points: batch jobs, timers, message consumers, administrative tooling, imports/exports, callbacks, and data loaded from caches.
- Privileged policies (break-glass, superuser, delegated authority) require explicit evidence, scope, and logging/auditing—never inferred from a name.

On denial, avoid disclosing whether a resource exists if that information is sensitive. A system may return a generic denial message for both unauthorized and not-found cases. Mapping to API status codes depends on the contract; internal logs can still classify reasons appropriately without leaking sensitive data to the caller.

### Beware of "Method-Based Allow Lists"

A list of permitted methods does not mean all objects accessed through those methods are permitted. `documents.read` may be a valid operation for a role, yet still requires checking the specific ID and tenant. Method-level authorization and object-level authorization are distinct control layers that may both be necessary.

## 12. Checklist for Testing Access Control with AOP

Tests must answer both **"does the interception point work?"** and **"does the policy make the right decision?"**:

| Scenario | Expected Outcome |
| --- | --- |
| No principal | Deny and do not execute business logic |
| Valid principal, right action, right resource | Allow if all policy conditions pass |
| Right role, wrong tenant | Deny |
| Right tenant, not owner and no share grant | Deny |
| Right owner but missing step-up condition | Deny |
| Client supplies `role: admin` or `ownerId` | Must not grant themselves permission |
| Resource missing or lacks metadata | Deny/disclose nothing per contract |
| Action lacks declared policy | Deny and flag missing configuration |
| Method renamed while keeping valid action binding | Permission decision does not change |
| Overloads with same name, different parameter types | Resolve policy by explicit binding, not name |
| Method returns `CompletionStage`/stream | Proper lifecycle and context, checks not skipped |
| Direct call to target/self-invocation | Detect bypass paths; protect real boundaries |
| Policy store slow, timing out, or failing | Never fail-open; engineered fallback |
| Ownership/permission changes while operation runs | Recheck or guarantee atomicity as required |
| Repeated advice calls, concurrent threads | No allowance from races or leaked context |
| Error occurs after allow | Return original business exception, do not mislog as authz failure |

### Testing Policy Properties

Beyond individual examples, check several **invariants**:

1. Changing a **method name** while keeping the same action and resource must not alter permissions.
2. Changing a **parameter wrapper type** once business content is normalized must not escalate permissions.
3. Changing a resource's owner/tenant to an unauthorized party must flip `allow` to `deny` per policy.
4. Removing a permission from an authenticated role set must never increase the number of permitted actions.
5. Missing required info results in denial; policy engine failures never open access.
6. When denied, the execution count of original business logic is **0**; when allowed under pure advice, execution count is **1**.

Test across a principal × action × resource × context matrix, supplemented by property-based/fuzz testing to find privilege-escalating parameter combinations. Do not test solely with an admin user, as that can mask object-level authorization flaws.

## 13. Advanced Risks: Decision Caching and Changing Permissions

When policy evaluation is expensive, systems may cache `allow/deny` decisions. Caches must choose the right key:

`cacheKey = (subject, action, resource, relevantContext, policyVersion)`

This is a conceptual schema; attributes such as tenant, delegation rights, step-up auth session, resource state, and time can also affect the outcome. Caching only by `methodName` or `parameterType` could reuse `alice`'s decision to grant `bob` access.

Even with detailed cache keys, permissions or ownership can be revoked. TTL, invalidation, policy versioning, or a consistent decision source are required. Never optimize authorization latency by ignoring permission changes without an explicit revocation-delay contract.

An aspect may "look right" in single-threaded tests yet fail under concurrency: principal data in static shared variables, mutated mutable contexts, cache-update races, or context leaking across thread pools. Bind each decision to the exact request/subject; favor immutable contexts, clear scoping, and concurrency tests.

## 14. Before–After Case Analysis

**Before:**

~~~text
An authenticated user calls:
  method = getInvoice(String invoiceId)
  invoiceId = someone else's invoice

Pointcut: method name starts with get
Advice: allow because it contains get
Result: invoice data is read without authorization
~~~

**After:**

~~~text
Method binding:
  action = invoice.read
  resolver = fetch invoice by invoiceId from trusted store

Advice:
  principal = obtain from verified authentication context
  invoice = resolver(invoiceId)
  policy = check tenant + owner or access grant
  if missing/failed -> deny
  if allow -> call business logic exactly once

Result:
  only policy-authorized data is returned
~~~

This case illustrates why **method signatures only help locate data to check**, and are insufficient to conclude who gets access. If an invoice has fields of varying sensitivity, check per-field viewing permissions or construct an appropriate projection.

## 15. Workflow for Designing Safe Authorization Aspects

1. **Identify assets and threat model:** what data is sensitive, which actors call from which entry points, which methods produce side effects.
2. **Define business actions:** e.g., `document.read`, `document.publish`, `account.transfer`; do not use function name prefixes as privileges.
3. **Define resource resolvers:** from validated IDs, query metadata/ownership from trusted sources; support tenant and resource hierarchies if needed.
4. **Build explicit policies:** role rights, ownership, grants, attributes, session conditions, MFA, resource state, and approved exceptions.
5. **Place appropriate cut points:** verify proxies/weaving catch all paths needing protection, handling overloads/inheritance/default methods.
6. **Anchor principal provenance:** from the authentication layer, avoiding client-supplied IDs; propagate context across async and clean up scopes safely.
7. **Mandate fail-closed behavior:** missing annotations/rules/context/resources or policy evaluation errors never yield allow.
8. **Ensure correctness at data boundaries:** consider transactions, versions, conditional updates, and defense-in-depth when ownership changes.
9. **Test both positive and negative cases:** cross-tenant, different owner, spoofed role, missing policy, bypasses, concurrent calls, revoked permissions.
10. **Monitor and review:** audit critical decisions with minimal data; monitor denials/errors and policy changes, avoiding logging secrets.

## 16. Misconceptions to Avoid

**"A name starting with `get` means read-only, so it is safe."** False. Reading confidential data can cause major harm, and "read-only" does not mean "public."

**"The parameter is `AdminRequest`, so only admins can create it."** False. A DTO class can be constructed by any caller; a data type does not prove permission.

**"The caller is logged in, so method-level checks are enough."** False. Permissions must be decided for specific resources and actions.

**"Having an annotation means permission is granted."** False. Annotations identify policies; authorization must still be evaluated using trusted data.

**"The proxy intercepts this method, so every call is protected."** False if target references, self-invocation, or entry points bypass the proxy.

**"`ThreadLocal` holds a principal, so we are inside a valid request."** Not certain. Context can be forged in untrusted layers or leaked across tasks if mismanaged.

**"We checked the owner before writing, so nothing else is needed."** Not necessarily. Permissions or metadata can change between check and commit; sensitive operations must handle TOCTOU.

**"Allowing when no policy is found keeps the system running."** That is fail-open and creates vulnerabilities on misconfiguration, policy store failure, or newly added methods.

## 17. Conclusion

AOP helps **bring access control consistently to execution points**, yet authorization correctness depends on trusted policies and data sources. **Method names and parameter types describe the API; they do not authenticate identities, prove ownership, or grant privileges.** A safe aspect must bind operations to explicitly declared actions, obtain principals from authentication boundaries, load resources from trusted sources, fully evaluate subject–action–resource–context, deny when data is missing, and inspect every execution path that could bypass the interception point.
