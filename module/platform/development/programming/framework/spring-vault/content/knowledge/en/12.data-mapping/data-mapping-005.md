# Generic Types and Generics When Reading Responses

## Lesson Objectives

In **Spring Vault**, the same data-reading API for HashiCorp Vault can be used to fetch connection settings, service tokens, server lists, or other business data. Spring Vault provides generic response types such as `VaultResponseSupport<T>` and methods accepting `Class<T>` to map JSON payloads into a specified Java type.

However, Java generics have an important limitation: **type argument information can be erased at runtime (*type erasure*)**. Declaring `List<Route>` in source code does not by itself guarantee that data arriving from Vault is actually a list of `Route` objects. Application developers therefore need to understand the relationship between Vault responses, generic types, and JSON conversion mechanisms.

This lesson belongs to the **Data Mapping** chapter of the **SPRING_VAULT** module. After completing it, you will be able to:

1. Distinguish `VaultResponse`, `VaultResponseSupport<T>`, `T`, and `Class<T>` when calling Spring Vault APIs.
2. Write reusable generic KV read methods with response checks, and understand the guarantees and limits of the return type.
3. Understand why `Class<List<MyDto>>` cannot be created directly and avoid unsafe generic casts.
4. Map collections, nested objects, and `Map<String, List<T>>` using DTOs with generic properties or appropriate Jackson utilities.
5. Check for missing data, incompatible JSON types, out-of-range numbers, and invalid list elements.
6. Design integration boundaries and tests without exposing secrets in logs or error messages.

> **Scope:** The examples assume the Java application already has a configured `VaultOperations`/`VaultTemplate` connected to Vault and authenticating appropriately for its workload and policy. Content focuses on data types and generics when reading responses. Authentication, token/lease lifecycle, Transit encryption, PKI, error handling, observability, and integration testing remain related topics in the Spring Vault ecosystem, but are not solved merely by changing generic types.

## 1. From Vault JSON to Java Data Types

Suppose the application needs to read a secret at the logical path `services/reporting` in a KV v2 mount named `secret`. Its business payload has the following structure:

```json
{
  "username": "reporting-user",
  "password": "<secret-value>",
  "port": 5432,
  "enabled": true,
  "allowedRegions": ["ap-southeast-1", "eu-west-1"],
  "limits": {
    "dailyQueries": 1500,
    "maxConcurrent": 20
  }
}
```

When read without a predefined schema, these values typically appear inside `Map<String, Object>`:

```text
Vault KV v2 (JSON)
        │
        ▼
VaultResponse
        │ getData()
        ▼
Map<String, Object>
  ├── username       → String
  ├── password       → String
  ├── port           → Number
  ├── enabled        → Boolean
  ├── allowedRegions → List<?> 
  └── limits         → Map<?, ?>
```

With `Map<String, Object>`, Java only knows the compile-time value type is `Object`. Your program must check each value before using it. A typed DTO gives the rest of the application clearer field contracts:

```text
Vault KV v2 (JSON)
        │
        ▼
VaultResponseSupport<ReportingSecret>
        │ getData()
        ▼
ReportingSecret
  ├── username: String
  ├── password: String
  ├── port: Integer
  ├── enabled: Boolean
  ├── allowedRegions: List<String>
  └── limits: QueryLimits
```

**Core point:** generics strengthen the clarity of the *Java type contract*. They do not prove JSON data is complete, do not replace validation, and do not automatically manage Vault permissions, tokens, or leases.

### 1.1. Common JSON Shapes

| JSON | Typical Untyped Java Type | Candidate DTO Type |
|---|---|---|
| `"reporting-user"` | `String` | `String` |
| `5432` | `Number`, typically `Integer`/`Long` depending on converter | `Integer` or an appropriate numeric type |
| `true` | `Boolean` | `Boolean` |
| `["a", "b"]` | `List<?>` | `List<String>` |
| `{"dailyQueries":1500}` | `Map<?, ?>` | `QueryLimits` or `Map<String, Integer>` |
| `[{"id":"a"},{"id":"b"}]` | `List<?>` of `Map` objects | `List<Route>` |
| `null` | `null` | Nullable reference type or a structure handling missing data |

Do not assume a value is an `Integer` just because the JSON shows `5432`; converter configuration may produce another numeric type. For numbers requiring exact precision, define the deserialization mechanism properly from the start.

## 2. `VaultResponse` and `VaultResponseSupport<T>`

Spring Vault provides response types in the `org.springframework.vault.support` package:

```java
// Describes the type relationship; not code to redeclare in your application.
class VaultResponseSupport<T> {
    T getData(); // Illustrates the return type.
}

class VaultResponse
        extends VaultResponseSupport<Map<String, Object>> {
}
```

`VaultResponseSupport<T>` is the response class whose data payload has type `T`. `VaultResponse` is the specialized case where `T = Map<String, Object>`.

