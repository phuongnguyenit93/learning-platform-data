# Nested Maps, Collections, and JSON Value Types

## Lesson Objectives

When a Java application uses **Spring Vault** to read secrets from HashiCorp Vault via `VaultTemplate` or `VaultOperations`, the returned value is often more than a single string. A secret can contain nested objects, lists of servers, feature flags, integers, decimal numbers, or `null`. The application must understand how **JSON** types appear inside `Map<String, Object>` before using them in business logic.

This lesson belongs to the **Data Mapping** chapter. After completing it, you will be able to:

1. Identify objects, arrays, strings, numbers, booleans, and null in Vault data.
2. Traverse nested `Map` structures and object collections without relying on unsafe generic casts.
3. Distinguish the `data` section of a Vault response from JSON `data` fields produced by a secrets engine, especially in KV v2.
4. Validate missing fields, wrong types, out-of-range numbers, and empty collections before constructing Java configuration objects.
5. Choose between accessing `Map<String, Object>` and mapping into a typed DTO while avoiding secret leaks in logs and error messages.

> **Assumptions:** The application is already configured to connect to Vault using Spring Vault and authenticates appropriately for its workload (such as AppRole or Kubernetes); the Vault policy grants read access to the paths used in the examples. This lesson focuses on data mapping. Authorization, token/lease lifecycle, Transit encryption, PKI, monitoring, and integration testing follow separate workflows within the Spring Vault curriculum.

## 1. A Secret Can Be a Complex JSON Structure

Suppose an order service stores a secret at the logical path `checkout/runtime` in a KV v2 mount named `secret`. The **business data** portion of the secret is:

```json
{
  "service": "checkout",
  "enabled": true,
  "maxConnections": 20,
  "samplingRate": 0.75,
  "apiToken": "<secret-value>",
  "retryPolicy": {
    "maxAttempts": 3,
    "backoffMillis": 250
  },
  "regions": ["ap-southeast-1", "eu-west-1"],
  "targets": [
    { "id": "primary", "url": "https://primary.internal.example", "weight": 80 },
    { "id": "backup", "url": "https://backup.internal.example", "weight": 20 }
  ],
  "description": null
}
```

This is **valid JSON** and intentionally includes several types:

- `service`, `apiToken`: strings (`string`), where `apiToken` is sensitive data.
- `enabled`: boolean value (`boolean`).
- `maxConnections`: an integer from a business standpoint; `samplingRate`: a decimal from a business standpoint. Both belong to the JSON `number` type.
- `retryPolicy`: object, which can become a `Map` inside another `Map`.
- `regions`: array of strings, typically represented as a `List` when reading untyped data.
- `targets`: array of objects, typically represented as a `List` containing `Map` instances.
- `description`: JSON `null`. The field exists with a null value, which differs from the field being absent.

Diagram of this data section:

```text
Map<String, Object> data
├── "service"         → String
├── "enabled"         → Boolean
├── "maxConnections"  → Number
├── "samplingRate"    → Number
├── "apiToken"        → String (secret)
├── "retryPolicy"     → Map
│   ├── "maxAttempts"   → Number
│   └── "backoffMillis" → Number
├── "regions"         → List
│   ├── String
│   └── String
├── "targets"         → List
│   ├── Map { id, url, weight }
│   └── Map { id, url, weight }
└── "description"     → null
```

Not every secret has this structure. Vault allows secrets engines to return different payloads; your program must rely on the data contract of the **specific endpoint and path**.

## 2. How Are JSON Types Represented in Java?

JSON defines six value categories: `object`, `array`, `string`, `number`, `boolean`, and `null`. When Spring Vault reads data without mapping it into a DTO, values are converted into corresponding Java objects according to the client's JSON conversion mechanism.

