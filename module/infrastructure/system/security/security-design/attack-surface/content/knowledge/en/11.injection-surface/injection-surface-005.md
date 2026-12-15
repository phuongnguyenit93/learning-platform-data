# Expression injection surface

Many applications allow configuring formulas, conditions, business rules, filter expressions, or template content to alter behavior without releasing new code. These features often use an expression language or engine to parse and evaluate expressions. If user- or tenant-controlled data is passed directly into the engine with overly broad permissions, an expression intended only for calculation can access sensitive properties, invoke unintended methods, alter execution flow, or perform actions beyond its original purpose.

**Expression injection** occurs when untrusted data is processed as part of an executable expression, or concatenated into an expression without a safe boundary between data and syntax. Depending on the engine and context, impacts can include out-of-scope data reads, bypassing business conditions, invoking unauthorized functions, accessing system resources, or code execution.

The **expression injection surface** is the set of points that receive, store, compile, evaluate, or execute expressions across the application and related services. In module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, inventorying this surface helps determine where expressions originate, which engine processes them, what context is provided, which permissions can be exercised, and which decisions or actions consume the result.

## 1. What is an expression language?

An expression language is a language with syntax for describing values, calculations, conditions, property access, or invocations within a defined environment. The engine typically parses an expression into an internal structure and evaluates it against a context containing permitted data and objects.

Legitimate use cases:

- Formulas for calculating discounts or taxes.
- Conditions determining whether an order qualifies for a status transition.
- Routing rules for tickets based on request type.
- Filter expressions for records in a report.
- Policies deciding whether an operation is permitted.
- Expressions in templates to render a data field.
- Workflow rules selecting the next step.

Common engines and ecosystems:

| Engine/family | Usage context | What to control |
|---|---|---|
| Java Expression Language (EL) | Templates, Java applications, and bean/property access | Exposed beans, property resolvers, and method invocation |
| Spring Expression Language (SpEL) | Configuration, rules, annotations, and Spring app logic | Evaluation context, type access, constructors, methods, and bean resolvers |
| OGNL | Data binding, web frameworks, and object graph access | Member access, static access, and objects placed in context |
| MVEL | Rule engines, formulas, and expressions in Java apps | Imports, class access, method invocation, and runtime privileges |
| JEXL | Formulas, conditions, and configurable rules | Permissions, namespaces, functions, and context variables |
| JavaScript expression/runtime | Rules, automation, or custom logic | Global objects, built-ins, host APIs, and sandbox boundaries |
| Template expressions | Template engines using expressions to access data or control rendering | Template trust, object exposure, and output encoding |
| Policy/rule DSL | Authorization, routing, workflows, and business decisions | Policy semantics, data permissions, and function-call capabilities |

Not all expression languages share the same capabilities. One engine may support only arithmetic and comparisons; another may allow method calls, class access, or interaction with the host environment. Assessment must be based on the engine's actual configuration and APIs rather than its technology name alone.

## 2. How does expression injection occur?

Risk arises when an application mixes data with expression syntax or grants an untrusted expression an overly broad context.

A typical flow:

1. A user, tenant, or external system supplies a formula or condition.
2. The application stores or forwards that value.
3. A component parses or evaluates the expression.
4. The engine receives a context containing data, objects, functions, or services.
5. The result is used to make authorization decisions, change state, query data, or trigger actions.

If untrusted data can control syntax and the engine can exceed the intended computation, the boundary between configuration and executable code is weakened.

### Example unsafe design

~~~~text
condition = request.parameter("condition")
result = expressionEngine.evaluate(condition, applicationContext)
~~~~

In this example, a request parameter becomes a directly evaluated expression and the passed context may contain numerous application objects. Risk depends on engine capabilities and context contents.

### Safer design

~~~~text
ruleId = request.parameter("rule")
rule = approvedRuleCatalog.find(ruleId)

if rule is missing or disabled:
    reject request

