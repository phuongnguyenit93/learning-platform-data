# Test expression payload: testing injection in expression evaluators

## 1. Objective: proving whether data is evaluated as an expression

**Expression injection** occurs when untrusted data enters the **expression source** that an engine parses and evaluates. The engine may be Spring Expression Language (SpEL), Jakarta Expression Language (EL), OGNL, MVEL, Apache Commons JEXL, a template expression engine, or a product's rule language. Depending on configuration, expressions may merely perform arithmetic or gain abilities to access properties, invoke functions, load types, interact with objects, and perform other tasks.

**Testing expression payloads** is the practice of using **controlled test inputs** to determine:

1. Is data displayed/stored **verbatim**, or compiled, parsed, and evaluated?
2. Is any expression evaluator invoked beyond the feature's intent?
3. If the feature **intentionally permits expressions**, are operators, variables, functions, and resources bounded per contract?
4. Do errors, side effects, information leaks, or authorization bypasses occur on malformed or resource-heavy expressions?
5. Are defenses verified via automated tests and production-equivalent environments?

This lesson covers **defensive testing methodology**, not a guide to running OS commands or extracting secrets via expression engines. The probe examples below use strictly arithmetic, string literals, or non-destructive markers. They are suited for learning how to **detect broken boundaries**, and must only be executed against applications/environments you own or are authorized to test.

### Distinguishing neighboring injection classes

| Flaw type | Interpreter | Data mistaken as |
| --- | --- | --- |
| Expression injection | SpEL, EL, OGNL, JEXL, MVEL, or rule engine | Expression with operators, variables, calls |
| Server-side template injection (SSTI) | Jinja2, Twig, FreeMarker, template engine | Template source / expression inside template |
| SQL injection | SQL parser | Query syntax, conditions, SQL commands |
| OS command injection | Shell / command interpreter | OS command-line syntax |
| XPath/LDAP injection | XPath/LDAP filter parser | Query conditions and structure |
| Cross-site scripting (XSS) | Browser | Markup/script in output |
| Prompt injection | LLM and workflow tools | Out-of-boundary directives/actions |

**Important:** Some template engines embed an expression language. If user input becomes template source, the flaw may be called **SSTI** while also involving **expression injection**. During testing, identify the exact **engine, input, sink, and privilege set** rather than firing one generic character sequence.

## 2. Threat model: data sources, evaluation points, and effective privileges

A risky flow:

```text
HTTP / webhook / queue / file / database
     ↓
Input field: filter, formula, condition, rule, message, label
     ↓
Application interpolates into expression source
     ↓
Expression parser / evaluator
     ↓
Variables, object graph, functions, services in evaluation context
     ↓
Boolean/string/number result or side effect
```

```mermaid
flowchart TD
    U["Untrusted value"] --> P["Parse schema and check types"]
    P --> Q{"Where does content go?"}
    Q -->|"Value for fixed expression"| V["Parser processes code-owned source"]
    V --> E["Evaluator reads input as data"]
    Q -->|"Concatenated into expression source"| C["Parser may see user-crafted syntax"]
    C --> X["Injection: alters expression/semantics"]
    E --> A["Authorization and quotas still needed"]
    X --> A
```

**Sinks** often have names like `parseExpression`, `evaluate`, `eval`, `compile`, `getValue`, or template source APIs. Beyond direct calls, watch for rule engines, workflow runners, expression-enabled configurations, and third-party libraries that auto-interpolate expressions.

An `expression` field in a request **does not automatically prove a bug**: if the product is a calculator or rule-builder letting users author expressions, the parser may be an intentional feature. The focus then shifts to **sandbox/DSL, permitted operations, data exposure, authorization, and resource limits**. Conversely, a field meant only for a customer name or report label **must never** alter an expression.

### Determining privileges of the evaluation context

An expression running in a context with pure numeric variables differs vastly from a context containing full requests, application contexts, services/DAOs, file-reading functions, side-effecting getters, or type-loading privileges. Impact assessment must therefore examine:

- Exact engine and version.
- Evaluation mode, parser options, class/type/property accessors.
- Exposed variables, functions, root objects, bean resolvers, or helpers.
- Principal/tenant and process DB, filesystem, and network privileges.
- Recursion, timeout, memory, output, and concurrency bounds.
- Possibility of **second-pass** rendering/evaluation downstream.

## 3. Designing non-destructive probes: ask the right question, observe the right signal

A *probe* is a test input checking a hypothesis. For expression injection, prefer **side-effect-free** operations/strings—such as checking whether an engine evaluates an arithmetic expression.

Three main observation categories:

| Observation | Reasonable interpretation | What cannot yet be concluded |
| --- | --- | --- |
| Input preserved verbatim | Likely passing through normal data flow | Does not prove all other sinks are safe |
| Computed result appears | Expression may have been evaluated at some layer | Does not yet confirm exact engine or execution privileges |
| Parse/evaluate error | Expression parser or related validation may exist | Does not prove injection or RCE |

For example, a page lets users set a **title**. Entering `{{ 7 * 11 }}` and seeing `77` displayed is a signal to trace whether the backend turned the title into template source. Seeing `{{ 7 * 11 }}` literally may mean the value was handled properly as data. However, another frontend or service could still re-process that string later.

### Rules for selecting probes

