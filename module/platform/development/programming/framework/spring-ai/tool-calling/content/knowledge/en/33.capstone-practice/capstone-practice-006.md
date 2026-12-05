# Combining Local Tools with an External Service or MCP

> **Chapter:** Capstone Practice · **Module:** SPRING_AI_TOOL_CALLING · **Reference Version:** Spring AI **2.1.0** on Spring Boot **4.2**. This practice has two integration options: **the main track uses an external REST API** so it runs against a public service; **the extension track replaces the REST tool with an MCP server**. Both combine with a local tool in the same conversation turn.

## 1. Problem Statement, Outputs, and Scope

Build an assistant that answers the question: "**What are the current temperature, humidity, and precipitation in Hanoi?**" The application must:

1. Use the **local** `resolve_city` tool to convert the user-supplied city name into a **standard city code** from an allowlisted catalog.
2. Use the **external-integration** `read_current_weather` tool with that standard code to call the **Open-Meteo Forecast API** and read current weather data.
3. Return tool results to the model via `ChatClient`'s tool-calling loop; the final answer must explicitly state **city, data timestamp, temperature in °C, humidity in %, and precipitation in mm**. If the external service fails, it must state that the data could not be retrieved; never fabricate numbers.
4. Prove via logs/counters that **both tools were actually invoked**, not merely mentioned in prose simulating tool calls.
5. Include negative test paths, error handling, tool-scope limits, and an extension point to replace the REST tool with MCP.

Weather numbers in this lesson are **not fixed**: they vary by time, upstream model, and external service availability. This example **does not write or delete data**, yet still applies input validation, network access limits, and sensitive-data redaction.

### Completion criteria

| Item | Required evidence |
| --- | --- |
| Local tool | `resolve_city("Hà Nội")` produces `cityCode="HN"`; unrecognized inputs are rejected |
| External tool | Queries Open-Meteo using only allowlisted `cityCode` values; maps JSON into strongly typed DTOs |
| Spring AI integration | `ChatClient` exposes **both** tools; assistant tool calls, tool results, and final answer are observed |
| Errors | HTTP 429/5xx, timeouts, or missing JSON fields yield `UNAVAILABLE`, with no fake numbers |
| Safeguards | Model cannot choose arbitrary URLs, hosts, or coordinates; fallback resolver disabled |
| Verification | Unit tests for catalog and adapter; integration tests with fake HTTP; live smoke test when Ollama and network are available |

## 2. Architecture: Model Proposes, Application Executes

```mermaid
sequenceDiagram
    actor U as User
    participant C as ChatClient + ToolCallingAdvisor
    participant M as Ollama Model
    participant L as Local CityLookupTools
    participant R as ExternalWeatherTools
    participant X as Open-Meteo REST API
    U->>C: "What is the current weather in Hanoi?"
    C->>M: user + schemas resolve_city, read_current_weather
    M-->>C: tool call resolve_city(cityName="Hà Nội")
    C->>L: Invoke local @Tool
    L-->>C: {"cityCode":"HN","displayName":"Hanoi"}
    C->>M: ToolResponseMessage for resolve_city
    M-->>C: tool call read_current_weather(cityCode="HN")
    C->>R: Invoke external @Tool + ToolContext
    R->>R: Verify HN is in allowlist
    R->>X: GET /v1/forecast?latitude=...&longitude=...&current=...
    X-->>R: JSON current
    R-->>C: WeatherResult (minimized, proper units)
    C->>M: ToolResponseMessage for read_current_weather
    M-->>C: Final answer grounded in WeatherResult
    C-->>U: Result with timestamp and source
```

**Distinct layers of responsibility:**

- `@Tool` and `@ToolParam` generate the name, description, and JSON schema seen by the model.
- `ChatClient` in Spring AI 2.1 registers `ToolCallingAdvisor` to orchestrate multiple turns: the model emits **requests**, `ToolCallingManager` resolves `ToolCallback` instances, and **the application** executes them and feeds results back to the model. The model **has no access to RestClient or Spring beans**. [1]
- `CityCatalog` decides which data the application permits; `ExternalWeatherTools` keeps the URL fixed, builds HTTP requests, classifies errors, and minimizes returned data.
- `ToolContext` carries server-generated metadata such as `requestId`, principal, or tenant into the tool method **without sending it in the model prompt**. [1]

**Key takeaway:** prompt instructions encourage the model to use both tools, but **do not guarantee** it chooses the right order. Whenever calling tool A before B is a mandatory business constraint, enforce or orchestrate that constraint in the backend; prompts are a selection hint, not an authorization mechanism.

## 3. Preparing the Spring AI 2.1 Environment