context = buildMinimalRuleContext(currentUser, allowedRecord)
result = restrictedRuleEngine.evaluate(rule.compiledDefinition, context)
~~~~

The second example selects a managed rule, builds a minimal context, and uses a restricted engine. It still requires verifying permissions on the rule, version, data, and outcome before executing an action.

## 3. Distinguishing expression injection from other injection flaws

Different injection types can appear within the same flow but differ in language and where data is interpreted.

| Flaw type | Interpretation context | Example entry point |
|---|---|---|
| SQL injection | SQL query syntax | Filters, searches, database queries |
| Command injection | Shell or OS command syntax | Filenames, tool invocation parameters |
| Template injection | Rendered template syntax | Template content or template fields |
| Expression injection | Expression language or rule engine syntax | Formulas, conditions, policies, dynamic expressions |
| LDAP injection | LDAP filter or query syntax | Directory lookups |
| XPath injection | XPath syntax | XML queries |
| Deserialization issue | Decoded object structure | Serialized payloads from untrusted sources |

Template injection and expression injection can overlap. A template engine may use an expression language to access variables or invoke methods. In such cases, analyze both the template engine's privileges and the expression evaluator's privileges. Do not lump every template flaw under expression injection or assume every expression engine can execute OS commands.

## 4. Data sources that can control expressions

When mapping the attack surface, look for all sources capable of supplying or modifying expressions:

- Forms for creating formulas, rules, or conditions in admin interfaces.
- APIs accepting filters, formulas, query expressions, or policy definitions.
- Tenant-managed configurations in SaaS products.
- Email, report, PDF, or content page templates.
- Imported files containing formulas or expressions.
- Database records created previously or synchronized from external systems.
- Webhooks, message queues, or integration events.
- Workflow and automation configurations.
- Feature flags, environment variables, or deployment configurations.
- Expressions generated by another service and forwarded to an internal engine.

Data submitted directly in a request is not the only untrusted source. An expression stored in a database can still be untrusted if its author lacked authority to define executable logic or if the data was imported from a partner without vetting.

### Assessing trust levels

| Source | Questions to verify |
|---|---|
| Source code controlled by the engineering team | Is it reviewed, tested, and released through standard pipelines? |
| Configuration created by internal administrators | Which roles may edit it, and is approval required? |
| Configuration created by tenants | Are tenant isolation and engine restrictions enforced? |
| Content entered by end users | Is it treated strictly as data or evaluated as an expression? |
| Data from partners | Is the sender authenticated, and are schema and version verified? |
| Data imported from files | Is it validated, approved, and tagged with provenance? |

Trust levels must be explicitly documented. Do not elevate an expression's trust level simply because it was stored in a database or forwarded by an internal service.

## 5. Sinks and engines to inventory

A sink is where data is parsed or evaluated as an expression. Common points include:

- Expression engine `evaluate` or `compile` APIs.
- Template renderers and template compilers.
- Rule engines used for business decisions.
- Authorization policy engines.
- Workflow/automation engines.
- Dynamic report or query builders.
- Dashboard data filters.
- Ticket routing, classification, or assignment systems.
- Script adapters or runtimes for plugins.
- Services translating formulas into queries or actions.

For each sink, record:

- Engine name, version, and configuration.
- Supported syntax and execution capabilities.
- Expression source and approval workflow.
- Context variables and exposed objects.
- Exposed functions, namespaces, beans, or host APIs.
- Privileges of the evaluating process/runtime.
- Data that can be read or modified.
- Timeouts, memory, recursion, and evaluation count limits.
- How results are stored, logged, cached, and how errors are handled.

A single engine may be used across multiple features with different contexts. Therefore, do not inventory only at the library level; link each usage to its endpoint, service, and effective permissions.

## 6. Context and object exposure

Many expression engines evaluate expressions within a context containing variables, objects, functions, or services. The context dictates what the expression can observe and affect within the application.

Examples of overly broad context contents include:

- Application container or dependency injection container.
- Services with database write privileges.
- User objects containing credentials or internal attributes.
- Request/response objects.
- File, network, or process utilities.
- Class loaders, reflection APIs, or objects providing class access.
- Administrative beans or broadly privileged services.

If an expression only needs to calculate a discount from an order total and customer tier, there is no reason to pass the entire application context into the engine.

### Minimal context

Design contexts using allowlists:

- Pass only primitives, immutable values, or read-only DTOs.
- Provide only required business attributes.
- Never place request, response, session, application context, or admin services into a rule context.
- Do not expose reflection, class loading, file, network, or process APIs.
- Prevent expressions from mutating original objects or calling setters.
- Isolate contexts per tenant and per operation.
- Limit context lifetime; do not reuse sensitive data across requests.

A minimal context reduces both unintended data reads and state mutations. However, you must still verify permissions on each record and tenant before placing data into the context.

## 7. Property, method, and class access

Property access may appear harmless yet open paths to other objects. If an engine supports method invocation, static methods, constructors, reflection, or class resolution, an expression may wield capabilities far beyond requirements.

Capabilities to check:

- Accessing public or inherited fields/properties.
- Invoking getters with side effects or returning sensitive objects.
- Invoking methods that mutate data.
- Accessing static members or classes.
- Instantiating new objects via constructors.
- Accessing registered beans, namespaces, or functions.
- Traversing object graphs across multiple relationships.
- Using reflection or class loaders.

Measures:

- Disable method invocation if the use case only requires arithmetic and comparisons.
- Expose getters only on DTOs designed specifically for expressions.
- Never place arbitrary beans/services into the context.
- Restrict classes, constructors, namespaces, and functions via allowlists.
- Disable reflection, class loading, and static access where the engine permits.
- Use custom property accessors or resolvers to allow only approved fields.
- Check for side effects and ensure rules cannot invoke state-changing actions outside their intent.

Do not attempt to maintain a long denylist of dangerous method names. New APIs or inherited methods can expose unlisted access paths. Allowlisting permitted operations and data types is much easier to control.

## 8. Designing safe DSLs and rules

If users need to configure logic, consider a narrowly scoped DSL instead of allowing general-purpose programming expressions.

A DSL might support only:

- Numeric, string, boolean, and date literals.
- Bounded arithmetic operations.
- Equality, inequality, greater-than, and less-than comparisons.
- Logical `AND`, `OR`, and `NOT` operators.
- Access to explicitly declared fields.
- Registered pure functions with no side effects.
- Condition groups with bounded nesting depth.

Example JSON rule declaring a discount condition:

~~~~json
{
  "ruleId": "discount-standard",
  "version": 3,
  "when": {
    "all": [
      { "field": "customerTier", "operator": "equals", "value": "gold" },
      { "field": "orderTotal", "operator": "greaterThanOrEqual", "value": 100 }
    ]
  },
  "then": {
    "action": "applyDiscount",
    "discountPercent": 5
  }
}
~~~~

In this model, users select fields, operators, and actions from permitted lists. The server validates schema, data types, rule creation permissions, and maximum discount limits before saving. Actions map to fixed server-side handlers; rules cannot invoke methods directly or access system resources.

### AST inspection

If an expression language is still required, parse it into an Abstract Syntax Tree (AST) and inspect it prior to evaluation:

1. Allow only necessary nodes such as literals, declared identifiers, operators, and approved functions.
2. Reject nodes accessing classes, constructors, reflection, assignments, or unapproved method invocations.
3. Enforce type checking and explicit type conversions.
4. Limit node count, depth, and expression size.
5. Compile into an immutable approved representation.
6. Evaluate inside a minimal context and bounded runtime.

AST validation must rely on the engine's official parser for a supported version. Never validate syntax using regexes and assume all dangerous expressions are blocked.

## 9. Sandboxing and runtime isolation

Sandboxing restricts an expression's capabilities during evaluation. The objective is to ensure bugs in rules or engine limitations cannot expose out-of-scope resources.

