# Separating Application Readiness from Provider Health

A Spring Boot application using Spring AI depends on external providers to generate responses, embeddings, or process multimodal content. A provider may be slow, rate-limited, or temporarily unavailable while the Spring Boot process itself continues running normally. Therefore, it is essential to separate **process health**, **application traffic readiness**, and **external AI service health**.

If provider status is used as a liveness probe, an external outage can cause Kubernetes to repeatedly restart otherwise healthy pods. If an aggregated health endpoint does not distinguish components, the orchestrator may also remove pods from the Service even when the application can still serve other features. This lesson shows how to design health checks with Spring Boot Actuator and Kubernetes to avoid that confusion.

## 1. Distinguishing Liveness, Readiness, and Dependency Health

The three concepts answer three different questions:

| Status | Question | Typical associated action |
|---|---|---|
| Liveness | Is the process still alive and capable of continuing? | If it fails repeatedly, the orchestrator may restart the container |
| Readiness | Can the pod receive and handle current traffic? | If it fails, the pod is removed from traffic-receiving endpoints |
| Dependency health | Is a dependent service such as an AI provider responding? | Alerts, circuit breakers, fallback, or feature degradation |

Liveness should focus on internal application state: event loops/threads are not wedged, the process remains responsive, and it has not entered an unrecoverable state. It should never call OpenAI, Azure OpenAI, or another provider over the network.

Readiness indicates whether the application can accept traffic under its service contract. An application can remain ready when an AI feature is degraded if remaining endpoints can still serve requests or an appropriate fallback/queue exists. If AI is the sole mandatory capability and the application cannot handle any request when the provider is down, readiness may reflect that condition under an explicitly designed policy.

Dependency health reports the status of a provider or external service. It is useful for dashboards, alerts, and recovery decisions. This status does not automatically dictate liveness/readiness.

## 2. What Happens If Statuses Are Combined?

Suppose the AI provider experiences timeouts for several minutes:

~~~mermaid
flowchart TD
    P[AI provider timeout] --> H[Health check calls provider]
    H --> L[Liveness reports DOWN]
    L --> K[Kubernetes restarts pod]
    K --> R[Pod restarts and opens new connections]
    R --> H
    H --> C[Restart loop and increased load]
~~~

Restarting the application cannot fix an issue residing in an external provider. It can also lose caches, increase cold starts, disrupt in-flight requests, and generate extra connections while the provider is already failing.

If the provider is only a dependency of the AI feature, a separate status lets the application keep non-AI features running. Operators can still see the provider is degraded and decide to enable fallbacks, queue requests, or advertise feature limitations.

## 3. What Does Spring Boot Actuator Provide?

Spring Boot Actuator provides health endpoints and health contributors. For applications running on Kubernetes, Spring Boot can expose health groups for liveness and readiness. These can be enabled explicitly so behavior stays consistent across local, staging, and production.

Example configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
      show-details: when-authorized
~~~

With this configuration, the key endpoints include:

| Endpoint | Meaning |
|---|---|
| /actuator/health/liveness | Health group for liveness |
| /actuator/health/readiness | Health group for readiness |
| /livez | Additional probe path on the main application port |
| /readyz | Additional probe path on the main application port |
| /actuator/health | Aggregated health of configured contributors |

The `add-additional-paths` property lets probes go through the same application port as primary traffic, avoiding cases where a management port stays up while the main web server has failed. If your environment does not require additional paths, the two health group endpoints can be used directly.

Expose only necessary endpoints. Health details can reveal dependency names, infrastructure state, or internal information; enforce appropriate access control and never return secrets in health details.

## 4. Keeping the AI Provider Out of the Liveness Group

The liveness group should reflect process health. For example, keep the group limited to `livenessState`:

~~~yaml
management:
  endpoint:
    health:
      group:
        liveness:
          include: livenessState
~~~

Do not add health indicators that call providers to this group. A DNS error, HTTP 429, or provider timeout does not mean the JVM is dead or the application needs restarting.

Truly essential internal components may warrant separate evaluation. However, avoid putting every database, cache, or external system into liveness by default. If a dependency loses connectivity but the process can recover via reconnect, retry, or circuit breaker, continuous restarts usually do not help.

## 5. Readiness Reflects the Application's Ability to Serve

Readiness is not a checklist requiring every dependency to always be UP. It should reflect whether the application can accept traffic under its current design.

Examples:

- An application has admin pages, conversation history, and internal APIs that still work when the AI provider temporarily fails: the pod can stay ready.
- An application can queue AI requests and process them later: the pod can remain ready as long as the queue and required storage work.
- An application has only a synchronous AI endpoint, with no fallback and no way to accept requests when the provider is unavailable: operations may decide readiness depends on the AI service status, provided anti-flapping and recovery mechanisms are in place.

