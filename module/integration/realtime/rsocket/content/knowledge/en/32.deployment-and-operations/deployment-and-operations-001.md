# Packaging Applications and Exposing TCP or WebSocket Ports

An RSocket application can only be used by clients when the artifact runs on the right runtime, the server binds to a reachable address, and the deployment infrastructure exposes the right port/path. With Spring Boot, the same application can run RSocket over TCP on a standalone listener or integrate RSocket WebSocket into a reactive web server. The two deployment approaches have different configurations and network paths; the transport must be chosen explicitly before packaging the image and creating a Service/Ingress.

The deployment workflow consists of four parts: building an executable JAR, configuring the server per environment, packaging the runtime into a container image, and exposing the endpoint via Docker/Kubernetes/load balancer. After deployment, verify actual connectivity, readiness, TLS, proxy timeouts, and shutdown/drain behavior.

## 1. Deployment Overview

```mermaid
flowchart TD
    A[Java source + Gradle] --> B[Spring Boot executable JAR]
    B --> C[OCI container image]
    C --> D[Container runtime / Kubernetes]
    D --> E{RSocket transport}
    E -->|TCP| F[Dedicated RSocket port]
    E -->|WebSocket| G[Reactive web server + mapping path]
    F --> H[TCP Load Balancer / Service]
    G --> I[HTTP(S) Ingress / WebSocket proxy]
    H --> J[RSocket client]
    I --> J
    D --> K[Health, metrics and logs]
```

RSocket is a protocol that runs over a byte-stream transport. TCP and WebSocket can carry the same interaction models, but network infrastructure exposes the endpoints differently. TCP typically uses a dedicated port; WebSocket typically goes through an HTTP(S) port and a mapping path such as `/rsocket`.

## 2. Choosing the Server Model Before Packaging

Spring Boot supports two common deployment models:

| Model | Key Configuration | Exposed Port |
|---|---|---|
| Standalone RSocket TCP server | `spring.rsocket.server.transport=tcp`, `spring.rsocket.server.port` | Dedicated RSocket port, e.g., `7000` |
| RSocket WebSocket embedded in WebFlux server | `transport=websocket`, `mapping-path=/rsocket` | Web server port, e.g., `8080`, plus path `/rsocket` |
| Standalone RSocket server over WebSocket | `transport=websocket`, `port`, and appropriate path configuration | Dedicated port of the embedded RSocket server |

For a WebFlux application, Spring Boot only attaches RSocket WebSocket to the web server when the application is reactive and has both `spring.rsocket.server.mapping-path` and `spring.rsocket.server.transport=websocket`. This integration is only supported with Reactor Netty. If that model is not used, Spring Boot can start a standalone RSocket server; a standalone server requires a port declaration. Do not confuse the application's HTTP port with the RSocket TCP port. [Spring Boot RSocket reference](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)

One auto-configuration selects one transport for that RSocket server. If both TCP and WebSocket are needed simultaneously, design two explicit listeners using separately managed server configurations or deploy two workloads; do not assume a single property automatically opens both ports.

## 3. Preparing Dependencies and the Executable JAR

With Gradle and the Spring Boot plugin, the RSocket dependency is typically:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
}
```

If you want to integrate WebSocket into the HTTP web server, add WebFlux:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
}
```

`spring-boot-starter-rsocket` provides the Spring Messaging/RSocket infrastructure and default codecs. WebFlux provides the reactive web server for integrating WebSocket on the same HTTP port. A TCP-only application does not need to add WebFlux solely for using RSocket.

Build the executable JAR:

```bash
./gradlew clean bootJar
```

The artifact is usually located in `build/libs/`. You can inspect the archive contents and test running it:

```bash
jar tf build/libs/rsocket-service.jar
java -jar build/libs/rsocket-service.jar
```

The JAR name in the example should be replaced with the project's actual artifact. Run on a JDK/runtime major version supported by the application and verify the profile configuration before putting it into an image.

## 4. Configuring an RSocket TCP Server

A standalone TCP server typically uses a dedicated port:

```yaml
spring:
  application:
    name: device-service
  rsocket:
    server:
      transport: tcp
      address: 0.0.0.0
      port: 7000
```

`address: 0.0.0.0` allows the process to bind on the container's network interfaces. If it binds to `127.0.0.1`, container port mapping or a Kubernetes Service from outside the container will not be able to reach that listener. Only bind a specific address when infrastructure explicitly requires it.