Control layers:

- Evaluation context contains only permitted data.
- Property and method resolvers restricted by allowlists.
- Omit class resolvers, constructors, reflection, and host objects unless required.
- Do not register functions with side effects or broad privileges.
- Run under a dedicated identity with minimal OS permissions.
- Limit CPU, memory, execution time, step counts, and recursion.
- Restrict filesystem, network, and process access at the runtime/container layer.
- Separate rule-evaluation workers from the main application if risk warrants it.
- Use supported engine versions and apply security patches.
- Terminate or isolate evaluations that exceed limits.

Do not treat a library's built-in sandbox as the sole security boundary. Sandbox guarantees can vary across versions, configurations, or exposed APIs. For expressions supplied by untrusted tenants, evaluate process/container isolation and OS/platform resource limits.

## 10. Compilation, caching, and expression lifecycle

Many engines parse or compile expressions and cache them for reuse. This improves performance but requires controlling provenance and versioning.

Questions to verify:

- Is the expression compiled on creation, on save, or per request?
- Who is authorized to create and modify compiled expressions?
- Does the cache key include tenant, rule version, and engine configuration?
- Can a revoked rule continue executing from cache?
- Do context or schema changes invalidate the semantics of older expressions?
- Can approved versions be distinguished from drafts?
- Is there an audit trail of author, approver, and release timestamp?

Assign ID, version, owner, status, and content hash to approved rules. When updating a rule, create a new version, review, and release via workflow; never silently overwrite an active expression.

Caches must isolate tenants and scopes. Never share cache entries across tenants if contexts, functions, or permissions can differ. Upon rule revocation, invalidate caches and compiled artifacts held by workers.

## 11. Expression injection in authorization and policy engines

Expressions may be used to decide who is allowed to perform an action. These cases directly impact access control.

For example, a policy engine might accept conditions based on role, tenant, resource owner, and workflow state. If someone with policy-editing privileges alters the condition, they could accidentally or intentionally grant overly broad access.

Principles:

- Separate policy authors, reviewers, and approvers for high-impact policies.
- Do not let a policy grant permission to edit itself without independent controls.
- Default to deny when no rule matches or evaluation fails.
- Never bypass authorization checks when the engine errors, times out, or returns an indeterminate result.
- Derive tenant, resource owner, and scope from server-verified context.
- Log policy versions and decisions for auditability.
- Run permission regression tests before publishing policies.
- Support rollback to a known-safe version.

For authorization, an error or indeterminate outcome must never be interpreted as `allow`. Behavior when the engine is unavailable must be explicitly defined according to the operation's risk level.

## 12. Expressions in templates and dynamic content

Template engines typically support placeholders, conditionals, loops, and expressions to access data. If users can edit templates or template content is built from untrusted data, clearly separate trusted templates from data values.

Measures:

- Do not render end-user-supplied templates using an engine with full application access.
- Use managed, reviewed, and versioned templates.
- Pass data via dedicated variables rather than concatenating data into template strings.
- Use auto-escaping and output encoding matched to HTML, attribute, URL, JavaScript, or CSS contexts.
- Never disable escaping merely for display convenience.
- Provide only required variables/DTOs to the template.
- Disable method invocation and host APIs if unneeded.
- Isolate rendering workers and limit resources when processing untrusted templates.

Output encoding stops displayed data from becoming syntax in the output context, but does not prevent an expression engine from evaluating that same string as an expression prior to rendering. Protect both the evaluation step and the output step.

## 13. Resource limits and resource-exhausting expressions

An expression does not need system code execution to exhaust resources. For example, it can trigger iterative calculations, scan large collections, call expensive functions, build deeply nested structures, or trigger slow regex evaluation.

Limits to consider:

- Expression string length and AST node count.
- Parenthesis nesting, condition grouping, and object traversal depth.
- Function invocation counts and evaluation step counts.
- CPU time and wall-clock timeouts.
- Memory, object counts, and result size.
- Number of collection elements traversed.
- Regex complexity and execution time.
- Number of rules evaluated per request.
- Concurrent evaluations per user/tenant.
- Queue and worker limits.

Do not rely solely on HTTP request timeouts. An evaluation may keep running inside a worker after the client disconnects. Implement cancellation, runtime timeouts, and resource reclamation when tasks are aborted.

## 14. Errors, logging, and sensitive data

Parse or evaluation errors can disclose class names, properties, methods, paths, or internal structures. Never return stack traces or runtime internals to clients.

Logs should capture:

- Rule ID and version.
- Engine and version.
- Caller, tenant, and endpoint.
- Start/end timestamps and resource usage.
- Allow/deny or success/failure outcome at an appropriate level.
- Categorized parse, validation, timeout, or sandbox violation errors.
- Approval/change ID and correlation ID.

Do not log entire expressions if they may contain personal data, secrets, or sensitive business logic. Record hashes, IDs, and filtered details for traceability. Protect logs from tampering and restrict access on a need-to-know basis.

Avoid returning detailed messages such as "internal class X not found" or "method Y not allowed" to end users if they aid application discovery. Return generic messages and use correlation IDs for operational lookup.

## 15. Inventorying the expression injection surface

An inventory record should connect data sources, engines, contexts, privileges, and downstream actions.

| Field | Content to record |
|---|---|
| Surface ID | Stable identifier |
| Application/service | Owning service |
| Entry point | Endpoint, form, import, template editor, or configuration API |
| Expression purpose | Formula, rule, filter, template, or policy |
| Source/trust level | User, tenant, admin, partner, or reviewed code |
| Engine/version | Engine name, version, and configuration |
| Parser/evaluator | Compiling and evaluating component |
| Context | Variables, DTOs, objects, functions, and namespaces provided |
| Capabilities | Exposed properties, methods, classes, file, network, or host APIs |
| Runtime identity | Identity and privileges of the process/worker |
| Downstream effect | Controlled decisions, queries, updates, or actions |
| Limits | Timeout, memory, AST size, recursion, and concurrency |
| Approval/lifecycle | Owner, reviewer, version, state, and expiration |
| Logging/monitoring | Audit events, metrics, and alerts |
| Evidence | Configuration, tests, source, and verification timestamp |

### Discovery sources

- API specifications and route configurations.
- Source code calling `evaluate`, `compile`, `parse`, or `render` functions.
- Expression engine and dependency injection configurations.
- Template catalogs, workflow definitions, and rule repositories.
- Tenant configurations and admin interfaces.
- Evaluation logs, audit trails, and registered function lists.
- Worker IAM/runtime identities.
- Build manifests and dependency inventories.

When searching source code, focus on where data enters parsers/evaluators and where results drive actions. Searching library names alone is insufficient because one dependency may be used safely in one place and unsafely in another.

## 16. Controlled review process

Assess only systems, tenants, rules, and environments within approved scope. Prefer checking configurations, unit tests, and staging; never introduce impactful expressions into production or out-of-scope third-party environments.

Steps:

1. List entry points accepting or modifying expressions.
2. Identify the engine, version, configuration, and enabled capabilities.
3. Trace data sources to parsers/evaluators and downstream sinks.
4. Inspect context variables, objects, beans, functions, namespaces, and resolvers.
5. Verify whether expressions can access classes, methods, reflection, or system resources.
6. Check authorization on rules, tenants, records, and triggered actions.
7. Verify AST validation, type checking, allowlists, and sandbox policies.
8. Verify timeouts, memory, recursion, collection size, and concurrency limits.
9. Check caching, versioning, approval, rollback, and rule revocation.
10. Reconcile logs, alerts, and behavior when evaluation errors or times out.
11. Record evidence, limits, and owners for each finding.

### Safe verification checks

