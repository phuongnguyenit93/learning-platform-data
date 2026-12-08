# Placing Access Control Checks at Meaningful Operation Boundaries Using Aspects (AOP)

## 1. Goals and Problem

A system can successfully authenticate a user's identity and still perform an unauthorized operation: viewing another tenant's document, approving a request they created themselves, modifying a locked order, or invoking an administrative function from an internal execution path. With **Aspect-Oriented Programming (AOP)**, we can use a **pointcut** to select business operations and an **advice** to enforce policy checks before allowing the task to run.

The difficulty lies in **where the check is placed**. If checks are only performed when a user opens the UI or accesses a URL, other entry paths can bypass them. If checks are attached to every getter/setter, policies become scattered, hard to understand, and may check the wrong object. A better design is to identify **boundaries of meaningful business actions**: creating an order, approving, transferring funds, exporting data, inviting a member, changing permissions, viewing a private profile, or disbursing funds.

Lesson goals:

- Distinguish **authentication**, **authorization**, and **business invariant** checks.
- Choose the right **unit of operation** and **join point** so that one authorization decision corresponds to one specific business action.
- Identify the **subject**, **action**, **resource**, and **environment/context** using trusted data.
- Combine checks at the **operation boundary** with checks close to data/side effects to prevent bypass vulnerabilities and **time-of-check/time-of-use (TOCTOU)**.
- Handle permissions by tenant, ownership, state, returned data, asynchronous tasks, and auditing requirements.
- Build a runnable Java 17 example using a **JDK dynamic proxy** as an AOP-style interception mechanism.

This is **general AOP** knowledge, library-independent. Limitations of proxies and weaving are stated explicitly because not all AOP mechanisms have the same set of join points.

## 2. Authentication vs. Authorization

**Authentication**: answers *who is making the request?*, and whether there is trustworthy login evidence. The output may be a principal/actor identifier, tenant, and attributes verified by the authentication system.

**Authorization**: answers *is that principal allowed to perform this action on this resource, in the current state and context?*

**Business invariant**: a rule that must always hold true in the data domain. Some rules have both permission elements and state dependencies, such as "an approver must not approve their own request." Some rules are purely business validity rules, such as "a canceled order cannot be shipped." Do not force everything into a simple role label.

Example of a `POST /documents/doc-7/approve` request:

| Question | Facts to Examine | Consequence |
|---|---|---|
| Who is calling? | Authenticated principal, current tenant | Do not trust a username self-declared in the body |
| What do they intend to do? | Action `document.approve` | Different from document read permission |
| Which object? | Document `doc-7` and owning tenant | Do not inspect only the route or Java type |
| What state is the resource in? | `SUBMITTED` or `APPROVED` | A decision based on a stale snapshot can be wrong |
| What additional constraints apply? | Approver is not the creator, authority limits | Role-based permission alone is not enough |
| What effects are allowed? | Change state, emit events, send notifications | Must block the entire action if denied |

A principal with the `REVIEWER` role is not automatically allowed to approve *every document across every tenant*. The decision typically takes the form:

```text
allow = authenticated(actor)
     AND action_is_authorized(actor, action)
     AND within_same_tenant(actor, resource)
     AND subject_resource_relationship_is_valid(actor, resource)
     AND business_state_allows(action, resource)
```

Actual conditions must be expressed in a tested policy. **Missing authentication data, resource not found, or insufficient permissions ⇒ deny according to policy**.

## 3. What Is a "Meaningful Operation Boundary"?

It is the point at which application code initiates or commits to executing an **action that the user/system views as a unit of authorization**. It usually has a clear business name and observable effects.

Comparison:

| Interception Point | Problem | Better Point |
|---|---|---|
| `setStatus(APPROVED)` | A setter does not convey who is approving, which document, or why | `approveDocument(documentId)` |
| `repository.save(entity)` | A single save call may serve dozens of purposes | `publishArticle(articleId)` or `updateBillingAddress(...)` |
| `getUser()` | A getter may be used for both public and private access | `viewPrivateProfile(userId)` |
| `executeSql(...)` | Hard to determine intent and actor at the data access layer | Domain operation + data filtering at the storage layer |
| `sendEmail(...)` | Technical behavior triggered by many workflows | `inviteTeamMember(teamId, email)` with the corresponding permission |

