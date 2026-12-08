# Client and Server Code Generation from API DSLs

A Domain-Specific Language (DSL) describing an API can define endpoints, operations, data types, parameters, requests, responses, errors, and security rules. From such an API contract, the system can generate code for both the client and server sides.

**Client and server code generation** is the process of transforming a model-level or contract-level API definition into source code usable directly in applications. The client side typically receives an SDK to call the API with convenient functions and data types. The server side typically receives interfaces, route handler skeletons, DTOs, validators, serializers, or adapters to implement business logic.

For example, a DSL can describe an operation to retrieve customer information:

```text
api CustomerService version "v1" {
    basePath = "/customers"

    get Customer byId(customerId: UUID) {
        path = "/{customerId}"
        response = Customer
        errors = [NotFound, Unauthorized]
    }
}
```

From this contract, the generator can produce the client function `getCustomerById`, the `Customer` type, a request builder, and a server interface for implementing the customer lookup operation. Both sides share the same contract, reducing the risk of clients sending wrong types or servers returning responses that violate the published structure.

Code generation does not automatically produce all business logic. It generates the code derivable from the contract, while logic such as database queries, pricing calculations, policy checks, or external service calls is typically implemented by developers.

## 1. Why Generate Code from an API DSL?

If each team writes clients and servers manually from documentation, contracts easily drift:

- Clients use different field names than the server.
- Data types or nullability are inconsistent.
- Paths or HTTP methods are wrong.
- Error codes are not handled uniformly.
- One side updates the API while the other has not yet updated.
- Documentation describes one behavior while the implementation does another.

Generating code from a single shared contract source reduces repetitive work and establishes consistent conventions.

Key benefits:

1. **Reduced client-server mismatch:** both sides are generated from the same API model.
2. **Faster development:** eliminates writing repetitive DTOs, request builders, route declarations, and serializers.
3. **Early type checking:** type errors or missing fields can be caught at compile time.
4. **Standardized communication:** paths, methods, headers, status codes, and payloads follow uniform rules.
5. **Multi-language support:** one contract can generate SDKs for Java, Kotlin, TypeScript, Python, or other languages.
6. **Easier updates:** contract changes can regenerate related artifacts.
7. **Consistent documentation:** schemas and operation descriptions can be reused in docs.

Code generation is most valuable when the API contract is the authoritative source of truth and is properly versioned. If the contract does not reflect actual implementation behavior, the generator only produces lots of code consistent with a wrong description.

## 2. Contract-First vs. Code-First

There are two common approaches to defining an API.

### Contract-first

The team designs the API contract first. The contract describes operations, requests, responses, data types, and communication rules. Afterward, generators produce client SDKs and server scaffolding.

Advantages:

- Client and server can be developed in parallel.
- Contracts can be reviewed independently of implementation.
- Compatibility can be checked prior to deployment.
- Multiple languages can share one definition.

### Code-first

The team writes server code first, then uses reflection, annotations, or framework metadata to generate contracts and clients.

Advantages:

- Leverages existing type systems and frameworks.
- Can reduce duplicate declarations.
- Fits projects with existing implementations.

The risk is that public contracts may unintentionally depend on internal server details, or implementation changes may inadvertently alter the API.

### API DSL as contract source

A dedicated DSL can follow contract-first while adding business concepts, policies, and constraints that general-purpose IDLs cannot express directly.

For example, beyond data types, a DSL can describe:

- Which fields are required.
- Which operations require specific roles.
- Which values are bounded.
- Which responses can be `null`.
- Which operations have side effects.
- Which APIs require an idempotency key.
- Which versions remain supported.

## 3. Overall Architecture of a Code Generator

A generator typically has multiple stages. It should not convert each DSL line directly into target code strings without an intermediate model.

```mermaid
flowchart TD
    A["DSL API contract"] --> B["Lexer and parser"]
    B --> C["AST"]
    C --> D["Semantic analysis"]
    D --> E["API intermediate representation"]
    E --> F["Validation and normalization"]
    F --> G["Client generator"]
    F --> H["Server generator"]
    G --> I["Client SDK source"]
    H --> J["Server interfaces and stubs"]
    I --> K["Build / compile"]
    J --> K
    K --> L["Generated artifacts"]
```

