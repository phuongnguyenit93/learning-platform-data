# Directive Validation in GraphQL: Constraining Syntax, Locations, and Security Behavior

## 1. What Is Directive Validation?

In **GraphQL**, a *directive* is a construct prefixed with `@`, attached to a specific part of a GraphQL document to supply **additional metadata or alter behavior** according to the specification and implementation. For example, `@include(if: ...)` and `@skip(if: ...)` determine whether a field or fragment is executed in the result. Systems can also define custom directives such as `@requiresRole`, `@cacheControl`, or `@cost`.

**Directive validation** checks whether directives used in a GraphQL document are **declared, placed at valid locations, given valid arguments, compliant with repeatability rules, and consistent with the type system**. For executable documents, this step is part of **GraphQL document validation** against the schema before resolvers execute.

However, there is a critical boundary:

> **A directive that is valid under the GraphQL schema does not mean the directive's behavior is safe, the sender is authorized to access the data, or the server actually enforces the directive's policy.**

This lesson belongs to the **GraphQL** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module investigates injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside defenses via parameterization, output encoding, testing, and context-aware controls. In GraphQL, we must separate **directive syntax in documents**, the **GraphQL validator**, the **executor/resolvers**, and **downstream interpreters** such as SQL or template engines.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **directive definitions**, **directive usages**, and executable documents versus Schema Definition Language (SDL).
2. Validate **directive names, locations, argument names/types/values, required arguments, duplicate arguments, repeatability, and variables**.
3. Understand `@skip`/`@include` and why they **never replace authentication, authorization, or query cost limits**.
4. Design safe custom directives without turning client-supplied strings into **class names, SQL, URLs, shells, or access permissions**.
5. Distinguish **static validation**, **runtime variable coercion**, and **business-level enforcement**.
6. Implement examples in **GraphQL.js**, using server-controlled schemas and authorization in resolvers.
7. Evaluate fragments, aliases, batching, persisted queries, gateways/federation, and incremental delivery.
8. Build a test matrix, logging strategy, and review checklist for directive validation at API boundaries.

## 2. Directives Are Contextual Metadata, Not Arbitrary Statements

An executable GraphQL document can use a directive to make a selection conditional:

~~~graphql
query OrderDetails($showTotal: Boolean!) {
  order(id: "ORD-42") {
    id
    total @include(if: $showTotal)
  }
}
~~~

Here:

- `query` declares the operation.
- `$showTotal: Boolean!` declares a non-null Boolean variable.
- `total` is a field of type `Order` in the example schema.
- `@include(if: $showTotal)` is a **directive used on a field selection**.
- When the variable is `true`, the field can be included unless excluded by another `@skip` condition.
- When `false`, the field is excluded per standard directive semantics.

A directive is neither JavaScript syntax nor a mechanism that creates new permissions. It carries meaning strictly according to the **GraphQL specification, schema, and implementation**.

### 2.1. Directive definition vs. directive usage

A schema may declare a custom directive:

~~~graphql
enum Role {
  VIEWER
  ADMIN
}

directive @requiresRole(role: Role!) on FIELD_DEFINITION

type Query {
  publicInfo: String!
  auditLog: [String!]! @requiresRole(role: ADMIN)
}
~~~

`directive @requiresRole(...) on FIELD_DEFINITION` is the **definition in SDL**. `@requiresRole(role: ADMIN)` on `auditLog` is a **usage on a schema field definition**.

This differs from a client trying to attach the directive in a query:

~~~graphql
query {
  auditLog @requiresRole(role: ADMIN)
}
~~~

If `@requiresRole` is declared only on `FIELD_DEFINITION`, using it on an executable field (`FIELD`) is **invalid by location**. Moreover, even if a schema permits a directive inside an executable document, **clients must never grant themselves permissions by attaching `@requiresRole`**.

### 2.2. GraphQL SDL is not an executable query

Some directive locations belong to **Schema Definition Language**, such as `OBJECT`, `FIELD_DEFINITION`, `INPUT_FIELD_DEFINITION`, or `ENUM_VALUE`. Other locations belong to **executable documents**, such as `QUERY`, `FIELD`, `FRAGMENT_SPREAD`, or `INLINE_FRAGMENT`.

Never write a naive rule like "if the name exists, allow it anywhere." Schema validation must understand **document kind and AST node location**.

## 3. Four Distinct Boundaries in a GraphQL Request

~~~mermaid
flowchart TD
    A["Client input: GraphQL source + variables"] --> B["HTTP body size / authentication / rate policy"]
    B --> C["GraphQL parse: build AST"]
    C --> D["Document validation against trusted schema"]
    D --> E{"Valid directive names, locations, args, types, variables?"}
    E -->|"No"| R["Reject / report GraphQL validation error"]
    E -->|"Yes"| F["Variables coercion + execution policy"]
    F --> G["Resolver-level authorization + domain validation"]
    G --> H["Data access via parameterized/safe APIs"]
    H --> I["GraphQL response / output security policy"]
~~~

**Each step solves a different problem:**

| Layer | Question | Does not replace |
| --- | --- | --- |
| HTTP/parser boundary | Is input within size, depth, and valid GraphQL syntax? | Does not verify tenant permissions. |
| GraphQL document validation | Do fields/directives/arguments/fragments/variables match schema? | Does not verify record ownership. |
| Variable coercion | Do runtime values match input types, required/non-null, and input object contracts? | Does not verify permission to use the value. |
| Execution policy | Is the operation allowed by cost, feature, persisted-query, and time policies? | Does not replace resolver authorization. |
| Resolver/business authorization | Is the actor allowed to perform this action on this specific resource? | Does not replace downstream SQL/HTML safety. |
| Downstream interpreter | Could values become SQL, shell, template, URL... syntax? | Does not prove the GraphQL query was authorized. |

**A query passing the GraphQL validator can still cause security bugs inside a resolver** if values enter raw SQL strings, shell commands, or uncontrolled tenant/role selection.

## 4. Built-In Directives and Extensibility

GraphQL defines directives such as:

- `@skip(if: Boolean!)` and `@include(if: Boolean!)`: conditional execution of fields or fragment selections.
- `@deprecated(reason: String)`: deprecation metadata in schemas for certain definition locations.
- `@specifiedBy(url: String!)`: metadata for a scalar definition.
- Certain GraphQL versions and ecosystems also introduce specialized directives for schemas, federation, or incremental delivery. **Do not assume every engine shares the same directives or runtime mechanisms.**

### 4.1. Example of `@skip` and `@include`

~~~graphql
query CustomerView($showEmail: Boolean!, $skipPhone: Boolean!) {
  customer(id: "C-42") {
    id
    email @include(if: $showEmail)
    phone @skip(if: $skipPhone)
  }
}
~~~

With `showEmail = false`, `email` is omitted. With `skipPhone = true`, `phone` is omitted. However, **whether a field is emitted does not change whether the client is authorized to read it if requested**; the resolver or a verified authorization layer must still enforce policy.

### 4.2. Two directives together

~~~graphql
query Conditional($a: Boolean!, $b: Boolean!) {
  customer(id: "C-42") {
    email @skip(if: $a) @include(if: $b)
  }
}
~~~

The field is included only when **not skipped** and **included**; the order of `@skip` and `@include` should not alter standard semantics.

| `a` (skip) | `b` (include) | Field included? |
| --- | --- | --- |
| false | true | Yes, if reading the field is authorized. |
| true | true | No. |
| false | false | No. |
| true | false | No. |

