# Creating a Sample Data Lookup Tool from a Spring Service

## 1. Objectives and Practice Problem

In the **Building Your First MCP Server over STDIO** chapter, we will implement a small but complete feature: **looking up product information by SKU code**. The sample data is stored in a Spring service, and the lookup functionality is exposed as an **MCP tool** so an AI application can discover and invoke it via the Model Context Protocol (MCP).

This is a classic **Spring AI MCP** use case: an AI application needs to read data that the language model does not know on its own; an MCP Server exposes existing Spring functionality through a unified contract. Later, the same design pattern can be applied to order lookups, internal documentation, inventory, or support tickets, and then wired into an MCP Client and `ChatClient`.

In this lesson, the server runs as a **local process** and exchanges MCP messages over **stdin/stdout**, without opening an HTTP port.

Expected learning outcomes:

1. Create a Spring Boot application with an MCP Server using the `stdio` transport.
2. Write a Spring service that manages sample data, performs lookups, and validates input.
3. Use `@Tool` and `ToolCallbackProvider` to expose a Java method as an MCP tool.
4. Connect an MCP Client, discover the tool, and successfully call it with a valid SKU.
5. Distinguish among found, not-found, invalid input, and failed server process cases.
6. Understand how to protect data, keep `stdout` clean, and extend tools for `ChatClient`.

### 1.1. Expected Output

The MCP Server will provide a tool named `lookup_product` taking input:

```json
{
  "sku": "SKU-101"
}
```

When a product is found, the expected business payload looks like:

```json
{
  "sku": "SKU-101",
  "found": true,
  "name": "Mechanical keyboard",
  "priceVnd": 1290000,
  "availableQuantity": 12,
  "message": "Product found"
}
```

This is the **business result object**. The MCP SDK may wrap that object inside `result.content` of the `tools/call` response in its supported format; do not confuse the business JSON above with the full JSON-RPC frame transmitted over `stdio`.

## 2. Designing the Flow: Spring Service → MCP Tool → MCP Client

```mermaid
flowchart LR
    H[MCP Host / AI Application] --> C[MCP Client]
    C -->|stdin: JSON-RPC| P[Java Process<br/>Spring AI MCP Server]
    P -->|ToolCallbackProvider| T[CatalogTools<br/>lookup_product]
    T --> S[ProductCatalogService]
    S --> D[(Sample data Map)]
    D --> S
    S --> T
    T --> P
    P -->|stdout: JSON-RPC| C
    C --> H
```

Each component has distinct responsibilities:

| Component | Responsibility | Should NOT contain |
|---|---|---|
| `ProductCatalogService` | Holds sample data, normalizes SKUs, validates input, and returns results | MCP protocol logic or prompt details |
| `CatalogTools` | Defines tool name/description, accepts parameters, and delegates to the service | Direct data access bypassing the service, or making user authorization decisions |
| `ToolCallbackProvider` | Tells the Spring AI MCP Server which methods are exposed as tools | Product data and query logic |
| MCP Server over `stdio` | Exchanges JSON-RPC, advertises the tool list, dispatches calls | Arbitrary log/debug output printed to stdout |
| MCP Client/Host | Launches the server, initializes the session, discovers and invokes tools; may integrate `ChatClient` | Treating unverified results as ground-truth data |

### 2.1. Why Use Sample Data in a Service?

In a first hands-on implementation, using an immutable in-memory `Map` lets you verify the **tool contract** without needing a database, REST API, or credentials yet. When you swap in Spring Data, a repository, or `WebClient`, the `lookup_product` method can keep the same name, parameters, and return type.

### 2.2. STDIO Is a Protocol Channel, Not an Arbitrary Console

- **stdin:** the MCP Client writes JSON-RPC messages to the Java process.
- **stdout:** the Java process must write only valid JSON-RPC messages back to the client.
- **stderr:** reserved for operational logs, errors, and diagnostic details if configured.

The Spring Boot banner, `System.out.println` lines, stack traces, or logs written to stdout can prevent the client from decoding MCP messages. Therefore, this lab disables the banner and console logs in the minimal config. In real projects, configure logging to **stderr** or a dedicated log sink rather than disabling observability completely.

