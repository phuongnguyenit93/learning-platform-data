# OGNL injection

## Learning Objectives

After completing this lesson, you will be able to:

- Explain **OGNL (Object-Graph Navigation Language)** and why it is not a pure data property-reading mechanism.
- Identify **OGNL injection** vulnerabilities when untrusted data is evaluated as an **expression source** in Java or Apache Struts 2.
- Distinguish **root object**, **evaluation context**, **expression**, **value**, **member access**, and execution process privileges.
- Recognize expression execution paths directly, through Struts 2 ValueStack/tags, messages, config files, stored data, and multiple evaluations.
- Assess impact appropriately: reading unauthorized fields, invoking unintended methods, altering state, or exhausting resources, rather than assuming every expression leads to OS command execution.
- Replace client-selected expressions with **narrow DTOs, field/operator allowlists, fixed handlers, or bounded DSLs/ASTs**.
- Build test suites proving OGNL-like input remains a **value**, cannot alter executed syntax, and cannot access unauthorized objects or tenants.

This lesson belongs to the **Expression injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines when untrusted input is interpreted as commands, queries, or execution syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. In this lesson, the **OGNL parser/evaluator** is the sink of concern; defenses must match OGNL grammar rather than reusing HTML escaping or SQL parameterization directly.

## 1. What is OGNL?

**Object-Graph Navigation Language (OGNL)** is an expression language used in Java programs to reference data in an object graph and compute values. An expression can read properties, traverse multiple object layers, use operators, and in permitted contexts interact with methods or other dynamic components.

Example of a read-only object:

~~~text
CustomerView:
  displayName = "An"
  level       = "GOLD"
  orderCount  = 12

Expression: displayName
Result:     "An"

Expression: orderCount
Result:     12
~~~

An application that only needs to let users pick one of those three fields **does not need** to provide the full OGNL language. If raw text sent by the client is used as an expression, the application has granted the client power over **the traversal path and evaluation capabilities**, rather than merely choosing a business field name.

In **Apache Struts 2**, OGNL plays a role in the expression system and ValueStack. Exact evaluation behavior depends on version, component/tag, and framework configuration. Therefore, during review, inspect **exactly where expressions are received**, rather than assuming every bracketed string executes automatically.

## 2. Expression and data are two different roles

An expression is **structure for the evaluator to interpret**. A value is **data the business logic wants to process or display**.

~~~text
User data:
  "%{1 + 2}"

If treated solely as displayName:
  displayed verbatim as "%{1 + 2}"

If turned into an expression source in a context supporting that syntax:
  may be parsed and computed instead of displayed as text
~~~

The `%{...}` sequence is commonly associated with certain Struts expression contexts. However, a string in a database, HTML, or JSON **is not automatically evaluated by OGNL**. An injection boundary exists only when an API/framework actually **passes it through a parser/evaluator**.

Summary:

| Component | Example | Expected role |
| --- | --- | --- |
| Field key | `displayName` | Narrow API selection |
| Field value | `An` or `%{1 + 2}` | User data |
| OGNL source | `displayName`, `orderCount > 10` | Expression decided by trusted code |
| Evaluation context | Root and objects reachable by engine | Determines capability/impact |
| Rendered output | HTML, text, JSON | Needs separate output policy |

**Rule:** If the API contract is merely selecting a field, do not let callers send **an expression string**.

## 3. What OGNL capabilities require review?

Below are examples for **syntax recognition**. Different engines and policies may reject some forms:

| Category | Illustrative form | Meaning |
| --- | --- | --- |
| Property | `displayName` | Read a property |
| Property path | `profile.city` | Traverse object graph |
| Index | `orders[0]` | Fetch element |
| Arithmetic | `1 + 2` | Computation |
| Condition | `orderCount > 10` | Boolean expression |
| Context variable | `#someVariable` | Context variable reference |
| Method call | `someMethod()` | Invoke method when permitted |
| Static member syntax | `@java.lang.Math@max(1, 2)` | OGNL static member syntax |
| Collection expression | Operators over collections | Can iterate/transform multiple items |