| Java Expression | Compile-Time Type | Meaning |
|---|---|---|
| `VaultResponse response` | `VaultResponse` | Response with Map-based data |
| `response.getData()` | `Map<String, Object>` | Unmapped business data payload |
| `VaultResponseSupport<ReportingSecret> typed` | `VaultResponseSupport<ReportingSecret>` | Response whose data type is `ReportingSecret` |
| `typed.getData()` | `ReportingSecret` | DTO instance created by the converter |
| `VaultResponseSupport<List<Route>>` | Represents a valid generic type in Java | Not enough on its own to conclude the current KV read API receives `List<Route>` type info |

`VaultResponseSupport<T>` also carries response envelope fields depending on the endpoint, such as request ID and lease information. Data inside `T` should represent only the business properties your application needs. Do not add `lease_id` or authentication fields to a secret DTO merely because they appear in raw responses.

### 2.1. When Data Is Absent

With the KV API, if a secret does not exist, a read call may return `null`. In addition, a response object may exist while `getData()` is still `null`. Handle both:

```java
VaultResponseSupport<ReportingSecret> response =
        kv.get("services/reporting", ReportingSecret.class);

if (response == null || response.getData() == null) {
    throw new IllegalStateException("Missing required reporting secret");
}

ReportingSecret secret = response.getRequiredData();
```

`getRequiredData()` requires the `data` payload of **an existing response** to be non-`null`; it does not guard calls when `response == null`. Regardless of whether you read into a `Map` or a DTO, the inner values must still be validated against your business contract.

## 3. Using `Class<T>` to Map a DTO via the KV API

For stable KV data, Spring Vault supports typed reads via `VaultKeyValueOperations.get(String path, Class<T> responseType)`. At the call site:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponseSupport<ReportingSecret> response =
        kv.get("services/reporting", ReportingSecret.class);
```

`vaultOperations` is a `VaultOperations` instance injected into the application component. `ReportingSecret.class` is a **`Class<ReportingSecret>`**: a runtime token describing the concrete Java type so the converter knows which DTO to instantiate.

Illustrative JavaBean DTO:

```java
import java.util.List;

public class ReportingSecret {

    private String username;
    private String password;
    private Integer port;
    private Boolean enabled;
    private List<String> allowedRegions;
    private QueryLimits limits;

    public ReportingSecret() {
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }

    public Integer getPort() {
        return port;
    }

    public void setPort(Integer port) {
        this.port = port;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public List<String> getAllowedRegions() {
        return allowedRegions;
    }

    public void setAllowedRegions(List<String> allowedRegions) {
        this.allowedRegions = allowedRegions;
    }

    public QueryLimits getLimits() {
        return limits;
    }

    public void setLimits(QueryLimits limits) {
        this.limits = limits;
    }

    public static class QueryLimits {

        private Integer dailyQueries;
        private Integer maxConcurrent;

        public QueryLimits() {
        }

        public Integer getDailyQueries() {
            return dailyQueries;
        }

        public void setDailyQueries(Integer dailyQueries) {
            this.dailyQueries = dailyQueries;
        }

        public Integer getMaxConcurrent() {
            return maxConcurrent;
        }

        public void setMaxConcurrent(Integer maxConcurrent) {
            this.maxConcurrent = maxConcurrent;
        }
    }
}
```

This DTO has a **concrete root type** `ReportingSecret.class`, yet still contains `List<String>` and a nested object internally. When the JSON converter inspects generic properties, it can use the type metadata declared on the DTO's fields to map elements. Exact capabilities depend on the client/converter and library versions, so verify with integration tests.

**Do not auto-log the DTO:** the JavaBean above does not auto-generate a `toString()` that prints secrets. If your project uses Lombok or Java `record`s that auto-generate `toString()`, prevent fields like `password` from appearing in logs.

## 4. Writing a Reusable Generic KV Reader

An adapter can share read logic across multiple DTOs:

```java
import java.util.Objects;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

public final class TypedKvReader {

    private final VaultKeyValueOperations kv;

