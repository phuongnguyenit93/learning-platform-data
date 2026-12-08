# Distinguishing General Permission Checks from Object-Level Permissions Using AOP

## 1. Being Allowed to Use a Feature Does Not Mean Operating on All Data

In access control, a user may have permission to **read documents**, yet not be allowed to read **every document** in the system. There are two distinct layers of decisions:

- **General permission check** (*action-level authorization*): is the subject allowed to perform this **type of action**? For example, Alice has `DOCUMENT_READ` to use the document-reading feature.
- **Object-level permission check** (*object/resource-level authorization*): is the subject allowed to perform **that action on the specific resource**? For example, Alice can read documents she owns or documents shared within the current tenant, but cannot read Bob's private documents.

Aspect-Oriented Programming (AOP) enables cross-cutting checks at chosen boundaries via advice. However, looking only at a method name or the presence of `DOCUMENT_READ` is **not enough to conclude** that a user may read a document with an arbitrary ID.

Example: Alice has permission to use the view-order feature, and substitutes Bob's order ID for her own. If the system checks only `ORDER_READ` and returns data based on the ID, Alice can read information she does not own. This is *Broken Object Level Authorization* (BOLA), often manifested as *Insecure Direct Object Reference* (IDOR).

This lesson explains the two decision layers, how to integrate them with AOP, how to resolve the real resource, the role of data-layer checks, and common scenarios that create privilege bypass paths.

## 2. How General Permissions and Resource Permissions Differ

### 2.1. General Permission Checks

A general policy might require:

- `DOCUMENT_READ`: permission to invoke the document read operation.
- `DOCUMENT_EDIT`: permission to use the document editing feature.
- `INVOICE_APPROVE`: permission to use the invoice approval feature.
- `REPORT_EXPORT`: permission to request a report export.

Decisions at this level rely on the authenticated identity and trusted permissions, capabilities, or subject attributes. If the user lacks `DOCUMENT_READ`, an advice can deny the call before fetching any document.

General permissions are **not strictly synonymous with role-based access control (RBAC)**. Roles may grant permissions, but systems can also grant permissions directly or restrict them by scope or other conditions. Similarly, a user with the `ADMIN` role does not automatically have access across every tenant or every resource state; administrative scope must be explicitly defined.

### 2.2. Object-Level Permission Checks

A typical object-level decision evaluates:

| Component | Example | Meaning |
| --- | --- | --- |
| Subject | Alice in tenant T1 | Who is requesting |
| Action | READ, EDIT, or DELETE | What they intend to do |
| Resource | Bob's document D-103 | Actual target object |
| Resource attributes | Owner, tenant, state, sharing level | Real properties of the object |
| Context | Time, group, purpose, or other conditions | Policy applicability conditions |
| Decision | ALLOW or DENY | Check result |

Common models include attribute-based access control (ABAC), relationship-based access control (ReBAC), access control lists (ACLs), ownership, or combinations thereof. Object-level checks **do not replace** general permission checks; both contribute to the final decision.

Example policy for a hypothetical document system:

> Only subjects with `DOCUMENT_READ` may use the read feature. The document must belong to the same tenant; within that tenant, only the owner or someone granted access to a shared document may receive its contents.

Outcome table:

| `DOCUMENT_READ` | Tenant Matches | Permitted Relationship | Outcome |
| --- | --- | --- | --- |
| No | Yes | Yes | DENY due to missing general permission |
| Yes | No | Yes or no | DENY due to tenant mismatch |
| Yes | Yes | No | DENY at the object level |
| Yes | Yes | Yes | ALLOW |
| Yes | Yes | Resource does not exist | Access not granted |

These rules are illustrative only; real applications must define permission scopes, exceptions, and policy validity points per domain.

## 3. Authentication and Trusted Data Sources

**Authentication** identifies who is making the request; **authorization** decides what that identity is permitted to do.

