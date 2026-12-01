# Safe Serialization/Deserialization and Input Data Limits

## 1. Why is data conversion a security boundary?

Java applications commonly exchange data via JSON, BSON, Redis values, MessagePack, Protobuf, Avro, or binary payloads and then store it in a NoSQL database. Two seemingly simple operations—**serialization** (turning an object into a string/bytes) and **deserialization** (reading a string/bytes back into an object)—actually sit right on the boundary between **untrusted data** and **logic with database access privileges**.

Consider a profile update API:

```text
                 UNTRUSTED                           TRUSTED
Browser / Mobile / Partner                         Server + NoSQL
           |                                             |
           |  JSON HTTP body                             |
           v                                             |
      API gateway                                        |
           |                                             |
           v                                             |
      JSON parser ---------------------------------------+
           |
           v
      Java DTO / validation
           |
           v
      Authorization + business rules
           |
           v
      Driver-safe query / update
           |
           v
      MongoDB / DynamoDB / Cassandra / ...
```

A malicious payload can cause harm before it ever touches the database:

- Too large or nested too deeply, exhausting the parser, CPU, or heap.
- Containing types/metadata that cause the deserializer to instantiate unintended objects.
- Using an innocent-looking field to bypass validation due to ambiguous type coercion.
- Injecting `role=ADMIN` into an object that is bound directly to an entity.
- Introducing MongoDB operators such as `$ne` or `$where` into queries if the backend merges raw JSON from the client.
- Altering update paths to write fields belonging to another tenant.
- Creating expensive regex/filter/scan queries.
- Submitting syntactically valid data that is invalid in business logic, schema, permissions, or length.

**Overarching principle:** data received over the network, a message broker, a cache, or an import file must continue to be treated as untrusted until it has been verified for **syntax, size, type, structure, semantics, and usage permissions**. The fact that JSON parsing succeeded says nothing about the safety of the downstream NoSQL operation.

### 1.1. Lesson objectives

After this lesson, learners can:

1. Distinguish serialization, deserialization, validation, canonicalization, and authorization.
2. Identify the risks of unsafe polymorphic deserialization, Java native serialization, mass assignment, and NoSQL injection.
3. Configure limits on bytes, depth, strings, number of digits, arrays, page size, and query complexity.
4. Use typed DTOs, Jackson, Bean Validation, and driver APIs safely.
5. Protect monetary amounts, large integers, dates/times, ObjectIds, Unicode, null/missing values, and schema evolution.
6. Bound resources when parsing JSON/BSON, decompressing, decoding Base64, and processing events.
7. Design negative tests, fuzzing, telemetry, response errors, and runbooks for input abuse.

## 2. Concepts to distinguish

| Concept | Question | Example |
|---|---|---|
| Serialization | How is an object encoded into a wire/storage format? | Java `Product` → JSON/BSON |
| Deserialization | How are bytes converted into an in-program structure? | JSON body → `CreateProductRequest` |
| Syntax validation | Is it well-formed? | Properly closed JSON braces |
| Structural validation | Does it match the fields/types/lengths/element counts? | `tags` is an array of at most 20 elements |
| Semantic validation | Are the values valid for business rules? | Non-negative price, end date after start date |
| Canonicalization | Are there equivalent representations that need normalization? | Unicode NFC for identifiers per policy |
| Authorization | Is the principal allowed to act on that resource/field? | User may only edit their own profile |
| Query parameterization | Is input kept as data rather than syntax? | CQL bound values, Mongo `Filters.eq` |
| Resource budgeting | What is the maximum resource cost of a single request? | 64 KiB body, page limit 100, query deadline |

**No single layer replaces all the others.** `@Size(max=50)` does not stop a deserialization gadget; a strict parser does not verify whether the user is allowed to edit `role`; a query with bound parameters can still scan the entire database if unbounded filters are allowed.

## 3. Trust boundaries in a Java–NoSQL architecture

HTTP clients are not the only untrusted input source. The following sources also need to be validated against a contract:

- Public REST/GraphQL/WebSocket requests.
- Webhooks from partners, even when signature verification succeeds.
- Kafka/RabbitMQ/Redis Streams/CDC events.
- Documents read from a collection written to by multiple services.
- Redis caches shared across tenants or services.
- CSV/JSON/NDJSON/ZIP import files.
- Search query DSL received through an API.
- `Content-Type` metadata, headers, cookies, and query parameters.
- User-provided data stored earlier and later read back (*stored input*).

### 3.1. “Already in the database” does not mean trusted

A document may have been written by an older application version, a migration, an admin tool, or a compromised writer. When deserializing from NoSQL into Java, you need schema/version handling and validation for fields that affect sensitive logic.

### 3.2. “Authenticated” is not enough

A legitimately signed-in user can still send:

```json
{
  "displayName": "Lan",
  "role": "ADMIN",
  "tenantId": "another-tenant"
}
```

Authentication only answers **who** sent the request; it does not grant permission to write every field of a server entity.

### 3.3. Signatures and checksums do not prove content safety

A signature can help verify the origin/integrity of a webhook. It does not bound size, depth, parsing cost, or the validity of the business command. A payload from a legitimate partner can still contain malformed or faulty data.

## 4. Defense-in-depth model

```text
L0  Network / Gateway
    Content-Length, upload cap, rate limit, auth
                     |
L1  Protocol decoding
    Content-Type, UTF-8, decompression budget
                     |
L2  Parser
    JSON syntax, duplicate keys, nesting/string/number caps
                     |
L3  Typed DTO
    Field allowlist, strict types, bounded arrays
                     |
L4  Bean/domain validation
    Ranges, cross-field invariants, normalization
                     |
L5  Authorization
    Tenant ownership, field-level permission
                     |
L6  Query construction
    Bound parameters, safe driver builders
                     |
L7  Database resource controls
    Query timeout, index, pagination, quota
                     |
L8  Monitoring
    4xx patterns, parser failures, CPU/heap/DB load
```

### 4.1. Why block early?

If an API accepts a 100 MiB body and the deserializer only discovers an oversized field afterward, memory and network bandwidth have already been spent. Limits at the gateway/server reject early; parser limits stop small bodies with pathological structures.

### 4.2. Do not turn “many layers” into “conflicting rules”

Limits across the body, DTO, database schema, and client SDK should be documented consistently. For example, allowing 1,000 characters for `name` in the API when the DB index limit is smaller leads to late failures or inconsistent writes.

### 4.3. Rejection does not always mean a 500 error

Oversized requests can return HTTP 413; invalid structure/fields are typically 400 or 422 per contract; unauthorized actions return 403 or 404 depending on resource-disclosure policy. Never leak stack traces or deserializer class names in responses.

## 5. Distinguishing JSON, BSON, POJO, and binary formats

| Format / representation | Where it shines | Risks to check |
|---|---|---|
| JSON | HTTP interoperability, human-readable, polyglot | Duplicate keys, number precision, depth, loose typing |
| BSON | MongoDB documents, rich data types | ObjectId/Decimal128/date/binary, operator injection when merging raw input |
| POJO/record | Typed domain model in Java | Mass assignment, coercion, polymorphic binding |
| Jackson tree (`JsonNode`) | Flexible payloads | Must enforce schema and limits manually |
| Java native serialization | Legacy object graph | Deserialization gadgets, object filters, compatibility |
| Protobuf | Strongly typed message schema | Unknown fields, nested/repeated unbounded payloads |
| Avro | Schema evolution in event streams | Reader/writer schema mismatch, resource limits |
| Redis string/hash | Cache and ephemeral state | Schema mismatch, stale data, untrusted cached payload |
| ZIP/GZIP/Base64 | Transport/storage encoding | Decompression bombs, expansion, CPU/memory pressure |

**Switching from JSON to BSON or Protobuf does not automatically make an API secure.** Formats have trade-offs, but validation, authorization, and resource budgets remain essential.

## 6. What is dangerous deserialization?

A system is unsafe when attacker-controlled bytes can dictate:

- Which object classes are instantiated.
- Which constructors/setters or lifecycle hooks are invoked.
- Excessively large or recursive object graphs.
- Side effects triggered during object construction.
- Unintended assignment of privilege fields or internal state.
- File paths, classpath lookups, URLs, or commands used during deserialization.

### 6.1. Java native serialization

Legacy Java has:

```java
ObjectInputStream in =
        new ObjectInputStream(untrustedInputStream);

Object value = in.readObject();
```

This is an **anti-pattern** for untrusted data. `readObject()` can execute object-reconstruction mechanisms and gadget chains on the classpath before business code has a chance to validate `value`.

**Avoid Java native deserialization for data received from clients, public brokers, or shared caches whenever possible.** Use schema-driven formats/typed DTOs and appropriately bounded parsers instead.

### 6.2. “Only deserialize classes I know” is not enough if the filter is weak

Checking `instanceof MyType` after `readObject()` is too late. Filters on classes, depth, references, and bytes must be applied **during** reading; even then, native serialization remains a higher-risk choice than structured data formats for untrusted inputs.

### 6.3. Do not confuse this with normal JSON→POJO binding

Having Jackson instantiate a specific DTO record from JSON with a narrow schema is different from letting the client choose any arbitrary Java class to instantiate. The risk depends on configuration, the classpath, and the allowed types.

## 7. Jackson polymorphic typing and gadget risk

Some JSON libraries support polymorphism via type metadata:

```json
{
  "@class": "some.package.UnexpectedType",
  "value": "..."
}
```

If an application lets the caller pick arbitrary classes via default typing or unrestricted `@JsonTypeInfo`, the deserializer can instantiate unintended types. Severity depends on the library, version, and classes present on the classpath.

### 7.1. Priority rules

- Bind input into concrete DTOs/records.
- Do not enable global default typing unconditionally for untrusted JSON.
- Do not accept unrestricted `Class`, `Object`, or open interface hierarchies when the client controls the type ID.
- If polymorphism is genuinely needed, use an **explicit allowlist** of subtypes/identifiers.
- Keep Jackson and dependencies updated per security policy.
- Minimize the classpath gadget surface and test with unexpected payloads.

### 7.2. Allowlist pattern with a business discriminator

Instead of letting the client send a Java class name:

```json
{
  "kind": "CARD",
  "lastFour": "4242"
}
```

The system maps `kind` through an enum/allowed subtypes:

```java
public enum PaymentMethodKind {
    CARD,
    BANK_TRANSFER
}
```

Depending on the architecture, sealed interfaces and explicit subtypes can be used, but **never use a client-supplied class name as a free-form factory key**.

### 7.3. Internally consumed data also needs review

Even when a payload comes from an internal DB, an `@type` field in legacy documents might have been written by a migration script/import or another actor. Evaluate the entire data path.

## 8. When you are forced to read Java native serialization

Some legacy systems may temporarily need to deserialize object streams. The safest policy is still to **phase out this format**. During the transition period:

- Only accept data from authenticated/controlled sources.
- Apply `ObjectInputFilter` with an allowlist and limits on depth/references/bytes.
- Block classes outside the contract before objects are constructed.
- Run in an environment with least privilege.
- Do not treat a filter as a substitute for reducing classpath/gadget exposure.
- Maintain a plan to migrate records to a schema-based format.

Conceptual Java example:

```java
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

ObjectInputStream in = new ObjectInputStream(source);

ObjectInputFilter filter = ObjectInputFilter.Config
        .createFilter(
                "maxdepth=12;maxrefs=2000;maxbytes=65536;"
                + "com.example.legacy.SafeRecord;"
                + "java.base/java.lang.String;!*"
        );

in.setObjectInputFilter(filter);
```

**This illustrates filter policy, not a recommendation to accept native deserialization from the Internet.** The types required for the actual object graph and the filter syntax must be tested against your JDK/version; the `!*` pattern rejects all remaining classes, which may break legacy records unless additional allowed types are listed. Only open the allowlist based on the contract; never replace it with broad package wildcards without evaluation.

## 9. Use DTOs instead of binding database entities directly

An error-prone design:

```java
@PostMapping("/users")
public UserDocument create(@RequestBody UserDocument doc) {
    return repository.save(doc);
}
```

If `UserDocument` has `role`, `tenantId`, `isVerified`, `creditLimit`, or `createdAt`, the caller can attempt to set them directly in the request.

### 9.1. Allowlist DTO

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateUserRequest(
        @NotBlank
        @Size(max = 80)
        String displayName,

        @Size(max = 240)
        String bio
) {}
```

The application constructs the entity:

```java
public UserDocument createUser(
        CreateUserRequest request,
        AuthenticatedPrincipal principal
) {
    UserDocument doc = new UserDocument();
    doc.setUserId(newId());
    doc.setTenantId(principal.tenantId());
    doc.setRole("MEMBER");
    doc.setVerified(false);
    doc.setDisplayName(request.displayName());
    doc.setBio(request.bio());
    return userRepository.save(doc);
}
```

### 9.2. Fields absent from the DTO cannot be written automatically

Even if the JSON sends `"role":"ADMIN"`, schema binding rejects it when strict-unknown mode is enabled, or at minimum does not map it onto the entity when the caller only binds to the DTO. A policy of **rejecting unknown fields** usually detects mistaken inputs and attacks earlier than silently ignoring them.

### 9.3. Do not take tenant from the request body

A resource's `tenantId`/`ownerId`/permissions must derive from the authenticated principal and authorization policy, not solely from a field sent by the client.

### 9.4. DTOs do not replace authorization

A legitimate user may edit their own `displayName` but not someone else's. Ownership must still be verified during service/database mutation.

## 10. Mass assignment / overposting in NoSQL

**Mass assignment** happens when an application binds fields en masse from an untrusted object into an entity without restricting the list of modifiable attributes.

Payload:

```json
{
  "displayName": "Alice",
  "role": "ADMIN",
  "isVerified": true,
  "balanceMinor": 999999999
}
```

If the application does:

```java
repository.save(objectMapper.convertValue(
        requestBody, UserDocument.class));
```

it can overwrite unauthorized fields, depending on the mapper, entity, and schema.

### 10.1. Use explicit field-level mapping

```java
Update update = new Update()
        .set("displayName", request.displayName())
        .set("bio", request.bio());
```

Do not convert a raw map from the client into an `Update` without controlling field names.

### 10.2. What if patch requests need flexibility?

You can accept a list of allowlisted field paths:

```text
allowed:
  displayName
  bio
  preferences.language

forbidden:
  role
  tenantId
  isVerified
  paymentAccount
```

Each path has its own validator and authorization rule; do not permit arbitrary paths such as `a.b.c`, `$set`, or array indexes into nested internal fields.

### 10.3. Server-generated fields

`id`, `version`, `createdAt`, `updatedAt`, `tenantId`, and `ownerId` are typically assigned by the server/authority. When the client participates in optimistic concurrency, only accept `expectedVersion` or an ETag per contract instead of letting the client modify `version` directly.

## 11. Strict JSON parsing: do not silently accept ambiguous structures

A payload with duplicate keys:

```json
{
  "role": "MEMBER",
  "role": "ADMIN"
}
```

Some parsers pick the first value, others pick the last, and others raise an error. If the API gateway and the application interpret it differently, authorization or filter policies can be bypassed.

### 11.1. Good policies

- Reject duplicate field names in JSON whenever possible.
- Do not allow concatenated JSON values where only the first value is read and the rest ignored.
- Reject trailing tokens.
- Enforce UTF-8 encoding and handle malformed sequences explicitly per contract.
- Reject unexpected fields rather than silently ignoring them on sensitive API commands.
- Avoid implicit coercion from string to number/boolean when the contract does not permit it.

### 11.2. Trailing data example

```text
{"amount":100}{"amount":999}
```

A parser that reads the first object and discards the remainder can cause security layers and logging to see different values. Enable failure on trailing tokens.

### 11.3. Valid JSON is not yet a valid command

```json
{
  "items": [],
  "limit": 999999999
}
```

Syntactically valid, yet potentially invalid in business rules or resource budgets.

## 12. Jackson: configuring a bounded parser

Jackson versions that support `StreamReadConstraints` (newer 2.x releases) let you cap nesting depth and token lengths before an oversized object graph is allocated.

Conceptual Spring/Java configuration example:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class SafeJsonMapperFactory {

    public static ObjectMapper create() {
        JsonFactory factory = JsonFactory.builder()
                .streamReadConstraints(
                        StreamReadConstraints.builder()
                                .maxNestingDepth(32)
                                .maxStringLength(16_384)
                                .maxNumberLength(128)
                                .build()
                )
                .build();

        factory.enable(
                JsonParser.Feature.STRICT_DUPLICATE_DETECTION
        );

        ObjectMapper mapper = new ObjectMapper(factory);
        mapper.enable(
                DeserializationFeature.FAIL_ON_TRAILING_TOKENS
        );
        mapper.enable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );

        // Do not enable default typing for untrusted data.
        return mapper;
    }
}
```

### 12.1. What do these limits actually protect against?

- `maxNestingDepth(32)`: prevents overly deep object/array nesting per parser semantics.
- `maxStringLength(16_384)`: limits string token length according to implementation units.
- `maxNumberLength(128)`: caps numeric token length.
- Strict duplicate detection: rejects duplicate object field names.
- Fail on trailing tokens: rejects extra JSON values/tokens after the root value.
- Fail on unknown properties: rejects fields absent from the bound DTO.

### 12.2. What do they NOT protect against yet?

- They do not replace an HTTP body byte cap.
- They do not automatically cap the element count of every array/map.
- They do not guarantee aggregate memory/CPU for the entire JSON stays under a specific threshold.
- They do not check domain business rules or tenant permissions.
- They do not limit database query cost when inputs are mapped to filters.
- They do not replace schema versioning or per-DTO validation.

### 12.3. Configuration in Spring Boot

Spring Boot may manage its own `ObjectMapper`/`JsonFactory`, HTTP message converters, and multiple mappers. Ensure constraints apply to the **exact mappers used for HTTP, Kafka, and caches**, and avoid accidentally instantiating a separate mapper without the same policy. The snippet above only defines a sample factory; it does not by itself guarantee the application's HTTP converter uses it.

### 12.4. Per-endpoint policies

Webhook events, user profiles, and file imports have different legitimate sizes. Allow a 16 KiB profile body and route multi-MiB batch imports through a dedicated streaming path; do not raise the site-wide limit to 50 MiB just for one import endpoint.

## 13. HTTP byte limits must sit before deserialization

Limiting JSON string length does not stop a body containing millions of short fields. A body limit at the reverse proxy/gateway/HTTP server is a required layer.

Illustrative policy:

| Endpoint | Illustrative body cap | Reason |
|---|---:|---|
| `POST /users` | 16 KiB | Small DTO |
| `PATCH /profiles` | 32 KiB | Single profile |
| `POST /orders` | 128 KiB | Bounded order lines |
| `POST /events/batch` | 512 KiB | Bounded batch |
| `POST /imports` | 10 MiB upload | Dedicated streaming/import path with its own quota |

These figures are illustrative only. Base them on the largest legitimate payload, encoding overhead, consistency requirements, and SLOs. Do not pick a fixed number without analyzing the workload.

### 13.1. `Content-Length` is not enough

A client can use chunked transfer encoding or omit the expected length. The server must **count actual received bytes** and abort once the cap is exceeded. Never trust the header as proof.

### 13.2. Body buffer memory

Some stacks buffer the entire body onto the heap before the controller is invoked. Configure the limit at the ingress/buffering point, not only via `@Size` after the body has been bound.

### 13.3. Concurrency limits

Even with a 64 KiB body, 50,000 concurrent requests can still consume massive resources. You need concurrent request budgets, timeouts, rate limits, and backpressure.

### 13.4. Error responses

Oversized bodies can typically return `413 Payload Too Large`. Do not wait for parsing to finish and then issue useless DB queries.

## 14. Arrays, maps, and field counts

Nesting depth and string length do not cap the total number of array entries:

```json
{
  "tags": ["a", "a", "a", "a", "a"]
}
```

An array with millions of elements still has a nesting depth of 1. An object with hundreds of thousands of short field names can also exhaust memory.

### 14.1. Field-specific caps

```java
import jakarta.validation.constraints.Size;
import java.util.List;

public record ProductTagsRequest(
        @Size(max = 20)
        List<@Size(min = 1, max = 32) String> tags
) {}
```

### 14.2. Post-binding validation is not enough for extreme payloads

DTO validation runs after parser and collection allocation. When you must stop extremes earlier, use a streaming parser or cap total tokens/elements alongside HTTP body caps and concurrency budgets.

### 14.3. Nested arrays

A DTO with `List<List<List<Object>>>` is hard to bound cleanly. Prefer schemas with finite depth and explicit limits at every level.

### 14.4. Deduplication

If tags must be unique, enforce uniqueness; a list of 20 identical entries can still distort business logic or produce duplicate index entries.

## 15. Numbers, money, and precision

JSON only defines a generic number syntax and does not standardize how every language represents large integers or exact decimals.

Example:

```json
{
  "quantity": 1,
  "priceMinor": 9007199254740993,
  "taxRate": 0.075
}
```

### 15.1. Do not use floating point for business money

Java `double` suffers from binary representation rounding errors. Use `long` minor currency units when currency/scale rules fit, or `BigDecimal` with an explicit rounding/scale policy.

### 15.2. Overflow

`priceMinor * quantity` on `long` can overflow if unchecked:

```java
long totalMinor = Math.multiplyExact(
        priceMinor,
        quantity
);
```

Bound inputs beforehand and translate arithmetic overflow into a proper domain error; never let values wrap into negative or corrupted amounts.

### 15.3. Limit the number of digits

A JSON number with millions of digits can cause CPU/memory pressure during parsing or `BigInteger` conversion. Use parser numeric token length limits and domain min/max bounds.