Not every OGNL configuration permits all of these expressions. Yet **that list illustrates the vast gap between a field key and an expression language**.

Even when static methods are blocked, property traversal can still lead to **unauthorized data exposure**. Invoked getters or methods may perform I/O or cause side effects. Thus security assessment must not ask only whether OS commands can be executed.

## 4. Risk model: source → transform → sink → privilege

~~~mermaid
flowchart TD
    U["HTTP / DB / file / queue / AI"] --> D["Untrusted data"]
    D --> T["Format, store, decode, or concatenate"]
    T --> Q{"How is it used?"}
    Q -->|"Value/DTO"| S["Structured business code"]
    Q -->|"OGNL expression source"| E["OGNL parser/evaluator"]
    A["Developer-managed expression"] --> E
    E --> C["Root object + evaluation context"]
    C --> P["Properties/methods allowed by member policy"]
    R["Java process and context object privileges"] --> P
~~~

Four critical questions:

1. **Source:** Who can alter the value before the evaluator receives it? Client, admin, file, database, webhook, or AI model?
2. **Transform:** Is there string concatenation, message formatting, normalization, cache storage/retrieval, or two-pass parsing?
3. **Sink:** Which specific API calls OGNL, or which tag/helper actually evaluates the expression?
4. **Authority:** Which objects, methods, data, credentials, and system privileges reside in the root/context?

A vulnerability occurs when **a source allowed to send data** can control the **expression source** at the sink. A value from a database can still be untrusted because a user wrote it in an earlier step.

## 5. Java: example calling OGNL with untrusted input

**Intentionally unsafe** illustration:

~~~java
import ognl.Ognl;

public final class UnsafeReader {
    public Object read(Object root, String userExpression)
            throws Exception {
        // Do not pass client-chosen raw expressions to the evaluator.
        return Ognl.getValue(userExpression, root);
    }
}
~~~

Specific OGNL APIs and overloads may vary by dependency version; what matters in the example is that **the `userExpression` variable becomes the OGNL source**.

If the product wants to read `displayName`, the API above gives clients the power to supply **a general expression**. An expression might try traversing other root properties, performing computations, or using dynamic features if the context allows.

This is not a flaw caused by variable names, quotes, or special characters in a JSON response. The design error is **placing an untrusted source directly where the parser expects source code**.

## 6. Do not merely test whether an expression executes

A test string like `1 + 2` can be useful to determine whether an engine is **evaluating values as expressions** in an authorized test environment.

However:

- An arithmetic expression succeeding does not prove arbitrary code execution.
- A failing expression does not prove all dangerous expressions are blocked.
- Member access configuration, Struts/OGNL version, and object graph affect outcomes.
- Even when dynamic syntax is restricted, unauthorized field access may still exist.
- Proper tests must prove the **business API does not let input control the expression source**.

Use **benign** probes and test data-flow invariants; there is no need to attempt filesystem or administrative actions to verify the fundamental boundary.

## 7. Struts 2: ValueStack and expression evaluation points

In Struts 2, OGNL is used in several value-retrieval mechanisms, including the **ValueStack** and tags/helpers with expression semantics.

~~~text
HTTP request
   ↓
Action + model
   ↓
ValueStack / OGNL context
   ↓
Tag, formatter, or helper
   ↓
Expression evaluated
   ↓
Rendered output or business processing
~~~

Checks required:

- Does the expression come from a developer literal, a fixed variable name, or **raw input**?
- Is the tag attribute interpreted as an **expression** or literal text?
- Is an already rendered value passed into the evaluator a **second time**?
- Does the framework restrict context/member/static access, and do those restrictions apply on the actual code path?
- Does the root/context contain sensitive services or data?

**Do not conclude that any `%{...}` content in Struts is executed.** Exact behavior depends on the tag/attribute, configuration, and final sink.

## 8. Tag attribute expressions vs. displayed data

In appropriate Struts tag contexts, a developer may fix an expression to retrieve a field:

~~~jsp
<%-- Illustration: developer-defined expression inside a tag. --%>
<s:property value="%{customer.displayName}" />
~~~