- Valid expressions within the permitted DSL produce expected results.
- Identifiers or fields outside the allowlist are rejected.
- Disallowed methods, classes, namespaces, or functions cannot be accessed.
- Tenants cannot read another tenant's data or rules.
- Rules granted only calculation rights cannot mutate source data.
- Expressions exceeding size, depth, or time limits are terminated.
- Evaluation errors never fail open into an `allow` decision.
- Revoked rules are no longer served from caches or workers.
- Template outputs are encoded for the target context.
- Logs do not leak sensitive expressions, stack traces, or secrets.

You do not need to attempt OS API calls or access real resources to verify a sandbox. Inspect resolver configs, unit tests with mock objects, and isolated test harnesses to confirm blocking behavior.

## 17. Common design flaws and mitigations

| Situation | Risk | Mitigation |
|---|---|---|
| Evaluating expressions directly from requests | Caller controls executed syntax | Use a DSL, rule catalog, or AST validation |
| Passing the entire application context | Expressions can reach services and broad data | Minimal context, read-only DTOs |
| Allowing unrestricted method/class access | Unintended functions can be invoked | Allowlist properties, functions, and classes |
| Tenants editing authorization policies unreviewed | Access can be expanded beyond scope | Approvals, separation of duties, and regression tests |
| Using method denylists | Misses new APIs or inherited paths | Allowlist capabilities and enforce AST controls |
| Untrusted templates running with host APIs | Application data or functions exposed | Trusted templates, sandboxes, and narrow contexts |
| Missing timeouts or recursion limits | Expressions exhaust resources | CPU/memory/time limits and cancellation |
| Rule cache shared across tenants | Rules or contexts mix | Cache keys scoped by tenant, rule version, and scope |
| Evaluation errors treated as `allow` | Access controls bypassed | Deny-by-default and explicit error handling |
| Rule edits lacking audit trails | Hard to trace changes and roll back | Versioning, owners, reviewers, and immutable audits |
| Storing expressions as trusted config | Imported data executed unexpectedly | Attach provenance and trust level |
| Validating input with regex only | Parser may interpret syntax differently | Official parser, AST validation, and type checking |

## 18. Risk prioritization

Priority depends on who can modify expressions, engine capabilities, context and runtime privileges, and the impact of the result.

| Situation | Assessment | Prioritization direction |
|---|---|---|
| End users enter arithmetic formulas with numeric-only context | Lower risk if the engine genuinely restricts operations | Verify DSL, type checking, and resource limits |
| Tenant administers rules with objects containing other users' info | Risk of cross-tenant reads or sensitive data exposure | Isolate context, enforce object authorization, and sandbox |
| Rule engine can invoke database-writing services | Expressions can cause unintended side effects | Separate evaluation from action handlers and restrict functions |
| Policy engine controls authorization | Flawed rules can grant excessive access | Independent review, deny-by-default, regression tests, and rollback |
| User-supplied templates run with app privileges | Risk of accessing host objects or functions | Separate template trust, sandbox, and render workers |
| Engine lacks timeouts or AST limits | CPU/memory exhaustion possible | Enforce runtime and concurrency limits |
| Rule cache lacks tenant/version isolation | Wrong rule or context may be applied | Scope cache keys by tenant, version, and policy scope |

An expression returning only a boolean can still have severe impact if that boolean controls permissions, payments, or deployments. Evaluate downstream effects rather than looking only at the return type.

## 19. Change management and rule lifecycle

Rules and expressions are configuration capable of controlling behavior. High-impact cases require governance similar to code changes.

Proposed lifecycle:

| Stage | Activities |
|---|---|
| Create | Choose DSL/engine; declare purpose, owner, and scope |
| Validate | Parse, type-check, apply AST allowlists and resource limits |
| Review | Check logic, data permissions, side effects, and downstream impact |
| Approve | Authorized sign-off; separate author and approver when needed |
| Release | Assign version, status, and runtime configuration |
| Monitor | Track evaluations, errors, timeouts, and outcome shifts |
| Adjust | Create a new version and run regression checks |
| Revoke | Disable rule, purge caches, and stop workers using old versions |

