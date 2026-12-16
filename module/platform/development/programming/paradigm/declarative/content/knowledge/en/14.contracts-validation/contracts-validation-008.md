# Violation Reports, Data Paths, and Structured Results

## 1. Why Do Error Messages Also Need a Contract?

A declarative program accepts inputs as data, expressions, rules, or desired-state descriptions. The engine parses inputs, checks contracts, infers or plans, and then returns results. When input is invalid, the caller needs to know what is wrong, where it is wrong, and how to fix it.

A message consisting of just a string like `"Invalid input"` is not enough for a UI that needs to highlight invalid fields, an API client that needs to classify errors, or a pipeline that needs to aggregate violation types. If clients must parse English sentences to guess the error, changing wording can break integrations.

A good error contract separates at least four items:

- **Error code or violation code:** a stable identifier for programmatic classification.
- **Path:** the location of the data or expression causing the issue.
- **Message:** an explanation for users in clear language.
- **Additional details:** parameters, severity, detection source, documentation, or fix hints.

Success results also need a clear structure. Callers must be able to distinguish valid results, results rejected due to violations, incomplete results due to operational failures, and partial results if business rules permit them.

In declarative programming, this is part of program semantics: the engine does not only emit data, it also explains why a specification was accepted, rejected, or could not yet be executed.

## 2. Distinguishing Stages Where Errors Can Occur

Not every error is a validation error. A pipeline often has multiple stages:

~~~text
Input string / request
        |
        v
Parse and decode
        |
        v
Schema and type checking
        |
        v
Semantic and business-rule checking
        |
        v
Permission and policy checking
        |
        v
Planning / execution
        |
        v
Post-execution result and state checking
~~~

For example, with a request to create a service:

- JSON with unclosed braces is a parse error.
- A `replicas` field with a string instead of an integer is a type or schema error.
- `replicas` equal to 0 may be a value-domain or business-rule error.
- The caller lacking permission to create services is an authorization error.
- The system running out of quota when provisioning resources is an execution error or operational condition.
- The resource being created but failing readiness is an unachieved target state, possibly requiring retry or reporting as blocked.

Proper classification helps choose how to handle the error. Syntax errors usually require fixing the request; permission errors require granting permissions; transient errors can be retried; unready states require progress tracking.

## 3. Validation, Policy, Authorization, and Execution Errors

| Category | Question | Example | Common Handling |
| --- | --- | --- | --- |
| Parse error | Can the input be read into a structure? | Malformed JSON, DSL missing a brace | Fix syntax |
| Schema/type violation | Do structure and types match the contract? | Missing required field, wrong type | Fix data |
| Semantic violation | Do values make sense in the domain? | End date before start date | Fix value combination |
| Business rule violation | Does the request satisfy business rules? | Order exceeds limit | Adjust request or request exception |
| Policy violation | Does the request comply with policies? | Unapproved image | Choose allowed config or request approval |
| Authorization failure | Does the subject have permission to act? | User not allowed to edit resource | Grant appropriate permission |
| Conflict | Has state changed making the operation inapplicable? | Stale version overwriting newer version | Reload and resolve conflict |
| Execution/operational error | Can the system execute it? | Timeout, quota exhausted, provider unavailable | Retry, fix dependency, or intervene |
| Postcondition failure | Does the result meet post-execution conditions? | Workload not Ready | Monitor, retry, or roll back per policy |

An error can involve multiple layers. For example, a value may be valid per schema yet violate policy; or a valid request may be rejected due to permissions. The API should report the exact layer that detected the issue instead of lumping everything into `"invalid request"`.

## 4. What Does a Structured Violation Contain?

A violation object can be modeled as follows:

~~~json
{
  "code": "ORDER_TOTAL_EXCEEDS_LIMIT",
  "message": "Total order value exceeds the permitted limit.",
  "path": "/items/2/quantity",
  "severity": "error",
  "source": "business-rule",
  "details": {
    "limit": 10,
    "actual": 14
  }
}
~~~