### 4.3. Built-in directives are not permission checks

If a client can pass `$showEmail: Boolean!` as `true`, that variable merely expresses **intent to request the field**. The backend must enforce **authorization** on `Customer.email` based on actor, relationship, and use case.

## 5. Checking Directive Names (Known Directives)

An executable document must use only directives defined in the **schema used by the validator**, including standard directives supported by the schema.

~~~graphql
query {
  publicInfo @unknownSecurityDirective
}
~~~

If the schema lacks `@unknownSecurityDirective`, this is a validation error. **Do not configure parsers to silently "ignore any `@unknown...`" and execute the query** when policy requires standard validation.

### 5.1. Names are identifiers, not self-enforcing meanings

Names like `@authorize`, `@auth`, and `@requiresRole` are not authentication mechanisms on their own. Giving a directive a security-sounding name **creates no security check**. Without a backend semantic handler or resolver authorization, SDL annotations are inert metadata.

### 5.2. GraphQL names are case-sensitive

`@include` and `@Include` are two different identifiers. Never auto-lowercase directive names without a verified contract, as doing so can make validator and executor disagree.

### 5.3. Do not rely on a name denylist alone

Blocking "scary-looking" names cannot replace schema validation. Even a benign-looking custom directive like `@format` can be dangerous if its handler uses arguments to select template sources, classes, fetched URLs, or SQL fragments.

**Better:** the schema defines the exact set of directives, locations, and arguments; the application adds a **feature-policy allowlist** at the entrypoint if needed.

## 6. Checking Directive Locations

Directive definitions specify **where they may be used**.

Example:

~~~graphql
directive @trace(level: Int = 1) on QUERY | FIELD

directive @requiresRole(role: Role!) on FIELD_DEFINITION
~~~

`@trace` may appear on a **query operation** or a **field in an executable document**, but not on an `OBJECT` in SDL. `@requiresRole` may annotate a **field definition in a schema**, not a field selection in a request.

### 6.1. Valid location example

~~~graphql
query FetchPublic @trace(level: 1) {
  publicInfo @trace(level: 2)
}
~~~

Assuming the schema defines `@trace` as above and also defines `publicInfo`.

### 6.2. Invalid location example

~~~graphql
fragment PublicPart on Query @trace(level: 1) {
  publicInfo
}
~~~

If `@trace` is declared only for `QUERY | FIELD`, it must not appear on `FRAGMENT_DEFINITION`. The validator must reject it rather than coercing the location to `FIELD` for convenience.

### 6.3. Locations of `@skip` and `@include`

Standard directives `@skip` and `@include` are used at locations such as:

- `FIELD`
- `FRAGMENT_SPREAD`
- `INLINE_FRAGMENT`

**Never allow** `@skip` on `QUERY` operations, `OBJECT` SDL definitions, or `VARIABLE_DEFINITION` unless a specific specification/extension explicitly defines that rule. Never build a "global directive handler" that ignores allowed locations.

## 7. Uniqueness and Repeatable Directives

GraphQL regulates **whether a directive may appear multiple times at the same location**.

### 7.1. Normal directives are non-repeatable

~~~graphql
query DuplicateFlag($flag: Boolean!) {
  publicInfo @include(if: $flag) @include(if: $flag)
}
~~~

`@include` is not defined as repeatable, so repeating it on the same field is **invalid** per validation rules. Likewise, a client must never repeat a non-repeatable custom directive expecting the server to pick the first or last instance.

### 7.2. `repeatable` must be explicitly declared

~~~graphql
directive @tag(value: String!) repeatable on FIELD_DEFINITION

type Article {
  title: String!
    @tag(value: "public")
    @tag(value: "indexed")
}
~~~

Two `@tag` directives are valid at the same definition location because the directive is declared **repeatable**. Still, if handlers treat tags as a set of labels, the application must define:

- Are duplicate values allowed?
- Does tag order carry meaning?
- Is there a maximum repetition count?
- Does each value need an allowlist?
- Do annotations affect policy or cache behavior?

**GraphQL-valid repeatability does not enforce those business rules automatically.**

### 7.3. Never apply silent last-wins/first-wins

A proxy or custom runtime that picks the first/last instance of a repeated non-repeatable directive diverges from standard validation. If not `repeatable`, **reject**, never silently merge.

## 8. Checking Argument Names, Count, and Uniqueness

A directive can declare typed input arguments:

~~~graphql
directive @trace(level: Int = 1, label: String) on FIELD
~~~

Usages to check:

~~~graphql
query Valid {
  publicInfo @trace(level: 2, label: "summary")
}
~~~

~~~graphql
query UnknownArgument {
  publicInfo @trace(debug: true)
}
~~~

~~~graphql
query DuplicateArgument {
  publicInfo @trace(level: 1, level: 2)
}
~~~

The second example uses an undeclared argument; the third repeats `level` in a single invocation. **Both must be rejected by document validation** rather than picking one value.

### 8.1. Arguments with default values

With `level: Int = 1`, omitting `level` can use the default. For a non-null argument **without a default**, the required constraint must be enforced. Never assume every `Int!` must be supplied explicitly when the definition provides a valid default.

### 8.2. Validation follows GraphQL typing

- `Int` does not automatically accept numeric strings.
- `Boolean` must not accept `"true"` strings via silent coercion unless a custom input coercion explicitly defines it (not standard).
- `ID` has its own coercion rules, **and never implies the user is authorized to access that ID**.
- Enum values must belong to the schema enum, not arbitrary class names.
- Lists and input objects must follow GraphQL input type and coercion rules.

**Never impose JavaScript or SQL typing assumptions onto GraphQL arbitrarily.**

## 9. Required Arguments and `@include(if: Boolean!)`

The standard `@include` directive requires `if` of type `Boolean!`; `@skip` does as well.

~~~graphql
query MissingRequired {
  publicInfo @include
}
~~~

This fails because required `if` is missing.

~~~graphql
query WrongValue {
  publicInfo @include(if: "true")
}
~~~

This is not a valid Boolean literal either.

~~~graphql
query CorrectLiteral {
  publicInfo @include(if: true)
}
~~~

This last example has a valid directive argument assuming `publicInfo` exists in the schema and no other rule is violated.

### 9.1. A schema-valid directive still needs runtime checks

When `if` comes from a variable, static validation verifies the **variable definition and usage site**; the concrete value arrives at runtime **variable coercion**. Validating the document once does not guarantee every request's variable values are valid.

## 10. Variables in Directive Arguments

GraphQL variables pass **data values** without rebuilding raw GraphQL source on every request.

~~~graphql
query Detail($showTotal: Boolean!) {
  order(id: "ORD-42") {
    id
    total @include(if: $showTotal)
  }
}
~~~

And request variables:

~~~json
{"showTotal": true}
~~~

### 10.1. Static validation differs from runtime coercion

**Static validation** verifies `$showTotal` is declared, matches the `if: Boolean!` type at that position, and satisfies variable-usage rules.

**Runtime variable coercion** checks that `true` is an actual valid Boolean, rejecting missing, null, or mismatched types. Schema validation alone **is insufficient**; every request needs variables coerced and validated before execution.

### 10.2. Nullability and defaults

~~~graphql
query MaybeFlag($showTotal: Boolean) {
  order(id: "ORD-42") {
    total @include(if: $showTotal)
  }
}
~~~

Normally, nullable `Boolean` **is incompatible with a position requiring `Boolean!`**, except where specification variable-usage rules allow it via defaults/non-null conditions. The cleanest contract is declaring `$showTotal: Boolean!` or providing an appropriate variable default per schema and use case.

