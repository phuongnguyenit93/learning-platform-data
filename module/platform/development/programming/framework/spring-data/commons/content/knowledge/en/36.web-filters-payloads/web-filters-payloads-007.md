# JSONPath, XPath, and Optional Dependencies for Binding

## 1. Objectives and Scope

In the **Web Filters and Payloads** chapter of the **Spring Data Commons** module, payload projections let you describe data to read from an HTTP body using an interface. Accessors can use JSONPath for JSON or XPath for XML rather than requiring the document structure to match Java property names one-to-one.

After this lesson, you should be able to:

- Distinguish JSONPath, XPath, and ordinary JSON binding.
- Declare payload interfaces with the correct annotations.
- Identify the optional dependencies required for each format.
- Understand the role of HTTP message converters and Spring Data Web support.
- Recognize errors caused by missing libraries, wrong paths, wrong media types, or missing data.
- Transfer extracted data into a validated command before invoking business logic.

This lesson uses Spring MVC. Examples mentioning `ProjectingJackson2HttpMessageConverter` belong to the **Jackson 2** integration branch with matching APIs; choose dependencies based on your project's Spring Data and Spring Framework versions. Do not mix a Jackson 2 converter with a Jackson configuration from another API branch simply because both handle JSON.

This is a Commons web integration feature. It does not depend specifically on JPA and does not automatically provide query implementations for any store type.

## 2. What Do JSONPath and XPath Solve?

Suppose a JSON document has the structure:

~~~json
{
  "customer": {
    "name": {
      "first": "Phuong"
    },
    "email": "phuong@example.test"
  }
}
~~~

The JSONPath expressions:

~~~text
$.customer.name.first
$.customer.email
~~~

point to the two values the application needs to read.

A corresponding XML document:

~~~xml
<customer>
    <name>
        <first>Phuong</first>
    </name>
    <email>phuong@example.test</email>
</customer>
~~~

can use XPath:

~~~text
/customer/name/first
/customer/email
~~~

Both expression languages select data, but their syntax and document models differ:

| Aspect | JSONPath | XPath |
| --- | --- | --- |
| Document | JSON | XML |
| Root in the example | `$` | `/customer` |
| Child element selection | `$.customer.email` | `/customer/email` |
| XML attribute selection | Does not use this XML syntax | E.g., `/customer/@code` |
| Related library in this lesson's integration | Jayway JsonPath | XMLBeam |
| Accessor annotation | `@JsonPath` | `@XBRead` |

Do not use JSONPath like a Querydsl predicate or SQL expression. It selects data inside a payload document; it does not query a repository.

Similarly, XPath in this lesson is evaluated against the input XML, not as a language for reading arbitrary database contents.

## 3. Classes and Annotations to Recognize

~~~java
org.springframework.data.web.ProjectedPayload
org.springframework.data.web.JsonPath
org.xmlbeam.annotation.XBRead
~~~

Role of each annotation:

| Annotation | Role |
| --- | --- |
| `@ProjectedPayload` | Marks an interface used as a payload projection in web integration |
| `@JsonPath` | Binds a JSONPath expression to an accessor |
| `@XBRead` | Binds an XMLBeam XPath expression to an accessor |

`@JsonPath` here is the Spring Data Web annotation. It is not the `com.jayway.jsonpath.JsonPath` API class used to interact directly with the Jayway library.

The converter infrastructure creates an object implementing the interface at runtime, typically via a projection/proxy mechanism. You do not need to write a setter/getter class yourself just to satisfy the interface.

However, an annotated interface alone does not put the right converter on the classpath or into the MVC configuration.

## 4. Optional Dependencies: Based on Features Used

Spring Data Commons does not force every application to pull in all libraries for JSONPath and XMLBeam. An application using a given capability must ensure the required components are actually present.