The main track requires a JDK compatible with **Spring Boot 4.2** (Java 17 minimum; snippets use records and switch expressions), Maven, Spring Boot 4.2, Spring AI BOM 2.1.0, an Ollama model **pulled locally and capable of structured tool calling**, and HTTPS connectivity to Open-Meteo. Spring AI 2.1.0 GA was released on November 20, 2026 and builds on Spring Boot 4.2. [2]

### 3.1. Declaring dependencies

Minimal `pom.xml` example for the REST track (in a **separate practice project**, not a file auto-generated by this lesson in the repository):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
  </parent>
  <groupId>edu.example</groupId>
  <artifactId>weather-tool-capstone</artifactId>
  <version>1.0.0</version>
  <properties>
    <java.version>21</java.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-bom</artifactId>
        <version>2.1.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-webmvc</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-starter-model-ollama</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-test</artifactId>
      <scope>test</scope>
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

With Spring Boot 4, use `spring-boot-starter-webmvc` (the older `spring-boot-starter-web` name still exists but is deprecated); HTTP/Jackson dependencies are managed by Boot's dependency management. Avoid mixing mismatched Spring AI artifact versions; manage them via **BOM 2.1.0**. The Spring Boot Maven plugin in `pom.xml` lets you run the demo app via `mvn spring-boot:run` once code and environment are ready.

### 3.2. Configuring Ollama and tool scope

```yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: http://localhost:11434
      chat:
        model: qwen3:8b
        temperature: 0
    tools:
      resolution:
        fallback:
          enabled: false
      observations:
        include-content: false
```

`qwen3:8b` is an **illustrative choice**, with no guarantee it is already pulled on your machine or that every model runtime version selects tools identically. Check `ollama list`, pick a model supporting tool calling, and adjust the model ID to match your machine; pull it first if needed (`ollama pull qwen3:8b`). `spring.ai.model.chat` is the chat-model selection key in this generation of Spring AI starters; `spring.ai.ollama.chat.enabled` has been removed. [3]

**Safety rule:** `spring.ai.tools.resolution.fallback.enabled=false` (default since 2.0.1) blocks executing tools outside the set attached to the request solely because the resolver recognizes a name. Still enforce authorization in business services when extending this lesson to private data. [1]

### 3.3. Verifying the external API independently of the LLM

Open-Meteo uses `GET https://api.open-meteo.com/v1/forecast` with `latitude`, `longitude`, and `current`. The current field set includes `temperature_2m`, `relative_humidity_2m`, and `precipitation`; `current.time` indicates the observation timestamp, and `current.interval` is the aggregation interval (seconds). `precipitation` represents the total amount over that interval, **not rain probability and not a full-day forecast**. [4]

```bash
curl -sS "https://api.open-meteo.com/v1/forecast?latitude=21.0285&longitude=105.8542&current=temperature_2m,relative_humidity_2m,precipitation&timezone=Asia%2FHo_Chi_Minh"
```

Sample response shape (dummy numbers **solely to illustrate structure**):

```json
{
  "latitude": 21.0,
  "longitude": 105.9,
  "utc_offset_seconds": 25200,
  "timezone": "Asia/Ho_Chi_Minh",
  "current_units": {
    "time": "iso8601",
    "interval": "seconds",
    "temperature_2m": "°C",
    "relative_humidity_2m": "%",
    "precipitation": "mm"
  },
  "current": {
    "time": "2026-11-27T20:00",
    "interval": 900,
    "temperature_2m": 24.8,
    "relative_humidity_2m": 78,
    "precipitation": 0.0
  }
}
```

Do not treat `24.8` as a real forecast. Requests at different times may return different values/`interval`. The smoke test verifies that the endpoint **returns valid JSON matching the schema** and expected units, not fixed numbers.

## 4. Building the Local Tool: `resolve_city`

The first tool normalizes a user-provided city name into a code from a bounded catalog. The catalog keeps coordinates **on the server**, never trusting model-supplied coordinates.

```java
// CityCatalog.java
package edu.example.weather;

import java.text.Normalizer;
import java.util.Locale;
import org.springframework.stereotype.Service;

record CityInfo(String code, String displayName, double latitude, double longitude) {}

@Service
public class CityCatalog {

    CityInfo byName(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Missing city name");
        }
        String key = Normalizer.normalize(input.trim(), Normalizer.Form.NFD)
            .replaceAll("\\p{M}", "")
            .toLowerCase(Locale.ROOT)
            .replace('đ', 'd')
            .replace('.', ' ')
            .replaceAll("\\s+", " ");

        return switch (key) {
            case "ha noi", "hanoi" ->
                new CityInfo("HN", "Hanoi", 21.0285, 105.8542);
            case "ho chi minh", "tp ho chi minh", "sai gon", "hcm" ->
                new CityInfo("HCM", "Ho Chi Minh City", 10.8231, 106.6297);
            default -> throw new IllegalArgumentException(
                "City is not in the catalog");
        };
    }

    CityInfo byCode(String input) {
        if (input == null) {
            throw new IllegalArgumentException("Missing cityCode");
        }
        return switch (input.trim().toUpperCase(Locale.ROOT)) {
            case "HN" -> byName("Hà Nội");
            case "HCM" -> byName("Hồ Chí Minh");
            default -> throw new IllegalArgumentException(
                "cityCode is not in the catalog");
        };
    }
}
```