### 10.3. Variables cannot replace directive names or locations

Variables pass **input values**, never tokens to construct directive identifiers dynamically.

~~~graphql
# Not valid GraphQL syntax to choose a directive name via a variable:
# field @$directiveName
~~~

If an app needs to toggle features, define an **argument/value allowlist** on a known directive or choose a separate server-approved operation. Never concatenate user-supplied directive names to generate query text.

## 11. Fragments and Directives: Validate the Whole Document

GraphQL allows **fragment spreads** and **inline fragments**. Directives can appear on these positions if their definitions permit it.

~~~graphql
query CustomerCard($withContact: Boolean!) {
  customer(id: "C-42") {
    id
    ...ContactFields @include(if: $withContact)
  }
}

fragment ContactFields on Customer {
  email
  phone
}
~~~

Here `@include` applies to the **fragment spread**, not directly to each field inside the fragment definition. The validator must check fragment names, type conditions, directive arguments, and variable usages under their corresponding rules.

### 11.1. Do not inspect only field nodes and skip fragments

A custom cost checker or hand-written directive allowlist walking only `Field` nodes can miss:

- Directives on `FragmentSpread`.
- Directives on `InlineFragment`.
- Directives inside reused fragments.
- Fields selected via aliases and nested fragments.

**Standard GraphQL document validation** must still run; custom security policies must traverse the full AST and resolve fragment references properly.

### 11.2. Fragment cycles

GraphQL document validation enforces rules preventing fragment spreads from forming **invalid cycles**. When writing a custom AST walker for cost or directive collection, maintain a **visited-set/budget** so application code never loops infinitely. The main compiler's fragment check does not automatically protect every custom analyzer.

### 11.3. Conditional fragment skipping is not an access check

An actor lacking permission to read `email` must not gain access **when `withContact` becomes true**. Authorization checks belong in the resolver/policy for the field and resource, never relying on the client "promising" to skip the field.

## 12. GraphQL Syntax Injection When Building Dynamic Query Strings

**GraphQL variables** separate data values from query document structure. If an app stitches GraphQL source from input, input can be interpreted as unintended **fields, arguments, directives, or selections**.

### 12.1. Anti-pattern: interpolating input into GraphQL syntax

~~~javascript
// DO NOT DO THIS: userInput concatenated into GraphQL source.
const queryText =
  'query { article(search: "' + userInput +
  '") { id title } }';
~~~

If `userInput` contains characters meaningful in GraphQL source, the developer becomes dependent on manual escaping and risks altering the parsed document. **The flaw is putting data into syntax**—no exploit payload is needed to identify the broken boundary.

### 12.2. Use a fixed document and variables

~~~javascript
const queryText = `
  query FindArticle($search: String!) {
    article(search: $search) {
      id
      title
    }
  }
`;

const variables = { search: userInput };
~~~

The client cannot swap directive names, inject fields, or alter query structure via `$search`'s value. GraphQL transport and runtime receive **document** and **variables** on separate logical channels.

### 12.3. GraphQL variables are not SQL parameters

When a resolver receives `$search`, the value remains user-controlled. If the resolver writes:

~~~javascript
// DO NOT DO THIS: schema-valid GraphQL value concatenated into SQL source.
const sql = "SELECT id FROM articles WHERE title = '" +
            args.search + "'";
~~~

that is **SQL injection at the downstream interpreter**. Use prepared statements or query builders with parameter binding. GraphQL document validation **never encodes or parameterizes data for SQL**.

### 12.4. Do not build directive names or locations from variables

When clients need to toggle fields, use `@include(if: $show)` or pick a server-approved **persisted operation**. Never assemble source strings from a request-supplied `directiveName` and expect the GraphQL validator to neutralize every semantic risk of arbitrary directives.

## 13. Schema-Level Directives and Executable Directives Have Different Trust Levels

An organization-deployed schema may annotate:

~~~graphql
directive @requiresRole(role: Role!) on FIELD_DEFINITION
directive @cacheScope(scope: CacheScope!) on FIELD_DEFINITION

enum Role {
  VIEWER
  ADMIN
}

enum CacheScope {
  PUBLIC
  PRIVATE
}

type Query {
  publicInfo: String! @cacheScope(scope: PUBLIC)
  myProfile: String! @cacheScope(scope: PRIVATE)
  auditLog: [String!]! @requiresRole(role: ADMIN)
}
~~~

These annotations come from **SDL controlled by developers/configuration**, unlike client-provided executable directives.

### 13.1. Defining a directive does not mean a handler runs

Some GraphQL servers **store directives in schema AST/metadata** without **automatically enforcing authentication, authorization, or caching** simply because `@requiresRole` or `@cacheScope` is named that way. Executing custom directives requires schema transformers, middleware, instrumentation, directive wiring, or resolver code depending on the framework.

Without that wiring, annotations remain **mere labels**, and valid queries access unauthorized data if resolvers lack permission checks.

### 13.2. Never let clients modify trusted SDL

If an application accepts uploaded GraphQL SDL to build dynamic schemas, that input can contain:

- New custom directive definitions;
- Annotations affecting resolvers or policies;
- Extensions to `Query`/`Mutation` or input fields;
- Type metadata used as keys, paths, or execution hooks.

Here **SDL is untrusted data at another trust boundary**. Never merge client SDL into production schemas or treat client-authored annotations as trusted security controls.

### 13.3. Schema policies still need tests

For a field annotated to require ADMIN, tests must verify a **real VIEWER actor cannot retrieve the data**, even with a completely valid query. Inspecting SDL metadata alone is insufficient.

## 14. Custom Directives: Avoid Giving Arguments Excessive Power

A directive might accept:

~~~graphql
directive @format(style: FormatStyle!) on FIELD

enum FormatStyle {
  SHORT
  FULL
}
~~~

`SHORT`/`FULL` is a narrow enum; the server can map them to fixed formatters.

### 14.1. Overly broad `String` arguments create downstream risks

A custom directive like:

~~~graphql
directive @render(templateName: String!) on FIELD
~~~

is syntactically valid. Yet if the handler takes `templateName` from the client and reads arbitrary local files, imports classes/modules, builds dynamic template sources with code execution, fetches URLs, or inserts values into SQL/shell strings, it opens an **injection/resource trust boundary** behind the GraphQL validator.

**Schema type `String!` is not an allowlist for file paths, URLs, class names, or another interpreter's syntax.**

### 14.2. Prefer enums/IDs and map via code

~~~graphql
enum RenderStyle {
  SUMMARY
  DETAIL
}

directive @render(style: RenderStyle!) on FIELD
~~~

The application maps enums to **fixed server-authored functions**. If templates or files truly are user-selectable, use **server-issued IDs** and verify ownership, path confinement, and network policies rather than building arbitrary template/source paths from strings.

### 14.3. Clients must never grant themselves roles or tenants

If a custom executable directive has syntax `@asRole(role: ADMIN)` and the handler treats that argument as identity, the design violates the trust boundary. Roles, tenants, scopes, and permissions must come from **authenticated context + server authorization**, never a self-declared directive value.

## 15. GraphQL.js Example: Parse, Validate, Then Execute

A Node.js example with **GraphQL.js** demonstrating that **directive/document validation** and **authorization** are two separate layers.

### 15.1. Schema with directive metadata

~~~graphql
enum Role {
  VIEWER
  ADMIN
}

directive @requiresRole(role: Role!) on FIELD_DEFINITION