This does not mean all technical interception points are useless. **Record-level access control**, tenant filters, and data-store protections are still necessary. But if asking "does this person have permission to approve this document?", the easiest place to understand and verify is usually the **entry of the approve operation**, before side effects.

An operation may contain multiple steps or multiple side effects. The authorization decision must cover the **entire logical operation**. If calling a sub-step directly could bypass the check at the start of the operation, corresponding guards must be added wherever bypassing is possible.

## 4. How Does AOP Organize Authorization Checks?

General concepts:

- **Join point:** an execution point that can be intercepted, depending on the weaving/interception mechanism.
- **Pointcut:** an expression/rule selecting which join points fall under control.
- **Advice:** code that runs at a join point; a `before advice` is suitable for pre-call permission checks, while an `around advice` has the authority to decide whether to continue the call.
- **Proceed:** the action of transferring control to the target handler; when unauthorized, the advice **must not** call proceed.
- **Policy Decision Point (PDP):** where allow/deny decisions are computed based on actor, action, resource, and context.
- **Policy Enforcement Point (PEP):** where execution is actually blocked when the decision is deny.

In a small architecture, an advice can read metadata, invoke the policy, and block in one place. In larger systems, the **PEP/interceptor** should be separated from the **PDP/policy** to make testing, auditing, and sharing across multiple invocation protocols easier.

Illustrative flow:

```text
Entry point (HTTP / message / CLI / scheduler)
         |
         v
Trusted identity context
         |
         v
AOP interception: business operation join point (PEP)
         |
         +--> identify semantic action
         +--> obtain resource ID from verified parameters
         +--> load minimal data required for decision
         +--> PDP.evaluate(actor, action, resource, context)
                    |
             +------+------+
             |             |
           DENY           ALLOW
             |             |
             v             v
        stop call       proceed()
                           |
                 Domain/data-level guard
                           |
                  business side effect
```

The advice must run before any side effect occurs. If the policy has not received enough context to decide, it should normally deny or require additional trusted data, rather than inferring permission from a default state.

## 5. Selecting Pointcuts by Business Intent

Three common ways to express them:

### 5.1. Explicitly Declared Boundaries

For example, an interface with operations:

```java
// Illustrative API fragment, not a standalone program.
interface DocumentCommands {
    DocumentView viewDocument(String documentId);
    ApprovalReceipt approveDocument(String documentId);
}
```

The interceptor maps the action `document.read` to `viewDocument` and `document.approve` to `approveDocument`. This is a semantic mapping: **operation names** and **permissions** must be reviewed together.

### 5.2. Policy Annotations

Annotations can be attached to operation methods/types so the AOP tool recognizes interception points. An annotation is only **metadata**, not a security barrier in itself: if a call does not go through interception, the annotation may not be enforced.

Pay attention to metadata on **interface vs. implementation**, method overrides, generic bridge methods, methods invoked via reflection, and proxy/weaver limitations. If a new method is added without an annotation, a **fail-closed** policy is needed: either deny at the boundary level, or explicitly verify that it is classified as public/no guard needed. Only filtering methods *with annotations* while letting others run freely is a vulnerability if the entire interface is supposed to be protected.

### 5.3. Namespace/Type-Based Pointcuts

Rules like "all methods in `application.commands`" can be used to enforce a default policy, but avoid inferring permissions solely from prefixes like `get*` or `admin*`. Combine conditions on the **boundary area** with semantic action metadata and coverage testing.

Whichever approach is used, build a coverage table:

| Action | Entry points | Required Guard | Decision Data |
|---|---|---|---|
| View private document | Web, internal job, message consumer | `document.view` | Principal, tenant, owner, sharing state |
| Approve document | Web, batch job | `document.approve` | Reviewer, owner, submitted state |
| Export data | API, scheduled report | `report.export` | Tenant, data scope, quota |
| Manage members | API, admin CLI | `team.members.manage` | Operator, team, relationship, and role |

Every valid entry path must hit an equivalent **enforcement path**, or be blocked separately with the same policy before any effect occurs.

## 6. Policy Input Data Must Be Trusted

An authorization decision typically requires a four-tuple:

```text
DecisionRequest(
    subject = authenticated principal,
    action = semantic business action,
    resource = resource identified and loaded by trusted code,
    context = tenant / time / state / ownership / attributes
)
```