A trusted security context usually holds the principal/user ID, current tenant, and verified permission set. Never use client-supplied values like `tenantId`, `ownerId`, or `role` as proof of permission. Users can alter those parameters using the request tool itself.

The target object must be resolved from a trusted data source. For example, if a client sends `documentId=d3` and `ownerId=alice`, while record `d3` actually belongs to Bob, the application must decide based on the owner of **record `d3`**, not the client-claimed `ownerId`.

Important object-level attributes may include tenant, owner, shared groups, document state, managing unit, sensitivity level, assignments, or explicit grants. A general permission alone does not carry these attributes.

Access decisions should follow a clear structure:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY
~~~

If subject, resource, or policy cannot be determined, default to **DENY** under the *fail closed* principle. Errors reading permissions or missing data must never turn into ALLOW.

## 4. Which Part of Access Control Does AOP Handle?

### 4.1. Key Concepts

- **Join point:** an interception point, such as when a method is called/executed.
- **Pointcut:** criteria selecting which join points need protection.
- **Advice:** permission-checking logic running before or around a join point.
- **Aspect:** a bundle of pointcuts and advice sharing a single responsibility.
- **Weaving/interception:** the mechanism connecting aspects with application code; calls outside this mechanism will not be observed by advice.

An *around advice* for general permissions can check permissions before invoking the original method. If DENY, it rejects and **does not call `proceed()`**. If ALLOW, it delegates control to the original method per contract.

Object-level checks can sometimes also be encapsulated inside advice, provided the advice has sufficient information about the **real resource**, not just a resource ID or method name.

### 4.2. Two-Layer Check Flow

~~~text
Caller requests to read D-103
       |
       v
Authenticate identity and obtain trusted security context
       |
       v
AOP: check general permission DOCUMENT_READ
       |
       +--- DENY ---> do not call target method
       |
       v
Load actual resource D-103 within trusted scope
       |
       +--- not found / not disclosable ---> deny
       |
       v
Check tenant, owner, ACL, state, and other conditions
       |
       +--- DENY ---> do not disclose contents
       |
       v
Use or return result within permitted scope
~~~

An effective organization is to use AOP at the feature boundary for general permission checks, while object-level checks happen where the actual object is loaded and update conditions can be enforced. If everything is applied through an aspect, the advice's policy service must still fetch accurate data and address the risk of state changing after the check.

READ, EDIT, APPROVE, and DELETE features do not necessarily share the same object-level conditions. On the same document, a user may be allowed to view but not edit; for an invoice, approval may be allowed only when assigned and while the document remains in `PENDING` state.

## 5. Standalone Java 17 Example Using Dynamic Proxy

This program illustrates general AOP interception using a **Java dynamic proxy**. The proxy reads a custom annotation defined in the example and checks `DOCUMENT_READ` before calling the service. The service then loads the real record and checks tenant and owner/visibility conditions. No external AOP library is required to run the example.

Data assumptions:

- `d1` is Alice's private document in `T1`.
- `d2` is shared within `T1` but owned by Bob.
- `d3` is Bob's private document in `T1`.
- `d4` is shared within `T2`, and must not be readable from `T1`.

Create **AuthorizationAopDemo.java**:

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
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