type Query {
  publicInfo: String!
  auditLog: [String!]! @requiresRole(role: ADMIN)
}
~~~

`@requiresRole` is declared for SDL field definitions. **GraphQL.js does not automatically know this name implies a business role check.** In this example, the resolver enforces permissions explicitly.

### 15.2. Illustrative GraphQL.js code

~~~javascript
import {
  buildSchema,
  parse,
  validate,
  specifiedRules,
  execute,
  GraphQLError
} from "graphql";

const schema = buildSchema(`
  enum Role { VIEWER ADMIN }

  directive @requiresRole(role: Role!)
    on FIELD_DEFINITION

  type Query {
    publicInfo: String!
    auditLog: [String!]! @requiresRole(role: ADMIN)
  }
`);

const rootValue = {
  publicInfo: () => "public",
  auditLog: (_args, context) => {
    // Actor must be verified by auth middleware,
    // NEVER taken from GraphQL variables or client-claimed headers.
    if (!context?.actor?.roles?.includes("ADMIN")) {
      throw new GraphQLError("Forbidden", {
        extensions: { code: "FORBIDDEN" }
      });
    }
    return ["audit-event-example"];
  }
};

async function runGraphqlOperation({
  source, variables, operationName, actor
}) {
  if (typeof source !== "string" ||
      Buffer.byteLength(source, "utf8") > 8192) {
    throw new TypeError("Invalid query size");
  }

  if (variables != null &&
      (typeof variables !== "object" ||
       Array.isArray(variables))) {
    throw new TypeError("Variables must be an object");
  }

  // 1. Parse GraphQL grammar.
  const document = parse(source);

  // 2. Validate against schema and specified rules.
  const errors = validate(schema, document, specifiedRules);
  if (errors.length > 0) {
    return { errors };
  }

  // 3. Execution coerces variables and invokes resolvers.
  // Add cost/operation allowlists for public APIs.
  return await execute({
    schema,
    document,
    rootValue,
    contextValue: { actor },
    variableValues: variables ?? {},
    operationName
  });
}
~~~

### 15.3. Guarantees and limitations

- `parse` converts source to an **AST**; this is only syntax checking.
- `validate(schema, document, specifiedRules)` applies GraphQL rules, covering directive locations, arguments, variables, and fragments.
- `execute` **does not replace document validation**. In multi-step pipelines like this example, always validate before `execute`.
- GraphQL execution **coerces runtime variables** against operation types; missing required values or invalid values are never silently treated as valid.
- The `auditLog` resolver checks roles from the **authenticated context**, not from directives or client-supplied arguments.
- Schema `@requiresRole` is an annotation; resolver code performs enforcement here. Production systems should verify that **every sensitive field is protected**, rather than relying on remembering manual checks.
- HTTP middleware needs **byte limits before body parsing, authentication, timeouts, cost limits, error masking, and log redaction**.
- When `parse` throws a syntax error, HTTP adapters must return a safe error without raw stack traces.
- `actor` must come from a **trusted authentication layer**, never user variables.
- `rootValue` suits `buildSchema` demos; real servers may use resolver maps or framework integrations.

### 15.4. Valid query, unauthorized actor

~~~graphql
query {
  publicInfo
  auditLog
}
~~~

This query is **schema-valid**. For a VIEWER actor, the `auditLog` resolver returns a permission error; for an authorized ADMIN, it returns data. **GraphQL document validation does not reject it just because the actor is VIEWER**, since actor authorization lives in the execution/business layer.

### 15.5. Misplaced directive blocked before execution

~~~graphql
query {
  auditLog @requiresRole(role: ADMIN)
}
~~~

Because `@requiresRole` is defined only on `FIELD_DEFINITION`, not `FIELD`, validation reports an error. The query never executes through the illustrative pipeline.

## 16. Application Directive Allowlist After Schema Validation

An API may define multiple schema directives for tooling while **allowing clients to use only a small subset in executable documents**.

Example allowing clients to use only `skip` and `include`:

~~~javascript
import {
  parse, validate, specifiedRules, visit,
  GraphQLError
} from "graphql";

const ALLOWED_EXECUTABLE_DIRECTIVES = new Set([
  "skip",
  "include"
]);

function validateClientDirectivePolicy(schema, source) {
  const document = parse(source);
  const schemaErrors = validate(schema, document, specifiedRules);
  if (schemaErrors.length > 0) {
    return { document, errors: schemaErrors };
  }

  const policyErrors = [];
  visit(document, {
    Directive(node) {
      const name = node.name.value;
      if (!ALLOWED_EXECUTABLE_DIRECTIVES.has(name)) {
        policyErrors.push(
          new GraphQLError(
            "Directive is not enabled for clients",
            { nodes: [node] }
          )
        );
      }
    }
  });

  return { document, errors: policyErrors };
}
~~~

### 16.1. Do not use a custom allowlist instead of GraphQL validation

The function runs **specified rules first**, then applies the feature policy. Checking only names without calling `validate` would still let `@include` appear in the **wrong location** or omit its `if` argument.

### 16.2. Directive set depends on deployment

If an API supports `@defer`, `@stream`, or custom client directives, they must belong to an **approved schema/feature policy**, paired with execution and cost limits. Do not blindly copy `skip`/`include` as an immutable policy for every deployment.

### 16.3. Walk the entire AST

The visitor in this example finds `Directive` nodes on fields, fragment spreads, inline fragments, or operations. When writing a cost analyzer that expands fragment definitions/references, avoid **double-counting or skipping fragment usages**; a naive AST traversal does not compute cost per GraphQL semantics.

## 17. Validation Does Not Enforce Field Access Permissions

Consider the query:

~~~graphql
query Customer($id: ID!, $showEmail: Boolean!) {
  customer(id: $id) {
    id
    email @include(if: $showEmail)
  }
}
~~~

Both the `email` field and `@include` directive may be completely valid. Yet the application may require:

- Users may only read their own email.
- Support staff require an appropriate scope and audit log.
- Tenant A must never read Tenant B's records.
- Email data is governed by retention/masking policies.

### 17.1. Permissions must be verified from a trusted context

~~~text
GraphQL document validation
    |
    v
Resolver for customer(id)
    |
    v
Actor/tenant-constrained data lookup
    |
    v
Field-level email access policy
    |
    v
Return, mask, or deny per schema contract
~~~

When the client sets `showEmail = false`, the email resolver may not run. That **does not prove the actor is authorized**; when the value is `true`, the backend must still verify the actor normally.

### 17.2. Never accept permissions from query directives

A client-sent `@asTenant(id: "tenant-b")` or `@requiresRole(role: ADMIN)` **cannot** serve as an authentication source. If the product supports selecting an active tenant, the server must verify the actor is authorized for that requested tenant.

### 17.3. SDL directives also need enforcement

A developer-declared `@requiresRole(role: ADMIN)` annotation can be handy for wiring. Yet if another resolver or service reads the data without applying that policy, metadata will not save it. **Protect sensitive resources at the data/service layer**, not solely via GraphQL annotations.

## 18. Fragments, Aliases, and Directives: Bounding Query Cost

GraphQL can combine **many selections, aliases, fragments, and nested lists**. `@skip`/`@include` make execution cost depend on runtime variables, and a schema-valid document can still be expensive.

### 18.1. Do not trust variables where the client "promises" to skip a field

~~~graphql
query Report($minimal: Boolean!) {
  report {
    summary
    expensiveAnalytics @skip(if: $minimal)
  }
}
~~~