1. **Test only within authorized scope:** staging, local, test tenant, mock service, or authorized penetration test environments.
2. **Prefer invariant-preserving values:** benign math and strings, zero side-effecting method calls, zero environment/secret reads.
3. **Include controls:** send normal text, the same text with syntax markers, and syntax-like text altered/literalized.
4. **Define expected output before running:** distinguish "preserved verbatim," "validly evaluated by feature," and "rejected."
5. **Note where data transforms:** HTML escaping, JSON serialization, URL encoding, markdown renderers, or frontend apps can alter strings without expression evaluation.
6. **Check side effects via spies/mocks:** a rejected request must never spawn jobs, send emails, write DB records, or invoke sensitive helpers.
7. **Keep load bounded:** never use infinite loops, huge expressions, deep recursion, or expensive calculations as initial probes.

### Avoid false negatives from choosing the wrong engine syntax

Expression syntax is **not universal**. Jinja2 commonly uses `{{ ... }}` in template source; JSP/EL uses `${...}` in specific contexts; SpEL via raw expression parsing APIs can accept `7 * 11` **without delimiters**. Sending the wrong delimiter and observing no change **does not prove safety**.

Identify the technology and **execution code path** before selecting probes. If the engine is unknown, inspect source/configuration rather than firing random payloads and guessing from error responses.

## 4. Basic probe set: arithmetic, literals, and controlled syntax errors

### Probe A — benign arithmetic expression

When testing an **authorized** template source:

```text
{{ 7 * 11 }}
```

If the engine is Jinja2 and the string truly sits inside **template source**, the result can be `77`. This illustrates evaluator behavior, **not a promise that every template engine behaves identically**. If that string sits in a context variable value, standard Jinja2 renders it verbatim.

### Probe B — literals and code-like strings

Compare an ordinary value against symbol-bearing values:

```text
Report name: Q4
Report name: {{ 7 * 11 }}
Report name: { { 7 * 11 } }
```

Observe the exact **stored/emitted data field**. If symbols are HTML-escaped, that reflects output handling; if arithmetic evaluates, that signals something else. If the app uses Markdown formatting or syntax highlighting, those systems can transform characters without SSTI.

### Probe C — invalid syntax

In controlled test environments, an unclosed marker like `{{ 7 * ` can help verify parser error behavior **when testing a real Jinja2 source context**. Do not treat a `500` response as sufficient proof of SSTI: it could also stem from validation, an API gateway, or unrelated logic.

Errors must be handled safely: never return raw exceptions, classpaths, variables, template sources, connection strings, or internal traces to callers. Good tests assert **both zero side effects and zero information disclosure**, rather than counting status codes alone.

### Probe D — evaluation-order probe

Observe **data at each step** in an instrumented environment:

```text
Input from client
   ↓
Value after parse/validation
   ↓
Template/expression source before compile
   ↓
Bound variables/context
   ↓
Result from evaluator
   ↓
Encoded HTML/JSON/PDF output
```

Record structure yet **never log raw secrets or entire contexts**. If a literal becomes an expression only on a second render pass, tests must cover that pass. Testing only first-pass HTTP output can miss flaws in email workers or PDF renderers.

## 5. Illustrative syntax table by engine: never copy payloads blindly across contexts

The following examples contain only benign operators and **must be understood within the context the engine actually uses**:

| Engine / context | Illustrative arithmetic probe | Conditions to watch |
| --- | --- | --- |
| Jinja2 template source | `{{ 7 * 11 }}` | Evaluates only when in source/template expression; context strings are not auto-reparsed |
| FreeMarker template source | `${7 * 11}` | FreeMarker interpolation syntax; output/formatting per config |
| Jakarta EL in supported JSP/EL | `${7 * 11}` | Only where EL is evaluated, not every string with markers |
| Spring SpEL via `parseExpression` | `7 * 11` | Raw SpEL expressions need no delimiters; template mode uses separate config |
| Thymeleaf Spring dialect | `${7 * 11}` inside an appropriate attribute expression | Raw HTML text does not auto-evaluate; depends on dialect/context |
| MVEL/JEXL via evaluator API | `7 * 11` | Applies when input is actually expression source |
| OGNL via parse/evaluate API | `7 * 11` | Syntax may vary by framework/embedding |

**This table is not a universal payload list for scanning servers.** For instance, Spring SpEL in template parsing mode can use application-defined **prefixes/suffixes**; Spring `#{...}` expressions in framework configuration do not mean every `parseExpression` API expects those delimiters. OGNL, MVEL, and JEXL capabilities vary by version and config; inspect the **exact parser call site**.

Arithmetic is chosen to **detect evaluation capability** without attempting type loading, sensitive property reads, method calls, or command execution. Once evaluation is confirmed or ruled out, do not escalate to dangerous payloads; perform capability and privilege assessment via **code review, context inspection, and unit/integration tests in isolated environments**.

## 6. Signals easily misinterpreted when observing results

### 6.1. `77` is not necessarily injection

If the feature is an "expression calculator" and the user intentionally enters `7 * 11`, returning `77` matches the **contract**. A flaw exists only when the engine evaluates input **unintentionally**, or an allowed expression feature fails to constrain permissions, data, functions, resources, or tenants.

A test must document:

- Is the **input field** actually meant for plain text or expressions?
- Is the **parser** invoked intentionally?
- Which operators/functions does the expression language **policy** allow?
- Which data is the current **principal** permitted to evaluate expressions against?

### 6.2. `500` does not by itself prove SSTI/RCE

Server errors can have many causes. Require **controlled server logs, parser spy tests, handler traces**, and data-flow evidence before concluding expression injection. When parse errors occur, never expose raw diagnostics on public endpoints.