Important rules:

1. **Subject:** do not take roles, user ID, tenant ID, or permission lists from JSON self-declared by the caller. The principal must come from a trusted authentication path; if delegation is present, the decision must verify the delegation chain.
2. **Action:** take it from the defined method/pointcut contract; do not use a request text parameter `"approve"` as proof of authorization.
3. **Resource:** do not decide based solely on a client-supplied ID; load the real data/metadata with tenant, owner, project, organization, state, and related policies.
4. **Context:** if the policy uses time, IP, device, dual-approval requirements, quota, or data partitioning, these must have trusted sources and clearly documented semantics.
5. **Unknown:** if the resource does not exist, the policy errors, the principal is missing, or required decision data is incomplete, normally **deny**; external responses may hide resource existence if security requirements demand it.

Someone with permissions in `tenant-a` must not open a resource belonging to `tenant-b` simply by changing an ID. That is an **object-level authorization/IDOR** flaw: successful authentication and hitting the right operation route are still insufficient.

**Loading resources before allowing** also requires care: reading metadata to make a decision must be scoped and must not trigger side effects on its own. Avoid exposing sensitive data of a denied resource through error messages, logs, traces, or response timing whenever possible.

## 7. RBAC, ABAC, and Subject–Resource Relationships

AOP does not dictate which permission model to use. It brings the **policy enforcement point** to the operation boundary; the PDP can apply:

- **RBAC (Role-Based Access Control):** roles such as `READER`, `EDITOR`, `REVIEWER`. Easy to understand, but roles alone often lack resource scoping.
- **ABAC (Attribute-Based Access Control):** combines role, tenant, department, resource attributes, time, data classification, and business state.
- **Subject–resource relationships (ReBAC):** the user is an owner, workspace member, share recipient, or approver in a relationship graph.

For example: `approveDocument(doc)` requires a reviewer with permission in the tenant owning the document, who is not the owner, and with the document in the `SUBMITTED` state. This combines **role + tenant + relationship + state**, going far beyond a condition of "user has the reviewer role."

Policies can change by organization or over time. Caching authorization decisions must specify a complete key (subject, action, resource, version/attributes, and tenant), short expiration, invalidation capability when permissions are revoked, and handling when the policy service is unavailable. Caching the wrong principal/resource or using stale decisions can become a severe vulnerability.

## 8. Java 17 Example: AOP Proxy at the Document Read and Approve Boundary

The runnable example below uses a **JDK dynamic proxy** to intercept calls to `DocumentActions`:

- Annotations `@Guarded(Action.VIEW)` and `@Guarded(Action.APPROVE)` describe the protection semantics of each method.
- `Policy.require` checks that the document exists, belongs to the same tenant, and satisfies ownership/reviewer and state rules.
- `guarded` creates the proxy and consults the policy before calling `Service`.
- `Store` also checks permissions **inside `synchronized` methods, right at the moment of reading or mutating data**, to illustrate a second layer of defense against races between the proxy check and the actual operation.
- The actor is **pre-bound when creating the service/proxy in the example**. In a real system, only an authenticated and trusted component may attach the actor; never let external requests freely choose an arbitrary actor.

Save the source code to **AuthorizationAspectDemo.java**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

public class AuthorizationAspectDemo {
    enum Action { VIEW, APPROVE }
    enum State { SUBMITTED, APPROVED }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Guarded { Action value(); }

    record Actor(String id, String tenant, boolean reviewer) {}
    record Document(String id, String tenant, String owner, State state) {}

    static final class Denied extends RuntimeException {
        Denied() { super("Not available"); }
    }

    static final class Policy {
        void require(Actor actor, Action action, Document doc) {
            if (doc == null || !doc.tenant().equals(actor.tenant())) {
                throw new Denied();
            }
            boolean allowed = switch (action) {
                case VIEW -> doc.owner().equals(actor.id()) || actor.reviewer();
                case APPROVE -> actor.reviewer()
                    && !doc.owner().equals(actor.id())
                    && doc.state() == State.SUBMITTED;
            };
            if (!allowed) throw new Denied();
        }
    }

    static final class Store {
        private final Map<String, Document> documents = new HashMap<>();

        synchronized void add(Document doc) { documents.put(doc.id(), doc); }