### 15.4. Fix scale and rounding

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("12.34");
BigDecimal fixed = price.setScale(
        2,
        RoundingMode.UNNECESSARY
);
```

`UNNECESSARY` throws an exception if rounding would be required; this fits APIs that demand exact input precision. If the domain permits rounding, choose the rounding mode explicitly and publish it in the contract.

### 15.5. Decimal128, long, and JSON strings

MongoDB BSON supports `Decimal128`, int32/int64, and other numeric types; driver mapping to `BigDecimal`/`Long` must be explicit. JavaScript clients have limited safe integer precision; consider transmitting identifiers or very large integers as strings per the API schema.

### 15.6. NaN, Infinity, and negative zero

Standard JSON does not allow `NaN`/`Infinity` tokens. Do not enable non-standard number parsing arbitrarily, and prevent such values from entering calculations or indexes if the domain does not define them.

## 16. Null, missing, empty, and data types

These four inputs can carry distinct meanings:

```json
{}
```

```json
{"bio": null}
```

```json
{"bio": ""}
```

```json
{"bio": " "}
```

### 16.1. PUT and PATCH

- `PUT` typically represents full replacement per API contract.
- `PATCH` must distinguish an omitted field (leave unchanged) from an explicit `null` (clear/delete) when clearing is supported.
- JSON Merge Patch has specific `null` semantics; JSON Patch uses explicit operation/path objects.
- Do not reuse the same DTO nullability and infer two contradictory meanings.

### 16.2. Prevent silent coercion

```json
{"enabled":"false"}
```

and:

```json
{"enabled":false}
```

have different types. If a parser coerces strings to booleans broadly, validation at the gateway and the application can diverge.

### 16.3. MongoDB null/missing query semantics

A `field: null` filter in MongoDB can also match documents where the field is absent, depending on query form. If business logic needs *field exists and equals null*, express the predicate explicitly. Do not assume `null == absent` across every engine.

### 16.4. Server defaults

Defaults should apply per contract when a field is missing, rather than silently overwriting an intentional `null` unless designed to do so.

## 17. Unicode, normalization, and string length

A name can have multiple Unicode sequences that render almost identically:

```text
é  (precomposed)
e + ◌́ (combining)
```

Some systems measure byte length, some count UTF-16 code units/characters, and others count grapheme clusters.

### 17.1. Specify the unit of length limits

`@Size(max=80)` on a Java `String` follows the validation provider's semantics for `CharSequence` length (typically UTF-16 code units), not necessarily 80 user-perceived graphemes. A single emoji can occupy multiple code units and bytes.

### 17.2. Bound by bytes when storing or transmitting

NoSQL document, cache key, and index limits may be enforced in bytes. Measure UTF-8 encoded byte length for byte-sensitive fields after applying your normalization policy.

### 17.3. When to normalize?

Emails, usernames, and identifiers may require canonicalization to prevent duplicate or confusable identities, but avoid blindly lowercasing or trimming all languages or display names without a business rule.

### 17.4. Invalid UTF-8

Reject or handle malformed byte sequences explicitly at the decoding boundary. Two decoding layers behaving differently can cause input interpretation mismatches.

### 17.5. Visually confusable characters

Two strings can look identical while having different Unicode code points; for usernames, domains, payment references, or resource slugs, enforce character allowlists and uniqueness rules accordingly.

## 18. Path traversal and field-path injection

NoSQL document updates frequently use **dot paths**:

```text
preferences.language
shipping.address.city
```

If the client chooses the field path:

```json
{
  "field": "role",
  "value": "ADMIN"
}
```

or:

```json
{
  "field": "tenantId",
  "value": "someone-else"
}
```

and the server calls `Updates.set(field, value)`, it can overwrite an unauthorized internal field.

### 18.1. Allowlist field paths

```java
public enum EditableProfileField {
    DISPLAY_NAME,
    BIO,
    LANGUAGE
}
```

Mapping:

```java
String path = switch (field) {
    case DISPLAY_NAME -> "displayName";
    case BIO -> "bio";
    case LANGUAGE -> "preferences.language";
};
```

### 18.2. Do not accept arbitrary nested paths

Paths starting or ending with dots, containing `$`, invalid array indexes, or vendor-specific syntax introduce semantic risk; more importantly, pointing to an unauthorized field is still a vulnerability even when the path contains only alphabetic characters.

### 18.3. Legitimate metadata maps

If business rules require user-defined keys, store them under a dedicated namespace and encode/validate keys so they cannot be interpreted as query or update operators. Also cap key count, key length, and total bytes.

## 19. NoSQL injection: root causes and defense layers

**NoSQL injection** occurs when untrusted input is interpreted as **command syntax, filters, operators, key paths, or query language** instead of strictly as a data value.

Common sources:

- Raw MongoDB query JSON merged directly from the request body.
- String concatenation in CQL/Cypher/SQL-like filters.
- Letting users submit full Elasticsearch Query DSL without restriction.
- Dynamic field/collection/index names taken straight from the client.
- Client-chosen regex strings with unbounded complexity.
- Redis commands or key patterns built from untrusted fragments.

### 19.1. Data is not code

Keep these components strictly separated:

```text
Trusted query structure
+ Bound user values
+ Trusted, allowlisted field names
+ Server-enforced tenant/ACL predicate
```

### 19.2. Parameterization alone is not enough if any field/operator is selectable

Prepared statements and builder APIs prevent one class of injection, yet letting a request pass `sortBy=anyField`, unbounded regexes, or 10,000 filter clauses can still exhaust resources or violate authorization. Add allowlists and query budgets.

### 19.3. Do not use manual escaping instead of parameterization

Rolling your own `replace("'", "''")` is insufficient across engines and operator syntaxes. Prefer bind APIs and query builders with well-defined semantics.

## 20. MongoDB: never merge raw client JSON into a filter

Anti-pattern:

```java
// Avoid: turning arbitrary JSON from a request directly into a BSON filter
Document filter = Document.parse(userSuppliedJson);
collection.find(filter).first();
```

A client can supply an operator object instead of a scalar value:

```json
{"password": {"$ne": null}}
```

If the endpoint expects password equality but accepts a raw filter, query semantics are altered. This payload is an **example for identifying an anti-pattern**, not a valid way to build authentication.

### 20.1. Use typed equality

```java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;

Bson filter = Filters.and(
        Filters.eq("tenantId", principal.tenantId()),
        Filters.eq("username", request.username())
);
```

Here `request.username()` is treated as a **value**, not parsed into operators. For authentication, you still need proper password hashing, rate limits, and a secure authentication mechanism; never authenticate by querying plaintext passwords via a client-supplied NoSQL filter.

### 20.2. Tenant predicates must be attached server-side

Do not simply take `tenantId` from JSON and trust it. Enforce principal-derived scope and authorization on reads and mutations.

### 20.3. Use builders for updates

```java
import com.mongodb.client.model.Updates;

Bson update = Updates.combine(
        Updates.set("displayName", request.displayName()),
        Updates.set("bio", request.bio())
);
```

Do not let requests pass `$set`, `$inc`, or `$unset` when the API is only supposed to edit profile fields.

### 20.4. Do not expose raw aggregation pipelines to callers

MongoDB aggregation operators are powerful; a user-supplied pipeline could access other collections or generate heavy load depending on privileges. Provide predefined, parameterized, RBAC-protected queries instead.

## 21. MongoDB BSON: ObjectId, dates, decimals, and binary

A BSON document can contain:

```text
ObjectId
Date
Decimal128
Binary
Int32 / Int64 / Double
Array / EmbeddedDocument
```

### 21.1. ObjectId

A string like `"123"` is not a valid `ObjectId`. If a route expects an `ObjectId`, validate its format before calling constructors/drivers and return 400 rather than 500.

```java
import org.bson.types.ObjectId;

if (!ObjectId.isValid(rawId)) {
    throw new IllegalArgumentException(
            "Invalid identifier"
    );
}
ObjectId id = new ObjectId(rawId);
```

### 21.2. Decimal128

BSON `Decimal128` is not equivalent to a JSON `double`. Control precision and scale explicitly when mapping to `BigDecimal` for monetary fields.

### 21.3. Date

BSON `Date` generally represents an instant in time (timestamp) at driver/format resolution; distinguish `Instant` from `LocalDate`, time zones, and ISO-8601 parsing. Do not implicitly treat the server's local timezone as business policy.

### 21.4. Binary

A Base64-encoded binary field can decode into a large byte payload. Enforce byte caps both before and after decoding, not just `@Size` on the string.

### 21.5. Array types

MongoDB document/array size limits may reject an oversized write, but the Java parser can consume large amounts of heap beforehand. Block oversized arrays at the API boundary.

## 22. Cassandra CQL: prepared statements

Anti-pattern:

```java
String cql = "SELECT * FROM users WHERE username = '"
        + userInput + "'";
session.execute(cql);
```

If `userInput` contains special syntax, the server can interpret it as part of the CQL statement. Use bind variables:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement prepared = session.prepare(
        "SELECT user_id, display_name "
        + "FROM users_by_username WHERE username = ?"
);

BoundStatement bound = prepared.bind(request.username());
session.execute(bound);
```

### 22.1. Parameter binding has a defined scope

Placeholders are for **values**, not arbitrary identifiers or CQL structure. Table names, column names, `ORDER BY` clauses, and query shapes must come from an allowlist or server code.

### 22.2. Require valid partition keys

An injection-safe query can still be rejected or trigger a heavy scan if the schema does not support it. `ALLOW FILTERING` is not a safe fix for arbitrary public endpoints.

### 22.3. Page size and timeout

Bound page size/token behavior, timeouts, and result iteration. A `SELECT` returning millions of rows can exhaust memory if Java collects all rows into a list.

### 22.4. Data type validation

CQL `uuid`, `timestamp`, `decimal`, and `bigint` require clean mapping. Do not accept arbitrary strings and try parsing them late inside the DAO with unhandled exceptions.

## 23. Neo4j Cypher and graph query parameters

An anti-pattern:

```java
String cypher = "MATCH (u:User {name:'"
        + userInput + "'}) RETURN u";
```

Use parameters instead:

```java
import org.neo4j.driver.Query;
import org.neo4j.driver.Values;

Query query = new Query(
        "MATCH (u:User {tenantId: $tenantId, name: $name}) "
        + "RETURN u LIMIT 20",
        Values.parameters(
                "tenantId", principal.tenantId(),
                "name", request.name()
        )
);
```

### 23.1. Do not let callers pick raw labels or relationship types

If you allow `MATCH (n:<userProvidedLabel>)` via string concatenation, the label is query syntax, not a bound value like `name`. Use an enum/allowlist to select from predefined queries.

### 23.2. Avoid unbounded graph traversals

An unbounded variable-length traversal on a large graph can cause CPU/memory exhaustion. Cap hops, fan-out, result size, timeouts, and enforce authorization.

### 23.3. Row-level / graph-level ACLs

Binding `tenantId` in one match clause does not replace proper authorization design across relationship paths or linked cross-tenant data.

## 24. DynamoDB expressions: separate names and values

DynamoDB supports building condition/filter/update expressions with placeholders:

```text
#s = :expected
```

Illustrative Java SDK v2 example:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;

UpdateItemRequest update = UpdateItemRequest.builder()
        .tableName("Orders")
        .key(Map.of(
                "orderId",
                AttributeValue.builder().s(orderId).build()
        ))
        .updateExpression("SET #s = :newStatus")
        .conditionExpression("#s = :expected")
        .expressionAttributeNames(Map.of(
                "#s", "status"
        ))
        .expressionAttributeValues(Map.of(
                ":newStatus",
                AttributeValue.builder().s("PAID").build(),
                ":expected",
                AttributeValue.builder()
                        .s("PENDING").build()
        ))
        .build();
