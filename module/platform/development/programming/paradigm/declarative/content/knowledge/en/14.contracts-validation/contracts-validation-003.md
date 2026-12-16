# Declaring Validity Conditions on a Property or an Entire Object

A data contract does not merely describe which fields data contains. It must also define which values are accepted and which relationships among fields must always hold. Some conditions involve only a single property, such as a name not being empty or a quantity being greater than 0. Other conditions can only be evaluated when looking at the entire object, such as an end date not preceding a start date, or requiring a card token when card payment is selected.

In declarative programming, we describe these conditions as rules or predicates. The validator receives the data, evaluates the rules, and returns either a valid result or a list of violations. The contract author focuses on what must be true; the validator decides how to traverse the data and evaluate each condition.

This article distinguishes property-level validation from object-level validation, presents how to express them with JSON Schema, SQL, and Java Bean Validation, and then covers cross-field constraints, nested structures, error messages, and testing. The focus is on determining the right scope for each condition so that the contract is both clear and consistently enforceable.

## 1. Validity Conditions Are Part of the Contract

Suppose an API receives order information:

~~~json
{
  "customerId": "C-1024",
  "quantity": 3,
  "unitPrice": 125000,
  "currency": "VND"
}
~~~

A parser only verifies that the JSON is syntactically valid. A basic schema can verify that `customerId` is a string, `quantity` is an integer, `unitPrice` is a number, and `currency` is a string. However, the business contract requires more:

- `customerId` must not be empty.
- `quantity` must be greater than 0.
- `unitPrice` must not be negative.
- `currency` accepts only supported codes.
- The total amount must be calculated from `quantity` and `unitPrice` according to currency rules.
- The order must have a valid customer in the system.

The first conditions can be checked directly on each individual field. The later conditions require combining multiple values or looking up external data.

### 1.1. Validation Differs from Parsing

- **Parsing:** converting text into a data structure.
- **Validation:** evaluating whether the structure and values satisfy the contract.
- **Normalization:** converting data into a canonical form, such as normalizing currency codes or trimming leading/trailing whitespace.
- **Business processing:** executing business logic after the data is accepted.

A JSON string that parses successfully does not mean the request is valid. Similarly, data passing validation does not automatically mean the operation is permitted; access control and business state still need to be checked at the appropriate layer.

### 1.2. Validation as a Set of Predicates

Let the input data be x, and let the contract have conditions P1, P2, ..., Pn. Data is valid when all required conditions are true:

~~~text
Valid(x) = P1(x) AND P2(x) AND ... AND Pn(x)
~~~

A field-level condition may take just one value, e.g., `quantity` is an integer and greater than 0. An object-level condition takes the entire structure, e.g., `quantity` is greater than 0 and `unitPrice` is non-negative. If a rule depends on two or more fields, we cannot evaluate it fully by looking at each value independently.

## 2. Two Scopes: Property and Entire Object

### 2.1. Property-Level Validation

A property-level (or field-level) constraint depends only on the value of a single field along with that field's metadata.

Examples:

| Field | Condition |
|---|---|
| username | Non-empty string, length 3–40 |
| age | Integer from 0 to 130 |
| email | String in an accepted email shape |
| status | One of draft, active, disabled |
| retryCount | Non-negative integer |
| tags | List with at most 20 elements |

These rules are usually easy to reuse because they do not need to know about other fields in the object.

### 2.2. Object-Level Validation

An object-level (or class-level) constraint evaluates a structure containing multiple properties. It typically expresses:

- Relationships between fields.
- Conditions dependent on a choice.
- Mutual exclusion or combination across groups of fields.
- An invariant that must hold for the entire object.

Examples:

- `startDate` must be less than or equal to `endDate`.
- `minWorkers` must not be greater than `maxWorkers`.
- If `paymentMethod = card`, `cardToken` must be present.
- If `mode = managed`, the `host` field must be declared.
- An object must have either an email or a phone number.

### 2.3. Choosing the Right Scope

A rule should live at the smallest scope that has enough data to evaluate it accurately:

- If only the `quantity` value is needed, place the condition on `quantity`.
- If both `startDate` and `endDate` are needed, place the condition on the object containing both fields.
- If looking up the customer in the database is needed, that is environment- or business-dependent validation, not just a static schema.

