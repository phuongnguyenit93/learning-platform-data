# Calling HTTP APIs with Timeouts and CLI-Appropriate Error Reporting

Spring Shell applications often call external APIs to look up data, synchronize status, or perform an operation from a command. A request must not wait indefinitely, and errors from remote systems need to be translated into messages that CLI users can understand and act on.

This lesson uses Spring Framework 6.1+'s `RestClient` (Spring Boot 3.2+) along with Spring Shell 3.3.x's legacy command annotation API. `RestClient` is a synchronous client well suited for sequentially executed commands. If your application is already built on WebFlux and needs reactive I/O, `WebClient` is the corresponding choice.

## 1. Separating command, service, and HTTP client

Do not put the entire HTTP request, status code analysis, and message formatting inside a command method. Split responsibilities across three layers:

1. **Command:** accept options/arguments, call the service, and present results to the terminal.
2. **Service or API client:** send HTTP requests, deserialize responses into data types, and classify remote errors.
3. **Configuration:** hold base URLs, timeouts, and connection settings in application configuration.

For example, `catalog show 42` can call `CatalogApiClient.findById("42")`. The client handles HTTP communication; the command only needs to receive a `CatalogItem` or a classified business exception.

This layering lets you swap HTTP engines, base URLs, or timeout policies without modifying commands. At the same time, error-mapping logic can be tested independently of the terminal interface.

## 2. Choosing RestClient for synchronous commands

Spring Framework offers several HTTP client choices:

| Client | Model | When appropriate |
|---|---|---|
| `RestClient` | Synchronous, fluent API | Commands that call an API and wait for the result |
| `WebClient` | Non-blocking, reactive | Applications already using Reactor/WebFlux |
| `RestTemplate` | Synchronous, template API | Legacy systems maintained as-is or not yet migrated |

`RestClient` supports configuring base URLs, default headers, request factories, interceptors, and JSON-to-Java object conversion. In Spring Boot, you can inject a pre-configured `RestClient.Builder` to create dedicated clients for each API.

For a CLI executing each command in a request-then-display style, a synchronous API makes the control flow easy to follow. There is no need to call `block()` as with WebClient.

## 3. Dependencies and endpoint configuration

If your Spring Boot project does not yet include Spring Web, add the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
```

Projects already using Spring Shell keep their Spring Shell starter dependency. Manage the Spring Boot version via the project parent or BOM; do not pin a standalone Spring Framework version independently.

Put endpoints and timeouts in configuration:

```yaml
catalog:
  api:
    base-url: ${CATALOG_API_BASE_URL:https://api.example.test}
    connect-timeout: 2s
    read-timeout: 5s
spring:
  main:
    web-application-type: none
```

The value `https://api.example.test` is only an illustrative endpoint. In deployment, pass the real URL via environment variables or environment-specific configuration.
Because `spring-boot-starter-web` also pulls in a web server, set `web-application-type: none` so the CLI application does not start an HTTP server when it only needs `RestClient`.

Configuration can be bound to a record:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "catalog.api")
public record CatalogApiProperties(
    URI baseUrl,
    Duration connectTimeout,
    Duration readTimeout
) {
}
```

Register properties and build the `RestClient`:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(CatalogApiProperties.class)
public class CatalogHttpConfiguration {

    @Bean
    RestClient catalogRestClient(
            RestClient.Builder builder,
            CatalogApiProperties properties) {

        SimpleClientHttpRequestFactory requestFactory =
            new SimpleClientHttpRequestFactory();

        requestFactory.setConnectTimeout(properties.connectTimeout());
        requestFactory.setReadTimeout(properties.readTimeout());

        return builder
            .baseUrl(properties.baseUrl().toString())
            .requestFactory(requestFactory)
            .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE
            )
            .build();
    }
}
```

Spring Boot provides a `RestClient.Builder` pre-configured with suitable message converters and a request factory. This example replaces the request factory with `SimpleClientHttpRequestFactory` to configure explicit timeouts for the Catalog client.

Do not share one client across all APIs if they have different timeout and authentication policies. Creating dedicated beans like `catalogRestClient` lets each remote system's configuration be controlled independently.

## 4. Distinguishing connect timeout and read timeout

Timeouts must be set explicitly. Leaving them at the HTTP engine's defaults may cause wait times to depend on OS or library defaults.