| Feature | Relevant artifact |
| --- | --- |
| Projection API and Spring Data Web integration | `org.springframework.data:spring-data-commons` |
| MVC HTTP infrastructure | The application's Spring MVC dependencies |
| JSONPath projection in the Jackson 2 branch | Jackson 2 alongside `com.jayway.jsonpath:json-path` |
| XPath projection via XMLBeam | `org.xmlbeam:xmlprojector` |
| Bean Validation checks if chosen by the application | Validation API with a compatible implementation |

"Optional" here does not mean everything still works when libraries are missing. It means applications that do not use that feature are not forced to receive its dependencies by default from Commons.

### 4.1. Maven Declaration Examples

If the project already includes Spring Data Commons and Spring MVC via a starter, do not redeclare them merely to duplicate dependencies.

The addition for JSONPath looks like:

~~~xml
<dependency>
    <groupId>com.jayway.jsonpath</groupId>
    <artifactId>json-path</artifactId>
</dependency>
~~~

If using XMLBeam:

~~~xml
<dependency>
    <groupId>org.xmlbeam</groupId>
    <artifactId>xmlprojector</artifactId>
</dependency>
~~~

These snippets omit versions assuming compatible dependency management already supplies them. If the BOM or parent does not manage an artifact, the application must explicitly declare a compatible version.

Do not interpret omitting versions in the examples as meaning Maven will pick an arbitrary version on its own.

### 4.2. Compile, Runtime, and Test Are Three Distinct Scopes

If source code imports:

~~~java
import org.xmlbeam.annotation.XBRead;
~~~

XMLBeam must be available when compiling that source.

If production runtime must perform JSONPath projections, Jayway JsonPath must be present in the runtime artifact. Adding the library only in test scope does not solve the production path.

A Spring MVC test suite may pull in JsonPath to support `jsonPath(...)` assertions. Having test assertions pass does not prove the library is packaged in the real application.

Distinguish clearly:

| Scope | Question to answer |
| --- | --- |
| Compile | Are the annotations and classes referenced in source found? |
| Runtime | Are the required converters and engines included in the packaged app? |
| Test | Which dependencies are tests borrowing that production lacks? |

For shared libraries, optional dependencies also affect whether consumers automatically receive transitive dependencies. Consumers using a feature should declare their requirements explicitly.

## 5. JSON Payloads with JSONPath

~~~java
import org.springframework.data.web.JsonPath;
import org.springframework.data.web.ProjectedPayload;

@ProjectedPayload
public interface CustomerJsonPayload {

    @JsonPath("$.customer.name.first")
    String getFirstName();

    @JsonPath("$.customer.email")
    String getEmail();
}
~~~

With the JSON at the beginning:

~~~text
getFirstName() -> "Phuong"
getEmail()     -> "phuong@example.test"
~~~

The method name `getFirstName` does not require the document to have a flat property named `firstName`, because the annotation specifies where to read.

This is a path-based data extraction capability, not a full schema transformation mechanism.

### 5.1. Multiple Fallback Paths

Alternative locations can be declared:

~~~java
@JsonPath({
    "$.customer.email",
    "$.email"
})
String getEmail();
~~~

This is useful when intentionally supporting two payload shapes. It does not automatically merge two emails into a single business value.

Define and test these cases:

- Only the first path exists.
- Only the second path exists.
- Both contain data.
- One path has null or an empty string.
- Neither contains data.

Do not rely on guesses about fallback ordering to resolve payloads with two conflicting values. If the contract must reject conflicts, implement explicit checking logic.

### 5.2. Cardinality Must Match the Return Type

A path targeting a single value differs from a wildcard path selecting multiple values.

~~~java
@JsonPath("$.customer.aliases[*]")
java.util.List<String> getAliases();
~~~

A collection accessor is more appropriate than a String accessor if the contract returns a list of aliases.

Do not use `$..email` just to "find email anywhere" when the payload might contain emails for multiple people. Recursive descent can pick data outside the business region intended for reading.

For critical fields, prefer sufficiently specific paths and validate the selected data.

## 6. XML Payloads with XPath and XMLBeam