## 3. Setting Up the Spring Boot Project

### 3.1. Choosing Compatible Versions

You need a JDK supported by your Spring Boot branch, the corresponding Maven or Gradle tooling, and **a Spring AI version that provides the MCP Server STDIO starter**. The examples below use **Java 17, Spring Boot 3.4.5, and Spring AI 1.0.0** to illustrate a project structure on the Spring AI 1.0 line. This is not a claim about the newest release or supported patch level at the time you study; before applying to a production project, check the documentation and compatibility matrix of your chosen Spring AI release.

References:

- [Spring AI Reference](https://docs.spring.io/spring-ai/reference/) — MCP starter, `@Tool`, `ToolCallbackProvider`, and server configuration.
- [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases) — changes across versions.
- [Spring Boot Reference](https://docs.spring.io/spring-boot/) — JDK requirements, Maven, and auto-configuration.

### 3.2. Application Directory Layout

A simple Maven project:

```text
product-catalog-mcp/
├── pom.xml
└── src/
    └── main/
        ├── java/dev/example/catalog/
        │   ├── CatalogMcpApplication.java
        │   ├── ProductSnapshot.java
        │   ├── ProductLookupResult.java
        │   ├── ProductCatalogService.java
        │   ├── CatalogTools.java
        │   └── McpToolConfiguration.java
        └── resources/
            └── application.yml
```

All classes live in the `dev.example.catalog` package and are scanned automatically by `@SpringBootApplication`.

### 3.3. Maven Configuration

Create `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.5</version>
        <relativePath/>
    </parent>

    <groupId>dev.example</groupId>
    <artifactId>product-catalog-mcp</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-ai.version>1.0.0</spring-ai.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>${spring-ai.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-mcp-server</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explanation:** `spring-ai-starter-mcp-server` is the foundational server starter used for the STDIO lab in the corresponding release line. There is no need to add a web starter just for the MCP Server to communicate over stdin/stdout. `spring-ai-bom` keeps Spring AI modules aligned; when switching release lines, verify **starter names, STDIO support, and properties** in the reference docs.

## 4. Writing a Spring Service Returning Sample Data

### 4.1. Product Models

Create `ProductSnapshot.java`:

```java
package dev.example.catalog;

public record ProductSnapshot(
        String sku,
        String name,
        long priceVnd,
        int availableQuantity
) {}
```

`ProductSnapshot` represents static input data. Using `long` models integer VND prices in the example without unnecessary floating-point rounding. For real products, add rules for currency, taxes, price effective dates, and item identifiers.

Create `ProductLookupResult.java`:

```java
package dev.example.catalog;

public record ProductLookupResult(
        String sku,
        boolean found,
        String name,
        Long priceVnd,
        Integer availableQuantity,
        String message
) {}
```

`found` clearly distinguishes "not found" from "found with 0 stock." Using `Long` and `Integer` lets a not-found result represent missing data as `null` rather than misleading `0` values.

### 4.2. Service Containing Data and Lookup Rules

Create `ProductCatalogService.java`:

```java
package dev.example.catalog;

import java.util.Locale;
import java.util.Map;

import org.springframework.stereotype.Service;

@Service
public class ProductCatalogService {

    private final Map<String, ProductSnapshot> products = Map.of(
            "SKU-101", new ProductSnapshot(
                    "SKU-101", "Mechanical keyboard", 1_290_000L, 12),
            "SKU-102", new ProductSnapshot(
                    "SKU-102", "Wireless mouse", 450_000L, 0),
            "SKU-103", new ProductSnapshot(
                    "SKU-103", "USB headset", 790_000L, 5)
    );

    public ProductLookupResult findBySku(String rawSku) {
        String sku = rawSku == null
                ? ""
                : rawSku.trim().toUpperCase(Locale.ROOT);

        if (!sku.matches("SKU-[0-9]{3}")) {
            throw new IllegalArgumentException(
                    "SKU must match format SKU-xxx, e.g. SKU-101");
        }

        ProductSnapshot product = products.get(sku);
        if (product == null) {
            return new ProductLookupResult(
                    sku, false, null, null, null,
                    "Product not found in sample data");
        }

        return new ProductLookupResult(
                product.sku(), true, product.name(),
                product.priceVnd(), product.availableQuantity(),
                "Product found");
    }
}
```

Several design choices stand out:

- `Map.of(...)` creates an immutable sample dataset, sufficient for lookups without a database dependency.
- `trim()` and `toUpperCase(Locale.ROOT)` normalize input so `sku-101` and `SKU-101` resolve to the same product.
- The regex `SKU-[0-9]{3}` enforces a format constraint to reject invalid arguments directly in the service. This rule is **for sample data only**, not a universal SKU standard.
- A valid-format SKU with no matching record returns `found=false`, representing a normal business outcome.
- A malformed SKU throws `IllegalArgumentException` so the integration layer can handle it separately as an input error.
- `SKU-102` has 0 inventory yet still returns `found=true`; this keeps the assistant from confusing "out of stock" with "product does not exist."

**Do not place lookup logic directly inside the MCP layer.** Keeping business logic in `ProductCatalogService` lets the same capability be invoked from a REST controller, batch job, or MCP tool with consistent input rules.

## 5. Exposing the Service as an MCP Tool

### 5.1. Defining the Tool with `@Tool`

Create `CatalogTools.java`:

```java
package dev.example.catalog;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class CatalogTools {

    private final ProductCatalogService catalogService;

    public CatalogTools(ProductCatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @Tool(
            name = "lookup_product",
            description = "Look up the name, price in VND, and available quantity "
                    + "of a sample product by SKU")
    public ProductLookupResult lookupProduct(
            @ToolParam(
                    description = "Product code in SKU-xxx format, e.g. SKU-101")
            String sku) {
        return catalogService.findBySku(sku);
    }
}
```

In this example:

| Element | Meaning |
|---|---|
| `name = "lookup_product"` | The MCP tool name discovered and called by clients; keep it stable across versions |
| `description` of `@Tool` | Helps the AI application understand the tool's purpose and scope |
| `@ToolParam` | Describes the parameter meaning, helping generate the tool schema |
| `String sku` | Caller-supplied input that must be validated in the service |
| `ProductLookupResult` | Structured business result that is easy to inspect and interpret |

The tool description should be specific enough for the model to choose the right function. A vague description like "Get data" gives no clue about parameters or use cases. A clear description also **does not replace server-side authorization or input validation**.

### 5.2. Registering `ToolCallbackProvider`

Create `McpToolConfiguration.java`:

```java
package dev.example.catalog;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolConfiguration {

    @Bean
    ToolCallbackProvider catalogToolCallbacks(CatalogTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Merely adding `@Tool` to a Java method does not guarantee the MCP Server starter sees it. **`ToolCallbackProvider`** is the bridge that exposes `@Tool`-annotated methods to Spring AI's tool callback mechanism and MCP Server according to Spring AI integration conventions.

This application exposes only `lookup_product`. When adding more tools, carefully evaluate which capabilities should be exposed; never automatically expose every internal service, repository, and method over MCP.

### 5.3. Starting the Spring Boot Application

Create `CatalogMcpApplication.java`:

```java
package dev.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogMcpApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogMcpApplication.class, args);
    }
}
```

There is no need to write a manual stdin read loop or `ObjectMapper` code to parse JSON-RPC. When compatible dependency versions and configurations are chosen, the MCP Server starter and MCP SDK handle transport, initialization, tool discovery, and dispatching calls from the MCP Client.

## 6. Enabling STDIO and Keeping stdout Clean

### 6.1. Configuring `application.yml`

Create `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: product-catalog-mcp
  main:
    web-application-type: none
    banner-mode: off
    log-startup-info: false
  ai:
    mcp:
      server:
        name: product-catalog
        version: 1.0.0
        type: SYNC
        stdio: true

# Minimal config so default logging does not pollute stdout.
# In production applications, route logs to stderr or a dedicated logging sink.
logging:
  level:
    root: OFF
```

Explanation:

- `web-application-type: none` avoids starting an unnecessary web server.
- `banner-mode: off` and `log-startup-info: false` keep normal startup lines out of the JSON-RPC stream.
- `spring.ai.mcp.server.stdio: true` selects the stdin/stdout transport on Spring AI branches supporting this property.
- `type: SYNC` fits `findBySku`, which returns immediately; no SSE or HTTP declaration is needed.
- `logging.level.root: OFF` is only a **demo simplification** to stop console logs from writing to stdout. Production apps should configure Logback/Log4j to write to stderr or a separate file while retaining enough logs to investigate failures.

**Verify documentation for your exact version**: properties such as `stdio`, `type`, starter names, and logging behavior can change when upgrading Spring AI. If your project uses another release branch, verify those properties in that pinned version's docs before running.

### 6.2. Building and Running in the Right Process Mode

In the lab project directory, you can run:

```bash
java -version
mvn -version
mvn -DskipTests package
java -jar target/product-catalog-mcp-0.0.1-SNAPSHOT.jar
```

With the `stdio` transport, running `java -jar` puts the process into a state waiting for messages on stdin. **Do not expect a web page at `localhost:8080`**, since the server does not use HTTP. If run directly in a terminal without an MCP Client feeding input, the app may wait or exit when stdin closes, depending on the SDK implementation and terminal environment.

You should let an MCP Host or MCP Client **launch and manage the server process** via `command` and `args`. That way, the host owns stdin/stdout and can terminate the server when no longer needed.

### 6.3. What Must Never Be Written to stdout

The snippet below is **incorrect code to avoid** in a STDIO server:

```java
// Avoid: pollutes the protocol stream
System.out.println("ProductCatalogService started!");
```

If you need manual diagnostic printing during an exercise, use `System.err.println(...)` or better yet configure your logging framework to target stderr. Avoid printing secrets, full user parameters, or sensitive business payloads to logs.

## 7. Discovering and Calling the Tool from an MCP Client

### 7.1. Launching the Server from an MCP Host

Most MCP Hosts allow declaring the command to run a STDIO server. An illustrative JSON configuration:

```json
{
  "mcpServers": {
    "product-catalog": {
      "command": "java",
      "args": [
        "-jar",
        "/absolute/path/product-catalog-mcp-0.0.1-SNAPSHOT.jar"
      ]
    }
  }
}
```

Configuration keys vary by MCP Host; check the documentation of the host you use. The path above is a **placeholder** and must be replaced with the absolute path to your built JAR. On Windows, use native path conventions or forward slashes as expected by the host software; if `java` is not on `PATH`, supply the full path to `java.exe`.

Once the host launches the process, the message exchange proceeds in order:

1. The client sends `initialize` and inspects server capabilities.
2. The client sends `notifications/initialized` to complete the initialization phase.
3. The client calls `tools/list` to read the name, description, and input schema of `lookup_product`.
4. The client calls `tools/call` with `name = "lookup_product"` and `arguments.sku = "SKU-101"`.
5. The server passes the argument into the Java method; the service looks up the item and returns `ProductLookupResult`.
6. The client receives the JSON-RPC response containing the tool result and forwards it to the host or `ChatClient` as needed.

```mermaid
sequenceDiagram
    autonumber
    participant H as MCP Client/Host
    participant P as Java MCP Server (stdio)
    participant T as CatalogTools
    participant S as ProductCatalogService
    H->>P: initialize (JSON-RPC via stdin)
    P-->>H: capabilities (JSON-RPC via stdout)
    H->>P: notifications/initialized
    H->>P: tools/list
    P-->>H: lookup_product + input schema
    H->>P: tools/call lookup_product(SKU-101)
    P->>T: lookupProduct("SKU-101")
    T->>S: findBySku("SKU-101")
    S-->>T: found=true, priceVnd, quantity
    T-->>P: ProductLookupResult
    P-->>H: JSON-RPC result
```

### 7.2. Calling the Tool Over the MCP Protocol

A JSON-RPC message requesting a tool invocation looks like:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "lookup_product",
    "arguments": {
      "sku": "SKU-101"
    }
  }
}
```

This is only the **message body**. Over STDIO, the MCP SDK handles transport framing; the client must initialize first and match each request `id` with its response. No manual HTTP POST is needed, and there is no `/mcp` endpoint in this example.

A typical MCP response carries the matching `id` and places the `tools/call` result inside `result.content`, potentially serialized as JSON text depending on the SDK:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"SKU-101\",\"found\":true,\"name\":\"Mechanical keyboard\",\"priceVnd\":1290000,\"availableQuantity\":12,\"message\":\"Product found\"}"
      }
    ],
    "isError": false
  }
}
```

This is an **illustrative result**, not a byte-for-byte guarantee across every Spring AI MCP version. Structured content or a different serialization strategy will produce a different representation; verify against an actual MCP Client.

### 7.3. Connecting from a Spring AI MCP Client Application

If you want to test the server from a separate Spring Boot host, include the MCP Client starter for your Spring AI release, e.g., `org.springframework.ai:spring-ai-starter-mcp-client`, and configure the STDIO connection:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            product-catalog:
              command: java
              args:
                - -jar
                - /absolute/path/product-catalog-mcp-0.0.1-SNAPSHOT.jar
```

The YAML above shows **how the host launches the process**, not configuration placed inside the MCP Server app. Make sure client and server use matching STDIO transport settings, a compatible JDK to run the JAR, an appropriate working directory, and file read permissions. If your Spring AI version uses different properties, follow that version's reference docs.

When the MCP Client registers the tool callbacks with `ChatClient`, the model can choose `lookup_product` to answer "What are the price and stock for SKU-101?" The application still needs its model starter, credentials, authorization, and error handling configured. A tool discovered over MCP **does not automatically grant permission to access all data**.

## 8. Testing Data and Protocol Scenarios

### 8.1. Expected Business Outcomes

| `sku` argument | Service result | Meaning |
|---|---|---|
| `SKU-101` | `found=true`, price `1290000`, stock `12` | Product exists and is in stock |
| `sku-102` | `found=true`, price `450000`, stock `0` | Normalized to `SKU-102`; product has zero stock |
| `SKU-999` | `found=false`, not-found message | Valid SKU format but absent from sample data |
| `ABC` | `IllegalArgumentException` | Invalid format; input must be rejected |
| `""` or missing `sku` | Parameter or validation error | Never treated as a valid SKU lookup |

**Distinguish two error classes:** `found=false` is a **valid lookup outcome**; schema failures or `IllegalArgumentException` are **input/tool execution errors**. Depending on where the failure occurs and how it is handled, the SDK may convert it into a JSON-RPC error or a tool result with `isError=true`. Clients should inspect actual responses rather than guessing error structures.

### 8.2. Verifying Tool Discovery

Once the MCP Host connects:

1. Verify `tools/list` contains `lookup_product` with a single string parameter `sku`.
2. Verify the tool description distinguishes product lookup from other tools.
3. Test calling an existing SKU, a missing SKU, and a malformed SKU.
4. Check invocation counts on `ProductCatalogService.findBySku` to confirm traffic reaches the service.
5. Verify the process standard output contains no banner or log lines mixed into JSON-RPC.

You can use MCP Inspector or an MCP Host with STDIO support for these checks. Avoid concluding that a tool works merely because the Java process started; you must verify both **discovery** and **tool invocation**.

### 8.3. Checking Process and Runtime Errors

| Symptom | Common cause | How to fix |
|---|---|---|
| `java: command not found` | Host cannot find JDK/JRE on PATH | Provide full path to `java` or adjust host environment |
| `Unable to access jarfile` | `args` uses a relative or wrong file path | Use the absolute path to the built JAR |
| `UnsupportedClassVersionError` | Runtime JDK is older than build bytecode | Check Java target, build JDK, and runtime JDK |
| Client reports JSON parse error | Spring Boot banner, log, or `println` on stdout | Move logs to stderr and reserve stdout strictly for MCP |
| `tools/list` missing `lookup_product` | `ToolCallbackProvider` not registered, wrong package scan, or wrong starter | Check beans, package structure, and Spring AI MCP Server config |
| `tools/call` returns parameter error | Wrong tool name, missing `sku`, or schema mismatch | Compare `tools/list` output and call payload |
| Client closes connection | Process crashed, stdin closed, or host stopped server | Inspect stderr, exit code, lifecycle handling, and bounded retries |
| Tool returns unexpected data | Sample data changed or normalization bug | Test the service independently first, then check tool mapping |

If the protocol stream drops after invoking a write tool, **do not blindly retry** because the server-side operation may already have succeeded. In this lesson, `lookup_product` is read-only, making testing simpler; for write tools, enforce idempotency and transaction state tracking.

## 9. Security and Scaling from Sample Data to Real Data

### 9.1. STDIO Does Not Grant Data Access Authorization

Because the server is a local process launched by the host, it normally runs with the privileges of that OS user account and may inherit environment variables. This has three consequences:

- Do not store tokens, API keys, or passwords in tool descriptions or source code.
- Do not grant the process read access to entire directories or databases when it only needs to query a product catalog.
- If the same host serves multiple users, the service must explicitly verify **whose data is allowed to be returned**; a parameter like `userId` generated by an LLM is not authentication proof.

The sample `Map` data contains no sensitive records. When switching to orders or customer profiles, add authentication/authorization at the service layer and propagate identity context through a trusted mechanism. Never skip permission checks just because a process "runs locally."

### 9.2. Moving to a Real Database

You can replace the `Map` in `ProductCatalogService` with a Spring Data Repository while keeping the external MCP contract intact:

```java
// Illustrative direction; ProductRepository and ProductEntity are defined by the project.
public ProductLookupResult findBySku(String rawSku) {
    String sku = normalizeAndValidate(rawSku);
    return productRepository.findBySku(sku)
            .map(this::toLookupResult)
            .orElseGet(() -> new ProductLookupResult(
                    sku, false, null, null, null, "Product not found"));
}
```

In the illustration above, `normalizeAndValidate`, `productRepository`, and `toLookupResult` are components you still need to implement; you cannot paste this snippet standalone in place of the full service from section 4 and expect it to compile immediately. Its purpose is to show that **the tool layer does not need to change** if the lookup contract stays stable.

With a real API or database, add timeouts, result size limits, sensitive-field filtering, access controls, error handling, and per-tool observability. Data returned by a resource or tool can contain untrusted content; the host must never treat returned data as instructions overriding system policies.

## 10. Hands-On Exercise and Acceptance Criteria

Complete each step in order:

1. Create the `product-catalog-mcp` project following the layout shown; configure STDIO and disable the web server.
2. Add three sample products in `ProductCatalogService`, with at least one product having `0` stock.
3. Create `lookup_product` with `@Tool` and register `MethodToolCallbackProvider`.
4. Build the JAR and let an MCP Host or Spring AI MCP Client launch it via `java -jar`.
5. Call `tools/list` and verify the tool has an accurate description and input schema.
6. Call `lookup_product` with `SKU-101`, `SKU-999`, and `ABC`; record the actual responses or errors.
7. Temporarily add a `System.out.println` log, observe the protocol failure, then remove it and configure a proper logging sink.
8. If you have a `ChatClient` app, ask "Is SKU-102 in stock?" and verify the assistant answers based on `availableQuantity=0` rather than guessing.

| Criterion | Passed when… |
|---|---|
| Spring service works | Valid SKUs return accurate data; invalid inputs are rejected |
| MCP tool properly registered | `tools/list` displays `lookup_product` with a `sku` schema |
| STDIO works | Client initializes, invokes tool, and receives JSON-RPC responses without parse errors |
| Clean layering | `@Tool` method only delegates to the service instead of holding all data itself |
| Correct result handling | Distinguishes `found=false`, zero stock, and parameter errors |
| Transport protected | No banner, logs, or `println` output leaks into stdout |
| Extensible | Swapping the data store does not force renaming the tool or changing public output |

**Practical takeaway:** Creating an MCP Server over STDIO is more than enabling `spring.ai.mcp.server.stdio`. The core work is designing a Spring service with clear business logic, exposing a tool with a clear schema, registering `ToolCallbackProvider`, and verifying protocol messages through an MCP Client. Once those pieces work, AI applications can reach the same capability over a unified MCP contract, giving you a solid foundation for `ChatClient` integration, transport selection, authorization controls, and tool error testing.
