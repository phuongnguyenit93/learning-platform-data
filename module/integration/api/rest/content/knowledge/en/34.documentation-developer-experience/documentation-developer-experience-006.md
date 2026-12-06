# SDKs, Auto-Generated Client Code, and Maintenance Responsibilities

> **Module:** `INTEGRATION_API_REST` — **Documentation and Developer Experience** chapter. This lesson helps design REST APIs grounded in resources, URIs, HTTP methods and status codes with **usable, safe, and maintainable SDKs**. Focus areas: OpenAPI client generation, boundaries between generated and handwritten code, Java/Spring, authentication, pagination, cache/ETag, idempotency, errors, compatibility testing, and lifecycle responsibilities of the API-providing team.

## 1. Having Auto-Generated Clients Does Not Mean Having a Good SDK

An Orders API publishes:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

A client generated from OpenAPI can provide a `getOrder("ord_42")` method and an `OrderResponse` class. Yet an SDK must also answer:

- Where are tokens obtained, how are they refreshed, and can they leak to another host on redirect?
- How is `404` surfaced? Does `412 Precondition Failed` help callers reconcile ETags?
- If POST times out after commit, does the SDK automatically resend and cause **duplicate orders**?
- When `GET /v1/orders?cursor=...` is paginated, does the SDK offer an iterator without loading unbounded data?
- Does the server adding a new JSON field break deserialization on older clients?
- When OpenAPI changes, **who is responsible** for regeneration, review, testing, publishing, release notes, bug fixes, and migration?

A generated DTO class can be syntactically valid and still break production because it auto-retries POSTs, leaks Bearer tokens, or turns error responses into uninformative exceptions. **Code generation produces one artifact; an SDK is a product with a support contract.**

### Learning Objectives

After this lesson, you can:

1. Distinguish **OpenAPI contract, generated client, HTTP transport, and SDK façade**.
2. Choose intentionally between code generation and hand-authoring, pin generator versions, and enforce reproducible builds.
3. Design HTTP status, auth, timeout, redirect, retry, idempotency, ETag, and pagination handling in a Java client.
4. Establish contract, compatibility, security, and CI testing for generated code.
5. Define responsibilities across the API team, SDK maintainers, and SDK consumers; establish release, deprecation, and support policies.

## 2. What Layers Make Up an SDK?

~~~mermaid
flowchart TB
    A["API contract: OpenAPI + examples + policy"] --> B["Pinned generator + config"]
    B --> C["Generated: DTOs, endpoints, serialization"]
    C --> D["Transport: TLS, auth, timeouts, errors"]
    D --> E["Handwritten façade: safe workflows"]
    E --> F["Java/Spring app or other client"]
    G["Contract / integration / compatibility tests"] --> A
    G --> C
    G --> D
    G --> E
    H["API + SDK maintainers: version, release, support"] --> G
~~~

| Layer | Core work | Responsibility boundary |
|---|---|---|
| **OpenAPI & HTTP contract** | Paths, schemas, operationId, statuses, headers, security, error model | **API owner** owns wire truth |
| **Generated models/API stubs** | Type mapping, JSON codecs, method signatures, request builders | **Generator output** is regenerable; do not patch directly |
| **Transport/runtime** | TLS, token provider, connection pool, timeouts, redirects, retries, logging | SDK maintainer must test and control |
| **SDK façade** | Pagination iterators, conditional operations, error mapping, cancellation | API developer experience and ergonomics |
| **Release artifacts** | Versions, binary/source packages, docs, SBOM, checksums | SDK owner and CI/release pipeline |
| **Consumers** | Configuring credentials, handling business conflicts, upgrading versions | App teams following the contract |

Not every project needs five layers split across five libraries. A small SDK may bundle transport and façade together; what is mandatory is **clear accountability** and ensuring **generated code never becomes an uncontrolled place for manual edits**.

### 2.1. Auto-Generated Client vs. Application Library

- **Generated client:** HTTP methods and data types derived from OpenAPI; typically turns `operationId`, path/query/body/responses into code.
- **SDK:** generated client **plus** safe defaults, error handling, pagination, auth integration, docs, tests, versioning, and a support policy.
- **Application calling the SDK:** owns business workflows, what data to fetch, user consent, business-level retry rules, and its own tenant context.

Never let the SDK decide "is this customer allowed to read this order?". **The server always enforces authentication/authorization by principal, tenant, and object.** An SDK can help pass proper tokens/scopes, but it is never a security control replacing the server.

## 3. When to Generate vs. When to Hand-Write?

| Scenario | Where generation helps | What still needs design |
|---|---|---|
| API with dozens of resources and clear JSON schemas | Reduces boilerplate, consistent types | `operationId`, errors, optional/null semantics |
| Multiple languages (Java, TypeScript, Python) | Shared OpenAPI as source of truth | Each runtime has distinct idioms/transports |
| Basic CRUD, stable pagination contract | Fast path/query/body mapping | Safe iterators, page limits, cancellation |
| Large streaming/file upload/download | May generate signatures/headers | Streaming/rewind/resume, file limits, no unbounded buffering |
| OAuth2/OIDC, rotating keys, mTLS | Declares security schemes | Actual token provider, TLS/redirect/rotation |
| Retries, ETags, and idempotent commands | Generates header parameters | Replay **policy**, delays, deadlines, conflicts |
| Legacy API with vague schemas | Generation may add little value | Add contract tests/docs or a handwritten adapter |

**Rule of thumb:** generate what can be **fully and repetitively described by schemas**; hand-write **policy and contextual ergonomics**. Do not hand-write every DTO just because a generator lacks one small helper; likewise, never cram complex security logic into ungoverned generator templates.

### 3.1. Do Not Hide HTTP Semantics Behind the SDK

Preserve access to at least `status`, `headers` (especially `ETag`, `Location`, `Retry-After`, `Link`), and response errors. A `createOrder()` method that only returns `OrderResponse` while discarding `Location` and `ETag` handicaps clients handling new resources, optimistic concurrency, or polling.

Generated APIs may offer `...WithHttpInfo(...)`, `ApiResponse<T>`, or response wrappers depending on the generator/runtime; **never assume method names are identical across generators**. Before finalizing the SDK's public API, verify what metadata remains accessible after generated transport deserializes the body.

## 4. OpenAPI Is the Input Contract, Not an Illustration