### 6.3. Escaped output does not prove expressions went unevaluated

HTML auto-escaping or JSON encoding operates **after** some expression evaluation steps. An expression may have evaluated on the server and its result subsequently HTML-escaped on output. That is why tests must verify **source vs. value**, not merely check whether XSS appears.

### 6.4. Absence of output does not mean absence of side effects

An expression engine may decide a boolean, rule, routing condition, or task trigger whose evaluation output is **never returned to the client**. Here, tests must check behavior via unit tests, safe telemetry, or side-effect spies rather than assuming "no `77` seen" means no injection.

## 7. Spring SpEL example: threshold data must not become expression source

Suppose the backend checks whether **user age is greater than or equal to a minimum threshold**. If the API receives the threshold from an untrusted configuration system, never concatenate text into SpEL source:

```java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

// UNSAFE: raw threshold becomes part of the SpEL expression.
static boolean isEligibleUnsafe(
    int actualAge, String untrustedThreshold
) {
    ExpressionParser parser = new SpelExpressionParser();
    StandardEvaluationContext context = new StandardEvaluationContext();
    context.setVariable("age", actualAge);

    String expression = "#age >= " + untrustedThreshold;
    Boolean result = parser.parseExpression(expression)
        .getValue(context, Boolean.class);
    return Boolean.TRUE.equals(result);
}
```

When `actualAge = 16` and `untrustedThreshold = "18"`, the expression means `16 >= 18` and evaluates to `false`. Yet the benign test input `"18 or true"` creates the expression:

```text
#age >= 18 or true
```

Under SpEL boolean operator syntax, `or true` can flip the result to `true` even though the user is underage. **Threshold data altered the condition's logic.** This illustrates direct rule expression injection without calling shells, loading classes, or reading secrets.

### Defense A — if business logic needs only numeric comparison, drop the expression engine

```java
static boolean isEligible(int actualAge, String untrustedThreshold) {
    // Accept only decimal integers per contract; enforce business range.
    if (untrustedThreshold == null ||
        !untrustedThreshold.matches("[0-9]{1,3}")) {
        throw new IllegalArgumentException("INVALID_THRESHOLD");
    }
    int minAge = Integer.parseInt(untrustedThreshold);
    if (minAge < 0 || minAge > 120) {
        throw new IllegalArgumentException("INVALID_THRESHOLD");
    }
    return actualAge >= minAge;
}
```

This removes the expression parser completely from a problem needing only comparison. `"18 or true"` is rejected because it violates the numeric contract. Still, users must not choose authoritative minimum-age policies unless business logic permits it. **Data validation and authorization are two independent layers**.

### Defense B — fixed expression, values passed via context

When a feature genuinely needs the engine, keep the **expression controlled by code** and place values in variables rather than interpolating them into source:

```java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

static boolean isEligibleWithFixedExpression(int age, int minAge) {
    ExpressionParser parser = new SpelExpressionParser();
    var context = SimpleEvaluationContext.forReadOnlyDataBinding().build();
    context.setVariable("age", age);
    context.setVariable("minAge", minAge);

    // Expression string owned by developer, never concatenating raw input.
    Boolean result = parser.parseExpression("#age >= #minAge")
        .getValue(context, Boolean.class);
    return Boolean.TRUE.equals(result);
}
```

`SimpleEvaluationContext` is a more restricted option than `StandardEvaluationContext` for many SpEL features, yet **must not be treated as a full sandbox for evaluating attacker-written expressions**. In the example, the direct defense is the **fixed** `"#age >= #minAge"` expression source; `age` and `minAge` are strictly data. If an expression engine is unnecessary, option A is simpler and easier to verify.

### Regression test for the SpEL example

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class AgeRuleTest {
    @Test
    void thresholdIsDataNotExpression() {
        assertFalse(isEligible(16, "18"));
        assertThrows(IllegalArgumentException.class,
            () -> isEligible(16, "18 or true"));
    }

    @Test
    void fixedExpressionUsesTypedValues() {
        assertFalse(isEligibleWithFixedExpression(16, 18));
        assertTrue(isEligibleWithFixedExpression(20, 18));
    }
}
```

In a real project, both methods must live in appropriate classes/modules with proper imports; the illustrative test can adapt JUnit syntax to the project. What matters is that **assertions reflect the contract**, never testing by letting an expression engine execute side-effecting functions. Also test oversized inputs, negative numbers, huge numbers, and unauthorized users/tenants.

## 8. Jinja2: test that literals stay intact, with no second render

With Jinja2, the common boundary is **template source** versus **context data**. This is the template-expression variant; if source is user-controlled, the issue usually falls under SSTI.

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ label }}</p>")

# label sits in data position, not source.
untrusted_label = "{{ 7 * 11 }}"
html = template.render(label=untrusted_label)

assert html == "<p>{{ 7 * 11 }}</p>"
```

This test verifies input resembling a template expression is not evaluated. A control test **strictly inside the test harness** can demonstrate the engine evaluates source expressions:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
assert env.from_string("{{ 7 * 11 }}").render() == "77"
```

Do not conclude an endpoint has SSTI merely because the engine **can** evaluate expressions. You must prove the endpoint **fed user data into source**. Conversely, testing a proper context value does not prove no second-render path exists in email, PDF, or workers.

### The double-render issue

```python
first = env.from_string("{{ label }}").render(
    label="{{ 7 * 11 }}"
)
assert first == "{{ 7 * 11 }}"