~~~java
import org.springframework.data.web.ProjectedPayload;
import org.xmlbeam.annotation.XBRead;

@ProjectedPayload
public interface CustomerXmlPayload {

    @XBRead("/customer/name/first")
    String getFirstName();

    @XBRead("/customer/email")
    String getEmail();
}
~~~

Here the XPath annotation comes from XMLBeam. Merely adding a Jackson XML mapper does not make XMLBeam projections work automatically.

If documents use XML namespaces, namespace-less paths in examples will not automatically work for all documents. Configure and test XPath expressions against the actual payload's namespaces.

Similarly, `//email` is broader than `/customer/email`; it can match multiple locations. Do not use broad paths to mask an insufficiently understood schema.

### 6.1. Can Both Annotation Types Be Placed Together?

An interface can describe accessors using both JSONPath and XPath if the application intentionally supports both engines.

Example:

~~~java
@ProjectedPayload
public interface CustomerPayload {

    @JsonPath("$.customer.email")
    @XBRead("/customer/email")
    String getEmail();
}
~~~

The snippet requires the corresponding imports from earlier sections.

The dependency consequence is concrete: this interface source references both Spring Data and XMLBeam annotations. Any project compiling it needs those annotation classes, even if a specific endpoint only accepts JSON.

If you only need JSON, separating a JSON-only interface as in the previous example keeps the contract and dependency requirements clearer. Do not add XMLBeam simply because a code sample combined both annotations.

## 7. The HTTP Message Converter Is What Actually Reads the Body

Conceptual processing flow:

~~~text
HTTP request
    |
    +-- Content-Type determines input format
    |
    v
MVC selects HttpMessageConverter that can read the parameter type
    |
    +-- JSON: projection converter + Jackson + JsonPath
    |
    +-- XML: XMLBeam converter + XMLBeam
    |
    v
Payload projection interface
    |
    v
Read accessors -> validate -> application command
    |
    v
Business service -> repository/template if applicable
~~~

In this lesson's API branch, the two converters to recognize are:

~~~java
org.springframework.data.web.ProjectingJackson2HttpMessageConverter
org.springframework.data.web.XmlBeamHttpMessageConverter
~~~

Spring Data Web support has a mechanism for registering the appropriate converters when the integration is enabled and required dependencies are on the classpath.

Do not check only for the presence of annotations. Verify that the appropriate converter is registered in the actual MVC configuration, especially when the application customizes its converter list.

### 7.1. Regular Converters vs. Projection Converters

A Jackson converter can read regular DTOs or records. That does not prove it will instantiate a payload projection interface with Spring Data's JSONPath semantics.

If another converter handles the type first without properly supporting interface projections, requests can fail even though the JsonPath engine is already in the dependency tree.

Both converter order and `canRead` conditions matter. Do not troubleshoot errors by adding duplicate converter instances without checking which converter is actually selected.

### 7.2. Manual MVC Configuration Must Preserve Other Converters

If the project configures message converters manually, add projection converters through the appropriate extension hook while keeping converters for all other request/response types.

In MVC, replacing the entire converter list and extending the existing list are two different actions. Serving payload projections does not mean the application's response DTOs no longer need a regular JSON converter.

For Jackson, also preserve ObjectMapper settings such as date/time modules, naming policies, or other configurations published by the application. A converter created with its own default ObjectMapper may not share the same policies as the existing converter.

### 7.3. HTTP Clients Do Not Automatically Inherit Server-Side MVC Configuration

If using RestTemplate in the corresponding API branch, you may need to register converters on the client itself:

~~~java
import org.springframework.data.web.ProjectingJackson2HttpMessageConverter;
import org.springframework.data.web.XmlBeamHttpMessageConverter;
import org.springframework.web.client.RestTemplate;

RestTemplate client = new RestTemplate();

client.getMessageConverters().add(
        0, new ProjectingJackson2HttpMessageConverter());

client.getMessageConverters().add(
        0, new XmlBeamHttpMessageConverter());
~~~

