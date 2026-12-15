# Allowlist property access: restricting which properties Expression Language can read

## 1. The problem: a property name can also become an access privilege

In applications using **Expression Language (EL)**, developers often let expressions read object properties—such as order status, total amount, customer name, or account attributes. This is useful for calculations, display conditions, and reporting, yet introduces a risk: **if untrusted data decides which property is accessed, the application can leak data or allow behavior beyond business requirements**.

For example, in **Spring Expression Language (SpEL)**, an illustrative expression can access properties on a variable:

~~~text
#order.status
#order.totalMinor
#order.customer.email
~~~

These three access paths do not share the same sensitivity. A reporting UI might need only `status` and `totalMinor`; reading `customer.email` may require a separate permission. An object may also link to larger objects, getters that load data automatically, or methods with side effects.

**Allowlist property access** is the rule of **permitting access strictly to a specific set of properties predefined by the server and appropriate for the caller's permissions**, instead of trusting arbitrary property names, nested paths, or expressions sent by clients.

This lesson belongs to the **Expression injection** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module explores vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and contextual defenses. With Expression Language, **property selection** is a critical point along the **data → expression structure → evaluator capability** boundary.

> **Core principle:** let users choose only field names published and authorized by the server; never let clients define arbitrary property paths. If an expression engine is unnecessary, read properties directly via code or explicit mappings.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **expression source**, **property path**, **runtime value**, **evaluation context**, and **authorization**.
2. Recognize flaws when converting request strings into property expressions.
3. Design exact allowlists per **operation, object, role, and tenant**.
4. Use mappings from **field ID → getter/DTO** instead of dynamic reflection or raw SpEL/OGNL/MVEL.
5. Understand the limits of `SimpleEvaluationContext`, read-only getters, and sandboxes.
6. Prevent indirect access via nested paths, indexed properties, methods, maps, or object graphs.
7. Write unit/integration tests covering rejection cases, permissions, Unicode, and operational risks.

## 2. How does expression injection differ from normal property reads?

A trusted expression can validly read a property:

~~~java
// Idea: expression predefined by developer.
String expression = "#order.status == 'paid'";
~~~

If `order` is built from an authorized DTO and the expression source is server-controlled, that is normal EL usage. Conversely, the following constructs source from a user field:

~~~java
// ANTI-PATTERN: client data decides the expression source.
String fieldPath = request.getParameter("field");
String expression = "#order." + fieldPath;

Object value = parser.parseExpression(expression)
                     .getValue(evaluationContext);
~~~

The developer may have intended to allow only `status` or `totalMinor`. However, `fieldPath` is concatenated into **EL syntax before the parser runs**. Without constraints, the client is not merely picking "a value" but influencing **object graph traversal, and potentially the expression structure itself**.

Distinguish two flaws:

- **Expression-source injection:** the client alters the syntax the evaluator is asked to parse, potentially going beyond a plain property path.
- **Unauthorized property access:** syntax remains valid, yet the read field lies outside permissions/business scope, such as `billingEmail`, `internalNotes`, or another tenant's data.

Both flaws can occur together; **property allowlisting** helps contain both when applied **before constructing source**, yet does not replace permission checks or evaluation context limits.

## 3. Data path model

~~~mermaid
flowchart TD
    A["Request: field ID<br/>status, total_minor, ..."] --> B["Parse types + validate schema"]
    B --> C["Authorize actor, tenant,<br/>operation, and field"]
    C --> D{"Field in allowlist?"}
    D -->|No| E["Reject and audit metadata"]
    D -->|Yes| F["Map ID to fixed getter<br/>or approved expression"]
    G["Permission-scoped resource DTO"] --> F
    F --> H["Read data as value"]
    H --> I["Serialize/output encode<br/>per context"]
    J["Raw property path / expression"] -. "DO NOT pass directly" .-> K["EL parser with broad object graph"]
~~~

The **decision point** must live on the backend. The UI may display only valid choices, yet clients can still craft HTTP requests with other field names. Thus, a "restricted dropdown" is not a security control.

### 3.1. What the server must control

| Component | Desired control |
| --- | --- |
| **Field ID** in request | Accept only codes in the permitted set, e.g., `status` |
| **Actual property path** | Taken solely from literal code mappings, never concatenating raw fields |
| **Object being read** | DTO/resource already verified for permissions and tenant |
| **Return value type** | Explicit per schema: string, int, bool, datetime... |
| **Per-field permissions** | May differ between support, finance, and end users |
| **Operation** | Read, sort, filter, and export maintain **distinct** allowlists |
| **Output** | Serialize only authorized fields, encoded per sink |
| **Evaluation engine** | If needed, source and context are tightly constrained |