    public TypedKvReader(VaultOperations operations) {
        this.kv = operations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public <T> T readRequired(String path, Class<T> type) {
        Objects.requireNonNull(path, "path");
        Objects.requireNonNull(type, "type");

        VaultResponseSupport<T> response = kv.get(path, type);

        if (response == null || response.getData() == null) {
            // Do not include secret data in error messages.
            throw new IllegalStateException(
                    "Secret or required payload not found");
        }

        return response.getRequiredData();
    }
}
```

Usage:

```java
TypedKvReader reader = new TypedKvReader(vaultOperations);

ReportingSecret reporting =
        reader.readRequired("services/reporting", ReportingSecret.class);

DatabaseSecret database =
        reader.readRequired("services/database", DatabaseSecret.class);
```

`DatabaseSecret` is another application-defined DTO used to demonstrate reuse. `ReportingSecret` and `DatabaseSecret` do not need a shared superclass just to be read from Vault; the generic type parameter `T` allows the method to accept any matching `Class<T>`.

Signature breakdown:

```java
public <T> T readRequired(String path, Class<T> type)
```

- `<T>` before the return type declares a **method-level type parameter**.
- `Class<T> type` passes runtime type information (e.g., `ReportingSecret.class`).
- `T` in the return position tells the compiler the result has that DTO type.
- `VaultResponseSupport<T>` preserves the type link between `Class<T>` and `getData()`.
- The returned value is **not yet validated**; the converter may produce a DTO with null fields, out-of-range numbers, or invalid business structure.

If someone writes:

```java
Object value = reader.readRequired(
        "services/reporting", ReportingSecret.class);
```

the code compiles, but the caller discards the benefits of the `ReportingSecret` type. Conversely, you cannot accidentally assign the result of `Class<ReportingSecret>` to `DatabaseSecret` without a compile-time type error.

### 4.1. Generic Utility with Per-DTO Validation

To keep invalid data from escaping the adapter, you can accept a validator:

```java
import java.util.Objects;
import java.util.function.Consumer;

public <T> T readChecked(
        String path,
        Class<T> type,
        Consumer<? super T> validator) {

    Objects.requireNonNull(validator, "validator");
    T value = readRequired(path, type);
    validator.accept(value);
    return value;
}
```

Place this method **inside the same `TypedKvReader` class** where `readRequired` lives. Example:

```java
ReportingSecret reporting = reader.readChecked(
        "services/reporting",
        ReportingSecret.class,
        secret -> {
            if (secret.getUsername() == null
                    || secret.getUsername().isBlank()) {
                throw new IllegalArgumentException(
                        "username is required");
            }
            if (secret.getPassword() == null
                    || secret.getPassword().isBlank()) {
                throw new IllegalArgumentException(
                        "password is required");
            }
        });
```

The validator above checks two essential fields to illustrate the API. Production applications should also validate port bounds `1..65535`, allowed regions, query limits, and other constraints. Generic helpers should **reuse the reading mechanism**, while each schema needs a dedicated validator.

### 4.2. Should the Adapter Return `VaultResponseSupport<T>` or Just `T`?

| Adapter Return Type | When Suitable | Notes |
|---|---|---|
| `T` | Business layer only needs read and validated data | Hides Vault response details from services |
| `VaultResponseSupport<T>` | Caller also needs request ID, lease info, or response metadata | Caller must understand Vault response semantics |
| Application-specific wrapper like `SecretReadResult<T>` | Need to return **curated** metadata under an internal contract | Never include tokens, auth payloads, or arbitrary sensitive data |
| `Optional<T>` | Absence of a secret is a well-defined valid outcome | Never convert 403/network/deserialization errors into `Optional.empty()` |

Returning `T` in public APIs keeps business code decoupled from `VaultResponseSupport`. For leased dynamic secrets, the adapter or lifecycle manager must integrate with Spring Vault's lease mechanisms; never assume every KV secret has a renewable lease.

## 5. Key Limitation of Java Generics: Type Erasure

In Java, after compilation, most type argument information on **generic objects at runtime** is erased. For example, both variables below have the exact same raw runtime class `java.util.List`:

```java
List<String> regions = List.of("ap-southeast-1");
List<Integer> ports = List.of(8080);

System.out.println(regions.getClass() == ports.getClass()); // true
```

Consequently, Java has no class literal syntax like:

```java
// INVALID: Java does not support class literals with type arguments.
// Class<List<Route>> routeListType = List<Route>.class;
```

`List.class` is the class literal for the raw `List` type; it does not carry the `Route` element type:

```java
Class<List> rawListType = List.class;
```

This matters when an API takes **`Class<T>`**, such as `kv.get(path, Class<T>)`. If the target schema is `List<Route>` or `Map<String, List<Route>>`, you cannot simply pass `List.class` or `Map.class` and expect the result to become a collection typed with `Route` elements.

### 5.1. Unsafe Casts

Suppose a secret contains `routes` as a JSON array:

```json
{
  "routes": [
    {"id": "primary", "weight": 80},
    {"id": "secondary", "weight": 20}
  ]
}
```

The following compiles with a suppressed warning, yet never validates each element:

```java
@SuppressWarnings("unchecked")
List<Map<String, Object>> routes =
        (List<Map<String, Object>>) data.get("routes");
```

`@SuppressWarnings("unchecked")` only silences the compiler warning; it generates no runtime check verifying each element is `Map<String, Object>`. If the array contains a string, Boolean, or null, failure happens later when business code reads fields.

Minimum runtime verification:

```java
Object routesValue = data.get("routes");

if (!(routesValue instanceof List<?> routes)) {
    throw new IllegalArgumentException(
            "routes must be a JSON array");
}

for (int i = 0; i < routes.size(); i++) {
    Object route = routes.get(i);
    if (!(route instanceof Map<?, ?> routeObject)) {
        throw new IllegalArgumentException(
                "routes[" + i + "] must be a JSON object");
    }
    Object id = routeObject.get("id");
    if (!(id instanceof String routeId) || routeId.isBlank()) {
        throw new IllegalArgumentException(
                "routes[" + i + "].id must be a non-empty string");
    }
}
```

Checking types **level by level** with `List<?>` and `Map<?, ?>` is appropriate at dynamic data boundaries. Do not write `instanceof List<Route>`: Java forbids parameterized generic `instanceof` checks because of type erasure.

## 6. Generic Collections Inside a Concrete DTO

Often the simplest solution is placing collections inside a concrete DTO class. Instead of trying to read a bare `List<Route>` as the response root type, model the secret as an object with a `routes` field:

```java
import java.util.List;
import java.util.Map;

public class RoutingSecret {