| Timeout type | What it bounds | Example |
|---|---|---|
| Connect timeout | Time to establish a connection to the server | Unable to connect within 2 seconds |
| Read timeout | Time waiting to read data from an established connection | Server sends no further data for 5 seconds |
| Request/deadline timeout | Total time budget for a request | Entire operation must finish within 7 seconds |

`SimpleClientHttpRequestFactory` uses JDK `HttpURLConnection` and provides `setConnectTimeout(Duration)` and `setReadTimeout(Duration)`. `Duration.ZERO` corresponds to an unlimited wait; therefore, CLI applications should configure positive, finite values.

Distinguish read timeout from an overall deadline. A read timeout limits how long a read operation waits; it does not guarantee that the entire request—including all reads, redirects, uploads, and other steps—completes within that exact span. If business requirements demand a strict overall deadline, choose an HTTP engine supporting request timeouts and verify its behavior.

Example timeouts `connect-timeout: 2s` and `read-timeout: 5s` are just starting points. Choose values based on real latency, the API's SLA, and the maximum delay a CLI user will tolerate.

## 5. Calling an API and deserializing JSON into an object

Suppose the API returns:

```json
{
  "id": "42",
  "name": "Inventory",
  "status": "ACTIVE"
}
```

Declare a DTO:

```java
public record CatalogItem(
    String id,
    String name,
    String status
) {
}
```

Client sending a GET request:

```java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CatalogApiClient {

    private final RestClient restClient;

    public CatalogApiClient(RestClient catalogRestClient) {
        this.restClient = catalogRestClient;
    }

    public CatalogItem findById(String id) {
        return restClient.get()
            .uri("/items/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(CatalogItem.class);
    }
}
```

`uri("/items/{id}", id)` uses a URI variable to insert the ID into the path. This lets the URI builder encode the value rather than relying on manual string concatenation.

The call chain consists of:

1. `get()` selects the HTTP method.
2. `uri(...)` specifies the endpoint.
3. `accept(...)` declares the expected response media type.
4. `retrieve()` prepares to execute the request and read the response.
5. `body(CatalogItem.class)` converts JSON into the DTO.

Calling `retrieve()` alone does not execute the request; a terminal operation such as `body(...)` or `toBodilessEntity()` must be called to send the request and consume the response.

If an API might return an empty body when data is expected, check for `null` and translate it into a clear protocol error. Do not let commands accidentally invoke `item.name()` on a null value.

## 6. Error categories when calling HTTP APIs

HTTP errors and connection errors mean different things. The CLI should classify them so users know whether to fix input, check credentials, or retry later.

| Error category | Example | How to report to the user |
|---|---|---|
| Invalid input | HTTP 400 or 422 | Verify the supplied arguments |
| Resource missing | HTTP 404 | Resource ID not found |
| Authentication or authorization | HTTP 401 or 403 | Check credentials and permissions |
| Rate limited | HTTP 429 | Retry later; honor `Retry-After` if present |
| Remote server error | HTTP 5xx | Service is experiencing issues |
| Timeout | Connect/read timeout | API did not respond within the allowed time |
| Unable to connect | DNS, connection refused, TLS, or I/O | Check network and endpoint |
| Invalid response | Malformed JSON or empty body | API returned unreadable data |

With `RestClient`, responses with 4xx or 5xx status are converted by default into a subclass of `RestClientException`. Status handling can be customized via `onStatus(...)`. I/O errors are represented by `ResourceAccessException`, a subclass of `RestClientException`.

Do not collapse every failure into a generic “Unable to call API” message. An HTTP 404 may simply be a mistyped ID; a timeout may warrant retrying. Accurate classification enables actionable troubleshooting guidance.

## 7. Translating HTTP errors into application exceptions

Do not let commands depend directly on low-level HTTP engine exceptions. The client can translate them into an application exception type while preserving the root cause for logging or diagnostics.

Example exception carrying its own exit code:

```java
public class CatalogApiException extends RuntimeException {

    private final int exitCode;

    public CatalogApiException(
            String message,
            int exitCode,
            Throwable cause) {
        super(message, cause);
        this.exitCode = exitCode;
    }

    public int exitCode() {
        return exitCode;
    }

    public static final class NotFound extends CatalogApiException {
        public NotFound(String id, Throwable cause) {
            super("Item not found with ID " + id + ".", 3, cause);
        }
    }

    public static final class Timeout extends CatalogApiException {
        public Timeout(Throwable cause) {
            super("Catalog API did not respond within the allowed time.", 4, cause);
        }
    }

    public static final class Unavailable extends CatalogApiException {
        public Unavailable(Throwable cause) {
            super("Unable to connect to Catalog API.", 5, cause);
        }
    }

    public static final class HttpFailure extends CatalogApiException {
        public HttpFailure(int statusCode, Throwable cause) {
            super(messageFor(statusCode), 6, cause);
        }

        private static String messageFor(int statusCode) {
            return switch (statusCode) {
                case 400, 422 ->
                    "Catalog API rejected the request. Check the parameters.";
                case 401, 403 ->
                    "Access to Catalog API is denied. Check credentials and permissions.";
                case 429 ->
                    "Catalog API is rate-limiting requests. Try again later.";
                default ->
                    "Catalog API returned HTTP " + statusCode + ".";
            };
        }
    }

    public static final class InvalidResponse extends CatalogApiException {
        public InvalidResponse(Throwable cause) {
            super("Catalog API returned invalid data.", 7, cause);
        }
    }
}
```

The client catches exceptions in order from most specific to most general:

```java
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Component
public class CatalogApiClient {

    private final RestClient restClient;

    public CatalogApiClient(RestClient catalogRestClient) {
        this.restClient = catalogRestClient;
    }

    public CatalogItem findById(String id) {
        try {
            CatalogItem item = restClient.get()
                .uri("/items/{id}", id)
                .retrieve()
                .body(CatalogItem.class);

            if (item == null) {
                throw new CatalogApiException.InvalidResponse(null);
            }

            return item;
        }
        catch (HttpClientErrorException.NotFound ex) {
            throw new CatalogApiException.NotFound(id, ex);
        }
        catch (ResourceAccessException ex) {
            if (ex.contains(java.net.SocketTimeoutException.class)) {
                throw new CatalogApiException.Timeout(ex);
            }
            throw new CatalogApiException.Unavailable(ex);
        }
        catch (RestClientResponseException ex) {
            throw new CatalogApiException.HttpFailure(
                ex.getStatusCode().value(),
                ex
            );
        }
        catch (RestClientException ex) {
            throw new CatalogApiException.InvalidResponse(ex);
        }
    }
}
```

Catch order matters:

- Catch `HttpClientErrorException.NotFound` before the general response exception class to identify 404.
- Catch `ResourceAccessException` before `RestClientException` because it represents I/O errors that may contain a timeout cause.
- Catch `RestClientResponseException` to obtain the error response's status code.
- Finally catch `RestClientException` for other client failures, such as response deserialization failures.

When using `SimpleClientHttpRequestFactory`, read timeouts from `HttpURLConnection` typically surface as a `SocketTimeoutException` in the cause chain. `contains(...)` checks nested exceptions. If you change the request factory or HTTP engine, inspect the actual exception types and adjust the classifier accordingly.

Displayed messages omit the raw response body. Response bodies can contain personal data, internal details, or authentication info. Keep the original exception as the cause for controlled logging at the appropriate layer.

## 8. Mapping exceptions to Spring Shell messages and exit codes

In Spring Shell 3.3.x, `@ExceptionResolver` can convert business exceptions into a `CommandHandlingResult`.

`CommandHandlingResult` carries both a message and an exit code. Exit codes are especially useful when commands run non-interactively, such as in scripts or CI/CD pipelines.

Example command:

```java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class CatalogCommands {

    private final CatalogApiClient catalogApiClient;

    public CatalogCommands(CatalogApiClient catalogApiClient) {
        this.catalogApiClient = catalogApiClient;
    }

    @ShellMethod(
        key = "catalog show",
        value = "Display an item from Catalog API"
    )
    public String show(String id) {
        CatalogItem item = catalogApiClient.findById(id);
        return "%s | %s | %s".formatted(
            item.id(),
            item.name(),
            item.status()
        );
    }

    @ExceptionResolver
    public CommandHandlingResult handleCatalogError(
            CatalogApiException exception) {

        return CommandHandlingResult.of(
            exception.getMessage(),
            exception.exitCode()
        );
    }
}
```