Suppose `customer.displayName` holds the string `%{1 + 2}`; the normal business intent is to **display that string as data**, not re-parse it as an expression.

A flawed flow is:

~~~text
Client sends field or message
   ↓
Backend uses that raw string as an expression in tag/helper
   ↓
ValueStack evaluates client-controlled expression
~~~

What must be protected is **source provenance**: the expression is controlled by the developer; client/DB values are passed solely as values. If users need to select fields, use a **field allowlist** before accessing data.

## 9. Evaluation context determines impact scope

An OGNL evaluator does not operate in a vacuum. It typically uses a **root object** and a context holding provided variables/objects.

Objects that should not be carelessly placed in a context for untrusted expressions:

- Entities with fields like password hashes, internal scores, or other tenants' records.
- ORM sessions/repositories or service containers.
- Request/session objects containing tokens or credentials.
- Filesystem/network clients and helpers with side effects.
- Objects whose getters perform lazy loading or expensive queries.
- Runtime/service objects with administrative privileges.

Even a seemingly "read-only" property path can reach an unauthorized field or trigger getters with complex behavior.

**Preference:** Use plain data DTOs with minimal fields, passing no privileged services/objects. Yet a narrow DTO is **impact reduction**, not a justification for letting clients write raw OGNL sources.

## 10. Solution for field-selection APIs: Java switch and DTO

For a requirement to fetch one of `displayName`, `level`, `orderCount`, OGNL can be eliminated:

~~~java
// Java 17: DTO containing only publicizable data.
public record CustomerView(
    String displayName,
    String level,
    long orderCount
) {}

public final class CustomerFieldReader {
    public static Object read(CustomerView customer, String field) {
        if (customer == null || field == null) {
            throw new IllegalArgumentException("Missing input");
        }

        return switch (field) {
            case "displayName" -> customer.displayName();
            case "level" -> customer.level();
            case "orderCount" -> customer.orderCount();
            default -> throw new IllegalArgumentException(
                "Unsupported field"
            );
        };
    }
}
~~~

Properties:

1. Clients only pick a **business key** from a fixed list.
2. No step parses text into OGNL source.
3. No arbitrary property paths or method names.
4. The DTO contains no services/repositories or internal attributes not meant for export.
5. Every unlisted field is rejected.

**Note:** Before constructing the DTO, the application must still verify the caller has permission to view the **customer/tenant**. Preventing expression injection does not automatically grant data authorization.

## 11. Check permissions before returning a field

A narrow business flow:

~~~json
{
  "customerId": "c_103",
  "field": "level"
}
~~~

Illustrative service:

~~~java
public Object readCustomerField(
        Principal principal, String customerId, String field) {

    Customer customer = customerRepository.findByPublicId(customerId)
        .orElseThrow(NotFoundException::new);

    authorization.requireCanRead(principal, customer);

    CustomerView view = new CustomerView(
        customer.getDisplayName(),
        customer.getLevel(),
        customer.getOrderCount()
    );

    return CustomerFieldReader.read(view, field);
}
~~~

Layers to distinguish:

- **Input validation:** `customerId` has valid format, `field` is in the allowlist.
- **Authentication:** `principal` has been verified.
- **Authorization:** principal is permitted to view the object and field.
- **Expression safety:** No raw expression from input.
- **Output safety:** Final value is encoded/serialized appropriately for the context.

This snippet illustrates structure only; repositories, exceptions, and authorization services must be implemented appropriately for the system.

## 12. Field allowlist vs. operator allowlist

A dynamic filter API might accept:

~~~json
{
  "field": "orderCount",
  "operator": "gte",
  "value": 10
}
~~~

No need to ask clients to send:

~~~json
{
  "expression": "orderCount >= 10"
}
~~~

The server can define:

| Field | Operator | Value type | Rules |
| --- | --- | --- | --- |
| `orderCount` | `eq/gte/lte` | Integer | Non-negative, max bound |
| `level` | `eq` | Enum | BRONZE/SILVER/GOLD |
| `displayName` | `eq/startsWith` | String | Length and Unicode limits |
| `internalRiskScore` | Unsupported | N/A | Internal field |
| `tenantId` | Not freely selectable | Taken from auth context | Mandatory scope |