Example core of an Orders API using OpenAPI 3.1. Paths, media types, headers, and HTTP statuses must all match the running server:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.4.0
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    get:
      operationId: listOrders
      security: [{bearerAuth: []}]
      parameters:
        - name: limit
          in: query
          schema: {type: integer, minimum: 1, maximum: 100, default: 20}
        - name: cursor
          in: query
          schema: {type: string}
      responses:
        '200':
          description: Orders page
          content:
            application/json:
              schema: {$ref: '#/components/schemas/OrderPage'}
    post:
      operationId: createOrder
      security: [{bearerAuth: []}]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
      requestBody:
        required: true
        content:
          application/json:
            schema: {$ref: '#/components/schemas/CreateOrderRequest'}
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema: {type: string, format: uri-reference}
            ETag:
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
        '400': {$ref: '#/components/responses/Problem'}
        '409': {$ref: '#/components/responses/Problem'}
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema: {type: string}
    get:
      operationId: getOrder
      security: [{bearerAuth: []}]
      parameters:
        - name: If-None-Match
          in: header
          required: false
          schema: {type: string}
      responses:
        '200':
          description: Order details
          headers:
            ETag:
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
        '304':
          description: Unchanged; no response body
          headers:
            ETag:
              schema: {type: string}
        '404': {$ref: '#/components/responses/Problem'}
    patch:
      operationId: updateOrderNote
      security: [{bearerAuth: []}]
      parameters:
        - name: If-Match
          in: header
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema: {$ref: '#/components/schemas/PatchOrderNote'}
      responses:
        '200':
          description: Updated
          headers:
            ETag:
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
        '412': {$ref: '#/components/responses/Problem'}
        '428': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [productId, quantity]
      properties:
        productId: {type: string, minLength: 1}
        quantity: {type: integer, minimum: 1}
    PatchOrderNote:
      type: object
      additionalProperties: false
      required: [deliveryNote]
      properties:
        deliveryNote: {type: [string, 'null'], maxLength: 500}
    Order:
      type: object
      required: [id, status]
      properties:
        id: {type: string, readOnly: true}
        status: {type: string, readOnly: true}
        deliveryNote: {type: [string, 'null']}
    OrderPage:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items: {$ref: '#/components/schemas/Order'}
        nextCursor: {type: [string, 'null']}
  responses:
    Problem:
      description: Error per RFC 9457
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type: {type: string, format: uri-reference}
              title: {type: string}
              status: {type: integer}
              code: {type: string}
~~~

This is a **sample contract, not an entire executable API**. If the server also returns `401/403/429/500`, add them to the spec; security schemes and statuses must match the server. OpenAPI's `readOnly` does not replace field-level authorization; the server must reject requests modifying server-owned fields. `additionalProperties: false` should match how the server handles unknown input rather than letting generated client code dictate policy.

## 5. Designing the Spec So Generated Clients Are Usable

**A syntactically valid spec is not enough.** Names, types, and wire compatibility rules determine how stable SDKs will be.

### 5.1. `operationId`, Tags, and Model Names Are the SDK's Public Surface

A generator may transform:

~~~yaml
get:
  operationId: getOrder
  tags: [Orders]
~~~

into a call resembling `OrdersApi.getOrder(...)`. Renaming `operationId` to `getSingleOrder` even while the HTTP path stays identical **can break user source compilation** after regenerating the SDK. Therefore:

- Give every operation a **unique, stable `operationId`** following verb + resource conventions (`listOrders`, `getOrder`, `createOrder`, `updateOrderNote`).
- Review tags/namespaces, model names, required fields, and package hierarchies as **public API**.
- Avoid overly generic model names like `Object`, `ApiResponse`, or `Request` that collide in Java/TypeScript.
- Choose a consistent URI/resource style and versioning scheme; never let the generator dictate REST design.

### 5.2. Required, Optional, Nullable, and Missing Are Not the Same

In JSON:

~~~json
{"deliveryNote": null}
~~~

differs from:

~~~json
{}
~~~

Especially with PATCH, **absent** can mean "keep unchanged" while `null` means "clear the note". In OpenAPI 3.1/JSON Schema, `required` governs whether a property must be present, while `type: [string, 'null']` governs whether `null` is a valid value. Some generators map:

- Java `String` and `null` for both "field absent" and "field=null" → **information loss** without a wrapper/flag/`JsonNullable`.
- Kotlin nullable types, TypeScript optional properties, and JSON `null` with differing semantics.
- `Optional<T>` may still fail to distinguish all three states unless an appropriate serializer is designed.

For PATCHes that must preserve the **absent / null / value** boundary, test actual serialization of the generated model rather than judging from signatures alone. If the generator cannot represent it, build a dedicated DTO/patch builder in the façade with a tri-state type or controlled JSON patch document; never silently send `null` for omitted fields.

### 5.3. Dates, Decimals, Enums, and Binary

| Field | Common pitfall | Decision to record in contract |
|---|---|---|
| Timestamp | Serializing in local time zone; dropping offset | RFC 3339/ISO 8601 `date-time`, explicit UTC/offset |
| Money | Using `double`, arithmetic rounding bugs | Decimal string + scale or integer minor units with currency |
| Enum | Old clients crash when server adds a value | Tested unknown-value/fallback strategy |
| ID | Numbers too large for JavaScript, precision loss | String for opaque identifiers |
| Binary/file | Buffering entire file in RAM | Streaming API, size limits, MIME, and checksums |
| `oneOf`/discriminator | Generator picks wrong subtype | Explicit schemas, test every subtype |
| URL/`Location` | SDK auto-resolves URI and forwards Bearer | Valid URI reference and origin policy |

**Never change a wire type just because one generator's type mapping "looks nicer".** If a Java SDK needs `BigDecimal` while the current contract returns JSON numbers with unclear precision semantics, fix it at the contract/API owner level, not merely by patching the SDK type.

### 5.4. Response Headers and the Empty-Body Problem

Verify that the generator distinguishes `204 No Content`, `304 Not Modified`, and `200` with a body. A Java client must never attempt to deserialize `304` into `Order` from an empty body. `201 Location` and `202 Accepted` + operation monitors require access to raw response headers; `429 Retry-After` arrives on error responses and must be preserved on the error type.

For browser frontends, `Access-Control-Expose-Headers` also determines whether JavaScript can read `ETag/Location`; generating a TypeScript SDK cannot bypass browser Fetch/CORS rules.

## 6. Reproducible Code Generation and Dependency Control

Proper workflow:

~~~text
OpenAPI change
    ↓ lint + validate + compatibility diff
Pin generator version + templates + config + runtime dependencies
    ↓ generate into separate directory