# UNSAFE when applied to user data in production.
# Illustrates what happens when output text is compiled again as template source.
assert env.from_string(first).render() == "77"
```

**Defensive tests** should verify the system never calls `from_string`/`render_template_string` a second time on text already containing untrusted data. If multi-stage processing is mandatory, keep *trusted source* separate at each stage and pass data via context rather than treating output as source.

### Autoescape is not an SSTI test

If a user enters HTML `<b>test</b>` and the response shows `&lt;b&gt;test&lt;/b&gt;`, that shows HTML escaping works in the current context. It **does not test** whether `{{ 7 * 11 }}` can be evaluated by the parser. Conversely, output `77` on a dynamic source path proves expression evaluation capability, not that the browser can run JavaScript.

## 9. When a rule engine intentionally allows expressions: test against policy

A promotion manager, table filter, or rule automation system may **intentionally** let users write expressions. For instance, an authorized staff member creates a condition `total >= 1000`. Evaluating it is not a bug merely because computation occurred; the question is **whether expressions run strictly within granted bounds**.

A structured DSL design constrains capabilities:

```json
{
  "field": "totalAmount",
  "operator": "gte",
  "value": 1000
}
```

Here, `field` and `operator` must belong to system-defined allowlists; `value` is a validated numeric type. Never translate arbitrary JSON into source for a powerful language evaluated inside a context holding full application objects.

### TypeScript example without an expression engine

```ts
type Rule = {
  field: "totalAmount";
  operator: "gte" | "lte";
  value: number;
};

type Order = { totalAmount: number };

function matchesRule(rule: Rule, order: Order): boolean {
  if (!Number.isFinite(rule.value) ||
      rule.value < 0 || rule.value > 1_000_000) {
    throw new Error("INVALID_RULE_VALUE");
  }
  switch (rule.operator) {
    case "gte":
      return order.totalAmount >= rule.value;
    case "lte":
      return order.totalAmount <= rule.value;
  }
}
```

TypeScript types help only after data is validated; **HTTP JSON needs runtime schema validation**, never casting `as Rule` and trusting every field. Real systems must also verify principal permissions to create/edit rules, which dataset/tenant rules target, and which actions trigger when true.

### Test suite for intentional DSLs

| Case | Test payload | Expected |
| --- | --- | --- |
| Permitted rule | `field=totalAmount, operator=gte, value=1000` | Accurate comparison result |
| Out-of-allowlist field | `field=internalSecret` | Rejected before evaluation |
| Out-of-allowlist operator | `operator=callMethod` | Rejected, no expression source built |
| Expression-string value | `value="1000 or true"` | Rejected due to numeric type mismatch |
| Oversized/NaN value | Out-of-range or non-finite number | Rejected |
| Object with extra field | JSON containing `className` or `method` | Rejected by strict schema |
| Rule targeting other tenant | Valid ID but wrong tenant | Authorization deny |
| Deeply nested conditions | Overly deep AST | Rejected by depth/node budget |
| Side-effecting evaluation | Mock helper attempting DB write | Zero effectful helpers in permitted environment |

## 10. Building a controlled test harness: separating parser, evaluator, and side effects

Good tests do not require letting arbitrary expressions execute on a real server. At the unit level, **spy** on compile/evaluate calls and assert user text **never appears in source**, while validated values pass through separate bindings.

Python example using a *fake evaluator* recording invocations:

```python
from dataclasses import dataclass

@dataclass
class Call:
    source: str
    variables: dict[str, object]

class FakeExpressionEngine:
    def __init__(self) -> None:
        self.calls: list[Call] = []

    def evaluate(self, source: str, variables: dict[str, object]) -> bool:
        self.calls.append(Call(source, variables.copy()))
        # Fake intentionally avoids parsing or executing expressions.
        return False

def check_age(engine: FakeExpressionEngine, age: int, min_age: int) -> bool:
    if age < 0 or min_age < 0:
        raise ValueError("INVALID_AGE")
    return engine.evaluate(
        "age >= min_age", {"age": age, "min_age": min_age}
    )

fake = FakeExpressionEngine()
check_age(fake, 16, 18)
assert len(fake.calls) == 1
assert fake.calls[0].source == "age >= min_age"
assert fake.calls[0].variables == {"age": 16, "min_age": 18}
```

This example illustrates **checking the parser call contract**; it does not prove a real engine supports `age >= min_age` syntax or matching bindings. Integration tests must run against the actual engine/provider/version API to verify the real parser and context privileges.

### When are integration tests on the real evaluator required?

- When the application must allow a set of expressions.
- When fixing a sink that previously interpolated raw text.
- When the parser has configuration-dependent type/property/method resolution.
- When upgrading engine versions or changing plugins/functions.
- When rules can unlock sensitive actions or affect money, permissions, or resources.

Run these tests in an isolated environment using a **test-only context with synthetic data and side-effect-free helpers**. Never pass production credentials or connect to out-of-scope networks. Use fakes/spies for helpers the app forbids calling, asserting **0 invocations** when input is rejected.

## 11. Designing negative tests per boundary

Do not test markers alone. Verify conditions around the parse/evaluate lifecycle:

| Boundary | Input/scenario | What to confirm |
| --- | --- | --- |
| Data type | Null, object/array instead of string, malformed number | Rejected prior to parse |
| Length | Oversized expression/text | Rejected without allocating huge parser resources |
| Unicode/canonicalization | Whitespace characters, lookalike symbols | Validated per contract; no double decoding |
| Template vs. value | `{{ 7 * 11 }}` in a text field | Never becomes source and never evaluates |
| Expression parser | Marker matched to right engine | Outcome matches policy; never assume all parsers behave identically |
| Quoting | Input with quotes, backslashes, or closing delimiters | Does not break out of fixed expression structure |
| Logical bypass | `18 or true` in numeric field | Rejected, never turns condition always-true |
| Evaluation context | Unprovided variable/field names | Exposes no context internals |
| Function allowlist | Function/method names outside allowed set | Never resolves/calls out-of-policy helpers |
| Tenant | Rule attempts to read other tenant's data | Authorization deny |
| Resource limits | Loops or deep expression ASTs | Quotas/deadlines and complexity limits trigger |
| Error path | Parse errors, evaluator errors | Never flips into allow/default-true |
| Second-order | DB/queue input, second render pass | Provenance/contract rechecked at sink |
| Telemetry | Raw expression with personal data | Never logs secrets/raw sources on general channels |

### Test that failure fails closed on permission conditions

Suppose a rule engine uses expressions to decide **whether to allow an operation**. A parse error or timeout **must never turn into `true`** just to keep the system moving:

```java
// UNSAFE:
try {
    return evaluateAccessRule(expression, user);
} catch (Exception ex) {
    return true; // Fails open without proof of authorization.
}

