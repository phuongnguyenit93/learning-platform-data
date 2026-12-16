# Distinguishing Missing Values, Null, Empty, and Default Values

In **Declarative Programming**, configuration is how we describe the desired state or behavior of a component. For an engine to interpret configuration accurately, the exact meaning of every field must be understood. An omitted property, a property set to `null`, an empty string, an empty collection, and a default value may look similar in a UI or after deserialization, yet they do not necessarily carry the same meaning.

For example, an email-sending application has a `replyTo` field. The following configurations can express distinct requests:

~~~json
{}
~~~

`replyTo` omitted: may use the system's default address or keep the current configuration.

~~~json
{"replyTo": null}
~~~

`replyTo` declared with `null`: may mean clearing the reply-to address, requesting inheritance, or having no address, depending on the API contract.

~~~json
{"replyTo": ""}
~~~

Empty string declared: a string value has been supplied, yet its content contains zero characters.

~~~json
{"replyTo": "support@example.com"}
~~~

Specific address declared: use this value instead of others.

If the system automatically replaces all cases above with the same default value, it may unintentionally overwrite a user's choice or fail to execute a deletion request. Therefore, before processing configuration, distinguish **presence (whether it is present)**, **nullability (whether null is allowed)**, **emptiness (whether it is empty)**, and **defaulting (applying a default value)**.

~~~mermaid
flowchart TD
    A[Read a configuration property] --> B{Is the property present?}
    B -->|No| C[Absent: not provided]
    B -->|Yes| D{Is the value null?}
    D -->|Yes| E[Explicit null]
    D -->|No| F{Is the value empty?}
    F -->|Yes| G[Empty: empty string / list / object]
    F -->|No| H[Concrete value]
    C --> I[Apply default / inherit / keep policy]
    E --> J[Apply null semantics per contract]
    G --> K[Accept, reject, or process as a value]
    H --> L[Validate and use value]
~~~

## 1. Four States to Distinguish

### 1.1. Missing value (absent / missing)

A property is missing when it does not appear in the input structure. Example:

~~~json
{
  "name": "worker-a"
}
~~~

The object has a `name` field but no `replicas` field. This differs from `replicas` being present with value `null`, `0`, or another number.

Missing values are typically used to indicate:

- The sender did not supply this information.
- The sender wants the system to use the default value.
- The sender does not intend to modify this field in a partial update.
- The field only applies in certain versions or configuration modes.

The exact meaning must be specified in the schema or API contract. Never assume every missing field should receive a default; in update APIs, a missing field usually means "leave unchanged."

### 1.2. Null (explicit null value)

`null` is a special value represented explicitly in many data formats. It typically denotes:

- No value.
- Unknown or undetermined value.
- Value has been cleared/deleted.
- Not applicable in the current context.

These meanings differ in business logic. A `middleName: null` field may simply mean the person provided no middle name; `expiresAt: null` may mean no expiration date; whereas `password: null` may be rejected outright.

Because `null` has multiple interpretations, the schema must state which fields are nullable and what `null` means. Avoid using `null` as a catch-all substitute for every kind of missing data.

### 1.3. Empty

Empty is a value that is present yet contains no elements or content. Depending on data type, empty can be:

| Type | Empty example | Common meaning |
|---|---|---|
| String | `""` | Zero-length string |
| List/Array | `[]` | Collection with zero elements |
| Object/Map | `{}` | Structure with zero properties |
| Set | `emptySet()` | Set with zero elements |
| Optional | `Optional.empty()` | No wrapped value |

An empty collection is not the same as a missing collection. In an access-permissions configuration, `roles: []` may mean removing all roles; omitting `roles` may mean keeping existing roles or applying default roles.

A whitespace-only string such as `"   "` is not an empty string in the zero-length sense, yet may be treated as **blank** (whitespace-only) under application rules. `""`, `" "`, and `null` must be handled according to an explicit policy.

### 1.4. Default value

A default value is the value chosen by the system when a user does not provide a value under defined rules. Example:

~~~yaml
server:
  port: 8080
  timeoutSeconds: 30
~~~

If configuration omits `timeoutSeconds`, the application may use 30 seconds. However, defaults can be applied at many layers: schema, application, framework, API server, or database. Identify which layer has authority and when defaults apply.

Default is not an independent input state like `null` or `""`; it is **the outcome of a policy** when processing input states. For instance, an omitted field may trigger a default, whereas explicit `null` may be rejected or mean clearing the value.

## 2. Quick Comparison Table

| State | Property present? | Value provided? | Can trigger default? |
|---|---:|---:|---|
| Absent / missing | No | No | Often yes, depending on contract |
| Explicit null | Yes | Yes, value `null` | Only if policy specifies |
| Empty string `""` | Yes | Yes | Usually not automatically |
| Empty list `[]` | Yes | Yes | Usually not automatically |
| Empty object `{}` | Yes | Yes | Usually not automatically |
| Concrete value | Yes | Yes | No |
| Default applied | Yes, in effective state | Yes | Result of defaulting |

Note that "Value provided?" in the table means the field appeared in the payload; for `null`, the supplied value is `null`. Some frameworks discard presence information during deserialization, so the application layer can no longer distinguish absent from explicit `null`.

## 3. Distinguishing in JSON

JSON supports `null`, string, number, boolean, array, and object. JSON has no `undefined` literal and no dedicated syntax for "absent": an absent property simply does not appear in the object.

Four examples:

~~~json
{}
{"timeout": null}
{"timeout": ""}
{"timeout": 30}
~~~

They represent, respectively:

1. No `timeout` property.
2. A `timeout` property with value `null`.
3. A `timeout` property as an empty string.
4. A `timeout` property as the number 30.

An empty array and empty object are also valid JSON values:

~~~json
{
  "allowedOrigins": [],
  "metadata": {}
}
~~~

`allowedOrigins` is present with zero elements; `metadata` is present with zero child properties. They differ from omitting these two properties from the payload.

### Do not use truthy/falsy checks to detect presence

In JavaScript, `undefined`, `null`, `""`, `0`, and `false` are all falsy. Yet they do not share the same meaning. The code below erases the distinction among absent, `null`, empty string, `0`, and `false`:

~~~javascript
if (!config.timeout) {
  config.timeout = 30;
}
~~~

If `timeout` equal to `0` means disabling timeout, this code still overwrites it with `30`. If `false` is a valid option, it also gets overwritten.

To check whether a property exists directly on an object, use:

~~~javascript
if (Object.hasOwn(config, "timeout")) {
  // Property is present, even if value is null, "", 0, or false.
} else {
  // Property was not provided.
}
~~~

`"timeout" in config` also checks properties inherited from the prototype; `Object.hasOwn` checks only direct properties of the object. For JSON parsed into plain objects, `Object.hasOwn` is usually better suited for checking sent fields.

### Distinguishing `undefined` and `null` in JavaScript

JavaScript has `undefined`, whereas JSON cannot directly represent that value:

~~~javascript
const a = {};
const b = { timeout: undefined };
const c = { timeout: null };

Object.hasOwn(a, "timeout"); // false
Object.hasOwn(b, "timeout"); // true
Object.hasOwn(c, "timeout"); // true

JSON.stringify(a); // "{}"
JSON.stringify(b); // "{}"
JSON.stringify(c); // "{\"timeout\":null}"
~~~

When stringifying an object, properties with value `undefined` are typically omitted, while properties with value `null` are retained. Thus, serializing a JavaScript object to JSON can lose the distinction between absent and an `undefined` property.

## 4. Distinguishing in YAML

YAML has multiple ways to represent `null` and empty strings. Example:

~~~yaml
defaults:
  retries: 3

explicitNull: null
alsoNull: ~
emptyString: ""
emptyList: []
emptyMap: {}
zero: 0
disabled: false
text: "null"
~~~

In the example:

- `defaults` has no `timeout` key.
- `explicitNull` and `alsoNull` have value `null` per YAML 1.2.
- `emptyString` is a string of length 0.
- `emptyList` is an empty list.
- `emptyMap` is an empty map.
- `zero` is the number 0.
- `disabled` is boolean `false`.
- `text` is the four-character string `"null"`, not `null`.

A key with nothing after the colon, such as `timeout:`, is typically interpreted by YAML parsers as `null`. To represent an empty string, write `timeout: ""` explicitly.

### Pay attention to YAML versions and parsers

YAML 1.1 and YAML 1.2 differ in how certain unquoted scalars are typed, such as `yes`, `no`, `on`, and `off`. Some libraries retain YAML 1.1-compatible behavior. Therefore, verify configurations with the actual parser your application uses; do not rely solely on how a human visually reads a string.

To reduce ambiguity:

- Use `null` or `~` when intentionally declaring `null` and supported by the chosen parser version.
- Use `""` for empty strings.
- Use `[]` for empty lists.
- Use `{}` for empty maps.
- Quote strings that could be parsed as booleans, numbers, or `null` when you need to preserve string type.

## 5. Distinguishing in Java: `null`, `Optional`, and Defaults

Java has `null` for reference types, but no `null` value for primitives like `int`, `boolean`, or `long`. A primitive field in a DTO can lose information about whether the sender supplied the field.

~~~java
class ServerConfig {
    int timeoutSeconds;
    boolean enabled;
}
~~~

If a deserializer constructs a new object when the payload omits those two fields, they receive Java defaults: `timeoutSeconds` is `0`, `enabled` is `false`. Afterward, code cannot tell whether the sender passed `0`/`false` or omitted the fields.

Using wrapper types preserves nullability:

~~~java
class ServerConfig {
    Integer timeoutSeconds;
    Boolean enabled;
}
~~~

Yet wrappers alone still may not separate absent from explicit `null`: many libraries deserialize both as `null`. To distinguish them, you need a presence-preserving mechanism, such as:

- A binding API providing `hasField` flags.
- A DTO storing `isPresent` separately.
- A `FieldUpdate<T>` wrapper with explicit states.
- A JSON tree/node API prior to converting to domain objects.
- JSON Patch or an update format with explicit presence semantics.

### `Map.get` and `containsKey`

With Java `Map`, `get(key)` can return `null` both when a key is absent and when the key exists mapped to `null` (if the map permits nulls). Use `containsKey` to distinguish:

~~~java
Map<String, Object> config = new HashMap<>();
config.put("timeout", null);

boolean present = config.containsKey("timeout"); // true
Object value = config.get("timeout");             // null

boolean missing = !config.containsKey("retries");
~~~

`getOrDefault` only uses the default when the key has no mapping; if the key is present and mapped to `null`, the result is still `null`:

~~~java
config.put("timeout", null);

Object timeout = config.getOrDefault("timeout", 30); // null
Object retries = config.getOrDefault("retries", 3);  // 3
~~~