~~~mermaid
flowchart TD
    A["Input data"] --> B["Parse into object"]
    B --> C["Property constraints"]
    C --> D{"Individual fields valid?"}
    D -->|No| E["Report error by field path"]
    D -->|Yes| F["Object constraints"]
    F --> G{"Cross-field relationships valid?"}
    G -->|No| H["Report error by object or field group"]
    G -->|Yes| I["Environment / business checks"]
    I --> J["Accept or reject"]
~~~

## 3. Declaring Constraints on a Property

A property often has multiple kinds of conditions. Not every schema language uses the same syntax, but the conceptual categories are quite similar.

### 3.1. Data Types

Types define the basic value domain:

- String.
- Integer or number.
- Boolean.
- Array.
- Object.
- Null.

JSON Schema example:

~~~json
{
  "type": "integer"
}
~~~

This rule rejects the string `"10"` if the validator receives the instance as a string. A validator does not necessarily coerce a string into a number automatically; type coercion is a separate policy that must be explicitly defined.

### 3.2. Numeric Bounds

For numbers, you can declare:

- `minimum`: inclusive lower bound.
- `maximum`: inclusive upper bound.
- `exclusiveMinimum`: exclusive lower bound.
- `exclusiveMaximum`: exclusive upper bound.
- `multipleOf`: the value must be a multiple of a specified number.

Example:

~~~json
{
  "type": "number",
  "exclusiveMinimum": 0,
  "maximum": 1,
  "multipleOf": 0.05
}
~~~

This condition accepts numbers greater than 0, not exceeding 1, and being a multiple of 0.05. For decimal numbers used in currency or measurement units, choose an appropriate numeric type and rounding rule; do not assume floating-point arithmetic always represents every decimal number exactly.

### 3.3. String Length

`minLength` and `maxLength` bound string length:

~~~json
{
  "type": "string",
  "minLength": 3,
  "maxLength": 40
}
~~~

Length is counted according to the rules of the format/schema, typically based on Unicode characters rather than UTF-8 byte count. If business rules limit byte count, a dedicated validator is needed and the unit must be stated explicitly.

### 3.4. Pattern and Format

`pattern` uses a regular expression to check strings:

~~~json
{
  "type": "string",
  "pattern": "^[A-Z]{2}-[0-9]{6}$"
}
~~~

The example above requires a code with two uppercase letters, a hyphen, and six digits.

`format` can describe email, URI, date-time, or familiar formats. However, in JSON Schema, format checking can depend on the vocabulary and validator configuration. In many implementations, `format` is treated as an annotation unless format assertion mode is enabled. Therefore, if format is a mandatory condition, verify that the validator actually enforces it.

Regex only checks string shape. A string that looks like an email does not prove that the address exists or that the user owns it.

### 3.5. Enum and Const

`enum` restricts a value to an allowed set; `const` requires the value to equal one specific value.

~~~json
{
  "type": "string",
  "enum": ["draft", "active", "disabled"]
}
~~~

~~~json
{
  "type": "string",
  "const": "VND"
}
~~~

Enums are useful for statuses, resource types, and choices with a stable set of values. If the list depends on data that changes over time, such as active customer IDs, do not hardcode the entire list into a static schema.

### 3.6. Example Schema for a Product Object

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "pattern": "^[A-Z]{3}-[0-9]{5}$"
    },
    "name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "price": {
      "type": "number",
      "minimum": 0
    },
    "status": {
      "type": "string",
      "enum": ["draft", "active", "retired"]
    }
  },
  "required": ["sku", "name", "price", "status"],
  "additionalProperties": false
}
~~~

This schema checks each field individually and requires all four fields to appear. It does not yet verify whether the SKU is unique in the catalog or whether the price fits the policy of a specific market.

## 4. Required, Absent, Null, and Empty Values

A common misconception is that `required` is a constraint placed inside a property definition. In JSON Schema, `required` is an object keyword and lists the names of properties that must appear.

Example:

~~~json
{
  "type": "object",
  "properties": {
    "email": {
      "type": "string"
    }
  },
  "required": ["email"]
}
~~~

The object must have the key `email`. Because the type of `email` is `string`, `null` is not accepted. If `required` is omitted, the property may be absent; if it appears, it must still satisfy its schema.