Review generated diff + smoke build/test
    ↓ test server contract, integration, security
Publish signed/reproducible artifact + changelog + docs
    ↓ support versions and publish migration notices
~~~

Never let each developer run whatever latest generator is on their laptop, producing different code from the same spec. **Pin generator versions, custom templates, language/library flavors, serialization settings, and dependency lockfiles.** If running the generator via containers, consider pinning immutable digests rather than `latest`.

### 6.1. Illustrative Maven Configuration

Example building a Java client with the OpenAPI Generator Maven Plugin. Real projects must replace `X.Y.Z` with a **verified, pinned version**; never leave version variables floating:

~~~xml
<properties>
  <openapi.generator.version>X.Y.Z</openapi.generator.version>
</properties>
<build>
  <plugins>
    <plugin>
      <groupId>org.openapitools</groupId>
      <artifactId>openapi-generator-maven-plugin</artifactId>
      <version>${openapi.generator.version}</version>
      <executions>
        <execution>
          <id>generate-orders-client</id>
          <goals><goal>generate</goal></goals>
          <configuration>
            <inputSpec>${project.basedir}/src/main/openapi/orders.yaml</inputSpec>
            <generatorName>java</generatorName>
            <output>${project.build.directory}/generated-orders</output>
            <apiPackage>example.sdk.generated.api</apiPackage>
            <modelPackage>example.sdk.generated.model</modelPackage>
            <configOptions>
              <dateLibrary>java8</dateLibrary>
            </configOptions>
          </configuration>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Paths/package names are illustrative and **do not require creating extra files in this exercise**. Supported options and default HTTP libraries depend on the generator/version; choose, document, and pin them after compiling and testing. You can generate under `target/` or a separate directory to keep generated code distinct from handwritten code. In Gradle, use the equivalent plugin with dependency locking.

### 6.2. Should Generated Code Be Committed to Git?

Two reasonable options:

| Approach | Benefits | Risks and controls |
|---|---|---|
| Commit generated code to SDK repo | Reviewers see diffs, consumers need no generator | Large Git diffs, no manual edits, CI regenerates to assert clean diff |
| Generate during CI/build | Avoids storing thousands of generated lines | Toolchain must be pinned, offline/reproducible builds, artifact provenance |

Neither choice fits every project. Either way, **the same OpenAPI + same generator/config must yield identical public SDK behavior**. A CI job can regenerate in a clean directory and compare checksums/diffs, failing if the output diverges from the reviewed artifact. Watch out for embedded timestamps, line endings, encodings, and non-deterministic file ordering.

### 6.3. Supply Chain and Licensing

Generated code brings along runtime, HTTP client, and JSON libraries; monitor CVEs, licenses, transitive dependencies, SBOMs, and generator/template sources. Never download templates from untrusted URLs in CI, never run unpinned `latest` plugins, and never publish packages from a personal laptop with personal credentials.

A Java SDK library should publish its minimum Java version, Jakarta/Javax compatibility, Spring/HTTP library requirements, Maven coordinates, shading rules if any, and which dependencies are transitive. Avoid pulling in multiple bloated HTTP client stacks simply because a generator picked a heavy default flavor.

## 7. Java SDK Façade: Keeping Generated Code Replaceable

Consider an application-facing `OrderSdk` class that needs to read `ETag` and perform conditional PATCHes. We define a **stable port owned by the SDK team**; an adapter behind the port calls **the actual generated client**. This pattern allows testing errors and headers without coupling users to specific generator class/method names.

### 7.1. Adapter Contract

~~~java
import java.util.*;

public record OrderDto(String id, String status, String deliveryNote) {}
record NotePatch(String deliveryNote) {}
public record VersionedOrder(OrderDto order, String etag) {}

record SdkHttpResponse<T>(
    int status, Map<String, List<String>> headers, T body
) {
    Optional<String> header(String name) {
        return headers.entrySet().stream()
            .filter(e -> e.getKey().equalsIgnoreCase(name))
            .flatMap(e -> e.getValue().stream())
            .findFirst();
    }
}

interface OrdersPort {
    SdkHttpResponse<OrderDto> getOrder(String orderId);
    SdkHttpResponse<OrderDto> patchNote(
        String orderId, String ifMatch, NotePatch patch);
}
~~~

`OrdersPort` and `SdkHttpResponse` are **custom-designed interfaces/records**, **not default OpenAPI Generator class names**. The adapter implements them using the generated `OrdersApi` and raw status/header methods of **the chosen generator/library**. That way, upgrading the generator does not force every application to import a brand-new method signature. When turning illustrative code into real code, place **each `public record` in its own `.java` file** per Java rules; internal types like `NotePatch`/`OrdersPort` can remain package-private if not meant to be public.

### 7.2. Façade That Never Drops ETag or Status

~~~java
import java.util.Objects;

public final class OrderSdk {
    private final OrdersPort port;

    public OrderSdk(OrdersPort port) {
        this.port = Objects.requireNonNull(port);
    }

    public VersionedOrder get(String id) {
        SdkHttpResponse<OrderDto> r =
            port.getOrder(Objects.requireNonNull(id));
        if (r.status() == 200 && r.body() != null) {
            return new VersionedOrder(
                r.body(), requireStrongEtag(r));
        }
        throw toSdkError(r.status());
    }

    public VersionedOrder updateNote(
            VersionedOrder current, String note) {
        Objects.requireNonNull(current);
        String tag = current.etag();
        if (!isStrongTag(tag)) {
            throw new IllegalArgumentException(
                "A strong ETag is required");
        }

        SdkHttpResponse<OrderDto> r = port.patchNote(
            current.order().id(), tag, new NotePatch(note));
        if (r.status() == 200 && r.body() != null) {
            return new VersionedOrder(
                r.body(), requireStrongEtag(r));
        }
        if (r.status() == 412) {
            throw new StaleOrderException(
                "Reload and reconcile the order");
        }
        throw toSdkError(r.status());
    }

    private static String requireStrongEtag(
            SdkHttpResponse<?> r) {
        String tag = r.header("ETag").orElseThrow(() ->
            new SdkProtocolException("ETag missing"));
        if (!isStrongTag(tag)) {
            throw new SdkProtocolException(
                "Expected a strong ETag");
        }
        return tag;
    }

    private static boolean isStrongTag(String tag) {
        return tag != null && tag.length() >= 2
            && tag.startsWith("\"") && tag.endsWith("\"");
    }

