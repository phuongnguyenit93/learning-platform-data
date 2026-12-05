# Input Projections with @ProjectedPayload

A customer registration request might contain a name, contact details, and many other fields. Often, the controller only needs to read a specific subset of data to construct a business command. `@ProjectedPayload` lets you describe an input view using a projection interface rather than requiring the receiving Java class to mirror the entire JSON or XML document structure.

In the **Web Filters and Payloads** chapter of **Spring Data Commons**, this mechanism belongs to the web and projection integration. It helps read payloads according to a declarative contract; validating data, resolving tenants, enforcing permissions, creating entities, and invoking repositories remain separate responsibilities. Input projections also do not alter the querying, mapping, or auditing capabilities of individual storage modules.

## 1. Input Projections Differ from Query Result Projections

Both mechanisms share the idea of a view over data, but their data sources differ:

| Mechanism | Data source | Goal |
|---|---|---|
| Repository projection | Query results / domain objects | Choose the shape of data read from a repository per module capabilities |
| Input projection | JSON/XML request body | Read HTTP data through declared accessors |
| Ordinary request DTO | Request body deserialized into class/record | Create a structured data object defined by the application |

`@ProjectedPayload` marks an interface used for input projection. Getters describe the data to read; path annotations can locate data in a nested structure different from the getter's name.

It does not mean the database only reads a few columns. When an HTTP request is being converted into a projection, no repository query may have happened yet.

A getter named `getEmail()` does not prove the data is a valid email, belongs to the current user, or is permitted to update an entity.

## 2. Path from Request to Repository

A clean design might look like:

```text
Request body
    → message converter supporting projected payload
    → projection interface
    → read required values
    → normalized and validated business command/DTO
    → service applies permissions and data scope
    → create or modify domain object
    → module repository executes persistence
    → response DTO
```

A projection is an HTTP data-reading boundary. It does not automatically call `save`, look up an entity by an ID in the body, or open a business transaction.

Converting a projection into a command is useful when the service needs a data object independent of the JSON/XML reading mechanism. The service does not need to know which JSONPath read the name or how nested the original request was.

The response DTO is a separate contract. There is no need to return the input proxy itself just because it is already available in the controller.

## 3. Prerequisites for Projected Payloads to Work

The examples use Spring MVC and the corresponding Spring Data Web infrastructure. You need:

1. An interface annotated with `@ProjectedPayload`.
2. A message converter capable of creating a projection from the received payload format.
3. Any optional libraries required for the path mechanism used.
4. HTTP configuration accepting the appropriate media types and performing suitable type conversions.

With manual Spring MVC configuration, you can enable Spring Data Web support:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class DataWebConfiguration {
}
```

When the corresponding dependencies are present and the version stack supports this integration, Spring Data Web infrastructure can register the converter for projected payloads. JSONPath typically pairs with the JsonPath library; XML paths use the XmlBeam mechanism and its annotations.

A compatible Spring Boot application may already have part of this auto-configured. Do not layer overlapping configurations without determining which converter is actually handling the request.

Simply having standard Jackson on the classpath does not mean every Java interface can be deserialized as a projected payload. If the specialized converter is not registered or selected, the request may go through another deserialization path and fail because interfaces cannot be instantiated normally.

Use dependency versions compatible with your Spring Data, Spring MVC, and Jackson versions. Do not copy a converter class name from another version and assume it is guaranteed to fit.

## 4. Input JSON Projection Interface

Suppose the API receives JSON:

```json
{
  "customer": {
    "name": "Nguyen Lan",
    "contact": {
      "email": "lan@example.com"
    }
  }
}
```

The interface can read the two required values:

```java
import org.springframework.data.web.JsonPath;
import org.springframework.data.web.ProjectedPayload;

@ProjectedPayload
public interface RegisterCustomerPayload {

    @JsonPath("$.customer.name")
    String getName();

