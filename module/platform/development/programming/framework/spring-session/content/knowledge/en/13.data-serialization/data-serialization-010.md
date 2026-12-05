# Restricting Untrusted Data During Deserialization

Spring Session stores session attributes as serialized data so they can be restored on the next request or on another Spring instance. With Redis, this data passes through a serializer before being written and a deserializer when read. If the input data is untrusted, deserialization can become an attack boundary: a crafted payload can trigger unintended behavior during object instantiation, exhaust resources, or exploit libraries present on the classpath.

Consequently, protecting the session store is more than securing the Redis connection. The application must restrict accepted data types, limit payload size and complexity, control write sources, manage version compatibility, and handle deserialization errors safely.

## 1. Serialization and Deserialization in Spring Session

Serialization converts an in-memory object into a form suitable for storage or transmission, such as a byte array or JSON. Deserialization reads that data and reconstructs the object.

In a typical Spring Session Redis flow:

1. A controller or Spring Security places attributes into `HttpSession`.
2. Spring Session hands the session and attributes to the repository.
3. The Redis serializer converts objects into storable data.
4. On a later request, the repository reads data from Redis.
5. The deserializer turns the data back into objects used by the application.

```mermaid
flowchart LR
    A[HttpSession attributes] --> B[Serializer]
    B --> C[Bytes or JSON]
    C --> D[(Redis)]
    D --> E[Bytes or JSON]
    E --> F[Deserializer]
    F --> G[Session attributes]
```

The serializer forms part of the data contract between instances. If one instance writes in a format that another instance cannot read, the session can fail after requests route to another instance or after deploying a new version.

## 2. When Can Session Data Become Untrusted?

In a normal architecture, clients do not submit raw session byte arrays directly into Redis. The server is the component writing session attributes. However, never assume every piece of data in Redis is always trustworthy:

- Redis accounts or credentials are compromised, allowing an attacker to modify session keys.
- Another application sharing Redis has write access to the same database or namespace.
- Development, staging, or operational tooling imports session data from unverified sources.
- Backups, snapshots, or migration data are tampered with before restoration.
- Misconfigured permissions allow an untrusted service to write to keys read by Spring Session.
- A vulnerability in another component enables arbitrary writes into Redis or session payloads.

An attacker may also attempt to hijack a valid session ID. That differs from writing arbitrary payloads into Redis, yet both demonstrate that the session store must be protected as sensitive data.

The critical boundary is: **the deserializer should never be instructed to construct arbitrary object types merely because data can be read from the store**. Read access to Redis and permission to supply an object type to the application must be controlled separately.

## 3. Risks of Java Native Deserialization

Java native serialization can reconstruct objects according to type metadata embedded in the stream. When `ObjectInputStream` reads data, it can instantiate objects and invoke custom deserialization logic such as `readObject`, `readResolve`, or related hooks.

If the classpath contains libraries with suitable gadget chains, a crafted payload can chain those classes together to trigger unintended behavior during deserialization. Effects can include command execution, resource access, state manipulation, or other dangerous side effects. Not every application shares the same gadget chains; risk depends on classpath, library versions, and payload.

Risks are not limited to code execution:

- **Denial of Service:** deeply nested payloads, dense references, large arrays, or massive object graphs consume CPU, heap, and processing time.
- **Memory exhaustion:** a compact payload can instruct the deserializer to allocate huge or deeply nested data structures.
- **Type confusion:** the application expects an attribute to be one type, yet restored data has another type.
- **Unexpected side effects:** initialization logic or deserialization hooks inside a class can execute while reconstructing the object.

If the serializer uses `JdkSerializationRedisSerializer`, data is processed by Java's native serialization mechanism. Verify the actual serializer your application runs; do not infer it solely from the presence of Spring Session Redis. Configuration can be overridden by Spring Boot, custom serializer beans, or library versions.

## 4. Java Serialization Is Not the Only Format with Risks

Switching to JSON mitigates some risks specific to Java native serialization, yet JSON is not automatically safe. A JSON deserializer can still instantiate objects via type metadata, invoke custom deserializers, or parse overly large and deeply nested payloads.

Pay special attention to polymorphic typing:

- Enabling broad default typing lets a payload specify which class name to instantiate.
- Relying on FQCN-based type metadata from untrusted data expands the surface of deserializable types.
- Custom deserializers can perform unintended actions if invoked with invalid inputs.
- Deeply nested JSON, extremely long strings, or massive arrays can exhaust resources even without code execution.

Never enable unrestricted default typing just so arbitrary attributes restore to their exact classes. If polymorphism is required, use an explicit allowlist of subtypes, application-defined stable type discriminators, and payload validation prior to object instantiation.

## 5. Store Only Small, Explicit, Controlled Data Types

Sessions usually need only a small amount of short-lived state. Prefer simple types and application-controlled DTOs, such as:

- Strings, booleans, integers, or stable enum values.
- Reference IDs such as `cartId`, `tenantId`, or transaction IDs.
- Small DTOs holding fields needed for the next request.
- Lists or maps with bounded sizes and well-defined element types.

