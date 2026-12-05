# Configuring Content Logging by Component and Environment

A Spring AI application typically has many components writing logs simultaneously: business code, prompt assembly, ChatClient/ChatModel, VectorStore, tool callbacks, evaluators, model provider SDKs, HTTP clients, and tracing exporters. Each component carries a different sensitivity level. Enabling broad DEBUG across the entire application can expose prompts, retrieved context, tool arguments, or response bodies even when business code never intentionally logs that data.

Therefore, logging policies must be configured by both **component** and **environment**. Developers need to observe metadata across the entire pipeline, while permission to write raw content must be controlled separately by purpose, data classification, and access rights. Local development can use synthetic fixtures to inspect execution flows; CI needs stable logs for testing; staging needs sanitized data; production defaults to logging only metadata and sanitized error details.

This lesson belongs to the **SPRING_AI_EVALUATION_OBSERVABILITY** module. It focuses on designing Logback/Spring Boot configurations, logger categories, Spring AI observations, provider SDK and HTTP wire logging; separating policies across prompt, retrieval, model, tool, and evaluator components; managing effective configuration; testing configuration; and handling incidents when raw content inadvertently appears in logs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why logging policies must be segmented by component and environment.
2. Distinguish log levels from permission to capture prompt/response content.
3. Build a logging policy matrix covering prompt, retrieval, model, tool, evaluator, and error handling.
4. Configure logger categories using Spring Boot and Logback.
5. Use logback-spring.xml to apply configurations per Spring profile.
6. Control Spring AI observation content capture according to your exact library version.
7. Identify SDK debug logging and HTTP wire logging that may log request/response bodies.
8. Design local, test, staging, and production profiles with appropriate logging levels.
9. Manage configuration across YAML, environment variables, config servers, and deployment overrides.
10. Establish temporary diagnostics mechanisms with bounded duration, scope, and audit.
11. Test effective logging configuration and detect raw content in outputs.
12. Investigate a prompt/response leak incident and restore safe configuration.

## 2. Why Configure by Component and Environment?

An AI application does not have a single logger. Each layer has a different purpose, volume, and input data.

| Component | Data Typically Handled | Metadata to Observe | Content to Control |
| --- | --- | --- | --- |
| Request/API layer | User requests, headers | request ID, route, status, duration | request body, cookies, authorization |
| Prompt assembly | System/user messages, memory | template version, message count, token estimate | rendered prompt and conversation |
| Retrieval | Query, chunks, filters | corpus/index, top-k, result count, latency | query text, chunk content, document title |
| ChatModel/provider | Prompt, response, usage | provider/model, duration, tokens, finish reason | request/response body |
| Tool execution | Arguments, backend result | tool name, schema version, authorization, status | arguments and result payload |
| Evaluator | Question, answer, reference | rubric/judge version, metric, verdict | answer, context, free-form feedback |
| Error handling | Exception, provider response | error code, type, retry disposition | exception body, headers, raw provider message |
| Tracing/observations | Span attributes/events | operation, status, timing, trace IDs | prompt/completion attributes if enabled |

If you configure only by broad packages, the team may accidentally enable DEBUG for components handling sensitive data. If you configure only by environment, a high-risk component may still log unnecessary content.

Both dimensions must be combined:

- Environment establishes the baseline logging policy.
- Component determines which data may be logged within that baseline.
- Content capture policy is a separate decision, never inferred from log levels.

## 3. Distinguishing Log Level, Component Policy, and Content Capture

These three concepts do not replace each other.

| Mechanism | What Does It Control? | Example |
| --- | --- | --- |
| Log level | Verbosity of diagnostic events | INFO, WARN, DEBUG |
| Component logger | Component/package permitted to emit events | com.example.ai.retrieval |
| Content capture policy | Whether raw/redacted prompt/response may be persisted | DENIED, REDACT_ONLY, ALLOWED |

Setting a package logger to DEBUG only changes the log level emitted. It is not a mechanism granting permission to store prompts. Conversely, an evidence capture policy may allow storing an artifact for a specific purpose without enabling application-wide DEBUG.

### 3.1. Foundational Rules

- Operational logs contain only allowlisted metadata by default.
- Raw prompt/response logging must never be enabled merely by changing log levels.
- When content capture is needed, it must go through an evidence service with authorization, purpose, tenant scope, redaction, and retention.
- SDK/provider/HTTP client logs must be controlled separately.
- Production configuration must be inspectable after all property sources have resolved.

### 3.2. Do Not Create a Global DEBUG_CONTENT Flag

A variable like AI_DEBUG=true easily ends up controlling multiple things at once: raising log levels, enabling wiretaps, enabling prompt capture, and printing responses. Separate metadata diagnostics configuration from content capture. Content capture requires a policy service or equivalent control mechanism.

## 4. Logging Policy Matrix by Component

Start from this matrix and adjust based on the service's data and requirements.