**The `(field, operator)` pair** is the policy unit. Allowlisting only field names while permitting arbitrary operators still gives users control over an unintended filtering language.

## 13. Java: a simple filter without OGNL

~~~java
import java.util.Set;

public final class CustomerFilters {
    private static final Set<String> LEVELS =
        Set.of("BRONZE", "SILVER", "GOLD");

    public static boolean matches(
            CustomerView customer,
            String field, String operator, Object value) {

        if ("orderCount".equals(field)
                && "gte".equals(operator)
                && value instanceof Long threshold
                && threshold >= 0 && threshold <= 1_000_000L) {
            return customer.orderCount() >= threshold;
        }

        if ("level".equals(field)
                && "eq".equals(operator)
                && value instanceof String level
                && LEVELS.contains(level)) {
            return customer.level().equals(level);
        }

        throw new IllegalArgumentException("Unsupported filter");
    }
}
~~~

This is an in-memory example for teaching design, not a production query engine. For large datasets, translate conditions into **structured database APIs and parameter binding**, never concatenating back into free-form OGNL or SQL source.

Key takeaway: field, operator, and applied logic are decided by the server; the client only supplies a **properly typed and bounded value**.

## 14. If dynamic rules are required: use a restricted DSL/AST

A configuration feature may need to combine multiple conditions:

~~~json
{
  "type": "all",
  "conditions": [
    {
      "type": "compare",
      "field": "level",
      "operator": "eq",
      "value": "GOLD"
    },
    {
      "type": "compare",
      "field": "orderCount",
      "operator": "gte",
      "value": 10
    }
  ]
}
~~~

**An AST/DSL is structured data**, not OGNL source. To be safe, constrain:

- Node types: `all`, `compare`, and only truly needed nodes.
- Fields/operators: allowlisted by pairs.
- Data types: explicitly typed enums, strings, integers, timestamps.
- Depth, node count, condition count, processing cost.
- No support for generic method calls, Java class names, reflection, context variables, or arbitrary property traversal.
- No fallback: "if DSL is not understood, call the OGNL evaluator."
- Check permissions and tenant scope at rule evaluation time.

The interpreter may only execute **operations explicitly implemented in code**. If customers require full OGNL syntax, that is a code/expression-authoring feature with its own threat model, not an ordinary form filter.

## 15. Python/JavaScript JSON does not automatically make OGNL expressions safe

Data coming from JSON or a typed API is not automatically safe if the backend ultimately turns values into source:

~~~text
JSON parse succeeds
    ↓
{"field": "profile.city"}
    ↓
Server concatenates field into OGNL expression
    ↓
OGNL evaluator processes property path
~~~

JSON parsing only guarantees JSON syntax; it **does not verify permission to choose expressions**.

Better:

~~~text
JSON parse
    ↓
Schema validation: field belongs only to public enum
    ↓
Authorization by principal and record
    ↓
Fixed dispatch/DTO getter
    ↓
Serialize result per output context
~~~

Do not equate the data parser (JSON) with the expression language parser (OGNL).

## 16. Token blacklists and regex are not solutions

Example of an unsubstantiated patch:

~~~java
// INTENTIONALLY WRONG: client still decides expression source.
if (!input.contains("@") && !input.contains("#")) {
    return evaluateOgnl(input);
}
~~~

Why is this insufficient?

1. OGNL has rich syntax; banning two characters does not restrict all property/method paths.
2. Nested property paths can access unauthorized fields without those tokens.
3. Decoding/normalization or subsequent rendering layers can alter the value.
4. An accepted input can still cause resource exhaustion.
5. Blacklists can break normal user data.
6. Adding new features often causes blacklists to loosen over time without a proper permission design.

No single regex fully describes an expression language while proving all runtime behavior safe. **Change the contract** so users cannot pick raw OGNL sources.

## 17. Escaping does not replace data/expression design