    private List<Route> routes;
    private Map<String, Integer> quotas;

    public RoutingSecret() {
    }

    public List<Route> getRoutes() {
        return routes;
    }

    public void setRoutes(List<Route> routes) {
        this.routes = routes;
    }

    public Map<String, Integer> getQuotas() {
        return quotas;
    }

    public void setQuotas(Map<String, Integer> quotas) {
        this.quotas = quotas;
    }

    public static class Route {

        private String id;
        private Integer weight;

        public Route() {
        }

        public String getId() {
            return id;
        }

        public void setId(String id) {
            this.id = id;
        }

        public Integer getWeight() {
            return weight;
        }

        public void setWeight(Integer weight) {
            this.weight = weight;
        }
    }
}
```

Corresponding JSON:

```json
{
  "routes": [
    {"id": "primary", "weight": 80},
    {"id": "secondary", "weight": 20}
  ],
  "quotas": {
    "checkout": 100,
    "reporting": 25
  }
}
```

Reading through the root class:

```java
RoutingSecret routing =
        reader.readRequired("services/routing", RoutingSecret.class);

List<RoutingSecret.Route> routes = routing.getRoutes();
Map<String, Integer> quotas = routing.getQuotas();
```

Because `RoutingSecret.class` is a concrete type, the converter can inspect `List<Route>` and `Map<String, Integer>` from the **property type metadata** to map each element. The data still requires validation:

```java
if (routes == null || routes.isEmpty()) {
    throw new IllegalStateException("routes must not be empty");
}

int totalWeight = 0;
for (int i = 0; i < routes.size(); i++) {
    RoutingSecret.Route route = routes.get(i);
    if (route == null
            || route.getId() == null
            || route.getId().isBlank()
            || route.getWeight() == null
            || route.getWeight() < 0
            || route.getWeight() > 100) {
        throw new IllegalStateException(
                "routes[" + i + "] is invalid");
    }
    totalWeight += route.getWeight();
}

if (totalWeight != 100) {
    throw new IllegalStateException(
            "Total route weight must equal 100");
}
```

For `quotas`, check for `null`, validate that every value lies within allowed bounds, and enforce map size limits. **Reading into a generic property does not mean business constraints are automatically enforced.**

### 6.1. Why `Map<String, Integer>` Still Requires Care

A DTO with a `Map<String, Integer>` field carries a stronger contract than `Map<String, Object>`. Still:

- A JSON number might not fit `Integer` (decimals, very large numbers, or string representations).
- The converter might coerce values—such as turning `"100"` into a number—depending on settings.
- A required key might be absent from the map.
- The map might be empty or contain `null` values.

Applications should define a clear **coercion policy**: either permit convertible representations intentionally or require strict JSON types from the start.

## 7. When Nested Generics Are Needed Outside a DTO: `TypeReference` and `JavaType`

Sometimes an adapter receives `Map<String, Object>` and needs to convert **a single field** into `List<Route>` or `Map<String, List<Route>>`. With a Jackson 2.x converter, `TypeReference<T>` or `JavaType` supplies full generic type metadata for local conversion.

> **API Boundary:** `VaultKeyValueOperations.get(path, Class<T>)` accepts `Class<T>`. You cannot replace that parameter with `TypeReference<T>` or `ParameterizedTypeReference<T>` if no such overload is provided by the API. `TypeReference` in the following examples is used on an **`ObjectMapper`** after data is read; it is not a Spring Vault KV read method signature.

### 7.1. Converting a JSON Array into `List<Route>`

Suppose the adapter has already extracted the business data payload:

```java
import java.util.Map;
import org.springframework.vault.support.VaultResponse;

VaultResponse response = kv.get("services/routing");
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Missing routing secret");
}

Map<String, Object> data = response.getRequiredData();
Object routesValue = data.get("routes");
```

Local conversion using Jackson 2.x:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

if (!(routesValue instanceof List<?>)) {
    throw new IllegalArgumentException("routes must be an array");
}

ObjectMapper mapper = new ObjectMapper();

List<RoutingSecret.Route> routes;
try {
    routes = mapper.convertValue(
            routesValue,
            new TypeReference<List<RoutingSecret.Route>>() {});
} catch (IllegalArgumentException conversionError) {
    // Do not log raw payloads or exception messages containing secret values.
    throw new IllegalStateException(
            "routes does not match Route schema");
}
```

`new TypeReference<List<RoutingSecret.Route>>() {}` creates an anonymous subclass instance; Jackson inspects the generic superclass declaration to recover the element type. Never write `new TypeReference<List<T>>() {}` inside a generic method assuming it knows what `T` is at runtime: the method's type parameter is still erased. In such cases, pass the concrete `Class` or build a `JavaType` from runtime information.

An equivalent option using `JavaType`:

```java
import com.fasterxml.jackson.databind.JavaType;

JavaType routeListType = mapper.getTypeFactory()
        .constructCollectionType(
                List.class, RoutingSecret.Route.class);

List<RoutingSecret.Route> routesWithJavaType =
        mapper.convertValue(routesValue, routeListType);
```

`JavaType` is helpful when the element type is chosen dynamically at runtime (such as a `Class<E> elementType` parameter), because you can construct the collection descriptor from the actual `Class`.

**Important:** the snippet creates `new ObjectMapper()` to illustrate pure-Java conversion. In real projects, use a mapper configured consistently for your schema, naming strategy, and required modules. Do not assume an application `ObjectMapper` bean matches the mapper Spring Vault uses when decoding HTTP responses. Conversion rules may permit coercion or ignore fields depending on settings; verify with tests.

### 7.2. Multi-Level Generics: `Map<String, List<Route>>`

Suppose a secret stores routing tables grouped by region:

```json
{
  "routesByRegion": {
    "ap-southeast-1": [
      {"id": "primary", "weight": 100}
    ],
    "eu-west-1": [
      {"id": "secondary", "weight": 100}
    ]
  }
}
```

After reading `Map<String, Object> data` containing `routesByRegion`:

```java
Object rawRegions = data.get("routesByRegion");

if (!(rawRegions instanceof Map<?, ?>)) {
    throw new IllegalArgumentException(
            "routesByRegion must be an object");
}

Map<String, List<RoutingSecret.Route>> routesByRegion =
        mapper.convertValue(
                rawRegions,
                new TypeReference<
                        Map<String, List<RoutingSecret.Route>>>() {});
```

`TypeReference` preserves **multi-level** type structure. After conversion, still validate region names, non-empty collections, every route, and total weights. Keep this logic inside an adapter that handles conversion errors carefully; never expose error messages containing payloads or secret values on public interfaces.

### 7.3. When Is `TypeReference` Unnecessary?

If you only need `List<Route>` as a field on `RoutingSecret`, the DTO approach in Section 6 is usually simplest. `TypeReference` is useful when:

- An adapter receives dynamic data from an endpoint and needs to inspect or convert individual parts.
- You need to convert a field with multi-level generics without defining an extra wrapper DTO.
- The element type is supplied at runtime and you want to construct a matching `JavaType`.

Do not use `TypeReference` merely to avoid modeling a stable schema as a DTO or to skip validation.

## 8. Building a Safe Generic Collection Converter

A `List<E>` converter can accept `Class<E>` to preserve the element type at runtime instead of using an unchecked cast:

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Objects;

public final class JsonListMapper {