Stages:

1. Parse the DSL into an AST.
2. Check names, types, references, and API rules.
3. Lower the AST into an API IR (*intermediate representation*).
4. Normalize defaults and metadata.
5. Run generators for each target.
6. Write source files and manifests.
7. Compile or verify outputs if required by the pipeline.

An API IR decouples DSL semantics from individual target languages. Java and TypeScript generators can consume the same operation model without re-parsing the grammar.

## 4. Defining APIs in a DSL

An API contract may consist of:

- Service or API namespace.
- Version.
- Operations.
- Transport methods.
- Paths or topics.
- Path, query, header, and body parameters.
- Request and response schemas.
- Error models.
- Authentication and authorization metadata.
- Pagination, filtering, and sorting.
- Timeout, retry, and idempotency rules.
- Documentation metadata.

Example:

```text
api Inventory version "v2" {
    basePath = "/inventory"

    get listItems(
        category: String?,
        page: Integer = 1,
        pageSize: Integer = 50
    ) -> Page<Item> {
        query = [category, page, pageSize]
        response = Page<Item>
    }

    post createItem(request: CreateItemRequest) -> Item {
        body = request
        responseStatus = 201
        errors = [ValidationError, Conflict]
    }
}
```

Exact syntax depends on the DSL. What matters is that the contract describes all information needed by both client and server.

### Operation identity

Each operation needs a stable identifier. Client function names may be adapted to the target language's naming convention, while the operation identity in the contract should stay stable to support diffs, telemetry, and compatibility analysis.

## 5. AST and API Intermediate Representation

The AST reflects the syntactic structure declared by the author. The API IR represents the analyzed and normalized semantics.

For example, the AST may contain:

- Service declaration nodes.
- Operation nodes.
- Type references.
- Literals and expressions.
- Annotations or metadata.

The API IR can transform this into a fully resolved model:

```text
ApiModel {
    name: "CustomerService"
    version: "v1"
    operations: [
        Operation {
            id: "CustomerService.getCustomerById"
            method: GET
            path: "/customers/{customerId}"
            parameters: [...]
            responseType: Customer
            errors: [...]
        }
    ]
}
```

The IR should be independent of both source syntax and target languages. Consequently, generators can support multiple syntax versions or multiple backends from a single contract model.

### Why is semantic analysis needed?

A parser can verify syntax is valid, yet does not yet know:

- Whether type `Customer` is declared.
- Whether `UUID` is a valid type.
- Whether parameter `customerId` matches a placeholder in the path.
- Whether an operation has duplicate response statuses.
- Whether a request body is allowed with the method per policy.
- Whether a type graph has unsupported cycles.

Semantic analysis resolves these references and rules prior to code generation.

## 6. Type Systems and Type Mapping to Target Languages

An API DSL typically has its own type system. The generator must map each type to the corresponding target language type.

Illustrative example:

| DSL type | Java | TypeScript |
|---|---|---|
| String | String | string |
| Boolean | boolean | boolean |
| Integer | long or BigInteger by range | number or bigint |
| Decimal | BigDecimal | number or decimal library |
| UUID | UUID | string or UUID wrapper |
| Date | LocalDate | string or Date wrapper |
| DateTime | Instant | string or Date |
| List<T> | List<T> | T[] |
| Map<K,V> | Map<K,V> | Map<K,V> or Record |
| Optional<T> | Optional<T> | T or undefined/null per contract |

Not all mappings are one-to-one. For instance, JavaScript `number` cannot represent all large integers accurately. If the DSL supports 64-bit integers, the TypeScript generator must decide between `bigint`, `string`, or a wrapper with appropriate serialization.

### Range and precision

Type mapping must preserve DSL semantics:

- Integers have `min`/`max` bounds.
- Decimals have precision and scale.
- DateTime has timezone semantics.
- UUID has a specific format.
- Binary has defined encoding.
- Enums have valid value sets.

Do not map purely based on type names. Generators must consider both constraints and serialization.