public class AuthorizationAopDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface RequiresPermission {
        String value();
    }

    record UserContext(String username, String tenant, Set<String> permissions) {
        UserContext {
            Objects.requireNonNull(username);
            Objects.requireNonNull(tenant);
            permissions = Set.copyOf(permissions);
        }
    }

    record Document(
            String id,
            String tenant,
            String owner,
            boolean publicWithinTenant,
            String body) {}

    interface DocumentApi {
        @RequiresPermission("DOCUMENT_READ")
        String read(UserContext user, String documentId);
    }

    static final class DocumentService implements DocumentApi {
        private final Map<String, Document> store = Map.of(
                "d1", new Document("d1", "T1", "alice", false, "Alice draft"),
                "d2", new Document("d2", "T1", "bob", true, "Team guide"),
                "d3", new Document("d3", "T1", "bob", false, "Bob private"),
                "d4", new Document("d4", "T2", "carol", true, "Other tenant")
        );

        @Override
        public String read(UserContext user, String documentId) {
            Document document = store.get(documentId);
            if (document == null || !document.tenant().equals(user.tenant())) {
                throw new NoSuchElementException("document unavailable");
            }
            boolean owner = document.owner().equals(user.username());
            if (!owner && !document.publicWithinTenant()) {
                throw new SecurityException("object denied");
            }
            return document.body();
        }
    }

    static DocumentApi withGeneralAuthorization(DocumentApi target) {
        InvocationHandler handler = (Object proxy, Method method, Object[] args) -> {
            RequiresPermission policy =
                    method.getAnnotation(RequiresPermission.class);
            if (policy != null) {
                UserContext user = (UserContext) args[0];
                if (user == null || !user.permissions().contains(policy.value())) {
                    throw new SecurityException("general denied");
                }
            }

            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException ex) {
                throw ex.getCause();
            }
        };

        return (DocumentApi) Proxy.newProxyInstance(
                DocumentApi.class.getClassLoader(),
                new Class<?>[] { DocumentApi.class },
                handler
        );
    }

    static void attempt(
            String label, DocumentApi api, UserContext user, String id) {
        try {
            System.out.println(label + "=" + api.read(user, id));
        } catch (SecurityException | NoSuchElementException ex) {
            System.out.println(label + "=" + ex.getMessage());
        }
    }

    public static void main(String[] args) {
        DocumentApi api = withGeneralAuthorization(new DocumentService());
        UserContext alice = new UserContext(
                "alice", "T1", Set.of("DOCUMENT_READ"));
        UserContext noPermission = new UserContext(
                "alice", "T1", Set.of());

        attempt("own", api, alice, "d1");
        attempt("shared", api, alice, "d2");
        attempt("private-of-other", api, alice, "d3");
        attempt("other-tenant", api, alice, "d4");
        attempt("no-general-permission", api, noPermission, "d1");
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac --release 17 AuthorizationAopDemo.java
java AuthorizationAopDemo
~~~

**Deterministic stdout:**

~~~text
own=Alice draft
shared=Team guide
private-of-other=object denied
other-tenant=document unavailable
no-general-permission=general denied
~~~

Reading the results:

1. Alice has the general permission, owns `d1`, and is in the same tenant: ALLOW.
2. `d2` is not Alice's, but is shared within tenant `T1`: ALLOW.
3. `d3` belongs to Bob and is private: **has general permission but lacks object-level permission**, DENY.
4. `d4` is shared in `T2` while Alice is in `T1`: DENY due to tenant mismatch.
5. Alice owns `d1` but lacks `DOCUMENT_READ`: **missing general permission**, DENY.

The proxy checks annotations on interface methods. This illustrates one specific interception mechanism; it does not automatically protect constructors, methods not passing through the proxy, or direct calls to `DocumentService`. In a real system, ensure all trusted entry paths are protected, and object-level policies remain enforced at the resource access boundary.

**Example limitations:** `UserContext` is passed directly so learners can easily reproduce scenarios. In a real system, context must come from a trusted authentication component rather than caller-controlled input. An in-memory map lacks transactions, persistence, or concurrent permission updates.

## 6. Why Checking Only General Permissions Still Leaks Data

### 6.1. IDOR and ID Substitution

Suppose a user has permission to read documents and sends two requests:

~~~text
GET /documents/d1
GET /documents/d3
~~~

If both only check `DOCUMENT_READ`, the system may return someone else's `d3`. Random UUIDs do not replace authorization either: users can learn IDs from links, logs, or another data source. **Hard-to-guess IDs are not the same as permission to access those IDs.**

### 6.2. Trusting Self-Declared Attributes

A request containing `documentId=d3` and `ownerId=alice` could be forged; record `d3` still belongs to Bob. You must load or apply query predicates on the authoritative object, then decide based on true attributes.

### 6.3. Treating Object Permission as a Single Attribute

Ownership alone may not suffice. An invoice owner is not necessarily allowed to self-approve invoices; someone once shared on a document may have had access revoked; tenant-wide viewing may be restricted by document status. Policies must evaluate the exact action and current state, not just owner ID.

### 6.4. Protecting Only UI Buttons

Hiding an EDIT button, disabling a link, or filtering client-side menus helps UX but does not replace enforcement. Clients can invoke endpoints directly or reach other internal paths. Final decisions must occur at a trusted server-side boundary.

## 7. Choosing Where to Place Object-Level Checks

### 7.1. Advice Loading Resources Before `proceed()`

An advice can read the resource ID from arguments, call a policy service to load the resource and check permissions, and then permit `proceed()`. This is valid only when there is a way to guarantee the decision remains valid when the method actually uses the object.

The issue is that the resource might change owners, be locked, or have sharing revoked **after the advice checks** but **before the service updates**. This is a *time-of-check to time-of-use* (TOCTOU) hazard.

### 7.2. Service Checking Directly on the Used Resource

The pattern in the example places the object-level check inside the service after loading the document. For write operations, checks must coordinate with transactions, record versions, or conditional update statements to prevent races. A dedicated policy service helps share rules across multiple use cases without duplicating tenant/owner predicates.

### 7.3. Enforcing Constraints Directly in Queries or the Data Layer

Instead of loading an arbitrary resource and filtering afterward, the system can query within the permitted tenant and scope, or use storage-layer policies where appropriate. This is especially useful for list queries, pagination, and conditional updates. However, data-layer policies do not automatically replace all business rules requiring multiple information sources.

**Principle:** permission conditions must be evaluated against authoritative data, and the decision must still be valid at the time the resource is used.

## 8. Per-Item Permissions in Lists and Batches

An easily overlooked area is list/export/search. Having `REPORT_EXPORT` only grants permission to invoke the feature; it does not mean every record in the report lies within the user's viewable scope.

You must check or constrain **every resource in the result set**. Prefer filtering at the source according to policy so counts, pagination, statistics, and aggregations also stay within scope. Returning a count of forbidden records—even without their contents—can still leak information.

For bulk edits/deletes involving multiple resource IDs, policies must define whether to process all-or-nothing or allow partial success, and check every resource. A single general permission check before a loop is insufficient.

Long-running flows such as background exports, stream subscriptions, or async tasks must also specify **when permissions are evaluated and whether re-evaluation is required**. Being permitted to submit a task does not automatically guarantee permissions remain valid when the worker executes.

## 9. Interaction with Other Aspects

AOP often applies multiple aspects together: authorization, caching, retry, tracing, transactions, and error handling. Their ordering can alter security outcomes:

- **Cache:** if a cache returns data before object-level checks run, users may receive unauthorized data. Cache keys may need scope/tenant/permission boundaries and invalidation policies when permissions change; never treat a cache as an authorization source.
- **Transaction:** if permissions are checked before a transaction while resources are modified in a subsequent transaction, state may change between the two points. The design must ensure appropriate consistency.
- **Retry:** each execution attempt may face updated permission conditions; do not assume permissions are evaluated once forever.
- **Async:** permission at submission time does not prove the worker is allowed to read or modify the object at another time.
- **Tracing/logging:** record only data needed for auditing and diagnostics; avoid logging resource contents, tokens, or sensitive permission details.

If the proxy mechanism does not intercept self-invocation or direct calls to the underlying object, a method protected by advice could be called via another path. Therefore, test the actual execution paths used in deployment to verify the trust boundary cannot be bypassed.

## 10. Fail Closed, Errors, and Access Logging

When a trusted subject is missing, policy is undefined, the resource fails to load, or the authorization service fails, default to DENY per the security contract. Never swallow permission-check errors and allow access.

Responses may distinguish unauthenticated, missing action permission, missing resource permission, and resource not found. Sometimes "not found" is returned for resources in another tenant to avoid disclosing existence, as in the Java example; this is an API contract choice and does not replace permission checks and auditing.

Audits should record action type, verified subject identity, ALLOW/DENY decision, publicly permitted reason, and correlation info as needed. Do not log tokens or full sensitive data contents. Legally or business-mandated audit logging may carry separate durability contracts and must be distinguished from best-effort diagnostic logs.

## 11. Testing Both Permission Levels

| Case | Expectation |
| --- | --- |
| Missing general permission despite being owner | DENY before operation |
| Has general permission and is owner in tenant | ALLOW if other conditions hold |
| Has general permission, but object is private to someone else | DENY |
| Object validly shared within the same tenant | ALLOW per policy |
| Object in another tenant, even if marked public in that tenant | DENY |
| Client modifies `ownerId` or `tenantId` in request | Cannot bypass real data permissions |
| Resource does not exist | Return no data, respond per contract |
| Same role, different document state | Decide according to state and action |
| Permission revoked before write | No unauthorized update |
| List contains both allowed and forbidden resources | Return only in-scope data |
| Direct call path bypassing proxy | Must not open a bypass around required checks |
| Cache hit from another user | Does not leak data due to missing permission bindings |

Beyond happy paths, prioritize **DENY** tests to uncover BOLA/IDOR issues. For data-mutating operations, testing race conditions and transactions verifies the decision remains valid at update time. When using runtime AOP, test pointcuts, advice ordering, and interception behavior along real call paths.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Having `VIEWER` role allows reading all documents | Exposes out-of-scope objects | Combine permissions with object policies |
| Comparing client-supplied `ownerId` | Users can spoof it | Use attributes from the trusted resource |
| Checking only in UI | Direct requests bypass checks | Enforce at server/resource boundaries |
| Trusting hard-to-guess IDs as sufficient security | Exposed IDs are still used to view data | Check every resource |
| Checking permissions first, then updating after state changed | TOCTOU | Check and update consistently via transactions/versions |
| Assuming all admins can cross tenants | Exceeds administrative scope | Define tenant scopes and exceptions explicitly |
| Checking once for an entire list | Mixes in unauthorized records | Filter/check every resource |
| Cache returns content before policy | Bypasses object authorization | Design advice ordering and cache partitioning properly |
| Swallowing authorization errors and continuing | Turns DENY into ALLOW | Fail closed |
| Assuming annotations auto-protect every call path | Self-calls/direct calls can bypass | Test weaving/interception coverage |

## 13. Checklist for Designing Access Control Aspects

1. Identify trusted subject, action, resource, and context for every operation.
2. Distinguish general permissions from policies evaluating specific resources.
3. Obtain tenant/owner/state from authoritative data; distrust client-declared fields.
4. Place enforcement points where all paths reaching data can actually be blocked.
5. Ensure object-level policies are evaluated on the resource being used, at the right consistency level.
6. Define `DENY`/`NOT_FOUND`, disclosure levels, and auditing.
7. Control authorization ordering relative to caching, retries, transactions, and async.
8. Protect list queries, exports, and bulk operations per resource.
9. Write tests for denied permissions, IDOR, cross-tenant, races, and proxy bypasses.
10. Review policies whenever adding a new action type, changing sharing models, or expanding data boundaries.

**Core takeaway:** general permission checks answer **"is this person allowed to use this kind of operation?"**; object-level permission checks answer **"is this person allowed to use that operation on this specific resource in its current state?"**. AOP helps organize enforcement cross-cuttingly, while safe decisions depend on trusted identity context and real resource data.