// RIGHT DIRECTION:
try {
    return evaluateTrustedAccessRule(user);
} catch (RuleUnavailableException ex) {
    return AccessDecision.ERROR;
}
```

The snippet does not define `evaluateAccessRule`, `RuleUnavailableException`, or `AccessDecision`; those belong to the application. What matters is that **ERROR is distinct from ALLOW**. For mandatory authorization decisions, callers must ensure ERROR **never executes the action**; responses may distinguish service unavailability from denied access.

## 12. Practical testing workflow: from hypothesis to evidence

### Step 1 — Identify the feature and data contract

Before running any probe, document:

- Which endpoints, message consumers, or jobs receive the data.
- Which fields are strictly plain text vs. **permitted expressions**.
- Valid data types, size bounds, and identity provenance.
- Which actions execute when a rule evaluates to `true` or `false`.
- Whether template/expression sources are controlled by code, admins, or end users.
- Any downstream systems that could be affected: databases, email, queues, files, networks.

If a rule grants editing rights to an editor, define the **editor's scope**: which fields they may read, which datasets rules target, and whether they can trigger sensitive actions. "Allowed to write expressions" never implies "allowed every method/bean in the process."

### Step 2 — Build three controlled test paths

Suppose a `label` field must be plain text:

| Test group | Input | Purpose |
| --- | --- | --- |
| Baseline | `Quarterly report` | Verify normal feature behavior |
| Benign marker | `{{ 7 * 11 }}` | Detect signs of template expression evaluation |
| Near miss | `{ { 7 * 11 } }` | Distinguish a real parser from other app string transformations |

Select markers **appropriate to the actual engine**, not always Jinja2 syntax. If the engine cannot be determined from source/config, white-box inspection in the next step is far more valuable than guessing engines from output.

### Step 3 — Observe before and after the evaluator

In unit tests, use spies/adapters to check **the source string received by the engine**, bound variables, and allowed functions. In integration tests, observe responses, events, jobs, and the test database. Avoid logging sensitive raw inputs; record **case IDs and test types** instead of full contents.

**Strong evidence** is not merely observing `77`; it includes tracing the data path proving expression source was built from untrusted input, plus regression tests confirming the fix stops input from altering source.

### Step 4 — Classify the result

```mermaid
flowchart TD
    A["Test case: input + contract + expected"] --> B["Run in authorized environment"]
    B --> C{"What was observed?"}
    C -->|"Literal preserved"| D["Boundary likely intact; check other sinks"]
    C -->|"Expression evaluated"| E{"Was it intentionally allowed?"}
    E -->|"No"| F["Injection candidate: trace source origin"]
    E -->|"Yes"| G["Assess DSL policy / authorization / quotas"]
    C -->|"Error or timeout"| H["Classify error, check traces and side effects"]
    F --> I["Fix at sink and add regression test"]
    G --> I
    H --> I
```

### Step 5 — Fix the mechanism, not just one payload

If the issue is a text field concatenated into expression source, switch to a **fixed expression template** passing the field as a variable, or drop the expression engine entirely. Then re-test with markers and other inputs to prove the **entire flaw class** is prevented rather than one string.

If the issue is an overly broad DSL, constrain the AST/grammar/functions, strip powerful objects or helpers from the evaluation context, enforce authorization prior to evaluation, and test side-effecting actions.

### Step 6 — Record scoped conclusions

Example of a high-value technical finding:

> On the label update endpoint, the value `{{ 7 * 11 }}` is preserved verbatim and a spy confirms no template compilation call receives the label as source. On the corresponding email worker flow, a regression test also confirms no second render pass occurs. Untested paths lie outside the scope of this conclusion.

A conclusion like "the WAF blocks arithmetic payloads so expression injection is impossible" is **overstated**; a WAF is only a supplementary observation/blocking layer and depends on context/parsers.

## 13. Black-box and white-box testing complement each other

### Black-box: observing via public interfaces

When only HTTP/APIs are available, compare response bodies, statuses, response times, and business outcomes **within authorized scope**. This spots symptoms, yet has limits:

- Output may not reflect expression results (rules only allow/deny silently).
- Applications use caches, async workers, or multi-pass rendering.
- HTML/JSON encoding transforms output.
- 500 errors or latency spikes have many causes.
- Inputs may be rejected by early validation before reaching the evaluator on the tested path.

When injection is suspected, confirm via instrumentation/source review in a test environment rather than guessing. Never run destructive probing, call sensitive functions, or exploit privileges on unauthorized systems.

### White-box: inspecting where source is built

Read endpoint, adapter, expression compiler, and call-site code. Anti-pattern shapes:

```java
// UNSAFE: user value concatenated into expression source.
String expr = "#order.total >= " + request.getThreshold();
Boolean eligible = parser.parseExpression(expr)
    .getValue(context, Boolean.class);