        synchronized Document snapshot(String id) { return documents.get(id); }

        synchronized String view(Actor actor, String id, Policy policy) {
            Document doc = documents.get(id);
            policy.require(actor, Action.VIEW, doc);
            return "view=" + doc.id() + " status=" + doc.state();
        }

        synchronized String approve(Actor actor, String id, Policy policy) {
            Document doc = documents.get(id);
            policy.require(actor, Action.APPROVE, doc);
            documents.put(id, new Document(doc.id(), doc.tenant(), doc.owner(), State.APPROVED));
            return "approved=" + id;
        }
    }

    interface DocumentActions {
        @Guarded(Action.VIEW) String view(String id);
        @Guarded(Action.APPROVE) String approve(String id);
    }

    static final class Service implements DocumentActions {
        private final Actor actor;
        private final Store store;
        private final Policy policy;

        Service(Actor actor, Store store, Policy policy) {
            this.actor = actor;
            this.store = store;
            this.policy = policy;
        }

        public String view(String id) {
            return store.view(actor, id, policy);
        }

        public String approve(String id) {
            return store.approve(actor, id, policy);
        }
    }

    static DocumentActions guarded(Actor actor, Store store, Policy policy) {
        DocumentActions target = new Service(actor, store, policy);
        return (DocumentActions) Proxy.newProxyInstance(
            DocumentActions.class.getClassLoader(),
            new Class<?>[] { DocumentActions.class },
            (proxy, method, args) -> {
                Guarded rule = method.getAnnotation(Guarded.class);
                if (rule != null) {
                    policy.require(actor, rule.value(), store.snapshot((String) args[0]));
                }
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException ex) {
                    throw ex.getCause();
                }
            });
    }

    static void checkDenied(String label, Runnable command) {
        try {
            command.run();
            System.out.println(label + "=UNEXPECTED_ALLOW");
        } catch (Denied ex) {
            System.out.println(label + "=DENIED");
        }
    }

    public static void main(String[] args) {
        Policy policy = new Policy();
        Store store = new Store();
        store.add(new Document("doc-7", "tenant-a", "alice", State.SUBMITTED));

        DocumentActions alice = guarded(
            new Actor("alice", "tenant-a", false), store, policy);
        DocumentActions bob = guarded(
            new Actor("bob", "tenant-a", true), store, policy);
        DocumentActions eve = guarded(
            new Actor("eve", "tenant-b", true), store, policy);

        System.out.println(alice.view("doc-7"));
        checkDenied("owner_approve", () -> alice.approve("doc-7"));
        System.out.println(bob.approve("doc-7"));
        checkDenied("cross_tenant_view", () -> eve.view("doc-7"));
        System.out.println(bob.view("doc-7"));
    }
}
```

Compile and run commands:

```bash
javac --release 17 -encoding UTF-8 AuthorizationAspectDemo.java
java AuthorizationAspectDemo
```

Verified execution output:

```text
view=doc-7 status=SUBMITTED
owner_approve=DENIED
approved=doc-7
cross_tenant_view=DENIED
view=doc-7 status=APPROVED
```

Explanation:

1. `alice` is the owner of `doc-7` in `tenant-a`, so she is allowed to view the document.
2. `alice` does not have the reviewer role and cannot approve her own document: `DENIED`.
3. `bob` has reviewer permission in the same tenant, is not the owner, and the document is `SUBMITTED`, so approval succeeds.
4. `eve` has the reviewer role but belongs to `tenant-b`, so even read access to another tenant's document is denied.
5. After approval, `bob` reads back the `APPROVED` state.

**Demo limitations:** this is an in-memory model inside a single JVM; `synchronized` only synchronizes threads sharing the **same `Store` instance**, and does not guarantee atomicity across multiple processes or with an external database. An appropriate transaction/conditional update in real storage is needed to protect the data boundary in a distributed environment.

The proxy applies only to calls going through `DocumentActions`; direct calls to `Service`/`Store` can bypass the advice. The demo intentionally places a second guard in `Store` and exposes no endpoint to external clients. The illustrative handler only inspects annotations **on the interface** and invokes the policy only for methods with `@Guarded`; in a production design requiring "every command must have a policy", **deny methods missing declarations** or use a mandatory registry, and handle proxy `Object` methods according to an explicit contract. Never treat "missing annotation" as "automatically public."

## 9. Check Boundaries and Time-of-Check/Time-of-Use

If state is read to grant permission at time `t1`, and then used to write at `t2`, concurrent changes can make the decision stale:

```text
t1: advice reads document.status = SUBMITTED -> allow
    |
    +-- another worker cancels document or revokes role
    |