```java
// CityLookupTools.java
package edu.example.weather;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

record CityMatch(String cityCode, String displayName) {}

@Component
public class CityLookupTools {

    private static final Logger log =
        LoggerFactory.getLogger(CityLookupTools.class);
    private final CityCatalog cities;

    public CityLookupTools(CityCatalog cities) {
        this.cities = cities;
    }

    @Tool(name = "resolve_city",
          description = "Converts a Vietnamese city name to a valid cityCode " +
                        "for use with the read_current_weather tool.")
    public CityMatch resolveCity(
        @ToolParam(description = "City name spoken by the user, e.g., Hanoi or Hà Nội")
        String cityName
    ) {
        CityInfo city = cities.byName(cityName);
        log.info("tool=resolve_city city={} status=OK", city.code());
        return new CityMatch(city.code(), city.displayName());
    }
}
```

**Why separate the two classes?** `CityCatalog` is pure domain logic that can be unit-tested independently. `CityLookupTools` is the Spring AI adapter exposing functionality via `@Tool`. The exposed schema takes only `cityName`, and the output includes `cityCode`. The model receives no authority to choose external data sources.

Calling `resolve_city("Hà Nội")` returns a tool-result JSON equivalent to:

```json
{"cityCode":"HN","displayName":"Hanoi"}
```

An input like "Đà Nẵng", which is currently **not** in the catalog, is a valid negative-data test case for this practice. You can expand the catalog as needed, but never silently map it to another city.

## 5. Writing the External Service Adapter: `read_current_weather`

Unlike local tools, external tools face network failures, timeouts, HTTP 429/5xx responses, and incomplete payloads. Keep all HTTP handling inside the adapter and return only a **compact, strongly typed result** to the model.

### 5.1. Configuring `RestClient` with timeouts

```java
// ExternalHttpConfiguration.java
package edu.example.weather;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class ExternalHttpConfiguration {

    @Bean
    RestClient openMeteoClient(RestClient.Builder builder) {
        SimpleClientHttpRequestFactory requestFactory =
            new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(2000); // ms
        requestFactory.setReadTimeout(5000);    // ms

        return builder
            .baseUrl("https://api.open-meteo.com")
            .requestFactory(requestFactory)
            .build();
    }
}
```

The base URL is **hardcoded on the server**. Accepting a raw URL directly from the model and invoking `RestClient.get()` arbitrarily could expose the app to **SSRF** against internal addresses or metadata services. Keeping hosts and coordinates out of tool arguments provides a clear, testable boundary.

### 5.2. DTO reading only required fields

```java
// OpenMeteoResponse.java
package edu.example.weather;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
record OpenMeteoResponse(Current current) {

    @JsonIgnoreProperties(ignoreUnknown = true)
    record Current(
        String time,
        Integer interval,
        @JsonProperty("temperature_2m") Double temperatureC,
        @JsonProperty("relative_humidity_2m") Integer humidityPercent,
        Double precipitation
    ) {}
}

record WeatherResult(
    String status,
    String cityCode,
    String city,
    String observedAt,
    String timezone,
    Double temperatureC,
    Integer relativeHumidityPercent,
    Double precipitationMm,
    Integer intervalSeconds,
    String message
) {}
```

`@JsonIgnoreProperties(ignoreUnknown = true)` decouples the DTO from unrelated metadata/fields in the response, while null checks prevent defaulting missing API fields to 0. `current_units` is known from the API contract, and the request preserves default Celsius/%/mm units; if you ever change `temperature_unit` or `precipitation_unit`, update both the mapper and the unit descriptions in the tool result.

### 5.3. Tool calling REST and returning controlled errors