## 7. Optional, Nullable, and Default Values

These three concepts must be distinguished:

- **Optional:** the client may omit sending the field or parameter.
- **Nullable:** the field may be sent with a `null` value.
- **Default:** the server or contract supplies a value when the field is unspecified.

Example:

```text
type SearchRequest {
    query: String
    limit: Integer = 20
    cursor: String?
    description: Nullable<String>
}
```

The illustrative syntax above requires clear semantics: `cursor` can be omitted, `description` can hold `null`, and `limit` defaults to `20`. If a target language cannot distinguish these states with ordinary types, the generator may need wrappers or extra metadata.

Omitting a field in JSON is not always equivalent to sending `null`. Client generators must preserve the contract so the server can distinguish absent from explicit `null` when meaningful.

## 8. Generating Client SDKs

Client SDKs enable applications to call APIs using type-safe methods and models rather than assembling URLs, JSON, and HTTP requests manually.

A client generator typically produces:

- API client or service classes.
- Methods for each operation.
- Request models.
- Response models.
- Enums and shared types.
- HTTP transport abstraction.
- Authentication hooks.
- Error types.
- Serialization/deserialization code.
- Pagination helpers if supported by the contract.

For example, DSL operation:

```text
get Customer byId(customerId: UUID) {
    path = "/{customerId}"
    response = Customer
}
```

Can generate a Java API client:

```java
public interface CustomerApi {
    Customer getCustomerById(UUID customerId);
}
```

With an HTTP implementation, the generator can produce a request-building method:

```java
public final class CustomerApiClient implements CustomerApi {
    private final HttpTransport transport;

    public CustomerApiClient(HttpTransport transport) {
        this.transport = transport;
    }

    @Override
    public Customer getCustomerById(UUID customerId) {
        String path = "/customers/" + encodePath(customerId.toString());
        return transport.get(path, Customer.class);
    }
}
```

This is a simplified example. A real SDK must handle base URLs, headers, query parameters, timeouts, authentication, error mapping, cancellation, and serialization.

### Client ergonomics

Generators should produce APIs that are ergonomic and idiomatic for the target language. For example:

- Java can use builders for complex requests.
- Kotlin can use nullable types and data classes.
- TypeScript can use Promises and discriminated unions.
- Python can use dataclasses or Pydantic models.

Do not generate an API that is merely a mechanical copy of the IR if doing so makes the SDK awkward to use.

## 9. Generating Server Stubs and Interfaces

The server generator produces scaffolding for applications to implement API behavior.

Outputs may include:

- Interfaces or abstract handlers.
- Route registrations.
- Request DTOs and response DTOs.
- Deserializers and serializers.
- Validation hooks.
- Error mapping.
- Authentication middleware contracts.
- OpenAPI or API metadata.
- Test skeletons or mock servers.

For instance, from `getCustomerById`, the generator can produce an interface:

```java
public interface CustomerService {
    Customer getCustomerById(UUID customerId);
}
```

A framework adapter can generate the route:

```java
router.get("/customers/{customerId}", request -> {
    UUID id = parseUuid(request.pathParam("customerId"));
    Customer result = service.getCustomerById(id);
    return response.json(200, result);
});
```

The generator creates the glue binding transport to the interface. Developers implement `CustomerService` by querying repositories or invoking business services.

### Stubs are not business implementations

Do not generate dummy handlers returning default data that might accidentally be deployed as production behavior. Stubs should be clearly marked unimplemented, or produce compile-time errors for unimplemented operations if the framework supports it.

## 10. Request and Response Models

Schemas in a DSL typically become model classes or type definitions on both sides.

Example:

```text
type CreateCustomerRequest {
    name: String minLength 1 maxLength 120
    email: Email
    marketingConsent: Boolean = false
}

type Customer {
    id: UUID
    name: String
    email: Email
    createdAt: DateTime
}
```

The generator can produce a Java record:

```java
public record CreateCustomerRequest(
    String name,
    String email,
    boolean marketingConsent
) {}
```

Or a TypeScript interface:

```typescript
export interface CreateCustomerRequest {
  name: string;
  email: string;
  marketingConsent?: boolean;
}
```