| JSON Value | Common Java Type for Untyped Data | What to Check |
|---|---|---|
| `{ "key": "value" }` | `Map<String, Object>` or a compatible `Map` | Keys are strings; values must be validated recursively at each level |
| `["a", "b"]` | `List<?>` with `String` elements | Element type, count, order |
| `[{"id": 1}]` | `List<?>` with `Map` elements | Do not assume every element is `Map<String, Object>` |
| `"hello"` | `String` | Blank/empty values, format, length limits |
| `12` | A subclass of `Number`, commonly `Integer` or `Long` | Do not hard-cast to `Integer`; check range |
| `1.25` | A subclass of `Number`, possibly `Double`/`BigDecimal` depending on configuration | Precision and rounding rules |
| `true`, `false` | `Boolean` | Do not treat the string `"true"` as a Boolean unless a conversion rule is explicitly defined |
| `null` | `null` | Distinguish a null value from a missing key |

The concrete Java classes for `Map`, `List`, and `Number` depend on the library and deserialization settings; **do not build business logic around implementation class names**, such as assuming every array is always an `ArrayList` or every integer is always an `Integer`.

### 2.1. JSON Has No Dedicated Date/Time or Binary Type

A value like `"2026-11-25T08:00:00Z"` is still just a **JSON string**. If business logic requires a timestamp, parse the `String` into an `Instant`, handling formatting and time zone errors in the Java layer. Similarly, binary data is typically encoded as a string following an agreed convention, such as Base64; **do not** assume every string is a byte array.

### 2.2. JSON Numbers Do Not Imply a Fixed Java Numeric Type

`0.75`, `75`, and `7.5e1` are all JSON numbers. Whether a converter returns `Integer`, `Long`, `Double`, or `BigDecimal` is a decoding and configuration detail. Therefore, the following code is unsafe:

```java
Integer maxConnections = (Integer) data.get("maxConnections");
```

If the actual value is a `Long`, the cast throws `ClassCastException` even though the data is a valid integer. Check with `instanceof Number`, then convert with rules for value range and fractional parts. For monetary amounts or values requiring exact precision, design the representation and converter properly from the deserialization step; converting a `Double` that has already lost precision into a `BigDecimal` does not recover lost digits.

## 3. Extracting the Right Business Data from Spring Vault

**Two nesting layers are easy to confuse:** (1) the response payload returned by Vault; (2) the object/array structure inside the secret. For KV v2, there is also an engine-defined `data` layer.

### 3.1. Calling the KV v2 API via `VaultKeyValueOperations`

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponse response = kv.get("checkout/runtime");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Checkout configuration not found");
}

Map<String, Object> data = response.getRequiredData();
Object retryPolicy = data.get("retryPolicy"); // Object, not yet a typed Map
Object targets = data.get("targets");         // Object, not yet a typed List
```

`vaultOperations` in the example is a `VaultOperations` instance provided to the application via dependency injection. Using `opsForKeyValue("secret", KV_2)` lets Spring Vault handle KV v2 path and data structure differences; `"checkout/runtime"` is the **logical path relative to the mount**.

With this reading approach, `data` directly contains the secret's `retryPolicy` and `targets`. Note that `getData()` may return `null`, whereas `getRequiredData()` throws `IllegalStateException` if `data` is `null`; neither replaces checking `response == null`.

### 3.2. When Reading a KV v2 Endpoint Directly with `VaultOperations.read(...)`

The KV v2 API path includes an extra `data/` segment. If read directly:

```java
VaultResponse raw = vaultOperations.read("secret/data/checkout/runtime");
```

the abbreviated JSON response structure is:

```json
{
  "data": {
    "data": {
      "retryPolicy": { "maxAttempts": 3, "backoffMillis": 250 },
      "regions": ["ap-southeast-1", "eu-west-1"]
    },
    "metadata": {
      "version": 4
    }
  }
}
```

Here `raw.getData()` points to an object containing **KV v2's `data` and `metadata`**; you must retrieve `raw.getData().get("data")` to reach the business object. `metadata.version` is version metadata provided by KV v2, not a business property like `retryPolicy.maxAttempts`. Do not confuse it with other envelope metadata fields on `VaultResponseSupport`.

Prefer `VaultKeyValueOperations` for standard KV reads to avoid manually prepending `data/` to paths and unwrapping envelope layers. Read directly only when you truly need to work with a specific endpoint's response format and already understand its structure.

## 4. Safely Traversing Nested `Map` Structures

After reading `Map<String, Object> data`, the shortest way to get the retry count is:

```java
Object retry = data.get("retryPolicy");
```

However, `retry` still has type `Object`. Common unsafe code looks like this:

```java
@SuppressWarnings("unchecked")
Map<String, Object> retryMap =
        (Map<String, Object>) data.get("retryPolicy");