Avoid storing large object graphs or runtime-coupled objects:

- ORM entities with lazy proxies, circular relationships, or references to a persistence context.
- `HttpServletRequest`, responses, streams, sockets, or file handles.
- Spring beans, services, threads, executors, or resource-managing objects.
- Objects containing secrets unnecessary for the next request.
- Internal classes that change frequently with each deployment.

For example, instead of storing a full `Order` entity with customer, item, and lazy collection relations, store only the order ID:

```java
session.setAttribute("activeOrderId", order.getId());
```

When order details are needed, the application loads them from the business service or repository with proper authorization checks. This shrinks session size and decouples the serializer from entity structures.

## 6. Use a Data Type Allowlist

A key principle is deserializing only the types the application explicitly permits. An allowlist restricts which classes can be instantiated; a denylist blocks only known bad classes and is usually insufficient because new gadget chains can emerge in other libraries.

For Java native serialization, Java provides `ObjectInputFilter` (since Java 9) to restrict classes and stream resource consumption. A filter can reject:

- Classes outside the allowed set.
- Object graph depth exceeding a threshold.
- Reference counts exceeding a threshold.
- Total stream bytes exceeding a limit.
- Arrays exceeding a length threshold.

Illustrative example showing how to construct a filter limiting classes and complexity:

```java
private static final Set<Class<?>> ALLOWED_TYPES = Set.of(
        String.class,
        Integer.class,
        Long.class,
        Boolean.class,
        ArrayList.class,
        CartItemSnapshot.class
);

static ObjectInputFilter sessionInputFilter() {
    return info -> {
        if (info.depth() > 20
                || info.references() > 1_000
                || info.streamBytes() > 1_000_000
                || info.arrayLength() > 10_000) {
            return ObjectInputFilter.Status.REJECTED;
        }

        Class<?> type = info.serialClass();
        if (type == null) {
            return ObjectInputFilter.Status.UNDECIDED;
        }

        if (type.isPrimitive() || ALLOWED_TYPES.contains(type)) {
            return ObjectInputFilter.Status.ALLOWED;
        }

        if (type.isArray() && type.getComponentType().isPrimitive()) {
            return ObjectInputFilter.Status.ALLOWED;
        }

        return ObjectInputFilter.Status.REJECTED;
    };
}
```

This is an illustrative policy example, not a filter to copy verbatim across all applications. Certain collections may require additional backing or element types; test against your actual object graph and JDK. The filter must be attached to the `ObjectInputStream` actually used for deserialization. Declaring a filter in the application does not automatically mean the active Spring Session serializer applies it.

When using a Spring Data Redis or Spring Session serializer, integrate the filter inside the actual serializer/deserializer or replace the serializer with an implementation enforcing an explicit policy. Never treat setting a global property or an unused bean as complete protection.

## 7. JSON with Explicitly Permitted Subtypes

With JSON, prefer data models with explicit schemas that map a discriminator to permitted DTOs. For example, a payload can carry a stable logical type:

```json
{
  "type": "cart-state-v1",
  "data": {
    "cartId": "CART-204",
    "itemCount": 3
  }
}
```

The deserializer accepts only declared types:

```java
return switch (envelope.type()) {
    case "cart-state-v1" -> mapper.treeToValue(
            envelope.data(), CartState.class);
    case "preferences-v1" -> mapper.treeToValue(
            envelope.data(), UserPreferences.class);
    default -> throw new InvalidSessionPayloadException(
            "Unsupported session payload type");
};
```

This snippet illustrates a design pattern for a custom serializer; it is not a complete `RedisSerializer<Object>` configuration for every Spring Session version. The core point is that incoming data can only select a type discriminator from a defined list—never an arbitrary Java class name.

After binding JSON to a DTO, still validate business constraints: required fields, string lengths, element counts, enum values, tenant ownership, and resource permissions. Business validation does not replace parser limits; the parser must bound payloads before deep application processing begins.

## 8. Restricting Size and Complexity

Even a payload with valid types can cause overload. Enforce limits across multiple layers:

| Layer | Limits to Consider | Goal |
|---|---|---|
| Input API | Request and field sizes | Prevent clients from creating oversized data upfront |
| Session attributes | Attribute count, per-value size, total session size | Keep sessions compact and predictable |
| Deserializer | Max bytes, depth, element/reference counts, string/array lengths | Block resource-exhausting payloads |
| JSON parser | Nesting depth, string length, number length, and related constraints | Prevent excessively deep or huge JSON structures |
| Redis | Memory limit, eviction policy, quotas, and monitoring | Protect the shared data store |
| Application | Processing timeouts, concurrency limits, and rate limits | Bound processing cost under load spikes |

Do not pick one universal threshold for every system. Measure normal session sizes, define upper bounds per use case, and leave reasonable headroom. With Spring Session, an oversized session raises serialization, network, and memory costs and can slow down every request that loads the session.

## 9. Data Integrity and Provenance