The TypeScript example must accurately reflect default semantics. If the server applies `false` when the field is absent, the client can omit the field; if the contract requires an explicit value, the property must be required.

### Model evolution

When adding an optional field, older clients can generally keep working if the server handles it properly. When adding a required field to a request, older clients may omit the new field and fail. Generators and compatibility checkers should detect such changes.

## 11. Serialization and Deserialization

Code generation must specify how internal types convert to wire formats and back.

For JSON APIs, define:

- Property names.
- Casing conventions.
- Date/time formats.
- Decimal representations.
- Enum encodings.
- `null` and absent behavior.
- Binary encodings.
- Unknown field handling.
- Polymorphic type discriminators.

For example, suppose the DSL has a `createdAt` field of type `DateTime`. The contract must state whether values are transmitted in ISO 8601 UTC or another format. A Java client can parse it into `Instant`, provided the serializer uses the exact same wire format as the server.

### Unknown fields

When a server adds a new field to a response, older clients should be able to ignore unknown fields if the contract allows it. If serializers reject unknown fields, adding fields can cause compatibility failures.

For requests, the server must also decide whether to accept unknown fields or return validation errors. This decision must be consistent and documented in the contract.

## 12. Parameter Binding: Path, Query, Header, and Body

An API operation can receive data from multiple locations in an HTTP request.

| Location | Role | Example |
|---|---|---|
| Path | Resource identifier | `/customers/{id}` |
| Query | Filters, paging, optional search | `?page=2&limit=20` |
| Header | Metadata or protocol controls | `If-Match`, `X-Request-Id` |
| Body | Data sent to create or update | JSON request |
| Cookie | Session or per-client info if used | session token |

The DSL should declare parameter locations explicitly rather than letting the generator guess from names.

Example:

```text
get listCustomers(
    region: String @query,
    page: Integer = 1 @query,
    requestId: UUID @header("X-Request-Id")
) -> Page<Customer>
```

Generators must encode path segments and query values properly. Never concatenate raw strings when values may contain special characters. Parameter names can differ between DSL identifiers and wire names, so explicit metadata is required.

## 13. HTTP Methods and Operation Semantics

If the DSL generates REST clients/servers, operations typically map to HTTP methods such as GET, POST, PUT, PATCH, and DELETE.

| Method | Common meaning | Idempotency |
|---|---|---|
| GET | Read resource | Safe and idempotent per HTTP semantics |
| POST | Create or process command | Typically non-idempotent by default |
| PUT | Replace resource state | Typically idempotent |
| PATCH | Partial update | Depends on semantics |
| DELETE | Delete resource | Typically idempotent in intended effect |

Generators should not infer semantics solely from operation names. Contracts must declare method, path, request body, and behavior explicitly.

If an operation has side effects and client retries may resend it, the API may need an idempotency key or request identity. Client generators can provide helpers to pass the key; server stubs can create hooks to implement deduplication.

## 14. Error Models and Exception Mapping

APIs must describe possible errors. Otherwise, clients must treat every error as an unstructured string or status code.

A DSL can declare:

```text
error NotFound {
    code = "CUSTOMER_NOT_FOUND"
    status = 404
    message = "Customer does not exist"
}

error ValidationError {
    code = "INVALID_REQUEST"
    status = 400
    fields = List<FieldViolation>
}
```

Client generators can create typed exceptions or result unions. Server generators can create error response mappers.

Java example:

```java
public sealed interface ApiResult<T>
    permits ApiSuccess, ApiFailure {}

public record ApiSuccess<T>(T value) implements ApiResult<T> {}

public record ApiFailure<T>(ApiError error) implements ApiResult<T> {}
```

Another SDK might use exceptions. Either way, keep error codes stable and avoid relying on message text for branching logic.

### Transport errors and business errors

Transport errors such as timeouts or connection resets differ from business errors like insufficient balance or customer not found. Clients need to distinguish them to decide whether to retry, show a message, or prompt the user to fix input.

## 15. Client and Server Validation

Generators can produce validation code from constraints in the DSL.