int attempts = (Integer) retryMap.get("maxAttempts");
```

This snippet compiles, but **generic casting cannot verify key/value types at runtime**. It can fail if `retryPolicy` is `null`, not an object, or if `maxAttempts` is not an `Integer`.

A small helper checks that a value is an object and validates each key:

```java
import java.util.LinkedHashMap;
import java.util.Map;

static Map<String, Object> requireObject(Object value, String field) {
    if (!(value instanceof Map<?, ?> raw)) {
        throw new IllegalArgumentException(field + " must be a JSON object");
    }

    Map<String, Object> result = new LinkedHashMap<>();
    for (Map.Entry<?, ?> entry : raw.entrySet()) {
        if (!(entry.getKey() instanceof String key)) {
            throw new IllegalArgumentException(field + " contains a non-string key");
        }
        result.put(key, entry.getValue());
    }
    return result;
}
```

Using that helper to read a nested object:

```java
Map<String, Object> retry =
        requireObject(data.get("retryPolicy"), "retryPolicy");

Object attemptsValue = retry.get("maxAttempts");
if (!(attemptsValue instanceof Number number)) {
    throw new IllegalArgumentException("retryPolicy.maxAttempts must be a number");
}
```

`requireObject` copies key/value pairs into a new map and checks key types without an unchecked cast. It does **not** validate every value, so each value still needs to be validated where used. `LinkedHashMap` here is simply an implementation choice for storing the result; field ordering in a JSON object is not a reliable business contract.

When data has multiple levels, build an explicit traversal path:

```text
data
  └── retryPolicy             (check: Map)
       └── maxAttempts        (check: Number → positive integer)
```

Error messages should clearly state the **field name and expected type**, such as `retryPolicy.maxAttempts must be a positive integer`; do not attach raw `data` or secret values to the exception.

## 5. Collections: String Arrays, Object Arrays, and Mixed Arrays

JSON arrays are allowed to hold heterogeneous types. However, if the application expects a list of region names or a list of servers, you must verify that every element conforms to the schema.

### 5.1. String Lists

Example `regions`:

```json
"regions": ["ap-southeast-1", "eu-west-1"]
```

Helper to read a string collection:

```java
import java.util.ArrayList;
import java.util.List;

static List<String> requireStrings(Object value, String field) {
    if (!(value instanceof List<?> raw)) {
        throw new IllegalArgumentException(field + " must be a JSON array");
    }

    List<String> result = new ArrayList<>();
    for (int index = 0; index < raw.size(); index++) {
        Object element = raw.get(index);
        if (!(element instanceof String item) || item.isBlank()) {
            throw new IllegalArgumentException(
                    field + "[" + index + "] must be a non-empty string");
        }
        result.add(item);
    }
    return List.copyOf(result);
}
```

`List<?>` lets you verify the **collection structure** without assuming the element type yet. The loop validates each element before constructing a `List<String>`. This helper accepts an empty list; if the system requires at least one region, validate separately with `regions.isEmpty()`.

### 5.2. Object Lists

For `targets` containing two objects:

```java
static List<Map<String, Object>> requireObjects(Object value, String field) {
    if (!(value instanceof List<?> raw)) {
        throw new IllegalArgumentException(field + " must be a JSON array");
    }

    List<Map<String, Object>> result = new ArrayList<>();
    for (int index = 0; index < raw.size(); index++) {
        result.add(requireObject(raw.get(index), field + "[" + index + "]"));
    }
    return List.copyOf(result);
}
```

Usage:

```java
List<Map<String, Object>> targets =
        requireObjects(data.get("targets"), "targets");