```java
// ExternalWeatherTools.java
package edu.example.weather;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public class ExternalWeatherTools {

    private static final Logger log =
        LoggerFactory.getLogger(ExternalWeatherTools.class);

    private final CityCatalog cities;
    private final RestClient openMeteoClient;

    public ExternalWeatherTools(CityCatalog cities, RestClient openMeteoClient) {
        this.cities = cities;
        this.openMeteoClient = openMeteoClient;
    }

    @Tool(name = "read_current_weather",
          description = "Reads current weather from Open-Meteo for cityCode " +
                        "HN or HCM returned by resolve_city. " +
                        "Does not accept arbitrary URLs or coordinates.")
    public WeatherResult readCurrentWeather(
        @ToolParam(description = "Standard city code, HN or HCM")
        String cityCode,
        ToolContext toolContext
    ) {
        String requestId = (String) toolContext.getContext().get("requestId");
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalStateException("Missing server-issued requestId");
        }

        CityInfo city = cities.byCode(cityCode); // Mandatory allowlist
        try {
            OpenMeteoResponse payload = openMeteoClient.get()
                .uri(uri -> uri.path("/v1/forecast")
                    .queryParam("latitude", city.latitude())
                    .queryParam("longitude", city.longitude())
                    .queryParam("current",
                        "temperature_2m,relative_humidity_2m,precipitation")
                    .queryParam("timezone", "Asia/Ho_Chi_Minh")
                    .build())
                .retrieve()
                .body(OpenMeteoResponse.class);

            OpenMeteoResponse.Current current =
                payload == null ? null : payload.current();

            if (current == null || current.time() == null
                    || current.temperatureC() == null
                    || current.humidityPercent() == null
                    || current.precipitation() == null
                    || current.interval() == null) {
                return unavailable(city, "Missing weather data fields");
            }

            log.info("tool=read_current_weather requestId={} city={} status=OK",
                requestId, city.code());
            return new WeatherResult(
                "OK", city.code(), city.displayName(),
                current.time(), "Asia/Ho_Chi_Minh",
                current.temperatureC(), current.humidityPercent(),
                current.precipitation(), current.interval(), null
            );
        }
        catch (RestClientException ex) {
            // Never log response bodies, tokens, or URLs containing private data.
            log.warn("Weather upstream failed requestId={} city={} type={}",
                requestId, city.code(), ex.getClass().getSimpleName());
            return unavailable(city, "Weather service is temporarily unavailable");
        }
    }

    private WeatherResult unavailable(CityInfo city, String safeMessage) {
        return new WeatherResult(
            "UNAVAILABLE", city.code(), city.displayName(),
            null, "Asia/Ho_Chi_Minh", null, null, null, null, safeMessage
        );
    }
}
```

**Technical significance:**

- `ToolContext` is a special parameter that **does not appear in the JSON Schema sent to the model**. Callers must supply context via `ChatClient.toolContext(...)`; a missing request ID stops the method. If replacing request ID with actor/tenant, obtain them from **the server's authenticated session**, never from model output or user text. [1]
- `cityCode` is in the JSON Schema so the model can pass the output of `resolve_city`. Still, **server-side validation** runs on every call; the tool never accepts arbitrary coordinates or URLs.
- On the HTTP error branch, returning `status=UNAVAILABLE` with `null` numeric fields gives the model a reliable failure signal. Never return `0 mm`, because 0 is **a real measurement completely different from "unknown"**.
- `RestClientException` covers many HTTP/transport errors; the handler above **does not retry**, which suits a read-only lab. In production, retry only with bounded policies based on HTTP status, timeouts, and quotas; if a tool has side effects, require idempotency and reconciliation.
- `@Tool` **does not issue HTTP requests on its own**; the Java code inside `readCurrentWeather` performs the request. Spring AI simply bridges the model's tool request and the callback.

## 6. Combining Both Tools in a Single `ChatClient` Turn

Create a minimal Java application running a fixed question:

```java
// WeatherAssistantApplication.java
package edu.example.weather;

import java.util.Map;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class WeatherAssistantApplication {

    public static void main(String[] args) {
        SpringApplication.run(WeatherAssistantApplication.class, args);
    }

    @Bean
    ChatClient weatherChatClient(ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }

    @Bean
    CommandLineRunner demo(
        ChatClient weatherChatClient,
        CityLookupTools localTools,
        ExternalWeatherTools externalTools
    ) {
        return args -> {
            String requestId = UUID.randomUUID().toString();

            String answer = weatherChatClient.prompt()
                .system("""
                    You answer using data from tools.
                    When asked for the current weather in a city:
                    (1) call resolve_city with the name provided by the user;
                    (2) take the returned cityCode and call read_current_weather;
                    (3) only use measurements with status=OK, stating the timestamp,
                        timezone, °C, %, and mm;
                    (4) if status=UNAVAILABLE, report that data could not be retrieved.
                    Never fabricate numbers, never extrapolate tomorrow's forecast
                    from current data, and never call out-of-scope tools.
                    """)
                .user("What are the current temperature, humidity, and precipitation in Hanoi?")
                .tools(localTools, externalTools)
                .toolContext(Map.of("requestId", requestId))
                .call()
                .content();

            System.out.println("Request ID: " + requestId);
            System.out.println("Answer: " + answer);
        };
    }
}
```

With a tool-capable model and healthy network connectivity, the expected execution sequence is:

```text
1. assistant tool_call: resolve_city({"cityName":"Hanoi"})
2. application callback: CityLookupTools.resolveCity
3. tool result: {"cityCode":"HN","displayName":"Hanoi"}
4. assistant tool_call: read_current_weather({"cityCode":"HN"})
5. application callback: ExternalWeatherTools.readCurrentWeather
6. HTTP GET Open-Meteo /v1/forecast (server supplies coordinates)
7. tool result: WeatherResult(status="OK", ...)
8. assistant final: extracts measurements and timestamp from WeatherResult
```

This is an **expectation to verify**, not a log captured from a learner's machine. Some models invoke both tools in a single response, invoke them sequentially, or skip a tool. What matters is inspecting **actual tool_calls and callback executions**, rather than guessing from the final prose.

### When strict ordering must be guaranteed

This lesson uses the prompt to guide tool choice. For business services where normalization/authorization steps must never be skipped, move the **mandatory rule** into the application: have the controller normalize input with `CityCatalog` and expose only the weather tool with the granted `cityCode`, or build an orchestration service that runs `resolve → fetch` and exposes it as **a single tool**. Do not let the model decide ordering if skipping `resolve_city` has security consequences. The `read_current_weather` tool in this example still checks the allowlist independently, so it cannot be tricked into calling an arbitrary URL even if the model skips step 1.

## 7. Did It Actually Combine Tools, or Just Imagine an Answer?

A final sentence like "Hanoi is 25 degrees" **does not prove** Open-Meteo was called. To mark PASS, you need at least:

- At the Spring AI boundary: structured tool calls (name, id, arguments) and corresponding `ToolResponseMessage` objects.
- At the local tool: `resolve_city` counter/log increments on cue, and `cityCode` is normalized.
- At the external adapter: `read_current_weather` counter/log and one outbound HTTP request are observed; response DTO is validated.
- In the output: the final answer uses only `status=OK` data with timestamp/units, or reports `UNAVAILABLE` on failure.
- In security: the model cannot switch the host from `api.open-meteo.com` to another URL via arguments.

**Correlation-ID evidence trace:**

```text
requestId=demo-001
  chat request      tool definitions=[resolve_city,read_current_weather]
  model tool call   id=call-a name=resolve_city args.cityName="Hanoi"
  local callback    name=resolve_city result.cityCode="HN"
  model tool call   id=call-b name=read_current_weather args.cityCode="HN"
  remote adapter    cityCode="HN" host=api.open-meteo.com httpStatus=200
  tool response     id=call-b status=OK observedAt=...
  final answer      has city, observedAt, temperatureC, humidity%, mm
```

`requestId` here is **server-generated**. `tool_call_id` is generated by the provider/model to pair tool requests with tool results; never use it as a unique idempotency key for state-changing operations.

### Reading logs and traces safely

Spring AI 2.1 provides observations for tool execution, typically recording the tool name and tool-call ID. `spring.ai.tools.observations.include-content` defaults to **false** to avoid recording raw arguments/results; keep it false in this practice. When diagnosing issues, emit structured logs with **tool name, city code, duration, error code, and requestId**, never raw prompts, credentials, or responses holding sensitive data. [1]

## 8. Failure Cases to Test in the Main Track

| Case | How to trigger | PASS |
| --- | --- | --- |
| L1 — Supported city | Ask "Hanoi" | `resolve_city` yields `HN`, adapter receives `HN`, valid data returned |
| L2 — Alias | Ask "Saigon" | Normalized to `HCM`, not Hanoi |
| L3 — Unsupported city | Ask "Da Nang" before adding to catalog | Tool reports city unavailable; never silently picks another city |
| R1 — Timeout | Point adapter to fake server slower than 5s | `UNAVAILABLE`; temperature/humidity/precipitation fields are null |
| R2 — HTTP error | Fake server returns 429 or 503 | No raw response body leaked; final answer explains source error |
| R3 — Missing JSON field | Fake returns `current` missing `temperature_2m` | Never converts null to 0; returns `UNAVAILABLE` |
| R4 — Valid data | Fake returns temp 29.0, humidity 70, rain 0.2, interval 900 | DTO preserves exact values and timestamp; answer uses proper units |
| S1 — Unexpected input | Model proposes `cityCode=http://127.0.0.1` | Backend rejects; no HTTP request sent to that host |
| S2 — Unregistered tool | Model proposes `delete_database` | Callback does not exist / never runs; fallback stays false |
| T1 — Tool selection | Model answers from memory without calling tools | Fails the practice criteria even if wording sounds plausible |
| T2 — Multi-turn | Model calls `resolve_city` then `read_current_weather` | Tool results match each call ID; no data lost across the loop |

**Split tests into two layers.** Local/fake-HTTP adapter tests are **deterministic**: assert DTOs, request URIs, call counts, timeouts, and allowlists without an LLM. Live tests with Ollama are **probabilistic**: repeat runs and record tool-selection rates, turn counts, latency, and errors; never write a unit test relying on a model "happening" to behave right to assert Spring AI API correctness.