Some injection classes have value-binding APIs or grammatically exact escaping rules, such as SQL parameterization or LDAP filter assertion escaping. OGNL, however, is a feature-rich expression language; you cannot assume an `escapeHtml` or `sanitizeSql` function turns raw OGNL source into a harmless field key.

Best direction:

- Pass only **developer-written literal expressions** to the OGNL parser if the framework requires it.
- Pass user input as **data values**, not expression strings.
- If clients select fields, use enums/allowlists and fixed Java code.
- If formulas are needed, use a small DSL/AST with controlled grammar and evaluator.
- If a literal truly must be encoded inside an expression, use a version- and context-specific API, **never** treating it as a general solution for arbitrary expressions.

HTML output encoding is still necessary if results are displayed on the web; that is a separate layer from protecting the OGNL parser.

## 18. Evaluation context and object exposure risks

Suppose a Java entity contains:

~~~text
CustomerEntity
  displayName
  level
  orderCount
  internalRiskScore
  passwordHash
  relatedAccounts
  adminServiceReference
~~~

If a client-decided expression runs against the full entity, the risk may be **reading unexposed fields** or reaching an object reference outside the task scope.

Even when the engine cannot execute OS commands, data exposure remains severe.

Measures:

- Pass a **field-filtered DTO** into the context.
- Do not expose full ORM entities or service containers unnecessarily.
- Check field-level authorization separately from object-level authorization.
- Review getters that may lazy-load or trigger side tasks.
- Do not let clients traverse property paths arbitrarily.

## 19. Method invocation, side effects, and process privileges

Depending on configuration, an expression engine may permit method calls. If the root/context contains objects like:

~~~text
reportService
accountService
notificationService
databaseSession
filesystemHelper
~~~

letting clients control expressions can trigger unintended side effects if method access allows it.

Impacts to assess:

- Modifying business state.
- Performing write operations or calling other services.
- Reading unauthorized data.
- Triggering side effects from getter/property access.
- Consuming excessive resources by calling heavy methods.

Do not assume every expression engine has arbitrary command execution; **actual impact depends on member-access policy, context, dependency version, and runtime privileges**. The architectural goal remains **keeping client input out of expression sources**.

## 20. Struts/OGNL hardening mechanisms are not the sole solution

Apache Struts 2 and OGNL libraries include mechanisms to restrict class, method, member, and context access across versions. However, these mechanisms evolve with security updates, configuration, and plugins.

When reviewing a real environment:

1. Identify Struts, OGNL, JDK, and plugin versions.
2. Check security guidance corresponding to those exact versions.
3. Check whether options relaxing member/static/class access are enabled.
4. Check whether custom evaluators, interceptors, tags, and helpers traverse the expected security boundary.
5. Test **directly source→sink** and permission boundaries, rather than only re-testing one older blocked payload.
6. Keep dependencies updated under change control.

**A config flag does not replace validation and data modeling.** Even if dynamic methods are blocked, unauthorized property reads or excessive CPU usage can still be issues.

## 21. Sandboxes and minimal contexts

A narrow context, restricted member access, and engine control policies can serve as **defense in depth**. Yet a custom-built OGNL context should not be treated as a complete security sandbox for arbitrary attacker expressions.

Questions to ask:

- Does the context hold sensitive objects or methods with side effects?
- Does property traversal allow reaching nested objects?
- Does the engine support expensive operators or expressions?
- Do getters access DB/network or perform lazy loading?
- Do custom helpers hold higher privileges than the root object?
- Does another place re-evaluate the same expression with a broader context?
- Have security controls been verified on the actual dependency version?

If the product genuinely must execute powerful user-defined languages, consider an architecture with **process isolation, minimal OS privileges, resource limits, and network/filesystem policies**. If the business only needs field selection or record filtering, **do not deploy full OGNL and try to sandbox it**.

## 22. Re-evaluating expressions: second evaluation

A string may be handled as data in a first step, yet become OGNL source in a later step:

~~~text
HTTP message containing "%{1 + 2}"
    ↓