| Component | Local | Automated test/CI | Staging | Production |
| --- | --- | --- | --- | --- |
| API/request | Bounded metadata DEBUG; synthetic fixtures | Metadata required for assertions | INFO metadata | INFO metadata |
| Prompt assembly | Version/count/token estimate; raw only with synthetic fixtures | No raw content except test fixtures | Metadata-only | Metadata-only |
| Retrieval | Result counts/rank summary; chunk text only in test fixtures | Deterministic metadata | Metadata-only | Metadata-only |
| ChatModel | Provider/model/usage/timing | Stub/fake provider metadata | Metadata-only | Metadata-only |
| Provider SDK | WARN/INFO; controlled debug | Stub or test logger | INFO/WARN | WARN/ERROR |
| HTTP client | No body wiretap by default | Mock server; fixture payloads | Body logging OFF | Body/header logging OFF |
| Tool | Name/schema/status; fixture arguments | Synthetic fixtures | Metadata-only | Metadata-only |
| Evaluator | Verdict/rubric; evidence refs | Fixture evidence | Metadata-only | Metadata-only |
| Trace/observations | Metadata-only; inspect exporter | In-memory test exporter | Metadata-only | Metadata-only |
| Error handling | Sanitized error details | Assert code/category | Sanitized details | Sanitized details |

This matrix does not mean local environments are always allowed to inspect real data. Local development should use synthetic data. If a developer needs to inspect a production case, use a separate audited evidence-access workflow; never copy raw content into local logs.

## 5. Configuring Spring Boot by Profile

Spring Boot supports externalized configuration and profile-specific configuration. You can place a common baseline in application.yml, then override with application-local.yml, application-test.yml, application-staging.yml, and application-prod.yml.

Metadata-only baseline example:

~~~yaml
spring:
  application:
    name: support-assistant

  ai:
    chat:
      observations:
        include-prompt: false
        include-completion: false

logging:
  level:
    root: INFO
    com.example.support: INFO
    com.example.ai.prompt: INFO
    com.example.ai.retrieval: INFO
    com.example.ai.model: INFO
    com.example.ai.tool: INFO
    com.example.ai.evaluation: INFO
    org.springframework.ai: INFO
    reactor.netty.http.client: WARN
~~~

Observation properties follow Spring AI's naming convention in versions that support them. Verify the exact property names and defaults for the Spring AI version used in your project. Never copy properties from another version and assume they take effect.

### 5.1. Local Profile

~~~yaml
# application-local.yml
logging:
  level:
    com.example.support: DEBUG
    com.example.ai.prompt: DEBUG
    com.example.ai.retrieval: DEBUG
    com.example.ai.model: INFO
    com.example.ai.tool: DEBUG
    com.example.ai.evaluation: DEBUG
    org.springframework.ai: INFO
    reactor.netty.http.client: WARN

spring:
  ai:
    chat:
      observations:
        include-prompt: false
        include-completion: false
~~~

DEBUG here is solely for diagnostic metadata. If you need to inspect raw prompts locally, use only synthetic fixtures or policy-approved evidence capture. Never enable HTTP body wiretap as a shortcut.

### 5.2. Test/CI Profile

~~~yaml
# application-test.yml
logging:
  level:
    root: WARN
    com.example.support: INFO
    com.example.ai: INFO
    org.springframework.ai: WARN
    reactor.netty.http.client: WARN

spring:
  ai:
    chat:
      observations:
        include-prompt: false
        include-completion: false
~~~

CI should use fake/stub providers or deterministic test fixtures whenever possible. Tests need enough logs to diagnose assertion failures and correlation, without needing real user prompts.

### 5.3. Staging Profile

~~~yaml
# application-staging.yml
logging:
  level:
    root: INFO
    com.example.support: INFO
    com.example.ai: INFO
    org.springframework.ai: INFO
    reactor.netty.http.client: WARN

spring:
  ai:
    chat:
      observations:
        include-prompt: false
        include-completion: false
~~~

Staging is typically used to verify deployments and integration. If staging holds production-like data, maintain a metadata-only policy. Naming an environment staging does not automatically make its data non-sensitive.

### 5.4. Production Profile

~~~yaml
# application-prod.yml
logging:
  level:
    root: INFO
    com.example.support: INFO
    com.example.ai: INFO
    org.springframework.ai: WARN
    reactor.netty.http.client: WARN

spring:
  ai:
    chat:
      observations:
        include-prompt: false
        include-completion: false
~~~

Production keeps raw prompt/completion capture disabled in observations. Do not enable SDK debug or HTTP body logging globally. If deep investigation is required, raise metadata diagnostics for one specific component for a bounded duration under change control.

## 6. Configuring Loggers by Package and Component

Organizing packages by component makes policies explicit:

~~~text
com.example.support.api
com.example.ai.prompt
com.example.ai.retrieval
com.example.ai.model
com.example.ai.tool
com.example.ai.evaluation
com.example.ai.evidence
com.example.ai.error
~~~

Package names are examples. A project may use different packages, but logger categories must remain consistent.

### 6.1. Avoid Enabling DEBUG at Root

Avoid:

~~~yaml
logging:
  level:
    root: DEBUG
~~~

This configuration can explode log volume and turn on many third-party libraries at once. Instead, enable DEBUG only for specific packages and a bounded duration.

### 6.2. Do Not Enable DEBUG for All of Spring AI Just to Inspect One Stage

Suppose you need to check retrieval orchestration. You can raise the retrieval adapter logger in application code while keeping the provider SDK and HTTP client at INFO/WARN. When investigating a model call, raise the model adapter's metadata logger rather than every package.

### 6.3. Should You Create a Dedicated Logger for Content Diagnostics?

It is best not to create any logger responsible for printing raw prompts/responses. If a dedicated logger exists for capture diagnostics, it should record only capture decisions, artifact IDs, policy versions, and failure codes. Raw content goes directly to the evidence service, never through a logger.

## 7. Using logback-spring.xml for Profile-Specific Appenders

When configuring appenders or loggers by Spring profile, use logback-spring.xml so Spring Boot processes profile extensions.

Example:

~~~xml
<configuration>

    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
    </appender>

    <logger name="com.example.ai.prompt" level="INFO"/>
    <logger name="com.example.ai.retrieval" level="INFO"/>
    <logger name="com.example.ai.model" level="INFO"/>
    <logger name="com.example.ai.tool" level="INFO"/>
    <logger name="com.example.ai.evaluation" level="INFO"/>

    <springProfile name="local">
        <logger name="com.example.ai.prompt" level="DEBUG"/>
        <logger name="com.example.ai.retrieval" level="DEBUG"/>
        <logger name="com.example.ai.evaluation" level="DEBUG"/>
    </springProfile>

    <springProfile name="test">
        <logger name="com.example.ai" level="INFO"/>
    </springProfile>

    <springProfile name="staging">
        <logger name="com.example.ai" level="INFO"/>
        <logger name="org.springframework.ai" level="INFO"/>
    </springProfile>

    <springProfile name="prod">
        <logger name="com.example.ai" level="INFO"/>
        <logger name="org.springframework.ai" level="WARN"/>
        <logger name="reactor.netty.http.client" level="WARN"/>
    </springProfile>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

This configuration illustrates metadata logging; LogstashEncoder requires adding the corresponding dependency and testing against your Logback version. A JSON encoder does not provide redaction automatically. With structured logs, include only allowlisted fields in events and maintain the same component/profile policy.

### 7.1. Why logback-spring.xml?

Spring Boot supports extensions such as springProfile and springProperty inside logback-spring.xml. Plain Logback does not understand the Spring Environment if initialized before Spring. Name the file properly to avoid missing these mechanisms.

### 7.2. Check Logger Additivity

A logger can propagate events upward to its parent/root logger. If multiple appenders are attached, an event may appear multiple times or route to a sink with different retention/permissions. Check additivity and appender routing whenever creating dedicated loggers.

### 7.3. An Appender Is Not a Content Policy

Routing to a separate file, separate index, or separate appender does not automatically make raw content safe. Every sink still requires ACLs, encryption, retention, export policies, and auditing.

## 8. Configuring Spring AI Observations

Spring AI provides observability integration built on Micrometer. Observations can help track operations and trace contexts for ChatClient/ChatModel, VectorStore, or tools depending on the component and version.

Some versions provide properties to control whether prompts/completions are included in observation metadata. Common names in chat observation configuration are:

~~~yaml
spring:
  ai:
    chat:
      observations:
        include-prompt: false
        include-completion: false
~~~

Check the reference documentation for the exact version in use, because APIs, property names, defaults, and instrumentation scope can change. The presence of a property in YAML does not prove it is bound or used by a component.

### 8.1. Metadata-Only Is the Baseline

For production and real data, keep prompt/completion capture OFF. Observations can still record operation names, model/provider metadata, durations, errors, and tracing correlation where supported by instrumentation.

### 8.2. Do Not Enable Content Just to Enrich Traces

Trace backends may be widely shared, with sampling and retention differing from evidence stores. If reviewers need to see prompts/answers, use access-controlled evidence artifacts rather than placing content into span attributes.

### 8.3. Verify the Actual Exporter

Inspect span attributes at the exporter/backend rather than just looking at property files. Custom ObservationConventions, advisors, SDK instrumentations, or other libraries may add their own fields.

### 8.4. Observe Per Component

Write unit/integration tests for each operation:

- ChatClient/ChatModel: no prompt/completion text.
- VectorStore/retrieval: no query or chunk body if prohibited by policy.
- Tool: no arguments/result payloads.
- Evaluator: no answer/reference bodies.
- HTTP client: no request/response bodies or sensitive headers.