This is an illustrative structure, not a mandatory standard. Each field has a distinct role:

| Field | Purpose |
| --- | --- |
| code | Stable code for clients and logs to classify |
| message | Human-readable explanation |
| path | Location in the payload or checked structure |
| severity | Level such as `error`, `warning`, or `info` |
| source | Detecting layer or component |
| details | Structured parameters for display or hints |
| documentation | Link or documentation code explaining the rule |
| traceId | Correlation ID for incident tracing if available |

Not every API needs all fields. A small, consistent contract is usually more useful than an object with too many fields lacking clear semantics.

### Error Codes Must Be More Stable Than Messages

Clients should rely on `code` to decide behavior. `message` may be edited, translated into other languages, or personalized by context. If clients compare `message` strings to branch logic, editing wording can become a breaking change.

Do not use list index numbers as error codes. For example, violation `0` is not a stable identifier because error ordering can change when validators are added or processing order changes.

## 5. Data Paths Indicate Where the Error Is Located

A path describes a location in a data structure. With a nested request:

~~~json
{
  "customer": {
    "email": "not-an-email"
  },
  "items": [
    { "sku": "A-10", "quantity": 2 },
    { "sku": "B-20", "quantity": 1 },
    { "sku": "C-30", "quantity": -4 }
  ]
}
~~~

The path to the negative quantity in the third element can be expressed as:

~~~text
/items/2/quantity
~~~

The path to email is:

~~~text
/customer/email
~~~

Paths help forms know which input to highlight, API clients know which field to fix, and logs know which part of the payload had the violation.

### Paths Must Have Published Semantics

A string like `customer.email` could be:

- A property path per a library's convention.
- A DTO field name.
- A query expression.
- A key string containing a literal dot in its name.

Without specifying syntax, clients can misinterpret it. The contract should document whether paths use JSON Pointer, JSONPath, a framework's property path, or a custom format.

## 6. JSON Pointer: Exact Path to One Location

JSON Pointer is defined in RFC 6901. It uses slashes to separate tokens from the root of a JSON document. Example:

~~~text
/customer/email
/items/2/quantity
~~~

An empty pointer represents the entire document. A token containing special characters must be escaped:

- Tilde `~` is written as `~0`.
- Forward slash `/` is written as `~1`.

Example of an object with a key named `a/b`:

~~~json
{
  "a/b": {
    "value": 5
  }
}
~~~

The JSON Pointer to `value` is:

~~~text
/a~1b/value
~~~

If the key name is `a~b`, the corresponding token must be `a~0b`. Escaping order matters: when encoding, replace `~` first and then replace `/`.

JSON Pointer fits when a violation needs to point to one exact location in a JSON document. It is not a general query language and does not express sets of multiple nodes with wildcards.

### Arrays Use Zero-Based Indices

In JSON Pointer, numeric tokens access array elements by 0-based index. Thus `/items/2/quantity` is the `quantity` of the third element.

Indices can become awkward if the client sorted or transformed the array before sending the request. Violations always refer to the payload the server actually received, not necessarily the UI order before client-side data transformation.

## 7. JSONPath Is a Query, Not Always a Single Location

JSONPath is a query language for selecting nodes in JSON. An expression such as:

~~~text
$.items[*].quantity
~~~

can select `quantity` across multiple elements. In contrast, JSON Pointer identifies one specific location.

Comparison:

| Feature | JSON Pointer | JSONPath |
| --- | --- | --- |
| Goal | Identify one location in a document | Query/select nodes |
| Example syntax | `/items/2/quantity` | `$.items[2].quantity` |
| Wildcards/filters | No | Yes |
| Result | One location or nonexistent | May be multiple nodes |
| Use in violations | Very suitable for one error at one field | Useful for rules or querying sets |