for (int index = 0; index < targets.size(); index++) {
    Map<String, Object> target = targets.get(index);
    Object id = target.get("id");
    Object url = target.get("url");
    Object weight = target.get("weight");
    // Validate id and url are String; weight is an integer within the allowed range.
}
```

If the actual array is `[{}, "unexpected", {}]`, the helper rejects `targets[1]` immediately instead of assuming it is an object and triggering a `ClassCastException` elsewhere.

### 5.3. Why Not Cast Directly to `List<Map<String, Object>>`?

Casts like the following appear frequently:

```java
@SuppressWarnings("unchecked")
List<Map<String, Object>> targets =
        (List<Map<String, Object>>) data.get("targets");
```

In Java, generics are erased at runtime (*type erasure*). The cast only checks whether the object is a `List`, not whether every element is a `Map<String, Object>`. The result can give the illusion of being "typed" even when the inner data is invalid. The proper approach is to iterate over `List<?>`, validate each element, and then construct a typed collection as shown above.

### 5.4. Mixed Arrays and `null` Elements

JSON allows:

```json
{
  "mixed": ["a", 12, true, null, { "k": "v" }],
  "nullableTargets": [null, { "id": "primary" }]
}
```

This is valid JSON, but that does not make it valid under your **business schema**. If `targets` must contain complete objects, a `null` or string must raise an error. If the data genuinely allows null elements or multiple variants, define each case explicitly (such as a union type or a structure with a discriminating `type` field) rather than silently skipping unrecognized elements.

## 6. Numbers, Booleans, Nulls, and Common Conversion Pitfalls

### 6.1. Integer Conversion with Range Validation

Calling `Number.intValue()` directly can truncate fractional parts or overflow. For example, `3.9` becomes `3`, and a very large number wraps into a different integer. For fields declared as **integers**, converting via `BigDecimal` and calling `intValueExact()` rejects non-integer values and values outside the `int` range:

```java
import java.math.BigDecimal;
import java.util.Map;

static int requireInt(Map<String, Object> object, String field) {
    Object value = object.get(field);
    if (!(value instanceof Number number)) {
        throw new IllegalArgumentException(field + " must be a JSON number");
    }

    try {
        return new BigDecimal(number.toString()).intValueExact();
    } catch (NumberFormatException | ArithmeticException ex) {
        throw new IllegalArgumentException(
                field + " must be an integer within int range", ex);
    }
}
```

This checks the **already-deserialized Java value**. It does not guarantee preservation of the literal JSON number representation if the decoder previously rounded or lost precision. For financially sensitive numbers, choose precision-preserving types and deserialization rules from the start; do not use `double` for money.

After confirming the value is an integer, check domain constraints:

```java
int maxConnections = requireInt(data, "maxConnections");
if (maxConnections <= 0) {
    throw new IllegalArgumentException("maxConnections must be greater than 0");
}

Map<String, Object> retry =
        requireObject(data.get("retryPolicy"), "retryPolicy");