If a cost checker assumes `minimal = true` yet the client sends `false`, the expensive resolver runs anyway. Use **worst-case estimates** when admitting persisted operations, or calculate cost from **coerced runtime variables**, backed by hard limits.

### 18.2. Aliases can trigger many resolver calls

~~~graphql
query SeveralViews {
  one: report(id: "A") { summary }
  two: report(id: "B") { summary }
  three: report(id: "C") { summary }
}
~~~

Aliases allow calling the same field with varying arguments. A cost analyzer counting **unique field names** will underestimate workload. Measure using **field occurrences, cardinality, and an appropriate resolver cost model**.

### 18.3. Fragments used multiple times

If a fragment contains expensive fields and is spread in multiple spots, **usage count and data context** govern total cost. Never count a fragment definition once and ignore spreads.

### 18.4. Nested lists

A query fetching a list of users, each with orders, each with items can produce massive fan-out. Conditional directives do not cap the records returned by each resolver.

Defenses:

- Bound depth and expanded field selections properly.
- Enforce complexity/cost budgets incorporating list cardinality.
- Enforce pagination, max page sizes, and input-size limits.
- Enforce per-actor/tenant concurrency, rates, and resolver deadlines.
- Use batching/DataLoader for N+1 queries where appropriate; **batching does not replace quotas**.

## 19. Repeatable Directives and Business Semantics

Recall:

~~~graphql
directive @tag(value: String!) repeatable on FIELD_DEFINITION
~~~

The schema allows multiple `@tag` directives on the same field, yet the application must define **tag semantics**.

### 19.1. When tags act as metadata

Labels like `"searchable"` or `"public"` may merely describe schema fields. Yet if downstream code uses tags to generate cache rules, indexing, routing, or authz policies, those values become **configuration inputs** needing control.

### 19.2. When tags drive permissions

A field annotated with both `@tag(value: "private")` and `@tag(value: "public")` creates policy ambiguity. Never fall back accidentally to "last tag wins." Policies must define **conflicts, precedence, actors, and fail-closed behavior**.

### 19.3. Repeatable does not exempt from limits

If a handler performs a network call, transformation, or audit event per directive instance, repeating directives in one spot multiplies cost. **Cap usage counts and values** even when a directive is declared repeatable.

## 20. Custom Directives and Cache Security

Some GraphQL implementations use directives to govern caching in the schema or executable document.

~~~graphql
enum CacheScope {
  PUBLIC
  PRIVATE
}

directive @cacheScope(scope: CacheScope!) on FIELD_DEFINITION
~~~

Even though `scope` is an enum, ask:

- Which fields are genuinely safe to cache publicly?
- Does the response contain private or tenant-specific data?
- Does the cache key include actor, tenant, and scope when needed?
- Can clients lengthen TTLs or switch `PRIVATE` to `PUBLIC`?
- Do gateway and backend share the same schema version and policy?
- When the schema changes, are stale caches invalidated?

### 20.1. Never let clients escalate cache scope

A custom executable directive like `@cache(ttl: 3600, scope: PUBLIC)` **must not let clients set cache policies on sensitive data**. If an API accepts client caching preferences, clamp them within a **server-defined policy**, never turning private data public because of a type-valid argument.

### 20.2. Schema metadata is a distinct configuration source

`@cacheScope(scope: PRIVATE)` in SDL may be read by a gateway. When deploying multiple subgraphs/services, verify **schema versions and metadata merging rules**. If one layer strips annotations or applies different defaults, cache policies fail.

### 20.3. Do not let boolean directives bypass cache keys

When responses vary by `@include(if: $flag)`, request variables affect returned fields. Shared caches must account for **operation, variables, actor, and private data**, not just `/graphql`. Without a safe cache-key policy, **do not use shared caching** for responses carrying private data or permissions.

## 21. Directive Arguments Do Not Replace Downstream Validation

A directive may take `url`, `template`, `pattern`, or `filter` arguments for specific use cases.

| Argument | Example GraphQL type | Downstream check needed |
| --- | --- | --- |
| URL/link | `String` or custom scalar | Scheme, origin, path, and SSRF/browser URL sink policy. |
| Template ID | `ID` or enum | Template allowlist/ownership, no dynamic evaluation. |
| Regex filter | `String` | Pattern ownership, engine, and ReDoS budgets. |
| SQL-like filter | Structured input or `String` | Parameterized query builder, no raw SQL concatenation. |
| File asset ID | `ID` | File/asset ownership, safe path resolution, no traversal. |
| Tenant ID | `ID` | Actor authorized for tenant/resource. |
| Role enum | `Role` | Never treat client-selected roles as auth evidence. |
| Limit/count | `Int` | Business max, overflow, and resource quotas. |

GraphQL type checking catches many formatting errors, yet **does not replace sink-specific policies in downstream interpreters**. Custom scalar validation must also be audited for performance, side effects, and permissions; never treat a custom scalar as an "all-context sanitizer."

## 22. Incremental Delivery: `@defer` and `@stream` by Implementation Capability

Some GraphQL implementations and spec versions support or experiment with **incremental delivery**, commonly tied to `@defer` and `@stream`. **Never assume they exist across all schemas, servers, or clients**, or share identical subscription/multipart transport behavior.

### 22.1. Work-budget risks

If an API allows defer/stream on expensive fields or collections, the cost does not vanish—it **shifts across processing phases or chunks**. A query can produce many patches, hold resources longer, or extend subscription-like server state.

### 22.2. Validation and runtime must work together

- Support only directives enabled by schema and feature policy.
- Validate arguments, locations, and required variables per version rules.
- Bound max pending patches/items, total execution time, and response budgets.
- Enforce authorization **across every field/resolver**, including deferred payloads.
- Verify connection closing, cancellation, and cleanup on client disconnect.
- Never treat deferred response fragments as public or exempt from per-tenant quotas.

### 22.3. Do not disable cost limits for streamed data

A query may deliver data in chunks while total CPU, DB queries, network, and memory remain high. Enforce both **per-phase budgets** and **total operation budgets**.

## 23. Gateways, Federation, and Multiple Schema Layers

In a federated/gateway GraphQL architecture, validation may run at the gateway while resolvers run inside subgraphs/services. Layers can maintain **separate schemas, directive definitions, transforms, and policies**.

### 23.1. Discrepancies to control

- Gateway recognizes a directive while a subgraph lacks a handler.
- A field has `@requiresRole` in the source schema, yet metadata gets dropped during composition/transforms.
- Client sends a directive accepted by the gateway; subgraph/execution interprets it differently.
- Schema versions drift between gateway and backend.
- Cost checker uses an outdated schema after a resolver grew more expensive.
- Cached responses key on a different actor/tenant than current field policies.

**Never assume identically named directives across two systems share identical semantics.** Document versions, directive ownership, and enforcement points.

### 23.2. Gateway validation does not authorize inside subgraphs

The gateway can validate syntax, fields, and coarse policies, yet subgraphs still need **identity provenance and authorization** boundaries. If the gateway forwards identity headers, subgraphs must trust them only over topology-verified connections/mTLS/signed claims, never trusting raw client-sent headers of the same name.

### 23.3. Federation directives differ from client executable directives

Composition directives like `@key` or schema annotations belong to **trusted SDL**, not syntax clients attach arbitrarily to queries to change permissions. Distinguish **schema composition metadata** from **executable request directives** per your implementation.

### 23.4. Never merge SDL from untrusted sources into the gateway