```

### 24.1. Why ExpressionAttributeNames?

Use aliases for attribute names and placeholders for values. Dynamic table or field names still require allowlists and authorization; an expression builder does not enforce business permissions on its own.

### 24.2. `conditionExpression` as an invariant guard

When business logic requires transitioning `PENDING → PAID` only from the expected state, an atomic condition at the source prevents races between concurrent writers. Input validation cannot replace atomicity.

### 24.3. Restrict `Scan` and filters

An API that lets users submit arbitrary filter JSON and then runs `Scan` on the backend can burn through RCU/cost even when no syntax injection occurs. Restrict access paths and request capacity.

### 24.4. The SDK does not replace schema checks

`AttributeValue` supports string/number/list/map/binary variants. The adapter must know which type each field expects rather than converting arbitrary JSON nodes into arbitrary DynamoDB `AttributeValue` shapes.

## 25. Elasticsearch/OpenSearch: bounding Query DSL

Search APIs often expose rich query DSLs. A client-crafted payload:

```json
{
  "query": {
    "regexp": {
      "title": ".*"
    }
  },
  "size": 1000000
}
```

can be extremely expensive, depending on the index, query, and configuration. Security is not just preventing code injection; it also means **bounding search cost**.

### 25.1. Do not accept raw DSL when unnecessary

The frontend can send:

```json
{
  "text": "database",
  "category": "books",
  "sort": "NEWEST",
  "limit": 20
}
```

The backend maps this to a predefined query builder, attaches the tenant filter, and clamps the limit.

### 25.2. Controls

- Allowlist searchable and sortable fields.
- Cap `size` and pagination depth.
- Enforce query timeouts/deadlines and cancellation policies.
- Disallow user-supplied scripting or arbitrary regex/fuzzy/wildcard query costs.
- Enforce tenant/ACL filters server-side.
- Apply rate limits and per-user/tenant query budgets.
- Control total hits, scroll, and PIT lifecycles and resource usage.

### 25.3. Search results need output encoding

A document from a search index contains user-supplied fields. When rendering in HTML/UI, apply context-aware output escaping to prevent stored XSS, even though the data came through NoSQL.

### 25.4. Document index names

Do not let clients pick arbitrary indexes or aliases that the service account can read; doing so can cross data boundaries.

## 26. Redis: keys, commands, and pattern scope

Redis exposes a key-value interface, yet string-based input still introduces risks:

```text
GET session:<user-id>
HSET user:<id> field value
SCAN MATCH pattern
EVAL script ...
```

### 26.1. Server-chosen namespaces

A key can be structured as:

```text
app:v1:tenant:<trusted-tenant-id>:user:<validated-user-id>
```

Never concatenate a client-supplied `tenantId` to construct keys that access another tenant's data.

### 26.2. Key encoding

If identifiers may contain `:` or wildcard characters, encode them or use a structured key formatter to prevent collisions. In Redis Cluster, hash tags `{...}` dictate slot routing; never let callers manipulate hash tags to cause hotspots or cross-slot behavior.

### 26.3. SCAN vs KEYS

An endpoint that “lists all keys matching a user pattern” can overload the server, leak data, or block Redis if an inappropriate command is used. Restrict permissions, prefix scope, and per-page work budgets. `SCAN` can also be expensive over a large keyspace and is not an authorization filter on its own.

### 26.4. Lua/command selection

Never allow untrusted clients to choose Redis command names or raw Lua scripts. Use predefined operations, Redis ACLs, and time/resource bounds.

### 26.5. Cache poisoning

JSON read from Redis could have been written by another service or become stale. Deserialize through a typed DTO with `schemaVersion`; never use a Redis payload to grant new roles or authorization without checking authoritative policy.

## 27. Field-name injection, sorting, and dynamic queries

An endpoint might accept:

```text
GET /products?sortBy=price&direction=desc
```

The risk point is that **both field name and sort direction affect query syntax**.

### 27.1. Use enums

```java
public enum SortField {
    PRICE,
    CREATED_AT,
    NAME
}

public enum SortDirection {
    ASC,
    DESC
}
```

Define a fixed mapping:

```java
String fieldName = switch (sortField) {
    case PRICE -> "priceMinor";
    case CREATED_AT -> "createdAt";
    case NAME -> "nameNormalized";
};
```

Never concatenate raw `sortBy` input straight into a CQL/Cypher query or Mongo field path.

### 27.2. Sorting affects performance

Even a valid field might lack an index or force an in-memory sort over millions of records. Only allowlist sorts backed by your query plans and capacity budget.

### 27.3. Safe filter DSL

If advanced filtering is required, design a narrow AST/grammar with strict limits:

```text
max predicates = 8
max nesting depth = 3
allowed operators = EQ, IN, RANGE
max IN values = 20
allowed fields = known indexed fields
```

Then translate the AST into native query builders; never parse a raw user query language.

## 28. Regex injection and ReDoS risk

Many APIs provide search over names, customer codes, or descriptions. If the backend accepts **verbatim user-supplied regexes**, two risks arise:

1. Users can steer pattern matching outside the intended search semantics.
2. A regex with heavy backtracking can consume excessive CPU (*Regular Expression Denial of Service – ReDoS*).

### 28.1. Distinguish literal search from regex search

If a user enters:

```text
a.*b
```

and the goal is to find **strings containing the literal characters `a.*b`**, the backend must not turn it into a regex matching any string starting with `a` and ending with `b`.

### 28.2. Preferred policy

- Use exact/prefix search or an appropriately configured full-text index.
- Do not allow arbitrary regexes from a public API unless truly necessary.
- If advanced patterns are supported, restrict to a narrow grammar/operator set and bound complexity, pattern length, scan scope, and time/CPU.
- Enforce query deadlines and cap result sizes.
- Do not treat a 100-character regex length cap as a complete solution to ReDoS.

### 28.3. Creating literal patterns when genuinely needed

In Java:

```java
import java.util.regex.Pattern;

String literal = Pattern.quote(request.searchText());
Pattern pattern = Pattern.compile(literal);
```

This escapes specifically **for the Java regex engine**. For MongoDB query regexes, the PCRE engine has its own semantics; verify how the driver transmits patterns and whether indexes can be used. A literal regex does not replace a query cost limit.

### 28.4. Case-insensitive search

Lowercasing is not uniformly accurate across all Unicode locales/collations; consider a normalized search field, collation/index, or a full-text engine suited to your requirements.

## 29. Pagination, limits, and data read cost

An endpoint accepting `limit` can be abused:

```text
GET /orders?limit=100000000
```

Even with a safe query filter, the database and Java mapper can read excessive data.

### 29.1. Enforce bounds

```java
public static int boundedPageSize(
        Integer requested
) {
    int defaultSize = 20;
    int maxSize = 100;

    if (requested == null) {
        return defaultSize;
    }
    if (requested < 1 || requested > maxSize) {
        throw new IllegalArgumentException(
                "pageSize must be within [1, 100]"
        );
    }
    return requested;
}
```

### 29.2. Clamp or reject?

- **Clamp:** client sends `1_000` and server returns 100; if chosen, the API contract must clearly document the effective limit.
- **Reject:** return 400 when out of range; makes bugs/abuse easier to detect and keeps request semantics transparent.
  
No single choice fits every API; whichever you pick, apply it consistently.

### 29.3. Deep offsets

`offset=1_000_000` can force expensive scans and sorts. For large datasets, prefer continuation tokens or keyset pagination aligned with the storage model, plus page/depth caps if needed.

### 29.4. Continuation tokens

Never store unauthenticated tenant or permission metadata inside a continuation token without integrity protection. Tokens may need signing, encryption, or server-side storage depending on metadata; still validate expiration, query fingerprint, and principal scope.

### 29.5. Per-request work budgets

Bound the **amount scanned**, not just the number of returned results. A query returning 10 items that scans 10 million documents can still cause a DoS or cost spike.

## 30. Bounding NoSQL query complexity

A query-builder API can still leave the door open to abuse even when every value is safely bound.

For example, a user requests:

```text
OR 1,000 clauses
IN 100,000 values
sort by unindexed field
regex/fuzzy search on every field
graph traversal 50 hops
aggregation with many nested stages
```

### 30.1. Query budget model

Define a budget such as:

```text
maxPredicates = 8
maxBooleanDepth = 3
maxInValues = 20
maxSortFields = 2
maxPageSize = 100
maxTraversalHops = 4
maxAggregationStages = 5
maxExecutionTimeMs = 300
```

These are illustrative values, not rigid recommendations for every application.

### 30.2. Query allowlist

A smaller application may be safer exposing **fixed query patterns**:

- `GetById`
- `ListByTenantAndCreatedAt`
- `SearchProductsByText`
- `OrdersByCustomerAndStatus`

instead of accepting an arbitrary filter DSL from callers.

### 30.3. Explain plans and indexes

Before launching a new search API, inspect query plans and run representative queries against a large dataset. Input validation may pass while an unindexed query proves prohibitively expensive.

### 30.4. Authorization differs from cost control

A request capped at `limit=100` can still read another tenant's data if the query lacks a tenant predicate. Cost controls are not authorization controls.

## 31. Compression and decompression bomb risks

A request may declare GZIP compression. A few kilobytes of compressed bytes can expand into hundreds of MiB or more.

```text
Compressed 8 KiB
       |
       v
Decompress
       |
       v
Expanded 400 MiB
       |
       v
JSON parse / object allocation
```

### 31.1. Two distinct limits

- `maxCompressedBytes`: bytes received over the network.
- `maxDecompressedBytes`: bytes produced after decompression.

An HTTP content-length cap **before decompression** does not bound the expanded body.

### 31.2. Budgeted streaming decompression

Never call a helper that reads the entire stream into an unbounded byte array. Decompress buffer by buffer while counting expanded bytes, and abort as soon as the threshold is exceeded.

Pseudocode:

```text
read compressed stream
create bounded decompressor
while bytes available:
    chunk = decompressor.read(buffer)
    decompressedTotal += chunk.length
    if decompressedTotal > endpointMax:
        reject 413
    feed bounded parser
```

### 31.3. CPU budget

Small compressed inputs can still burn substantial CPU during processing. Add timeouts, concurrency caps, and request throttling; a byte cap alone does not protect CPU.

### 31.4. Multiple compression/proxy layers

If payloads traverse a reverse proxy, service mesh, and application decoder, know which layer decompresses and enforces sizes. Avoid a mismatch where the proxy checks the compressed size while the application receives an unbounded expanded body.

## 32. ZIP imports, Base64, and binary payloads

Endpoints accepting ZIP/NDJSON/CSV uploads introduce distinct risks.

### 32.1. ZIP

When accepting ZIP files:

- Bound both compressed size and total uncompressed bytes.
- Cap entry count and nested archive depth.
- Reject dangerous filesystem extraction paths (`../`, absolute paths, symlink traversal).
- Validate file types and extension/content mismatches.
- Never extract blindly using untrusted filenames.
- Bound CPU/time and disk quota.

### 32.2. Base64

Base64 strings expand to roughly 4/3 the size of the raw bytes. Cap **both the encoded string length and the decoded byte length**, and avoid embedding huge images/videos inside small JSON API fields by design.

### 32.3. NDJSON

When importing multi-line JSON streams, cap:

- Bytes per line.
- Record count.
- Total expanded bytes.
- Depth and field count per record.
- Batch size and total processing time.
- Transaction and partial-failure semantics.
- Schema version and deduplication.

### 32.4. CSV/formula injection differs from deserialization

A CSV export containing user-provided strings starting with spreadsheet formula characters can trigger formula injection when opened in spreadsheet software. That is **output encoding** for the consumer context rather than NoSQL query injection, yet it still requires control at the export boundary.

## 33. Streaming parsing and backpressure

A 1-million-item JSON array should not by default be bound into an in-heap `List<Object>` before processing begins.

```text
HTTP upload
    |
    v