    private final ObjectMapper mapper;

    public JsonListMapper(ObjectMapper mapper) {
        this.mapper = Objects.requireNonNull(mapper);
    }

    public <E> List<E> convertRequiredList(
            Object value,
            Class<E> elementType) {

        Objects.requireNonNull(elementType);
        if (!(value instanceof List<?>)) {
            throw new IllegalArgumentException(
                    "Value must be a JSON array");
        }

        JavaType listType = mapper.getTypeFactory()
                .constructCollectionType(List.class, elementType);

        try {
            return mapper.convertValue(value, listType);
        } catch (IllegalArgumentException conversionError) {
            throw new IllegalArgumentException(
                    "Unable to map array elements");
        }
    }
}
```

Usage:

```java
JsonListMapper listMapper = new JsonListMapper(mapper);

List<RoutingSecret.Route> routes =
        listMapper.convertRequiredList(
                data.get("routes"), RoutingSecret.Route.class);
```

The method receives a real `Class<E>`, so it can construct a `JavaType` for `List<E>`. Even so, the result only satisfies **structures accepted by the converter**; you still need to check business rules such as `weight` within `0..100` and non-blank `id`.

If a JSON array element is `null` and the mapper permits it, the resulting list can still contain nulls. `List<E>` does not guarantee every element is non-null. To guarantee an immutable, null-free list, check each element and build `List.copyOf(...)`, which rejects nulls explicitly rather than handling them silently.

## 9. Generic Wildcards: Inspecting Untrusted Data Before Converting to Concrete Types

When data comes from JSON with an uncertain schema, two helpful wildcard types are `List<?>` and `Map<?, ?>`. They let you validate structure at runtime without assuming element types:

```java
Object value = data.get("allowedRegions");

if (!(value instanceof List<?> rawRegions)) {
    throw new IllegalArgumentException(
            "allowedRegions must be an array");
}

for (Object element : rawRegions) {
    if (!(element instanceof String name) || name.isBlank()) {
        throw new IllegalArgumentException(
                "allowedRegions contains an element of the wrong type");
    }
}
```

Comparison:

| Java Type | Meaning | Safety When Reading Dynamic Data |
|---|---|---|
| `Object` | Arbitrary value | Must check before any specific operation |
| `List<?>` | Known to be a List; element type unknown | Useful for iterating and checking each element |
| `Map<?, ?>` | Known to be a Map; key/value types unknown | Useful for validating keys and values |
| `List<String>` | Declared list of strings | Trustworthy after converter/validator checks; raw casts are insufficient |
| `Map<String, Object>` | String keys, arbitrary values in Java | Each value must still be type-checked |
| `List<? extends Number>` | Elements declared as some subtype of Number | Do not use to self-validate a JSON List via a raw cast |

**There is no need to use complex wildcards for every KV read.** For secrets with a fixed schema, a DTO with concrete fields and a validator is usually simpler.

## 10. Defining a Generic Type Is Not Enough: Validating Schema and Value Domains

When using `Class<T>` or `TypeReference<T>`, conversion may fail, or it may produce an object containing invalid business values. Typical cases:

| JSON Input | Declared DTO/Generic | Risk | What to Validate |
|---|---|---|---|
| Missing `password` | `String password` | Property is `null` | Required field |
| `"port": "5432"` | `Integer port` | Mapper may coerce string to number | Coercion policy; actual JSON type |
| `"port": 70000` | `Integer port` | Valid type, invalid TCP port | Range `1..65535` |
| `"allowedRegions": []` | `List<String>` | Correctly typed list, missing required regions | Non-empty if required by business rules |
| `"allowedRegions": [null]` | `List<String>` | Null element | Iterate and validate |
| `"routes": [{"weight": 120}]` | `List<Route>` | Valid DTO shape, invalid weight | Range `0..100` and total |
| `"dailyQueries": 2.5` | `Integer dailyQueries` | May be rejected or truncated depending on mapper | Disallow unintended fractional truncation |
| `"retry": {"maxAttempts": "abc"}` | Nested DTO with `Integer` | Conversion fails | Mapping error must be clear without leaking secrets |

### 10.1. Reading Untyped Numbers

When converting a `Number` from an untyped `Map` to an integer, **do not** simply call `intValue()`. That can truncate fractional digits or overflow. A strict helper:

```java
import java.math.BigDecimal;
import java.util.Map;

static int requireInt(Map<String, Object> data, String key) {
    Object value = data.get(key);
    if (!(value instanceof Number number)) {
        throw new IllegalArgumentException(
                key + " must be a JSON number");
    }

    try {
        return new BigDecimal(number.toString()).intValueExact();
    } catch (NumberFormatException | ArithmeticException conversionError) {
        throw new IllegalArgumentException(
                key + " must be an integer within int range");
    }
}
```

This checks the **post-deserialization Java value**; if the converter already lost numeric precision before constructing `Number`, converting to `BigDecimal` afterward cannot recover the original JSON digits. For monetary amounts or values requiring digit-level accuracy, design appropriate mapping and numeric types from the start.

### 10.2. Distinguishing Missing Keys from JSON Nulls

With a `Map`:

```java
if (!data.containsKey("optionalNote")) {
    // Key is absent.
} else if (data.get("optionalNote") == null) {
    // Key is present and holds JSON null.
}
```

In a JavaBean DTO, both cases typically produce a `null` property value. If your contract needs to distinguish absence from explicit null (for example, PATCH semantics meaning "clear field"), design a dedicated representation or inspect via `Map` at the boundary.

## 11. API Boundaries: How Generics Support Clean Architecture

A common pattern for Spring Vault:

```text
             Workload identity + Vault policy
                            │
                            ▼
                  VaultOperations / VaultTemplate
                            │
                            ▼
           VaultKeyValueOperations (KV_2)
                            │
              get(path, Dto.class)
                            │
                            ▼
              VaultResponseSupport<Dto>
                            │
                     DTO + validation
                            │
                            ▼
               Validated application settings
                            │
                            ▼
                  Business service / client
```

Generic methods **reduce boilerplate for reading and response checking**. Each domain-specific adapter remains responsible for schema, naming conventions, validation, and missing-secret handling.

Example:

```java
public final class ReportingConfigProvider {