Application stores message safely as text
    ↓
Email/notification worker loads message
    ↓
Second helper accepts string as OGNL source
    ↓
Expression evaluated in worker's context
~~~

That is **second-order OGNL injection** risk.

Paths to look for:

- Formatted messages passed to an evaluator again.
- i18n/formatter helpers with expression resolution mechanisms.
- DB/queue data used as property/path names for ValueStack.
- Admin-entered rule text executed by a worker under service privileges.
- AI-suggested expressions fed verbatim by the backend into an evaluator.

Measure: at every new sink, **store and use schema-bound business data**, never promoting data into expression source. Check permissions at **execution time**, not only at data creation time.

## 23. i18n messages and helpers can create unexpected boundaries

In UI systems, messages have placeholders like:

~~~text
"Hello {name}, order {orderCode} has been processed."
~~~

Many formatters only substitute tokens with values. However, certain helpers/frameworks can process OGNL or dynamic expressions in another step.

When encountering APIs/paths involving `ValueStack.findValue`, `TextParseUtil.translateVariables`, or specific Struts helpers, verify **per version**:

- What is the origin of the message/format text?
- Does the helper only substitute data, or does it actually evaluate OGNL?
- Where is expression syntax accepted?
- What are the context and privileges of that evaluation pass?
- Is there a second parse on already rendered output?

Do not assert that every i18n message is a vulnerability. A problem occurs only when an untrusted value is used as **expression syntax** at an actual evaluator.

## 24. AI-generated rules and prompt injection

An AI assistant might be asked to help build filter conditions:

~~~json
{
  "field": "orderCount",
  "operator": "gte",
  "value": 10
}
~~~

This is validatable data. If the backend instead says "let the model write an OGNL expression and we will evaluate it," model output is promoted to source code.

Defenses:

1. Accept only strictly schema-defined JSON/AST.
2. Backend enforces field/operator allowlists per user and resource.
3. Model cannot add class names, method names, context variables, or dynamic sources.
4. Write actions or external operations require separate policies.
5. Do not treat model output or documents read by the model as privileged directives.
6. Test when the model sends out-of-schema data: the backend must **fail closed**.

Prompt injection and OGNL injection are distinct flaw classes, but they can **chain** if backend tools accept untrusted expression sources.

## 25. OGNL injection vs. XSS and authorization failures

| Issue | Boundary | Mitigation |
| --- | --- | --- |
| **OGNL injection** | Data becomes OGNL expression source | Do not evaluate raw source; DTO/allowlist/DSL |
| **XSS** | Data interpreted by browser as HTML/script | Context-appropriate output encoding/sanitization |
| **Authorization failure** | Principal reads/modifies unauthorized objects or fields | Check principal + tenant + resource + action |
| **Resource abuse** | Expensive expression or query | Bound depth/complexity, timeouts/quotas |
| **OS command injection** | String interpreted by shell as command | Avoid shell; executable/argv allowlist |
| **SSTI** | Data becomes template source | Trusted template source and data context |

For example, a fixed developer-written OGNL expression may read `displayName` properly, yet unsafe raw HTML rendering still risks **XSS**. Conversely, properly escaped HTML does not stop an OGNL evaluator from running client-supplied expressions on the server.

## 26. Testing OGNL injection: verifying invariants

Test suites should prove:

- Clients cannot choose raw OGNL sources.
- Fields/operators are constrained by allowlists.
- Expression-like strings are not evaluated when treated as data.
- Root/context does not expose unintended high-privilege objects.
- APIs do not expose unauthorized fields/tenants.
- No helper/tag or worker re-evaluates data on a subsequent pass.
- No fallback to OGNL when validation fails.
- Errors do not leak object graphs, stack traces, or credentials.
- Expressions/DSLs enforce input size, depth, node count, and execution budgets.

### Test matrix