The corresponding environment variables can usually be used to override Spring Boot configuration:

```text
SPRING_RSOCKET_SERVER_TRANSPORT=tcp
SPRING_RSOCKET_SERVER_ADDRESS=0.0.0.0
SPRING_RSOCKET_SERVER_PORT=7000
```

A TCP client connects to the exposed host/port:

```java
RSocketRequester requester = builder
    .tcp("device-service.internal", 7000);
```

Do not use `localhost` from a client container to call another server container. In Docker Compose or Kubernetes, use the internal service name/DNS and the service port.

## 5. Configuring WebSocket Attached to a WebFlux Server

When the application is a WebFlux reactive application using Reactor Netty, RSocket can be attached to the existing web server:

```yaml
spring:
  main:
    web-application-type: reactive
  application:
    name: realtime-gateway
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket

server:
  address: 0.0.0.0
  port: 8080
```

In this model, `server.port` is the web server port. RSocket is served at the `/rsocket` path on that port; there is no need to open an additional separate RSocket TCP port. If the application has HTTP APIs, Actuator, or other web endpoints, they share the same web server and must be protected according to security policy.

A WebSocket client connects using the full URI:

```java
Mono<RSocketRequester> requester = builder
    .websocket(URI.create("wss://realtime.example.com/rsocket"));
```

The public URI must match the scheme (`ws`/`wss`), hostname, port, and mapping path forwarded by the proxy. Browser clients typically use `wss://` when accessed over HTTPS.

## 6. Standalone WebSocket Server

Not every application wants to integrate RSocket into a WebFlux web server. Spring Boot also supports a standalone embedded RSocket server over WebSocket. In that case, configure `spring.rsocket.server.transport=websocket` and declare `spring.rsocket.server.port`; the mapping path and endpoint must be defined consistently with clients and the Spring Boot version in use.

Example standalone server configuration:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      address: 0.0.0.0
      port: 8090
      mapping-path: /rsocket
```

When running in this model, expose port `8090` of the embedded RSocket server. Do not mistakenly configure this port as the web server's `server.port` if the goal is a standalone listener. Check startup logs and test connecting with a client at the exact URI before rolling out widely.

## 7. How TCP and WebSocket Differ at the Network Boundary

| Criterion | TCP RSocket | WebSocket RSocket |
|---|---|---|
| Endpoint | `host:port` | `ws(s)://host:port/path` |
| Typical port | Dedicated port such as `7000` | Web port such as `8080`, or `443` via ingress |
| Infrastructure | TCP load balancer, firewall, Kubernetes Service | HTTP reverse proxy/Ingress supporting WebSocket upgrade |
| Common clients | Java/service-to-service | Browser, Java, and WebSocket-capable clients |
| TLS | Direct TLS on transport or protection at network layer | `wss` from client to TLS endpoint; can terminate at proxy |
| Timeouts | TCP idle timeout and keepalive | HTTP/WebSocket proxy idle timeout and keepalive |

A standard HTTP Ingress does not automatically forward raw TCP RSocket. If TCP is chosen, you need a LoadBalancer/NodePort/TCP proxy or the platform's dedicated TCP routing configuration. If WebSocket is chosen, the proxy must support HTTP Upgrade and keep long-lived connections open.

## 8. Packaging with a Dockerfile

Minimal Dockerfile example for an executable JAR and RSocket TCP port `7000`:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app app

COPY build/libs/rsocket-service.jar /app/app.jar

USER 10001:10001

EXPOSE 7000/tcp

ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75.0"

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The example assumes the build uses Java 21 and the base image has user creation utilities such as Debian/Ubuntu. Choose an image/runtime that matches the Java version, CPU architecture, and organization's security policy. Distroless or other minimal images can be used, but user creation and entrypoint must be adjusted accordingly.

For WebSocket attached to a WebFlux server, declare the web port instead of a TCP RSocket port:

```dockerfile
EXPOSE 8080/tcp
```

`EXPOSE` is only metadata describing the image's intended port; it does not automatically publish the port to the host. The container run command or the orchestration Service configuration determines port mapping.

## 9. Using Spring Boot Buildpacks

The Spring Boot Gradle plugin can build an OCI image using `bootBuildImage`:

```bash
./gradlew bootBuildImage --imageName=registry.example.com/device-service:1.0.0
```