Allowlists and payload bounds govern which data can become objects. They do not prove the data came from a legitimate writer. If an attacker can write to Redis, they can alter fields inside an otherwise valid DTO to corrupt business state.

Protect data provenance across multiple layers:

- Place Redis in a private network without exposing its port directly to the Internet.
- Use ACLs and dedicated accounts per service; grant access only to necessary key patterns.
- Enable TLS when traffic crosses networks that are not fully trusted.
- Use a secret manager, rotate credentials, and monitor anomalous access.
- Separate namespaces/databases across applications and environments; never let unrelated services write session keys.
- Restrict read access to backups, snapshots, and debug tools holding session data.

If your threat model requires tamper detection, consider a MAC or signature over the payload with separately managed keys, or authenticated encryption. Plain encryption protects confidentiality alone; it does not guarantee integrity without cryptographic authentication. Any MAC/encryption must integrate consistently into the serializer with a key management and rotation strategy.

Never treat the session ID as a signature of session data. The ID is a lookup key, not proof that Redis contents are untampered.

## 10. Cross-Instance Schema Compatibility

During rolling deployments, multiple application versions run concurrently and read/write Redis together. If the new version changes classes, field names, packages, or serializers, old instances may fail to decode new sessions and vice versa.

Principles to lower risk:

- Use stable DTOs instead of storing implementation-coupled internal classes.
- Make field additions backward-compatible; provide defaults or handle missing fields.
- Embed versions in envelopes/schemas when major format changes are required.
- Retain old-format reading capability during the transition window while old instances remain active.
- Drop support for old formats only after legacy sessions hit TTL or undergo controlled migration.
- Test cross-version reads before rolling out updates.

With Java native serialization, `serialVersionUID` helps govern class compatibility in some cases, yet it does not make every structural change safe nor address gadget chains. Never use it as a substitute for allowlists and cross-version testing.

## 11. Handling Deserialization Errors Safely

When deserialization fails due to disallowed classes, malformed data, or incompatible versions, the application needs deterministic behavior:

1. Reject the failing payload and never continue using unverified objects.
2. Log error type, serializer version, masked session key, or correlation identifier; never log full payloads or plaintext session IDs.
3. Increment metrics for deserialization errors, schema errors, and rejected payloads.
4. For corrupted sessions, invalidate the session and require re-authentication per application policy.
5. Avoid wiping sessions en masse over a transient Redis glitch or an incompatible instance rollout.
6. Keep store connectivity errors separate from payload errors; retrying network errors will not fix malicious or schema-mismatched payloads.

Especially for `SecurityContext` or authentication details stored in sessions, never turn a deserialization error into a default-privileged state. If security context cannot be restored, the request must proceed unauthenticated or be denied per security policy.

## 12. Security Testing for Serializers

Serializer tests must do more than verify round-trips of valid objects. Confirm non-compliant payloads are rejected before use:

- Classes outside the allowlist are rejected.
- JSON with unsupported type discriminators is rejected.
- Overly deep object graphs or excessive references are rejected.
- Oversized byte streams, strings, arrays, or collections are rejected.
- Truncated payloads, invalid encodings, or broken schemas do not drop the app into an insecure state.
- Sessions written by version N are readable by version N+1 during rolling deployment.
- Another instance with the same serializer setup can restore valid DTOs.
- Malformed payloads do not leak session data, sensitive stack traces, or secrets into logs.

For fuzzing or dangerous payload tests, use isolated environments and synthetic test data. Never test exploit payloads against production Redis or production applications.

## 13. Serializer Design Checklist for Spring Session

| Question | What to Verify |
|---|---|
| What is the actual serializer? | Verify active bean/configuration and library versions |
| What data is stored? | Only necessary attributes, small and explicit types |
| Can arbitrary classes be deserialized? | Use allowlists or explicitly declared subtypes; avoid broad polymorphic typing |
| Are resource limits enforced? | Cap bytes, depth, references, arrays, strings, and element counts |
| Who can write to Redis? | ACLs, network isolation, TLS, secret rotation, and key namespaces |
| Is data integrity protected? | Evaluate MACs/signatures/authenticated encryption if required by threat model |
| Are rolling deployments compatible? | Test schemas/versions and cross-instance reads |
| What happens on deserialization failure? | Reject payload, log safely, emit metrics, and enforce invalidate/re-authenticate policy |

## 14. Technical Summary

Deserialization is a trust boundary because it turns stored data into objects capable of executing behavior in the application. Java native serialization carries gadget-chain and resource-exhaustion risks; JSON likewise requires control over type metadata, parser limits, and payload sizes. Solid defense starts with storing minimal session data, using stable DTOs, allowlisting permitted types, bounding depth/size, and restricting write access to Redis.

In multi-instance environments, serializers and schemas must stay compatible across deployed versions. When data is invalid, reject it and handle the session under a secure policy; never fall back to an unexpectedly accepted authentication state. Redis ACLs/TLS protect access to the data store, while allowlists, parser limits, and integrity checks protect turning stored data into application objects. Combine these layers so sessions never become a conduit for untrusted data into the Spring runtime.