| State | Example | Can It Be Valid? |
|---|---|---|
| Absent | Empty object | Yes, if the property is not required |
| Null | `email` equals `null` | No, for a schema allowing only string |
| Empty string | `email` is an empty string | Possibly, if no `minLength`, `pattern`, or format assertion excludes it |
| Whitespace | `email` has only spaces | May pass `minLength`; requires a separate trim/blank rule |
| Non-empty | `email` has content | Still depends on `pattern`/`format` and other rules |

Do not use one concept of "empty" for all types. An empty string, an empty list, an empty object, `null`, and a missing property have different semantics.

## 5. Constraints on Arrays and Elements

Arrays have both whole-array conditions and per-element conditions.

Example:

~~~json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 10,
  "uniqueItems": true,
  "items": {
    "type": "string",
    "minLength": 1
  }
}
~~~

Meaning:

- The array has at least one and at most ten elements.
- Elements must be unique under JSON Schema comparison.
- Each element must be a non-empty string.

### 5.1. Elements Must Satisfy Their Own Conditions

`items` applies a schema to each element. If an element is an object, a nested schema can be used to check inner properties.

~~~json
{
  "type": "array",
  "items": {
    "type": "object",
    "properties": {
      "code": {"type": "string", "minLength": 1},
      "quantity": {"type": "integer", "minimum": 1}
    },
    "required": ["code", "quantity"],
    "additionalProperties": false
  }
}
~~~

### 5.2. Whole-Array Conditions

Several useful keywords:

- `minItems`, `maxItems`: number of elements.
- `uniqueItems`: no duplicate elements under schema semantics.
- `contains`: at least one element must satisfy the subschema.
- `minContains`, `maxContains`: bounds on the number of elements satisfying `contains` in supported versions.
- `prefixItems`: separate schemas for initial array positions in JSON Schema 2020-12.

Example of an array that must contain at least one negative integer:

~~~json
{
  "type": "array",
  "items": {"type": "integer"},
  "contains": {"type": "integer", "maximum": -1},
  "minContains": 1
}
~~~

`uniqueItems` compares the full value of elements. It does not replace a rule like "the `code` field of each object must be unique" if two objects have different values in other fields while sharing the same `code`. Uniqueness on a nested attribute usually requires an additional validator or dedicated processing step.

## 6. Constraints at the Object Level

Object-level constraints require inspecting multiple properties simultaneously. JSON Schema provides several keywords to describe structural relationships and conditional dependencies.

### 6.1. Required: Required Fields

~~~json
{
  "type": "object",
  "properties": {
    "firstName": {"type": "string"},
    "lastName": {"type": "string"},
    "email": {"type": "string"}
  },
  "required": ["firstName", "lastName"]
}
~~~

Here `firstName` and `lastName` must appear. `email` is optional.

### 6.2. DependentRequired: When One Field Appears, Another Must Also Appear

For example, if `creditCard` is present, the object must have `billingAddress`:

~~~json
{
  "type": "object",
  "properties": {
    "creditCard": {"type": "string"},
    "billingAddress": {"type": "string"}
  },
  "dependentRequired": {
    "creditCard": ["billingAddress"]
  }
}
~~~

This is a dependency based on property presence. It does not by itself verify whether the `billingAddress` value is a valid address; that property's schema remains responsible for validating the value.

### 6.3. DependentSchemas: Applying Another Schema When a Field Appears

`dependentSchemas` ties the presence of a property to a schema applied to the entire object.

~~~json
{
  "type": "object",
  "properties": {
    "businessAccount": {"type": "boolean"},
    "taxId": {"type": "string"}
  },
  "dependentSchemas": {
    "businessAccount": {
      "required": ["taxId"]
    }
  }
}
~~~

When the key `businessAccount` appears, the auxiliary schema requires `taxId`. Note that this condition is based on the key being present, even if its value is `false`. If business logic wants dependency on the value `true`, use `if`/`then` with `const: true`.

### 6.4. If, Then, and Else: Value-Based Conditions

For example, if `accountType` is `business`, the object must have `taxId`; if it is `personal`, `taxId` must not appear:

~~~json
{
  "type": "object",
  "properties": {
    "accountType": {
      "type": "string",
      "enum": ["personal", "business"]
    },
    "taxId": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["accountType"],
  "if": {
    "properties": {
      "accountType": {"const": "business"}
    },
    "required": ["accountType"]
  },
  "then": {
    "required": ["taxId"]
  },
  "else": {
    "not": {
      "required": ["taxId"]
    }
  }
}
~~~

`if` checks whether the object matches the condition schema. If true, `then` is applied; otherwise, `else` is applied. Adding `required` inside the `if` schema avoids `properties` being considered valid when `accountType` is absent.

## 7. Combining Conditions: `allOf`, `anyOf`, `oneOf`, and `not`

JSON Schema allows composing multiple schemas logically.

| Keyword | Meaning |
|---|---|
| allOf | All subschemas must be valid |
| anyOf | At least one subschema must be valid |
| oneOf | Exactly one subschema must be valid |
| not | The instance must not be valid against the subschema |

### 7.1. AllOf: Intersection of Conditions

~~~json
{
  "allOf": [
    {"type": "object"},
    {"required": ["id"]},
    {"properties": {"id": {"type": "string", "minLength": 1}}}
  ]
}
~~~

The object must satisfy all three schemas. This can be understood as logical conjunction among constraints.

### 7.2. AnyOf: At Least One Valid Option

~~~json
{
  "type": "object",
  "anyOf": [
    {"required": ["email"]},
    {"required": ["phone"]}
  ]
}
~~~

The object must have `email` or `phone`, and may have both.

### 7.3. OneOf: Exactly One Valid Option

~~~json
{
  "type": "object",
  "properties": {
    "email": {"type": "string", "minLength": 1},
    "phone": {"type": "string", "minLength": 1}
  },
  "oneOf": [
    {"required": ["email"], "not": {"required": ["phone"]}},
    {"required": ["phone"], "not": {"required": ["email"]}}
  ]
}
~~~

The object must have exactly one of the two fields. If both are absent, neither branch is valid; if both are present, the `not` conditions cause both branches to fail.

### 7.4. Not: Negating a Condition

`not` is useful for forbidding a structure:

~~~json
{
  "type": "object",
  "not": {
    "required": ["legacyPassword"]
  }
}
~~~

This schema rejects objects containing the `legacyPassword` property. In practice, when migrating from legacy configuration, you can issue a warning/deprecation notice before switching to outright rejection.

### 7.5. AllOf Is Not Ordinary Object Merging

`allOf` requires the instance to satisfy each subschema; it does not merge schemas into a new object with field overrides. This often causes surprises when each subschema uses `additionalProperties: false`.

For example, a base schema rejects any property not declared within that base schema itself, while an extension schema adds another property via `allOf`. The result may reject the extended property because the base schema is evaluated independently.

In JSON Schema 2019-09 and later, `unevaluatedProperties` can help control properties not yet evaluated after subschemas apply. Use the right dialect and check validator support.

## 8. Constraints Between Values: Limits of Static Schemas

Not every relationship between two values can be expressed directly with basic JSON Schema.

Example:

~~~json
{
  "min": 8,
  "max": 4
}
~~~

We want to check that `min` is not greater than `max`.

JSON Schema can check that `min` and `max` are both numbers, but it has no general keyword to compare the values of two arbitrary properties in the same instance. `minimum` and `maximum` compare against constants in the schema, not against another field's value.

### 8.1. Using Additional Semantic Validators

You can keep the schema for structure and types, and then use an object-level validator to check relationships:

~~~java
public record WorkerRange(int min, int max) {
    public boolean isValid() {
        return min >= 0 && min <= max;
    }
}
~~~

Here `isValid` illustrates an object-level predicate. The application can call it after parsing and type checking. In a real system, return diagnostics with paths and error codes rather than just a Boolean.

### 8.2. Java Bean Validation: Field-Level and Class-Level

With Jakarta Bean Validation, annotations such as `@NotBlank`, `@Min`, `@Max`, and `@Size` are typically placed on properties:

~~~java
public class SignupRequest {
    @NotBlank
    @Size(min = 3, max = 40)
    private String username;

    @Min(18)
    @Max(120)
    private int age;
}
~~~

When a rule must compare multiple properties, you can create a class-level constraint using an annotation and a `ConstraintValidator`:

~~~java
@ValidDateRange
public class BookingRequest {
    private LocalDate startDate;
    private LocalDate endDate;
}
~~~

The validator for `@ValidDateRange` receives the entire `BookingRequest` and checks that `startDate` is not after `endDate`. Depending on the implementation, violations can be attached to a specific property or reported at the object level.

### 8.3. SQL: Column Constraints and Table Constraints

In SQL, `NOT NULL` typically applies to a column; `CHECK` can verify an expression across one or more columns of the same row:

~~~sql
CREATE TABLE worker_pool (
    pool_id       BIGINT PRIMARY KEY,
    min_workers   INTEGER NOT NULL,
    max_workers   INTEGER NOT NULL,
    CONSTRAINT valid_worker_range
        CHECK (min_workers <= max_workers)
);
~~~

The `CHECK` constraint is declared in the data schema and evaluated by the database when writing rows. Pay attention to SQL semantics: a `CHECK` expression evaluating to `UNKNOWN` due to `NULL` usually does not reject the row. Therefore, if both columns must have values, combine `CHECK` with `NOT NULL`.

### 8.4. CEL and CUE for Cross-Field Expressions

Some systems use specialized expression or constraint languages to describe relationships between fields. Example of a CEL expression in conceptual form:

~~~text
self.min <= self.max
~~~

In Kubernetes CRDs, validation rules can be declared with CEL in supported API locations and versions. CUE also allows combining types and cross-field constraints in a single structure.

When choosing a tool, consider expressiveness, runtime limits, error messages, determinism, and how rules are versioned. Do not assume a single JSON Schema can express every business invariant.

## 9. Composite Example: Payment Contract

Suppose a payment request can use a card or a bank transfer:

~~~json
{
  "paymentMethod": "card",
  "amount": 250000,
  "currency": "VND",
  "cardToken": "tok_abc123"
}
~~~

Conditions:

- `paymentMethod` is required and accepts only `card` or `bank_transfer`.
- `amount` must be a number greater than 0.
- `currency` must belong to the supported code set.
- If `paymentMethod` is `card`, `cardToken` is required and `bankAccount` must not be present.
- If `paymentMethod` is `bank_transfer`, `bankAccount` is required and `cardToken` must not be present.

Illustrative schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "paymentMethod": {
      "type": "string",
      "enum": ["card", "bank_transfer"]
    },
    "amount": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD", "EUR"]
    },
    "cardToken": {
      "type": "string",
      "minLength": 1
    },
    "bankAccount": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["paymentMethod", "amount", "currency"],
  "allOf": [
    {
      "if": {
        "properties": {
          "paymentMethod": {"const": "card"}
        },
        "required": ["paymentMethod"]
      },
      "then": {
        "required": ["cardToken"],
        "not": {"required": ["bankAccount"]}
      }
    },
    {
      "if": {
        "properties": {
          "paymentMethod": {"const": "bank_transfer"}
        },
        "required": ["paymentMethod"]
      },
      "then": {
        "required": ["bankAccount"],
        "not": {"required": ["cardToken"]}
      }
    }
  ],
  "additionalProperties": false
}
~~~