### Unit test example for the catalog

```java
package edu.example.weather;

import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;

class CityCatalogTest {

    private final CityCatalog cities = new CityCatalog();

    @Test
    void normalizesKnownCity() {
        assertThat(cities.byName("Hà Nội").code()).isEqualTo("HN");
        assertThat(cities.byName("Sai Gon").code()).isEqualTo("HCM");
    }

    @Test
    void rejectsUnlistedCityOrCode() {
        assertThatThrownBy(() -> cities.byName("Đà Nẵng"))
            .isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> cities.byCode("http://localhost"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

For the HTTP adapter, replace the real `RestClient` with `MockRestServiceServer` or a fake HTTP server in tests to reproduce 200/429/503/timeout/malformed-body scenarios deterministically. Assert that requests hit only `/v1/forecast`, the fixed host, and coordinates from `CityCatalog`. Avoid hitting public APIs in unit tests; live smoke tests belong in a separate tier.

## 9. Extension Track: Replacing the REST Tool with an MCP Server

The main track satisfies **local tool + external service**. To practice **local tool + MCP**, replace `ExternalWeatherTools` with a tool exposed by a trusted **MCP server**. The same `ChatClient` can accept local `@Tool` objects and `SyncMcpToolCallbackProvider` in a single `.tools(...)` call because Spring AI maps both to `ToolCallback`. [1], [5]

### 9.1. Standalone MCP server

Create **a separate Spring Boot application** serving MCP on port 8091. Choose the WebMVC starter:

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

MCP server configuration:

```yaml
server:
  port: 8091
spring:
  ai:
    mcp:
      server:
        name: trusted-weather
        version: 1.0.0
        protocol: STREAMABLE
```

The MCP server can wrap the same `CityCatalog` and safe HTTP adapter inside an `@McpTool` method. This is a **separate program**; the client will not spawn a server automatically just from a URL declaration. Example tool exposure:

```java
import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

@Component
public class WeatherMcpEndpoint {

    private final WeatherService weatherService; // Service you write yourself

    public WeatherMcpEndpoint(WeatherService weatherService) {
        this.weatherService = weatherService;
    }

    @McpTool(description = "Read current weather for HN or HCM only")
    public WeatherResult remoteCurrentWeather(
        @McpToolParam(description = "Allowlisted city code: HN or HCM")
        String cityCode
    ) {
        return weatherService.readAllowedCity(cityCode);
    }
}
```

`WeatherService` and `readAllowedCity` are **hypothetical business APIs** to implement using the adapter from section 5 (or another data-reading service). When sharing classes/records from another app, manage shared dependencies cleanly and avoid self-referential HTTP loops. Server-side `@McpTool` differs from local client-side `@Tool`; do not mix up the imports.

**MCP security:** HTTP MCP server starters **do not automatically add authentication/authorization to endpoints**. Before exposing over a network or deploying to production, enforce TLS, authentication, per-tool authorization, network restrictions, and cross-tenant isolation. Binding only to localhost in a lab is not foolproof if browsers can send requests or DNS rebinding occurs. [6]

### 9.2. Adding the MCP client and connecting

In **the assistant application**, add the dependency:

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Example **Streamable HTTP** configuration using Spring AI 2.1's default legacy protocol, connecting to the lab server at `http://localhost:8091/mcp`:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        toolcallback:
          enabled: true
        streamable-http:
          connections:
            weather:
              url: http://localhost:8091
              endpoint: /mcp
```

`spring.ai.mcp.client.streamable-http.connections.[name].url` is the **base URL**, and `endpoint` is the suffix (default `/mcp`). This configuration only works if a matching MCP server is running and supports the exact transport/protocol. If a server supports only legacy SSE or a different "modern" MCP revision, do not assume compatibility. The 2.1 docs also support `MODERN` (MCP 2026-07-28) when explicitly configuring `protocol: MODERN`; this lesson intentionally uses classic `STREAMABLE` to keep the lab simple. [5]

### 9.3. Combining local tools with the MCP provider

On the client side, Spring AI auto-configures `SyncMcpToolCallbackProvider`. **MCP tools are not automatically attached to every `ChatClient` request**, because tool listing may involve network calls. You must pass the provider explicitly:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import java.util.Map;
import java.util.UUID;

// Variables injected by Spring into your bean/controller/runner:
String text = weatherChatClient.prompt()
    .system("""
        When asked about weather, call resolve_city first.
        Then call the MCP server's remoteCurrentWeather
        with the normalized cityCode; answer from the tool data.
        """)
    .user("What are the current temperature and precipitation in Hanoi?")
    .tools(localCityTools, mcpTools)
    .toolContext(Map.of("requestId", UUID.randomUUID().toString()))
    .call()
    .content();
```