This is an important distinction when implementing dynamic configuration.

### `Optional` does not preserve all three states by itself

`Optional<T>` expresses value present or value absent. It works well for potentially absent results, yet an `Optional.empty()` does not by itself tell whether a JSON field was omitted or explicitly sent as `null`. Many deserializers collapse both into the same state.

Do not rely on `Optional<T>` alone to represent PATCH updates if business logic must separate "leave unchanged" from "clear value." A type with separate presence tracking is required.

### Three-state model for updates

An update model typically needs three states:

1. **Absent:** no change requested for the field.
2. **Set(value):** set the field to a specific value; the value may be an empty string or 0 if permitted.
3. **Clear:** clear the value or set `null` per contract.

This can be modeled with a Java type:

~~~java
import java.util.Objects;

public final class FieldUpdate<T> {
    public enum Kind { ABSENT, SET, CLEAR }

    private final Kind kind;
    private final T value;

    private FieldUpdate(Kind kind, T value) {
        this.kind = kind;
        this.value = value;
    }

    public static <T> FieldUpdate<T> absent() {
        return new FieldUpdate<>(Kind.ABSENT, null);
    }

    public static <T> FieldUpdate<T> set(T value) {
        return new FieldUpdate<>(Kind.SET, Objects.requireNonNull(value));
    }

    public static <T> FieldUpdate<T> clear() {
        return new FieldUpdate<>(Kind.CLEAR, null);
    }

    public Kind kind() { return kind; }
    public T value() { return value; }
}
~~~

This is a conceptual example; add validation and access restrictions per project requirements. When applying:

~~~java
switch (update.kind()) {
    case ABSENT -> { /* Keep the current value. */ }
    case SET -> current.setValue(update.value());
    case CLEAR -> current.setValue(null);
}
~~~

If the field is non-nullable, `CLEAR` should be rejected rather than silently converted to a default. With Java 17+, states can be modeled using sealed interfaces and records so the compiler verifies exhaustiveness of branches.

The three states above suit contracts that treat `CLEAR` as setting `null` or removing the value with the same meaning. If the system distinguishes **removing a property from an object** from **keeping the property with explicit `null`**, add a separate state such as `REMOVE` alongside `ABSENT`, `SET`, and `CLEAR` (where `CLEAR` means setting `null`). The data model must preserve every distinction that the API or persistence layer must maintain.

## 6. Null in SQL and Databases

SQL has `NULL`, but its semantics are not like an empty string or the number 0. `NULL` usually denotes an unknown or missing value. Consequently, ordinary equality comparisons against `NULL` do not yield true/false like comparing two known values.

~~~sql
SELECT *
FROM users
WHERE middle_name = NULL;
~~~

The query above does not find rows with null `middle_name` as authors often expect. You must use:

~~~sql
SELECT *
FROM users
WHERE middle_name IS NULL;
~~~

SQL uses **three-valued logic**: conditions can evaluate to `TRUE`, `FALSE`, or `UNKNOWN`. Example:

| Expression | Result |
|---|---|
| `NULL = NULL` | UNKNOWN |
| `NULL <> 5` | UNKNOWN |
| `NOT (NULL = 5)` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NULL IS NOT NULL` | FALSE |

In `WHERE`, only rows where the condition evaluates to `TRUE` are kept; both `FALSE` and `UNKNOWN` are filtered out. Thus, `NOT (column = 5)` also excludes rows where `column IS NULL`. To retrieve both values different from 5 and nulls, write the condition explicitly:

~~~sql
WHERE column <> 5 OR column IS NULL
~~~

### Empty strings in SQL

In most database management systems, the empty string `''` differs from `NULL`. However, Oracle Database treats zero-length character strings as `NULL` in many SQL contexts. This can cause behavioral differences when migrating an application from PostgreSQL/MySQL to Oracle.

Never assume all databases share identical semantics for `''`, `NULL`, unique constraints, or comparisons. Check the documentation and behavior of your target database.

### Defaults in INSERT and UPDATE

Database column defaults typically apply when an `INSERT` statement omits the column or uses the `DEFAULT` keyword, depending on the DBMS. Sending explicit `NULL` usually means storing null and may violate `NOT NULL`; it does not automatically trigger the default.

~~~sql
CREATE TABLE jobs (
    id BIGINT PRIMARY KEY,
    retry_limit INTEGER DEFAULT 3
);

INSERT INTO jobs (id) VALUES (1);                 -- retry_limit uses default 3
INSERT INTO jobs (id, retry_limit) VALUES (2, 0); -- stores value 0
INSERT INTO jobs (id, retry_limit) VALUES (3, NULL); -- null if column allows
~~~

To overwrite an old value with the default during `UPDATE`, use database-appropriate syntax or explicitly supply the default value. Do not assume `NULL` means "use the default."

# Distinguishing Missing Values, Null, Empty, and Default Values

In **Declarative Programming**, configuration is how we describe the desired state or behavior of a component. For an engine to interpret configuration accurately, the exact meaning of every field must be understood. An omitted property, a property set to null, an empty string, an empty collection, and a default value may look similar in a UI or after deserialization, yet they do not necessarily carry the same meaning.

For example, an email-sending application has a `replyTo` field. The following configurations can express distinct requests:

~~~json
{}
~~~

Omitting `replyTo`: may use the system's default address or keep the current configuration.

~~~json
{"replyTo": null}
~~~

Declaring `replyTo` with `null`: may mean clearing the reply-to address, requesting inheritance, or having no address, depending on the API contract.

~~~json
{"replyTo": ""}
~~~

Declaring an empty string: a string value has been supplied, yet its content contains zero characters.

~~~json
{"replyTo": "support@example.com"}
~~~

Declaring a specific address: use this value instead of others.

If the system automatically replaces all cases above with the same default value, it may unintentionally overwrite a user's choice or fail to execute a deletion request. Therefore, before processing configuration, distinguish **presence (whether it is present)**, **nullability (whether null is allowed)**, **emptiness (whether it is empty)**, and **defaulting (applying a default value)**.

~~~mermaid
flowchart TD
    A[Read a configuration property] --> B{Is the property present?}
    B -->|No| C[Absent: not provided]
    B -->|Yes| D{Is the value null?}
    D -->|Yes| E[Explicit null]
    D -->|No| F{Is the value empty?}
    F -->|Yes| G[Empty: empty string / list / object]
    F -->|No| H[Concrete value]
    C --> I[Apply default / inherit / keep policy]
    E --> J[Apply null semantics per contract]
    G --> K[Accept, reject, or process as a value]
    H --> L[Validate and use value]
~~~

## 1. Four States to Distinguish

### 1.1. Missing value (absent / missing)

A property is missing when it does not appear in the input structure. Example:

~~~json
{
  "name": "worker-a"
}
~~~

The object has field `name` but no field `replicas`. This differs from field `replicas` being present with value null, 0, or another number.

Missing values are typically used to indicate:

- The sender did not supply this information.
- The sender wants the system to use the default value.
- The sender does not intend to modify this field in a partial update.
- The field only applies in certain versions or configuration modes.

The exact meaning must be specified in the schema or API contract. Never assume every missing field should receive a default; in update APIs, a missing field usually means "leave unchanged."

### 1.2. Null (explicit null value)

Null is a special value represented explicitly in many data formats. It typically denotes:

- No value.
- Unknown or undetermined value.
- Value has been cleared/deleted.
- Not applicable in the current context.

These meanings differ in business logic. A `middleName` field may be null because the person did not provide a middle name; `expiresAt` may be null because no expiration is set; whereas a null `password` may be rejected outright.

Because null has multiple interpretations, the schema must state which fields are nullable and what null means. Avoid using null as a catch-all substitute for every kind of missing data.

### 1.3. Empty

Empty is a value that is present yet contains no elements or content. Depending on data type, empty can be:

| Type | Empty example | Common meaning |
|---|---|---|
| String | empty string | Zero-length string |
| List/Array | `[]` | Collection with zero elements |
| Object/Map | `{}` | Structure with zero properties |
| Set | `emptySet()` | Set with zero elements |
| Optional | `Optional.empty()` | No wrapped value |

An empty collection is not the same as a missing collection. In an access-permissions configuration, an empty list for `roles` may mean removing all roles; omitting `roles` may mean keeping existing roles or applying default roles.

A space-only string such as `"   "` is not an empty string in the zero-length sense, yet may be treated as **blank** (whitespace-only) under application rules. Empty strings, space-only strings, and null must be handled according to an explicit policy.

### 1.4. Default value

A default value is the value chosen by the system when a user does not provide a value under defined rules. Example:

~~~yaml
server:
  port: 8080
  timeoutSeconds: 30
~~~

If configuration omits `timeoutSeconds`, the application may use 30 seconds. However, defaults can be applied at many layers: schema, application, framework, API server, or database. Identify which layer has authority and when defaults apply.

Default is not an independent input state like null or an empty string; it is **the outcome of a policy** when processing input states. For instance, an omitted field may trigger a default, whereas explicit null may be rejected or mean clearing the value.

## 2. Quick Comparison Table

| State | Property present? | Value provided? | Can trigger default? |
|---|---:|---:|---|
| Absent / missing | No | No | Often yes, depending on contract |
| Explicit null | Yes | Yes, value null | Only if policy specifies |
| Empty string | Yes | Yes | Usually not automatically |
| Empty list | Yes | Yes | Usually not automatically |
| Empty object | Yes | Yes | Usually not automatically |
| Concrete value | Yes | Yes | No |
| Default applied | Yes, in effective state | Yes | Result of defaulting |

Note that "Value provided?" in the table means the field appeared in the payload; for null, the supplied value is null. Some frameworks discard presence information during deserialization, so the application layer can no longer distinguish absent from explicit null.

## 3. Distinguishing in JSON

JSON supports null, string, number, boolean, array, and object. JSON has no `undefined` literal and no dedicated syntax for "absent": an absent property simply does not appear in the object.

Four examples:

~~~json
{}
{"timeout": null}
{"timeout": ""}
{"timeout": 30}
~~~

They represent, respectively:

1. No `timeout` property.
2. A `timeout` property with value null.
3. A `timeout` property as an empty string.
4. A `timeout` property as the number 30.

An empty array and empty object are also valid JSON values:

~~~json
{
  "allowedOrigins": [],
  "metadata": {}
}
~~~

`allowedOrigins` is present with zero elements; `metadata` is present with zero child properties. They differ from omitting these two properties from the payload.

### Do not use truthy/falsy checks to detect presence

In JavaScript, `undefined`, `null`, empty string, `0`, and `false` are all falsy. Yet they do not share the same meaning. The code below erases the distinction among absent, null, empty string, 0, and false:

~~~javascript
if (!config.timeout) {
  config.timeout = 30;
}
~~~

If `timeout` equal to 0 means disabling timeout, this code still overwrites it with 30. If `false` is a valid option, it also gets overwritten.

To check whether a property exists directly on an object, use:

~~~javascript
if (Object.hasOwn(config, "timeout")) {
  // Property is present, even if value is null, "", 0, or false.
} else {
  // Property was not provided.
}
~~~

The `in` operator also checks properties inherited from the prototype; `Object.hasOwn` checks only direct properties of the object. For JSON parsed into plain objects, `Object.hasOwn` is usually better suited for checking sent fields.

`Object.hasOwn` has been available since ECMAScript 2022. For older JavaScript environments, `Object.prototype.hasOwnProperty.call(config, "timeout")` can be used to check direct properties.

### Distinguishing `undefined` and `null` in JavaScript

JavaScript has `undefined`, whereas JSON cannot directly represent that value:

~~~javascript
const a = {};
const b = { timeout: undefined };
const c = { timeout: null };

Object.hasOwn(a, "timeout"); // false
Object.hasOwn(b, "timeout"); // true
Object.hasOwn(c, "timeout"); // true

JSON.stringify(a); // "{}"
JSON.stringify(b); // "{}"
JSON.stringify(c); // "{\"timeout\":null}"
~~~

When stringifying an object, properties with value `undefined` are typically omitted, while properties with value `null` are retained. Thus, serializing a JavaScript object to JSON can lose the distinction between absent and an `undefined` property.

## 4. Distinguishing in YAML

YAML has multiple ways to represent null and empty strings. Example:

~~~yaml
defaults:
  # key "timeout" does not appear

explicitNull: null
alsoNull: ~
emptyString: ""
emptyList: []
emptyMap: {}
zero: 0
disabled: false
text: "null"
~~~

In the example:

- `defaults` has key `retries` but does not have key `timeout`.
- `explicitNull` and `alsoNull` have value null per YAML 1.2.
- `emptyString` is a string of length 0.
- `emptyList` is an empty list.
- `emptyMap` is an empty map.
- `zero` is the number 0.
- `disabled` is boolean false.
- `text` is the four-character string `null`, not null.

A key with nothing after the colon, such as `timeout:`, is typically interpreted by YAML parsers as null. To represent an empty string, write `timeout: ""` explicitly.

### Pay attention to YAML versions and parsers

YAML 1.1 and YAML 1.2 differ in how certain unquoted scalars are typed, such as `yes`, `no`, `on`, and `off`. Some libraries retain YAML 1.1-compatible behavior. Therefore, verify configurations with the actual parser your application uses; do not rely solely on how a human visually reads a string.

To reduce ambiguity:

- Use `null` or `~` when intentionally declaring null and supported by the chosen parser version.
- Use double-quoted empty strings (`""`) for empty string values.
- Use `[]` for empty lists.
- Use `{}` for empty maps.
- Quote strings that could be parsed as booleans, numbers, or null when you need to preserve string type.

## 5. Distinguishing in Java: `null`, `Optional`, and Defaults

Java has null for reference types, but no null value for primitives like `int`, `boolean`, or `long`. A primitive field in a DTO can lose information about whether the sender supplied the field.

~~~java
class ServerConfig {
    int timeoutSeconds;
    boolean enabled;
}
~~~

If a deserializer constructs a new object when the payload omits those two fields, they receive Java defaults: `timeoutSeconds` is 0, `enabled` is false. Afterward, code cannot tell whether the sender passed 0/false or omitted the fields.

Using wrapper types preserves nullability:

~~~java
class ServerConfig {
    Integer timeoutSeconds;
    Boolean enabled;
}
~~~

Yet wrappers alone still may not separate absent from explicit null: many libraries deserialize both as null. To distinguish them, you need a presence-preserving mechanism, such as:

- A binding API providing `hasField` flags.
- A DTO storing `isPresent` separately.
- A `FieldUpdate<T>` wrapper with explicit states.
- A JSON tree/node API prior to converting to domain objects.
- JSON Patch or an update format with explicit presence semantics.

### `Map.get` and `containsKey`

With Java `Map`, `get(key)` can return null both when a key is absent and when the key exists mapped to null (if the map permits nulls). Use `containsKey` to distinguish:

~~~java
Map<String, Object> config = new HashMap<>();
config.put("timeout", null);

boolean present = config.containsKey("timeout"); // true
Object value = config.get("timeout");             // null

boolean missing = !config.containsKey("retries");
~~~

`getOrDefault` only uses the default when the key has no mapping; if the key is present and mapped to null, the result is still null:

~~~java
config.put("timeout", null);

Object timeout = config.getOrDefault("timeout", 30); // null
Object retries = config.getOrDefault("retries", 3);  // 3
~~~

This is an important distinction when implementing dynamic configuration.

### `Optional` does not preserve all three states by itself

`Optional<T>` expresses value present or value absent. It works well for potentially absent results, yet an `Optional.empty()` does not by itself tell whether a JSON field was omitted or explicitly sent as null. Many deserializers collapse both into the same state.

Do not rely on `Optional<T>` alone to represent PATCH updates if business logic must separate "leave unchanged" from "clear value." A type with separate presence tracking is required.

### Three-state model for updates

An update model typically needs three states:

1. **Absent:** no change requested for the field.
2. **Set(value):** set the field to a specific value; the value may be an empty string or 0 if permitted.
3. **Clear:** clear the value or set null per contract.

This can be modeled with a Java type:

~~~java
public final class FieldUpdate<T> {
    public enum Kind { ABSENT, SET, CLEAR }

    private final Kind kind;
    private final T value;

    private FieldUpdate(Kind kind, T value) {
        this.kind = kind;
        this.value = value;
    }

    public static <T> FieldUpdate<T> absent() {
        return new FieldUpdate<>(Kind.ABSENT, null);
    }

    public static <T> FieldUpdate<T> set(T value) {
        return new FieldUpdate<>(Kind.SET, Objects.requireNonNull(value));
    }

    public static <T> FieldUpdate<T> clear() {
        return new FieldUpdate<>(Kind.CLEAR, null);
    }

    public Kind kind() { return kind; }
    public T value() { return value; }
}
~~~

This is a conceptual example; add validation and access restrictions per project requirements. When applying:

~~~java
import java.util.Objects;

switch (update.kind()) {
    case ABSENT -> { /* Keep the current value. */ }
    case SET -> current.setValue(update.value());
    case CLEAR -> current.setValue(null);
}
~~~

If the field is non-nullable, `CLEAR` should be rejected rather than silently converted to a default. With Java 17+, states can be modeled using sealed interfaces and records so the compiler verifies exhaustiveness of branches.

The three states above suit contracts that treat `CLEAR` as setting null or removing the value with the same meaning. If the system distinguishes **removing a property from an object** from **keeping the property with explicit null**, add a separate state such as `REMOVE` alongside `ABSENT`, `SET`, and `SET_NULL`. The data model must preserve every distinction that the API or persistence layer must maintain.

## 6. Null in SQL and Databases

SQL has NULL, but its semantics are not like an empty string or the number 0. NULL usually denotes an unknown or missing value. Consequently, ordinary equality comparisons against null do not yield true/false like comparing two known values.

~~~sql
SELECT *
FROM users
WHERE middle_name = NULL;
~~~

The query above does not find rows with null `middle_name` as authors often expect. You must use:

~~~sql
SELECT *
FROM users
WHERE middle_name IS NULL;
~~~

SQL uses **three-valued logic**: conditions can evaluate to TRUE, FALSE, or UNKNOWN. Example:

| Expression | Result |
|---|---|
| NULL = NULL | UNKNOWN |
| NULL <> 5 | UNKNOWN |
| NOT (NULL = 5) | UNKNOWN |
| NULL IS NULL | TRUE |
| NULL IS NOT NULL | FALSE |

In WHERE, only rows where the condition evaluates to TRUE are kept; both FALSE and UNKNOWN are filtered out. Thus, `NOT (column = 5)` also excludes rows where `column IS NULL`. To retrieve both values different from 5 and nulls, write the condition explicitly:

~~~sql
WHERE column <> 5 OR column IS NULL
~~~

### Empty strings in SQL

In most database management systems, an empty string differs from NULL. However, Oracle Database treats zero-length character strings as NULL in many SQL contexts. This can cause behavioral differences when migrating an application from PostgreSQL/MySQL to Oracle.

Never assume all databases share identical semantics for empty strings, NULL, unique constraints, or comparisons. Check the documentation and behavior of your target database.

### Defaults in INSERT and UPDATE

Database column defaults typically apply when an INSERT statement omits the column or uses the DEFAULT keyword, depending on the DBMS. Sending explicit NULL usually means storing null and may violate NOT NULL; it does not automatically trigger the default.

~~~sql
CREATE TABLE jobs (
    id BIGINT PRIMARY KEY,
    retry_limit INTEGER DEFAULT 3
);

INSERT INTO jobs (id) VALUES (1);                 -- retry_limit uses default 3
INSERT INTO jobs (id, retry_limit) VALUES (2, 0); -- stores value 0
INSERT INTO jobs (id, retry_limit) VALUES (3, NULL); -- null if column allows
~~~

To overwrite an old value with the default during UPDATE, use database-appropriate syntax or explicitly supply the default value. Do not assume NULL means "use the default."

## 7. Update APIs: PUT, PATCH, and the Meaning of Absent/Null

APIs must clearly specify what absent and `null` mean. Two common HTTP methods are PUT and PATCH:

- **PUT** typically replaces the entire resource representation according to the API contract. If a field is omitted, the server may treat it as absent from the new representation and apply corresponding validation/defaults.
- **PATCH** partially updates a resource. An omitted field usually means leaving that field unchanged; explicit `null` may mean deleting or setting `null`, depending on the patch format.

Never infer semantics solely from the HTTP method; read the API contract and payload media type.

### JSON Merge Patch

JSON Merge Patch (RFC 7396) uses a JSON object to describe updates:

~~~json
{
  "displayName": "An",
  "middleName": null,
  "tags": []
}
~~~

In JSON Merge Patch:

- Omitted field: keep the corresponding field in the target unchanged.
- Field with value `null`: delete that member from the target object.
- Field with non-null value: replace or merge according to format rules.
- Arrays are replaced as a whole value; an empty list sets the array to empty.
- Nested objects are merged recursively; an empty object does not automatically delete existing child properties.

Therefore, Merge Patch uses `null` as a member-deletion directive, not as a way to set a property to explicit `null` in all cases. If an API needs to store `null` as an actual value, choose another update representation or define a separate contract.

### JSON Patch

JSON Patch (RFC 6902) describes explicit operations:

~~~json
[
  {"op": "remove", "path": "/middleName"},
  {"op": "replace", "path": "/displayName", "value": "An"},
  {"op": "replace", "path": "/nickname", "value": null}
]
~~~

`remove` deletes the property; `replace` with value `null` sets the property to `null`. This separates deletion from explicit `null` values.

### Clear API design

For every field, API documentation should state:

| Case | Behavior |
|---|---|
| Missing | Keep unchanged, use default, or return error? |
| `null` | Delete, store `null`, inherit, or return error? |
| Empty string | Valid value, normalized to `null`, or rejected? |
| Empty list | Clear all elements or use default list? |
| Concrete value | Replace, merge, or append? |

Such a table prevents clients and servers from interpreting the same payload differently.

## 8. Defaults Can Come from Multiple Layers

In an application, defaults can be defined in many places:

1. **Schema defaults:** describe field default values under the data contract.
2. **Code defaults:** constructors, builders, or initialization logic assign values.
3. **Framework defaults:** frameworks assign values automatically during configuration binding.
4. **API server defaults:** servers populate values before persisting resources.
5. **Database defaults:** columns have `DEFAULT` on insert per database rules.
6. **Environment-specific defaults:** values differing across development, staging, and production.

If multiple layers define defaults, establish precedence order. A common rule gives user explicit values priority over config files, config files over default environment variables, and application defaults last. Yet this is only one sample policy; each system must specify its own explicitly.

### Environment variables and empty strings

Environment variables are usually read as strings. Distinguish an unset variable from a variable set to an empty string. For example, `APP_REGION` unset differs from `APP_REGION` set to `""`. The environment-reading API must provide a presence check or return `null` when absent; only then should the application decide whether an empty string is valid or a misconfiguration.

Do not blindly apply `trim()` and empty checks to every variable: for some fields, whitespace may be a literal value; for others, whitespace-only should be rejected. Rules depend on type and data domain.

### Defaults in JSON Schema

JSON Schema has the `default` keyword to describe a suggested default value for a property. This keyword is an annotation; validation itself is not required to mutate the instance or insert that value into the payload. A validator or application may choose to implement a separate defaulting step, but never assume that merely declaring `default` in a schema automatically populates data.

This matters when multiple clients share a schema: one client might apply defaults automatically while another only validates. If defaults must actually be persisted, explicitly specify which component is responsible for materializing values.

### Example of merging multi-source configuration

Suppose an application retrieves configuration from:

- Code default: `timeout = 30`.
- Config file: `timeout = 45`.
- Environment variable: `APP_TIMEOUT = 60`.
- Command-line argument: `--timeout = 90`.

If precedence is `CLI > environment > file > code default`, the effective result is `90`. Merging should preserve provenance so operators know where values came from.

A configuration traceability table might include:

| Field | Value | Source | Explicit? |
|---|---:|---|---|
| `timeout` | 90 | CLI | Yes |
| `retries` | 3 | Code default | No |
| `region` | `ap-southeast-1` | Environment | Yes |

### Does `null` participate in precedence?

This decision must be made explicit. There are at least three common policies:

- **`null` treated as absent:** ignore `null` and take the value from a lower source.
- **`null` is an explicit value:** `null` blocks lower sources and is stored as a value.
- **`null` is a clear/delete directive:** erase any value supplied by a lower source.

No single policy fits every system. For example, for secrets, `null` may be disallowed; for `description`, `null` may clear the description; for environment variables, an empty string is usually a present value and should not automatically be treated as absent.

## 9. Defaulting and Validation Must Be Separate

Defaulting decides the effective value when no explicit value exists. Validation checks whether the chosen value is valid. These two should be separate steps:

1. Parse input data and preserve presence metadata.
2. Determine the authoritative source and apply precedence.
3. Apply defaults per policy where permitted.
4. Validate types, value domains, and cross-field constraints.
5. Produce an immutable effective configuration for the rest of the application.

For example, `timeoutSeconds` defaults to 30 and allows range 1 to 300:

| Input | Outcome |
|---|---|
| Absent | Use 30 |
| `null` | Reject if non-nullable |
| Empty string | Reject as not a valid integer |
| `0` | Reject as out of allowed range |
| `60` | Accept |
| `500` | Reject as exceeding limit |

Do not silently turn every invalid input into the default. Doing so masks configuration errors and makes the system behave differently from what the operator intended.

### Defaults must be safe

A default is the actual system behavior when users omit a setting. Choose defaults by safety principles:

- Bounded timeouts to prevent indefinitely hung requests.
- Bounded retries to avoid generating retry storms.
- Default access permissions following least privilege.
- Keep debug mode and public access disabled unless requested.
- Never use weak default secrets in real environments.
- Never choose an expensive or destructive value merely for deployment convenience.

Safe, well-documented defaults keep configuration concise while preserving predictable behavior.

## 10. Practical Case: Updating a Permission List

Suppose an API manages a user's `roles` list:

~~~json
{}
~~~

Omitting `roles`: keep the current list unchanged in a PATCH.

~~~json
{"roles": []}
~~~

Sending an empty list: remove all roles, if policy allows.

~~~json
{"roles": null}
~~~

Sending `null`: may be rejected because `roles` is a non-nullable collection, or may mean clearing all roles if the contract specifies.

~~~json
{"roles": ["reader", "editor"]}
~~~

Sending a new list: replace the list or merge per API contract.

If the backend uses:

~~~java
if (request.getRoles() == null || request.getRoles().isEmpty()) {
    user.setRoles(defaultRoles);
}
~~~

then even `roles: []` gets replaced with `defaultRoles`. This can make it impossible for users to remove all roles. To support full semantics, the backend must know whether the field was sent and handle empty lists separately.

## 11. Practical Case: Timeout Configuration

A service configuration might use:

| Input | Chosen interpretation |
|---|---|
| `timeoutMs` omitted | Use default 3000 ms |
| `timeoutMs` is `null` | Error because field is non-nullable |
| `timeoutMs` is empty string | Data type error |
| `timeoutMs` equals `0` | Disable timeout if contract permits; otherwise error |
| `timeoutMs` equals `5000` | 5-second timeout |

Do not assume `0` means "not provided." In many APIs, `0` means disable, unlimited, or execute immediately. Meaning must be documented and tested.

## 12. Immutable Configuration and Value Provenance

After parsing, merging, and defaulting, build an **effective configuration** object containing full effective values that remains immutable throughout a processing unit. This keeps application components from independently interpreting absent/null/default in ad hoc ways.

Example:

~~~java
public record EffectiveServerConfig(
    int timeoutSeconds,
    int retryLimit,
    boolean enabled
) {}
~~~

The effective object can be free of `null` once all required fields are resolved and validated. If explaining why values were chosen is necessary, keep source metadata separately:

~~~java
public record ResolvedValue<T>(
    T value,
    String source,
    boolean explicitlyProvided
) {}
~~~

Not every application needs source metadata at runtime. Yet in multi-layer configuration systems, knowing whether a value came from CLI, environment, file, or default is invaluable when debugging.

## 13. Testing Presence, Null, Empty, and Defaults

Do not test only typical valid values. Each configuration field needs tests covering these states:

| Test case | What to verify |
|---|---|
| Field absent | Does it apply default or leave unchanged per contract? |
| Explicit `null` | Is it rejected, cleared, or stored as `null` per spec? |
| Empty string | Is it accepted, normalized, or rejected? |
| Whitespace-only string | Does it differ from an empty string? |
| Empty array/list | Does it genuinely clear elements or get treated as omitted? |
| Empty object/map | Does it mean empty config or no-op merge? |
| Zero | Is it a valid value or does it have special semantics? |
| `false` | Is it preserved or overwritten by a default? |
| Explicit default value | Is it distinguished from omission if required? |
| Multiple sources setting value | Is precedence applied consistently? |

### Client-server compatibility testing

For APIs, include contract tests verifying:

- Clients sending absent, `null`, empty, and concrete values produce expected payloads.
- Servers deserialize without losing required presence information.
- PATCH implements correct semantics for remove, replace, and merge.
- Responses reflect post-defaulting state per contract.
- Older clients still work when the server adds new fields with defaults.

### Round-trip testing

A useful test parses configuration, serializes it back, and parses it again. If the system must preserve explicit `null` or empty values, check whether round-tripping retains those states. Some serializers strip `null` or default-valued fields, losing presence information.

## 14. Common Confusions

| Confusion | Accurate understanding |
|---|---|
| Missing field and `null` are the same | Absent does not appear; `null` is an explicitly sent value. |
| Empty string is `null` | An empty string is a present string of length 0; `null` is a distinct value. |
| Empty list means no list sent | An empty list is a present collection containing zero elements. |
| `0` and `false` mean missing value | These can be valid values and must not be overwritten by defaults. |
| Defaults always replace `null` | Defaults usually apply when absent; `null` needs its own policy. |
| Java primitives track whether a field was sent | Primitives have built-in defaults and usually lose presence information. |
| `Optional` distinguishes absent from explicit `null` | `Optional` usually only represents value present/absent; use a presence wrapper if needed. |
| SQL `column = NULL` finds nulls | Use `IS NULL`; comparing with `NULL` yields `UNKNOWN`. |
| PATCH always treats `null` as delete | Semantics depend on format; JSON Merge Patch and JSON Patch behave differently. |
| Database defaults always run when sending `null` | Usually applies only when omitting the column or specifying `DEFAULT`; explicit `NULL` is a distinct value. |

## 15. Self-Check Questions

A notification configuration API has fields `senderName`, `replyTo`, and `recipients`. The contract specifies:

- `senderName` omitted uses default name; `null` is rejected; empty string is rejected.
- `replyTo` omitted keeps unchanged; `null` means delete; empty string is rejected.
- `recipients` omitted keeps unchanged; empty list means remove all; `null` is rejected.

Determine the outcome of the following payloads in a PATCH:

~~~json
{}
{"senderName": null}
{"replyTo": null}
{"recipients": []}
{"senderName": "", "recipients": ["a@example.com"]}
~~~

Then reflect on:

- Why can't a single truthy/falsy check be used for all three fields?
- How many states can a Java DTO using primitives or wrappers preserve?
- If the backend accepts JSON Merge Patch, how is `replyTo: null` interpreted?
- If a field must be set to explicit `null` instead of deleted, which patch format should be chosen?
- If defaults appear in config files, environment, and code, how do you know which source wins?
- When serializing responses, should `null` fields or default-valued fields be omitted? How does that affect clients?

When absent, explicit `null`, empty, and default are cleanly distinguished, you can design schemas, APIs, and configurations with clear semantics. This prevents accidental overwrites, unintended deletions, mistimed defaults, and loss of sender intent. It is an essential part of declarative programming: describing the target state must accurately preserve the meaning of every input value.