Do not permit direct edits to production rules without an audit trail. Authorization policies, financial rules, or automations altering critical state require independent approval and tested rollback plans.

## 20. Applied example: per-tenant discount rules

A commerce platform allows each tenant to define promotion conditions. Initially, the system accepts an expression string via an admin API and evaluates it in an engine whose context contains all application services.

During inventorying, the team identifies:

| Component | Current state | Designed control |
|---|---|---|
| Entry point | Promotion admin API | Only authorized roles may create rules |
| Source | Tenant-entered expression | Schema-backed, versioned DSL |
| Engine | Expression evaluator | Only needed comparison and arithmetic operators |
| Context | Broad application context | Read-only DTO containing tier, order total, and currency |
| Action | Result can invoke promotion handler | Map to fixed actions; enforce maximum discount caps |
| Runtime | Worker using app identity | Dedicated identity with read-only access to required data |
| Limits | No depth limits | AST limits, timeouts, and concurrency caps |
| Governance | Rules edited directly | Draft, review, approve, and versioned publish |

The team replaces free-form expressions with a field/operator/value rule structure. The server checks that fields are allowlisted, data types match, and discounts stay within policy. The engine evaluates only against the prepared DTO; handlers execute actions after checking permissions and order state.

Staging tests use two tenants and mock data. The team verifies tenant A cannot read tenant B's data or rules, out-of-allowlist fields are rejected, rules exceeding limits are stopped, and evaluation errors never apply promotions. Upon rule updates, stale caches are invalidated and audits record author, reviewer, version, and release time.

This example demonstrates that controls must cover the expression, context, runtime, and triggered actions together. Filtering input characters alone is insufficient if the engine retains broad privileges.

## 21. Tracking metrics

Useful metrics:

- Number of expression entry points and engines per service.
- Percentage of engines with owners, supported versions, and reviewed configurations.
- Percentage of rules with provenance, version, and approver.
- Count of evaluations rejected due to AST, type, or allowlist checks.
- Count of timeouts, memory limits, and sandbox violations.
- Count of rules with non-standard permissions or contexts.
- Count of authorization policy changes and rollbacks.
- Percentage of expired or unowned rules.
- Time from rule revocation until caches and workers stop using it.
- Count of evaluation errors handled via deny-by-default.

Define clear denominators and scope. Do not treat high rule rejection counts as the sole success indicator; elevated counts may indicate attacks, but could also reflect an unusable DSL or misconfiguration.

## 22. Self-check list

Before considering the expression injection surface managed, verify:

1. Have all places receiving, storing, compiling, or evaluating expressions been listed?
2. Does every source have a clear trust level, owner, and approval process?
3. Are the engine, version, parser, and execution capabilities identified?
4. Does the context contain only minimal required data and objects?
5. Are methods, classes, reflection, constructors, namespaces, and host APIs restricted?
6. Is a DSL or AST allowlist used instead of general-purpose expressions where appropriate?
7. Are type checking and validation performed using the official parser?
8. Does the runtime enforce timeouts, memory, recursion, AST size, and concurrency limits?
9. Do workers run with minimal identity, filesystem, and network privileges?
10. Do authorization rules have independent review, deny-by-default, and rollback?
11. Do caches isolate tenants, rule versions, and policy scopes?
12. Do templates have trust boundaries, narrow contexts, and proper output encoding?
13. Do logs provide sufficient auditability without exposing sensitive expressions, data, or secrets?
14. Do tests have approved scope, mock data, and adequate evidence?
15. Are rule changes, revocations, and expirations synchronized to caches and workers?

If any answer is missing, document the expression source, engine, context, runtime identity, downstream actions, and responsible owner. A useful expression injection inventory must show who can supply logic, under what privileges it is evaluated, what data can be accessed, and how the system prevents an expression from exceeding its approved purpose.