Example:

```text
type CreateCustomerRequest {
    name: String minLength 1 maxLength 120
    age: Integer min 18 max 120
    email: Email
}
```

Client SDKs can validate input before sending requests for fast feedback. Servers must revalidate because clients are untrusted and requests may arrive directly without using the SDK.

Validation layers:

- Types and formats.
- Required/optional/nullability.
- Min/max, length, and pattern.
- Enum membership.
- Cross-field relationships.
- Business rules.
- Authorization and resource ownership.

Not every constraint can be generated as client validation. For example, checking whether an email is already registered requires querying the server. Generators should separate pure schema validation from validation depending on data or permissions.

## 16. Authentication and Authorization Hooks

An API contract can declare authentication schemes:

```text
security bearerAuth {
    scheme = "Bearer"
}

operation getCustomer {
    security = bearerAuth
    requiresRole = "customer-reader"
}
```

Client generators can produce token provider interfaces or middleware to attach the `Authorization` header. Never embed hardcoded access tokens into generated source.

Server generators can produce middleware hooks to verify tokens and populate the principal in the request context. Business authorization must still be implemented or configured according to policy.

Distinguish:

- **Authentication:** identifying who the caller is.
- **Authorization:** determining what the caller is permitted to do.
- **Tenant scoping:** determining which scope the data belongs to.
- **Field-level access:** determining which fields may be read or modified.

Generating a route does not mean every authenticated user is allowed to call that route.

## 17. Pagination, Filtering, and Sorting

List-returning APIs typically need pagination to avoid oversized responses.

A DSL can describe:

```text
get listCustomers(
    page: Integer = 1,
    pageSize: Integer = 50,
    sort: String?,
    region: String?
) -> Page<Customer>
```

Generators can produce `Page<T>` models and helpers for iterating through pages.

### Offset pagination

Uses `page`/`limit` or `offset`/`limit`. Simple to understand, but can be slow on large datasets and prone to shifting results when records are added or deleted between reads.

### Cursor pagination

Uses a cursor representing a continuation position. Well-suited for large or frequently changing datasets, though the contract must specify opaque cursors and end-of-data handling.

### Sorting

Contracts should define which fields are sortable, ascending/descending directions, and deterministic tie-breaking rules. Do not let clients pass arbitrary sort expressions straight down to the database.

## 18. Generating Code for Multiple Languages and Frameworks

One contract can generate multiple SDKs and server adapters. Generators must separate shared semantics from language-specific idioms.

Example:

| Target | Client output | Server output |
|---|---|---|
| Java | Service interfaces, DTOs, HTTP client | Controller interfaces, DTOs, validation hooks |
| Kotlin | Suspend functions, data classes | Route/controller contracts |
| TypeScript | Promise-based SDK, interfaces | Handler types, route definitions |
| Python | Typed client, models | Protocols, schemas, router skeletons |
| Go | Client struct, request/response structs | Handler interfaces, route adapters |

Avoid forcing one template across every language. Each target has its own package, naming, error-handling, async, and type-system conventions.

### Target configuration

Generators can accept options:

- Package or module name.
- Namespace.
- HTTP library.
- Serializer.
- Async/sync API.
- Naming convention.
- Nullability mode.
- Documentation format.
- Framework adapter.

Options affecting output must be recorded in the generation manifest and cache key.

## 19. Template Engines and Custom Generators

One implementation approach uses templates to generate files from the API IR. Templates fit repetitive structures like DTOs, method declarations, and route registrations.

However, templates should not contain excessive semantic logic. If a template has to decide type resolution, optionality, or path binding on its own, logic becomes scattered and hard to test.

A clean architecture typically includes:

1. Semantic analysis producing a complete API IR.
2. Target mapper transforming IR into a language-adapted model.
3. Templates or code writers emitting source.
4. Formatters normalizing output.
5. Manifests recording generated files and contract sources.

### Plugin generators

Plugins can be supported to add target languages or frameworks. Plugins need stable APIs, versioning, and permission boundaries. Never load or execute arbitrary generator plugins from untrusted sources in release pipelines.

## 20. Generated Code vs. Handwritten Code