The schema checks shape and relationships between fields. It does not yet verify whether the card token is valid with the payment gateway, whether the bank account can receive funds, or whether the caller has permission to use that account. Those steps require business checks or external services.

## 10. Nested Validation and Error Paths

An object can contain child objects and lists of objects. Each layer can have its own constraints:

~~~json
{
  "type": "object",
  "properties": {
    "customer": {
      "type": "object",
      "properties": {
        "name": {"type": "string", "minLength": 1},
        "email": {"type": "string", "minLength": 1}
      },
      "required": ["name"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1}
        },
        "required": ["sku", "quantity"]
      }
    }
  },
  "required": ["customer", "items"]
}
~~~

If the second element has `quantity` equal to 0, diagnostics should point to the exact path such as `items[1].quantity`. If `customer` is missing `name`, the error should point to `customer.name` or clearly identify the missing required property.

### 10.1. Instance Path and Schema Path

Many validators distinguish:

- **Instance path:** the location of the invalid data in the input object.
- **Schema path:** the location of the rule in the schema that detected the error.

The two paths serve different purposes. The instance path helps users fix data; the schema path helps developers locate the rule under review.

### 10.2. Object-Level Errors Should Identify Related Fields Clearly

For the rule that `startDate` must be less than or equal to `endDate`, reporting an error at the root object is not enough. Diagnostics should state:

~~~text
booking.date_range.invalid
startDate must be less than or equal to endDate.
~~~

If possible, attach the error to `endDate` or both fields so that form UIs know which fields to highlight.

## 11. Order of Validation, Normalization, and Applying Defaults

Not all conditions should run on the exact same form of data. A pipeline might include:

1. Parse text into structure.
2. Check basic types and structure.
3. Identify absent, null, and explicit values.
4. Normalize values permitted to be normalized.
5. Apply defaults per the contract.
6. Run property constraints.
7. Run object invariants.
8. Run environment- or business-dependent checks.
9. Construct the validated object for the next step.

The specific order depends on semantics. For example, if whitespace is trimmed before validation, a string of spaces only becomes an empty string and may violate `minLength`. If checked before trimming, that string might pass minimum length. The contract must specify this clearly.

### 11.1. Validation Should Not Silently Modify Data

A validator should generally return check results without mutating input. If normalization is needed, place it in a separate step and clarify:

- Which fields are normalized.
- Whether user-entered information is lost.
- Whether normalized results are re-validated.
- Whether raw values are also stored for auditing.

Separating validation and normalization makes behavior predictable and testable.

### 11.2. Defaults Are Not Validation Rules

Defaults supply a value when a property is absent; constraints decide which values are accepted. A default must still satisfy the field's constraints.

For example, a default `retryCount = 3` is invalid if the schema requires `retryCount` to be at most 2. Any tool applying defaults must ensure the post-default value is checked against the same contract.

## 12. Declarative Constraints and Imperative Checks

The two approaches can coexist.

| Approach | Description | Example |
|---|---|---|
| Declarative | Declare conditions that must hold | `quantity >= 1` |
| Imperative | Write step-by-step checks and error returns | `if (quantity < 1) return error` |

Declaring constraints offers several benefits:

- Rules can be read as a contract.
- Validators can evaluate many rules through a unified mechanism.
- Schemas can generate documentation, forms, or client validation.
- Rules are easy to reuse across multiple data entry points.
- Tools can aggregate multiple errors in a single pass.

However, declarative does not mean every rule is easy to express. A rule requiring a database query, payment service call, or permission check may need imperative code or a policy engine. The key is keeping declarable conditions in the contract and placing environment-dependent checks at appropriate boundaries.

## 13. Validation at Data Boundaries

A system often has multiple data entry points:

- HTTP API.
- Message queue.
- File import.
- CLI.
- Database migration.
- Internal service call.
- Events from external systems.

Do not validate only in the user interface. Clients can be bypassed, buggy, or modified. The server must check data at the trust boundary before performing impactful operations.

### 13.1. Client-Side Validation

Client validation improves user experience:

- Reports errors early.
- Highlights invalid fields.
- Reduces invalid requests.
- Helps users understand required formats.

However, client validation can be bypassed and must not be the sole line of defense.

### 13.2. Server-Side Validation

The server needs to recheck the contract because incoming external data is untrusted. Server-side validation must use the same semantics or a contract compatible with the client.

If client and server use different schemas, users may see the form accept input that the API rejects, or the form reject data that the server accepts.

### 13.3. Validation and Authorization

An object may be valid in shape yet the caller is not allowed to use it.

Examples:

- `accountId` exists but belongs to another user.
- `amount` is valid but exceeds the account limit.
- `region` is supported but the caller has no permission to deploy into that region.

This is authorization or a context-dependent business rule. Do not confuse "valid data" with "permitted action".

## 14. Handling Multiple Errors and Diagnostic Design

A validator can stop at the first error or collect multiple errors.

### 14.1. Fail-Fast

Fail-fast stops immediately upon detecting the first violation. This approach fits when:

- Evaluation cannot safely continue after an error.
- Reading subsequent data depends on an already broken structure.
- Further checking cost is too high.

### 14.2. Collect-All

Collect-all continues evaluating independent conditions and returns multiple errors in one pass. This is useful for forms, configuration files, or batch imports.