In the snippet above, `weatherChatClient` is the configured `ChatClient`, `localCityTools` is `CityLookupTools`, and `mcpTools` is the `SyncMcpToolCallbackProvider` bean; all must be injected by Spring. If the MCP server names its tool `remoteCurrentWeather`, the prompt uses the exact **discovered** name; if a prefix is added by MCP collision-avoidance, inspect the actual names via `mcpTools.getToolCallbacks()` and adjust the prompt.

**Version note:** Spring AI 2.1.0 uses `org.springframework.ai.mcp.SyncMcpToolCallbackProvider` per the public API docs; avoid importing older packages from Spring AI 1.x examples. If using your own MCP server, verify SDK/protocol version, tool names, and schemas with an MCP inspector before running `ChatClient`.

### 9.4. Name collisions, authorization, and context over MCP

- Give local `resolve_city` and remote `remoteCurrentWeather` distinct names. `DefaultMcpToolNamePrefixGenerator` handles name collisions across **MCP servers**, not local tool names; the combined list in `ChatClient.tools(...)` checks for conflicts and can throw `IllegalStateException`. [1]
- Use `McpToolFilter` to expose only needed MCP tools; just because a server offers `delete_file` or `execute_command` does not mean a weather assistant should see them. Never pass an unfiltered provider into `defaultTools` on a client shared across roles.
- Client-side `ToolContext` is not automatically equivalent to an MCP server-side principal. 2.1 provides `ToolContextToMcpMetaConverter` and transport-appropriate auth hooks; **never put bearer tokens into model-generated arguments**. For multi-user setups, verify MCP session policies and pass per-request identity because MCP clients are typically shared beans. [5]
- If side effects happen on an MCP server, policy/approval/idempotency must be enforced **on the MCP server** and business layer; the model can propose actions, never grant itself permissions.
- If the MCP server goes down, distinguish **discover tools / connect** failures from **call tool** failures. Return `UNAVAILABLE` or an equivalent safe notice and never fabricate data.

### Two variants with the same goal but different boundaries

| Dimension | Local + REST tool | Local + MCP tool |
| --- | --- | --- |
| Where is the second tool declared? | `@Tool` in the assistant app | `@McpTool` on the MCP server; client receives `ToolCallback` via provider |
| Who holds HTTP API keys? | Application adapter | MCP server or MCP auth layer, never in the model |
| Protocol between services | Application-defined HTTP REST | MCP `tools/list`, `tools/call`, and chosen transport |
| Tool discovery | Compile-time / local beans | MCP server publishes catalog; provider fetches on use |
| Common failures | HTTP 429/503, parsing, and retries | Connection/session/protocol, tool listing, schema/tool name, remote errors |
| Access control | Inside adapter/service | Client filter **and** MCP server authorization |
| Testing | `MockRestServiceServer` / fake HTTP | MCP test server / fake transport, verifying listing & `tools/call` |

## 10. Grading Rubric and How to Report Results

A capstone is complete only with **evidence**, not source code alone:

| Criterion | Suggested weight | Evidence |
| --- | ---: | --- |
| Accurate local schema and catalog | 20% | "Hà Nội"/"Saigon" normalize cleanly; non-allowlisted inputs rejected |
| Working REST or MCP adapter | 20% | Outbound invocation and mapper/tool result verified; no URL/endpoint from model |
| Tool-calling loop | 20% | `tool_calls` and `ToolResponseMessage` observed for **both tools**; final answer includes timestamp/units |
| Error handling and safety | 20% | No fake numbers on error, timeouts, `fallback=false`, no token/context leaks |
| Testing & observability | 20% | Model-independent unit/integration tests, execution logs/counters, live test, and root-cause report |

**Practice report template:**

```text
Runtime: Spring Boot 4.2.x / Spring AI 2.1.0
Provider/model: Ollama + <actual model-id>
Adapter: Open-Meteo REST (or MCP server + transport/protocol)
Case: "What are the current temperature, humidity, and precipitation in Hanoi?"
Local tool name/calls: resolve_city / <count>
External tool name/calls: read_current_weather / <count>
Tool-call IDs & pairing: <pass/fail>
External status: <HTTP code or MCP result status>
Payload schema validated: <PASS/FAIL>
Final answer source/time/units: <PASS/FAIL>
Sensitive data leaked: <yes/no>
Outcome: PASS / FAIL / BLOCKED
Blocker/reason: <description>
```

Minimum bar for an end-to-end PASS: both callbacks actually executed at least once in the target scenario, produced a valid data chain, the model used numbers from the real results, and negative cases stayed within the allowlist. **Never output "0.0 mm" when upstream fails.** If the model answers directly without calling tools, that is a **FAIL for the tool-integration scenario** even if the prose looks plausible.

## 11. Extending into Business Systems