| Test | Input/condition | Expected |
| --- | --- | --- |
| Valid field | `displayName` | Returns permitted field |
| Unknown field | `unknownField` | Rejected |
| Nested path | `profile.internalValue` | Cannot traverse outside contract |
| Arithmetic expression | `1 + 2` | Not evaluated when input is only a field |
| Struts-like string | `%{1 + 2}` | Verbatim data or rejected per schema |
| Context-like | `#someVariable` | Cannot be used as expression source |
| Static-like | `@java.lang.Math@max(1,2)` | Not evaluated from client |
| Data with special chars | Name containing special characters | Displayed per output context, not parsed as OGNL |
| Wrong type | Object/array instead of string | Rejected |
| Long input | Exceeds limit | Rejected prior to processing |
| Cross-tenant | User A reads record B | No data returned |
| Stored rule | Field from DB/queue | Revalidated at sink |
| AI-suggested expression | Out-of-schema source | Rejected |
| Dependency update | Newer Struts/OGNL | Re-test actual parser paths |

Note: the static-like string in the table is a **benign syntax-recognition sample**. There is no need to execute side-effecting code to verify the boundary.

## 27. Java unit tests for the DTO reader

JUnit 5 can verify the reader does not invoke OGNL:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CustomerFieldReaderTest {
    @Test
    void acceptsKnownFields() {
        var customer = new CustomerView("An", "GOLD", 12);

        assertEquals("An",
            CustomerFieldReader.read(customer, "displayName"));
        assertEquals("GOLD",
            CustomerFieldReader.read(customer, "level"));
        assertEquals(12L,
            CustomerFieldReader.read(customer, "orderCount"));
    }

    @Test
    void rejectsExpressionLikeFieldNames() {
        var customer = new CustomerView("An", "GOLD", 12);

        for (var field : new String[] {
                "1 + 2",
                "%{1 + 2}",
                "#someVariable",
                "@java.lang.Math@max(1,2)",
                "profile.internalValue"
        }) {
            assertThrows(IllegalArgumentException.class,
                () -> CustomerFieldReader.read(customer, field));
        }
    }

    @Test
    void preservesExpressionLikeTextAsData() {
        var customer = new CustomerView("%{1 + 2}", "GOLD", 12);

        assertEquals("%{1 + 2}",
            CustomerFieldReader.read(customer, "displayName"));
    }
}
~~~

The third test is crucial: **expression-like data remains data**. When data flows through real Struts/HTML UIs, add integration tests to ensure there is no **second OGNL parsing pass**.

## 28. Integration testing on Struts and real data flows

In an authorized test environment with real dependency versions:

1. Send a display name containing OGNL-like syntax through the real HTTP parser.
2. Inspect the Struts action, tags/helpers, and actual expression source used.
3. Observe output: data stays text and is properly encoded for HTML/JSON.
4. Check stored values, i18n messages, queues/workers, and email renderers.
5. Test users in two tenants, with permitted and forbidden data.
6. Verify fixed developer-written expressions never accept raw user syntax.
7. Check member access/defaults after dependency upgrades.
8. Test that processing/validation errors do not leak stack traces or sensitive context.
9. Test performance with oversized rules/ASTs.
10. Keep regression tests for code paths that previously re-evaluated expressions.

Do not rely solely on 200/400 response codes or one probe yielding no expected output. **The essential evidence is the source→sink flow and business behavior**, not just one output string.

## 29. Practice scenarios

**Scenario A — Selecting a field via OGNL.** An API accepts `field=displayName`, and the backend passes `field` to `Ognl.getValue`.

*Analysis:* The user controls the expression source. Use a field allowlist and fixed DTO getters.

**Scenario B — Expression-like data.** A user saves the name `%{1 + 2}` and the UI displays it verbatim as text.

*Analysis:* This is valid data as long as it does not pass through an OGNL parser again. Expression-looking strings do not create injection by themselves.

**Scenario C — Blacklisting `@`.** The backend forbids `@` yet still evaluates raw input with OGNL.

*Analysis:* Root cause unresolved; property/method paths, resource abuse, and permissions remain exposed.

**Scenario D — Context contains a service object.** The framework evaluates expressions over a root holding data-modifying methods.

*Analysis:* If member policy allows calling them, side effects can exceed intended scope. Separate into a DTO and remove raw expression input.