Do not name a field `jsonPointer` if its actual value is a JSONPath. Field names must match semantics so clients do not use the wrong parser.

## 8. Property Paths in Java and Bean Validation

In Java, Bean Validation can return `ConstraintViolation` objects with property path, message template, invalid value, and constraint descriptor.

Example:

~~~java
public class OrderRequest {
    @NotBlank
    private String customerId;

    @Valid
    private List<OrderItem> items;
}

public class OrderItem {
    @NotBlank
    private String sku;

    @Positive
    private int quantity;
}
~~~

If the third element has a negative `quantity`, the property path may contain the property name `items`, element index or key info, and property `quantity`. Exact representation depends on the provider and node types in the path.

An API adapter can convert property paths to the path format published to clients. Clarify conversion rules:

- Do Java property names match JSON names after Jackson naming strategies?
- Are collection indices converted to numeric JSON Pointer tokens?
- How are nested objects and map keys represented?
- Do DTO aliases or field names differ from domain property names?

Do not concatenate property paths arbitrarily and claim it is a JSON Pointer. If the API accepts JSON, convert according to serialization metadata or keep both internal source paths and normalized public paths.

## 9. Paths in DSLs and Parser Error Messages

With a DSL, errors do not live only at JSON fields. They can lie at a token in source text:

~~~text
service checkout {
    replicas = 3
    image = "example/checkout:v4"
    memory = "many"
}
~~~

If `memory` requires a value with units like `512Mi`, the parser or semantic checker should return:

- Source file or document.
- Start line and column.
- End line and column.
- Token name or AST node.
- Stable error code.
- Message and fix hint if available.

Example:

~~~json
{
  "code": "INVALID_MEMORY_QUANTITY",
  "message": "Memory value must be a valid resource quantity.",
  "location": {
    "file": "service.dsl",
    "start": { "line": 4, "column": 14 },
    "end": { "line": 4, "column": 20 }
  }
}
~~~

Source spans differ from data paths. Data paths point to a node in parsed data; source spans point to character positions in a file. A DSL can return both if semantic errors need to link back to original source text.

## 10. Schema Paths and Data Paths Are Two Different Things

JSON Schema validation often has two useful locations:

- **Instance location:** where in the actual data the violation occurred.
- **Schema location:** where in the schema the violated rule was declared.

For example, the schema requires `quantity` to be a positive integer. The payload has `quantity` equal to `-4` at `/items/2/quantity`.

Instance location helps the UI highlight the field. Schema location helps developers identify the validator or schema definition producing the message.

Do not use schema paths as form field paths. The two paths answer two different questions.

A `required` error also needs a clear convention: the missing field does not exist to point to directly. You can point to the parent object and put the missing property name in `details`, or form a path under a documented API convention. With JSON Pointer, pointing to the parent object containing the missing field is an easy-to-understand choice.

## 11. Modeling Multiple Violations in One Result

A request can contain multiple independent errors. Example:

~~~json
{
  "customer": {
    "email": "abc"
  },
  "items": [
    { "sku": "", "quantity": 0 },
    { "sku": "B-20", "quantity": -2 }
  ]
}
~~~

The result can include multiple violations:

~~~json
{
  "code": "VALIDATION_FAILED",
  "message": "The request contains invalid data.",
  "violations": [
    {
      "code": "EMAIL_FORMAT",
      "path": "/customer/email",
      "message": "Email format is invalid."
    },
    {
      "code": "SKU_REQUIRED",
      "path": "/items/0/sku",
      "message": "Product SKU is required."
    },
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/0/quantity",
      "message": "Quantity must be greater than 0."
    },
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/1/quantity",
      "message": "Quantity must be greater than 0."
    }
  ]
}
~~~

A list of violations lets clients display all fixable errors in one round trip. If the API returns only the first error, users may have to resubmit repeatedly.

### Fail-Fast or Collect-All?

You should not always run every validator:

- Fail-fast fits when a parse error prevents constructing a structure for further checks.
- Collect-all fits independent field errors such as email, quantity, and required names.
- Stopping per group may fit when a root error makes subsequent secondary errors meaningless.
- Expensive rules or rules depending on external systems can run in a separate stage.

For example, if JSON syntax is malformed, fields cannot be reliably checked. However, if JSON parses cleanly and three independent fields are invalid, the engine can return all three errors.

## 12. Avoiding Cascading Errors and Duplicates

A single value can violate multiple rules. For instance, `quantity` as an empty string might trigger required, type, and positive errors. Three errors can confuse users if all stem from the same root issue.

Several principles:

- Define the ordering of validation layers.
- Do not run dependent validators when type or structural preconditions are not met.
- Deduplicate equivalent errors if they provide no new information.
- Keep multiple errors when they genuinely indicate different corrective actions.
- Set a cap on the number of returned errors to avoid oversized payloads.
- Indicate clearly if results were truncated and unlisted violations remain.

Violation ordering should be deterministic, e.g., by input data order and then rule order. Stable ordering prevents tests, logs, and UIs from flickering when identical errors are detected across runs.

## 13. Severity and Processing Status

Some systems need to distinguish error, warning, and info:

| Severity | Meaning | Example |
| --- | --- | --- |
| error | Request cannot be accepted or executed | Missing required ID |
| warning | Can proceed, but operators should review | Configuration nearing end-of-support |
| info | Information about choices or normalization | Default value applied |

Severity does not replace the overall outcome. A response with warnings can still succeed; a response with errors is usually rejected at the validation stage. Aggregation rules must be published.

Do not use severity to encode error categories. For instance, `code: "POLICY_DENIED"` still needs to be kept distinct even when severity is `error`.

## 14. Distinguishing Success and Failure Outcomes with Types

An API or library can use a result envelope with a discriminator:

~~~json
{
  "status": "success",
  "data": {
    "orderId": "O-1007",
    "total": 125000
  },
  "warnings": []
}
~~~

When failing due to validation:

~~~json
{
  "status": "failure",
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "The request is invalid.",
    "violations": [
      {
        "code": "QUANTITY_POSITIVE",
        "path": "/items/0/quantity",
        "message": "Quantity must be greater than 0."
      }
    ]
  }
}
~~~

This is an application-level contract style. In TypeScript it can be expressed with a discriminated union:

~~~typescript
type Violation = {
  code: string;
  path?: string;
  message: string;
  severity?: "error" | "warning" | "info";
};

type Result<T> =
  | {
      status: "success";
      data: T;
      warnings: Violation[];
    }
  | {
      status: "failure";
      error: {
        code: string;
        message: string;
        violations?: Violation[];
      };
    };
~~~

Clients inspect `status` before accessing `data` or `error`. Types let the compiler catch missing branches, instead of assuming a field is always present.

## 15. Partial Success Must Have Its Own Contract

A batch may process some elements while rejecting others. Do not force this outcome into full `success` or full `failure` if business requirements permit partial processing.

Example:

~~~json
{
  "status": "partial",
  "accepted": [
    { "inputIndex": 0, "resourceId": "R-101" },
    { "inputIndex": 2, "resourceId": "R-103" }
  ],
  "rejected": [
    {
      "inputIndex": 1,
      "code": "DUPLICATE_NAME",
      "path": "/items/1/name",
      "message": "Name is already in use."
    }
  ]
}
~~~

Partial success must clarify:

- Which parts were committed.
- Which parts were rejected.
- Whether the entire batch is rolled back or not.
- Whether failed items can be retried individually.
- Whether `inputIndex` accurately references the original payload.
- Whether there is an operation ID to track asynchronous processing.

If the system requires full-batch atomicity, do not return partial success when only a subset was written. Instead, errors must reflect that the transaction rolled back, or an indeterminate status if it cannot be verified.

## 16. HTTP APIs and Problem Details