A field may be **allowed for display** yet **disallowed for filtering** because filtering can reveal the existence of sensitive data. A field may be allowed for **sorting** yet disallowed for **raw value export**. Allowlists should therefore be tied to each operation.

## 4. Why does "read-only property" still carry risk?

A misconception is: "The evaluator only reads properties so it cannot be dangerous." There are at least five reasons this is false.

1. **Data exposure:** reading personal emails, secrets, tokens, or financial data is already harmful without writes.
2. **Broad object graphs:** `order.customer.organization...` can reach objects containing data beyond business needs.
3. **Side-effecting getters:** some getters trigger lazy loading, DB queries, HTTP calls, expensive computations, or state mutations; the name "getter" does not guarantee purity.
4. **Metadata/reflection:** some expression languages and configurations expose paths to classes/types/methods/beans, expanding evaluator capabilities.
5. **Authorization:** the right property on the **wrong resource or wrong tenant** is still a flaw.

~~~text
Example object graph:

Order
 ├── reference               (needs display)
 ├── status                  (needs display)
 ├── totalMinor              (finance-only view)
 ├── customer
 │    ├── displayName
 │    ├── personalEmail       (sensitive)
 │    └── identityDocument    (more sensitive)
 ├── paymentProvider
 │    └── credentials         (never expose)
 └── auditTrail              (internal)
~~~

When clients traverse the graph freely, "read-only" ceases to be an adequate security boundary.

## 5. Anti-pattern 1: concatenating property paths into SpEL

~~~java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

ExpressionParser parser = new SpelExpressionParser();

String propertyPath = request.getParameter("property");
String source = "#order." + propertyPath;

// UNSAFE if propertyPath is client-controlled.
Object result = parser.parseExpression(source)
                      .getValue(evaluationContext);
~~~

Problems:

- `propertyPath` is not proven to be the **name of an allowed field**.
- It may include path separators, indexed access, other syntax, or attempts to reach related objects.
- `evaluationContext` may provide capabilities stronger than display needs.
- If the root is an ORM entity, reading properties can trigger lazy loading or access sensitive data.
- A syntactically valid fetched property can still violate authorization policy.

**Do not fix this by banning a few strings like `class` or `getClass`.** Denylists fail to cover all traversal paths, newly added objects, or alternative engine syntax.

### 5.1. Anti-pattern 2: dynamic reflection

Expression engines are not the only source of this flaw. Consider Java code reading properties by request name:

~~~java
// Pseudocode contraindicated if fieldPath comes from external input:
// beanWrapper.getPropertyValue(request.getParameter("field"))
// propertyUtils.getProperty(bean, request.getParameter("field"))
~~~

Reflection and property-access utilities commonly support nested/indexed properties. Without a `field` allowlist, this is also an **object exposure risk**, even if not strictly EL injection in the narrow sense.

The best fix is typically **mapping from public field names to specific getters** rather than converting client field names into arbitrary reflection calls.

## 6. Design allowlists by field ID, not path strings

Input should be a **public field ID** with business meaning, not an arbitrary property path:

~~~json
{
  "order_id": "ord_123",
  "field": "status"
}
~~~

Backend maps:

~~~text
"status"       -> OrderSummary::status
"reference"    -> OrderSummary::reference
"total_minor"  -> OrderSummary::totalMinor (requires finance permission)
~~~

And **does not** publish mappings for:

~~~text
"customer.email"
"customer.identityDocument"
"paymentProvider.credentials"
"class"
"getClass()"
"someField[0]"
~~~

Key insight: public field IDs are API contract names, **not necessarily identical to internal getter/attribute names**. When the object model evolves, only the server-side mapping changes. Clients never learn or control paths inside the object graph.

### 6.1. Allowlists are "deny by default"

- If a field is not in the map: **reject**.
- If a field is in the map but mismatches role/operation: **reject**.
- If a field is allowed by role but the resource does not belong to the actor: **reject**.
- If a value is missing: apply the contract for `null`, never "try another field."
- Never fall back from a forbidden field to `toString()` or serializing the entire object.

**Do not generate mappings dynamically by scanning all public getters of a class.** A newly added model field could accidentally be exposed if the allowlist is built via automatic reflection.

## 7. Complete Java example: mapping to fixed getters

The example below avoids SpEL when reading three fields. This is the right choice because **there is no reason to use an expression engine** just to retrieve a known field.

~~~java
import java.util.Map;
import java.util.function.Function;

public final class OrderFieldReader {

    public enum Role {
        SUPPORT,
        FINANCE
    }

    // Read-purpose DTO, not a full ORM entity.
    public record OrderSummary(
        String reference,
        String status,
        long totalMinor
    ) {}