Basing readiness on actual serving capability avoids removing an entire pod from the Service simply because an auxiliary feature is disrupted. For systems with multiple endpoint types, feature-level gateway routing can be used instead of a single readiness flag for every capability.

## 6. Readiness State in Spring Boot

Spring Boot provides `ApplicationAvailability` along with `LivenessState` and `ReadinessState`. On startup, readiness transitions to `ACCEPTING_TRAFFIC` once the application is ready. During shutdown, it can transition to `REFUSING_TRAFFIC` to stop accepting new requests.

If the application encounters an internal condition requiring it to stop receiving traffic, it can publish an `AvailabilityChangeEvent`:

~~~java
import org.springframework.context.ApplicationContext;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.stereotype.Component;

@Component
public class ApplicationTrafficGate {

    private final ApplicationContext applicationContext;

    public ApplicationTrafficGate(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void stopAcceptingTraffic() {
        AvailabilityChangeEvent.publish(
            applicationContext, this, ReadinessState.REFUSING_TRAFFIC);
    }

    public void resumeAcceptingTraffic() {
        AvailabilityChangeEvent.publish(
            applicationContext, this, ReadinessState.ACCEPTING_TRAFFIC);
    }
}
~~~

This is an application-wide state. Do not call `stopAcceptingTraffic()` just because a single AI request failed. Use it only when a service-level decision determines the pod cannot safely serve traffic—such as draining, losing a mandatory internal component, or exhausting capacity per policy.

## 7. Tracking the AI Provider Separately

You can create a dedicated health indicator to display provider status on a diagnostic endpoint. This health indicator should read recently observed state from real requests or a bounded active probe. Never execute a new model generation every time Kubernetes calls readiness or liveness.

Example storing an observation snapshot:

~~~java
import java.time.Instant;

public record AiProviderSnapshot(
    boolean available,
    Instant checkedAt,
    String reasonCode
) {
}
~~~

A bean holding the snapshot:

~~~java
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;

@Component
public class AiProviderStatus {

    private final AtomicReference<AiProviderSnapshot> latest =
        new AtomicReference<>();

    public void recordSuccess() {
        latest.set(new AiProviderSnapshot(true, Instant.now(), "OK"));
    }

    public void recordFailure(String reasonCode) {
        latest.set(new AiProviderSnapshot(
            false, Instant.now(), reasonCode));
    }

    public Optional<AiProviderSnapshot> latest() {
        return Optional.ofNullable(latest.get());
    }
}
~~~

The service calling AI can update the status after receiving a result or classified error. Store only safe error codes such as `RATE_LIMITED`, `TIMEOUT`, or `AUTH_FAILED`; never store API keys, prompts, or responses in the snapshot.

The health indicator reads the snapshot and marks stale data:

~~~java
import java.time.Duration;
import java.time.Instant;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("aiProvider")
public class AiProviderHealthIndicator implements HealthIndicator {

    private static final Duration MAX_AGE = Duration.ofMinutes(2);

    private final AiProviderStatus providerStatus;

    public AiProviderHealthIndicator(AiProviderStatus providerStatus) {
        this.providerStatus = providerStatus;
    }