Not all errors are independent. If a required field is missing, the validator cannot evaluate rules concerning that field's value. Diagnostics should avoid generating noisy cascading errors.

### 14.3. Machine-Readable Error Structure

An error should include fields:

| Field | Purpose |
|---|---|
| code | Stable error code for applications |
| message | Human-readable description |
| instancePath | Location in the data |
| rule | Violated constraint |
| severity | Error or warning |
| params | Parameters such as min, max, expected |

Do not use the entire message string as a logic code because wording can change by language or library version.

## 15. Designing Non-Contradictory Constraints

A contract may contain individually valid rules that combine so that no instance can ever satisfy them.

Examples:

- `age` has `minimum` 18 and `maximum` 16.
- `status` is forced to `active` while `enum` only allows `draft` and `disabled`.
- `oneOf` has overlapping branches so an instance satisfies more than one branch.
- `if`/`then` and `not` contradict each other.

This is the contract satisfiability problem.

### 15.1. Checking Value Domains

For numeric constraints, ensure `min` is not greater than `max`. For enums, the value set must contain at least one element if the field is required and has no alternative branch. For composite conditions, add tests for each branch and overlapping cases.

### 15.2. Constraints That Are Too Broad or Too Strict

- Too broad: invalid data slips through, causing errors late at runtime.
- Too strict: business-valid data is rejected, making extension hard and breaking compatibility.

Use real-world examples and business boundaries to design constraints. Do not add regexes or enums just to enforce tight control without justification.

## 16. Testing Property-Level and Object-Level Constraints

Testing should prove each rule works on both the acceptance side and the rejection side.

### 16.1. Boundary-Value Tests for Properties

For `quantity` from 1 to 100, test:

| Value | Expectation |
|---:|---|
| -1 | Reject |
| 0 | Reject |
| 1 | Accept |
| 100 | Accept |
| 101 | Reject |
| 1.5 | Reject if integer is required |
| String `"1"` | Reject if type coercion is disallowed |

For strings with length 3 to 10, test 2, 3, 10, and 11 characters; add Unicode strings and whitespace to verify length/blank semantics.

### 16.2. Truth Table for Object Constraints

For the rule requiring exactly one of `email` or `phone`:

| Email | Phone | Expectation |
|---|---|---|
| Absent | Absent | Reject |
| Present | Absent | Accept |
| Absent | Present | Accept |
| Present | Present | Reject |

For `paymentMethod` conditions, test each branch, missing dependent fields, dependent fields from the wrong branch, and unrelated fields.

### 16.3. Combinatorial Testing

When there are many fields and conditions, combinations grow rapidly. You can use:

- Decision tables to enumerate business cases.
- Pairwise testing to cover pairs of values when all combinations cannot be tested.
- Property-based testing to generate random data.
- Mutation testing to check whether tests catch flipping `<=` to `<` or removing a constraint.

### 16.4. Testing Schemas and Validators

Beyond data tests, you need to:

- Verify the schema is valid under the chosen dialect.
- Pin the validator version and check behavior of used keywords.
- Test `format` if it is a mandatory condition.
- Test `oneOf` with cases matching 0, 1, and multiple branches.
- Test diagnostic paths and error codes.
- Test migrations between contract versions.

## 17. Process for Designing a Condition Contract

A process can be carried out as follows:

1. Identify the object and data boundaries.
2. List each property along with its type and value domain.
3. Determine required, nullable, absent, and empty semantics.
4. Write object invariants in clear sentences.
5. Classify rules by property, object, environment, or authorization.
6. Choose appropriate schema keywords or validators.
7. Check whether constraints contradict each other.
8. Design diagnostics and error paths.
9. Write boundary tests, truth tables, and regression tests.
10. Run validation at trust boundaries.
11. Version the contract and check compatibility.

~~~mermaid
flowchart TD
    A["Data model"] --> B["Property constraints"]
    B --> C["Object invariants"]
    C --> D["Environment / business rules"]
    D --> E["Schema and validators"]
    E --> F["Check constraint consistency"]
    F --> G["Boundary + truth-table tests"]
    G --> H["Integrate at data boundaries"]
~~~

## 18. Practical Example: Booking Time Range