    // Fields readable by both support and finance.
    private static final Map<String, Function<OrderSummary, ?>> COMMON =
        Map.of(
            "reference", OrderSummary::reference,
            "status", OrderSummary::status
        );

    // Additional fields readable only when caller has FINANCE role.
    private static final Map<String, Function<OrderSummary, ?>> FINANCE_ONLY =
        Map.of(
            "total_minor", OrderSummary::totalMinor
        );

    public static Object read(
        OrderSummary order,
        String requestedField,
        Role authenticatedRole
    ) {
        if (order == null || authenticatedRole == null
            || requestedField == null) {
            throw new IllegalArgumentException("Invalid request");
        }

        Function<OrderSummary, ?> getter = COMMON.get(requestedField);

        if (getter == null && authenticatedRole == Role.FINANCE) {
            getter = FINANCE_ONLY.get(requestedField);
        }

        if (getter == null) {
            throw new IllegalArgumentException("Unsupported field");
        }

        return getter.apply(order);
    }
}
~~~

Critical assumptions:

- `authenticatedRole` must be obtained by the backend from the **authenticated identity/authorization service**, never taken directly from a `role` field in the request.
- `order` must come from a query **already scoped by resource and tenant permissions**.
- `OrderSummary` is a constrained DTO holding no emails, tokens, or DB references.
- The map contains only literal getters defined in code. No client-driven reflection.
- The example uses two roles and three fields for clarity. Production may require finer-grained permissions (`ORDER_READ_FINANCE`, `EXPORT_DATA`), but the principle stays identical.

### 7.1. Why not switch with dynamic getter names?

Both `switch (requestedField)` and `Map<String, Function<...>>` mappings **can be safe** when cases/mappings are server-defined literals. By contrast, interpolating `requestedField` into a method name or expression source creates uncontrolled dynamic access paths.

### 7.2. Adding new fields must be an intentional change

When product adds `riskScore` to `OrderSummary`, it **does not automatically appear in `COMMON` or `FINANCE_ONLY`**. Developers must review and add a permission-checked mapping if genuinely needed. That is the safety property of **default deny**.

## 8. Java testing: accept valid fields, reject other access paths

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderFieldReaderTest {

    private final OrderFieldReader.OrderSummary order =
        new OrderFieldReader.OrderSummary(
            "ORD-123",
            "paid",
            125000L
        );

    @Test
    void supportCanReadPublicFields() {
        assertEquals(
            "paid",
            OrderFieldReader.read(
                order, "status", OrderFieldReader.Role.SUPPORT
            )
        );
    }

    @Test
    void financeCanReadFinanceOnlyField() {
        assertEquals(
            125000L,
            OrderFieldReader.read(
                order, "total_minor", OrderFieldReader.Role.FINANCE
            )
        );
    }

    @Test
    void supportCannotReadFinanceOnlyField() {
        assertThrows(
            IllegalArgumentException.class,
            () -> OrderFieldReader.read(
                order, "total_minor", OrderFieldReader.Role.SUPPORT
            )
        );
    }

    @Test
    void nestedAndReflectionLookingPathsAreRejected() {
        String[] denied = {
            "customer.email",
            "class",
            "getClass()",
            "status.class",
            "status[0]",
            "toString()",
            "",
            "STATUS"
        };

        for (String field : denied) {
            assertThrows(
                IllegalArgumentException.class,
                () -> OrderFieldReader.read(
                    order, field, OrderFieldReader.Role.FINANCE
                ),
                "Unexpected field accepted: " + field
            );
        }
    }
}
~~~

This test verifies the **field/role allowlist inside one function**. It does not test resource authorization or the origin of `authenticatedRole`. Supplement with integration tests at controller/repository layers proving a tenant A user cannot select an order belonging to tenant B.

### 8.1. Do not test only "does not throw an exception"

A test calling only `read(order, "status", role)` misses special traversal paths. Negative cases for **nested paths, method-like syntax, nonexistent fields, insufficient roles, and null** are the most important part of allowlist tests.

## 9. When SpEL is needed: keep the expression source fixed

Many systems already use SpEL to evaluate a rule. The sound design is **never letting users send property paths into expressions**, instead passing needed scalar values into the context.