Buildpacks take the executable archive and create an image following the buildpack lifecycle. This reduces the need to maintain a custom Dockerfile; you still need to configure the image name, registry credentials, Java runtime, environment, and appropriate port. Inspect the generated image before pushing.

Do not build images with only a single `latest` tag for every release. Use versions or immutable digests for rollback and to identify the exact running artifact.

## 10. Running Containers and Publishing Ports

TCP:

```bash
docker build -t device-service:1.0.0 .
docker run --rm \
  --name device-service \
  -e SPRING_RSOCKET_SERVER_TRANSPORT=tcp \
  -e SPRING_RSOCKET_SERVER_ADDRESS=0.0.0.0 \
  -e SPRING_RSOCKET_SERVER_PORT=7000 \
  -p 7000:7000 \
  device-service:1.0.0
```

WebSocket attached to WebFlux:

```bash
docker run --rm \
  --name realtime-gateway \
  -e SPRING_RSOCKET_SERVER_TRANSPORT=websocket \
  -e SPRING_RSOCKET_SERVER_MAPPING_PATH=/rsocket \
  -e SERVER_PORT=8080 \
  -p 8080:8080 \
  realtime-gateway:1.0.0
```

In Docker Compose, containers on the same network can call each other using the service name and container port. There is no need to publish to the host if communication is internal only.

## 11. Kubernetes Deployment for TCP

The Deployment declares the container port to describe the listener:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: device-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: device-service
  template:
    metadata:
      labels:
        app: device-service
    spec:
      containers:
        - name: app
          image: registry.example.com/device-service:1.0.0
          ports:
            - name: rsocket-tcp
              containerPort: 7000
              protocol: TCP
          env:
            - name: SPRING_RSOCKET_SERVER_TRANSPORT
              value: tcp
            - name: SPRING_RSOCKET_SERVER_ADDRESS
              value: 0.0.0.0
            - name: SPRING_RSOCKET_SERVER_PORT
              value: "7000"
```

Internal Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: device-service
spec:
  type: ClusterIP
  selector:
    app: device-service
  ports:
    - name: rsocket-tcp
      port: 7000
      targetPort: rsocket-tcp
      protocol: TCP
```

The internal Service DNS is typically `device-service` in the same namespace or `device-service.<namespace>.svc`. Clients connect to port `7000` of the Service; Kubernetes distributes new connections to ready pods. A long-lived RSocket connection typically remains pinned to the backend selected when the connection was established.

## 12. Kubernetes Service and Ingress for WebSocket

When RSocket WebSocket is attached to the WebFlux web server, the container listens on `8080` and path `/rsocket`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: realtime-gateway
spec:
  type: ClusterIP
  selector:
    app: realtime-gateway
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Example Ingress with a path prefix:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: realtime-gateway
spec:
  rules:
    - host: realtime.example.com
      http:
        paths:
          - path: /rsocket
            pathType: Prefix
            backend:
              service:
                name: realtime-gateway
                port:
                  number: 80
```

The Ingress controller must support WebSocket upgrade and be configured with timeouts long enough for realtime connections. Annotations and timeout configurations depend on the controller (NGINX, Traefik, cloud ingress, etc.); a standard Ingress manifest does not guarantee identical behavior across all controllers. Verify path rewrite, idle timeout, buffering, and TLS termination for the specific implementation.

## 13. Exposing a Port Does Not Mean the Listener Is Ready

A container can be in the running state while the RSocket server has not yet bound successfully or a required dependency is not ready. `EXPOSE`, `containerPort`, and the Service port only describe/configure the network path; they do not prove that handlers can process requests.

For a WebFlux app with an Actuator HTTP endpoint, health probes can be enabled:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
```

Kubernetes probes:

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
```

For a TCP-only server without an HTTP management listener, an HTTP probe on `8080` will not work. A TCP socket probe can be used to verify the port is listening, but it only verifies that the socket accepts connections, not that service dependencies or handlers are ready. If deep readiness is needed, implement a dedicated management endpoint or an appropriate health probe for the application.

Do not include every optional dependency in the liveness check. A database temporarily losing connectivity can cause readiness to become false so traffic stops arriving, but it should not necessarily make Kubernetes restart the process repeatedly.

## 14. TLS for TCP and WebSocket

In untrusted environments, protect the transport with TLS and verify certificates on the client.

- **TCP:** enable TLS directly for the RSocket server using the SSL configuration/SSL bundle supported by the Spring Boot version, or protect the link using a service mesh/network layer with mutual TLS.
- **WebSocket:** clients use `wss://`; TLS can terminate at the ingress/reverse proxy or at the web server. If the proxy forwards unencrypted internal HTTP, evaluate the trust boundary and hop-to-hop encryption requirements.
- **mTLS:** only enable client authentication once trust stores/certificates have been provisioned for the appropriate workloads; manage rotation and expiry.
- **Hostname verification:** the certificate SAN must match the hostname the client uses. Do not disable verification to fix certificate errors.