int maxAttempts = requireInt(retry, "maxAttempts");
if (maxAttempts < 1 || maxAttempts > 10) {
    throw new IllegalArgumentException("retryPolicy.maxAttempts is out of range");
}
```

The `requireInt` helper takes the **key name in the current Map** (`maxAttempts`). When you want error messages to include the full path `retryPolicy.maxAttempts`, you can extend the helper with an extra `path` parameter solely for reporting; do not use the full path as the key in the nested Map.

### 6.2. Booleans Are Not Implicitly Converted from Strings

```java
Object enabledValue = data.get("enabled");
if (!(enabledValue instanceof Boolean enabled)) {
    throw new IllegalArgumentException("enabled must be true or false");
}
```

The JSON value `true` deserializes as `Boolean.TRUE`, whereas JSON `"true"` is a **String**. Avoid silently calling `Boolean.parseBoolean(String.valueOf(value))` when reading required secrets, because any string other than `"true"` turns into `false` and masks configuration mistakes.

### 6.3. Distinguishing Missing Keys, Null Keys, and Empty Collections

```java
if (!data.containsKey("description")) {
    // The description field is absent from the object.
} else if (data.get("description") == null) {
    // The field is present and holds JSON null.
} else if (data.get("description") instanceof String description) {
    // The field holds a string; continue validating required constraints.
} else {
    throw new IllegalArgumentException("description must be a string or null");
}
```

The states `missing field`, `null value`, `empty string`, and `empty list` can carry distinct business meanings:

| State | Example | Question to Decide |
|---|---|---|
| Key does not exist | `{}` | Is it allowed to omit the field and fall back to a default? |
| Key has a null value | `{ "description": null }` | Does this mean "intentionally cleared" or "not yet configured"? |
| Empty string | `{ "description": "" }` | Is an empty string a valid value? |
| Empty array | `{ "regions": [] }` | Can the service run with zero regions? |
| Array containing null | `{ "regions": [null] }` | Are null elements valid under the schema? |

Do not use `String.valueOf(data.get("apiToken"))` as a required-field check: for `null`, that expression produces the literal string `"null"`, which can easily be mistaken for a valid token. Java's `Map.of(...)` also forbids null keys and values, so when constructing test fixtures containing `null`, use `HashMap`/`LinkedHashMap` or an appropriate JSON fixture.

## 7. End-to-End Example: From `Map<String, Object>` to Typed Java Configuration

The following Java 17+ example combines the techniques above. The helpers `requireObject`, `requireStrings`, `requireObjects`, and `requireInt` shown in earlier sections are reused here; the code below demonstrates how to **structure the mapping flow** and validate the business schema.

```java
record RetryPolicy(int maxAttempts, int backoffMillis) {}

record Target(String id, String url, int weight) {}

record CheckoutSettings(
        String service,
        boolean enabled,
        int maxConnections,
        double samplingRate,
        String apiToken,
        RetryPolicy retryPolicy,
        List<String> regions,
        List<Target> targets
) {
    @Override
    public String toString() {
        // Prevent the record's auto-generated toString() from exposing apiToken in logs.
        return "CheckoutSettings[service=" + service + ", apiToken=<redacted>]";
    }
}

static String requireString(Map<String, Object> data, String key) {
    Object value = data.get(key);
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException(key + " must be a non-empty string");
    }
    return text;
}

static double requireRate(Map<String, Object> data, String key) {
    Object value = data.get(key);
    if (!(value instanceof Number number)) {
        throw new IllegalArgumentException(key + " must be a number");
    }
    double rate = number.doubleValue();
    if (!Double.isFinite(rate) || rate < 0.0 || rate > 1.0) {
        throw new IllegalArgumentException(key + " must be within [0, 1]");
    }
    return rate; // double is suitable for this illustrative rate, do not use for monetary amounts.
}

static CheckoutSettings mapCheckout(Map<String, Object> data) {
    String service = requireString(data, "service");
    String token = requireString(data, "apiToken");

    Object flag = data.get("enabled");
    if (!(flag instanceof Boolean enabled)) {
        throw new IllegalArgumentException("enabled must be a boolean");
    }

    int maxConnections = requireInt(data, "maxConnections");
    if (maxConnections <= 0) {
        throw new IllegalArgumentException("maxConnections must be greater than 0");
    }

    Map<String, Object> retry =
            requireObject(data.get("retryPolicy"), "retryPolicy");
    int maxAttempts = requireInt(retry, "maxAttempts");
    int backoffMillis = requireInt(retry, "backoffMillis");
    if (maxAttempts <= 0 || backoffMillis < 0) {
        throw new IllegalArgumentException("retryPolicy has invalid parameters");
    }

    List<String> regions = requireStrings(data.get("regions"), "regions");
    if (regions.isEmpty()) {
        throw new IllegalArgumentException("regions must not be empty");
    }

    List<Map<String, Object>> rawTargets =
            requireObjects(data.get("targets"), "targets");
    List<Target> targets = new ArrayList<>();
    for (Map<String, Object> raw : rawTargets) {
        String id = requireString(raw, "id");
        String url = requireString(raw, "url");
        int weight = requireInt(raw, "weight");
        if (weight < 0 || weight > 100) {
            throw new IllegalArgumentException("targets.weight is out of range");
        }
        targets.add(new Target(id, url, weight));
    }
    if (targets.isEmpty()) {
        throw new IllegalArgumentException("targets must not be empty");
    }

    return new CheckoutSettings(
            service,
            enabled,
            maxConnections,
            requireRate(data, "samplingRate"),
            token,
            new RetryPolicy(maxAttempts, backoffMillis),
            regions,
            List.copyOf(targets));
}
```

**Calling from a Vault integration component:**

```java
VaultResponse response = kv.get("checkout/runtime");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Missing checkout configuration");
}