Never infer from ChatModel observations being safe that the entire pipeline is safe.

## 9. Provider SDK and HTTP Client Logging

This is one of the most easily overlooked content leak paths. Application loggers may be metadata-only while the SDK or HTTP transport still logs request bodies.

### 9.1. SDK Logger Categories

Consult the provider SDK's documentation for logger names and log levels. Do not enable DEBUG for the entire SDK package in production without verifying its output. Some SDKs log request IDs and statuses; others may log bodies or headers.

### 9.2. HTTP Wire Logging

HTTP wiretaps/debug logs can capture:

- Request URLs and query parameters.
- Authorization/API key headers.
- Request bodies containing prompts, context, and tool definitions.
- Response bodies containing model output.
- Retry requests/responses repeating payloads.

Keep body/header logging OFF in production. If protocol debugging is needed, use a mock server and synthetic fixtures or a tested redacted capture mechanism.

### 9.3. Reactor Netty

Setting the logger level on reactor.netty.http.client alone does not necessarily enable wiretap body logging; wiretap also depends on HttpClient configuration. However, whenever wiretap or a logging handler is enabled, inspect actual output because request/response bytes can appear.

Never wire up wiretap via a single shared debug flag. If truly needed, require scope, environment, expiry, synthetic payloads or approval, and verify no secrets are logged.

### 9.4. RestClient/WebClient/Apache HttpClient

Each HTTP stack has its own logging mechanism. Look for interceptors, filters, request loggers, wiretaps, observation conventions, and SDK diagnostics. One service may use different HTTP clients for model providers, VectorStore, and internal APIs.

### 9.5. Exception Bodies

Provider exceptions can contain response bodies, URLs, headers, or serialized requests. Error mappers must extract status/error codes safely; never log verbatim exception messages without vetting them.

## 10. Policies per Spring AI Component

### 10.1. Prompt Assembly

Should log:

- prompt template version/digest.
- message count and role counts.
- token estimate.
- advisor/memory policy version.
- capture status and evidence reference.

Do not log rendered prompts or conversation bodies into operational logs.

### 10.2. Retrieval

Should log:

- VectorStore/index/corpus version.
- top-k, result count, selected count.
- filter/reranker version.
- latency and error code.
- retrieval evidence reference if available.

Do not log chunk text or sensitive document titles. Query text is also content and can contain PII.

### 10.3. Model

Should log provider, requested/resolved model ID, operation, safe generation parameters, usage, finish reason, latency, retry count, and status.

Do not log request/response bodies. Provider request IDs should only be logged when permitted by policy.

### 10.4. Tool

Should log tool name/schema version, validation result, authorization decision, backend operation reference, duration, and execution status.

Do not log raw arguments/result objects. If auditing is needed, capture via the evidence store or a separate audit store.

### 10.5. Evaluator

Should log evaluation ID, metric name, verdict, score (if appropriate), rubric/judge version, duration, and evidence refs.

Do not log full answers, reference documents, or free-form judge feedback into default operational logs.

### 10.6. Evidence Service

Should log capture decision, artifact type, policy version, classification, redaction status, storage result, and opaque artifact ID.

Do not log bytes, raw content, signed URLs, or secrets. The evidence service must maintain its own access audit.

## 11. Profiles Are Not an Authorization Mechanism

Spring profiles are a way to choose configuration at application startup. They do not prove that whoever activated the profile is authorized to read data or has a valid justification to capture content.

Example:

~~~text
SPRING_PROFILES_ACTIVE=local
~~~

Do not infer that the local profile has permission to log customer raw prompts. If content needs viewing, the evidence service must enforce policy independently.

### 11.1. Avoid Conflicting Profiles

A deployment can activate multiple profiles simultaneously. Property resolution can cause final values to differ from the file a developer is looking at. You need visibility into active profiles and effective properties after precedence.

### 11.2. Do Not Use Profiles to Enable Raw Content in Staging

Staging often integrates with real providers or production-like datasets. Keep content capture OFF except for approved workflows and permitted data.

### 11.3. Production Guards

You can add startup validation: if the environment is prod and include-prompt/include-completion or wire body logging is enabled, fail startup or emit a security configuration error per policy. Guards must inspect effective configuration, not just default files.

## 12. Managing Configuration via Environment Variables

Spring Boot supports relaxed binding from environment variables. Example properties:

~~~yaml
logging:
  level:
    com.example.ai.retrieval: INFO

spring:
  ai:
    chat:
      observations:
        include-prompt: false
        include-completion: false
~~~

These can be overridden via environment variables following the corresponding naming convention, for example:

~~~text
LOGGING_LEVEL_COM_EXAMPLE_AI_RETRIEVAL=DEBUG
SPRING_AI_CHAT_OBSERVATIONS_INCLUDE_PROMPT=false
SPRING_AI_CHAT_OBSERVATIONS_INCLUDE_COMPLETION=false
~~~