    private static RuntimeException toSdkError(int status) {
        if (status == 401 || status == 403) {
            return new SdkAuthorizationException(status);
        }
        if (status == 404) {
            return new SdkNotFoundException();
        }
        return new SdkHttpException(status);
    }
}

class StaleOrderException extends RuntimeException {
    StaleOrderException(String message) { super(message); }
}
class SdkProtocolException extends RuntimeException {
    SdkProtocolException(String message) { super(message); }
}
class SdkHttpException extends RuntimeException {
    private final int status;
    SdkHttpException(int status) {
        super("HTTP " + status);
        this.status = status;
    }
    int status() { return status; }
}
class SdkAuthorizationException extends SdkHttpException {
    SdkAuthorizationException(int status) { super(status); }
}
class SdkNotFoundException extends SdkHttpException {
    SdkNotFoundException() { super(404); }
}
~~~

This is an **illustrative Java 17 slice**, assuming the port returns `SdkHttpResponse` even for 4xx responses. Generated clients typically **throw exceptions** on non-2xx responses, so the adapter must translate generated exceptions into `status/headers/body` without swallowing `Retry-After` or `application/problem+json`. `isStrongTag` here only checks outer quote syntax; use a full HTTP parser when supporting ETag lists/`*`/escaping per RFC 9110.

For real PATCHes, add a contract handling `null` vs. omitted fields, validate note length, enforce tenant/owner on the server, and test request bodies. When the caller holds a stale `VersionedOrder`, the façade **keeps `If-Match`** rather than silently fetching a new tag and overwriting against the user's intent. After 412, the caller must reload, compare changes, and decide whether to update again.

### 7.3. Spring Integration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersSdkConfiguration {
    @Bean
    OrderSdk orderSdk(OrdersPort generatedOrdersAdapter) {
        return new OrderSdk(generatedOrdersAdapter);
    }
}
~~~

`generatedOrdersAdapter` is a bean implemented by the SDK team wrapping the chosen generated transport; the example assumes no fixed constructor or method on the generated class. In a Spring app, inject a `TokenProvider` scoped **per service audience**, an HTTP client pool, and a configured base URL; never use a global static token or global mutable base URL across multiple tenants.

**Flow of responsibility:** the API team maintains `/v1/orders` and response headers; SDK maintainers maintain the `OrdersPort` adapter, façade/errors/tests; the application calls `OrderSdk` and handles business conflicts. Only the server knows final object-update authorization, never the façade.

## 8. Transport and Security: Policies Cannot Be "Auto-Generated"

SDK defaults directly affect production security. Before publishing, lock down testable policies:

| Topic | Safe default | Common mistake |
|---|---|---|
| Base URL | HTTPS, allowlist/trusted config, block plain HTTP outside tests | Allowing arbitrary endpoint URLs and sending tokens there |
| TLS | Verify certificates and hostnames, standard trust store | `trust-all` / always-true `HostnameVerifier` |
| Bearer token | Provider scoped to right audience/scopes; short-lived tokens | Hardcoding tokens, logging Authorization |
| OAuth2 refresh | Bounded auth retry flow, single-flight when needed | 401 loop / refresh storm |
| Redirect | Never forward credentials across origins; explicit policy for 301/302/303/307/308 | Auto-following 307 to untrusted host with body and Bearer |
| Cookie | `HttpOnly/Secure/SameSite` when using browser sessions | Treating `Set-Cookie` as a JS-readable header |
| Logging | Redact tokens, cookies, signed URLs, PII request bodies | Logging full raw requests/responses during debugging |
| Proxy/mTLS | Separate config; never confuse proxy auth with API auth | Sending `Proxy-Authorization` to the wrong target |

Example creating an underlying HTTP client for an adapter **that never auto-follows redirects**:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
~~~

This is not yet a complete SDK: request deadlines, cancellation, pool sizing, TLS policy, and a token provider are still needed. With Java 17 `HttpClient`, `HttpRequest` timeout governs each attempt; total deadline across attempts/redirects is a separate responsibility. With Spring `RestClient` (synchronous) or `WebClient` (reactive), connector setup, token refresh/scoping, and timeouts depend on the underlying HTTP client; never assume defaults are appropriate.

### 8.1. Browser SDKs and Java Server SDKs Differ

A TypeScript SDK running in a browser is subject to **CORS**: `Access-Control-Allow-Origin`, preflight `Allow-Headers` when sending `Authorization/If-Match`, `Expose-Headers` to read `ETag/Location`; `Set-Cookie` cannot be read via `Response.headers`. A Java backend client **is not subject to browser CORS**, yet still must enforce TLS, permissions, redirects, and secret safety. Never prescribe "enable CORS" to fix a Java `HttpClient` issue.

If an app is native mobile/server-side and the SDK follows valid redirects to a CDN for file downloads, use **a separate HTTP client context** that does not carry the API Bearer token for signed URLs. A signed URL is itself a bearer capability: never log query signatures, never send the URL through analytics, and enforce TTL/host bounds per contract.

## 9. HTTP Semantics in SDKs: Preserve Correct Behavior Instead of "Convenience"

| Scenario | What the SDK should do | What it must never do automatically |
|---|---|---|
| `201 Created` + `Location` | Return the new resource and link | Treat Location as a mandatory redirect |
| `202 Accepted` | Return operation ID/monitor URI and pending status | Report the work as completed immediately |
| `204 No Content` | Return a typed empty result | Try to deserialize empty JSON and crash |
| `304 Not Modified` | Use cached representation *if present* and valid per policy | Treat 304 as a fresh 200 JSON body |
| `400` / `422` | Convert to validation error with filtered fields/codes | Retry infinitely just because status is non-2xx |
| `401/403` | Stop or perform **strictly bounded** valid auth refresh | Swap token audiences arbitrarily, retry 403 |
| `404` | Return not-found per policy | Search for the resource in another tenant |
| `409` | Surface business conflict | Bypass conflict via automatic replay |
| `412` / `428` | Preserve preconditions, surface stale/missing ETag | Strip `If-Match` to make the request "succeed" |
| `429` / `503` + `Retry-After` | Honor retry policy and deadline | Retry immediately causing a retry storm |
| `500/502/504` | Classify transient vs. permanent, record trace ID | Mask failures as empty responses |

### 9.1. Error Model Useful to SDK Users

If the server returns:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 5
X-Request-Id: req_42

{
  "type": "https://api.example.test/problems/order-state",
  "title": "Order cannot be changed",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED"
}
~~~