t2: operation updates document -> APPROVED
    (acted on a decision based on stale information)
```

This is the **TOCTOU** risk class. An AOP check *before* the call is very useful for early rejection, but is insufficient to guarantee state-dependent invariants hold until commit.

Techniques to consider:

- **Check close to the side effect within the same transaction/critical section.** Read state, verify permissions/conditions, and mutate data under an appropriate synchronization mechanism.
- **Conditional update:** e.g., `UPDATE document SET state='APPROVED' WHERE id=? AND tenant_id=? AND state='SUBMITTED' AND version=?`; the affected row count detects whether state has changed. This is only an illustrative SQL fragment; reviewer/ownership requirements must still be proven via policies and trusted data.
- **Optimistic locking/version:** compare versions on write and handle conflicts rather than silently overwriting.
- **Row lock/transaction isolation:** choose when conditions must remain fixed throughout a transaction and the isolation level genuinely supports it.
- **Permission revocation:** if policies can change between check and commit, define the allowed time boundary (operation start, commit time, or both). Some sensitive operations require re-evaluation or using a stable policy version within a transaction.

Even when checking at multiple layers, use the **same policy semantics** or explicitly distinguish which checks are authorization and which are invariants. Two layers yielding conflicting results make operations difficult and tempt developers to drop one layer.

## 10. Bypassing Proxies, Internal Calls, and Weaving Scope

This is especially important when using AOP for security.

A **proxy interception** mechanism intercepts only calls going through the proxy object. For example:

```text
external caller -> proxy -> securedService.approve()    [advice runs]
securedService.internalMethod() -> this.approve()       [may bypass proxy]
external caller -> rawService.approve()                 [bypasses proxy]
```

Calling `this.approve()` inside the same object typically does not go through the proxy in proxy-based interception. With other weaving mechanisms, the join point set may cover more internal calls, but you must still verify the exact semantics of the tool being used. Do not assume that adding an annotation means every execution path is intercepted.

Bypass paths to audit:

- Raw/implementation objects being retained and invoked directly.
- Self-invocation, private/final/static methods, or constructors that the interceptor does not support.
- Interfaces with overloads/generic bridge methods where metadata is not read properly.
- Batch jobs, event handlers, message consumers, callbacks, test helpers, or administrative tasks calling lower layers directly.
- Direct data access via SQL/scripts without going through protected commands.
- Calls from other modules or libraries able to reach public methods outside the standard path.

Additional protections:

1. **Close off implementation access** through API/module boundaries and proper dependency wiring.
2. **Place guards close to data/side effects** for core invariants.
3. **Test interception coverage**, proving every required entry point/overload goes through the guard.
4. **Protect resources at the data layer** if multiple read/write paths exist, using tenant filters, row-level security, or appropriate constraints.
5. **Fail closed for commands without a declared policy**, with an explicit review process for truly public operations.

Do not hide all authorization logic in an anonymous aspect without documentation/contracts. The path to determine who is authorized to perform an operation must be easy to trace and test.

## 11. Checking Returned Data, Lists, and Field-Level Access

Not all accesses are write commands. Being allowed to "view a list" does not mean every row and column in that list is permitted for output:

- **Row/object-level:** filter results by tenant, owner, ACL, or organizational scope; do not paginate everything first and drop items afterward, as that leaks total counts/data cadence and breaks pagination.
- **Field-level:** the same document may have a public title but private phone numbers, amounts, or review notes; the policy must specify which fields can be read.
- **Aggregate/report:** aggregated data can sometimes still reveal an individual if the group is too small; scope and threshold policies are needed.
- **Export/bulk:** exporting multiple resources is a separate operation (e.g., `report.export`), usually requiring stronger permissions than viewing one item along with quantity/rate limits.
- **Query filter:** enforce permissions early in the query or storage layer; an advice that only checks "allowed to call search" while returning the whole database provides no security.

AOP can intercept data-export entry points and apply general policies, but **record and field filtering** must still occur where the data is understood, avoiding turning the interceptor into a complex serializer that cannot be proven safe.

## 12. Asynchronous Execution and Identity Context

A business operation may traverse executors, callbacks, queues, or multiple services. An authorization decision on the calling thread does not automatically propagate to where side effects occur later.

Scenarios:

**Executor/callback:** a `ThreadLocal` on the calling thread does not automatically appear on the worker. If the actor is needed in the task, pass a normalized identity snapshot via a trusted mechanism, bind it to the execution scope, and **restore/clear** it upon completion. Never leave the previous request's actor on a thread pool thread.

**Scheduled jobs:** a task running hours later is not necessarily still permitted under the role held at job creation time. Determine whether the job runs under a **service identity** with explicit permissions, or **delegated authority** with an expiration and scope. For sensitive operations, re-evaluate permissions before execution.

**Queue/message consumer:** messages can originate from untrusted sources. A `userId` field in the payload is not an authenticated principal; the consumer must authenticate the source, protect the integrity of delegated metadata, and make the authorization decision at the processing site.

**Remote calls:** transferring actor info over the network requires proper protocols and trust boundaries. Do not treat a caller-supplied `X-Role: admin` header as proof of granted permission. The receiving service must apply its own policy against authenticated principals/credentials.

**Async completion:** checking before submission may fit "permission to schedule," but is not necessarily sufficient for "permission to execute/update" when the queue processes it later. Distinguish the two permissions and determine the effective evaluation time.

Clearly define **who the subject of automation is**: the schedule creator, the approver, or a service account acting on behalf of the organization. Avoid routing all background tasks to a super-privileged identity without operational constraints.

## 13. Errors, Denied Responses, and Auditing

A deny must prevent business logic from running and return only publicly permitted status/exceptions. Do not return detailed messages such as "This document belongs to tenant X and was created by user Y" to an actor not permitted to know the document exists.

Distinctions:

| Situation | Internal Meaning | Handling |
|---|---|---|
| Unauthenticated principal | No trusted identity yet | Stop at the boundary requiring login/authentication |
| Authenticated but insufficient permission | Authorization deny | Do not call proceed or trigger side effects |
| Resource does not exist / out of tenant | Existence must not be disclosed | May return a neutral message per contract |
| Policy store temporarily unreachable | Cannot determine allow | Fail closed; apply appropriate ops/monitoring mechanisms |
| Business invariant changed during transaction | Conflict or invalid state | Do not commit invalid effects; return error per contract |
| Audit emission failure | Not equivalent to a permission failure | Choose an audit guarantee policy and handle errors separately |

If strong auditing is required, ensure reliable records of **who, action, resource, policy decision, timestamp, and request correlation**, without putting access tokens, sensitive personal data, or full payloads into logs. For business domains requiring lossless auditing, use transaction/outbox mechanisms or a dedicated log per contract; a "best effort" asynchronous logger provides no immutability guarantee.

Do not use high-cardinality resource IDs or user IDs as unbounded metric labels. You may measure allow/deny rates by normalized action, tenant class, or approved error codes.

**Authorization itself must be observable**, without leaking the very information it protects.

## 14. Testing the Right Boundaries, Not Just the Policy Function

Key test suite:

1. **Right permission, right resource:** allow a valid operation and verify actual side effects.
2. **Wrong permission:** deny when the actor lacks the action; assert the target is not called, no data is created, and no event is emitted.
3. **Wrong tenant/owner:** try substituting a resource ID from another tenant; deny consistently across every entry point.
4. **State change:** after the initial decision, a concurrent worker transitions state; verify the commit step does not write invalidly.
5. **Unauthenticated/incomplete principal:** missing actor, tenant, or policy information; deny.
6. **New undeclared method:** verify fail-closed behavior per the boundary contract.
7. **Self-invocation/raw object:** identify all paths that could bypass the proxy; test real entry paths directly to show lower-layer guards still enforce.
8. **Arrays/lists/reports:** output only permitted rows/fields; verify counts, pagination, and exports.
9. **Async/queue:** pass forged metadata, expired identity, or revoked role; do not execute with stale out-of-contract permissions.
10. **Policy store failure:** policy evaluation timeout/exception; do not accidentally allow.
11. **Side effects of checks:** denial must happen **before** side effects; checks must not inadvertently call getters/behaviors with side effects.
12. **Audit:** denied, allowed, conflict, and error cases produce appropriate events; no secrets included.
13. **Concurrency:** multiple requests operating on the same resource; final state and effect count must be accurate. Use latches/barriers to force intentional interleaving.
14. **All entry paths:** HTTP, CLI, workers, callbacks, message consumers, and admin paths are all checked under the right policy.

Clearly separate tests for **policy** (actor/action/resource/context → decision), **interception** (does the guard intercept the right calls), **domain invariants** (impossible to create forbidden states), and **end-to-end** (all real entry points are protected). A unit test calling `Policy.require` directly and passing does not prove the proxy is wired into the application flow.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking roles only in controllers | Batch/message/direct invocation paths are bypassed | Check at the business command boundary, with additional guards near effects |
| Treating a protected URL as a protected resource | Swapping `documentId` fetches another user's data | Check object-level/tenant/owner rules in policy |
| Adding annotations without real interception | Calls go through raw instances, self-invocation, or unpointed methods | Audit join point sets, wiring, and coverage |
| Letting new unannotated calls run freely | Operations missing policies are implicitly allowed | Fail closed or require explicit public classification |
| Taking roles from the request body | Caller can spoof role/tenant | Principal must come only from a trusted authentication boundary |
| Allowing upfront while state changes later | TOCTOU allows operations that should be invalid | Check close to commit, locking/conditional updates |
| Caching decisions per user only | Permissions for different resources/tenants get mixed up | Complete cache keys, TTL/invalidation, and attribute checks |
| Trying to solve row-level access with method checks | Method is permitted, but returned data exceeds scope | Filter at the query/data layer and use field projection |
| Using an all-powerful service account for every job | Background jobs exceed requester's permissions | Scoped, time-bounded, audited service identity/delegation |
| Logging full payloads on deny | Data leaks via observability systems | Log safe action/decision codes, redact sensitive data |

## 16. Applying This to Real Designs

A practical workflow:

**Step 1 – List operations to protect.** Read business scenarios rather than choosing pointcuts from getter/setter names. Document `actor + action + resource + context` for each operation.

**Step 2 – Define centralized policies.** Each permission has a stable name, tenant scope, ownership/relationship rules, and state conditions. Specify unknown/failure cases and deny behavior.

**Step 3 – Place the PEP at the command/query boundary.** Use annotations, mappings, or registries to force every operation through interception. Check interface/implementation metadata and bypassable paths.

**Step 4 – Protect invariants at data/side effects.** For concurrently changing state, use transactions, conditional updates, or appropriate constraints. Do not rely on a pre-check to guard state forever.

**Step 5 – Check reads/exports and background workers too.** Verify row/field-level rules; establish principals for messages, cron jobs, and callbacks; never trust self-declared external metadata.

**Step 6 – Audit and test coverage across all boundaries.** Test allow, deny, tenant crossing, races, policy failures, bypasses, async, and leaks; review whenever adding new methods or data sources.

### Pre-Deployment Checklist

- [ ] Every sensitive operation has a clear business action name, resource, and principal.
- [ ] Actor/tenant/roles are taken from trusted authentication sources.
- [ ] Policy uses **deny-by-default**, handling missing/unknown consistently.
- [ ] Every entry point is forced through a PEP or equivalent guard.
- [ ] Object, owner, and tenant permissions are checked against the real resource.
- [ ] Side effects have consistent checks at storage/transaction boundaries.
- [ ] No self-invocation/raw-instance routes accidentally bypass the guard.
- [ ] Search results, exports, and field-level data stay within scope.
- [ ] Async, queues, and jobs run under valid identities/delegations.
- [ ] Audit events do not leak secrets; policy failures never implicitly grant access.
- [ ] Tests cover concurrency, policy changes, caller denials, and real entry paths.

## 17. Conclusion

**An access check is valuable when it protects the right business action and every path that can trigger that action.** AOP is useful for expressing and applying policies at meaningful operation boundaries, but interceptors do not replace obtaining a trusted principal, verifying real resource/tenant ownership, handling state conditions right at write time, and guarding bypassable call paths. Only by combining **business action boundaries + explicit policy decisions + enforcement near side effects + entry-path coverage testing** can a system uphold access control even across multi-layered, multi-threaded architectures.