Streaming decoder
    |
    v
Validate record
    |
    v
Bounded queue
    |
    v
NoSQL batch writer
```

### 33.1. When to use streaming

- Bulk imports.
- NDJSON event ingestion.
- CDC feed consumption.
- Data migrations.
- Large exports/restores.
- Analytics ingestion.

### 33.2. Do not exhaust memory with unbounded batching

Bound `batchSize`, `queueCapacity`, outstanding DB writes, buffered bytes, and timeouts. A batch of 1,000 items at 2 MiB each already consumes nearly 2 GiB of payload before object overhead.

### 33.3. Backpressure

If ingress arrives at 5,000 records/s while the sink writes 2,000 records/s, the backlog grows by 3,000/s. Without capacity and admission controls, memory or disk will be exhausted.

### 33.4. Transaction size

An import of 100,000 items does not necessarily belong inside a single transaction. Pick an appropriate batch/partition scope and publish clear partial-success, retry, and idempotency contracts.

### 33.5. Request cancellation

A client disconnect does not guarantee that in-flight DB writes roll back. For asynchronous imports, use operation IDs, clear accepted/committed states, and well-defined cancellation semantics.

## 34. Where does schema validation belong?

An essential layering structure:

```text
Wire schema
   |
DTO schema
   |
Domain invariant
   |
Database schema/index/constraint
   |
Consumer/read model schema
```

### 34.1. Wire schema

JSON Schema/OpenAPI/Protobuf/Avro can describe field types, required/optional attributes, arrays, ranges, and nested structures.

### 34.2. DTO schema

Java records and Bean Validation verify values right after binding.

### 34.3. Domain invariants

Rules such as `startAt < endAt` or `quantity <= available` require domain logic or atomic source conditions rather than `@Size` alone.

### 34.4. Database validation

MongoDB supports collection validators with JSON Schema semantics; other NoSQL engines offer their own type systems and constraints. Database validation is a defense-in-depth layer, not a replacement for API byte limits or authorization.

### 34.5. Schema evolution

An older event might have `status` while a newer one has `payment.state`; consumers must inspect versions to migrate cleanly. Never turn on “ignore everything unknown” if doing so drops security-critical fields.

## 35. Using Bean Validation for Java REST APIs

Clear DTO example:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

public record CreateOrderRequest(

        @NotBlank
        @Size(max = 64)
        String customerReference,

        @NotNull
        @Size(min = 1, max = 25)
        List<@Valid LineRequest> lines
) {
    public record LineRequest(
            @NotBlank
            @Size(max = 50)
            String sku,

            @Min(1)
            @Max(100)
            int quantity
    ) {}
}
```

Controller:

```java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping("/orders")
    public ResponseEntity<OrderResult> create(
            @Valid @RequestBody CreateOrderRequest request
    ) {
        OrderResult result = service.create(request);
        return ResponseEntity.ok(result);
    }
}
```

`OrderService` and `OrderResult` are application types you implement separately. This snippet only illustrates **binding and validation**—not authentication, transactions, or idempotency.

### 35.1. Where does `@Valid` go?

Place `@Valid` on `@RequestBody` and on nested elements so validation cascades downward. Your provider/Spring version and classpath must include a compatible Bean Validation implementation.

### 35.2. List caps

`@Size(max=25)` rejects requests with too many lines **after binding**, so you still need an HTTP body cap before the parser.

### 35.3. Primitive values

`int quantity` defaults to 0 if unmapped in some binding mechanisms; when distinguishing missing from 0 matters, use `Integer` with `@NotNull`. The sample DTO has `@Min(1)` so 0 is rejected, yet `Integer` makes required-field semantics clearer.

### 35.4. Cross-field relationships

Use custom validators or service logic when constraints span multiple fields. Avoid stuffing entire domain rules into regex annotations.

## 36. Cross-field validation and business invariants

Scheduling example:

```json
{
  "startAt": "2026-11-14T10:00:00Z",
  "endAt": "2026-11-14T09:00:00Z"
}
```

Both strings are valid ISO-8601 timestamps, yet `endAt` precedes `startAt`, making the request invalid.

### 36.1. Multi-layer validation

```text
Syntactic: Instant parses successfully
Structural: start/end are non-null
Semantic: end > start
Authorization: resource belongs to the right tenant
Concurrency: slot has not been claimed by someone else
Atomicity: claim at the source guarded by condition
```

### 36.2. Concurrent invariants cannot be solved by DTO validation

Two clients both send `quantity=1`, both read `inventory=1`, and the system can still oversell if the backend merely does `read → check → write`. Use atomic updates, CAS, or transactions at the source with appropriate scope.

### 36.3. Idempotency keys

Order/payment creation APIs can accept an idempotency key with length/charset caps and scope checks tied to the principal. Do not let clients submit unbounded keys to create millions of states or cross tenant boundaries.

## 37. Least privilege at the output serializer and response DTO layer

Serialization works in the **outbound** direction too. A database entity might contain:

```java
class UserDocument {
    String id;
    String email;
    String passwordHash;
    String resetTokenHash;
    String tenantId;
    String role;
    String displayName;
    String internalNotes;
}
```

Returning `UserDocument` directly over REST can leak sensitive data even when input handling is spotless.

### 37.1. Response DTO

```java
public record PublicUserResponse(
        String id,
        String displayName
) {}
```

### 37.2. Do not rely solely on `@JsonIgnore`

Annotations help, yet an entity shared across multiple contexts is easily modified in ways that leak newly added fields. An allowlisted response DTO keeps the exposed contract explicit.

### 37.3. Role-specific projections

Admin responses differ from public responses. The service must authorize before choosing the DTO; never accept `"view":"admin"` from a query parameter and switch to an admin serializer unverified.

### 37.4. Logging and tracing

Do not log entire serialized DTOs when they contain access tokens, PII, OTPs, or payment details. Log an explicit allowlist of safe fields and correlation IDs instead.

## 38. Encrypt, sign, and compress do not replace validation

A payload pipeline:

```text
Serialize -> Compress -> Encrypt -> Send
```

and:

```text
Receive -> Decrypt -> Decompress -> Parse -> Validate
```

Each step carries its own risks:

- Encryption provides confidentiality when keys, nonces, and modes are managed properly.
- Authentication/MACs/signatures provide integrity and authenticity per contract.
- Compression reduces transfer bytes but introduces expansion-bomb risks.
- Schema parsers need size, depth, and type caps.
- Authorization requires principal and resource context.

### 38.1. Do not deserialize before verifying when the protocol requires authentication first

For signed webhooks, you often must verify the signature over the raw bytes properly, validate timestamps and replay windows, and only then parse the bounded payload. Avoid reserializing JSON before verifying signatures if the protocol signs the **raw request body**.

### 38.2. Do not trust a payload just because it is encrypted

If an attacker could influence the plaintext before a service encrypted it, the decrypted data can still be invalid or malicious.

### 38.3. Avoid inappropriate compression alongside sensitive data

In certain protocols, combining compression with secrets and attacker-controlled content creates side channels. Review the threat model and protocol specification before enabling compression arbitrarily.

## 39. Caches and message brokers also need schemas and limits

A system using Kafka or Redis Streams may consume messages published by multiple producers:

```text
Order Service
     |
     v
Kafka topic
     |
     v
Java Consumer -> deserialize -> update NoSQL
```

### 39.1. Consumers must not deserialize arbitrary `Object` types

Use a typed envelope:

```java
public record EventEnvelope<T>(
        String eventId,
        String eventType,
        int schemaVersion,
        T payload
) {}
```

In real implementations, `T` must be bound via a registry/mapping of **allowed event types**, never by a class name supplied by the producer.

### 39.2. Event size

Kafka brokers/topics enforce message size limits; producers, client deserializers, and application logic need caps as well. Never assume the broker's max message size protects every nested payload after decompression.

### 39.3. Unknown event versions

Do not silently map a newer event version into an older object if required fields would be dropped. Maintain compatibility policies, quarantine/DLQ handling based on event criticality, and alerts.

### 39.4. Retries and poison messages

One invalid payload can be redelivered indefinitely and stall a partition. Enforce retry limits, classify parsing/validation failures, route to DLQ/quarantine, and ensure visibility and recovery workflows.

### 39.5. Idempotency

Events can be redelivered; NoSQL mutations need stable `eventId` or aggregate versions to prevent duplicate side effects. Validation does not replace deduplication or transactions.

## 40. CDC deserialization: before/after images and schema drift

Change Data Capture carries mutations from the source DB:

```json
{
  "operation": "UPDATE",
  "key": {"orderId":"O100"},
  "after": {"status":"PAID"},
  "schemaVersion": 3
}
```

### 40.1. Raw CDC may not carry the full document

An update event may only contain deltas. If the consumer deserializes it as a complete `OrderDocument`, required fields can be missing, producing incorrect nulls or defaults.

### 40.2. Deletes

Delete events may contain only the document key and `after=null`. Do not let a generic mapper crash and treat deletes as malformed events stuck in endless retries.

### 40.3. Schema migrations

Historical records use older schemas; consumers need version-aware reader logic or clear migration paths.

### 40.4. Deleted PII

Before-images and CDC logs may still retain data a user requested to delete. Enforce retention, redaction, and deletion propagation; avoid logging raw before-images to observability backends.

### 40.5. Quotas and backpressure

An abnormal event payload can trigger consumer OOM or stall the entire stream. Bound decode size, timeouts, schemas, DLQs, and sink work budgets.

## 41. JSON Schema and database validators

A JSON Schema concept:

```json
{
  "type": "object",
  "required": ["name", "priceMinor"],
  "additionalProperties": false,
  "properties": {
    "name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "priceMinor": {
      "type": "integer",
      "minimum": 0,
      "maximum": 100000000
    }
  }
}
```

Such schemas constrain structure before the application consumes the data; pick an appropriate validator and dialect, and check type coercion, recursion, and validation resource cost.

### 41.1. MongoDB collection validation

MongoDB supports `$jsonSchema` using its own BSON/schema validation syntax. Do not blindly copy an external JSON Schema into MongoDB, as formats, types, and supported keywords differ.

### 41.2. Database constraints as defense-in-depth

Even if an application validator misses a case, the database can still reject malformed documents. Yet if an endpoint accepts 500 MiB of JSON, a database validator will not prevent the upstream network and parse cost.

### 41.3. Error handling

When the database rejects a write due to validation, mapping it to 4xx vs 5xx depends on root cause: input violating the contract is 4xx; a server-side mapping bug is an internal error requiring alerts. Never expose sensitive internal schemas in responses.

### 41.4. Schema drift

Services running different schema versions can read/write incompatibly. Use expand-migrate-contract rollouts and contract tests.

## 42. Bounding processing time and resources