    private final TypedKvReader reader;

    public ReportingConfigProvider(TypedKvReader reader) {
        this.reader = reader;
    }

    public ReportingSecret load() {
        ReportingSecret secret = reader.readRequired(
                "services/reporting", ReportingSecret.class);

        ReportingSecretValidator.validate(secret);
        return secret;
    }
}
```

Place validation in an independently testable class:

```java
public final class ReportingSecretValidator {

    private ReportingSecretValidator() {
    }

    public static void validate(ReportingSecret secret) {
        if (secret == null) {
            throw new IllegalStateException("Missing reporting secret");
        }
        if (secret.getUsername() == null
                || secret.getUsername().isBlank()) {
            throw new IllegalStateException(
                    "Invalid reporting username");
        }
        if (secret.getPassword() == null
                || secret.getPassword().isBlank()) {
            throw new IllegalStateException(
                    "Invalid reporting password");
        }
        if (secret.getPort() == null
                || secret.getPort() < 1
                || secret.getPort() > 65535) {
            throw new IllegalStateException(
                    "Invalid reporting port");
        }
    }
}
```

This validator covers three required fields for illustration. In production code, also validate regions and query limits, then convert into an immutable configuration object if business layers need a stable contract. A DTO is only a mapping vehicle, not a permanent credential store.

**Do not turn a generic helper into a catch-all wrapper for every secrets engine.** KV, dynamic database credentials, Transit, and PKI have distinct response contracts. A `Class<T>` suited to KV business DTOs does not mean every endpoint returns payloads with the same structure. For leased secrets, apply appropriate lease/token management rather than inferring lifecycle from generic types.

## 12. Error Handling During Generic Reads

Errors should be categorized by the stage where they occur:

1. **Vault access:** network, TLS, workload authentication, Vault policy, or server errors. These are connectivity/authorization issues, not Java generics issues.
2. **Missing data:** `get(...)` or `getData()` returns `null`; decide whether the secret is required.
3. **JSON conversion failure:** mismatched field type, mismatched field name, or unmappable generic collection.
4. **Business validation failure:** DTO was created, but fields are missing, out of bounds, collections are empty, or cross-field rules fail.

Never collapse all errors into `null` or an empty DTO:

```java
// Do not use this approach:
// catch (Exception ignored) {
//     return null;
// }
```

In particular, a 403 error from Vault policy does not mean the secret does not exist. A generic reader should let callers distinguish access failures from missing-data failures; in real applications, translate them into domain-appropriate exceptions while preserving diagnostic context without leaking payloads.

### 12.1. Information Safety During Diagnostics

- Never log `VaultResponse`, `VaultResponseSupport<T>`, DTOs, `Map`s, or `List`s that could contain passwords, API keys, tokens, or private keys.
- Watch out for `record.toString()`, Lombok `@Data`, and automatic serializers: they can expose every field.
- Log only field names, error categories, operation outcomes, and Vault request IDs when monitoring policy permits; never send secret contents into metric labels, logs, traces, or HTTP responses.
- Exceptions from JSON converters may include paths or snippets of bad values. Control where stack traces are written; the examples above use generalized messages to prevent payload propagation.
- If a secret rotates, a DTO retained in memory becomes stale. A generic reader does not refresh caches or renew tokens/leases automatically.

## 13. Testing Generic Readers and Schemas

### 13.1. Unit Tests for DTOs and Validation

No live Vault instance is needed to verify domain rules. The tests below invoke `ReportingSecretValidator.validate(...)` defined in Section 11 directly, covering both valid and invalid cases:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ReportingSecretValidationTest {

    @Test
    void acceptsValidSecret() {
        ReportingSecret secret = new ReportingSecret();
        secret.setUsername("fake-user");
        secret.setPassword("fake-password-only-for-test");
        secret.setPort(5432);

        assertDoesNotThrow(() -> ReportingSecretValidator.validate(secret));
    }

    @Test
    void rejectsPortOutOfRange() {
        ReportingSecret secret = new ReportingSecret();
        secret.setUsername("fake-user");
        secret.setPassword("fake-password-only-for-test");
        secret.setPort(70000);

        assertThrows(IllegalStateException.class,
                () -> ReportingSecretValidator.validate(secret));
    }

    @Test
    void rejectsMissingPassword() {
        ReportingSecret secret = new ReportingSecret();
        secret.setUsername("fake-user");
        secret.setPort(5432);

        assertThrows(IllegalStateException.class,
                () -> ReportingSecretValidator.validate(secret));
    }
}
```

These cases test validator behavior without duplicating the same conditional expressions inside the test. The examples use dummy data only, with no production secrets.

### 13.2. Unit Test for Converting Generic Collections with Jackson

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.junit.jupiter.api.Test;

class RouteTypeReferenceTest {