The resolver catches `CatalogApiException` instances and returns the appropriate message. The command needs no knowledge of `HttpClientErrorException`, `ResourceAccessException`, or cause chain inspection.

You can document the application's exit code table:

| Exit code | Meaning |
|---:|---|
| 0 | Success |
| 1 | Unexpected error |
| 2 | Invalid command input |
| 3 | Resource not found |
| 4 | API timeout |
| 5 | Unable to connect to API |
| 6 | API returned another HTTP error |
| 7 | Invalid response |

This is an application-defined convention. Keep codes stable if external scripts rely on them.

Spring Shell exit codes matter for non-interactive mode. In a REPL session, users generally continue entering commands after a command fails. If migrating to Spring Shell 4.x, switch from the legacy resolver to `ExitStatusExceptionMapper` and the corresponding `ExitStatus` API; the HTTP client and timeout setup remain independent of that change.

## 9. When to use onStatus?

If you want to translate status codes directly at the request site, `RestClient.ResponseSpec.onStatus(...)` lets you register conditional handlers.

Example:

```java
import org.springframework.http.HttpStatusCode;

CatalogItem item = restClient.get()
    .uri("/items/{id}", id)
    .retrieve()
    .onStatus(
        HttpStatusCode::isError,
        (request, response) -> {
            if (response.getStatusCode().value() == 404) {
                throw new CatalogApiException.NotFound(id, null);
            }
            throw new CatalogApiException.HttpFailure(
                response.getStatusCode().value(),
                null
            );
        }
    )
    .body(CatalogItem.class);
```

This is useful when status rules are tied directly to a specific request. When multiple endpoints share the same rules, configure a default handler on `RestClient.Builder`.

Choose one place to own status mapping to avoid duplicate handling. If 4xx/5xx responses are already mapped inside `onStatus`, the service should not keep handling the same status as if it were still a default exception.

## 10. Bounded and conditional retries

A timeout does not mean a request should always be resent. Retries must depend on operation semantics and API idempotency/recoverability.

| Situation | Should retry? | Notes |
|---|---|---|
| GET temporarily timed out | Possibly | Cap attempt count and total duration |
| HTTP 429 | Possibly | Honor `Retry-After` |
| HTTP 503 | Possibly | Backoff and capped retries |
| HTTP 400 or 422 | No | User needs to fix input |
| HTTP 401 or 403 | Not automatically | Fix credentials or permissions |
| POST creating a resource timed out | With caution | Server may have already processed it even though client missed response |

A safe retry policy typically includes:

- A small, fixed maximum number of retries.
- Exponential backoff, optionally with jitter.
- Total retry time staying within the command's time budget.
- Retrying only transient errors.
- Using an idempotency key when the API supports repeatable write operations.

Never retry indefinitely. With CLI commands, users need to know an operation failed and decide the next step themselves.

## 11. Protecting credentials and error details

When calling APIs, authentication data and responses may contain sensitive information. Ensure you:

- Read tokens from environment variables, secret stores, or secure configuration mechanisms.
- Never log tokens, cookies, or authorization headers.
- Never append tokens to URL query strings.
- Never print raw response bodies to terminal users.
- Never print stack traces in normal CLI output.
- Log causes at an appropriate level, including request IDs or correlation IDs if supplied by the API.
- Never include secret data in exception messages.

Example adding a bearer token from configuration:

```java
return builder
    .baseUrl(properties.baseUrl().toString())
    .defaultHeader(
        HttpHeaders.AUTHORIZATION,
        "Bearer " + properties.accessToken()
    )
    .requestFactory(requestFactory)
    .build();
```

This example only illustrates where to configure the header. In real applications, `accessToken` must come from an appropriate secret source and must not be placed in configuration files committed to source control.

## 12. Testing timeouts and error reporting

Each layer should be tested separately:

| Layer | How to test | What to verify |
|---|---|---|
| HTTP client | Mock 404, 401, 500 responses | Status codes are classified properly |
| Exception mapping | Call service with simulated errors | Correct exception type, message, and exit code |
| Command | Invoke command with mocked service | Clear output, no leaked stack traces |
| Timeout integration | Mock HTTP server delaying response | Request terminates within configured timeout |
| CI/non-interactive | Run command once | Process exits with the contracted exit code |