A tiny input can make the DB run an expensive query:

```text
Request body: 100 bytes
Query: scan hundreds of millions of documents
```

Therefore you need a **resource budget** beyond the parser.

### 42.1. Deadline checkpoints

- Network receive timeout.
- JSON parse deadline/budget.
- Handler/request total deadline.
- Connection pool wait timeout.
- Driver/database query timeout.
- Total pagination/stream operation time.
- Broker consumer processing deadline.

### 42.2. Timeouts do not mean the operation did not commit

A timed-out write may already have committed in NoSQL while the response was lost. Use idempotency keys / expected versions and verify authoritative state on retry.

### 42.3. Concurrency bulkheads

Limit concurrent expensive queries and import jobs; isolate executors/thread pools or quotas for heavy endpoints so they cannot starve the rest of the API.

### 42.4. Per-tenant rate limits

A single tenant sending thousands of syntactically valid payloads can still exhaust CPU and DB capacity. Rate limits and query budgets protect availability and fairness.

### 42.5. DB quotas

Some managed NoSQL services bill by request units or provisioned capacity; early validation and request caps help protect cost, though actual consumed capacity must still be monitored.

## 43. Error handling without leaking internal data

A response should describe why input was invalid at an appropriate level of detail:

```json
{
  "type": "https://example.invalid/problems/invalid-input",
  "title": "Invalid request body",
  "status": 400,
  "detail": "The request has invalid fields or exceeds limits",
  "requestId": "req-123"
}
```

The URL is illustrative only.

### 43.1. Do not return stack traces

Avoid leaking class names, internal field names, collection names, connection strings, SQL/CQL/aggregation statements, and stack traces.

### 43.2. Do not echo malicious payloads back

An error response reflecting the raw body can cause stored or reflected injection in log viewers or frontends.

### 43.3. Error classification

| Case | Typical HTTP status |
|---|---|
| Body exceeds cap | 413 |
| Malformed JSON | 400 |
| Duplicate key / unknown field | 400/422 per API |
| Field exceeds size/range | 400/422 |
| Not authorized to modify resource | 403/404 per policy |
| Too many requests | 429 |
| Query deadline exceeded | 503/504 or API-specific semantics |
| Server mapper bug | 500, internal log/alert |

### 43.4. Error consistency

If the gateway rejects at the body-size layer while the app rejects at the DTO layer, response formats may diverge. Standardize formats across the API gateway and controller advice where supported.

## 44. Auditing and observability for input abuse

Useful signals:

- HTTP 400/413/422/429 counts per endpoint.
- JSON parse errors and duplicate-key rejections.
- Payload bytes and estimated decoded bytes.
- Max nesting-depth violations.
- DTO constraint violations by category.
- Unknown-field and type-coercion attempts.
- Query timeouts/throttling and scanned-records cost.
- Regex/aggregation/graph traversal rejections.
- Authentication/authorization failures.
- Tenant quota exhaustion.
- Broker poison messages and DLQ depth.
- Deserialization time, CPU, GC, and heap allocation.
- Serialization output size and PII leakage alerts.

### 44.1. Never attach raw user-provided values as metric labels

Do not emit a metric tag like `invalidValue="long-attack-string..."`; it causes high-cardinality explosions and leaks data. Record finite categories and endpoint/operation labels instead.

### 44.2. Logs themselves can be an attack target

Untrusted strings containing newlines or control characters can forge log entries if logged raw. Use structured logging with appropriate escaping/sanitization and strict payload truncation.

### 44.3. Observe before and after changing limits

When lowering JSON size caps, monitor 413 rates and client compatibility. When raising limits, watch memory, GC, DB load, and abuse patterns to assess the changed risk.

### 44.4. Do not treat every validation error as an attack

Client bugs, unsynchronized schema rollouts, or broken integrations also trigger 400/422 responses. Investigate by tenant, version, and pattern rather than blocking indiscriminately.

## 45. Case study A: MongoDB login filter accepting a raw object

**Context:** An endpoint receives JSON username/password, and the backend merges the body directly into a MongoDB filter.

Failure path:

```text
JSON object from client
        |
        v
Document.parse / merge into filter
        |
        v
MongoDB query
```

### 45.1. Root cause

A value intended to be a string was interpreted as an object containing database operators. The client controlled query structure.

### 45.2. Remediation

1. Define a DTO where `username` and `password` are strings with length caps.
2. Reject JSON objects/arrays where a field requires a string.
3. Look up the user with typed equality `Filters.eq("username", value)`.
4. Verify passwords using a secure password-hashing verifier rather than querying plaintext passwords.
5. Enforce rate limits, lockout/throttling, and auditing per security policy.
6. Avoid account enumeration in responses.
7. Test with mismatched-type and operator payloads.
8. Keep pool/query timeouts and an index on `username`.

### 45.3. Do not fix solely with a regex blocklist

Blocking the substring `$ne` in `username` does not fix accepting arbitrary objects/operators or alternative payload syntaxes. Data must be separated from query structure.

## 46. Case study B: Spring endpoint allowing `role` modification

**Context:** The API binds directly to the entity:

```java
@PutMapping("/profile")
public UserDocument update(
        @RequestBody UserDocument body
) {
    return repository.save(body);
}
```

A user can submit `isAdmin`, `tenantId`, `credits`, version metadata, or someone else's ID.

### 46.1. Analysis

- Mass assignment.
- No identity binding to the authenticated principal.
- Missing authorization.
- Potential lost updates when saving blindly.
- Potential leakage of secrets if the entity is returned.

### 46.2. Redesign

```text
Authenticated principal
       |
Typed UpdateProfileRequest DTO
       |
Validate allowed fields
       |
Read/authorize source resource
       |
Atomic conditional update by tenant+id+version
       |
PublicProfileResponse DTO
```

### 46.3. Do not rely on `@JsonIgnore` as the sole access policy

Another mapping or serialization path can bypass the annotation, or newly added fields might lack it. Dedicated DTOs and explicit update fields are far clearer.

### 46.4. Testing

Payloads containing `role`, `tenantId`, or `balanceMinor` must be rejected or have zero effect on the source; the API must never leak restricted fields in the response.

## 47. Case study C: Tiny JSON, hugely expensive query

A search endpoint receives:

```json
{
  "query": "*",
  "sort": "unindexedField",
  "limit": 1000000
}
```

The body is only a few dozen bytes yet asks to scan the entire index.

### 47.1. Mistake

Setting only a body cap and `@NotBlank`, with no query cost model.

### 47.2. Solution

- Text length caps and a restricted grammar.
- Indexed sort-field allowlist.
- Page size and offset caps.
- Query templates/builders instead of raw DSL.
- Database timeouts and scanned-work budgets where available.
- Per-tenant rate limits.
- Monitoring of request units, CPU, and query latency.
- Optional async export for legitimate large-dataset extraction use cases.

### 47.3. Safe result output

Return only required DTO fields; sanitize/escape when rendering into HTML.

## 48. Case study D: Consumer hits a poison event

**Context:** A Kafka consumer reads `OrderUpdated` events using uncontrolled Jackson default typing and writes to MongoDB.

A schema-invalid event throws an exception, the consumer retries forever, and partition lag climbs.

### 48.1. Multiple compounding issues

- Unsafe polymorphic deserialization.
- Missing max payload/depth caps.
- Missing version compatibility handling.
- Missing poison-message policy.
- Unbounded retries.
- No DLQ visibility.
- Source/sink operation idempotency unverified.

### 48.2. Safer pipeline

```text
Broker record
   |
   v
Size/decompression budget
   |
   v
Fixed event envelope decoder
   |
   v
EventType allowlist + schemaVersion
   |
   v
Typed payload validation
   |
   v
Authorization/source trust checks as needed
   |
   v
Idempotent NoSQL mutation
   |
   v
ACK/checkpoint after success
```

### 48.3. When an event fails schema validation

Route to quarantine/DLQ after a bounded retry policy, preserving safe metadata for investigation. For financially significant events, skipping requires an accountable recovery process—never blindly ack and forget.

## 49. Case study E: File import hits a decompression bomb

A Java service accepts a 5 MiB ZIP containing product NDJSON, extracts the entire archive into RAM, and maps it to `List<Product>`.

### 49.1. Problems

- A 5 MiB ZIP can expand into massive data volumes.
- Individual JSON lines can be deeply nested.
- A huge `List` creates severe heap pressure.
- One bad record leaves transaction/import state ambiguous.
- The MongoDB batch writer can become a bottleneck.
- Unbounded field data can cause index/cache bloat.

### 49.2. Proposed design

1. Verify authentication, file type, and declared import contract.
2. Stream ZIP entries with a total uncompressed-bytes cap.
3. Reject unsafe entry names and disallowed nested archives.
4. Stream NDJSON line by line; cap per-line bytes.
5. Parse strict DTOs and validate fields, sizes, and counts.
6. Write in bounded batch sizes and byte totals.
7. Enforce tenant authorization and quotas.
8. Persist import operation status, offset, and idempotency state.
9. Enforce a reject/quarantine policy for malformed records.
10. Report completed items, failed items, and reconciliation metrics.

### 49.3. Do not treat `200 OK` as “all data imported”

For async imports, return `202 Accepted` with an operation ID and status. Only report `PERSISTED` once source writes have committed per contract.

## 50. Case study F: Cache returns mismatched schema data

**Context:** Redis holds Profile v1 JSON; the newly deployed Java app expects DTO v2 with `isVerified` and `role`.

### 50.1. Never treat the cache as authoritative

An old or malformed cached payload may lack fields. Never rely on Java's default `false` or empty values to make authorization decisions across schema mismatches.

### 50.2. Schema versions and key namespaces

```json
{
  "schemaVersion": 2,
  "sourceVersion": 42,
  "payload": {
    "id": "U42",
    "displayName": "Lan"
  }
}
```

Change the cache key prefix from `profile:v1:` to `profile:v2:` to avoid deserializing legacy payloads incorrectly.

### 50.3. When cache parsing fails

- Log a sanitized reason.
- Evict/invalidate the cache entry if appropriate.
- Fall back to the authoritative source under a bounded policy.
- Do not turn a parse failure into “user does not exist.”
- Do not grant permissions based on unverified cached data.

### 50.4. Tenant isolation

Include tenant scope in the cache key whenever IDs are not globally unique; this prevents cache poisoning and cross-tenant responses.

## 51. Negative test suite for serialization/deserialization

Tests should run against synthetic data, resource limits, and authorized test environments.

### Test 1 — Malformed JSON

Input missing a closing brace must return 400 without touching the DB.

### Test 2 — Duplicate keys

JSON containing two `role` fields or two `amount` fields must be rejected under strict parsing policy.

### Test 3 — Trailing tokens

Two concatenated JSON objects must not be handled by silently reading only the first object.

### Test 4 — Deep nesting

Objects/arrays nested deeper than `maxNestingDepth` must be rejected before allocating a massive object graph.

### Test 5 — Oversized string

A `name` field longer than the cap must be rejected rather than silently truncated unless the contract explicitly specifies truncation.

### Test 6 — Many array elements

`tags` with 1,000 entries on an endpoint capped at 20 must be rejected.

### Test 7 — Many object fields

An object with tens of thousands of short properties must be stopped by body, field, or token budgets.