Even an organization-managed subgraph, if compromised, can publish malicious schema/metadata. Sensitive schema changes require governance, review, compatibility checks, and authorized deployment. **Trusted deployment artifacts are not arbitrary user-uploaded data.**

## 24. Persisted Queries: Reducing Surface Without Replacing Directive Validation

A system may use **persisted operations**: clients send an ID/hash referencing a registered document rather than arbitrary GraphQL source.

### 24.1. Benefits of server-approved operations

- Documents are already parsed and **validated against the matching schema version**.
- Directive names, locations, and arguments are pre-reviewed.
- Query depth, field complexity, and sensitive selections are pre-evaluated.
- Clients cannot inject new directives or fields when restricted to calling operation IDs.
- Simplifies per-operation budgets, metrics, and feature policies.

### 24.2. Do not confuse Automatic Persisted Queries (APQ) with a trusted allowlist

Some **automatic persisted queries (APQ)** setups use hashes as cache keys and let clients upload source to register on a cache miss. If anyone can register arbitrary source, APQ **only changes query transport/caching**, creating no security allowlist.

When the goal is allowing only approved operations, registration must require **review and dedicated privileges**, never letting public clients self-register arbitrary operations as trusted.

### 24.3. Variables remain untrusted input

Even when the query source is approved, variables can select:

- Records belonging to another tenant.
- Unreasonably large page sizes.
- Booleans that include expensive fields.
- Input strings entering SQL/filter/template handlers.
- Custom directive arguments supplied via variables.

Every request still needs **runtime variable coercion, domain validation, authorization, cost budgets, and safe downstream APIs**.

### 24.4. Schema changes alter validation outcomes

A persisted query valid on schema v1 may fail on schema v2, or resolver costs may change. Pin/check schema versions, revalidate on deploy, and manage rollouts. Never treat a document hash as permanent proof that behavior stays safe across backend versions.

## 25. Introspection and Schema Exposure Do Not Replace Authorization

GraphQL introspection lets clients explore schema types, fields, and directives where enabled. A system may restrict introspection in production as defense in depth.

### 25.1. Hiding the schema does not protect secret data

If the `auditLog` resolver lacks permission checks, disabling introspection **creates no authorization check**. Callers who learn field names from client code, docs, or elsewhere can still invoke them. **Authorization belongs in handlers/services.**

### 25.2. Directive metadata can reveal system structure

Schema annotations or custom directive definitions can expose policy names, internal features, or schema variants. If sensitive, govern schema exposure carefully; never treat metadata obscurity as sufficient protection for resources.

### 25.3. `@specifiedBy` on a scalar does not auto-fetch URLs

`@specifiedBy(url: "...")` in SDL is documentation metadata for a scalar spec. Having a URL in an annotation **does not mean parsers fetch that URL by default**. If a custom tool does fetch it, that creates a **URL/network trust boundary** requiring HTTPS/origin/network policies and SSRF defenses.

## 26. Error Handling, Logging, and Side Effects

Validation errors and resolver errors have distinct semantics. GraphQL servers return errors in a GraphQL response per framework/protocol conventions rather than always using one fixed HTTP status. **Never rely solely on HTTP status codes to conclude whether a resolver executed.**

### 26.1. GraphQL validation errors must prevent execution

A document with an unknown directive, wrong location, or invalid required argument must **never enter business resolvers** along the defined pipeline. If a rejected request still triggered side effects, the app either invoked resolvers/resources **before validation** or has a bypass path.

### 26.2. Authorization errors must not leak data

When a field is valid yet the actor lacks permission, responses must not contain:

- Data from another record or tenant.
- Raw SQL statements or sensitive query parameters.
- Internal stack traces, file paths, or connection secrets.
- Unneeded role metadata or existence details of forbidden records.

GraphQL error masking must separate **helpful client info** from access-restricted **internal diagnostics**.

### 26.3. Log enough metadata to investigate

~~~json
{
  "requestId": "req-example-007",
  "operationName": "OrderDetails",
  "schemaVersion": "2026-11",
  "decision": "reject",
  "reasonCode": "DIRECTIVE_LOCATION_INVALID",
  "complexityEstimate": 14
}
~~~

This structure is **illustrative**, not a mandatory log schema. Avoid logging full `variables`, authentication headers, or raw queries by default when they hold PII/secrets. With persisted queries, an **approved operation ID** minimizes collected telemetry.

### 26.4. Do not turn the error formatter into another interpreter

Resolver or validation exceptions can hold client-supplied text. When displaying errors on HTML dashboards, use safe DOM/text encoding; when writing structured logs, avoid raw newlines/control characters; never feed error messages into shell commands or SQL strings. These are **post-GraphQL** injection boundaries.

## 27. What Happens When Custom Directive Handlers Have Side Effects?

Some frameworks allow custom directives to transform schemas, wrap resolvers, or add instrumentation. That is **privileged application code**, not a "harmless comment," whenever handlers touch databases, networks, or filesystems.

### 27.1. Classifying directive handlers

| Category | Example | How to protect |
| --- | --- | --- |
| Metadata only | `@tag` on schema fields | Accept only from trusted SDL; validate values/duplicates. |
| Conditional selection | `@skip`/`@include` | Standard validation, runtime coercion, cost policies. |
| Authorization wiring | `@requiresRole` on field definitions | Real enforcement, default deny, trusted actor context. |
| Cache control | `@cacheScope` | Private/public policy, tenant-aware cache keys. |
| Formatting | `@format(style: ENUM)` | Enum allowlist, non-evaluating formatters. |
| Data fetching | Custom directive taking URLs | URL allowlist, SSRF/network policies, quotas. |
| Transformation/code | Template/expression directives | Never eval untrusted source; sandbox/typed APIs if required. |
| Observability | `@trace` | Validate label/length, avoid logging secrets, bound events. |

### 27.2. Never apply wiring from raw request string matches

A handler should execute only when **schema/feature policy permits the directive at that location**, after document validation. Never regex-scan raw query strings for `@trace` and execute side effects prior to parsing or authorization.

### 27.3. Never spawn subscriptions or background jobs solely from an annotation

If a custom directive triggers polling, async tasks, or external fetches, enforce **action authorization, quotas, cancellation, and budgets**. Validating directive names/arguments does not authorize creating jobs.

## 28. Directive Validation Test Matrix

Run these cases against the application's **real schema and server version**, using fixture data in an authorized test environment.