Generated code typically needs separation from developer-written code.

Organizational approaches:

- Place generated sources in a dedicated directory.
- Add headers indicating files are auto-generated.
- Do not edit generated files directly.
- Provide extension points or partial classes where supported by the language.
- Keep business logic in developer-managed files.
- Use a manifest to track which files belong to the generator.

Example directory layout:

```text
src/
  main/
    generated/
      api/
        CustomerApiClient.java
        Customer.java
    handwritten/
      CustomerServiceImpl.java
      CustomerRepository.java
```

If developers edit generated files, the next generation pass may overwrite changes. Generators should warn or clearly specify how to extend without modifying generated files.

### Stable extension points

Server stubs can generate a `CustomerService` interface implemented by `CustomerServiceImpl`. When the contract changes, the interface regenerates and the compiler flags new methods needing implementation.

This lets code generation support API evolution without overwriting business logic.

## 21. Deterministic Generation and Reproducibility

The same contract, generator version, and options should produce identical output.

Deterministic generation enables:

- Easy-to-review Git diffs.
- CI detection of stale outputs.
- Correct caching.
- Reproducible builds.
- Traceable release artifacts.

Causes of non-deterministic output:

- Unstable iteration order of maps or sets.
- Timestamps in file headers.
- Machine-specific absolute paths.
- Unfixed random IDs.
- Differing locales or line endings.
- Unpinned template or plugin versions.

Sort operations, types, and imports deterministically; normalize line endings and encodings; omit timestamps from generated sources unless needed.

## 22. API Versioning and Compatibility

API contracts evolve over time. Generators must support versioning for both the API and generated SDKs.

Changes may be compatible or compatibility-breaking:

| Change | Typical impact |
|---|---|
| Adding a new operation | Usually compatible |
| Adding an optional field to a response | Usually compatible if clients ignore unknown fields |
| Adding a required field to a request | Can break older clients |
| Removing a response field | Can break clients reading that field |
| Changing a field's type | Usually breaking |
| Changing path or method | Breaking |
| Narrowing enum values | Can break clients |
| Changing error codes | Can break error-handling logic |

Compatibility evaluation must rely on contract semantics, not just text diffs.

### API version vs. SDK version

The API version identifies the contract served by the server. The SDK version identifies the client package or generated code release.

These two versions are related, but do not have to be identical. An SDK can issue a patch release while targeting the same API version.

### Deprecation

Operations or fields can be marked deprecated before removal. Generators can emit annotations or warnings in SDKs and documentation.

## 23. Backward Compatibility and Forward Compatibility

**Backward compatibility** means older clients or consumers continue working with newer servers under the committed contract.

**Forward compatibility** means consumers can handle certain future producer changes, such as ignoring unknown response fields.

Helpful guidelines:

- Do not reuse deleted field names for different meanings.
- Add response fields in ways older clients can ignore.
- Avoid adding required request fields to active APIs.
- Keep error codes stable.
- Define policies for unknown enum values.
- Never silently change serialization formats.
- Version semantic changes.

Generators can produce unknown enum fallbacks or wrappers so SDKs do not crash when servers return new enum values, if forward compatibility is required by the contract.

## 24. Generated Documentation and Metadata

The API IR can also generate documentation:

- Operation references.
- Request/response schemas.
- Error catalogs.
- Authentication requirements.
- Example requests and responses.
- SDK usage snippets.
- Changelogs between contract versions.

Documentation should come from the same contract source to minimize drift. However, examples may need testing to ensure they compile or run.

Metadata such as operation IDs, descriptions, deprecation, tags, and source locations are also valuable for IDEs, API catalogs, and observability.

## 25. Testing Generated Clients and Servers

Do not merely check that the generator runs without errors. Generated code must compile and have its behavior verified.

Test layers:

### Generator unit tests

Verify type mapping, naming, path binding, serialization metadata, and template output against small API IRs.

### Golden tests

Compare generated source against expected output. When output changes, reviewers can inspect diffs to see what changed in the generator.

### Compile tests

Compile SDKs and server stubs for each supported target language/framework.