Example:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class OrderEligibility {

    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    // Fixed source approved by code, independent of requests.
    private static final Expression RULE =
        PARSER.parseExpression(
            "#orderStatus == 'paid' and #totalMinor >= #minTotal"
        );

    public static boolean eligible(
        String validatedStatus,
        long authorizedTotalMinor,
        long minTotal
    ) {
        if (minTotal < 0 || minTotal > 1_000_000_000L) {
            throw new IllegalArgumentException("Invalid threshold");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        context.setVariable("orderStatus", validatedStatus);
        context.setVariable("totalMinor", authorizedTotalMinor);
        context.setVariable("minTotal", minTotal);

        return Boolean.TRUE.equals(
            RULE.getValue(context, Boolean.class)
        );
    }
}
~~~

**No dynamic property access is needed here**: the context contains only three scalar variables. If the caller needs to select a field, the backend can use the mapping in section 7 to pick an authorized scalar value, then pass that scalar to another approved literal expression.

### 9.1. SimpleEvaluationContext is not an automatic property allowlist

Spring SpEL's `SimpleEvaluationContext` has a narrower feature scope than `StandardEvaluationContext`, yet that **does not automatically restrict reads strictly to allowed business properties**. For instance, if the context is configured to read bean properties and you pass a multi-property object, properties supported by the property accessor can still be read.

Therefore:

- Never put broad entity/bean graphs into contexts accessed by user-authored expressions.
- Never rely solely on "read-only" to prevent data exposure.
- Inspect actual custom property/method/index resolvers.
- Never let users pass raw source even when using SimpleEvaluationContext.
- Prefer minimal DTOs or **scalar variables** for simple rules.

### 9.2. Why does StandardEvaluationContext require greater caution?

`StandardEvaluationContext` has broad SpEL capabilities and supports configuring property/method/type/bean resolvers. If an untrusted expression runs against an object-rich context, assessment must cover paths to methods, types, and other resources; **a property allowlist alone is insufficient to turn the evaluator into a sandbox**.

If the product must let users write expressions, consider a **restricted DSL** or dedicated isolated engine instead of exposing full SpEL directly.

## 10. If using a custom PropertyAccessor: apply multiple layers

Some systems must integrate with an expression engine and permit reading a set of object properties. You can write a **custom property accessor** accepting only published property names, while still checking the entire evaluator surface.

At design level:

~~~text
canRead(target, propertyName):
    return target is permitted DTO
       AND propertyName in operation's allowlist
       AND authenticated actor has field permission

read(target, propertyName):
    if disallowed -> reject
    if allowed    -> invoke fixed getter from mapping

canWrite(...):
    return false

write(...):
    always reject
~~~

**This is pseudocode**, not a complete API implementation for all SpEL versions. In real implementations, the `PropertyAccessor` and `TypedValue` interfaces carry Spring contracts that must be upheld.

### 10.1. Flaws that can still occur

- Other property accessors remain in the context, giving requests an alternate path.
- Map/index access is not governed by the same policy.
- Method resolvers, type references, or functions still reach beyond the property accessor.
- Root objects or other variables expose object-graph paths bypassing the custom accessor.
- An allowlisted getter has side effects or accesses cross-tenant data.
- Context is reused across requests, leaking variables/permissions.

**Do not conclude safety just because `canRead` uses an allowlist.** Inspect accepted expression syntax, context composition, and every active resolver in the deployed engine/version.

## 11. Nested paths: never accept arbitrary "dotted paths"

An endpoint may want to display the buyer's name. That requirement **does not require** granting clients access to:

~~~text
customer.name
customer.email
customer.address
customer.paymentMethods
customer.account.owner
customer.account.settings
...
~~~

If `"customer." + subPath` is supported, a top-level `customer` allowlist is no longer enough; clients can traverse into many nested properties. Instead, map **public IDs with no navigation semantics**:

~~~text
"buyer_name"  -> orderSummary.buyerDisplayName
"order_total" -> orderSummary.totalMinor
~~~

`buyerDisplayName` should be built by the backend after verifying provenance and permissions, without exposing the entire `Customer` object in the evaluator just to read one field.

### 11.1. Access path variants to recognize

| Source / selector form | Risk |
| --- | --- |
| `customer.email` | Nested property traversing to related object |
| `items[0].price` | Indexing into collection and object graph |
| `attributes['secret']` | Accessing map key absent from public schema |
| `customer?.email` | Safe navigation handles nulls; **does not** check permissions |
| `getCustomer().getEmail()` | Method invocation instead of property lookup |
| `class`, `getClass()`, or similar metadata | Potential introspection path depending on runtime/engine |
| `orders.![...]` or engine projection syntax | Can process/iterate large collections |
| `customer.address.city` | Multi-level property path needing permission and depth bounds |

These examples illustrate syntactic categories, **not implying all are supported by every engine**. Do not build substring denylists from this table. **Accept only enum public field IDs**; if nested data is truly required, publish a full mapping to an approved scalar DTO.

### 11.2. Safe navigation is not a security guard

An expression like `customer?.email` avoids errors when `customer` is `null`, yet still reads the email when the object exists. It **does not** decide whether the actor has permission to view the email.

## 12. Map/index access and default serializers

Even after restricting bean property access, an expression engine may be configured to read keys from a `Map`, elements from a `List`, or JSON data. Those APIs must also obey allowlists.

Example context object:

~~~json
{
  "public": {"status": "paid"},
  "internal": {"fraud_note": "restricted"}
}
~~~

If the evaluator receives the **entire map** and a client-decided selector, clients can request `internal` even when JavaBean property accessors are restricted. Defenses:

- Put only **schema- and permission-filtered maps** into the context.
- Never let clients pick arbitrary map keys or JSONPath-style traversal.
- Use getter mappings/DTOs tailored for the view.
- When operating on lists, bound element counts, depth, and per-item fields.
- Never fall back to "serialize object as JSON" when a field name is unsupported.

**A read-only map can still hold data that may not be read.**

## 13. Different allowlists per action: read, filter, sort, and export

An attribute can carry different implications across APIs:

| Field | Display | Filter | Sort | Export |
| --- | --- | --- | --- | --- |
| `reference` | Allowed | Allowed | Allowed | Allowed |
| `status` | Allowed | Allowed | Allowed | Allowed |
| `total_minor` | By permission | By permission | By permission | By permission |
| `customer_email` | Perhaps support-only view | Possibly disallow filtering | Often unneeded | Separate export policy/permission |
| `fraud_flag` | Designated team only | Disallow by default | Disallow by default | Disallow by default |
| `internal_note` | Not public | Not public | Not public | Not public |

This table is an **illustrative policy**, not a universal default. The key point is that each endpoint must enforce a **capability-specific allowlist**, not a single global `ALLOWED_PROPERTIES` shared across all operations.

### 13.1. Filtering can leak data without returning the field

If a user cannot view `fraud_flag` yet is permitted to filter `fraud_flag=true`, they can infer a record's status from result counts. Thus, **"filter by field" permission can be just as sensitive as reading the field value**.

Similarly, sorting by a sensitive attribute can create a channel revealing ordering/ranking. Do not permit it merely because the output omits that column.

### 13.2. Export often has a different surface than UI

A screen may mask emails while a CSV export endpoint serializes the whole DTO/entity. Enforce allowlists on the **actual data export path**, not just in the frontend.

## 14. DSL instead of EL when users want to choose conditions

Suppose a product wants users to build filters:

~~~text
status = "paid" AND total_minor >= 100000
~~~

Never let clients send SpEL expressions or property paths directly:

~~~json
{"expression": "#order.status == 'paid' and #order.totalMinor > 100000"}
~~~

Use a bounded data structure:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "total_minor", "op": "gte", "value": 100000}
  ]
}
~~~