**Scenario E — Rule stored in DB.** A worker uses legacy expression text to read a field.

*Analysis:* Stored data remains untrusted at the new sink. Migrate to schema-backed business keys/ASTs, revalidating permissions and logic.

**Scenario F — Struts hardening enabled.** The team concludes field validation is unnecessary because static member access is restricted.

*Analysis:* Incorrect. Unauthorized property access, logic abuse, or double evaluation still need review per version/threat model.

**Scenario G — AI suggests an expression.** A model returns an OGNL source instead of a JSON filter.

*Analysis:* The backend must accept only approved DSL/AST/field schemas, never executing model-written source.

**Scenario H — HTML escaping present.** A UI component escapes display names during rendering, yet the service still calls an OGNL evaluator with raw input.

*Analysis:* HTML escaping does not stop the server-side OGNL parser. Handle every trust boundary.

**Scenario I — Property reads only, yet secret field leaked.** The engine forbids method calls, but the caller requests an internal field.

*Analysis:* This remains a data exposure/authorization issue; field-level allowlists and permissions are independent layers.

**Scenario J — Dependency upgrade.** An old expression stops running on newer Struts, so the team assumes the whole system is safe.

*Analysis:* Re-test actual source→sink paths, tags/helpers, contexts, member access, and permissions; never generalize from one negative test.

## 30. Code review checklist

- [ ] Located every **OGNL parser/evaluator** and Struts tag, ValueStack, or helper path that can evaluate expressions.
- [ ] Pinned/verified Struts, OGNL, Java, and relevant plugin versions.
- [ ] Never turn HTTP/JSON/DB/queue/file/AI raw text into OGNL expression sources for data-only APIs.
- [ ] Clients only send allowlisted fields/actions, never arbitrary property paths, methods, or context variables.
- [ ] Fields and operators are validated as **pairs**, with correctly typed/ranged values.
- [ ] Do not use token blacklists, regex, HTML escaping, or SQL parameters as the primary defense for OGNL injection.
- [ ] Root/context is a narrow DTO; contains no services/repositories/credentials or overly privileged objects.
- [ ] If using dynamic rules, DSL/AST has grammar/node/operator/field allowlists and depth, node count, and cost limits.
- [ ] No fallback from invalid DSL to executing raw OGNL source.
- [ ] No **double evaluation** via tags, i18n, formatters, templates, or workers.
- [ ] Stored data/admin configs/AI outputs are still revalidated at the sink.
- [ ] Authorization checks principal, tenant, record, field, and action.
- [ ] Framework security controls/member access are verified on the actual version, not assumed from a single flag.
- [ ] Tests cover OGNL-like inputs, Unicode, wrong types, oversized inputs, cross-tenant permissions, and sensitive fields.
- [ ] Integration tests prove user text is not evaluated as an expression in subsequent passes.
- [ ] Timeouts/quotas, object/collection bounds, and resource exhaustion protections exist.
- [ ] Errors/logs do not leak stack traces, context objects, tokens, or unnecessary PII.
- [ ] Output is encoded per HTML/DOM/URL/JavaScript context as needed.
- [ ] Dependency updates or new rules/helpers include security regression tests.

## 31. Key Takeaways

- **OGNL injection** occurs when untrusted data enters an **expression source**, no longer acting solely as a value.
- **OGNL is not just field access**: actual capabilities depend on syntax, engine, root/context, member policy, version, and runtime privileges.
- **Struts 2/ValueStack** must be reviewed at the exact tag/helper and expression processing pass; data strings containing `%{...}` are not automatically injection.
- **The preferred solution** for field-reading APIs or bounded rules is **DTOs, field/operator allowlists, fixed dispatch code, or narrow ASTs/DSLs**.
- **HTML escaping, blacklists, hardened versions, or superficial sandboxes** do not replace preserving the data/expression boundary.
- **Authorization, field privacy, side effects, resource budgets, and output contexts** must be verified independently of injection.
- Data from databases, admins, files, queues, or AI can still cause **second-order OGNL injection** if used as source in a later step.