Observation variable names must be verified against the actual properties of the running version. Environment variables are config inputs, not an authorization mechanism.

### 12.1. Control Who Can Modify Environment Variables

Deployment manifests, Helm values, container definitions, and secret/config stores can all override properties. Review edit permissions on these sources; log deployment/config snapshot IDs and changed keys.

### 12.2. Do Not Print the Entire Environment

Never run commands that dump the environment into logs or tickets. Environments can contain credentials, tokens, database URLs, and secrets. Log only active profiles and an allowlisted safe config snapshot.

### 12.3. Do Not Leave Production Defaults Open to Content

Default values in application.yml should be metadata-only. Local profiles can increase diagnostic metadata; never set raw capture default to true and rely on production overriding it to false.

## 13. Desired Configuration vs. Effective Configuration

Configuration files show declared values. Effective configuration is the result after Spring resolves property sources, profiles, environment variables, command-line args, config servers, defaults, and runtime overrides.

A config snapshot might record:

~~~json
{
  "configSnapshotId": "support-assistant-prod-cfg-42",
  "environment": "prod",
  "activeProfiles": ["prod"],
  "loggingPolicyVersion": "metadata-only-v3",
  "components": {
    "prompt": "METADATA_ONLY",
    "retrieval": "METADATA_ONLY",
    "model": "METADATA_ONLY",
    "tool": "METADATA_ONLY",
    "evaluator": "METADATA_ONLY",
    "providerSdk": "WARN_ONLY",
    "httpWireBody": "DISABLED",
    "observationsPrompt": false,
    "observationsCompletion": false
  },
  "sourceSummary": [
    "application-defaults",
    "application-prod",
    "deployment-environment"
  ],
  "fingerprint": "sha256:..."
}
~~~

### 13.1. Snapshots Contain Only Safe Fields

Do not serialize the entire Environment or Actuator configprops. Use an allowlist of approved properties. For secrets, store only a logical reference/version if needed and allowed.

### 13.2. Config Fingerprints

Canonicalize the safe snapshot and hash it to compare deployments. Never hash secret values or low-entropy data. Fingerprints cannot replace snapshots and do not prove configuration is active unless effective state is recorded.

### 13.3. Config Drift

If the desired logging policy is metadata-only yet effective configuration enables wire logging, emit a configuration drift event and alert. Do not wait until prompts are discovered in logs.

## 14. Controlled Temporary Diagnostics

Sometimes logging must be temporarily raised to handle an incident. This requires a clear process.

A diagnostic change should specify:

- Specific component/logger.
- Environment and instance/tenant scope.
- Purpose and incident/ticket reference.
- New log level.
- List of permitted output fields.
- Start time and expiry.
- Requester/approver.
- Rollback value.
- Confirmation that content capture stays OFF.
- Post-change output verification.

### 14.1. Change Record Example

~~~json
{
  "changeId": "diag-2026-0518-17",
  "environment": "staging",
  "component": "com.example.ai.retrieval",
  "previousLevel": "INFO",
  "temporaryLevel": "DEBUG",
  "purpose": "Investigate retrieval filter regression",
  "incidentRef": "INC-2041",
  "allowedFields": [
    "corpus.version",
    "top_k",
    "result.count",
    "duration.ms",
    "error.code"
  ],
  "contentCapture": "DISABLED",
  "expiresAt": "2026-05-18T11:00:00Z",
  "rollbackLevel": "INFO"
}
~~~

### 14.2. Raising Levels Does Not Mean Opening Content

Diagnostic loggers must log only metadata. If current code logs raw prompts at DEBUG, do not enable that logger. Before raising a level, inspect logger categories and message templates.

### 14.3. Automatic Rollback

Dynamic logging controls should have an expiry or automation reverting to the prior level. If changes are applied via redeploy, the change record must state the release/rollback plan. Never leave DEBUG enabled indefinitely.

### 14.4. Content Capture Is a Separate Workflow

If an investigation requires raw prompts/responses, create an evidence capture request with purpose, approval, tenant scope, redaction, expiry, and access auditing. Never change Logback levels to perform capture.

## 15. Dynamic Configuration and Refresh

Some systems support changing log levels at runtime via a logging management endpoint or control plane. Access control and auditing are required.

### 15.1. Actuator Loggers Endpoint

Spring Boot Actuator can expose an endpoint to view/change logger levels when exposed and properly secured. This endpoint can be useful for diagnostics, yet it is a sensitive administrative privilege.

- Never expose publicly.
- Protect with authentication/authorization and network policy.
- Allow only approved operational roles.
- Record an audit event for every change.
- Restrict to an allowlist of components.
- Enforce expiry/rollback.
- Never provide an endpoint to enable raw content capture.

### 15.2. Do Not Let the Logger Endpoint Arbitrarily Change Root Logger