| Test case | Input/scenario | Expected result |
| --- | --- | --- |
| Valid built-in directive | `@include(if: true)` on `FIELD` | Validated; resolver still enforces permissions. |
| Unknown directive | `@unregistered` | Document validation rejects. |
| Wrong casing | `@Include` when only `@include` exists | Rejected because names differ. |
| Wrong location | `@requiresRole` (FIELD_DEFINITION only) used on FIELD | Rejected before execution. |
| Wrong `@skip` location | `@skip` on QUERY | Rejected. |
| Missing required argument | `@include` without `if` | Rejected. |
| Wrong literal type | `@include(if: "true")` | Rejected. |
| Duplicate argument | `@include(if: true, if: false)` | Rejected. |
| Unknown argument | `@include(unknown: true)` | Rejected. |
| Repeated non-repeatable | Two `@include` on same field | Rejected. |
| Valid repeatable | Two `@tag` on `FIELD_DEFINITION` declared repeatable | Syntactically allowed; business policies still checked. |
| Nullable variable | `Boolean` where `Boolean!` needed without valid default | Rejected per variable-position rules. |
| Missing runtime variable | `$flag: Boolean!` without value/default | Runtime coercion rejects; resolver not called. |
| Null runtime variable | `$flag: Boolean!` receives null | Runtime coercion rejects. |
| Wrong runtime variable | `$flag: Boolean!` receives string | Runtime coercion rejects. |
| Fragment spread | `@include` on `FragmentSpread` | Validated when location/type match. |
| Invalid fragment | Cycle, unknown fragment, or invalid type condition | Document validation rejects. |
| Unauthorized field | Valid query requests `auditLog` as VIEWER | Resolver/service denies. |
| Client tries role escalation | Client sends `@requiresRole(role: ADMIN)` on FIELD | Grants no privilege; invalid location blocked. |
| Directive controls expensive field | `@skip` with false variable runs field | Cost budget not bypassed. |
| Many aliases | Same resolver repeated with varying args | Bounded complexity/quotas. |
| Repeatable directive fanout | Many tags/handler instances | Business caps and quotas trigger. |
| Disallowed client custom directive | Schema directive excluded from client feature policy | Rejected by policy. |
| Persisted operation | Client sends only approved ID | Only approved operation runs; variables still checked. |
| Invalid persisted operation | Unregistered ID/hash | Rejected per operation allowlist policy. |
| Gateway/subgraph mismatch | Divergent directive schema versions | Fail closed/rollout guard without dropping authz. |
| Error masking | Invalid directive or unauthorized resolver | No secrets or raw stack traces leaked. |
| Resolver side effects | Query validation fails | Business resolvers never called. |
| Parser limits | Source exceeds bytes/depth/nodes | Early rejection without exhausting CPU/RAM. |
| Incremental delivery | `@defer`/`@stream` on supporting servers | Both total/per-phase budgets and authz enforced. |

### 28.1. Distinguishing negative tests and positive tests

**Negative tests** must prove **zero execution** when documents or variables are invalid. **Positive tests** ensure valid, authorized queries still succeed without false-positive blocks from custom allowlists.

### 28.2. Test actor/tenant separately from directive syntax

A query with `@include(if: true)` can be completely valid yet request another tenant's record. Test both **valid schema + unauthorized actor** and **invalid document + privileged actor**. Both must be rejected at the right layer.

### 28.3. Test runtime variables and cost checkers on the same inputs

When variables affect `@include`/`@skip`, test cost estimation with `true`/`false`, omitted/null errors, and collection limits. If a cost checker reads raw request variables prior to coercion, it can miscalculate or see a different representation than the executor.

## 29. GraphQL.js Test Example with Permissions and Misplaced Directives

Using `runGraphqlOperation` and the schema from Section 15:

~~~javascript
import assert from "node:assert/strict";

async function testDirectiveValidationAndAuth() {
  const viewer = { id: "u-1", roles: ["VIEWER"] };
  const admin = { id: "u-2", roles: ["ADMIN"] };

  // Positive: public field, valid document.
  const publicResult = await runGraphqlOperation({
    source: "query { publicInfo }",
    variables: {},
    actor: viewer
  });
  assert.equal(publicResult.data?.publicInfo, "public");

  // Negative: directive allowed only in SDL field definitions.
  const invalid = await runGraphqlOperation({
    source: "query { auditLog @requiresRole(role: ADMIN) }",
    variables: {},
    actor: admin
  });
  assert.ok(invalid.errors?.length > 0);

  // Negative: schema-valid, yet VIEWER lacks permission.
  const forbidden = await runGraphqlOperation({
    source: "query { auditLog }",
    variables: {},
    actor: viewer
  });
  assert.ok(forbidden.errors?.length > 0);

  // Positive: ADMIN authorized.
  const allowed = await runGraphqlOperation({
    source: "query { auditLog }",
    variables: {},
    actor: admin
  });
  assert.equal(allowed.data?.auditLog?.[0], "audit-event-example");

  // Negative: unknown directive.
  const unknown = await runGraphqlOperation({
    source: "query { publicInfo @neverDefined }",
    variables: {},
    actor: admin
  });
  assert.ok(unknown.errors?.length > 0);
}
~~~

### 29.1. Why unit tests must verify absence of execution

An invalid query might still return a validation error while accidentally invoking a resolver if the integration pipeline is miswired. In production tests, replace data services with **spies/mocks** counting accesses. When validation fails, business resolver counters must be **0**.

### 29.2. Tests missing from this short snippet

- `@include` with missing/null/wrong-type `Boolean!` variable.
- Duplicated/misplaced directives.
- Fragment spreads and inline fragments.
- Query cost, depth, and aliases.
- Tenant A actor attempting to access Tenant B's record.
- Error formatter and log masking.
- Persisted query compatibility after schema changes.
- Gateway/subgraph enforcement in an integration environment.

### 29.3. Test limitations

This test uses GraphQL.js with one demo schema and does not prove all frameworks execute custom directives identically. **Different runtimes and versions need corresponding tests**, especially for custom schema transforms, federation, and incremental delivery.

## 30. Code Review Workflow

A reviewer can walk through:

~~~text
Incoming request: source + variables + operationName
       |
       v
Byte / rate / authentication checks
       |
       v
GraphQL parse + document validation
       |
       v
Custom executable directive feature-policy
       |
       v
Variable coercion + cost/depth/operation policy
       |
       v
Resolver execution using trusted actor context
       |
       v
Field/resource authorization + safe data access
       |
       v
Response/error/cache controls
~~~

**Key review questions:**

1. Is the GraphQL schema server-controlled and versioned?
2. Can clients send arbitrary query documents, or only an operation allowlist?
3. Do **specified document validation rules** parse and run before execution?
4. Are unknown, misplaced, and duplicate directives rejected?
5. Do directive definitions specify valid locations, repeatability, and argument types?
6. Are custom directives allowed in SDL or executable documents?
7. Can clients select runtime classes, templates, URL fetches, or SQL fragments via directive arguments?
8. Do variable usages obey type, nullability, and default rules?
9. Does runtime variable coercion fail closed before resolvers?
10. Does the cost checker include query/fragment directives and aliased fields?
11. Can conditional directives cause the cost model to underestimate worst-case query cost?
12. Is there a feature policy for `@defer`/`@stream` if supported by the runtime?
13. Do authz/cache schema directives have **real enforcing handlers**?
14. Do actor, tenant, and scopes come from trusted auth context rather than directive values?
15. Is field authorization enforced down to subgraph/service layers?
16. Are ownership and tenant checked when `ID` arguments are passed?
17. Are downstream URL, regex, template, SQL, and file-path inputs validated?
18. Are strict pagination, max depth/cost, timeouts, concurrency, and quotas enforced?
19. Do cache keys and policies incorporate operation, variables, actor, and tenant appropriately?
20. Are persisted query IDs genuinely allowlisted rather than auto-registering arbitrary queries?
21. Can low-privilege clients or producers tamper with SDL/schema composition metadata?
22. Do GraphQL errors and telemetry avoid leaking SQL, secrets, raw variables, and stack traces?
23. Are invalid documents proven to make **zero business resolver calls**?
24. Do regression tests run after GraphQL runtime, schema, or gateway upgrades?
25. Does each custom directive definition/handler have an owner and review process?

## 31. Common Misconceptions

**"The directive is in the schema, so it must be safe."** No. That only proves the definition exists; handlers, authorization, and resource policies still need verification.

**"`@requiresRole(role: ADMIN)` in a query grants ADMIN."** No. Clients cannot grant themselves roles; if the directive targets `FIELD_DEFINITION`, using it on a query field is also a **location error**.