    @Test
    void convertsRouteArrayWithElementType() {
        String json = """
                [
                  {"id":"primary","weight":80},
                  {"id":"secondary","weight":20}
                ]
                """;

        ObjectMapper mapper = new ObjectMapper();
        List<RoutingSecret.Route> routes = mapper.readValue(
                json,
                new TypeReference<List<RoutingSecret.Route>>() {});

        assertEquals("primary", routes.get(0).getId());
        assertEquals(20, routes.get(1).getWeight());
    }
}
```

This test confirms Jackson receives sufficient element type info from `TypeReference`. It does **not** verify that Spring Vault is using that exact `ObjectMapper`.

### 13.3. Integration Testing with Vault

In a test environment with a KV v2 mount and scoped workload identity/policy, verify:

| Case | Expectation |
|---|---|
| `kv.get(path, ReportingSecret.class)` with valid fields | DTO contains accurate String, Integer, Boolean, List, and nested object values |
| `kv.get(path, RoutingSecret.class)` with a list of routes | Elements have type `Route` and valid data |
| Missing `password` | Validation rejects or strict required-field mapping raises an error |
| `routes` list has one mistyped element | Converter or validator fails; never silently skipped |
| Out-of-range port or large JSON number | Validation/mapping rejects without silent numeric overflow |
| JSON number stored as a string | Outcome matches the defined coercion policy and is explicitly tested |
| Nonexistent path | Adapter handles empty response per contract |
| Token/workload lacks read permission | Returns an access error; never treated as an empty list/DTO |
| Direct KV v2 read via `vaultOperations.read(...)` | Shows the `data`/`metadata` wrapper, distinct from the high-level KV API |

Run tests with dummy secrets, and never store production credentials in fixtures or CI reports. When using a custom-configured JSON mapper (custom naming strategy or strict coercion), test with the **exact client and mapper actually used by Spring Vault**.

## 14. Practice Exercises

### Exercise 1 — Writing a Generic Reader

Create a `MailSecret` DTO with `smtpHost`, `smtpPort`, and `password`. Implement `TypedKvReader.readRequired(path, Class<T>)` reading KV v2 from a test mount. Use the same reader to load both `MailSecret` and `ReportingSecret`. Verify:

1. Which `Class<T>` instance is passed to the converter in each call?
2. Why does the compiler know the two calls return two different DTO types?
3. Should the reader itself validate every DTO-specific property?
4. What happens if Vault denies access to the path?

### Exercise 2 — Avoiding Generic Casts

A secret contains:

```json
{
  "targets": [
    {"host": "a.internal", "port": 8080},
    {"host": "b.internal", "port": 8081}
  ]
}
```

Create `TargetsSecret` with `List<Target> targets`, where `Target` has `host` and `port`. Read it with `kv.get("services/targets", TargetsSecret.class)`, then validate `port` is within `1..65535`. Explain why `List<Target>.class` does not exist and why you should not cast `data.get("targets")` directly to `List<Target>`.

### Exercise 3 — Nested Generics

An adapter expects the structure:

```json
{
  "targetsByEnvironment": {
    "dev": [{"host": "dev.internal", "port": 8080}],
    "prod": [{"host": "prod.internal", "port": 8443}]
  }
}
```

Write the type `Map<String, List<Target>>` and propose two mapping approaches: (a) a DTO containing the fully parameterized generic field, and (b) reading the field from a `Map` and converting with Jackson `TypeReference<Map<String, List<Target>>>`. Specify required validations and explain why you cannot pass `Map<String, List<Target>>.class`.

### Exercise 4 — Error Classification

A secret read request fails. Determine how to handle (a) `null` response, (b) JSON with `timeoutSeconds` set to an object, (c) workload receiving 403, (d) valid token, but the secret rotated while the client still holds the old value. Which cases require fixing generics/mapping, and which belong to authentication, policy, or secret lifecycle?

**Guidance:** (a) missing data; (b) schema/mapping error; (c) Vault permissions; (d) data refresh and lifecycle strategy. Never use a single `catch (Exception)` to return default configuration for all four scenarios.

## 15. Key Takeaways

- `VaultResponseSupport<T>` represents a Vault response with a `data` payload of type `T`; `VaultResponse` is the `T = Map<String, Object>` variant.
- `Class<T>` provides a concrete runtime type to KV read APIs such as `get(path, Dto.class)`. It is useful for writing generic readers, but cannot directly express `List<Route>` or multi-level generics.
- Java generics undergo **type erasure**; unchecked casts do not validate elements inside collections. Check `List<?>`, `Map<?, ?>`, or use a converter with a proper type token.
- When schemas are stable, placing `List<Route>`/`Map<String, Integer>` inside a concrete root DTO is simple and easy to test.
- Jackson's `TypeReference` and `JavaType` preserve generic type info **during local JSON conversion**; do not assume KV's `get(path, Class<T>)` accepts those parameters.
- Even when typed mapping succeeds, still validate nulls, missing fields, out-of-range numbers, JSON types, and cross-field constraints.
- Generic reading does not replace Vault policies, workload authentication, token/lease management, rotation, Transit, or PKI; never log DTOs or payloads containing secrets.

## References

- [Spring Vault — `VaultResponseSupport<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponseSupport.html): response with generic data payload and accessors.
- [Spring Vault — `VaultResponse` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponse.html): response type using `Map<String, Object>`.
- [Spring Vault — `VaultKeyValueOperations` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultKeyValueOperations.html): KV read methods accepting `Class<T>`.
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): differences between KV v1/KV v2 and versioned data APIs.
- [Jackson Databind — `TypeReference` and `JavaType`](https://github.com/FasterXML/jackson-databind): converting collections and multi-level generics.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): secret JSON structure and version metadata.