For HTTP APIs, RFC 9457 defines Problem Details to represent HTTP errors using a JSON structure with members like `type`, `title`, `status`, `detail`, and `instance`. APIs can extend it with specialized fields such as `violations`.

Example:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields do not satisfy the request contract.",
  "instance": "/orders",
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/0/quantity",
      "message": "Quantity must be greater than 0."
    }
  ]
}
~~~

This is an example of extending Problem Details. Clients must understand extension fields per API documentation; do not assume every server uses the exact same `violations` structure.

Some common HTTP status codes:

| HTTP status | Common Use Case |
| ---: | --- |
| 400 | Request cannot be parsed or is syntactically malformed |
| 401 | Unauthenticated or invalid credentials |
| 403 | Authenticated but unauthorized |
| 404 | Resource does not exist or is hidden |
| 409 | Conflict with current state |
| 422 | Syntactically valid content that cannot be processed per semantics/contract |
| 429 | Rate limit exceeded |
| 500 | Unexpected internal error |
| 503 | Service temporarily unavailable |

Choosing 400 vs. 422 depends on the API contract and request classification. Consistency, documentation, and not using HTTP status codes as a substitute for detailed error codes in the body are what matter.

## 17. Business Error Codes and Technical Information

A response meant for clients should carry a stable business error code, e.g.:

~~~json
{
  "code": "ACCOUNT_CREDIT_LIMIT_EXCEEDED",
  "message": "Transaction exceeds the current credit limit.",
  "path": "/payment/amount",
  "details": {
    "currency": "VND",
    "limit": 5000000
  }
}
~~~

Technical details such as stack traces, internal table names, SQL statements, filesystem paths, or credentials should not be sent directly to clients. They can be recorded in internal logs linked by a trace ID.

Do not let clients depend on library exception codes or internal class names. An adapter at the application boundary should translate technical errors into the public error contract.

## 18. SQL Violations and Database Constraints

Databases can reject writes due to `NOT NULL`, `UNIQUE`, `CHECK`, or `FOREIGN KEY`. This is an important layer of protection, yet database error messages are rarely a suitable API contract.

Example:

~~~sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT uq_order_item UNIQUE (order_id, sku)
);
~~~

If `quantity` is 0, the database rejects the operation due to the `CHECK` constraint. If the `(order_id, sku)` pair duplicates, the `UNIQUE` constraint triggers.

Applications should map errors based on SQLSTATE codes or structured constraint identifiers provided by the driver, rather than parsing free-form error message strings. Constraint names can serve as part of an internal contract between the database schema and the adapter.

Example mapping:

| Database constraint | Application error code |
| --- | --- |
| `CHECK` quantity positive | `QUANTITY_POSITIVE` |
| `UNIQUE` order and sku | `DUPLICATE_ORDER_ITEM` |
| `FOREIGN KEY` customer | `CUSTOMER_REFERENCE_NOT_FOUND` |
| `NOT NULL` customer_id | `CUSTOMER_REQUIRED` |

Database errors can occur after application validation already ran because data changed concurrently or another writer intervened. Never remove database constraints just because the application layer validates beforehand.

### SQL Paths Do Not Automatically Match JSON Pointers

The database may report a column or constraint name, such as `order_items.quantity`. The API needs to know which record and which request element corresponds to the rejected row. If a batch creates multiple rows, the adapter must maintain a mapping from input index or client reference to inserted row.

Do not assume the database always returns the exact request position. Across batch inserts, transactions, and different drivers, error info may identify only the constraint or statement. If it cannot be mapped reliably, return the error at the resource/batch level rather than fabricating a JSON path.

## 19. Validation in Java: Preserving Paths and Constraint Metadata

Example validating a DTO with Bean Validation:

~~~java
Set<ConstraintViolation<OrderRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    List<ApiViolation> errors = violations.stream()
        .map(v -> new ApiViolation(
            mapCode(v.getConstraintDescriptor()),
            convertPropertyPath(v.getPropertyPath()),
            v.getMessage()
        ))
        .toList();

    return Result.failure("VALIDATION_FAILED", errors);
}
~~~

This is pseudocode close to modern Java; `ApiViolation`, `mapCode`, and `convertPropertyPath` are application-defined adapter parts.

An adapter should:

- Map annotations or validators to public codes.
- Convert property paths according to serialization rules.
- Avoid depending on default provider messages for branching.
- Omit sensitive invalid values from responses.
- Sort errors deterministically before returning.
- Retain constraint descriptor details in logs if needed for investigation.

If a validator uses a parameterized message template, safe parameters can be returned in `details` instead of returning only the formatted sentence. For instance, `MIN` has minimum value `1`; clients can use `min` to display an appropriate message.

## 20. Composing Validation in Java Streams

Java Streams are frequently used to transform and aggregate data. When validating a collection, you can build a list of violations instead of throwing an exception on the first error:

~~~java
List<Violation> violations =
    items.stream()
        .flatMap(item -> validateItem(item).stream())
        .toList();

if (!violations.isEmpty()) {
    return Result.failure("VALIDATION_FAILED", violations);
}
~~~

`validateItem` returns a list of violations for a single element. `flatMap` combines those lists into a flat error stream.

If element positions must be attached, pass the index or a stable item ID into the context during traversal. An `IntStream` can generate indices, while keeping alignment with the original input list after filtering or sorting.

Do not use parallel streams with validators that side-effect into a shared `ArrayList`. If parallel processing is needed, use safe collectors or collect independent results and merge them. Pure validation that mutates no external state is easier to test and parallelize.

## 21. Violations from Logic Rules and Constraint Solvers

In a rule engine, a fact may fail to derive because data is missing, rules negate it, or contradictions exist. "No conclusion" does not necessarily mean "violation".

Examples:

- Address fact not found: data unknown or not yet synchronized.
- Rule requires an address: this is a violation if the contract considers the address mandatory.
- Two conflicting facts about status: this may be a consistency violation.

In a constraint solver, an infeasible model can be explained by a set of conflicting constraints (*unsatisfiable core*) if the solver supports it. A core is a subset of constraints sufficient to cause unsatisfiability, not necessarily the smallest possible subset.

The application can map each constraint back to a data field, rule name, or specification source to generate violations with paths. If the solver only returns `"unsat"` without explanation, do not fabricate a concrete field path. Return a model-level error and include the constraint ID or related documentation if available.

## 22. Violations in Desired State and Controllers

A desired-state controller must distinguish invalid configuration from states that have not yet converged:

- Spec violates schema: reject or mark `InvalidSpec`.
- Spec valid but prohibited by policy: `PolicyDenied`.
- Insufficient quota or missing dependency: `Blocked` or `Reconciling` with a clear reason.
- Provider timeout: transient error, retryable.
- Resource starting up: `Reconciling`, not a validation failure.
- Ready condition met: success state per criteria.

Example status:

~~~yaml
status:
  observedGeneration: 12
  conditions:
    - type: Ready
      status: "False"
      reason: InsufficientQuota
      message: "Insufficient quota to create additional replicas."
~~~

Condition status and violation responses are not identical. Violations usually describe why a request was rejected; conditions describe the current state and why the target has not been reached. Both should use stable reasons/codes paired with clear messages.

## 23. Paths, Error Codes, and Messages Must Be Separated

An error should have three layers:

1. **Identity:** stable `code` or `type`.
2. **Location:** `path`, source span, or resource reference.
3. **Presentation:** `message` displayed to the user.

Example:

~~~json
{
  "code": "DATE_RANGE_INVALID",
  "path": "/period/endDate",
  "message": "End date must be after start date.",
  "details": {
    "relatedPath": "/period/startDate"
  }
}
~~~