The SDK should preserve **status, code, request ID, retry-after if present, and safe readable body fields**, without reflecting private fields/tokens into exception messages or logs. `409` is a business conflict, so **do not automatically retry merely because `Retry-After` is present**; retryability also depends on the operation contract. The `Retry-After` header supports both delay-seconds and HTTP-date; parsers must support both when claiming compliance.

### 9.2. The HTTP Contract Is the Decisive Source

Never infer idempotency merely from "this method is usually POST/PUT". `GET` is safe per HTTP, `PUT`/`DELETE` carry idempotent semantics, yet the SDK must know whether the request body is replayable, whether the server supports `Idempotency-Key`/dedupe for POST, and whether redirects alter methods/bodies. An attempt that **times out after commit** has an ambiguous outcome; no retry policy can turn an already-committed action into a rollback.

## 10. Retries, Idempotency, Deadlines, and Uncertain Outcomes

SDKs are often expected to "stabilize the network automatically", yet **retry is not a catch-Exception loop**. A sound policy coordinates **operation type, HTTP status, body replayability, deadline, server hints, and idempotency contract**.

| Operation | Retry on timeout/503? | Prerequisites |
|---|---|---|
| `GET /v1/orders/{id}` | Usually yes, within budget | Safe read; auth, deadline, and backoff |
| `GET` paginated | Yes, keeping same cursor and query | Never jump pages or mix another tenant's cursor |
| `POST /v1/orders` | Only if contract supports replay | Same `Idempotency-Key`, **same payload**/fingerprint |
| `PATCH` with `If-Match` | With caution | Timeout may have committed; readback/reconcile on 412 |
| Non-rewindable upload stream | Do not auto-replay | Resumable upload/checkpoint or replayable body |
| `401` expired token | May refresh **once** per OAuth flow | Valid audience, single-flight, never refresh on 403 |
| `429/503` | Yes per contract | Honor `Retry-After`, cap attempts and deadline |

**A retry decision matrix** should state that a connect failure before sending the request, a reset mid-body, and a timeout after server processing **do not carry equal certainty**. An SDK may know a request never left the client on certain failures, yet cannot conclude from every `IOException` that the server did not commit.

### 10.1. `Idempotency-Key` Is the Server–Client Boundary

Example order creation attempt:

~~~http
POST /v1/orders HTTP/1.1
Idempotency-Key: 12a31ee2-5ff7-431b-a0ca-6d18bd433a65
Content-Type: application/json
Authorization: Bearer <access-token>

{"productId":"p_17","quantity":2}
~~~

If the response is lost, the SDK retries with the same `Idempotency-Key` and **identical body per contract canonicalization**, never generating a new UUID for the next attempt. The server must store the fingerprint and outcome across commit boundaries, distinguishing **same key + same payload** from **same key + different payload**. Publish TTL, status when a key is `IN_PROGRESS`, behavior upon expiry, and scoping by tenant/client/operation.

A Java SDK can expose two clear APIs:

~~~java
interface OrderCreation {
    // SDK generates a key for ONE logical operation call,
    // keeping it fixed across transport attempts.
    CreatedOrder create(CreateOrderRequest request);

    // Caller supplies the key to enable retries across process restarts.
    CreatedOrder createWithKey(
        CreateOrderRequest request, String idempotencyKey);
}
~~~

`CreatedOrder` and `CreateOrderRequest` are public types defined or selected by the SDK from generated models. **If the SDK only generates keys in memory**, after a process crash the caller cannot recover the old key; `createWithKey` or an operation monitor makes the workflow durable. Never log keys if the environment treats keys as sensitive; at minimum, never use keys as metric labels.

### 10.2. Backoff and Total Budget

Given `maxAttempts=3`, per-attempt timeout 3 seconds, and overall operation deadline 7 seconds: even if attempts remain on paper, the SDK must stop once the deadline expires. Exponential backoff with jitter curbs retry storms:

~~~text
attempt 1: immediately
attempt 2: random in [0, 200 ms] per backoff policy
attempt 3: random in [0, 400 ms], if deadline remains
~~~

These numbers are **illustrative**, not defaults for every API. If the server returns `Retry-After: 5`, do not retry earlier than indicated; if that exceeds the overall deadline, fail cleanly with a handleable error rather than waiting unboundedly. `Retry-After` can also be an HTTP-date. Never retry every `404/409/412` just because they are non-2xx.

### 10.3. Cancellation and Concurrency

SDKs must bound in-flight requests, queue lengths, connection pools, and body sizes; support cancellation via `CompletableFuture`/reactive subscriptions where runtime allows. In WebFlux, never call `Thread.sleep` or `block()` on an event-loop thread while waiting to retry; use non-blocking operators. Client cancellation after the server receives a POST **does not guarantee rollback**, which is why idempotency/operation status remain necessary.

SDK telemetry should track attempts, failures, backoff duration, pool saturation, and logical operation IDs via controlled logging; **never** add user IDs, JWTs, raw URLs/queries, or request IDs into metric labels. HTTP request counts and logical success counts are two distinct metrics.

## 11. Pagination, Batches, and Files: Why "Generated Methods" Are Not Enough

### 11.1. Pagination Iterators Must Be Bounded and Detect Loops

The server responds to `GET /v1/orders?limit=20&cursor=...` with:

~~~json
{
  "items": [{"id":"ord_42","status":"DRAFT"}],
  "nextCursor": "next_abc"
}
~~~

An SDK can provide a utility to traverse pages, yet **never load all pages unboundedly by default**:

~~~java
import java.util.*;

record OrderPage(List<OrderDto> items, String nextCursor) {}

interface OrderPagesPort {
    OrderPage listOrders(int limit, String cursor);
}

final class OrderPaginator {
    private final OrderPagesPort port;

    OrderPaginator(OrderPagesPort port) {
        this.port = port;
    }

    List<OrderDto> loadAtMost(int pageSize, int maxPages) {
        if (pageSize < 1 || pageSize > 100 || maxPages < 1) {
            throw new IllegalArgumentException("Invalid limits");
        }
        List<OrderDto> items = new ArrayList<>();
        Set<String> cursors = new HashSet<>();
        String cursor = null;
        for (int page = 0; page < maxPages; page++) {
            OrderPage result = port.listOrders(pageSize, cursor);
            items.addAll(result.items());
            String next = result.nextCursor();
            if (next == null) break;
            if (!cursors.add(next)) {
                throw new SdkProtocolException("Repeated cursor");
            }
            cursor = next;
        }
        return List.copyOf(items);
    }
}
~~~