`MockRestServiceServer` is well suited for simulating statuses, headers, and response bodies without hitting a live service. For socket-level timeouts, use a test HTTP server capable of delaying responses to exercise the real request factory; instant mock responses do not prove network timeouts work.

Minimum test cases:

- API returns 200 with valid JSON.
- API returns 200 with an empty body.
- API returns 404.
- API returns 401 or 403.
- API returns 429 or 5xx.
- Connection refused.
- Server delays response beyond read timeout.
- Malformed JSON response.
- Displayed errors contain no tokens or sensitive response bodies.
- Non-interactive command returns the documented exit code.

For timeout tests, assert duration within a reasonable tolerance rather than exact milliseconds. Actual timings fluctuate due to schedulers, OS behavior, and CI environments.

## 13. Common mistakes

**Not configuring timeouts.** Requests can hang far longer than acceptable for CLI UX. Set finite connect and read timeouts.

**Confusing read timeout with overall deadline.** The two concepts have different scopes. If you must bound the entire operation, pick an HTTP engine supporting request timeouts or overall deadlines.

**Catching all errors and returning one generic message.** Users cannot distinguish 404, timeout, auth failures, or server errors. Classify by status and I/O exception.

**Catching only `RestClientException` without classifying.** `ResourceAccessException` is a subclass of `RestClientException`; handle it specifically to detect connection and timeout failures.

**Reading an error response body and printing it straight to the terminal.** Bodies may contain sensitive data or internal details. Extract only vetted fields if truly needed.

**Retrying every request.** A POST may have succeeded on the server even when the client timed out. Only retry safe operations or those with idempotency keys.

**Putting tokens in URLs.** URLs frequently end up in logs, proxies, and shell history. Use authorization headers.

**Making commands depend on HTTP exceptions.** Commands should work with business results or business exceptions, while the HTTP client classifies protocol errors.

**Assuming exit codes always exit a REPL session.** Exit codes primarily serve non-interactive execution. In a REPL, the shell continues accepting commands per its configuration.

## 14. Implementation checklist

- [ ] Choose `RestClient` for synchronous commands or `WebClient` for reactive flows.
- [ ] Use Spring Boot's configured `RestClient.Builder`.
- [ ] Configure base URLs per environment; never hardcode deployment endpoints.
- [ ] Configure finite connect and read timeouts.
- [ ] Understand the boundary between connect timeout, read timeout, and overall deadline.
- [ ] Pass path variables through `uri(...)` so URI builder handles encoding.
- [ ] Classify 4xx, 5xx, timeouts, and I/O failures.
- [ ] Translate HTTP exceptions into business exceptions.
- [ ] Map exceptions to clear messages and stable exit codes.
- [ ] Keep sensitive response bodies and credentials out of outputs and logs.
- [ ] Retry only transient errors with bounded attempts and total duration.
- [ ] Test status mapping, real timeouts, and non-interactive commands.
- [ ] Verify dependencies and APIs match your Spring Boot and Spring Shell versions.

## 15. Official references

- [Spring Boot 3.2 — Calling REST Services](https://docs.spring.io/spring-boot/docs/3.2.x/reference/htmlsingle/#io.rest-client): choosing `RestClient` for synchronous APIs, injecting `RestClient.Builder`, and configuring clients.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): building requests, converting responses, `onStatus`, and error handling.
- [Spring Framework 6.1 — SimpleClientHttpRequestFactory API](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html): `setConnectTimeout` and `setReadTimeout`.
- [Spring Framework 6.1 — ResourceAccessException API](https://docs.spring.io/spring-framework/docs/6.1.18/javadoc-api/org/springframework/web/client/ResourceAccessException.html): exception representing I/O errors.
- [Spring Framework 6.1 — RestClient.ResponseSpec API](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html): `body`, `toEntity`, and default response error handling.
- [Spring Shell 3.3.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/index.html): exception handling and exit codes in non-interactive mode.
- [Spring Shell 3.3.0 — CommandHandlingResult API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandHandlingResult.html): returning messages and exit codes from resolvers.

A well-designed CLI command finishes requests within a predictable timeframe, distinguishes remote failure modes, and provides actionable next steps. Keep HTTP timeouts in client configuration, translate protocol failures into business exceptions, and map errors at the Spring Shell boundary so both interactive terminal users and scripts receive consistent results.