A violation can involve multiple fields. `relatedPath` indicates the related field so the UI can highlight both or place the message at the group level.

Do not embed paths inside messages and force clients to parse them out. Nor should you derive codes from messages, since wording can change.

## 24. Multiple Paths and Object-Level Errors

Some rules do not belong to a single field alone. For instance, start date must be before end date. The error can be placed at the object level:

~~~json
{
  "code": "DATE_RANGE_INVALID",
  "path": "/period",
  "message": "Time period is invalid.",
  "details": {
    "relatedPaths": [
      "/period/startDate",
      "/period/endDate"
    ]
  }
}
~~~

Aggregate rules such as "at least one of email or phone number must be provided" should likewise indicate the object or field group along with related paths.

If a violation does not bind to a specific field, `path` may be root or omitted per the contract. Clearly distinguish "error on the whole request" from "server does not know the path".

## 25. User-Facing Messages and Machine-Readable Data

Messages should be concise, specific, and state how to fix the issue when possible. `code` and `details` are for programs; `message` is for human readers.

Poor example:

~~~json
{
  "message": "Error 1042"
}
~~~

Better example:

~~~json
{
  "code": "QUANTITY_POSITIVE",
  "message": "Quantity must be greater than 0.",
  "path": "/items/0/quantity",
  "details": {
    "minimumExclusive": 0
  }
}
~~~

Do not include in messages:

- Stack traces or internal class names.
- SQL statements or sensitive table names.
- Credentials, tokens, or secret data.
- Entire user-submitted payloads.
- Information confirming whether a private account or resource exists when that could create an enumeration risk.

Detailed diagnostic info for developers should be logged internally under proper controls and linked via trace ID.

## 26. Localization and Message Templates

If an API serves multiple languages, `code` should remain stable while `message` can be translated. You can return a default message alongside a message key:

~~~json
{
  "code": "MIN_VALUE",
  "messageKey": "validation.min",
  "message": "Value must be greater than or equal to the minimum.",
  "details": {
    "minimum": 1
  }
}
~~~

Clients can use `messageKey` and `details` to render messages per locale. If the server already returns translated messages, clients can display them directly. The contract must establish who is responsible for localization to avoid double translation or missing translation.

Do not insert user input into message templates via unescaped string concatenation. Use formatters supporting parameters and locale rules.

## 27. Versioning the Error Contract

Clients often depend on violation codes and shapes. Therefore, contract changes need a versioning policy:

- Adding a new code is usually an additive change if clients handle unknown codes safely.
- Renaming or changing the meaning of an existing code can break clients.
- Switching path format from property paths to JSON Pointer is a high-impact breaking change.
- Changing index base or missing-field representation can cause UIs to highlight wrong fields.
- Removing a required field or changing `details` types can be a breaking change.
- Changing message text is usually lower risk if clients do not parse messages.

Clients should include a fallback branch for unknown codes: display a generic message, log the code, and avoid crashing. Do not assume the code list is closed if the server can introduce new rules.

## 28. Security When Returning Violations

Error messages can leak data or internal structure if left uncontrolled:

- Do not return `invalidValue` by default; return it only when safe and genuinely needed by the UI.
- Mask emails, phone numbers, or sensitive identifiers if necessary.
- Do not reveal whether a resource exists in endpoints requiring anti-enumeration protection.
- Do not return stack traces, SQL, filesystem paths, or secrets.
- Limit violation count and `details` payload size.
- Do not allow user-supplied text in messages to be rendered as unsafe HTML.
- Sanitize control characters in logs to prevent log injection.
- Enforce access control on endpoints querying detailed errors.

Paths are usually less sensitive than values, yet field names or schema structure can still expose internal information. Publish only paths belonging to the public API.

## 29. Testing the Violation Contract

A test checking only HTTP status is insufficient. Test structure and semantics:

1. Is `code` stable and matching the error category?
2. Does `path` point to the right field in the submitted payload?
3. Does `path` follow the published standard?
4. Do array indices match the original payload?
5. How are missing fields represented per convention?
6. Are multiple independent errors returned completely?
7. Are cascading errors restrained?
8. Can `message` change without breaking clients?
9. Do `details` have stable field names and types?
10. Does the response strip sensitive data?
11. Does a partial result clearly indicate committed items?
12. Are unknown error codes handled safely by clients?

### Property-Based Testing for Paths

You can generate nested JSON objects with keys containing dots, slashes, tildes, Unicode, and arrays. For each selected node:

- Generate the JSON Pointer.
- Resolve the pointer against the original document.
- Verify the returned node matches the selected node.
- Verify token escaping round-trip.

This catches dot-concatenation path bugs, incorrect `~0`/`~1` handling, and array index mistakes.

### Contract Tests Between Server and Client

Save sample responses for common codes and verify the client:

- Parses the discriminator properly.
- Displays the message.
- Highlights fields by path.
- Displays object-level errors.
- Ignores unknown extension fields.
- Does not crash on new codes.

## 30. End-to-End Example: Order-Creation API

Suppose an endpoint receives:

~~~http
POST /orders
Content-Type: application/json
~~~

Payload:

~~~json
{
  "customerId": "C-10",
  "items": [
    { "sku": "A-10", "quantity": 2 },
    { "sku": "B-20", "quantity": -1 }
  ]
}
~~~

Workflow:

1. Parser reads JSON; if malformed syntax, return a parse error.
2. Schema validator checks that `customerId` and `items` have correct types.
3. Domain validator checks positive quantities and valid SKUs.
4. Authorization checks whether the caller has permission to place orders for `customerId`.
5. Business service checks credit limit and customer status.
6. Transaction writes the order along with its line items.
7. Postcondition or event confirms the order was created.

If `quantity` is negative, do not open a transaction to write the order before catching the error. Validation response:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "code": "QUANTITY_POSITIVE",
      "path": "/items/1/quantity",
      "message": "Quantity must be greater than 0.",
      "severity": "error"
    }
  ]
}
~~~

If `customerId` passes schema yet the caller lacks permission, return an authorization error per API policy. Do not attach that error to `/customerId` as if the data were malformed; the issue lies in caller permissions.

If the database loses connection after the request passed validation, return an operational error with a trace ID and appropriate retry policy. Do not return `VALIDATION_FAILED` because the user cannot edit the payload to fix a connection failure.

## 31. Checklist for Designing Result Contracts

Before publishing an API or DSL, determine:

- What `data`, metadata, and warnings does a success result include?
- Does a failure have a discriminator and an overall error code?
- Do violations include `code`, `path`, `message`, `severity`, and `details`?
- Which path standard is used and what are the escaping rules?
- Where do missing-field errors point?
- How are object-level and multi-field errors represented?
- Are multiple violations returned, or is fail-fast used?
- Are violation ordering and error count limits stable?
- How are business, permission, conflict, and operational errors distinguished?
- Is partial success allowed, and what are the transaction semantics?
- How do clients handle unknown codes?
- Is message localization performed on the server or client?
- Could `details` leak sensitive data?
- Does the contract have tests for paths, codes, and response versions?

## Conclusion

Violation reporting is part of the contract between a declarative specification, the engine, and the caller. A violation with a stable code, accurate path, clear message, and structured details helps UIs highlight fields, API clients handle errors automatically, and operations teams classify failures.

Paths must have published syntax: JSON Pointer fits pinpointing a single location; JSONPath queries potentially multiple nodes; Java property paths and DSL source spans must be converted or kept distinct according to their semantics. Results must also distinguish success, validation failure, authorization, conflict, operational errors, and partial success.

When codes are separated from messages, instance paths from schema locations, and validation errors from execution errors—while testing response versioning and security—the error contract becomes reliable, machine-processable data rather than unpredictable prose.