Example SSL bundle/SSL properties declarations depend on the Spring Boot version and certificate management method. Use secret mounts or a secret manager; do not commit private keys/passwords into `application.yml`, Dockerfiles, or image layers. When TLS terminates at a proxy, configure ingress and backend encryption according to environment policy.

## 15. Network Policy and Firewall

Expose only the required listeners:

| Transport | Port inside pod/container | Ingress Path |
|---|---:|---|
| TCP RSocket | `7000/TCP` | Permitted Service/LoadBalancer/TCP proxy |
| WebSocket over WebFlux | `8080/TCP` | HTTP(S) Ingress/reverse proxy to path `/rsocket` |
| Management HTTP (if separated) | e.g., `8081/TCP` | Monitoring/probe network only |

NetworkPolicy should allow callers/services from the appropriate namespace or workload identity to access the RSocket port. Do not open an RSocket TCP port to the Internet just because the application needs internal connectivity. For public WebSockets, restrict origin/host at the appropriate layer, and require authentication and rate/connection quotas.

## 16. Environment-Specific Configuration and Secrets

Do not hardcode production hosts, ports, credentials, or endpoints in the JAR. Use environment variables, Spring profiles, ConfigMaps, and Secrets/secret managers:

```yaml
spring:
  config:
    activate:
      on-profile: production
  rsocket:
    server:
      transport: tcp
      address: 0.0.0.0
      port: ${RSOCKET_PORT:7000}
```

Example environment variables:

```text
SPRING_PROFILES_ACTIVE=production
RSOCKET_PORT=7000
```

For Kubernetes, ConfigMaps are suitable for non-secret configuration; Secrets or an external secret manager are for credentials/certificates. Note that default Kubernetes Secrets are base64-encoded, not automatically securely encrypted at every layer; enable encryption at rest and restrict RBAC according to cluster policy.

## 17. Resource Limits and JVM in Containers

RSocket holds long-lived connections and streams, so memory depends on more than just in-flight requests. Account for heap, direct memory, Netty buffers, TLS buffers, scheduler queues, payload buffers, and concurrent connections.

Example Kubernetes resource limits:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
  limits:
    cpu: "2"
    memory: "1536Mi"