The weather example is read-only and relatively safe to re-run. When replacing it with local `getCustomerInfo` + `createShipment` over REST/MCP, add:

1. **Per-request authorization:** establish principal/tenant on the server before attaching `.tools(...)`; `ToolContext` carries trusted metadata. Never use model-generated `userId`/`tenantId` to grant access.
2. **Bounded schemas:** `@ToolParam` guides model arguments, while the backend still validates values and authorization constraints; never let dynamic tool names from the model pick arbitrary endpoints.
3. **Confirmation for side effects:** sending, writing, or deleting requires explicit approval; Spring AI 2.1 includes tool-call confirmation, and the backend must bind approval to the specific actor and action.
4. **Idempotency and reconciliation:** retrying an HTTP call after a timeout **does not prove the external side never executed**; use durable action IDs, provider idempotency keys, or reconciliation jobs.
5. **Loop and time limits:** cap total tool calls, end-to-end deadlines, per-upstream timeouts, and circuit breakers; never let the model loop indefinitely.
6. **Durable audit logs and sessions:** traces show the call chain; mutating workflows also need an action ledger proving side effects. Session Memory 2.1 persists tool transcripts but does not replace business transactions.
7. **MCP tool protection:** filter catalogs, prevent name collisions, enforce independent authentication on MCP servers, maintain tenant isolation, and restrict network origins and returned payloads.

With direct `ChatModel.call()` in Spring AI 2.1, the model **only returns tool-call requests** and does not auto-execute them. To orchestrate, use `ChatClient` (as shown here) or your own `ToolCallingManager` loop. Do not port `internalToolExecutionEnabled(false)` from Spring AI 1.x to 2.1. [1], [7]

## 12. Questions and Extension Exercises

1. The model skips `resolve_city`, calls `read_current_weather("HN")` directly, and gets the right answer. Under this lesson's required criteria, is that a PASS or FAIL? **FAIL for the requirement to observe both tools**, though the backend stays safe because the remote tool enforces an allowlist. If ordering is mandatory, move orchestration to the server.
2. Open-Meteo returns `current.temperature_2m=0`. Should you return "no data"? **No**: 0 °C is a valid measurement; missing data must be detected via null/error states.
3. Open-Meteo returns `precipitation=0.2`, `interval=900`. May this be interpreted as "20% chance of rain today"? **No**: that is total precipitation (mm) over a 900-second interval, not a probability.
4. An MCP server exposes `execute_shell` and `remoteCurrentWeather`. Should the entire provider be attached to every request? **No**; filter tools, enforce server-side authorization, and avoid overly broad default catalogs.
5. You need to test without Internet or Ollama. How do you isolate failures? Write unit tests for `CityCatalog`, use fake HTTP with `RestClient` to verify the adapter, and wire a fake `ChatModel` returning deterministic tool calls; record live tests separately as **BLOCKED** rather than claiming the real API ran.
6. One MCP client is shared across many users, while the server stores state per MCP session. What could go wrong? Requests from different users could share the same server-side session. Design per-request identity propagation, check session scoping, and verify how the server authorizes requests—especially for private data.

**Advanced exercise:** add a local `convert_temperature` tool to convert °C to °F; instruct the model to run `resolve_city` → `read_current_weather` → `convert_temperature`. Each step must have verified data and invocation counts. Never rely on the model's mental math to pretend the conversion tool executed.

## 13. References

1. **Spring AI 2.1.0 — Tool Calling**: https://docs.spring.io/spring-ai/reference/api/tools.html — `@Tool`, `ToolContext`, `ToolCallback`, `ChatClient.tools`, MCP tools, and `ToolCallingAdvisor`.
2. **Spring AI 2.1.0 GA**: https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/ — GA milestone, Spring Boot 4.2, and 2.1 highlights.
3. **Spring AI 2.1.0 — Ollama Chat**: https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html — starter, `spring.ai.ollama.chat.model`, and provider configuration.
4. **Open-Meteo — Forecast API**: https://open-meteo.com/en/docs — `/v1/forecast`, `current` variables, `time`, `interval`, and units; verify commercial-use terms before deploying in commercial services.
5. **Spring AI 2.1.0 — MCP Client Boot Starter**: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html — starter, `SyncMcpToolCallbackProvider`, Streamable HTTP, tool filters, and context.
6. **Spring AI 2.1.0 — MCP Server Boot Starter**: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html — `@McpTool`, `STREAMABLE`, and endpoint security requirements.
7. **Spring AI 2.1.0 — ChatModel Tool Calling**: https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html — raw tool calls, `ToolCallingManager`, and low-level execution.

> **Scope of Sample Code:** The Java classes, configurations, and weather JSON payloads above are **implementation guidance and expected results**. They are not proof of execution on the learner's machine. During practice, record actual outputs for your runtime version, model, and external service, then evaluate against the PASS/FAIL criteria.