### Test 8 — Large numeric token

A number with thousands of digits must be rejected by parser/domain limits.

### Test 9 — Incorrect scalar type

`"enabled": "true"` must be rejected if the schema requires a boolean, without silent coercion.

### Test 10 — Null vs missing

`PATCH` distinguishes an absent field from an explicit `null` according to contract.

### Test 11 — Unknown property

A payload containing `role` outside the DTO must be rejected when strict policy is enabled.

### Test 12 — Tenant ownership

A client modifying `tenantId` or another tenant's `resourceId` must not be allowed to update data.

### Test 13 — Mass assignment

Payloads containing `isAdmin`, `balanceMinor`, or `verified` must not affect the entity.

### Test 14 — Mongo operator object

A field expecting a string that receives a `$ne`/`$gt` object must be rejected; the backend must never interpret it as an operator.

### Test 15 — CQL quote characters

Usernames containing quotes or backslashes must be bound as data without altering query syntax.

### Test 16 — Cypher/graph labels

Clients cannot select labels or relationship types outside the allowlist.

### Test 17 — Elasticsearch expensive query

Requests exceeding size, regex, wildcard, or aggregation budgets must be rejected or time-bounded.

### Test 18 — Redis key collision

Identifiers containing separators must be encoded/validated; two tenants must never share the same key.

### Test 19 — Pathological regex

Patterns or inputs causing excessive backtracking must be blocked by grammar, engine, or time budgets per test policy.

### Test 20 — GZIP expansion

A small compressed body whose uncompressed size exceeds the cap must be aborted.

### Test 21 — ZIP traversal

An entry named `../outside.json` must never be extracted outside the permitted directory.

### Test 22 — Oversized Base64

Encoded or decoded binaries exceeding caps must be rejected before writing to the DB.

### Test 23 — Invalid UTF-8

Malformed byte sequences must be handled strictly according to parser policy.

### Test 24 — Unicode normalization

Two identifiers with different Unicode encodings must obey the same uniqueness and canonicalization policy.

### Test 25 — Integer overflow

`priceMinor * quantity` overflowing `long` must fail cleanly under control.

### Test 26 — Decimal precision

`price=1.005` must not be rounded arbitrarily when the API only permits 2 decimal places.

### Test 27 — Untrusted polymorphic metadata

Payloads containing class/type IDs outside the allowlist are rejected before instantiating objects.

### Test 28 — Native serialization input

No endpoint accepts raw bytes into `ObjectInputStream` on untrusted data outside tightly isolated legacy mechanisms.

### Test 29 — Cache schema mismatch

Cached `schemaVersion=1` data must not be applied as v2 without migration or validation.

### Test 30 — CDC delete/null image

Consumers handle `DELETE` events with `after=null` cleanly without treating them as malformed updates.

### Test 31 — Poison broker message

Malformed events must not trap a topic/partition in infinite unguarded retries; DLQ and alerting activate per policy.

### Test 32 — Concurrent heavy requests

High concurrency of valid yet CPU-heavy requests must trigger quotas and backpressure rather than collapsing heap or GC.

### Test 33 — Unknown write outcome

A request timing out after DB commit must be reconciled via idempotency/version checks without duplicating the business action.

### Test 34 — Output data exposure

Public responses must not expose password hashes, reset tokens, internal notes, or cross-tenant fields.

### Test 35 — Logging injection

Input containing newlines or control characters must not forge log lines or leak tokens into telemetry.

### Test 36 — Serializer upgrades

Upgrading Jackson, drivers, or DTOs must not implicitly enable coercion/default typing or alter duplicate-key parsing behavior unintentionally.

## 52. Fuzzing and property-based tests

Negative tests with a handful of fixed payloads are necessary, yet they cannot cover every JSON/BSON corner case.

### 52.1. Dimensions to fuzz

- String lengths and UTF-8 edge cases.
- Numeric boundaries.
- Object depth and array lengths.
- Null, missing, and unknown fields.
- Duplicate keys.
- Field names with dots, `$`, and control characters.
- Mixed scalar, array, and object types.
- Compression ratios.
- Event schema versions.
- Reordered fields.
- Query predicate counts and page sizes.

### 52.2. Properties to assert

```text
Invalid input never causes unauthorized database mutation.
Every accepted input satisfies DTO and domain invariants.
Accepted serialized values round-trip without precision loss
  for fields where round-trip is required.
Parser rejects values over configured resource budgets.
Error responses do not include secrets or stack traces.
```

### 52.3. Round-trip tests

For an accepted DTO:

```text
DTO -> JSON -> DTO
```

must preserve contract-guaranteed fields, without requiring identical JSON property ordering or whitespace. For decimals and timestamps, specify exact types and precision.

### 52.4. Test across implementations

An API gateway written in another language may interpret duplicate keys or numeric precision differently from Java. Contract tests traversing the real request path expose such inconsistencies.

### 52.5. Fuzz safely

Cap CPU, memory, and time, use synthetic data, and never run destructive write fuzzing against production. Capture crashes, OOMs, and rejections with safe metadata.

## 53. A brief threat model for a NoSQL API

Example: an API allowing customers to view and update their shop's products.

### 53.1. Assets

- Per-tenant product data.
- User permissions.
- Inventory and pricing.
- Availability and latency SLOs.
- Secrets and PII across DB, caches, and events.

### 53.2. Actors

- Unauthenticated customer.
- Legitimate signed-in shop owner.
- Partner webhook producer.
- Internal background job.
- Attacker capable of sending raw HTTP payloads.

### 53.3. Trust boundaries

```text
Untrusted client
    -> gateway/auth
    -> bounded parser
    -> validated DTO
    -> server authorization
    -> query builder
    -> database
    -> response DTO
```

### 53.4. Threats

- Input resource exhaustion.
- Unsafe polymorphic deserialization.
- Mass assignment.
- Mongo/Cypher/CQL injection.
- Cross-tenant lookup/update.
- Unbounded expensive searches.
- Duplicate/replayed events.
- Output leakage.
- Poisoned cache/CDC payloads.

### 53.5. Mitigations

DTO allowlists, strict parser/resource limits, bound query values, trusted query structures, source-level tenant constraints, rate limits, idempotency, output projections, telemetry, and negative testing.

## 54. Step-by-step implementation workflow

### Step 1 — Inventory input surfaces

Document all REST endpoints, webhooks, imports, broker consumers, cache reads, and CDC adapters.

### Step 2 — Define wire contracts

Specify schema fields, data types, `required` flags, nullability, max lengths, array/map counts, numeric ranges, versions, and formats.

### Step 3 — Set resource budgets

Define body bytes, decompressed bytes, JSON depth, token/field limits, max records, max concurrency, and per-tenant rates.

### Step 4 — Use typed DTOs

Never bind public JSON onto database entities containing internal fields; enable strict parsing on appropriate endpoints.

### Step 5 — Separate authorization

Derive tenant/owner/role from the principal and verify before any source mutation; never trust ID or privilege fields from the request body.

### Step 6 — Construct safe queries

Use prepared/bound values, typed builders, allowlists for field/collection/index names, and constrained query templates.

### Step 7 — Enforce invariants at the source

Use unique constraints, conditional writes, or transactions within the NoSQL engine's scope to defeat race conditions; pre-read validation alone is insufficient.

### Step 8 — Cap work

Enforce page sizes, timeouts, index usage, query budgets, queue/batch limits, and backpressure.

### Step 9 — Control outbound data

Use response DTOs, redaction, HTML/output escaping, and retention rules.

### Step 10 — Measure and rehearse

Run negative tests, fuzzing, malformed broker events, cache schema drift drills, timeout drills, multi-tenant abuse tests, canaries, and dashboards.

## 55. Common misconceptions

**“If JSON parsing succeeds, the payload is safe.”** No; it is only syntactically valid.

**“With `@Valid`, a 1 GiB body won't exhaust the heap.”** No; validation happens after parsing and binding.

**“Capping HTTP `Content-Length` covers chunked bodies.”** No; you must count actual received bytes.

**“A 32-level depth cap prevents all JSON DoS.”** No; wide arrays, huge field counts, and CPU cost can still overwhelm the service.

**“String length equals byte length.”** No; Unicode UTF-8 and UTF-16 lengths differ.

**“`@Size` automatically protects decompressed ZIPs.”** No; you need an explicit expanded-bytes cap.

**“Being authenticated allows editing `role`.”** No; field-level authorization is still required.

**“Binding directly to the entity as the request DTO is convenient.”** It opens the door to mass assignment and field leakage.

**“Jackson `Object` default typing is always safe.”** Not without strict allowlists and type validators.

**“`instanceof` after `ObjectInputStream.readObject()` stops gadgets.”** Too late.

**“Data already in the cache needs no validation.”** No; caches can hold stale, poisoned, or legacy data.

**“Short regexes can never cause ReDoS.”** No; grammar and engine behavior matter.

**“Parameterized queries cannot cause DoS.”** No; full scans and huge limits still consume heavy resources.

**“`LIMIT 20` makes an unbounded scan safe.”** No; scanned work before matching 20 items can still be huge.

**“User-supplied MongoDB filter JSON is just data.”** No; it can embed query operators.

**“CQL string concatenation is fine with manual quote escaping.”** Always prefer prepared statements.

**“DynamoDB expressions don't need field-name validation.”** Dynamic attribute names still require allowlists.

**“Using `tenantId` from the body in a Redis key isolates tenants.”** No; tenant identity must come from the principal/authority.

**“Giving users full Elasticsearch DSL provides maximum flexibility.”** It risks runaway query cost, data exposure, and privilege bypass.

**“BSON numbers and JSON numbers are always equivalent.”** No; types and precision differ.

**“Reading money as a `double` and writing it back preserves precision.”** No; floating point can lose accuracy.

**“Null and missing are always identical.”** No; the difference matters for PATCH and MongoDB queries.

**“Once a webhook is signed, no size limit is needed.”** No; signatures do not bound resource consumption.

**“Adding a new field to a response entity is harmless.”** It can accidentally leak secrets.

**“Retry unparseable broker messages indefinitely until they parse.”** Poison payloads will stall the pipeline.

**“A CDC delete must carry a full after-image.”** No; handle events by operation type and key.

**“A timed-out write definitely failed.”** No; its outcome may be unknown.

**“Every validation error is an attack.”** No; client bugs or schema migrations can cause them too.

**“Run fuzzing in production for realistic testing.”** No; it can cause outages and destructive writes.

## 56. Practice exercises

### Exercise 1 — Distinguish serialization and deserialization

A Java `Product` object is converted into JSON for an HTTP response.

**Question:** Is this serialization or deserialization?

**Hint:** Serialization.

### Exercise 2 — Untrusted JSON

A client sends valid JSON containing `role=ADMIN`.

**Question:** Is a strict parser enough?

**Hint:** Not yet; you need a DTO field allowlist and authorization.

### Exercise 3 — Deep JSON

A 10 KiB body nests 20,000 arrays.

**Question:** Which limits apply?

**Hint:** Parser nesting-depth limits and request budgets.

### Exercise 4 — Wide JSON

A body has 50,000 short fields at depth=1.

**Question:** Is a depth limit sufficient?

**Hint:** No; byte, token, and field-count budgets are needed.

### Exercise 5 — Duplicate JSON keys