```

The JVM can use container-aware memory sizing, such as `-XX:MaxRAMPercentage=70`. Numbers must be measured under realistic load; do not set heap right up to the memory limit because the process also needs metaspace, code cache, thread stacks, and direct memory. Monitor connection counts, streams, pending payloads, direct buffers, and GC pauses as load increases.

Frame/payload limits and fragment sizes must match the client, transport, and memory budget. Do not raise frame limits just to avoid large payload errors; consider chunking, bounded buffers, and message size limits.

## 18. Graceful Shutdown and Rolling Deployment

RSocket connections can outlive typical HTTP requests. When deploying a new version, stop accepting new connections, give in-flight interactions time to finish, and close old connections in a controlled manner.

With a Spring Boot web server, graceful shutdown can be enabled:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

For a standalone RSocket server, verify that the lifecycle bean/server actually stops accepting new connections and disposes connections according to the implementation's behavior. Do not assume web server graceful shutdown configuration automatically drains every standalone RSocket listener.

Kubernetes should have `terminationGracePeriodSeconds` long enough for the drain duration. When a pod starts terminating, readiness should turn false so the Service stops selecting the pod for new connections; then wait for in-flight work up to a deadline before exiting the process. Clients must reconnect with backoff/jitter. Requests with side effects need idempotency; streams need business cursors if protocol resume is no longer available.

## 19. Verifying Endpoints After Deployment

Perform checks in order:

1. The container/pod is in the running state and not restart-looping.
2. Logs confirm the expected profile, transport, port, and mapping path.
3. The process binds to the right interface (`0.0.0.0` when external-to-container access is needed).
4. Docker published ports or Kubernetes Service `targetPort` point to the right listener.
5. NetworkPolicy/firewall allows the intended callers.
6. TCP clients connect to the right host/port or WebSocket clients connect to the right `ws(s)` URI/path.
7. SETUP/authentication succeeds.
8. Send a test request-response to a defined health/application route.
9. For WebSocket, verify proxy upgrade and idle timeout with a long-lived connection.
10. For rolling deployments, verify readiness, draining, and reconnecting do not cause a retry storm.

A TCP port check only proves a listener exists. A real RSocket interaction is needed to verify protocol, route, codec, and authentication.

## 20. Common Deployment Errors

| Symptom | Cause | Fix |
|---|---|---|
| Container runs but clients cannot connect | Server bound to `localhost` inside container | Bind to `0.0.0.0` or the appropriate interface |
| `Connection refused` | Wrong port, listener not started, or wrong Service `targetPort` | Check startup logs, container port, and Service |
| TCP works locally but fails on Kubernetes | Unexposed Service/NetworkPolicy or wrong DNS | Check Service selector, port, policy, and DNS |
| WebSocket handshake 404 | Wrong mapping path or Ingress rewrite | Align `/rsocket` across server, proxy, and client |
| WebSocket handshake 400/426 | Proxy does not forward Upgrade or required subprotocol | Configure WebSocket support on ingress/proxy |
| WebSocket drops after an idle period | Proxy/load balancer idle timeout | Align keepalive and timeouts across hops |
| HTTP Ingress cannot reach TCP RSocket | Ingress only routes HTTP(S) | Use TCP LoadBalancer/proxy or switch to WebSocket |
| Pod Ready but handlers not working | Probe only checks process/port | Use a readiness probe reflecting service readiness |
| Pod restarts under rising load | Memory limit too low; heap/direct buffers exceed budget | Measure memory, reduce buffers/connections, or adjust limits |
| Deployment cuts off streams | Pod terminated before draining | Readiness false, grace period, and client reconnect/resume |
| TLS handshake fails | Certificate/SAN/trust chain mismatch | Fix certificate and trust configuration; do not disable verification |

## 21. Packaging and Endpoint Exposure Workflow

1. Choose TCP, WebFlux-integrated WebSocket, or standalone WebSocket server.
2. Add `spring-boot-starter-rsocket`; add WebFlux if integrating WebSocket into a reactive web server.
3. Build the executable JAR with `bootJar` and test running it with environment configuration.
4. Build an OCI image via Dockerfile or `bootBuildImage`; run under a non-root user.
5. Externalize ports, profiles, certificates, and secrets.
6. For TCP, bind a dedicated port and expose via a TCP Service/LoadBalancer.
7. For WebSocket, expose the web port and path via a reverse proxy supporting Upgrade.
8. Configure readiness/liveness, resource limits, network policy, and TLS.
9. Design graceful shutdown, draining, reconnection, and business recovery.
10. Test with a real RSocket client after deployment, not just a port check.

## 22. Design Rules

1. Package the application as an executable JAR and an OCI image with an explicit version/digest.
2. Configure transport/port/path via environment, never hardcoding production endpoints.
3. TCP RSocket uses a dedicated port; WebFlux-integrated WebSocket uses the web port and mapping path.
4. Only use the web-server-attached WebSocket model when the app is reactive and the server is Reactor Netty.
5. Distinguish container `EXPOSE`, Docker published ports, and Kubernetes Service `targetPort`.
6. Use a TCP load balancer for TCP; use an ingress/reverse proxy with WebSocket upgrade for WebSocket.
7. Bind an interface reachable from the container network and restrict via network policy.
8. Protect the transport with TLS and manage certificates/secrets outside the image.
9. Use readiness to stop receiving new connections and drain before shutdown.
10. Verify with a real RSocket interaction after deployment and monitor the connection/stream lifecycle.

Proper packaging only produces a runnable process; proper endpoint exposure enables clients to locate and connect to the server. TCP needs a dedicated listener and TCP network path, whereas WebFlux-integrated WebSocket uses the web port with a mapping path and an upgrade-capable proxy. When port mapping, readiness, TLS, resource limits, and shutdown lifecycle are configured consistently, an RSocket application can be deployed and upgraded without depending on development machine settings.

## References

- [Spring Boot Reference — RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot Reference — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/)
- [Spring Boot Gradle Plugin — Building OCI images](https://docs.spring.io/spring-boot/gradle-plugin/packaging-oci-image.html)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