    @Override
    public Health health() {
        var snapshot = providerStatus.latest();
        if (snapshot.isEmpty()) {
            return Health.unknown()
                .withDetail("reason", "NO_RECENT_OBSERVATION")
                .build();
        }

        AiProviderSnapshot value = snapshot.get();
        boolean stale = Duration.between(
            value.checkedAt(), Instant.now()).compareTo(MAX_AGE) > 0;

        if (stale) {
            return Health.unknown()
                .withDetail("reason", "OBSERVATION_STALE")
                .withDetail("checkedAt", value.checkedAt())
                .build();
        }

        if (!value.available()) {
            return Health.down()
                .withDetail("reason", value.reasonCode())
                .withDetail("checkedAt", value.checkedAt())
                .build();
        }

        return Health.up()
            .withDetail("checkedAt", value.checkedAt())
            .build();
    }
}
~~~

This indicator reads only local memory, so it generates no network requests when the health endpoint is called. The snapshot may not exist yet or may be stale; `UNKNOWN` expresses that the system lacks a sufficiently recent observation rather than asserting the provider is `UP`.

This snapshot reflects only requests handled by that specific pod. In a multi-replica deployment, one pod may have had no traffic yet or see different results than a neighboring pod. System-wide dashboards should aggregate observations by provider/region; do not interpret a single local snapshot as a global conclusion about the provider.

## 8. Creating a Separate Health Group for the Provider

Register the indicator into a dedicated health group:

~~~yaml
management:
  endpoint:
    health:
      group:
        ai-provider:
          include: aiProvider
~~~

The diagnostic endpoint is `/actuator/health/ai-provider`. You can use this endpoint for dashboards or an authorized monitoring system. Keep `aiProvider` outside the liveness and readiness groups if the provider is not a mandatory requirement for the process to stay alive or accept traffic.

If the aggregated `/actuator/health` endpoint is used by a monitoring system, understand that it can reflect a `DOWN` status from the provider indicator. Never point Kubernetes probes at the aggregated health endpoint if the probe's purpose is liveness/readiness. Point directly to `/livez` and `/readyz`.

## 9. Updating Provider Status from Spring AI Calls

Example service recording success or normalized errors:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportAiService {

    private final ChatClient chatClient;
    private final AiProviderStatus providerStatus;

    public SupportAiService(
            ChatClient.Builder builder,
            AiProviderStatus providerStatus) {
        this.chatClient = builder.build();
        this.providerStatus = providerStatus;
    }

    public String answer(String question) {
        try {
            String result = chatClient.prompt()
                .user(question)
                .call()
                .content();

            providerStatus.recordSuccess();
            return result;
        }
        catch (RuntimeException ex) {
            providerStatus.recordFailure(classify(ex));
            throw ex;
        }
    }

    private String classify(RuntimeException error) {
        // Map provider exceptions to a normalized code.
        // Do not put exception messages or request bodies into health details.
        return "AI_REQUEST_FAILED";
    }
}
~~~

This abbreviated snippet illustrates where to update the snapshot. In a real application, only mark the provider unavailable for errors that genuinely reflect provider/network status. Prompt validation errors, unauthorized users, or business logic errors in tools should not flip provider health to `DOWN`. Classify exceptions before updating.

With streaming, record success only when the stream completes per contract; if the stream emitted some deltas and then failed, record the provider/stream error without discarding already-sent events. Decide separately whether a single failure is enough to change health status or whether an observation window and threshold should be used.

## 10. Avoiding Turning a Single Failure into Long-Lived Provider DOWN Status

Provider health can fluctuate. If a single request timeout immediately marks `DOWN` and the very next successful request flips it back to `UP`, dashboards will flicker and fail to reflect a steady state.

Apply these principles:

- Record success/failure over a time window.
- Classify provider errors, network errors, rate limits, and request errors separately.
- Mark `DOWN` only when the error rate or consecutive failure count exceeds a threshold.
- Use circuit breaker state as an additional signal; never treat every business error as a provider failure.
- Use snapshot expiration to transition to `UNKNOWN` when no recent observations exist.
- Add hysteresis to avoid rapid `UP`/`DOWN` flapping.

For example: show the provider `DOWN` only after multiple consecutive connection/5xx errors in a short window; 401 may indicate misconfigured credentials rather than a provider outage; 429 may indicate rate limiting. Specific thresholds should fit traffic and SLAs.

## 11. When Can Readiness Depend on the AI Provider?

There is no single rule for every product. Analyze serving capability:

| Scenario | Typically appropriate readiness |
|---|---|
| Application has multiple features; only AI chat is disrupted | Stay ready if other features can still serve |
| AI requests can be queued and processed later | Ready if the queue and required data stores work |
| Approved fallback model/provider exists | Ready if the fallback works and has capacity |
| AI is the sole feature, with no fallback/queue | May transition to not-ready per policy during prolonged outages |
| Only one model capability fails while others work | Not necessarily mark the entire pod not-ready |

If you decide readiness depends on the provider, avoid running live network probes inside every `/readyz` call. Instead, use aggregated state from circuit breakers/monitoring and apply thresholds, hold durations, and recovery criteria. Also ensure a recovery path exists so pods can become ready again once the provider recovers.

If every pod is marked not-ready simultaneously, Kubernetes may have zero endpoints left to receive requests. That is appropriate if the application truly cannot serve anything, yet can disrupt independent features. Consider feature-level gateways or returning degraded errors specifically for the AI API if the architecture allows it.

## 12. Configuring Kubernetes Probes

Example deployment using Spring Boot's additional probe paths:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-ai-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: spring-ai-service
  template:
    metadata:
      labels:
        app: spring-ai-service
    spec:
      containers:
        - name: app
          image: example/spring-ai-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Values in the example are starting points only. `startupProbe` gives the application time to boot; until the startup probe succeeds, Kubernetes does not run liveness/readiness probes normally. `livenessProbe` determines when the container needs restarting. `readinessProbe` determines whether the pod receives traffic through the Service.

If using a separate management port, verify the port and network binding. Probing on the main port has the advantage of checking the actual web server handling traffic. Ensure security policies allow kubelet to access probe paths without requiring interactive authentication.

## 13. Graceful Shutdown and Stopping Traffic

When a pod is terminated or a new version is rolled out, the application should transition to `REFUSING_TRAFFIC`, stop accepting new requests, and finish in-flight requests within the allowed window. Spring Boot's graceful shutdown configuration together with `terminationGracePeriodSeconds` must allow enough time for draining.

Example:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

Kubernetes:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 30
~~~

Actual durations should be based on AI request duration, streams, provider timeouts, and shutdown budget. Do not keep pods alive indefinitely waiting for a model to finish; establish policies to cancel streams and handle in-flight requests when the deadline expires.

## 14. Separating Dashboards and Alerts by Layer

Maintain separate dashboards for:

**Application**

- Liveness/readiness state.
- Ready pod count and restart count.
- JVM heap, GC, CPU, threads, and connection pools.
- HTTP request rate, latency, and error rate.

**AI provider**

- Provider/model/region.
- Error rates across 401, 403, 429, 5xx, and timeouts.
- Circuit breaker state.
- Request latency, TTFT, and stream failures.
- Retry counts, quotas, and token usage.

**Features**

- Successful AI request rate.
- Rate of requests using fallbacks or queues.
- Number of queued tasks.
- Valid structured output/tool call rate.
- Percentage of degraded features.

Provider outage alerts should notify operations and trigger fallback workflows. Liveness failure alerts should reflect process issues requiring restarts. The two alert types should not share the same threshold or trigger the same action.

## 15. Testing Health Check Behavior

Testing goes beyond asserting the endpoint returns HTTP 200. Simulate provider states and observe the impact on probes:

1. Application startup: readiness transitions to accepting traffic once the app is ready.
2. AI provider healthy: provider diagnostics show `UP` after a successful observation.
3. Provider timeout or 5xx: diagnostics transition to degraded/`DOWN` per threshold; liveness stays `UP`.
4. Provider 429: shown separately as rate-limited, not treated as a JVM failure.
5. API key error: alerts on configuration/credentials; does not restart pods repeatedly.
6. Non-AI features still work: readiness stays `UP` if policy allows.
7. Mandatory internal dependency disconnected: readiness reflects serving capability per design.
8. Shutdown: readiness switches to refusing traffic and the pod drains requests.
9. Provider recovery: snapshot/circuit breaker allows status to return to `UP`/ready per threshold.

For snapshot-based indicators, unit tests can update `AiProviderStatus` and call `health()` to verify `UP`, `DOWN`, and `UNKNOWN`. Integration tests should call `/livez`, `/readyz`, and `/actuator/health/ai-provider` in a test environment with a mocked provider or simulated gateway.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling a real model in liveness probes | Restart loops when the provider fails | Liveness checks only the process |
| Putting every dependency into readiness | Pods removed even when still able to serve | Put only service-essential conditions into readiness |
| Probing aggregated `/actuator/health` | Provider `DOWN` causes unintended probe failures | Probe `/livez` and `/readyz` explicitly |
| Health indicator making HTTP calls without timeouts | Probes hang or exhaust resources | Use snapshots or tightly controlled short timeouts |
| A single AI failure immediately flips readiness `DOWN` | Status flapping and excessive pod eviction | Use thresholds, windows, and hysteresis |
| No readiness recovery path | Pods stay removed from the Service forever | Update state from new observations with recovery criteria |
| Using readiness to restart containers | Confuses traffic removal with restarts | Use liveness for restarts, readiness for routing |
| Not draining streams during shutdown | Requests cut off or pods linger too long | Graceful shutdown, deadlines, and cancellation |

## 17. Health Check Design Workflow

1. List application features and mandatory dependencies for each feature.
2. Define internal conditions under which the process cannot continue (liveness).
3. Define conditions under which the pod cannot safely receive traffic (readiness).
4. Create separate health indicators for AI providers and external dependencies.
5. Never call model generation inside liveness/readiness requests.
6. Use snapshots, circuit breakers, or bounded active probes for dependency health.
7. Configure Spring Boot health groups and Kubernetes paths according to purpose.
8. Test provider outages, rate limits, credential errors, recovery, and graceful shutdown.
9. Set up separate dashboards/alerts for the app, provider, and individual features.
10. Revisit whenever fallback architecture, queues, or AI dependency levels change.

Separating readiness from provider health helps Spring AI applications avoid unnecessary restarts and keeps independent features running during AI service incidents. Liveness should reflect process vitality; readiness should reflect traffic-serving capability; dependency health should provide dedicated operational signals. With Spring Boot Actuator and Kubernetes probes configured properly, teams can detect provider outages without mistaking them for failures of the application itself.