This is a **bounded helper**, not a true streaming iterator; for large datasets, provide a lazy `Iterator`/`Stream` or reactive `Flux` fetching pages on demand, bounding buffers, and supporting cancellation. Never guess the next cursor from the last ID unless the server contract specifies it. When the server uses `Link: ...; rel="next"` instead of JSON `nextCursor`, the parser must obey `Link` syntax and never forward credentials to origins outside an allowlist.

### 11.2. File Downloads/Uploads Need Dedicated APIs

A generated method returning `byte[]` for multi-gigabyte files can trigger `OutOfMemoryError`. SDKs should provide streaming download/upload APIs with:

- Bounded buffers, max bytes, read-idle timeouts, checksums, and cancellation.
- Validated `Content-Type` and `Content-Disposition`; never use a server-supplied filename directly as an unsanitized filesystem path.
- Range/resume or multipart upload sessions only when supported by the API, attaching idempotency per part.
- When using signed download URLs, **never send the API Bearer token** to the storage origin; check TLS, redirects, and expiry.
- Clear errors for HTTP `413 Payload Too Large`, `416 Range Not Satisfiable`, or checksum mismatches.

### 11.3. Batches and Partial Success Need Dedicated Contract APIs

A `POST /v1/batches` endpoint may be **atomic all-or-nothing** or **best-effort**. SDKs must never assume every 2xx status means every item succeeded. If the API returns `202`, return an operation handle that can be polled/canceled per permissions; if the API returns per-item outcomes, model typed per-item results and idempotency. Never auto-replay an entire batch after a timeout if individual items may have been partially processed without a deduplication contract.

## 12. Testing SDKs: Passing Generation Is Not a Quality Gate

Passing codegen and compilation only proves partial **syntactic compatibility**. Before releasing a new SDK version, verify **wire contracts, serialization, policy behavior, errors, and upgrade safety**.

### 12.1. Testing Pyramid

| Layer | What must be proven | Examples |
|---|---|---|
| OpenAPI lint/validate | Spec parses, unique `operationId`, valid schemas/responses | CI parser + ruleset |
| Generation reproducibility | Same spec/tool/config yields deterministic diff | Regenerate in clean workspace, compare output |
| Build/package | Generated code compiles, tests run, Java version supported | Maven/Gradle with dependency lock |
| Serialization | Missing/null, unknown enums, timestamps/decimals, polymorphism | Golden JSON snapshots, round-trip |
| HTTP adapter | Statuses, headers, Problem Details, CORS if browser | Fake HTTP server/WireMock/MockWebServer |
| SDK policy | Tokens/redirects/retries/idempotency/timeouts/pagination | Unit tests with fake clock/transport |
| Consumer contract | New SDK vs. old/new server; old SDK vs. new server | Compatibility matrix |
| End-to-end | TLS, auth, rate limits, DB, concurrent PATCH, operation monitor | Sandbox integration environment |

An HTTP mock returning responses per OpenAPI **is not enough** to prove the production server genuinely follows the spec; test against a real server (or run provider contract tests). Conversely, an end-to-end happy path passing does not prove the SDK handles tri-state JSON, TLS redirects, or timeouts accurately.

### 12.2. JUnit Façade Test: Stale ETag Is Never Discarded

Example testing `OrderSdk` from section 7 using a fake port, independent of generated library method names:

~~~java
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderSdkTest {
    @Test
    void staleIfMatchIsPreservedAndSurfaced() {
        AtomicReference<String> sentIfMatch =
            new AtomicReference<>();
        OrdersPort fake = new OrdersPort() {
            @Override
            public SdkHttpResponse<OrderDto> getOrder(String id) {
                return new SdkHttpResponse<>(
                    200, Map.of("ETag", List.of("\"ord-v7\"")),
                    new OrderDto(id, "DRAFT", "Old"));
            }

            @Override
            public SdkHttpResponse<OrderDto> patchNote(
                    String id, String ifMatch, NotePatch patch) {
                sentIfMatch.set(ifMatch);
                return new SdkHttpResponse<>(
                    412, Map.of(), null);
            }
        };

        OrderSdk sdk = new OrderSdk(fake);
        VersionedOrder current = sdk.get("ord_42");

        assertThrows(StaleOrderException.class,
            () -> sdk.updateNote(current, "New"));
        assertEquals("\"ord-v7\"", sentIfMatch.get());
    }
}
~~~

This test **does not prove database optimistic locking works** — that is the server integration test's job. It proves the SDK neither drops `If-Match` nor swaps it to force a PATCH past a conflict. Add tests for `304` not deserializing a body, `201` preserving `Location`, `429 Retry-After`, bounded `401` refresh, `403` never refreshing, and `POST` timeout retries keeping **the same key + body**.

### 12.3. Testing Transport Against a Mock HTTP Server

Using WireMock/MockWebServer or an equivalent test HTTP server, return:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2
X-Request-Id: req_test_1

{"type":"about:blank","title":"Unavailable","status":503}
~~~

Verify the SDK:

1. Extracts `status=503`, `Retry-After`, request ID, and safe error body.
2. Does not retry before 2 seconds when policy enforces the header; if remaining deadline is 1 second, **does not retry**.
3. Honors configured max attempts; cancellation aborts retries.
4. On `307 Location: https://untrusted.test/...`, **does not send Bearer tokens** to a different origin.
5. Never logs `Authorization`, cookies, signed URLs, or sensitive raw request bodies.

A fake clock/scheduler lets you test backoff without real-time sleeps; mTLS/certificate/hostname tests should run in a controlled TLS setup. Never disable TLS verification to make tests "easier" and risk leaking that setting into production.

### 12.4. Cross-Compatibility and Server Contracts

Minimum release matrix:

| SDK | Current API v1 | New API v1 release | Notes |
|---|---|---|---|
| SDK v1.3 (supported) | PASS | **Must PASS** with backward-compatible changes | Server-first rollout |
| SDK v1.4 (upcoming) | PASS if feature present | PASS | Do not require undeployed endpoints |
| SDK v2.x (breaking) | Per published compatibility policy | PASS | Migration guide |

Do not confuse the **URL API version** (`/v1`) with the **SDK package version**: an SDK may bump major for public Java API changes while the HTTP API remains at `/v1`. Conversely, the server may ship minor releases without requiring a new SDK if the wire contract stays compatible.

### 12.5. Recommended CI Pipeline