CheckoutSettings settings = mapCheckout(response.getRequiredData());
// Pass settings only to components that actually need it; do not log records containing secrets.
```

In real projects, place the helpers and `mapCheckout` in the same class/service or an appropriate utility class, add the required Java imports, and validate additional business constraints: valid URL protocols, total target weight, duplicate `id` values, token length, and collection size limits. To avoid storing the same secret in multiple places, keep the data only within the required scope.

In the example, `samplingRate` is a technical ratio, so `double` is used. If a field represents monetary amounts, exchange rates, or data requiring digit-level precision, choose `BigDecimal` along with appropriate JSON mapping rules from the beginning.

## 8. When Should You Map Directly into a DTO?

With a stable schema, you can have Spring Vault convert data into a Java type immediately upon reading by using the `VaultKeyValueOperations.get(path, Class<T>)` overload:

```java
import org.springframework.vault.support.VaultResponseSupport;

VaultResponseSupport<CheckoutDto> response =
        kv.get("checkout/runtime", CheckoutDto.class);

if (response == null || response.getData() == null) {
    throw new IllegalStateException("Missing checkout configuration");
}

CheckoutDto dto = response.getRequiredData();
// Still need to validate dto and nested objects/lists.
```

In the snippet above, `CheckoutDto` is an application-**defined** data type with matching properties, such as `RetryPolicyDto retryPolicy`, `List<String> regions`, and `List<TargetDto> targets`. The DTO classes, constructors, accessors, and conversion rules must be compatible with the mapping mechanism configured for your Spring Vault/Java version.

| Option | When Suitable | Limitations to Remember |
|---|---|---|
| `VaultResponse` + traversing `Map` | Dynamic keys, generic adapters, scenario-dependent schema validation | Requires runtime validation of every value and generic collection |
| `VaultResponseSupport<CheckoutDto>` | Stable schema with a clear DTO | Successful mapping does not prove business constraints are satisfied |
| Nested DTOs and `List<TargetDto>` | Multi-level yet consistent JSON structure | Must handle missing fields, nulls, wrong types, and converter compatibility |
| `VaultVersionedKeyValueOperations` | Need to read/write specific versions in KV v2 | Version metadata is separate; do not arbitrarily mix it into business DTOs |

Note that `List<TargetDto>` inside a DTO can be described via the **property's type**; this differs from trying to cast an unvalidated `Object` directly into `List<Map<String, Object>>`. When JSON schemas evolve, manage configuration versioning and compatibility deliberately.

## 9. Error Handling and Mapping Tests

A mapping failure is not always a Vault failure. Separate three issue categories:

1. **Access errors:** workload authentication failure, policy denial, network/TLS outage, or endpoint error; handle via access status or the appropriate Spring Vault exception.
2. **Missing data:** `get(...)` returns `null`, or `response.getData()` has no value; report clearly that a required secret is missing.
3. **Schema mismatch:** valid JSON, but wrong value type, nested structure, or business constraint; report the field name and reason without exposing secret values.

Never treat HTTP 403 as an empty `Map`, substitute a default token, or swallow deserialization errors so the application continues running with an insecure configuration.

A test matrix you can use for `mapCheckout(...)` without calling a live Vault instance:

| Input Variant | Expected Result |
|---|---|
| All fields have valid types; `regions` and `targets` are valid | Returns `CheckoutSettings` with exact values |
| `retryPolicy` changed to string `"3"` | Rejected: `retryPolicy` must be an object |
| `retryPolicy.maxAttempts` equals `3.8` | Rejected because it is not an integer |
| `maxConnections` exceeds `int` bounds | Rejected without silent overflow |
| `regions` contains `17` or `null` | Rejected at the exact array index |
| `targets` contains a string instead of an object | Rejected at the exact element index |
| `apiToken` is missing or null | Rejected without printing the whole Map |
| `enabled` equals string `"false"` | Rejected: not a Boolean |
| `regions` is `[]` | Rejected per the example business constraint |
| `description` is missing or null | Depends on the data contract: acceptable if the field is optional |

Separating pure-Java mapping functions from Vault call sites makes it easy to unit-test nested data without credentials or a Vault server for every case. For integration tests, run Vault in an isolated environment to verify real KV v2 mounts, policies, and paths; use dummy secrets and never hardcode production credentials.

### Safety Rules When Observing Errors

- **Do not** log a `Map`, DTO, `VaultResponse`, or `List` if it could contain tokens, passwords, or private keys. A `record.toString()` can also print every field if not overridden.
- Validator error messages only need to state the schema path, expected type, and violated condition. Avoid writing sensitive mount/path names to public logs.
- If data is rotated, cached values or old DTOs in the JVM may still hold previous values; parsing JSON types correctly does not automatically manage rotation or leases.
- If an endpoint issues dynamic credentials, token/lease information belongs to the authentication and secret lifecycle; do not fold `lease_id` into business objects or confuse it with fields inside `data`.

## 10. Self-Check Practice

### Exercise 1 — Two-Level Map

Parse the following JSON into `Map<String, Object>` and write a function that extracts `connection.pool.maxSize` as a positive integer while failing if `pool` is changed into an array:

```json
{
  "connection": {
    "pool": {
      "minSize": 2,
      "maxSize": 12
    }
  }
}
```

**Hint:** Call `requireObject` sequentially for `connection` and `pool`, then `requireInt` for `maxSize`. Each step validates a single structural layer.

### Exercise 2 — Nested Collections

Given the object:

```json
{
  "servers": [
    { "host": "a.internal", "ports": [8080, 8443] },
    { "host": "b.internal", "ports": [8081] }
  ]
}
```

Write a function that constructs `List<Server>` with `Server(String host, List<Integer> ports)`. Validate that each `ports[i]` is an integer between 1 and 65535, and that `servers` is non-empty. Test with `"ports": [8080, "8443"]` to verify type error handling.

### Exercise 3 — Identifying the `data` Layer in KV v2

A developer calls `vaultOperations.read("secret/data/checkout/runtime")`, then reads `response.getData().get("retryPolicy")` and gets `null`. Explain why. State two ways to fix this, and indicate which approach avoids manually unwrapping KV v2's `data` layer.

**Suggested Answer:** When calling the KV v2 endpoint directly, `response.getData()` contains the engine's `data` and `metadata` fields. `retryPolicy` lives inside `response.getData().get("data")` and must be type-checked before further reading. The second approach is using `vaultOperations.opsForKeyValue("secret", KV_2).get("checkout/runtime")` to retrieve the business data directly.

## 11. Summary

- JSON objects typically map to `Map` and JSON arrays typically map to `List`, but each value must still be verified before use.
- Validate nested objects with `instanceof Map<?, ?>`; validate collections with `List<?>` and element-by-element inspection rather than unchecked generic casts.
- JSON numbers do not carry a fixed `Integer` or `Double` type; check integrality, range, and precision according to business rules.
- `null`, missing keys, empty strings, and empty arrays carry distinct meanings; define a clear schema for each field.
- KV v2 introduces an engine-generated `data` layer when calling endpoints directly. `VaultKeyValueOperations` reads by logical path and reduces unwrapping mistakes.
- Mapping to typed DTOs makes application code clearer, but it does not replace validation, access error handling, secret protection, or token/lease lifecycle management.

## References

- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1, KV v2, and versioned data operations.
- [Spring Vault — `VaultKeyValueOperations` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultKeyValueOperations.html): reading KV data as `VaultResponse` or via typed mapping.
- [Spring Vault — `VaultResponseSupport<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponseSupport.html): response wrapper and typed data payload.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data` and `metadata` structure of KV v2.