    @JsonPath("$.customer.contact.email")
    String getEmail();
}
```

`getName()` returns a view of the path `$.customer.name`. Getters do not force Java property names to mirror the full `customer.contact` object tree.

The `org.springframework.data.web.JsonPath` annotation is metadata for the payload reading mechanism. It differs from the application directly calling JsonPath library APIs in every controller.

Paths are declared by the application, not passed arbitrarily by the client. The client provides values matching the request schema, while the application decides which data regions are read.

If path annotations are omitted, the projection's default property access behavior must be understood for your active infrastructure. For a critical nested input contract, explicit paths clearly express the API's expectations.

## 5. Controller: Read Once, Then Build a Command

Command example using Jakarta Bean Validation:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

record RegisterCustomerCommand(
        @NotBlank @Size(max = 100) String name,
        @NotBlank @Email @Size(max = 254) String email) {

    static RegisterCustomerCommand from(RegisterCustomerPayload payload) {
        String rawName = payload.getName();
        String rawEmail = payload.getEmail();

        return new RegisterCustomerCommand(
                normalize(rawName),
                normalize(rawEmail));
    }

    private static String normalize(String value) {
        return value == null ? null : value.strip();
    }
}
```

The example assumes a Java version supporting records and `String.strip()`. Length limits are illustrative application policies, not Spring Data defaults.

`@Email` does not verify that the user owns the mailbox or that the address can receive mail. It is a syntactic constraint per the validation provider; `@NotBlank` adds the requirement for non-whitespace content.

The controller validates the command before calling the service:

```java
import jakarta.validation.Validator;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/customers")
class CustomerRegistrationController {

    private final CustomerRegistrationService service;
    private final Validator validator;

    CustomerRegistrationController(
            CustomerRegistrationService service,
            Validator validator) {
        this.service = service;
        this.validator = validator;
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<CustomerView> register(
            @RequestBody RegisterCustomerPayload payload) {

        RegisterCustomerCommand command = RegisterCustomerCommand.from(payload);

        if (!validator.validate(command).isEmpty()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Invalid customer registration data");
        }

        CustomerView created = service.register(command);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}
```

`CustomerRegistrationService` and `CustomerView` belong to the application, assuming the service exposes `register(RegisterCustomerCommand)`. A compatible Bean Validation provider and `Validator` bean are required.

The validation approach here is explicit: data is read from the projection, normalized, turned into a command, and then validated. It does not rely on assuming every constraint on every input proxy is discovered identically across all configurations.

In an application with a standard error policy, `ResponseStatusException` can be replaced by a shared exception and advice returning error codes and field details per contract. The service does not need to know which JSONPath or message converter produced the projection.

## 6. Validation Is Not Automatically Provided by Projection Annotations

`@ProjectedPayload` does not automatically mean fields are required, strings cannot be blank, or emails must be valid.

Different requirements must be declared and enforced separately:

| Requirement | Example mechanism |
|---|---|
| Request body is present | `@RequestBody` contract and MVC configuration |
| Syntactically valid JSON/XML | Parser / message converter |
| Getter reads an appropriate value | Paths, return types, and conversion |
| Non-blank name, valid email format | Validation on extracted data |
| Email not yet registered within required scope | Service policy and matching data constraints |
| Caller is authorized to create customers | Business access policy |

Declarative validation on interfaces/getters can be used when the stack and provider properly support it. However, merely adding `@Valid` does not invent missing constraints or replace deciding how absent properties are handled.

With an intermediate command, the application has a clear place to validate data independently of proxy shape. If the service is also invoked from batches, queues, or other endpoints, shared business rules must also be enforced at the appropriate boundary; do not treat validation in one controller as a guarantee for every entry point.

## 7. Multiple JSONPaths for a Single Accessor

An API migration period might need to support both the legacy format:

```json
{
  "name": "Nguyen Lan",
  "email": "lan@example.com"
}
```

and the new format with a nested `customer` object. An alternative interface can declare candidate paths:

```java
@ProjectedPayload
public interface CompatibleCustomerPayload {

    @JsonPath({"$.customer.name", "$.name"})
    String getName();

    @JsonPath({"$.customer.contact.email", "$.email"})
    String getEmail();
}
```

This is an alternative contract choice to the section 4 interface. The annotation lets you declare lookup paths in the order supported by the infrastructure, rather than acting as a request to merge all values.

Publish the policy for requests containing both forms with conflicting values. Do not assume the path-selection mechanism automatically checks for conflicts or rejects contradictory payloads.

Also do not infer that a first path with a `null` value is always treated identically to a missing path and falls back to the next path. Verify the behavior of your library version and accepted schemas.

If the contract requires observing both values simultaneously, checking conflicts, or distinguishing presence states, a structurally controlled DTO/parser may be more appropriate than a unified getter.

The ability to read multiple structures does not replace API versioning plans. Define how long the legacy format is supported and a shared normalization rule set so the service does not implicitly handle two divergent contracts.

## 8. Return Types Must Match the Selected Data

A path selecting a single value and a deep-scan path have different semantics:

```text
$.customer.contact.email   → targets a specific location
$..email                   → deeply searches for email properties
```

If a document contains multiple objects with `email`, a deep-scan expression can select multiple results or results outside the region the application intended. Do not declare a `String` return type and assume the parser always picks the exact single element you want.

When a collection is needed, choose a path and collection type compatible with the projection mechanism in use. When a single field is needed, target a specific location and validate data that violates structural expectations.

Projections can also combine nested views or complex type mappings depending on the projection factory/converter capabilities. That does not mean arbitrary getters, generics, or collection types behave identically in every version.

If the payload is complex, has many conditional branches, or needs cross-field constraints, an explicit DTO usually makes schema representation and validation easier to follow.

## 9. Reading XML Through the Same Projection Idea

When XmlBeam and a compatible XML converter are supported, the interface can declare XPath alongside JSONPath:

```java
import org.springframework.data.web.JsonPath;
import org.springframework.data.web.ProjectedPayload;
import org.xmlbeam.annotation.XBRead;

@ProjectedPayload
public interface CustomerContactPayload {

    @JsonPath("$.customer.name")
    @XBRead("/customer/name")
    String getName();

    @JsonPath("$.customer.contact.email")
    @XBRead("/customer/contact/email")
    String getEmail();
}
```

Corresponding XML payload:

```xml
<customer>
    <name>Nguyen Lan</name>
    <contact>
        <email>lan@example.com</email>
    </contact>
</customer>
```

JSONPath and XPath are two distinct location mechanisms. Never copy an expression from one language to the other expecting identical semantics.

If the XML uses namespaces, XPath expressions and namespace configuration must match. Broad scan paths like `//name` should also be evaluated carefully when documents contain multiple same-named elements across branches.

An endpoint intending to accept both JSON and XML can declare both media types in `consumes`, but only when both conversion paths are configured. After reading the data, apply the same command construction and business validation rules.

`Content-Type` describes the request body format and affects converter selection. `Accept` expresses the response format the client wants; it does not replace the uploaded body's `Content-Type`.

There is no need to enable XML if the API only has a JSON contract. Projections do not require an endpoint to support every format the infrastructure is capable of offering.

## 10. Missing Fields, null, and Empty Strings

The following three payloads do not have the same representation:

```json
{"customer": {}}
```

```json
{"customer": {"name": null}}
```

```json
{"customer": {"name": ""}}
```

However, a `String getName()` getter does not fully convey whether the path was present. Behavior may involve a `null` return value, an extracted value, or read/conversion errors depending on configuration.

For creation operations, the application may treat all three as failing the required name constraint. The command and validation in section 5 express that policy for extracted values.

For PATCH or partial updates, the semantics usually differ:

| State | An update contract might choose |
|---|---|
| Field omitted | Keep existing value |
| Field present with `null` | Clear value, if business rules allow |
| Empty string present | Set empty string or reject per rules |

Do not use a nullable getter and assume it preserves all presence states needed for PATCH. You need a design with presence tracking, a patch document, or a DTO suited to the update contract.

Similarly, using a primitive type such as `boolean` for an optional value can make distinguishing missing data hard to express or cause conversion errors. Choose return types and validation rules based on real requirements; do not treat Java default values as proof that the client sent a field.

## 11. Fields Outside the Projection Are Not a Policy for Rejecting Unknown Fields

A request might include extra fields:

```json
{
  "customer": {
    "name": "Nguyen Lan",
    "contact": {"email": "lan@example.com"},
    "tenantId": "other-tenant",
    "role": "ADMIN"
  }
}
```

If the interface only reads name and email, and the controller constructs the command strictly from those two values, the extra fields do not automatically become properties of the command.

However, merely omitting getters does not mean the framework automatically rejects requests containing unknown fields. Projections typically serve a view of data, not a full strict schema-checking policy.

If the contract requires rejecting disallowed properties, use an appropriate structural validation mechanism and determine its scope. Do not assume Jackson's unknown-property rejection settings for regular DTOs always apply identically to every projected payload converter.

Tenant, roles, initial creation status, and auditing metadata should come from application policies when business logic dictates. A service example might use:

```java
UUID tenantId = tenantContext.requireTenantId();

Customer customer = Customer.register(
        tenantId,
        command.name(),
        command.email());

Customer saved = repository.save(customer);
return CustomerView.from(saved);
```

This snippet assumes the domain has a `register` factory, an appropriate CRUD repository, and transactions managed at the service layer. The factory can assign the initial business status; never take roles or tenant arbitrarily from the payload merely because they appeared in JSON.

Spring Data auditing must be configured with the corresponding module, annotations, and auditor provider. `@ProjectedPayload` does not automatically populate auditors or verify identity.

## 12. Reading a Projection Is Not Streaming or Query Optimization

Declaring only two getters does not prove the HTTP server reads only two fields from the network or skips parsing the rest of the document. How payloads are buffered and parsed depends on the converter and underlying libraries.

Projections also do not automatically limit request body size, document depth, or array element counts. If an endpoint needs these limits, configure and enforce them at the appropriate layer per the API contract.

The value of projections lies in declaratively reading an input view and decoupling document structure from Java property names. They do not replace large-document strategies when business requirements truly demand streaming.

Some value extraction or conversion work may happen lazily when accessors are invoked. Therefore, do not assume every field-related error definitely occurs at the moment the projection object is created.

Reading required values once and creating a command clarifies exactly when input errors are handled. Never pass HTTP proxies deep into background jobs, long-running transactions, or business layers that should not know about projection mechanics.

## 13. Classifying Errors at the Payload Boundary

| Scenario | Nature | Remediation |
|---|---|---|
| Body required but missing | Missing HTTP input | Per `@RequestBody` contract, typically 400 error |
| Malformed JSON/XML syntax | Unreadable document | Parse/message conversion error per HTTP policy |
| Unsupported Content-Type for endpoint | No matching format handler | Media type response per MVC configuration |
| Missing path or wrong target type | Data cannot be read per contract | Handle read/type conversion error and validation appropriately |
| Name/email violates constraints | Invalid input data | Intentional validation response |
| Email already exists in required scope | Business/data conflict | Per service policy and persistence constraints |
| Database unreachable | Infrastructure error | Do not disguise as malformed payload |

Do not catch every exception and return "Invalid JSON". A document may be completely well-formed syntactically while violating business constraints; conversely, a repository failure is not a request structure error.

If getters throw exceptions when read, integrate the actual exception types thrown by your stack into the error policy. Do not install an overly broad global handler that turns every programming bug or driver error into HTTP 400.