~~~text
Change OpenAPI
  → validate + lint + check backward compatibility
  → generate with pinned toolchain
  → deterministic diff / build / dependency scan
  → serialization golden tests + unit policy tests
  → mock HTTP + provider contract + supported server matrix
  → SDK public API/binary compatibility check
  → version/release notes + samples + staging publish
  → consumer smoke test
  → publish release + SBOM/provenance + support monitoring
~~~

Every arrow is an **owned quality gate**, not just a list of commands. CI must fail if generated output changes unexpectedly or methods are renamed against conventions. OpenAPI diff tools help, yet automated tools **never replace semantic review**: an "additive" schema change can still break consumers via new enums, new defaults, changed authorization, or altered rate limiting.

## 13. Compatibility, SemVer, and the Deprecation Lifecycle

### 13.1. Checking Compatibility Across Three Layers

| Layer | Can break even if other layers stay stable? | Examples |
|---|---|---|
| **Wire/HTTP API** | Yes | Removing fields, changing status/Content-Type, requiring a new scope |
| **Generated/public SDK source & binary** | Yes | Renaming methods/models, changing Java packages, constructors, dependency ABI |
| **Behavioral** | Yes | Retrying POST multiple times, changing default timeouts, redirect policy, unknown enum handling |

For instance, the server adding an optional response property is **typically** backward-compatible on the JSON wire, yet an older SDK configured to fail on unknown fields may crash. Adding a new enum value is usually safe for open-world clients, yet can break exhaustive switches in Java/Kotlin. Renaming `operationId` changes generated client method names even when the HTTP URI and status never moved.

### 13.2. SemVer Is a Promise of the **SDK Package**

The SDK team can publish:

- **PATCH**: bug fixes, security patches, no breaking public source/binary API changes per policy.
- **MINOR**: backward-compatible features/methods added while keeping old methods and behavior.
- **MAJOR**: intentional breaking changes, migration guide, deprecation window.

This is an example of applying Semantic Versioning; actual bumps must follow **the published package policy**. A major dependency upgrade can cause ABI/runtime failures even when generated Java source appears unchanged; test against applications using supported dependency combinations.

Never promise support for "every JDK, every Spring version" if CI only tests Java 17. Publish a concrete version matrix (e.g., Java 17+, server API v1, supported until date X). When upgrading the generator, preserve binary compatibility of the façade where possible and bump public major only on contract breaks.

### 13.3. Safely Removing an API or Field

Suppose `GET /v1/orders/{id}` is being replaced by a new API. Process:

1. Add the new endpoint/field to the spec, support both in parallel, and release an SDK supporting both.
2. Mark the old operation `deprecated: true` in OpenAPI; update docs and release notes.
3. If using HTTP deprecation/sunset signaling, send standard headers with a clear schedule; never treat a header alone as sufficient notice to consumers.
4. Provide a migration guide, before/after examples, support window, and adoption tracking **without exposing user/tenant IDs**.
5. Keep compatibility tests running for old SDKs during the transition window; remove old behavior only per schedule and policy.

Migration guidance should not stop at "rename this method"; cover ETags/`If-Match`, auth scopes, cursor pagination, schema differences, and error types if they also changed. A new endpoint returning `202` instead of `201` introduces a **workflow change** even if the JSON body looks similar.

## 14. Maintenance Responsibilities: Who Actually Owns the SDK?

Never write in the docs "this SDK is auto-generated and unmaintained" if customers depend on that binary. Incidents can stem from a **wrong spec**, **generator bug**, **HTTP adapter**, **server behavior**, or **consumer misuse**; owners and investigation partners must be clear.

### 14.1. Minimum Responsibility Matrix

| Task | API owner | SDK maintainer | Platform/security | Consumer team |
|---|---|---|---|---|
| Accurate URI/method/status/schema/OpenAPI | **Primary owner** | Review developer experience | Review auth/privacy | Report required use cases |
| Pin generator/templates, regenerate | Supply spec version | **Primary owner** | Supply-chain scan | Never hand-edit generated code |
| Generated adapter + Java façade | Align HTTP semantics | **Primary owner** | Review tokens/redirects/TLS | Use public API |
| Backward-compatible server rollout | **Primary owner** | Run SDK compatibility tests | Monitor auth/data leaks | Test app in staging |
| Maven package, docs, changelog, release | Provide API release notes | **Primary owner** | CI signing/SBOM/secrets | Upgrade versions per policy |
| Data/permission incidents | **Investigate server** | Build SDK reproduction | **Security response** | Supply redacted traces |
| Deprecated operations and migration | Decide API timeline | Guide SDK replacement | Check policy/retention | Plan consumer migration |

**One party must have final decision authority** for each change type. In smaller organizations, the API owner and SDK maintainer may be the same team, yet responsibilities must still be recorded in repo ownership rules and bug-triage rotations.

### 14.2. Bug Triage Without Blaming Users

A report saying "Java SDK times out while curl works" must be triaged systematically:

1. Verify SDK version, JDK, HTTP transport flavor, dependency graph, base URL, and a reproducible request **containing no real tokens**.
2. Record HTTP method/route template/status/trace ID/timing—never raw Authorization headers or sensitive payloads.
3. Compare the **generated call** against the raw HTTP contract; check method, headers, proxy, redirects, JSON serializer, and timeouts.
4. Add a regression test in the right layer: spec/server, adapter, façade, or consumer misuse.
5. Release a patch/version, changelog, safe workaround guidance if applicable, and track adoption.

Never tell consumers to hand-patch generated code or "turn off TLS verification" to move forward. If the bug lives in the server (e.g., wrong `ETag` computation), fix the server and **keep the SDK test** so the bug never recurs.

### 14.3. Security Response and Dependency Maintenance

An SDK is a library embedded inside third-party applications; a CVE in an HTTP or JSON dependency can impact hundreds of consumers. Establish processes for:

- Monitoring CVEs, runtime dependencies, licenses, SBOM/provenance, and build integrity.
- Issuing security fixes within committed support windows, with advisories and migration guidance when needed.
- Revoking/rotating publishing credentials; least-privilege package registry permissions.
- Support window policies per **SDK major version**, JDK versions, and server versions.
- Deprecating/yanking dangerous artifacts per registry rules, while avoiding deleting packages still actively consumed without a transition path.

**Never collect unexpected SDK telemetry:** many SDKs run inside sensitive environments; any usage tracking must be opt-in/documented where appropriate, never silently sending URLs, tenant IDs, tokens, or payload bodies back to the SDK vendor.

## 15. SDK Documentation Must Be Runnable and State Limitations Clearly

A README containing only:

~~~java
new OrdersApi().getOrder("ord_42");
~~~

fails to show token setup, 401/412 handling, timeout configuration, pagination, or upgrades. Public examples should follow **realistic user flows**:

~~~java
// OrdersPort is bound to the generated client with a token provider,
// HTTPS base URL, and configured timeout/redirect policies.
OrderSdk orders = new OrderSdk(ordersPort);

VersionedOrder first = orders.get("ord_42");
System.out.println(first.order().status());

try {
    VersionedOrder updated =
        orders.updateNote(first, "Deliver to side gate");
    System.out.println(updated.etag());
} catch (StaleOrderException conflict) {
    // Reload and show diff/merge; NEVER drop If-Match.
    VersionedOrder latest = orders.get("ord_42");
    System.out.println(latest.order().deliveryNote());
}
~~~

This example uses the illustrative classes from section 7, **not out-of-the-box generated code**; `ordersPort` must be implemented and wired by an adapter in the application. For a truly **copy/paste-runnable** README, provide a separate sample project with pinned SDK dependencies, test environment setup, test tokens, and secret management; never put real API keys in READMEs.

### 15.1. Minimum Documentation Package

1. **Quickstart:** Java/JDK requirements, Maven/Gradle coordinates, instantiating `OrderSdk`, sandbox setup, and first GET request.
2. **Authentication:** OAuth2 client credentials vs. user tokens, audience/scopes, refresh, mTLS if applicable; never hardcode secrets.
3. **Common workflows:** creating orders with idempotency, reading ETags and conditional PATCHes, pagination/cursors, uploads/downloads, polling `202` jobs.
4. **Error handling:** typed errors, Problem Details, status mapping, retryable vs. business conflicts.
5. **Configuration:** base URL, proxy/TLS, deadlines, backoff, concurrency, thread safety, logging, and observability.
6. **Compatibility:** SDK/API/JDK version matrix, changelog, migration guides, deprecated behavior, supported generators/runtimes.
7. **Troubleshooting:** trace/correlation IDs, reproducing issues with redacted tokens, where to report security issues.

Certain behaviors **must not be enabled by default**: auto-retrying every POST, auto-following cross-origin redirects, unbounded body deserialization, printing raw requests/responses in debug mode, or silently enabling undisclosed telemetry.

### 15.2. Definition of Done for an SDK Release

| Question | Evidence before publishing |
|---|---|
| Are spec and server aligned? | OpenAPI lint + provider contract tests |
| Is generated output reproducible? | Pinned tool/config and clean regeneration diff |
| Is public API compatibility preserved? | Java source/binary compatibility check and matrix |
| Are HTTP semantics right? | Tests for 201/202/204/304/401/409/412/429/503 |
| Are retries safe? | Same key/body, deadline, Retry-After, no unsafe replays |
| Is security intact? | Token scoping, TLS, cross-origin redirects, redaction tests |
| Are docs usable? | Quickstart runs in sandbox, examples match SDK version |
| Are dependencies safe? | Scans, SBOM/provenance, artifact signing per policy |
| Are maintainers identified? | Owners, support channel, release notes, deprecation plan |
| Is private data protected? | No secrets in logs/metrics/examples, server-side object ACL tests |

Never mark a release **ready** just because "the generator command exited 0". CI can automate many rows in this table, yet humans still need to review behavior, breaking contract changes, and the migration story.

## 16. Practical Exercise: Publishing a Java SDK for the Orders API

**Context:** the `INTEGRATION_API_REST` team maintains `/v1/orders`. They currently generate a Java client from OpenAPI, but consumers complain `getOrder()` hides `ETag`, POST timeouts cause duplicates, and the latest SDK renamed methods after a generator upgrade.

**Implementation requirements:**

1. Author or complete OpenAPI 3.1 for `listOrders/getOrder/createOrder/updateOrderNote`: stable `operationId`s, request/response schemas, `Location`, `ETag`, `If-Match`, `Idempotency-Key`, `Retry-After`, and `application/problem+json`.
2. Choose a Java generator and HTTP library flavor, **pin exact versions/configs/templates**; generate code into a directory separate from handwritten code.
3. Implement the `OrdersPort` adapter and `OrderSdk` façade returning `VersionedOrder` and supporting conditional note updates with `If-Match`; prove consumers do not depend on generated class names.
4. Build a `TokenProvider` fetching tokens with the right audience, TLS/redirect policies that never forward Bearer tokens to other hosts, request deadlines, and a retry budget.
5. Implement `createWithKey(...)` to retry the same logical POST with **the same key and body**. Use a fake server simulating a lost response after commit and verify two orders are not created.
6. Build a bounded pagination iterator; test repeated cursors, expired cursors, 401/403, and cancellation.
7. Write unit tests for missing/null/value JSON, unknown enums, and `OrderSdk` stale ETag; write integration tests for 201/204/304/412/429 and `Retry-After`.
8. Run a compatibility matrix: old SDK against new server; new SDK against current server. Explain an additive OpenAPI change that can still crash old generated clients.
9. Perform a major generator upgrade; measure source/binary API diff and write a migration guide if public methods/models changed.
10. Draft a responsibility matrix for API owner/SDK maintainer/security/consumer, a CI pipeline, Maven artifact publishing steps, and a support policy covering at least one prior major version.

**Advanced challenge:** the server switches order creation to `202 Accepted` with an operation monitor while the SDK previously returned `CreatedOrder` immediately. This is a **behavioral breaking change**; design a façade API returning `OperationHandle`, document `PENDING/COMPLETED/FAILED` states, preserve error/security policies, and draft a migration plan.

**Passing criteria:** generated code is reproducible; the façade never loses HTTP statuses/headers; tokens never leak on redirect; POST retries create no duplicate side effects; PATCH never drops `If-Match`; pagination is bounded; contract/compatibility/security test evidence and clear support ownership are in place.

## 17. Key Takeaways

**OpenAPI is the contract, the generator is a tool, and the SDK is a maintained product.** Generated code reduces boilerplate, yet it will not decide token handling, redirects, retries, deadlines, idempotency, ETags, pagination, error models, or deprecation for you. Keep generated code isolated, pin generators/configs, wrap them in an intentional façade, and protect HTTP behavior with tests.

The hardest part is not generating `OrdersApi.java` the first time—it is **maintaining compatibility and safety across versions of the API, generator, JDK, and consumers**. A good SDK has clear owners, a support schedule, release notes, regression tests, and a clear migration path—rather than an abandoned directory of generated source.
