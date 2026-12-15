# Expression injection — Preventing data from becoming expression code

## 1. Nature of expression injection

**Expression injection** occurs when data from an untrusted source can alter an expression that the application feeds to an interpreter. Data intended merely as a value gains the opportunity to become operators, invocations, property accesses, or control structures of the expression language.

In Java applications, expression languages can appear in business conditions, display templates, dynamic configurations, or data filtering features. A familiar example is Spring Expression Language — SpEL. Using an expression language does not automatically imply a vulnerability; the issue lies in **the source of the expression, how it is constructed, and what privileges the interpreter can access**.

CWE-917 describes constructing all or part of an expression language statement from externally influenced data without properly maintaining the boundary between syntax and data. Consequences depend on the language and execution context, potentially including reading application data or executing unintended expressions. [MITRE CWE-917](https://cwe.mitre.org/data/definitions/917.html).

Principle example:

~~~text
Intent:
    Compare an order amount against a server-managed threshold.

Broken boundary:
    Concatenate text from request into expression code then evaluate.

Preserved boundary:
    Fixed expression code or typed Java logic.
    Numeric value passed as validated data.
~~~

A useful security requirement does not merely say “block expression injection.” It must stipulate **which sources may author expression code, which data may only pass as values, what the interpreter can see, and what evidence confirms no unintended evaluation**.

Services, requirement IDs, and limits in this lesson are illustrative designs, not default configurations of any framework.

## 2. Conditions creating risk

Risk can be analyzed through three components:

| Component | Question to answer | Example |
| --- | --- | --- |
| Data source | Who can alter the string or config? | Request, message, user-editable record, imported file |
| Interpretation point | Which component parses or evaluates the string? | `parseExpression`, expression resolver, template runtime |
| Execution capability | What can the expression reach? | Variables, root object, properties, functions, resolvers, services |

A piece of data can traverse multiple steps before reaching the interpretation point:

~~~mermaid
flowchart LR
    A[Request or partner content] --> B[Stored in database]
    B --> C[Job reads back config or content]
    C --> D[Concatenated into expression string]
    D --> E[Parser and evaluator]
    E --> F[Decision or output data]
~~~

A database does not automatically make data trusted code. If ordinary users can edit a field in the database and a job later evaluates that field, the trust boundary is still crossed at the job.

Similarly, “only admins can edit” is insufficiently specific. A tenant's content administrator does not necessarily hold rights to configure the application or run code inside the server process. Formula-authoring rights must be treated as system-impacting privileges, not mere text-editing rights.

The specification must distinguish at minimum:

- Expression code managed by the development team in approved source or artifacts.
- Configurations modified by authorized operators through controlled workflows.
- Content or data managed by users, partners, or tenants.
- Stored system data originating from the groups above.

Do not infer trust levels solely from file paths, table names, or role names.

## 3. Distinguishing from other injection types

What injections share is that data can alter how a component interprets syntax. Yet each interpreter has its own grammar and protective mechanisms.

| Type | Interpreting component | What must be kept separate |
| --- | --- | --- |
| SQL injection | Database query engine | Query structure and values |
| OS command injection | Shell or invoked program | Program/parameters per contract |
| Expression injection | Expression evaluator | Expression code and values |
| Server-side template injection | Server-side template engine | Template code and render data |
| XSS | Browser in relevant HTML/JavaScript context | Data content and executable syntax |

Expression injection and template injection can overlap when a template engine supports evaluation blocks. However, do not assume every tool using `${...}` syntax is the same language.

For example, Spring has an expression templating mechanism allowing text to mix with expression blocks. Under the default `TemplateParserContext`, delimiters are `#{` and `}`; parser context affects how strings are interpreted. [Spring Framework — Expression Templating](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/templating.html).

This leads to two points:

**Do not identify vulnerabilities solely by syntax symbols.** A note string containing `#{6 * 7}` can be completely ordinary text if merely stored and displayed as data.

**Do not defend solely by blocking symbols.** When an application calls the parser in raw expression mode, expressions may not need template delimiters. Checking for the absence of `${` or `#{` does not prove absence of expression injection.

HTML output protection also does not replace server-side interpreter protection. A string encoded for HTML display does not thereby become safe data to concatenate into SpEL code.

## 4. Two common mistakes

### 4.1. Passing requests directly into the parser

The following snippet illustrates a dangerous site, not a recommended implementation:

~~~java
Expression expression =
        parser.parseExpression(request.getCondition());
Object result = expression.getValue(context);
~~~

If `condition` is data editable by ordinary users, users are supplying code to the interpreter. Merely capping length or swapping the evaluation context does not make this model safe by default.

For a field meant to be just a note, data like `6 * 7` must remain text. If the application returns the computed result, that signals an out-of-contract evaluation step occurred. This benign test is valid only in authorized test environments and is insufficient to conclude the full reach of the interpreter.

### 4.2. Concatenating values into a seemingly fixed expression

Another variant:

~~~java
String source = "amount >= " + request.getMinimum();
Expression expression = parser.parseExpression(source);
~~~

The fixed prefix `"amount >= "` does not make the whole structure fixed. `minimum` can still add syntax if kept as text and fed into expression source code.

Likewise, wrapping data in quotes inside an expression is not a variable-binding mechanism:

~~~text
Expression code = fixed prefix + quote + data + quote.
~~~

The system is still building source code itself. Correctness then depends on the full grammar, escaping, and subsequent interpretations. Do not base defense requirements on the assumption that “quotes were added so it is just a string.”

In the specification, prohibit both **entire untrusted strings** and **untrusted string fragments** from entering expression code outside approved mechanisms.

## 5. Choosing designs per actual needs

Not every feature needs an expression language. You can choose in decreasing order of interpretive power:

| Product need | Design to consider | Required evidence |
| --- | --- | --- |
| A few fixed conditions | Typed Java logic | No points parsing strings from requests |
| Select one rule from a finite set | Rule ID mapped to server-managed code | ID does not turn into arbitrary class, method, or expression names |
| Rules managed by operations team | Approved, versioned expressions with change control | Expression source separated from runtime data |
| Users need to build custom filters | Structured DSL with permitted fields and operators | Do not use a general-purpose language directly as a sandbox |
| Users allowed to write programs | Dedicated execution platform with isolation model | Security review of execution capabilities, privileges, and resource budgets |

For instance, if the requirement is simply checking whether a server-computed amount meets a threshold, direct Java may suffice:

~~~java
public static boolean reachesMinimum(
        BigDecimal amount, BigDecimal minimum) {
    return amount.compareTo(minimum) >= 0;
}
~~~

This snippet still needs preconditions on nulls, numeric domains, and threshold sources enforced at appropriate places. The key is there is no expression language allowing data to alter syntax.

If clients can choose a `ruleId`, map it via a fixed set such as `MINIMUM_AMOUNT`, rather than treating the ID as a code snippet or arbitrary resource path. Permission to select a rule must also follow business rules; users must not choose an easier rule to bypass mandatory checks.

## 6. When expressions are needed: fixed code, typed data variables

Suppose the development team maintains a fixed expression to evaluate a threshold condition. The expression source is managed alongside the deployment artifact; callers cannot pass or modify it.

Illustrative structure:

~~~text
Expression source:
    #amount >= #minimum

Data:
    amount  = BigDecimal from order total determined by server.
    minimum = BigDecimal from policy managed by server.
~~~

Java code using Spring Expression can be structured as follows:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class MinimumAmountExpression {
    private static final Expression RULE =
            new SpelExpressionParser()
                    .parseExpression("#amount >= #minimum");

    public static boolean evaluate(
            BigDecimal amount, BigDecimal minimum) {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(minimum, "minimum");

        SimpleEvaluationContext context =
                SimpleEvaluationContext
                        .forReadOnlyDataBinding()
                        .build();

        context.setVariable("amount", amount);
        context.setVariable("minimum", minimum);

        Object result = RULE.getValue(context);
        if (!(result instanceof Boolean answer)) {
            throw new IllegalStateException(
                    "UNEXPECTED_RULE_RESULT");
        }
        return answer;
    }
}
~~~

The code illustrates the parser call receiving **a developer-controlled literal**, while numbers are passed via variables. It accepts no `expression` parameter from requests and never re-parses variable values as code.

Preconditions of the example include: numbers already have controlled range and precision; `minimum` comes from an authoritative policy; rule outcome does not replace other permission checks. The code does not implement the entire service or policy management.

A context is created per evaluation to avoid sharing mutable variables across requests. The expression is reused within the same context model and equivalent configuration; do not reuse an instance already evaluated under a broad privilege configuration as if it carried no cached state.

Spring warns that parsed expressions can cache accessor/executor state; do not reuse a single instance across security-distinct contexts. When two different configurations are needed, use separate parsed instances. [Spring Framework — SimpleEvaluationContext API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/SimpleEvaluationContext.html).

This is not an example of “making user-written expressions safe.” The core protection is **users do not supply expression code**. The restricted context only helps narrow capabilities needed for the already-trusted expression.

## 7. A restricted context is not a default sandbox

A statement likely to cause bad design is:

> Just using a read-only context makes evaluating any user-sent string safe.

Read-only typically restricts only certain write operations known to that mechanism. A property read can invoke an accessor; that accessor can perform I/O or mutate another system. Method names and getter shapes do not prove the absence of side effects.

Spring documentation stresses that evaluating SpEL from untrusted sources is inherently dangerous; `SimpleEvaluationContext` restricts features on a best-effort basis and does not guarantee making untrusted expressions safe. All objects reachable through root, variables, properties, functions, and resolvers must be examined. [Spring Framework — Evaluation, Security Considerations](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html).

Therefore, context requirements should explicitly specify:

| Surface | Control question |
| --- | --- |
| Root object | Does it contain services, requests, sessions, or infrastructure objects? |
| Variables | Do they contain only small, typed, permitted data? |
| Property accessors | Can reading a property invoke side-effecting logic? |
| Methods/functions | Can they invoke I/O, access secrets, or change state? |
| Type/constructor/bean resolvers | Are they needed; are any configured unintentionally? |
| Converters | Does type conversion execute logic outside the permitted data domain? |
| Nested objects | Can a DTO lead onward to a broader-privilege object? |

For the example's fixed expression, there is no need to pass `ApplicationContext`, repositories, HTTP clients, or the full order object. Just two numbers suffice.

This design shrinks the reachable surface and makes requirements easier to verify. However, if someone later adds a variable holding a service “for convenience in rules,” that is an execution-capability change requiring a security design review.

Do not treat an immutable DTO as an absolute guarantee if it holds references to other objects with dangerous behavior. Scope must be judged by reachable data and behavior, not merely by whether fields are `final`.

## 8. When users genuinely need a rule language

A feature letting users build their own filters is a different requirement from a note field. Do not implement it by accepting arbitrary SpEL code and adding a blocklist of forbidden keywords.

One option is a structured DSL providing only the needed capabilities:

~~~json
{
  "all": [
    {
      "field": "amount",
      "operator": "GTE",
      "value": "100.00"
    },
    {
      "field": "itemCount",
      "operator": "LTE",
      "value": 10
    }
  ]
}
~~~

This illustrates a filter structure, not a payload to arbitrarily alter security policy. Who may create or apply rules must carry separate permissions.

The DSL contract can restrict:

- Fields strictly within `amount` and `itemCount`.
- Operators strictly within product-supported comparison operators.
- Values parsed into deterministic numeric types.
- Grouping strictly `all` or `any` with bounded element counts.
- No property path traversal, function calls, assignments, or type access.
- No text passed onward into a general-purpose language parser.

The DSL interpreter can walk the structure and invoke typed comparisons. For example, `GTE` maps directly to a numeric comparison. Do not translate the DSL tree into a SpEL string and consider the data “sanitized.”

If text syntax must be supported, the parser must build a well-understood structure and accept only permitted nodes. Validation must occur during parsing and prior to evaluation; depth must not be checked only after the parser has already consumed unbounded resources.

An illustrative set of limits for a small DSL:

| Attribute | Illustrative limit |
| --- | --- |
| Rule request body | Maximum 4,096 UTF-8 bytes |
| Group nesting depth | Maximum 8 |
| Total condition and group nodes | Maximum 64 |
| Elements per group | Maximum 16 |
| Numeric values | Range and precision per field |
| Output | Single boolean |
| Arbitrary functions and I/O | Not provided |

These numbers must be re-selected based on real needs. They are not proof that every language with the same limits is safe.

If the product genuinely requires user-authored programs or expressions with broad capabilities, a dedicated execution model, isolation, and resource access permissions must be evaluated. Do not call an in-process evaluation context a “sandbox” without corresponding mechanisms and evidence.

## 9. Preventing second-order interpretation

A path may be safe the first time yet fail on a subsequent step:

~~~text
1. Store user note as a string.
2. Put note into render data.
3. Take render result as source for a new expression or template.
4. Evaluate a second time.
~~~

Binding data properly at the first step does not ensure later steps hold the boundary. If the resulting string is re-parsed as code, injection risk arises at that new step.

Requirements must cover the data lifecycle:

- User-editable content must not become template source.
- Expression outputs must not be automatically re-parsed as another expression.
- Error messages, report names, or configuration content must not pass through out-of-contract resolvers.
- Stored data retains provenance and edit-permission labels aligned with how it is used.
- When outputting data to display contexts, apply that context's protections rather than evaluating to arbitrarily “substitute variables.”

You do not need to forbid users from writing brackets or template symbols in free text. What must be proven is that they remain data as they flow through the system.

For example, the note `"Reference code: #{6 * 7}"` can be stored and displayed with its literal textual meaning. If a job turns that part into `42` even though the contract has no calculation feature, the job altered how the content is interpreted.

## 10. Permissions, versioning, and policy sources

Expressions stored in a database can be executable artifacts, even if they look like text fields. Thus, managing them requires stricter controls than managing a display label.

For a rule set managed by an operations team, a design might require:

| Component | What to record |
| --- | --- |
| Rule ID and version | Identify exact rule in use |
| Authorized editors | Separated from ordinary business data entry permissions |
| Change workflow | Review before deployment into execution |
| Expression source | Cannot be overwritten by requests or tenant content |
| Context profile | Defines data and capabilities reachable by the rule |
| Release state | Distinguish drafts from runnable versions |
| Revocation/rollback | Mechanism to revert to a known version |
| Execution evidence | Link outcomes to rule version and context profile |

Do not let clients specify an older rule version to bypass a mandatory new policy. If version comes from request data, the server must verify whether that version is permitted in the current context.

Caching is another aspect to examine. A key consisting solely of source text may be insufficient if rules across tenants or contexts carry different privilege boundaries. Cache design must preserve permissions, lifecycle, and data isolation; never share a mutable context from one request with another.

Upgrading engine versions can change syntax, converters, or evaluation behavior. Therefore, requirements must tie to the deployed version and include appropriate regression tests, rather than relying on defaults remembered from another version.

## 11. Resource limits and failure behavior

Even when intended strictly for calculation, expressions can incur heavy CPU, memory, or output costs. Having no network or file access does not mean execution cost is bounded.

Separate budgets must be defined for:

- Code size or rule structure prior to parsing.
- Depth and node count during parsing.
- Operation count or evaluated dataset size.
- Numeric ranges, string sizes, and outputs.
- Concurrent evaluations and job queues.
- Cancellation or isolation mechanisms if work exceeds budget.

A caller-side timeout indicates only that the caller stopped waiting. An operation running in the same process may continue after timeout; requirements must not treat setting a timeout as a guarantee that CPU execution has halted.

Similarly, capping node count does not cap the cost of a function called from a node. A function might perform long queries or I/O. The example's small DSL design avoids exposing such functions.

When parsing or evaluation fails, behavior must be decided per rule purpose:

| Purpose | Failure behavior to decide |
| --- | --- |
| Rule permitting sensitive operations | Must not default errors to allow |
| Optional rule for UI hints | May use published fallback, but never replace mandatory checks |
| User-authored unpublished rule | Reject rule draft, return bounded error response |
| Server-published rule | Log config/operational error, do not blame user input by default |

Responses must not return stack traces, root objects, variables holding sensitive data, or system internals. Logs should suffice to identify the rule and cause without recording full expressions/data outside policy.

## 12. Illustrative security requirements set

The design can be translated into assignable and verifiable requirements:

| ID | Requirement | Addressed risk | Acceptance evidence |
| --- | --- | --- | --- |
| EXP-001 | User data must not serve as expression parser source outside approved features | Data becoming code | Source-to-sink tracing and entry-path testing |
| EXP-002 | Do not concatenate runtime values into expression code | Expression structure alteration | Fixed source; data passed via variables or typed logic |
| EXP-003 | Do not re-interpret outputs or user content in later steps | Stored injection or second evaluation | Benign directive text stays literal across jobs and renders |
| EXP-004 | Context contains only approved data and capabilities | Out-of-scope access | Inventory of root, variables, accessors, functions, and resolvers |
| EXP-005 | Do not treat read-only contexts as sandboxes for untrusted source | Misjudging protection bounds | Design accepts no arbitrary user SpEL |
| EXP-006 | Rules are managed by permissions and versions | Policy tampering via data paths | Ordinary callers cannot edit or select unauthorized policies |
| EXP-007 | DSL accepts only permitted nodes, fields, and operators | Interpretation expansion | Unknown nodes rejected prior to evaluation |
| EXP-008 | Parsing/evaluation enforces appropriate resource limits | Resource exhaustion | Over-size/depth/budget cases fail in a controlled manner |
| EXP-009 | Errors do not default to permit decisions | Control bypass | Failing rules do not trigger protected operations |
| EXP-010 | Caches and contexts do not mix permissions or data | Cross-request leak/state sharing | Verification of tenant, variable, and evaluation config isolation |
| EXP-011 | Do not return internal engine details to clients | Information disclosure | Responses carry only error codes and appropriate diagnostic IDs |
| EXP-012 | Cover all entry paths reaching interpretation points | Missed jobs, messages, or stored content | Sink inventory mapped to corresponding endpoints/jobs |

A requirement like EXP-001 cannot be verified merely by searching for the keyword `SpelExpressionParser`. A framework or wrapper can invoke the interpreter indirectly. Conversely, a literal parse site in code may align completely with the design.

Evidence must examine **the actual data chain to the sink**, not just API names or a single blocked payload sample.

## 13. Acceptance criteria in authorized environments

The cases below use benign calculation markers or test doubles. They describe acceptance criteria, not a report of executed tests.

| Case | Condition | Expected outcome |
| --- | --- | --- |
| T01 | Normal note | Stored and displayed per data contract |
| T02 | Note containing `6 * 7` | Remains text, not auto-evaluated |
| T03 | Note containing `#{6 * 7}` or `${6 * 7}` | Not evaluated because it is a text field |
| T04 | T03 content read back by a job | Does not become template or expression source |
| T05 | Request attempts to send out-of-contract `expression` field | Handled per extra-field rules; never reaches parser |
| T06 | Text string sent in place of a typed number | Rejected per type contract; not converted into source |
| T07 | Non-existent or unauthorized Rule ID | Does not fall back to evaluating ID as code |
| T08 | Fixed rule with two valid number sets | Output varies with values, expression source unchanged |
| T09 | DSL with unknown field or operator | Rejected prior to evaluation |
| T10 | DSL containing out-of-contract property path access | Rejected per permitted structure |
| T11 | Rule exceeding size or depth limits | Controlled stop prior to unbounded cost |
| T12 | Engine or rule throws an error | Does not auto-authorize sensitive operation |
| T13 | Two concurrent requests with distinct variable sets | No cross-contamination of variables or results |
| T14 | Two tenants using different rules | No version/cache/context mix-up |
| T15 | Inspection of reachable objects in context | No uncataloged services or infrastructure objects |
| T16 | Attempt to read a canary property in test environment | Cannot reach out-of-contract properties; no real secrets used |
| T17 | Engine upgrade or context profile change | Regression cases preserve finalized limits |
| T18 | Client receives parse/evaluation error | No stack trace, context data, or infrastructure details |

For T02 and T03, not every text field must return an error. If the contract allows those characters, the right outcome is preserving them as data. Blocking a symbol is not the end goal.

For T15, do not look only at the root object. Inspect objects returned by properties, collection elements, variables, and converters. Mock objects can be used to observe reachability without attempting real operations on files, networks, or production data.

For the illustrative SpEL code, a key piece of evidence is that the source passed to the parser is always an approved literal; request values are never concatenated into it.

## 14. Telemetry and anti-patterns to recognize

A rejection event can take the form:

~~~json
{
  "event": "rule_rejected",
  "ruleId": "FILTER_17",
  "ruleVersion": "3",
  "contextProfile": "catalog-filter-v1",
  "reason": "UNSUPPORTED_OPERATOR",
  "requestId": "server-generated-id"
}
~~~

Identifiers, reason codes, and context profiles must come from controlled domains; never use raw expressions as metric labels. If source must be saved for rule review, apply dedicated view permissions, retention limits, and data policies.

Anti-patterns to avoid include:

**Blocking `${` and concluding safety.** Raw expressions may not use that delimiter; parsers also have multiple modes.

**HTML-encoding before evaluation.** Encoding must match the target interpreter; it does not turn feeding data into expression code into a clear-boundary design.

**Accepting expressions only from the database.** You must know who writes to the database and via which path, including long-stored content.

**Providing a large root object for convenience.** One object can expose numerous objects and behaviors beyond rule needs.

**Read-only means no side effects.** Object and accessor behavior must be examined, not just field assignment rights.

**Length limits in place of capability limits.** A short expression can still execute unauthorized behavior if the context permits it.

**Wrapping every evaluation in a timeout.** Timeouts do not guarantee work has stopped or caused no side effects.

**Re-evaluating on error with a broader-privilege context.** Such fallbacks can defeat the original policy and turn errors into privilege escalation paths.

Expression injection defense starts with deciding who is permitted to supply expression code. For most user data, the right requirement is keeping data in the role of values throughout its entire lifecycle. When a system needs rule-authoring capability, its language, permissions, context, budget, and acceptance criteria must be specified independently.