An operation setting root=DEBUG can spike log volume across the entire service and libraries. Allow only registered logger categories and permitted log levels.

### 15.3. Dynamic Refresh Must Be Observable

Record requested level, effective level, actor/service, scope, change ID, timestamp, expiry, and outcome. Verify whether all replicas received the change or only one instance.

## 16. Structured Logging and Appender Routing

After selecting fields, ensure logs are serialized and routed to the right sinks.

### 16.1. JSON Output

Use a suitable JSON encoder so key-value pairs become structured fields. Never assume a pattern encoder automatically produces structured JSON. Inspect actual output for timestamp, level, logger, event name, correlation IDs, and proper numeric types.

### 16.2. Separating Appenders by Purpose

Operational logs and security/audit logs can route to different sinks. However, never create a raw-content appender just for debugging. If content evidence is captured, send it directly to the evidence store with encryption/ACLs; loggers record only references.

### 16.3. Additivity and Duplicate Events

Child loggers can propagate events to root. Attaching multiple appenders can produce duplicate records. Check additivity, routing rules, and collector behavior.

### 16.4. Collector Redaction Is a Secondary Defense

Redaction at the collector helps reduce risk, but data has already left the application and may be copied before processing. Redaction must happen at the source boundary; collector filtering does not replace allowlists.

## 17. Testing Logging Configuration

Do not rely solely on reviewing YAML/XML files. Verify effective logger levels, observation attributes, and actual log outputs.

### 17.1. Testing the Profile Matrix

Boot the application context under each profile and assert:

- Root level.
- Logger levels of each component.
- Observation prompt/completion capture flags.
- HTTP wire logging state.
- Content capture policy defaults.
- Effective configuration snapshot.
- No secrets in startup config events.

### 17.2. Testing with Raw Content Sentinels

Create prompt fixtures containing unique sentinel strings, such as:

~~~text
RAW_PROMPT_SENTINEL_9F7C2
RAW_RESPONSE_SENTINEL_4A1D8
RAW_SECRET_SENTINEL_6B3E0
~~~

Run test pipelines through loggers, SDK stubs, HTTP mocks, observations, and exporters. Scan all captured logs/spans to verify the sentinels never appear. For tests where capture is allowed, only the evidence store may contain sentinels per policy.

### 17.3. Testing Configuration Precedence

Set differing values in application.yml, profile files, and environment overrides. Confirm effective configuration matches expected precedence. Test production guards against effective values.

### 17.4. Testing Dynamic Logger Changes

If using Actuator/control planes, test authentication, authorization, allowlisted logger names, expiry, and rollback. Confirm an operator cannot enable root DEBUG or out-of-scope content capture.

## 18. Java: Checking Policy Before Logging Content

This simple policy gate example shows that log levels play no part in capture decisions.

~~~java
public enum ContentLogMode {
    METADATA_ONLY,
    REDACTED_EVIDENCE_ONLY,
    DENIED
}

public record ComponentLoggingPolicy(
        String component,
        String environment,
        ContentLogMode contentMode,
        String policyVersion) {}

public final class ContentLoggingGuard {

    public boolean mayPersistContent(
            ComponentLoggingPolicy policy,
            boolean authorizedPurpose,
            boolean tenantAllowed,
            boolean withinExpiry) {

        if (policy == null) return false;
        if (!authorizedPurpose || !tenantAllowed || !withinExpiry) {
            return false;
        }

        return policy.contentMode()
                == ContentLogMode.REDACTED_EVIDENCE_ONLY;
    }
}
~~~

This is a policy gate example, not a logger. In production, ALLOW must route to an evidence service with redactor/store/ACLs; never use this boolean result to invoke a logger with raw content.

### 18.1. Policy per Component

Each component has its own policy. Prompt assembly might forbid capture; evaluators might be allowed to store redacted answers in an evaluation suite; tool backends might store only operation references. Do not use a single global boolean for everything.

### 18.2. Policy per Environment

Production policy may strictly prohibit raw content. Local policy permits only synthetic fixtures. Staging policy may allow redacted test data. The policy engine must check component, environment, tenant, and purpose together.

## 19. JUnit: Testing Policies and Safe Configuration

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ContentLoggingGuardTest {

    private final ContentLoggingGuard guard =
            new ContentLoggingGuard();

    @Test
    void metadataOnlyNeverAllowsContentPersistence() {
        var policy = new ComponentLoggingPolicy(
                "prompt", "prod",
                ContentLogMode.METADATA_ONLY, "v3");

        assertFalse(guard.mayPersistContent(
                policy, true, true, true));
    }

    @Test
    void redactedEvidenceRequiresAllPolicyConditions() {
        var policy = new ComponentLoggingPolicy(
                "evaluator", "staging",
                ContentLogMode.REDACTED_EVIDENCE_ONLY, "v3");

        assertTrue(guard.mayPersistContent(
                policy, true, true, true));
        assertFalse(guard.mayPersistContent(
                policy, false, true, true));
        assertFalse(guard.mayPersistContent(
                policy, true, false, true));
        assertFalse(guard.mayPersistContent(
                policy, true, true, false));
    }

    @Test
    void deniedPolicyAlwaysRejectsContent() {
        var policy = new ComponentLoggingPolicy(
                "model", "prod",
                ContentLogMode.DENIED, "v3");

        assertFalse(guard.mayPersistContent(
                policy, true, true, true));
    }

    @Test
    void missingPolicyFailsClosed() {
        assertFalse(guard.mayPersistContent(
                null, true, true, true));
    }
}
~~~