Backend checks:

1. `field` is a public ID in the **filter** allowlist and matches actor permissions.
2. `op` is permitted **for that exact field type**, not a universal operator.
3. `value` has the right type/range; raw expression strings are rejected.
4. Predicate count, tree depth, and list lengths are bounded.
5. Mandatory tenant/ACL conditions are applied **outside** all optional filters.
6. Compilation translates into a controlled **typed AST/query builder**, never concatenating raw strings into SpEL/SQL source.

### 14.1. Small Python evaluator example without getattr/eval

~~~python
from collections.abc import Mapping

ALLOWED_STATUSES = {"pending", "paid", "cancelled"}

def filter_matches_public_order(rule: Mapping, order: Mapping) -> bool:
    if not isinstance(rule, Mapping):
        raise ValueError("Rule must be an object")
    if set(rule.keys()) != {"field", "op", "value"}:
        raise ValueError("Invalid rule schema")

    field = rule["field"]
    op = rule["op"]
    value = rule["value"]

    if field == "status" and op == "eq":
        if type(value) is not str or value not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        return order["status"] == value

    if field == "total_minor" and op == "gte":
        if type(value) is not int or not 0 <= value <= 10**12:
            raise ValueError("Invalid amount")
        return order["total_minor"] >= value

    raise ValueError("Unsupported field/operator")
~~~

This snippet evaluates a single predicate. It **does not call `eval`**, does not call `getattr(order, userField)`, does not let users pick nested paths, and supports no method calls.

In production, `order` must be a **tenant/ACL-scoped** DTO holding only fields permitted for the operation. If supporting `all`/`any`, add tree bounds, combinator logic, and performance protections.

### 14.2. If filters are pushed down to the database

Map field IDs to **server-selected columns/Criteria API paths**, then bind **values** as parameters. Never concatenate raw field names from JSON into `ORDER BY` or `WHERE`. A DSL safe from EL injection can still cause **SQL injection** if its compiler turns field names directly into SQL strings.