A booking request:

~~~json
{
  "resourceId": "room-12",
  "start": "2026-12-10T09:00:00+07:00",
  "end": "2026-12-10T10:00:00+07:00",
  "attendees": 4
}
~~~

Property constraints:

- `resourceId` is a non-empty string.
- `start` and `end` are timestamps in a supported format.
- `attendees` is a positive integer within limits.

Object constraints:

- `start` must be less than `end`.
- `attendees` does not exceed the resource capacity.
- If the meeting is online, `meetingLink` is needed; if onsite, `location` is needed.
- The time range must not overlap a confirmed booking of the same resource.

Classification:

| Condition | Scope | Suitable Checking Location |
|---|---|---|
| `resourceId` non-empty | Property | Schema |
| `attendees` is a positive integer | Property | Schema |
| `start`/`end` properly formatted | Property | Schema + format assertion if needed |
| `start` less than `end` | Object | Cross-field validator |
| `attendees` within capacity | Object + environment | Service/domain validation |
| No overlapping booking | Environment/business | Transaction or service with concurrency control |

The non-overlapping booking condition requires attention to concurrency. Two requests could both check "no existing booking" and then both create overlapping bookings. Pre-write validation alone is not enough; the system needs transactions, locks, or storage-level constraints to protect the invariant under concurrent access.

## 19. Common Design Mistakes

- **Placing all conditions on properties:** cannot properly express relationships across multiple fields.
- **Using object validation for simple rules:** makes schemas hard to read and hard to reuse.
- **Confusing required with non-null:** misses cases where values are `null`.
- **Using `format` without checking the validator:** assuming it is enforced when runtime treats it only as an annotation.
- **Using `oneOf` when branches overlap:** data valid under multiple branches gets rejected.
- **Confusing `dependentRequired` with value-based conditions:** a key present with `false` still triggers the dependency.
- **Using `uniqueItems` to check uniqueness by a nested field:** semantics do not meet the requirement.
- **Silent type coercion:** input data is no longer checked with its original type.
- **Mixing validation with authorization:** the object is valid, yet the caller lacks permission.
- **Validating only on the client:** requests can bypass the UI.
- **Checking only before writing:** invariants can be broken by concurrent requests.
- **Failing to check for contradictory constraints:** the contract accepts no data at all.

## 20. Self-Check Exercises

### Exercise 1: Property or Object?

Classify the following conditions: `username` non-empty; `age` from 18 to 120; `startDate` not after `endDate`; if `accountType` is `business` then `taxId` is required.

### Exercise 2: Required and Null

A schema declares `email` with type `string` without putting `email` in `required`. Analyze the result for an object without `email`, `email` equal to `null`, and `email` equal to an empty string.

### Exercise 3: AnyOf and OneOf

An object can sign in using `email` or `phone`. Determine whether to use `anyOf` or `oneOf` if both are allowed to appear together; write the truth table for the four cases.

### Exercise 4: Constraint Between Two Numbers

Design a contract for `minWorkers` and `maxWorkers`. Indicate which parts use schema properties and which require an object-level validator.

### Exercise 5: DependentRequired and If/Then

Explain the difference between "having key `businessAccount` requires `taxId`" and "`businessAccount` equal to `true` requires `taxId`". Write the corresponding conditions.

### Exercise 6: Checking Uniqueness

An array contains multiple product objects; each object has `sku`. Why does `uniqueItems` not guarantee unique `sku`? Propose a way to check it.

### Exercise 7: Concurrent Bookings

Two requests booking the same room for the same time range can both pass initial validation. Propose a storage-layer or transaction mechanism to preserve the invariant.

## 21. Key Takeaways

Property-level constraints check a single value by type, numeric range, length, pattern, enum, or format. Object-level constraints check presence, dependencies, conditional choices, and relationships across multiple fields. Choosing the right scope keeps contracts understandable and avoids placing rules where insufficient data exists to evaluate them.

JSON Schema provides many keywords for describing structure and compositional logic, but does not directly express every dynamic relationship between values. When cross-field invariants are needed, supplement with class-level validators, SQL constraints, CEL, CUE, or domain validation. Validate at trust boundaries, design clear diagnostics, test boundary values, and protect invariants even under concurrent access.