The test above verifies minimal policy logic. Integration tests must confirm that the evidence store receives content only after redaction, loggers receive no raw payloads, and property binding actually loads the right profile values into the application context.

## 20. Procedure When Configuration Logs Content Incorrectly

If raw prompts/responses are discovered in logs:

1. Identify the component/logger/appender/SDK/HTTP client emitting content.
2. Disable the capture source or wire logging immediately per incident procedure.
3. Retain metadata needed for investigation while restricting read access to affected indexes.
4. Determine affected environments, tenants, time windows, replicas, and sinks.
5. Check log collectors, search indexes, archives, exports, and backups.
6. Classify the exposed prompt/response/context/tool data.
7. Rotate/revoke secrets if they could have been logged.
8. Execute deletion/retention holds per security/privacy policy.
9. Fix configuration at the source boundary and verify effective configuration.
10. Run sentinel tests across the entire pipeline.
11. Record incident closure, root cause, and new guardrails.

Never delete data ad hoc if incident evidence preservation is required. Perform containment and deletion according to organizational policy.

## 21. Investigating a Regression Using Component-Specific Logs

Suppose factual correctness drops after a prompt update.

- Run summary gives dataset/rubric and count of FAIL verdicts.
- Prompt metadata gives template version/digest and token estimate.
- Retrieval metadata gives corpus, top-k, selected count, and latency.
- Model metadata gives provider/model, usage, finish reason, and duration.
- Tool metadata gives schema, authorization, and execution status.
- Evaluator metadata gives judge/rubric version and verdict.
- Trace spans help locate stages causing latency.
- Evidence store supplies actual prompt/context/answer if policy allows.

There is no need to enable raw logging across every component. Identify the unanswered question, enable metadata diagnostics on the right component, and use separate evidence access if actual content is strictly required.

### 21.1. Example

| Component | Baseline | Candidate | How to Investigate |
| --- | --- | --- | --- |
| Prompt | v6, 1,500 tokens | v7, 1,620 tokens | Compare template/digest and evidence if permitted |
| Retrieval | 5 results, 3 selected | 5 results, 1 selected | Inspect filter/reranker metadata |
| Model | 790 ms | 820 ms | Compare provider/model/usage |
| Tool | Not called | Not called | Unrelated to case |
| Evaluator | PASS | FAIL | Compare rubric/judge and reference evidence |

This table is directional only. Never conclude the prompt is the root cause solely because its version changed prior to the regression.

## 22. Common Anti-Patterns

**Root logger DEBUG in production.** Expands log volume and all libraries simultaneously.

**One debug flag enabling prompts, responses, and HTTP wire logs.** Conflates diagnostic verbosity with content authorization.

**Configuring only the application logger.** SDKs and HTTP clients can still log bodies/headers.

**Assuming a Spring profile grants access.** Profiles only select configuration; they do not replace authorization.

**Setting include-prompt true in default files and overriding in prod.** A missing profile can unexpectedly enable content.

**Checking only YAML/XML.** Effective config can be overridden by environment/config servers.

**Enabling wiretap to investigate model calls.** Can log prompt and completion bodies.

**Creating a separate appender for raw content.** A separate sink still requires ACLs/retention and does not replace an evidence service.

**Setting no expiry on DEBUG.** Diagnostic settings can linger long after an incident.

**Checking only the ChatModel logger.** Retrieval, tools, evaluators, and exceptions can also hold content.

**Using collector redaction as the sole defense.** Data has already left the source before redaction runs.

**Not testing observation exporters.** Prompts/completions can reside in span attributes even when logs are clean.

**Lacking a startup guard.** Production may boot with an invalid capture configuration.

## 23. Lab: Configuring Logging by Component and Environment

**Scenario:** A Spring AI chatbot uses RAG, a model provider, and the getOrderStatus tool. The team needs metadata logs across the pipeline, evidence capture only for permitted test cases, and prevention of raw prompts/responses in production logs.

### Part A — Build Component Inventory

List API, prompt assembly, retrieval, ChatModel, provider SDK, HTTP client, tool, evaluator, evidence service, and tracing exporter. Record logger category, payload sensitivity, metadata fields, and owner.