**"GraphQL parse succeeding means the document is valid."** False. Parsing checks syntax; validation checks schema, directive locations, argument types, fragments, and variables.

**"Calling `execute()` automatically validates every document."** Do not assume this, especially when calling `execute` directly in GraphQL.js. Always run `validate` beforehand or use an API/server pipeline guaranteeing it.

**"`@include(if: 'true')` is valid because JS coerces truthy strings."** No. GraphQL `Boolean!` requires Boolean values under input coercion rules.

**"A nullable Boolean variable can always pass into `Boolean!`."** No. It must satisfy nullable-to-non-null variable usage rules and default constraints.

**"A non-repeatable directive can repeat and just use the last one."** No. That is a validation error, never silently merged.

**"Fields in fragments are already validated, so cost checkers only need to count each fragment once."** No. Multiple spreads, aliases, and runtime cardinality multiply workload.

**"`@skip(if: true)` removes the need for authorization on that field."** No. When another request queries the field, the service must still check permissions; security never rests on a client's promise.

**"Using GraphQL variables prevents SQL injection."** No. Variables separate data from GraphQL source, yet resolvers can still concatenate values into SQL source.

**"`String!` guarantees a safe URL or file path."** No. It is just a GraphQL type; enforce scheme/origin/path/policies and permissions.

**"Custom `@cacheControl` set to PUBLIC is safe because it's type-checked."** No. Cache policies and data classification must be server-determined.

**"A persisted query hash guarantees security review."** Not if public clients can auto-register arbitrary queries.

**"Disabling introspection protects secret fields."** No. Resolver authorization is what protects resources.

**"Gateway validation means subgraphs need no authz."** No. Subgraphs must enforce permissions or rely on tightly designed, verified trusted policy layers.

**"`@defer`/`@stream` only changes UI UX, not budgets."** No. Incremental delivery can prolong execution and increase patch/worker state overhead.

**"GraphQL errors always return HTTP 400."** Not universally across protocols and servers. Tests must inspect error semantics and side effects, not only HTTP status.

## 32. Pre-Merge Checklist

1. **Source:** Who supplies query documents, variables, `operationName`, and SDL?
2. **Schema:** Is there an approved, versioned schema used for validation?
3. **Parser:** Are malformed syntax and over-quota sizes rejected?
4. **Document validation:** Do GraphQL specified rules run before execution?
5. **Known directives:** Are unknown directive names rejected?
6. **Locations:** Are executable/SDL directives allowed only at declared locations?
7. **Uniqueness:** Are repeated non-repeatable usages rejected?
8. **Arguments:** Are unknown, duplicate, and missing required arguments rejected?
9. **Types:** Are values/variables validated against GraphQL input types and nullability?
10. **Runtime coercion:** Do invalid values never reach resolvers?
11. **Feature policy:** Can clients use only approved custom directives?
12. **Fragments:** Do both validator and cost checker expand spreads and inline fragments?
13. **Aliases:** Do cost/rate limits avoid counting only unique field names?
14. **Conditional directives:** Does the cost model guard worst-case across variables?
15. **Custom handlers:** Do handlers avoid eval/interpolating raw source, dynamic class imports, or arbitrary URL fetches?
16. **Schema directives:** Do auth/cache annotations have real runtime enforcement?
17. **Identity:** Do actor, tenant, and roles come from trusted auth context?
18. **Authorization:** Do resolvers/services check field, record, tenant, and action?
19. **Downstream:** Are SQL parameters and safe HTML/URL/template/regex APIs applied per sink?
20. **Persistence:** Does persisted query registration enforce review/auth if used as an allowlist?
21. **Incremental:** Are `@defer`/`@stream` enabled only when supported and budgeted?
22. **Federation:** Are gateway and subgraphs synchronized on schemas and directive policies?
23. **Cache:** Do shared caches avoid leaking private or tenant-specific data?
24. **Limits:** Are max source bytes, depth, complexity, page sizes, and concurrency enforced?
25. **Errors:** Do validation/execution errors avoid exposing secrets or raw stack traces?
26. **Tests:** Do invalid documents make zero resolver calls and zero side effects?
27. **Versioning:** Do upgrades re-run directive validation and runtime tests?
28. **Ownership:** Do custom directive definitions and handlers have owners and a review process?

## 33. Self-Assessment Questions

**Question 1.** What does directive validation check?

**Answer:** That directives exist in the schema, appear at allowed locations, obey unique/repeatable rules, and have arguments/variables matching type and required constraints. It does not check whether the user may read data or whether handlers have safe side effects.

**Question 2.** Why does `@requiresRole(role: ADMIN)` in a query not grant permissions?

**Answer:** Clients supply only the GraphQL document. Roles and tenants must come from authenticated context and authorization policies. If the directive is declared only on `FIELD_DEFINITION`, using it on an executable `FIELD` is also rejected by the validator.

**Question 3.** Is a query with `@include(if: $flag)` and `$flag: Boolean` always valid?

**Answer:** No. Where `Boolean!` is required, a nullable variable can fail unless it satisfies default/variable-usage rules. Prefer `Boolean!` or an appropriate default.

**Question 4.** Can `@include` appear twice on the same field?

**Answer:** No, per the standard directive's non-repeatable definition. Custom repeatable directives must declare `repeatable` and still be bounded by business policy.

**Question 5.** Why do GraphQL variables not replace SQL parameterization?

**Answer:** Variables separate values from GraphQL source only. If a resolver concatenates values into SQL source, the SQL interpreter can still treat data as syntax. Use prepared queries or parameterized query builders.

**Question 6.** If a client uses `@skip(if: true)` to omit an expensive field, can we skip the cost limit?

**Answer:** No. Another client or request can send `false`; complexity must budget worst-case or coerced runtime variables alongside independent quotas.

**Question 7.** Why does `@cacheScope(scope: PRIVATE)` in a schema not guarantee safe private caching?

**Answer:** The execution/cache layer must actually read that metadata, key and classify data by actor and tenant, and preserve policy across gateways and subgraphs.

**Question 8.** Does a persisted query hash guarantee the query was reviewed?

**Answer:** Only when registration/allowlisting is server-controlled. APQ auto-registering arbitrary queries does not form a security allowlist.

**Question 9.** Can the GraphQL validator verify which tenant an ID belongs to?

**Answer:** No. GraphQL `ID` is an input type; resolvers/services must look up records constrained by actor, tenant, and resource.

**Question 10.** What test proves an invalid directive triggers no side effects?

**Answer:** Send a document with invalid directive name, location, or arguments, verify a validation error returns, and assert via mocks/spies that business resolvers, DB writes, and external services were never called.

## 34. Key Takeaways

**Directive validation is the syntactic and type-system guardrail for `@...` constructs in GraphQL documents**, covering names, locations, repeatability, argument values, and variable usages. It is **part of GraphQL document validation**, not authentication, authorization, query-cost policy, or side-effect control for custom handlers.

**Proper defense flow:** parse GraphQL source → validate against trusted schema and specified rules → apply client directive feature policies → coerce variables and compute cost/limits → execute with trusted actor context → enforce field/resource authorization → use sink-safe downstream APIs. For custom directives, manage schema definitions tightly and ensure handlers enforce what annotations claim; persisted queries, gateways, and federation must uphold the same contracts.

The guiding principle of **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** is **never letting low-trust data dictate interpreter syntax or execution privileges**. GraphQL directives describe queries and schemas, yet **only authorized configuration and verified code at each boundary** determine what is actually permitted to occur.