The snippet illustrates a client actively supporting both formats, assuming all dependencies are present. If only JSON is used, do not instantiate the XML converter.

Inserting at the front of the list gives projection converters a chance to be evaluated ahead of general-purpose converters; still verify the data types and media types of concrete calls.

If the application has a customized ObjectMapper, configure the client's JSON converter consistently with those requirements rather than assuming this minimal snippet reflects full configuration.

Do not conclude RestClient, WebClient, or other HTTP clients use the exact same mechanism simply because the RestTemplate example works. Each client has its own extension points.

## 8. Controller Accepting JSON or XML and Converting to a Command

The example chooses a preview endpoint that does not persist data:

~~~java
public record CustomerCommand(String firstName, String email) {
}
~~~

~~~java
public record CustomerPreview(String firstName, String email) {
}
~~~

Controller:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class CustomerPreviewController {

    @PostMapping(
            value = "/customer-previews",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public CustomerPreview fromJson(
            @RequestBody CustomerJsonPayload payload) {

        CustomerCommand command = command(
                payload.getFirstName(),
                payload.getEmail());

        return new CustomerPreview(
                command.firstName(), command.email());
    }

    @PostMapping(
            value = "/customer-previews",
            consumes = MediaType.APPLICATION_XML_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public CustomerPreview fromXml(
            @RequestBody CustomerXmlPayload payload) {

        CustomerCommand command = command(
                payload.getFirstName(),
                payload.getEmail());

        return new CustomerPreview(
                command.firstName(), command.email());
    }

    private static CustomerCommand command(
            String firstName, String email) {

        return new CustomerCommand(
                requiredText("firstName", firstName),
                requiredText("email", email));
    }

    private static String requiredText(
            String field, String value) {

        if (value == null || value.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Missing required value: " + field);
        }

        return value.strip();
    }
}
~~~

Each public type goes in its own Java file when implemented. The snippets do not form a complete Java source set in a single file.

The example only checks required values and trims leading/trailing whitespace. It does not yet perform full email syntax, length, uniqueness, or business rule validation.

Additional checks can be placed on the command or in the application layer. If using Bean Validation, ensure the API/provider is present and validation is actually triggered along the right path; do not assume every getter on a projection is validated identically to a validation-configured DTO.

### 8.1. Content-Type and Accept Have Different Roles

JSON request:

~~~http
POST /customer-previews
Content-Type: application/json
Accept: application/json
~~~

XML request:

~~~http
POST /customer-previews
Content-Type: application/xml
Accept: application/json
~~~

Both methods return JSON in the example. XML input does not require the response to also be XML.

- `Content-Type` describes the body the server needs to read.
- `Accept` describes the response format the client accepts.

Setting only `Accept: application/xml` does not cause a JSON body to be read using XPath.

### 8.2. Read Accessors Within a Clear Processing Boundary

Payload projections may evaluate some information lazily when accessors are called. Therefore, having the request create a proxy does not prove all paths succeeded in reading.

The example controller reads the needed values and creates a command before proceeding. This makes the boundary between the projection and business data clear.

Never pass a payload proxy across multiple layers or store it for asynchronous processing while assuming all binding errors already surfaced when MVC read the body.

### 8.3. Binding Is Not Persisting

The controller does not call a repository and does not modify entities.

If the endpoint later needs to create a customer, the application layer receives the validated command, enforces business rules, and persists using the appropriate module.

Never feed a payload projection directly into a save operation merely because getter names match entity property names. Fields such as id, version, tenant, or auditing information must be governed by application policies.

## 9. Missing, null, Wrong Types, and Extra Payload Fields

A path annotation only describes where to read data; it does not replace schema validation.

| Case | Application decision needed |
| --- | --- |
| Path absent | Allow omission or return a required-field error |
| JSON null value | Equivalent to omitted or not |
| Empty or whitespace-only string | Normalize or reject |
| Path selects multiple values | Use a collection or treat as a contract violation |
| Value incompatible with accessor type | How conversion errors are handled |
| Fields outside projection | Ignore or reject per schema |
| Two fallback paths have conflicting values | How precedence or rejection works |

Exact behavior when a path does not exist also depends on the engine, converter, configuration, and accessor type. Verify it rather than assuming every case returns null or throws the same exception.

Using primitive types for required data can obscure the question "was the value sent?". When you need to distinguish missing values from numeric 0 or boolean false, design return types and validation accordingly.

Fields not read by the projection do not automatically trigger an "unknown property" error. A projection reading only two fields does not mean the payload is restricted to exactly those two fields at the schema level.

## 10. Layer-by-Layer Error Diagnosis

### 10.1. Missing Library or Missing Converter

Possible symptoms include:

- Engine class not found at runtime.
- No converter can read the interface with the sent media type.
- A general-purpose converter attempts to deserialize the interface and fails.
- Tests pass, yet the runtime artifact lacks the dependency.

Check in order:

1. Which annotations or classes does the source reference?
2. Is the artifact containing those classes in the required compile/runtime scope?
3. Does runtime include the engine for the JSONPath or XPath in use?
4. Did MVC register the appropriate converter?
5. Which converter was actually selected for the request?

The HTTP status code alone is insufficient to determine which dependency is missing. Depending on where failure occurs, the application may encounter startup errors, body read errors, or unsupported media type errors.

### 10.2. Right Converter, Wrong Path

If the body is read but expected values are wrong, check:

- JSON field names and nesting depth.
- XML root element and namespaces.
- Case sensitivity in names.
- Path cardinality.
- Accessor return type.
- How the engine handles missing and null values.
- The actual payload sent, not just a different sample payload.

Do not add recursive descent or XPath `//` just to make a test temporarily pass. Broad paths can accidentally pick up a valid value from an unintended location.

### 10.3. Application Errors and Input Errors Should Not Be Lumped Together

A broken expression hardcoded in an annotation is a server configuration/source bug. It differs from a JSON body with syntax errors sent by a client.

Do not mechanically catch every projection error and return HTTP 400. Map clearly recognized input errors while preserving visibility into implementation bugs.

Likewise, a missing engine error is not a "no customer found" payload.

## 11. Resource Limits and Parser Configuration

Application-declared paths in annotations are easier to control than accepting arbitrary JSONPath/XPath expressions from clients.

If a product genuinely needs clients to pass expressions, that is a separate contract requiring explicit syntax restrictions, data access bounds, and evaluation cost limits.

For input payloads, the application also needs appropriate size and complexity limits. Recursive JSONPath or overly broad XPath is not a substitute for an explicit schema.

For external XML, parser configuration must match application policies regarding DTDs, external entities, and external resource access. Adding XMLBeam to dependencies does not prove those settings are secure by default.

These decisions belong to infrastructure configuration and input contracts, not the storage capabilities of JPA, MongoDB, or other Spring Data modules.

## 12. Verifying Configuration and Binding Contracts

### 12.1. Testing JSON Over the HTTP Path

With MockMvc configured with the corresponding converter:

~~~java
mockMvc.perform(post("/customer-previews")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .content("""
            {
              "customer": {
                "name": {
                  "first": "Phuong"
                },
                "email": "phuong@example.test"
              }
            }
            """))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.firstName").value("Phuong"))
    .andExpect(jsonPath("$.email")
            .value("phuong@example.test"));
~~~

The snippet uses a Java text block and assumes MockMvc and the corresponding static imports are configured.

The `jsonPath(...)` assertion in the test reads the **response**. The `@JsonPath` annotation in the payload interface reads the **request body**. These are two separate operations even though both involve JSONPath.

### 12.2. Testing XML Independently

~~~java
mockMvc.perform(post("/customer-previews")
        .contentType(MediaType.APPLICATION_XML)
        .accept(MediaType.APPLICATION_JSON)
        .content("""
            <customer>
                <name>
                    <first>Phuong</first>
                </name>
                <email>phuong@example.test</email>
            </customer>
            """))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.firstName").value("Phuong"));
~~~

A passing JSON test does not prove the XML converter and XMLBeam are working.

If the application only supports JSON, do not invent an XML contract just to "have both examples". Instead, verify XML is handled according to the endpoint's unsupported format policy.

### 12.3. Minimum Test Matrix

| Category | Scenario |
| --- | --- |
| Valid JSON | Single path accurately reads nested data |
| JSON fallback paths | Each shape individually, both shapes, and conflicting values |
| Valid XML | Proper root/paths, plus namespace cases if supported |
| Required values | Missing, null, blank |
| Type and cardinality | Scalars, collections, wrong-type values |
| Document syntax | Malformed JSON/XML |
| Media type | Valid, invalid, or unsupported Content-Type for the endpoint |
| Dependencies | Engine present at runtime, not just test scope |
| MVC configuration | Real context test has converter registered |
| Normalization and validation | Command receives proper values and business checks |

A test that manually constructs a projection factory or invokes Jayway directly only proves that call path. It does not prove Spring MVC selects the right HTTP message converter.

If a standalone test manually registers the converter while the real application fails to scan the required configuration, test results can mask wiring bugs. A test against the application's actual context configuration is required.

## 13. When Should You Use Payload Projections?

| Need | Option to consider |
| --- | --- |
| Reading a few values from a known nested document structure | Payload projection with specific paths |
| DTO/record mapping directly to a simple schema | Standard JSON binding |
| Many validation rules and per-field error messages | DTO/command with explicit validation |
| A small number of published alternative input shapes | Fallback paths with conflict checking |
| Major schema transformation, complex normalization | Explicit mapper or processing pipeline |
| JSON only | Add the JSONPath engine only if that capability is truly needed |
| XML/XPath support | XMLBeam with compatible converter and XML configuration |

Payload projections are helpful when they clarify what data is read. If an accessor accumulates too many fallback paths or legacy compatibility logic, re-evaluate the contract rather than expanding annotations without limit.

## 14. Common Pitfalls

| Symptom | Cause to check | Remediation |
| --- | --- | --- |
| `@JsonPath` compiles yet requests fail to bind | Missing engine or converter | Check runtime dependencies and MVC configuration |
| `@XBRead` fails to compile | Source lacks XMLBeam annotations | Add the XML feature dependency or remove unneeded references |
| Only tests succeed with JSONPath | Library only in test scope | Check runtime artifact |
| Standard Jackson fails to instantiate interface | Projection converter path not used | Verify converter registration and ordering |
| Switching XML mappers does not enable XPath | Confusing XML serialization with XMLBeam projection | Configure the proper engine/converter |
| Value mistakenly read from another branch | Path too broad | Use a specific path |
| Extra fields are not rejected | Projections are not schema validators | Add validation/schema policy if contract requires |
| Required fields still missing | Path declared without validation | Convert to command and validate |
| XML request assumed to require XML response | Confusing Content-Type with Accept | Declare consumes and produces explicitly |
| Service holds onto payload proxy long-term | Unclear data-reading boundary | Extract values at the boundary and create a command |

## 15. Hands-on Exercise

1. Create a nested JSON payload and an interface using two specific JSONPath expressions.
2. Identify clearly which dependencies come via starters and which must be added for JsonPath.
3. Verify the required libraries are present in runtime, not just test scope.
4. If the application needs XML, create a dedicated XPath interface and register compatible XMLBeam integration.
5. Extract data into a command and validate required fields before invoking business logic.
6. Test missing, null, blank, wrong-type values, and a path selecting multiple values.
7. If using fallback paths, document how payloads with conflicting values are handled.
8. Test requests through MVC with explicit Content-Type and Accept headers.
9. Explain why successful binding does not guarantee validation or persistence will succeed.

The exercise meets requirements when you can pinpoint **which engine reads which format**, **which scope each dependency lives in**, **which converter creates the projection**, and **where data is validated before entering business logic**.