**Output:** A component logging matrix.

### Part B — Build Profile Matrix

Create application.yml and local/test/staging/prod profiles. Set sensible root levels, component logger levels, Spring AI observation content flags, and HTTP wire logging OFF.

**Output:** Profile configuration files and an effective config snapshot.

### Part C — Configure Logback

Create logback-spring.xml with springProfile, JSON appenders, and specific logger categories. Check additivity and avoid duplicate events. Never create a logger that prints raw prompts/responses.

**Output:** Profile-specific structured logs.

### Part D — Verify Provider/HTTP Instrumentation

Check SDK logger categories, Reactor Netty wiretap, or HTTP client interceptors. Ensure request/response bodies and sensitive headers never appear. Use a mock provider and synthetic payloads.

**Output:** An instrumentation inventory and test output.

### Part E — Time-Bounded Diagnostic Change

Create a change record raising DEBUG for retrieval metadata in staging for 30 minutes. Record purpose, incident ref, allowed fields, expiry, and rollback. Confirm content capture remains DISABLED.

**Output:** A diagnostic change/audit record and rollback test.

### Part F — Sentinel Integration Tests

Run prompt/response fixtures containing unique sentinels through ChatClient, retrieval, tool, evaluator, loggers, and observation exporters. Scan logs/spans; only the evidence store may contain content when policy allows.

**Output:** A test report and security guardrails.

### Acceptance Checklist

- [ ] Component inventory and data classification exist.
- [ ] Log levels are separated from content capture policies.
- [ ] Root logger does not have broad DEBUG enabled.
- [ ] Each component has an appropriate logger category and level.
- [ ] Local uses synthetic data.
- [ ] CI uses fake/stub providers or fixtures.
- [ ] Staging/production default to metadata-only.
- [ ] Spring AI observation prompt/completion capture is OFF for your exact version.
- [ ] SDK debug logging is controlled.
- [ ] HTTP wire body/header logging is OFF.
- [ ] Retrieval/tool/evaluator do not log raw payloads.
- [ ] logback-spring.xml uses profiles correctly.
- [ ] Appenders/additivity do not create duplicates or leak sinks.
- [ ] Effective configuration is snapshotted and verified.
- [ ] Production guard blocks out-of-policy content capture.
- [ ] Diagnostic changes have scope, approval, expiry, and rollback.
- [ ] Actuator logger controls are secured.
- [ ] Sentinel tests check logs, SDK outputs, and spans.
- [ ] Evidence capture uses a dedicated secure store.
- [ ] Incident runbook covers containment and deletion workflows.

### Self-Check Questions

1. Why must logging policies be split by component and environment?
2. How does log level differ from content capture policy?
3. Why should root DEBUG not be enabled in production?
4. What metadata does prompt assembly need for investigation without logging prompt bodies?
5. Are retrieval queries and chunks considered content?
6. What data can a provider SDK log?
7. Where does HTTP wire logging differ from application logging?
8. How must Spring AI observation content flags be verified per version?
9. Why does the local profile not automatically permit logging production data?
10. How does effective configuration differ from YAML files?
11. Why must the entire Spring Environment never be dumped?
12. When should logback-spring.xml be used?
13. What risks can logger additivity introduce?
14. Which fields does a diagnostic change record require?
15. Why does DEBUG require expiry and rollback?
16. How must the Actuator loggers endpoint be protected?
17. Why is collector redaction insufficient?
18. Which outputs should sentinel integration tests scan?
19. When raw prompts leak into logs, what containment steps are required?
20. How do you investigate a regression without enabling raw logging across the whole pipeline?

## 24. Summary

Logging policies for Spring AI applications must be designed by both component and environment. Prompt assembly, retrieval, models, tools, evaluators, provider SDKs, HTTP clients, and tracing exporters encounter different types of content. Consequently, a single global log level or DEBUG flag is insufficient to govern data exposure.

Establish metadata-only as the baseline for all environments handling real data. Use Spring profiles and logger categories to raise diagnostic detail on the right component; control Spring AI observations, SDK logging, and HTTP wiretaps separately; verify effective configuration after precedence. Raw prompts/responses must only be captured through an evidence service enforcing purpose, authorization, redaction, encryption, access auditing, and retention. Never turn on content by changing log levels.

Every diagnostic change needs scope, owner, incident reference, expiry, and rollback. Test with synthetic sentinels across application logs, SDKs, HTTP clients, and exported spans. When a configuration logs content improperly, containment must begin at the source while checking downstream sinks and copies. This preserves investigative power for quality, latency, and cost while confining sensitive content to authorized boundaries.

### References

- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot — Actuator Loggers](https://docs.spring.io/spring-boot/reference/actuator/loggers.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [SLF4J — Manual](https://www.slf4j.org/manual.html)
- [Logback — Configuration](https://logback.qos.ch/manual/configuration.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/specs/otel/logs/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