Error responses should use public codes and messages controlled by the application. Internal paths, parser details, or persistence internals should not become part of the client contract.

## 14. When to Choose a Projection vs. When to Choose a DTO

| Need | Suitable option |
|---|---|
| Reading a small view from varying JSON/XML structures | Projected payload with explicit paths |
| Temporarily supporting two data locations for the same field | Multiple candidate paths, paired with conflict policy |
| Fixed request schema, multi-field validation | Explicit input DTO/class/record |
| Distinguishing missing fields vs. null in PATCH | Presence-tracking types or suitable patch model |
| Rejecting all unknown properties | Schema/deserialization checker with explicit policy |
| Streaming large documents | Suitable streaming parser/API, not inferred from projection |

There is no need to replace every DTO with an interface. Projections shine when locating data within a structure is a significant part of the problem; DTOs shine when the command's structure and constraints should be represented directly.

Both approaches can be combined: projection at the HTTP boundary, validated command in the service, and another DTO for the response. Any combination should serve a concrete requirement rather than adding layers merely to rename objects.

## 15. Integration Verification Scenarios

| Case | What to observe |
|---|---|
| Well-formed JSON payload | Getters read name and email accurately |
| Missing body | Responds per required request contract |
| Name missing/null/blank | Consistent validation policy |
| Malformed email | Does not reach persistence as a valid registration |
| Leading/trailing whitespace in values | Normalized per chosen policy |
| Wrong JSON type at email path | Distinguishes read error from invalid email string |
| Payload includes extra role/tenantId | Does not alter command permissions or tenant |
| Two candidate paths both have distinct values | Follows published conflict policy |
| JSONPath scans multiple results | Does not silently pick an unintended single value |
| Supported XML | XPath, namespaces, and Content-Type follow contract |
| XML outside contract | Not implicitly accepted simply because a dependency is present |
| Repository failure | Does not return a misleading syntax-error response |

When diagnosing, trace the selected converter, projection interface, paths, extracted values, normalized command, and validation results. Only afterward inspect the service and persistence if the request reached those layers.

## 16. Self-Check Exercises

### Scenario 1: @ProjectedPayload is present, yet Jackson reports it cannot instantiate the interface

The application only has the standard deserialization path or the projected payload converter was not selected.

**Analysis:** The marker annotation must be paired with the appropriate conversion infrastructure and dependencies. You cannot expect an arbitrary interface to automatically act as a request DTO merely because it defines getters.

### Scenario 2: Getter reads email, so email is assumed to be valid

The payload contains a string violating the API's email rules.

**Analysis:** Extraction and validation are two separate steps. Normalize and validate data—for example, construct a command and apply appropriate Bean Validation.

### Scenario 3: Payload includes role=ADMIN

The interface has no role getter and the controller constructs the command strictly from name and email.

**Analysis:** That field does not enter the defined command automatically, though the request is not necessarily rejected for having unknown fields. Permissions and status must still be determined by the service per contract.

### Scenario 4: Two JSONPaths both exist with different values

The development team assumes the framework automatically detects contradictory requests.

**Analysis:** Multiple paths provide fallback lookup locations, not an automatic conflict-detection policy. Decide on precedence or rejection by design.

### Scenario 5: Using the same nullable getter for PATCH

The application wants to distinguish omitting email from sending email as null.

**Analysis:** A single getter value may not carry enough presence information. Use an update model with explicit presence semantics rather than inferring from null.

### Scenario 6: Only two getters are declared, so very large requests are assumed to be streamed

The payload contains a huge array unused by the command.

**Analysis:** A projection restricts the Java API view; it does not guarantee the parser streams past the rest of the document. Body size limits and large-document handling strategies must be designed separately.

`@ProjectedPayload` helps declare how input data is read without forcing Java structures to mirror the entire document. To use it properly, target fields explicitly, transfer needed values into a validated command, and keep access permissions, tenant isolation, auditing, and repository operations within appropriate business boundaries.