### Contract tests

Verify real requests/responses conform to the contract. Mock servers or consumer/provider contract testing can be used.

### Serialization tests

Round-trip models and verify `null`, absent, enums, decimals, date/time, and unknown fields.

### Integration tests

Run the generated client against the generated server adapter or a real implementation in a test environment. Verify paths, headers, status codes, payloads, and errors.

## 26. Detecting Drift Between Contract and Implementation

A risk is that the server implementation changes without updating the API contract, or generated code is committed while stale.

Drift can be detected by:

1. Running the generator in CI.
2. Comparing generated output against existing committed files.
3. Failing or requiring regeneration if unexpected diffs appear.
4. Running compile and contract tests.
5. Comparing API contracts against implementation metadata if supported by the framework.

Some repositories do not commit generated code and instead generate it during builds. Either approach works, provided the source of truth and regeneration process are clearly defined.

## 27. Security in Code Generation

Generators process contracts and produce source code that gets compiled or deployed. Therefore, DSL inputs and templates must be treated as potentially untrusted data.

Risks include:

- Package or class names containing characters that break source syntax.
- Output paths escaping the generation directory.
- Template injection if data is interpolated directly into template code.
- Generated routes lacking authentication middleware.
- Serializers allowing unsafe type deserialization.
- Secrets written into source or documentation.
- Generator plugins executing arbitrary code.
- Operation or field names colliding after conversion to target naming conventions.

Mitigations:

- Validate identifiers and escape string literals for the target language.
- Normalize output paths and reject path traversal.
- Use safe template engines that do not evaluate inputs as code.
- Generate explicit security metadata and do not omit authorization by default.
- Never emit secrets into artifacts.
- Pin and verify plugins/dependencies.
- Detect name collisions before writing files.
- Bound contract size and complexity.

### Default authentication

If an API contract requires protection yet the server generator emits routes without authentication hooks, generated scaffolding can create a false sense of security. Generators should fail or clearly flag policies not yet wired into the implementation.

## 28. Generating Code for Asynchronous and Streaming APIs

Not every API is simple request-response. Contracts can describe:

- WebSockets.
- Server-Sent Events.
- Streaming HTTP.
- Message brokers.
- Async operations with job IDs.
- Callbacks or webhooks.

Client generators must produce APIs suited to async models, cancellation, and reconnection if defined.

Server generators can produce handler interfaces or registration hooks for event streams.

For async jobs, an operation may return a job ID first, after which clients poll status or subscribe to events. Contracts must specify states, timeouts, errors, and retention.

## 29. Code Generation and Runtime Performance

Code generation can produce convenient wrappers, but should not introduce unnecessary overhead.

Factors:

- Number of objects allocated during serialization.
- Buffering entire responses vs. streaming.
- Connection reuse and connection pooling.
- Retry and timeout defaults.
- Async scheduling.
- Whether pagination helpers load all data eagerly.
- Whether validation repeats across multiple layers.
- Whether serializers use reflection or specialized code.

Generators should allow configuring transports and serializers to fit the application while keeping behavior consistent with the contract.

## 30. End-to-End Example: Customer Management API

Suppose a DSL contract:

```text
api CustomerApi version "v1" {
    basePath = "/customers"

    type Customer {
        id: UUID
        name: String
        email: Email
    }

    type CreateCustomer {
        name: String minLength 1 maxLength 100
        email: Email
    }

    post create(request: CreateCustomer) -> Customer {
        body = request
        responseStatus = 201
        security = bearerAuth
        errors = [ValidationError, Conflict]
    }

    get byId(id: UUID) -> Customer {
        path = "/{id}"
        security = bearerAuth
        errors = [NotFound, Unauthorized]
    }
}
```

From the contract, the generator can produce:

- `Customer` and `CreateCustomer` models.
- `CustomerApiClient` with `create` and `byId`.
- HTTP transport interface.
- Error types and serializers.
- Server interface `CustomerService`.
- Route adapters for POST and GET.
- Request validation hooks.
- Authentication metadata.
- API reference documentation.

Developer implementation:

```java
public final class CustomerServiceImpl implements CustomerService {
    private final CustomerRepository repository;

    public CustomerServiceImpl(CustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public Customer byId(UUID id) {
        return repository.findById(id)
            .orElseThrow(CustomerNotFoundException::new);
    }
}
```

The generated route invokes the implementation through the interface. The client SDK builds requests using the exact same path, schema, and error contract. Thus, the contract serves as the binding link between both sides.

## 31. Workflow for Implementing an API DSL Generator

An implementation workflow can include:

1. Define grammar for APIs, operations, types, parameters, responses, and errors.
2. Build AST and semantic analyzer.
3. Design a target-language-independent API IR.
4. Define type mapping, optionality, nullability, and wire formats.
5. Build a client generator for a primary target.
6. Build server interface and adapter generators.
7. Generate serializers, validators, and error mappings per contract.
8. Design extension points for developers to add business logic.
9. Add generator targets or frameworks via versioned plugins.
10. Ensure deterministic output with manifests.
11. Add compatibility analysis and deprecation metadata.
12. Write golden, compile, serialization, and contract tests.
13. Integrate generation into build/CI.
14. Check for drift between contracts, generated outputs, and implementations.
15. Version and publish SDKs/artifacts with provenance.

## 32. Common Design Mistakes

**Generating code directly from AST without an IR.** Target logic gets mixed with DSL syntax and supporting multiple languages becomes difficult. Use an API IR with analyzed semantics.

**Type mappings losing precision.** Decimals or large integers can lose accuracy. Explicitly define ranges, precision, and serialization.

**Not distinguishing optional and nullable.** Clients might send `null` instead of omitting fields or vice versa. Model these states separately.

**Generated server stubs containing fake behavior.** Placeholders could be deployed as real logic. Mark them clearly or require explicit implementations.

**Editing generated files directly.** Changes get overwritten on regeneration. Use extension points and developer-managed sources.

**Not validating paths and identifiers.** Names from contracts could produce invalid source or write files outside directories. Validate and escape per target.

**Ignoring error models.** Clients end up handling inconsistent status codes and messages. Generate typed errors and error mappings.

**Not checking authorization.** Generated routes could be exposed beyond intended permissions. Generate security hooks and require policies to be wired at runtime.

**Not compile-testing outputs.** Generators could emit syntactically invalid code or library incompatibilities. Compile every target in CI.

**Not checking compatibility.** Small contract changes can break older clients. Use compatibility analysis and versioning.

**Non-deterministic outputs.** Git diffs churn constantly and caching breaks. Normalize ordering, timestamps, paths, and encodings.

**Uncontrolled generator plugins.** Plugins could execute arbitrary code or alter outputs unexpectedly. Pin versions and restrict trust boundaries.

## 33. Self-Review Questions

1. What is client and server code generation, and what problems does it solve in API DSLs?
2. How does contract-first differ from code-first in workflow and source of truth?
3. Why should a generator have an API intermediate representation?
4. What must semantic analysis check before generating code?
5. How must type mapping handle range, precision, and wire formats?
6. How do optional, nullable, and default values differ?
7. What components does a client SDK typically include?
8. How do server stubs and interfaces help developers implement business logic?
9. How must path, query, header, and body parameters be bound?
10. How do error models help clients and servers standardize error handling?
11. Why does client validation not replace server validation?
12. How do authentication and authorization differ in generated APIs?
13. How should pagination, filtering, and sorting be described in contracts?
14. How should generated code be separated from handwritten code?
15. How does deterministic generation support reviews, caching, and reproducibility?
16. Which API changes commonly break compatibility?
17. What aspects do contract tests and compile tests verify?
18. How can drift between contracts and server implementations be detected?
19. How must generators defend against path traversal, template injection, and name collisions?
20. Design a DSL contract for a product management API, specifying the client SDK and server stubs to generate.

Client and server code generation turns API contracts into components usable directly in applications while keeping both sides anchored to the same data and communication model. When a generator has a clean IR, accurate type mappings, consistent serialization, safe extension points, compatibility checks, and output tests, an API DSL can support multiple client and server implementations while preserving a unified contract.