## 15. Canonicalization and validating field names

A trustworthy allowlist must compare against **the exact value that will be used**, never checking one string and letting a later layer transform it.

Common pitfalls:

- Framework already URL-decoded `field`, yet a helper decodes it a second time.
- Validator compares before `trim()`, while query builder trims later.
- Validator lowercases while resolver applies different case-sensitivity rules.
- Unicode normalization turns an ASCII-looking name into another form.
- Identifiers containing dots, brackets, or escape characters are interpreted specially by a later parser.
- Field ID gets prefixes/suffixes appended after allowlisting and before evaluation.

### 15.1. Simple direction: fixed API field codes

If public field IDs are only `reference`, `status`, and `total_minor`, enforce **ASCII snake_case** with exact matching, without silently mapping `STATUS` to `status`. This is easy to test, carries no user-text semantics, and avoids Unicode confusable issues.

~~~python
ALLOWED_FIELDS = frozenset({"reference", "status", "total_minor"})

def validate_public_field(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Expected a field ID")
    if value not in ALLOWED_FIELDS:
        raise ValueError("Unsupported field")
    return value
~~~

If business logic requires aliases, use an **explicit alias mapping** before converting to canonical IDs, never "normalizing everything" uncontrollably.

### 15.2. Do not substitute user text for internal property names

A display label like `"Total Amount"` should never be converted automatically into a property name by stripping accents, spaces, or guessing camelCase. APIs should receive **stable field codes**, while label translations are stored separately.

## 16. Multi-tenancy and permission check ordering

Restricting property access does not replace **record-level permissions**.

A safe flow:

~~~text
1. Authenticate actor.
2. Resolve tenant/roles from trusted identity.
3. Load exact resource per tenant + object ACL.
4. Build DTO with fields needed for the operation.
5. Validate field ID and field-level permissions.
6. Invoke allowlisted getter.
7. Serialize value per output context.
~~~

Do not do:

~~~text
1. Load all records/entities under a broad service role.
2. Let clients choose arbitrary properties to evaluate.
3. Attempt to filter output afterward.
~~~

If an evaluator already accessed a sensitive property, masking output **does not guarantee the data was not used in branches, logs, errors, or side effects**.

### 16.1. Context-dependent field permissions

Never take `role=FINANCE` from JSON requests and pass it straight into `OrderFieldReader.read`. Roles must be managed by the authentication/authorization system. A field's sensitivity can also depend on region, tenant, processing purpose, or order status.

For broad roles, tie permissions to **capabilities** and enforce them in the backend/service, not solely in renderers.

### 16.2. Avoid side channels

An API returning `"Unsupported field"` for nonexistent fields yet `"Forbidden field"` for sensitive fields can leak internal schema. Depending on the threat model, return a uniform public message while internal logs record **sanitized** error codes. HTTP statuses and semantics should fit the contract without disclosing unauthorized information.

## 17. Resources and performance of property access

A property name may look harmless yet incur high cost if the getter itself performs heavy work.

Examples:

- A getter lazy-loads an entire list of related orders.
- A getter sums across a huge number of records.
- A getter calls an external service to fetch profile/credit scores.
- A getter generates large files or fetches attachments.
- A nested property causes N+1 database queries.
- Collection projections spike CPU/RAM.

Therefore, when building an allowlist, assess **retrieval cost** alongside **read permission**:

| Property | Resource risk | Control |
| --- | --- | --- |
| Scalar already in DTO | Usually small | Preferred |
| Nested entity property | May lazy-load | Flatten DTO after scoped query |
| Collection property | May be huge | Cap element count and paginate |
| Computed property | May run DB/HTTP calls | Precompute with proper timeouts/caches |
| Binary/file property | Large or sensitive output | Dedicated endpoint with authorization |
| Method-derived property | Possible side effects | Exclude from generic field selectors |

Especially for tools letting users pick multiple columns to export, cap **column count, row count, timeouts, and total output size**. Field-name allowlists prevent out-of-policy access yet **do not automatically bound task complexity**.

## 18. Comprehensive testing: positive, negative, permissions, and regression

### 18.1. Test matrix

| Scenario | Input / condition | Expected |
| --- | --- | --- |
| Common field | `status`, `reference` | Reads authorized scalar accurately |
| Finance field | `total_minor`, FINANCE role | Reads per permission |
| Sensitive field | `total_minor`, SUPPORT role | Rejected |
| Nested path | `customer.email` | Rejected, no graph traversal |
| Getter-like input | `getClass()` | Rejected |
| Metadata property | `class` | Rejected |
| Indexed property | `items[0]` | Rejected |
| Map-like input | `attributes['secret']` | Rejected |
| Different case | `STATUS` | Rejected when contract is exact match |
| Nonexistent | `unknownField` | Rejected, no fallback |
| Null/array/object | Not a string | Rejected immediately at schema |
| Oversized field ID | Abnormal string | Rejected before costly work |
| Unicode confusable | ASCII-looking name | Fails exact byte allowlist |
| Cross-tenant | Valid field, order in another tenant | Not accessed/no data returned |
| Sensitive context object | Rule engine using DB data | Context has only allowed DTO/scalars |
| Side-effecting getter | Field triggers DB call | Disallowed unless evaluated |
| Export | Field hidden in UI yet requested in export | Export-specific allowlist enforced |
| Query builder | Filter/sort field | Server-controlled mapping, value binding |
| Errors/logs | Sensitive field name input | No object graph/secrets leaked |
| Version upgrade | Upgrade SpEL/OGNL/MVEL/serializer | Re-test resolvers/defaults and tests |

### 18.2. Assertions must be thorough

A test checking only that `getValue("status")` returns "paid" does not prove safety. At minimum assert:

1. Fields absent from the allowlist are rejected.
2. Fields in the general allowlist yet outside the actor's permissions are rejected.
3. Nested/indexed/method-like inputs are rejected.
4. Roles come from authenticated context, never requests.
5. Out-of-tenant records cannot be read even with valid fields.
6. Sensitive data never appears in responses or errors/logs.
7. Allowlisted getters cause no unintended side effects.
8. Adding a new field to a model **never automatically exposes it**.

### 18.3. Regression tests when changing models

A common mistake is updating an object model while using automatic serialization/reflection:

~~~text
Before:
    OrderDTO {reference, status}

After:
    OrderDTO {reference, status, internalRiskScore}

If endpoint auto-enumerates all properties:
    internalRiskScore can be exposed without security review.
~~~

With explicit mappings, new fields **receive no default access**. Unit tests should assert the public field set matches the contract (e.g., mapping key sets or code-controlled API schema snapshots).

## 19. Case study: user-selectable report table columns

An order management platform lets staff select columns displayed in tables and CSV files. Initially, the frontend sent:

~~~json
{
  "columns": ["reference", "status", "customer.email"]
}
~~~

The backend constructed a SpEL expression from each string:

~~~java
// ANTI-PATTERN
for (String column : requestedColumns) {
    String source = "#order." + column;
    Object value = parser.parseExpression(source)
                         .getValue(context);
    // render/export value
}
~~~

Consequences can include:

- Clients select disallowed nested properties.
- UI hides a field yet the API exports it via crafted requests.
- Getters traverse related entities and cause N+1 queries.
- Context holds objects with broader permissions than the actor.
- Placing columns into expression source adds EL injection risk beyond property access.

### 19.1. Improved design

Public contract:

~~~json
{
  "columns": ["reference", "status"],
  "format": "csv",
  "limit": 100
}
~~~

Server flow:

1. Verify actor/tenant and export permission.
2. Cap selected column count and disallow arbitrary duplicates.
3. For each column ID, check the **role-based export allowlist**.
4. Fetch records scoped to tenant/ACL and cap row count.
5. Map records to read-only DTOs with allowed scalar fields.
6. Read values using fixed getter mappings.
7. Serialize per output type; for CSV, check **CSV/formula injection** if values may start with formula characters in spreadsheet tools.
8. Log operation ID, row/column counts, duration; avoid logging sensitive values.

### 19.2. Why check CSV output too?

A `reference` field read safely through a mapping can still be an untrusted string. When placed into CSV and opened in a spreadsheet application, formula-like strings can be interpreted by that environment. That is a **different sink**, unprotected by property allowlists. Handle it according to CSV/spreadsheet data rules and export intent.

Similarly, when placing values into HTML or templates, apply context-appropriate output encoding; when passing to LLMs/agents, apply provenance and tool authorization.

## 20. Common misconceptions

**"Using SpEL SimpleEvaluationContext eliminates the need for an allowlist."** False. Limiting certain evaluator features does not automatically restrict which fields may be read in an object graph.

**"Read-only cannot cause harm."** False. It can leak data, trigger expensive getters, or read cross-tenant records.

**"Just banning `class` or `getClass()` suffices."** False. Denylists miss nested paths, indexed properties, map keys, custom resolvers, and newly added sensitive fields.

**"A property existing on a Java class means users may read it."** False. Internal models are not public API contracts.

**"The UI dropdown is restricted so the backend can accept any field."** False. Clients can craft requests; enforcement must live on the backend.

**"Fields allowed for display are automatically allowed for sort/filter/export."** False. Different operations expose data in different ways.

**"Allowing path `customer.name` because `customer` is allowlisted."** Insufficient. Access to one object does not open its entire nested graph.

**"Using reflection to auto-generate allowlists is always more convenient."** Causes overexposure when models change. Proper allowlists must be **explicitly approved sets**, not every public property.

**"Constraining field names removes the need for tenant checks."** False. Field access and object authorization are orthogonal dimensions.

**"HTML output encoding alone stops EL injection."** False. EL injection happens when the evaluator interprets expressions, whereas HTML encoding protects the browser sink.

**"Data loaded from databases is always trusted."** False. Stored data may have been entered externally earlier; when used as expression source or access keys, revalidate for the sink.

## 21. Code review checklist

1. Where do field IDs/selectors originate: HTTP, files, webhooks, queues, databases, or AI?
2. Is any field selector concatenated into a **SpEL/OGNL/MVEL/Jakarta EL expression source**?
3. Are reflection/bean wrapper/JSONPath calls accepting raw property paths?
4. Do public field IDs belong to an **explicit allowlist**, never auto-generated via reflection?
5. Are allowlists separated across read, filter, sort, export, and roles/permissions?
6. Are nested/indexed/map/method accesses rejected unless explicitly mapped and approved?
7. Are objects passed to evaluators **minimal DTOs/scalars**, rather than full entities, requests, and framework contexts?
8. Are `SimpleEvaluationContext`/custom accessors properly restricted per engine version and all active resolvers?
9. Do allowed getters have side effects, lazy loading, high resource costs, or unauthorized data?
10. Are resources verified for tenant/ACL before building context and before evaluating?
11. Is validation/normalization of field IDs consistent across API, mapping, and evaluator?
12. Are field counts, sizes, depths, rows, timeouts, and concurrency bounded?
13. Do unsupported-field errors avoid leaking internal attribute names or secrets?
14. Do tests cover positive, negative, nested paths, method-like inputs, Unicode, multi-tenancy, and roles?
15. When properties are added to models, are they hidden by default and gated by permission review?
16. Are field results passed to HTML, SQL, CSV, shells, or AI tools protected for each new sink?

## 22. Practice exercises

### Exercise 1 — Identify the broken boundary

~~~java
String field = request.getParameter("field");
String source = "#order." + field;
Object result = parser.parseExpression(source).getValue(context);
~~~

**Task:** Explain why the field selector becomes EL syntax source. Rewrite the design using a map from public field IDs to fixed getters.

### Exercise 2 — Read-only does not mean viewable

A `User` object contains `displayName`, `email`, `recoveryToken`, and `roles`. A dashboard only needs `displayName`.

**Task:** Propose an appropriate DTO and allowlist; explain why enabling read-only property mode in the evaluator is insufficient.

### Exercise 3 — Per-operation permissions

`total_minor` is viewable by finance, not support; both may see `status`. A CSV export API shares field mappings with the UI.

**Task:** Propose a permission table for **read/export/filter**, tests for SUPPORT/FINANCE roles, and rejection behavior for unpublished fields.

### Exercise 4 — Nested paths and object graphs

A client sends `customer.address.city`. The product only wants to support searching by **shipping city**.

**Task:** Switch to public ID `shipping_city`, build an authorized scalar DTO on the backend, and block arbitrary nested property access.

### Exercise 5 — From EL to DSL

Users need to filter orders by `status = paid` and `total_minor >= 100000`.

**Task:** Design a JSON DSL with field/operator/value allowlists, type validation, AST limits, and mandatory tenant/ACL predicates. Explain why the DSL compiler must never concatenate raw field names into SQL.

## 23. Summary

**Allowlist property access** is a foundational defense whenever systems use Expression Language, dynamic field selectors, or reflection-based object access. It ensures **only server-defined and authorized public field IDs** can result in data reads. Clients must never choose arbitrary property paths, nested objects, methods, or expression sources.

The strongest design usually **avoids EL for field reads altogether**: use literal mappings from field IDs to getters/scalar DTOs, enforce permissions by **operation + role + tenant**, and deny by default. When SpEL/OGNL/MVEL or another evaluator is required, keep expression source trusted, contexts minimal, restrict accessors/methods/resolvers, and test thoroughly. **SimpleEvaluationContext, read-only access, HTML encoding, and property-name denylists do not replace allowlists and authorization.**

Consistent with the injection prevention module's core principle, data must remain data across every boundary: when passed onward to SQL, LDAP, XPath, templates, shells, CSV, or AI tools, continue applying **safe APIs, binding/encoding, and permission checks appropriate to the new sink**.