A request contains two `priceMinor` values.

**Question:** Why reject it?

**Hint:** Prevent gateway, parser, and backend from interpreting different values.

### Exercise 6 — Trailing tokens

A body contains two concatenated JSON objects.

**Question:** Which setting helps?

**Hint:** `FAIL_ON_TRAILING_TOKENS`.

### Exercise 7 — Unknown fields

The client sends `isVerified=true`, whereas the DTO only defines `displayName`.

**Question:** How should this be handled?

**Hint:** Reject unknown properties or ensure consistent ignoring; never map onto the entity.

### Exercise 8 — Polymorphic metadata

A payload includes an arbitrary `@class` property.

**Question:** Why is this risky?

**Hint:** Callers could influence which class gets instantiated if polymorphic handling is unsafe.

### Exercise 9 — Java native serialization

An application accepts a Base64 binary payload and calls `ObjectInputStream.readObject()`.

**Question:** Should this be allowed on Internet input?

**Hint:** No; move to a typed schema format—native streams are high risk.

### Exercise 10 — String length

An emoji spans multiple UTF-8 bytes.

**Question:** Does `@Size(max=10)` guarantee a 10-byte cap?

**Hint:** No; check UTF-16 code units vs code points vs UTF-8 bytes.

### Exercise 11 — Big integers

A JavaScript client sends an integer exceeding `Number`'s safe integer range.

**Question:** What is the risk?

**Hint:** Precision loss during serialization/deserialization; define a schema/string/`BigInteger` policy.

### Exercise 12 — Money

`price=12.345` is mapped to `double` and rounded.

**Question:** What should be done instead?

**Hint:** Use `BigDecimal` or minor units with explicit scale and rounding validation.

### Exercise 13 — Overflow

`priceMinor=Long.MAX_VALUE`, `quantity=2`.

**Question:** What is the risk?

**Hint:** Overflow; enforce domain caps and `Math.multiplyExact`.

### Exercise 14 — Null vs missing

`PATCH` omitting `bio` differs from `PATCH` with `bio:null`.

**Question:** Why?

**Hint:** Omitted = leave unchanged, whereas explicit null can mean clear/remove per contract.

### Exercise 15 — MongoDB raw filter

The backend passes `Document.parse(requestJson)` directly as a query filter.

**Question:** What is the anti-pattern?

**Hint:** NoSQL operator injection; use typed builders.

### Exercise 16 — CQL string concatenation

User input is concatenated into a `WHERE` clause.

**Question:** How to fix?

**Hint:** `PreparedStatement` and bound values.

### Exercise 17 — Cypher dynamic labels

The client supplies a raw node label.

**Question:** Why is binding `name` insufficient?

**Hint:** The label is query structure; use allowlisted templates.

### Exercise 18 — DynamoDB attribute names

An API accepts an arbitrary update field path.

**Question:** What else is needed beyond expression aliases?

**Hint:** Field allowlists, authorization, and atomic conditions.

### Exercise 19 — Redis tenant key

A client can alter `tenantId` in the JSON body.

**Question:** What is the danger?

**Hint:** Cross-tenant access if the Redis key uses the body's tenant.

### Exercise 20 — Elasticsearch cost

A search DSL request specifies `size=1_000_000`.

**Question:** What is the solution?

**Hint:** Page caps, query templates, timeouts, and quotas.

### Exercise 21 — Regex

A public API accepts arbitrary complex regexes.

**Question:** What are the two main risks?

**Hint:** Altered query semantics and CPU/ReDoS exhaustion.

### Exercise 22 — GZIP bomb

A 5 KiB GZIP body expands to 500 MiB.

**Question:** Is checking only the compressed body cap enough?

**Hint:** No; enforce expanded-size and CPU budgets.

### Exercise 23 — ZIP traversal

A ZIP entry is named `../../secret.txt`.

**Question:** Is extracting blindly safe?

**Hint:** No; reject dangerous paths and sandbox extraction directories.

### Exercise 24 — Base64

A 2 MiB JSON string encodes a large binary blob.

**Question:** Which caps are needed?

**Hint:** Both encoded and decoded sizes.

### Exercise 25 — Array imports

An NDJSON import loads 1 million records into a `List` before writing to the DB.

**Question:** What should replace it?

**Hint:** Streaming, batching, and backpressure.

### Exercise 26 — Mass assignment

A Spring controller accepts `@RequestBody UserEntity`.

**Question:** What are the risks to `role` and `balance`?

**Hint:** Overposting and response leakage.

### Exercise 27 — Concurrency

Two clients both pass DTO validation while racing to reserve the last item.

**Question:** Where should protection live?

**Hint:** Atomic conditional update or transaction at the NoSQL authority.

### Exercise 28 — Cache schema drift

Redis holds v1 payloads while the Java service expects DTO v2.

**Question:** How should this be handled?

**Hint:** `schemaVersion`, migration/invalidation, and safe fallback.

### Exercise 29 — Poison events

A Kafka consumer endlessly retries an unparseable event.

**Question:** What should be added?

**Hint:** Retry limits, quarantine/DLQ, alerts, and schema compatibility checks.

### Exercise 30 — API errors

The parser rejects unsafe input and the server returns a full stack trace.

**Question:** What is the risk?

**Hint:** Internal information disclosure; return structured safe errors.

### Exercise 31 — Signed webhooks

A webhook carries a valid signature but a 100 MiB body.

**Question:** Is the signature enough to accept it?

**Hint:** No; size, CPU, semantic, and resource limits still apply.

### Exercise 32 — Output projection

A public API serializes `UserDocument` directly, exposing `passwordHash`.

**Question:** What is needed?

**Hint:** An allowlisted response DTO.

### Exercise 33 — Queries without indexes

A query binds parameters safely yet scans 50 million documents.

**Question:** Has fixing injection resolved all availability risks?

**Hint:** No; enforce query-plan and scanned-work budgets.

### Exercise 34 — Cache poisoning

Cached JSON says `role=ADMIN`, though the source revoked it.

**Question:** Should authorization rely on the cached role?

**Hint:** No; follow authoritative state and revocation policies.

### Exercise 35 — Fuzzing

You want to test the parser before production.

**Question:** Which dimensions should you fuzz?

**Hint:** Types, depth, lengths, duplicate keys, Unicode, numeric boundaries, nested arrays, and schema versions.

### Exercise 36 — Designing a secure API

A Java/Spring Boot service uses MongoDB for Users, DynamoDB for Orders, Redis for caching, and Kafka CDC.

**Requirement:** Design DTO boundaries, Jackson limits, request/body caps, tenant/field authorization, query builders, idempotency, cache/event schema validation, metrics, and failure tests.

**Hint:** Block early at gateway/parser, use DTOs for input and output, derive tenant server-side, use atomic source writes, bound queries, define DLQ/replay policies, and write negative tests.

## 57. Pre-release checklist

- [ ] Identified all untrusted byte boundaries and serializers/deserializers.
- [ ] Defined explicit wire schemas/DTOs with field types, nullability, and versions.
- [ ] Eliminated native `ObjectInputStream` for untrusted client data.
- [ ] Disabled unrestricted default typing and arbitrary polymorphic class selection.
- [ ] Configured subtype allowlists wherever polymorphism is required.
- [ ] Enforced HTTP body byte limits at the gateway and server.
- [ ] Counted actual received bytes rather than trusting `Content-Length` alone.
- [ ] Enforced decompressed-size and CPU/concurrency budgets for compressed payloads.
- [ ] Configured parser limits for nesting depth, string length, and number length.
- [ ] Rejected duplicate keys and trailing tokens per API policy.
- [ ] Handled malformed UTF-8 and Unicode normalization cleanly.
- [ ] Capped element counts for arrays/maps and total fields/tokens.
- [ ] Avoided relying on DTO validation as the first size-limit layer.
- [ ] Established range, scale, and precision policies for integers, decimals, and money.
- [ ] Defined clear null vs missing semantics for PATCH.
- [ ] Capped max page size, query predicates, `IN` values, and traversal depth.
- [ ] Configured query timeouts and database resource budgets.
- [ ] Used prepared statements / typed filter builders with bound values.
- [ ] Never parsed user JSON directly into a raw MongoDB filter.
- [ ] Allowlisted field, collection, index, sort, and label identifiers.
- [ ] Prevented users from controlling arbitrary regex, script, or aggregation DSLs.
- [ ] Derived tenant, owner, and role from server-side identity and checked at the source.
- [ ] Never bound requests directly onto database entities containing internal fields.
- [ ] Enforced atomic business invariants at the authoritative source.
- [ ] Implemented operation IDs, idempotency, and unknown-write-outcome handling.
- [ ] Enforced cache key namespaces, `schemaVersion`, and safe fallback behavior.
- [ ] Enforced payload caps, schema versions, and poison-message policies on broker/CDC consumers.
- [ ] Configured quotas/rate limits, backpressure, and bulkheads for expensive endpoints.
- [ ] Capped expanded bytes, entry counts, paths, and total records for ZIP/file imports.
- [ ] Used allowlisted response DTOs; prevented secrets and PII leakage.
- [ ] Never logged full untrusted payloads or returned stack traces or tokens in user responses.
- [ ] Instrumented metrics for parser rejections, 413/429s, query cost, CPU/GC, and poison events.
- [ ] Maintained negative tests, integration tests, and bounded fuzzing.
- [ ] Checked parser behavior differences across gateway, client, and service if applicable.
- [ ] Prepared a schema migration/compatibility plan and release rollback strategy.
- [ ] Documented per-endpoint limits and communicated them to clients.
- [ ] Handled all parsing and validation failures gracefully without causing OOMs or stalls.

## 58. Summary

**Serialization** turns objects into wire/storage formats; **deserialization** reconstructs objects from bytes. Both sit on a critical security boundary in Java + NoSQL architectures, especially where APIs, caches, and event streams accept input from end users or multiple services.

A secure design coordinates the following layers:

- **Stop cost early:** byte caps, decompression budgets, parser depth/string/number limits, array/record counts, and concurrency/rate limits.
- **Keep types and schemas explicit:** typed DTOs/records, strict parsing, duplicate-key rejection, controlled coercion, semantic validation, and schema evolution.
- **Prevent arbitrary object creation:** avoid native deserialization of untrusted streams and unrestricted polymorphic typing; use explicit allowlists when needed.
- **Keep query structure out of user control:** parameter binding, typed MongoDB filters, prepared CQL, Cypher parameters, DynamoDB expression aliases, and allowlisted query templates.
- **Protect privileges and invariants at the authority:** tenant/role/field authorization, atomic conditional writes, idempotency, and data correctness.
- **Control outbound and internal data:** response DTOs, output encoding, cache/broker/CDC schema validation, PII retention, and bounded logging.
- **Verify through real operations:** negative tests, fuzzing, 4xx/413/429 metrics, query cost, heap/GC, poison events, and runbooks.

**Core principle:** *Do not merely ask “Can this JSON be parsed?”. Ask “Are this payload's size and structure bounded before allocation, is it converted into the right types and business meaning, which fields and queries is the caller authorized to control, and how much NoSQL resource can a valid request consume at most?”.* Only when all four questions have clear answers does serialization/deserialization serve as part of a secure system rather than an exposed weakness right at the entry point.