```

```python
# UNSAFE if untrusted_expression is arbitrary source:
result = expression_engine.evaluate(untrusted_expression, variables)
```

```text
User-created template source
  → Template engine compiles
  → Expression engine evaluates inside template
  → Output HTML-escaped
```

The common thread is data sitting in **syntax position** instead of value position. For Java, a simple fix parses the threshold as a number and compares directly as shown earlier; for features intentionally allowing expressions, enforce AST policies and restricted contexts.

### Combined: proving zero side effects

When expression results affect access, file writes, or notifications, tests should spy on:

- User/tenant authorization services.
- Methods exposed as helpers/functions.
- Database mutations and job queue publishing.
- Outbound HTTP and email.
- Plugin/class loaders or runtime script executors if present.

A rejected request that already invoked an email-sending helper is **not a successful defense**. Likewise, a parse error thrown after instantiating a side-effecting object may have already caused harm despite returning an error response.

## 14. Isolation and resource budgets when testing real engines

An evaluator can burn CPU, memory, stack, emit huge outputs, or invoke provided helpers. Consequently, even tests using valid expressions must run **in properly bounded environments**.

### Designing the test environment

| Layer | Suggested setup | Why |
| --- | --- | --- |
| Data | Test-only fixtures, no real secrets or production accounts | Prevents real data leaks if tests fail |
| Identity | Low-privilege DB/FS/cloud roles; separate sandbox when needed | Limits blast radius |
| Network | Restricted egress, no internal metadata or production API access | Avoids out-of-scope side effects |
| Runtime | Deadlines, memory/CPU quotas, evaluation count caps | Prevents tests from stalling services |
| Context | Primitive DTOs and pure helpers, no powerful services | Limits expression capabilities |
| Observability | Correlation IDs, error types, durations, helper call counts | Provides evidence without logging secrets |
| Failure behavior | ERROR never flips to ALLOW | Prevents fail-open when evaluator cannot verify policy |

**An expression engine sandbox is not equivalent to an OS sandbox.** A config allowing only property reads or blocking type resolution still needs quotas, since valid expressions can still consume excessive resources depending on the language. If the product lets untrusted users author expression source, design a small DSL or isolate the evaluator in a low-privilege process rather than trusting a character blacklist.

### Bounding ASTs and computation counts

For a valid expression DSL:

- Bound **source length**, AST node count, nesting depth, argument count, and operations.
- Support only explicit data types; deny traversal into system object graphs.
- Permit only reviewed pure operators/functions; bound recursion, loops, and memory allocations where the engine supports it.
- Use out-of-process timeouts or verified cancellation if the engine may ignore deadlines.
- Enforce per-request/user quotas and cap batch sizes and output bytes.
- For regex-using expressions, account for ReDoS and configure regex engines separately.

Never rely on "run any expression with a 1-second timeout" as the sole control; within that window, a privileged helper can still cause side effects or read unauthorized data.

### Errors and retries

An invalid, mistyped, or unauthorized expression **must never auto-retry** by relaxing policy, enabling method resolution, or switching to a stronger evaluator. If the evaluator hits an infrastructure fault, bounded retries apply only to safely repeatable operations; never re-run tasks with side effects when completion status is unknown.

## 15. From test findings to engine-specific defenses

| Detected issue | Root-cause fix | Regression test |
| --- | --- | --- |
| Raw user value concatenated into SpEL expression | Fixed expression, variable binding, or direct typed comparison | `18 or true` rejected in numeric field |
| User text concatenated into Jinja2/FreeMarker source | Fixed template source, context values | Arithmetic marker displays verbatim, never evaluates |
| User picks method/bean name in evaluator | Registry/allowlist, withhold powerful beans/services | Out-of-policy methods cannot be invoked |
| Rule builder accepts arbitrary fields/operators | Strict AST schema, field/operator enums, type checking | Out-of-allowlist fields/operations rejected |
| Valid expression runs against other tenant's context | Object authorization and data minimization | Cross-tenant test returns no data / spawns no job |
| Parse error converted to allow | Fail closed, distinct ALLOW/DENY/ERROR outcomes | Parse/timeout never produces ALLOW |
| Template second-render on DB-stored data | Preserve trusted source on every render pass | DB/queue data remains literal downstream |
| Resource-heavy expression | Length/AST/quota/deadline limits and isolation | Threshold-exceeding tests rejected/cancelled cleanly |
| Errors return raw diagnostics | Stable public errors + filtered logs | Responses leak no classpaths or sensitive variable names |

### Distinguishing binding from escaping

**Value binding** keeps the expression source controlled by the application and passes data into typed variables/contexts. This is the closest equivalent to **parameterized queries** in SQL.

**Escaping expression syntax** helps only in specific APIs/engines/contexts when a product genuinely must build source text. It depends on language, quoting, and decode/parse stages. No single "HTML escape," "SQL escape," or universal regex is safe across all expression engines.

**Sandboxes/allowlists** are required when a feature intentionally lets users supply **expression source**. Here you cannot turn the entire expression into a value without losing the feature; you must design the **allowed set of structures and capabilities**.

### Why blacklisting a marker fails to fix the root cause

If an app bans `{{` yet passes input to a raw SpEL parser, that wasn't even the SpEL API's syntax. If an app bans `true` while still concatenating input into expression source, many other ways remain to alter condition semantics. Instead of chasing individual characters/strings, block **the path turning data into source** or use a grammar allowlist enforced by a parser/AST.

## 16. Designing automated CI tests: prove defenses without powerful payloads

A solid regression test must be **deterministic, independent of secrets or network**, and prove an architectural invariant: *untrusted values cannot alter the permitted expression source*.

### Pytest example: title field never compiled as a template

```python
from jinja2 import Environment

def render_title(title: str) -> str:
    if len(title) > 120:
        raise ValueError("INVALID_TITLE")
    env = Environment(autoescape=True)
    template = env.from_string("<h1>{{ title }}</h1>")
    return template.render(title=title)

def test_expression_marker_is_literal() -> None:
    assert render_title("{{ 7 * 11 }}") == "<h1>{{ 7 * 11 }}</h1>"

def test_html_output_is_encoded() -> None:
    assert render_title("<b>test</b>") == (
        "<h1>&lt;b&gt;test&lt;/b&gt;</h1>"
    )

def test_validation_happens_before_render() -> None:
    try:
        render_title("a" * 121)
        assert False, "Expected INVALID_TITLE"
    except ValueError as error:
        assert str(error) == "INVALID_TITLE"
```

The first test proves expression markers pass through the value path; the second verifies HTML output encoding; the third ensures out-of-contract inputs are rejected. **Three tests guard three distinct properties**. Never assume that because HTML is escaped, template compilation paths elsewhere outside this endpoint are safe.

### Negative test example for an expression rule

A safe test for a threshold rule should prove:

```text
Given: user age = 16
When: threshold input = "18"
Then: decision = false

Given: user age = 16
When: threshold input = "18 or true"
Then: validation rejects input before expression compilation

Given: rule source owned by application
When: age=16, minAge=18 bound as typed variables
Then: evaluator returns false, no extra helper is invoked
```

Never write CI tests asking "can the nastiest payload execute?" against production secrets; what matters is designing so **any out-of-contract input cannot become source**. When verifying a specialized sandbox, do so in an isolated pipeline with synthetic data, quotas, and an approved test harness.

### Mutation/regression tests

A helpful review technique is checking whether tests **catch a boundary-breaking regression**. For example, suppose safe code `parseExpression("#age >= #minAge")` were accidentally changed to `parseExpression("#age >= " + rawThreshold)`. Tests should catch raw threshold entering source or reject logic-altering inputs **before the change ever ships to production**.

Do not mutate production branches; simulate this in test-only fixtures or review assertions. The goal is assessing test quality: tests covering only ordinary inputs will miss such regressions.

## 17. Reading test results: from signals to impact severity

**An expression probe returning a computed value does not directly dictate severity.** Classification needs further evidence:

| Observation level | Evidence | Assessment direction |
| --- | --- | --- |
| **Signal only** | Arithmetic evaluates, syntax error, or output shifts | Trace parser; rule out valid features/transformations |
| **Confirmed injection** | Untrusted data enters source and alters semantics outside contract | Fix source/value boundary; add regression test |
| **Context/privilege violation** | Expression invokes helpers/fields or views out-of-policy resources | Restrict context/DSL and object authorization |
| **Side effects present** | Helper/handler called, DB/job/file altered unauthorized in test | Assess impact and isolation/permission layers |
| **Broader capability proved** | Evidence of specific runtime capabilities in authorized environment | Rate based on actual privileges, never guesswork |

Never report "RCE" merely because `{{ 7 * 11 }}` returned `77`. That proves **expression evaluation capability in one context**, not that the engine can run OS commands. Conversely, never downplay cases where expressions can force authorization conditions to always-true: data leaks or unauthorized actions can happen without RCE.

### Concise report template

```text
Finding: Untrusted threshold affects rule expression
Input: threshold (HTTP JSON, intended numeric)
Sink: SpEL expression source created with string concatenation
Probe: benign boolean suffix in isolated test
Observed: rule result changes from deny to allow
Expected: invalid numeric input rejected before evaluation
Impact: authorization/eligibility logic can be bypassed
Evidence: input-to-source code path + test assertion + no production data
Remediation: parse typed integer; use direct comparison or fixed expression
Regression: test rejects non-numeric threshold and verifies deny result
```

This is an informational template, not a claim about any specific application. When reporting, state **engine/version, test scope, principal, resource, execution privileges, and preconditions**, along with conclusion boundaries.

### Never disclose sensitive data in evidence

If testing in an authorized environment surfaces real data in logs or responses, never copy real passwords, tokens, accounts, or personal information into general reports. Use **redaction**, reference IDs, synthetic fixtures, and security reporting channels per organizational policy.

## 18. Self-assessment scenarios

### Scenario A — Title containing expression delimiters

A user enters `{{ 7 * 11 }}` into a title. The page displays that literal string, and logs confirm the engine only rendered the fixed template `<h1>{{ title }}</h1>`.

**Analysis:** No evidence indicates the title was compiled into source on the tested path. Still check alternate paths like emails, PDFs, batch jobs, and subsequent render passes. Auto-escaping serves HTML output as a separate layer.

### Scenario B — Valid calculation inside a formula builder

An authorized editor enters `7 * 11` into a formula tool and receives `77`.

**Analysis:** This may be legitimate behavior. Verify the editor is authorized to edit formulas, the formula language enforces minimal grammar/operators/functions, exposes no objects/secrets, enforces quotas, and produces no out-of-contract side effects. Do not label it injection merely because an expression evaluated.

### Scenario C — Numeric input concatenated into SpEL

The backend uses `"#score >= " + inputThreshold`. `"50 or true"` is passed instead of an integer.

**Analysis:** Expression source is steered by raw input, potentially making logic always-true. Defensive tests must reject non-numeric thresholds or use a fixed source with variable binding.

### Scenario D — Blocking curly braces in input

A team adds validation disallowing `{{`, yet the real system uses raw SpEL expressions and still concatenates input into source.

**Analysis:** Blocking Jinja2 markers does not address the active SpEL syntax. Avoid payload blacklists; change how expressions are constructed or enforce a grammar/AST allowlist if it is an expression-editor feature.

### Scenario E — A helper with file access

A template editor is allowed to write restricted expressions, yet the engine exposes a helper reading system config files. The parser follows syntax properly and autoescape is enabled.

**Analysis:** The risk lies in the **capability exposed to untrusted source**. Autoescape does not revoke the helper's file-reading rights; remove the helper from context, constrain resources/roles, and consider true isolation/sandboxing. Test against mock helpers, never real secret files.

### Scenario F — Queue input treated as a rule

A worker receives text rules from a queue that partner systems can publish to. Because messages arrive via an internal broker, the worker calls the expression engine directly.

**Analysis:** A queue does not automatically make source trusted. The worker must authenticate provenance, check tenant, schema, and permissions; for fixed business conditions, use a structured DSL. If accepting expression source, enforce engine policies, isolation, and quotas.

### Scenario G — Parse error yet policy returns ALLOW

An access-control system evaluates permissions via expressions; on exception, the handler returns `true` to "avoid interrupting service."

**Analysis:** This is a critical fail-open flaw. Tests must verify parse errors, timeouts, and missing variables **never** grant access. Returning ERROR and an infrastructure error response is acceptable, provided the unverified action is not executed.

### Scenario H — Payload never surfaces in response

An expression only decides whether to enqueue a job, printing no output. A pentester inspecting only HTTP bodies sees no change.

**Analysis:** Observing responses alone is insufficient. Unit/integration tests with job-publisher spies or DB state checks must verify whether expressions alter **behavior** outside policy. Never trigger destructive side effects to test; use mocks or isolated environments.

## 19. Pre-release expression payload testing checklist

1. Identified the active **engine, version, syntax, and parse/evaluate APIs**?
2. Is the input field contracted as **plain text** or a **permitted expression**? Which principals may supply it?
3. Are there paths putting HTTP/queue/file/DB/AI data into `parseExpression`, `evaluate`, `eval`, or template source via string concatenation?
4. Were probes selected **for the exact engine and embedding context**, rather than guessed from similar-sounding tech?
5. Are initial payloads **non-destructive, secret-free, free of high-privilege helpers**, and run strictly in authorized environments?
6. Are baseline and near-miss cases included to distinguish expression evaluation from HTML/JSON formatting or text replacement?
7. Have you verified the **exact source received by the parser**, rather than inspecting only final output?
8. Are inputs tested as **typed values/context variables** that never re-parse into source downstream?
9. For intentional DSL features, are fields/operators/functions/types allowlisted, AST/depth bounded, and powerful services withheld?
10. Are principal, tenant, resource, and action checked prior to evaluation or side effects?
11. On parser errors, missing variables, timeouts, or policy denials, is **zero privilege granted** and zero helper invoked?
12. Do tests monitor side effects via DB/queue/file/network spies instead of HTTP status alone?
13. Are CPU/memory/time/output/concurrency limits enforced using synthetic data and fake secrets?
14. Are indirect paths tested: data stored in DB, queues, emails, PDF workers, or second-pass renders?
15. Are regression tests present for arithmetic markers, logical bypasses, wrong types, out-of-allowlist fields/functions, and cross-tenant checks?
16. Do logs and error responses avoid raw expressions, credentials, object graphs, stack traces, classpaths, and sensitive data?
17. Do reports clearly state **evidence and conclusion boundaries**, never equating evaluated arithmetic with RCE?

## 20. Summary

**Testing expression payloads** is not merely sending bracketed strings to see if output turns into numbers. It is a systematic verification of **where data comes from, whether it enters expression source, which capabilities the evaluator holds, and which actions results can trigger**.

A strong testing strategy has four traits:

- **Engine-accurate:** probes match the actual syntax and expression embedding in use.
- **Boundary-accurate:** distinguishes fixed expressions + data variables from input-controlled expression sources.
- **Evidence-accurate:** observes source, context, side effects, and authorization instead of responses/errors alone.
- **Defense-accurate:** favors removing expression engines where unneeded; when needed, applies typed bindings, grammar/AST allowlists, data minimization, least privilege, quotas, and regression tests.

**Key takeaway:** A benign arithmetic calculation evaluated unintentionally is a **signal to inspect and fix the data–expression boundary**, not automatic proof of RCE. When untrusted data remains strictly a **validated value** or an expression inside an **authorized and isolated sub-language**, expression injection risk is eliminated at the root.
