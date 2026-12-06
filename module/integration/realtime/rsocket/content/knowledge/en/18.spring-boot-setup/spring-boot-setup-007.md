# Distinguishing the Standalone RSocket Port from the Application HTTP Port

A Spring Boot application can serve HTTP APIs and RSocket endpoints within the same process. However, the HTTP port and the RSocket port are not always the same. How they are exposed depends on the transport used by RSocket.

With RSocket over TCP, the application typically opens a separate TCP listener via `spring.rsocket.server.port`, alongside the web port configured by `server.port`. With RSocket over WebSocket, the RSocket endpoint is attached to the existing web server, sharing the HTTP port and distinguished by a WebSocket path.

Understanding these two models helps configure clients, firewalls, Docker, Kubernetes, reverse proxies, and deployment environments accurately.

## 1. Two Port Types in a Spring Boot Application

`server.port` is the port of the embedded web server Spring Boot uses to receive HTTP requests. For example, a REST controller may be reachable at `http://localhost:8080/api/orders`.

`spring.rsocket.server.port` is the listener port of the RSocket server when the transport is configured as TCP. RSocket clients connect directly to this host and port, such as `localhost:7000`.

| Property | Role | Example |
|---|---|---|
| `server.port` | HTTP/HTTPS port of the web server | `8080` |
| `spring.rsocket.server.transport` | Selects transport for the RSocket server | `tcp` or `websocket` |
| `spring.rsocket.server.port` | Dedicated TCP port of the RSocket server | `7000` |
| `spring.rsocket.server.mapping-path` | WebSocket endpoint path when using WebSocket transport | `/rsocket` |

`server.port` and `spring.rsocket.server.port` belong to two distinct listeners when RSocket runs over TCP. They can reside in the same application, but they must be opened and routed separately at the network layer.

## 2. TCP Model: HTTP and RSocket Use Two Independent Ports

When `spring.rsocket.server.transport=tcp` is configured, Spring Boot starts an RSocket TCP server on the port specified by `spring.rsocket.server.port`. The HTTP web server continues to use `server.port`.

Example configuration in `application.properties`:

~~~properties
# Web server receives REST APIs and HTTP requests
server.port=8080

# RSocket server opens a dedicated TCP listener
spring.rsocket.server.transport=tcp
spring.rsocket.server.port=7000
~~~

The architecture now has two entry points:

~~~mermaid
flowchart LR
    HC[HTTP client] -->|HTTP :8080| WEB[Spring Boot web server]
    RC[RSocket client] -->|TCP :7000| RS[RSocket TCP server]
    WEB --> APP[Business services]
    RS --> APP
~~~

For instance, the same business service can be invoked by two adapters:

- A REST controller receives HTTP requests on port 8080.
- An RSocket controller receives RSocket interactions on port 7000.

Both adapters can call shared services, repositories, and business logic. Sharing application code does not merge the two ports into one. HTTP clients still have to call the web server; RSocket clients still have to connect to the RSocket listener.

### Clients Connect to the Right Port

HTTP clients use the web server's URL:

~~~java
String url = "http://localhost:8080/api/orders";
~~~

RSocket clients use the RSocket server's host and TCP port:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .block();
~~~

If an RSocket client connects to port 8080, the connection may be rejected or receive invalid protocol bytes because that port expects HTTP. Likewise, sending an HTTP request to port 7000 will not cause the RSocket server to handle it as a REST endpoint.

### When to Use a Dedicated TCP Port?

This model fits when clients are backend services or Java applications that can open direct TCP connections to the server. It also fits when operations teams want to separate network policies, access controls, and scaling rules for realtime traffic from HTTP traffic.

In return, the infrastructure must allow TCP connections to the RSocket port. Firewalls, security groups, load balancers, Docker port mappings, and Kubernetes Services all need to declare this port if clients reside outside the corresponding network namespace.

## 3. WebSocket Model: RSocket Shares the Web Server Port

RSocket can also run over WebSocket. In the standard Spring Boot model, the WebSocket endpoint is registered on the existing web server. Therefore, HTTP and RSocket WebSocket can share `server.port`.

Example:

~~~properties
# Web server handles HTTP and WebSocket Upgrade
server.port=8080

# RSocket uses WebSocket transport
spring.rsocket.server.transport=websocket
spring.rsocket.server.mapping-path=/rsocket
~~~

HTTP clients can call REST endpoints such as `http://localhost:8080/api/orders`. RSocket clients use the WebSocket URI `ws://localhost:8080/rsocket`. Both share port 8080, while the path and handshake protocol let the web server distinguish requests.

~~~mermaid
flowchart TD
    H[HTTP client] -->|HTTP :8080 /api/orders| W[Spring Boot web server]
    R[RSocket client] -->|WebSocket Upgrade :8080 /rsocket| W
    W -->|REST route| REST[HTTP controller]
    W -->|RSocket WebSocket endpoint| RS[RSocket message handling]
    REST --> APP[Business services]
    RS --> APP
~~~

In this model, there is no need to open a separate RSocket TCP port. RSocket frames travel inside the WebSocket connection after HTTP Upgrade succeeds.

### Connecting a Client over WebSocket

~~~java
import java.net.URI;
import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester requester = RSocketRequester.builder()
    .connectWebSocket(URI.create("ws://localhost:8080/rsocket"))
    .block();
~~~

When deploying over HTTPS, use `wss://` and configure TLS on the web server:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .connectWebSocket(URI.create("wss://api.example.com/rsocket"))
    .block();
~~~

`/rsocket` is the mapping path of the WebSocket endpoint, not an RSocket business route. Routes such as `orders.status` are still sent inside payload metadata after the WebSocket is upgraded and the RSocket session is established.

## 4. Distinguishing Mapping Path from RSocket Route

These two concepts are easily confused when using WebSocket:

| Component | Example | Where Used | Meaning |
|---|---|---|---|
| WebSocket mapping path | `/rsocket` | HTTP handshake/Upgrade | Selects the WebSocket endpoint carrying RSocket |
| RSocket route | `orders.status` | RSocket frame metadata | Selects the business handler after the RSocket session is active |
| HTTP path | `/api/orders` | HTTP request | Selects the REST controller |

For example, a client connects to `ws://localhost:8080/rsocket` and then sends a request to route `orders.status`. `/rsocket` lets the web server pick the right WebSocket endpoint. Route `orders.status` lets the RSocket message handler select the business method.

Consequently, changing `spring.rsocket.server.mapping-path` requires updating the client's WebSocket connection URI and proxy configuration. Changing an `@MessageMapping` route requires updating the route metadata sent by clients, without necessarily changing the WebSocket URL.

## 5. Can Both TCP and WebSocket Be Enabled Simultaneously?

The `spring.rsocket.server.transport` property selects the transport for the RSocket server auto-configured by Spring Boot in the application context. Standard configuration chooses a single transport for that server:

- Choose `tcp` for a dedicated RSocket listener.
- Choose `websocket` to attach RSocket to the web server.

Do not specify two transport values in the same property or assume a single auto-configuration will open both listeners automatically. If a system needs both TCP for backends and WebSocket for browsers, consider:

1. Creating two separate applications or deployments, each using one transport.
2. Creating an additional RSocket server/transport via custom Java configuration, managing its lifecycle, port, codecs, and security separately.
3. Placing a gateway or adapter to accept WebSocket and forward to the RSocket TCP backend.

Which option fits depends on the Spring Boot version, web server type, and operational requirements. When manually configuring multiple listeners, ensure they do not bind the same port and properly close resources on application shutdown.

## 6. Port Configuration in Docker

When running an application in a container, the port inside the container and the port published to the host are two distinct concepts. In the dedicated TCP model, for example:

~~~properties
server.port=8080
spring.rsocket.server.transport=tcp
spring.rsocket.server.port=7000
~~~

The container must listen on both ports. When running Docker, publish them independently:

~~~bash
docker run --name order-service \
  -p 8080:8080 \
  -p 7000:7000 \
  order-service:latest
~~~

Mapping `8080:8080` forwards HTTP traffic from the host to the web server in the container. Mapping `7000:7000` forwards RSocket TCP traffic to the RSocket listener. If you only publish 8080, the REST API may work, while external RSocket clients outside the host cannot connect directly to port 7000.

In the WebSocket model, if RSocket shares web server port 8080, usually only the web port needs to be published:

~~~bash
docker run --name order-service \
  -p 8080:8080 \
  order-service:latest
~~~

Clients reach REST over HTTP and RSocket over WebSocket path `/rsocket` on the same port. Publishing a port alone does not configure host firewalls or cloud security groups; those network layers must still permit the required traffic.

## 7. Kubernetes Service Configuration

For standalone RSocket TCP, the Kubernetes Service must declare both HTTP and RSocket ports if clients outside the pod need to reach both:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: order-service
spec:
  selector:
    app: order-service
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
    - name: rsocket
      port: 7000
      targetPort: 7000
      protocol: TCP
  type: ClusterIP
~~~

Service port 80 routes to HTTP listener 8080 in the pod. Service port 7000 routes to RSocket TCP listener 7000. Backend services in the cluster can connect to the service DNS name and respective port.

For RSocket WebSocket sharing the web server, the Service only needs the HTTP port:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
    protocol: TCP
~~~

An Ingress or HTTP gateway can route to the same service and forward WebSocket Upgrades if configured to support them. For TCP RSocket, an appropriate TCP exposure mechanism is needed, such as Service type `LoadBalancer`, `NodePort`, or a TCP proxy; standard HTTP Ingresses do not automatically forward raw RSocket TCP.

## 8. Firewalls, Load Balancers, and Reverse Proxies

In the dedicated TCP model, infrastructure must allow TCP connections to the RSocket port. Check:

- The server binds to the right interface and port, not only loopback if clients live outside the container or host.
- Firewalls and security groups permit client sources to reach the RSocket port.
- Load balancers support TCP forwarding and long-lived connections.
- Health checks match the listener type; an HTTP health check does not substitute for verifying an RSocket session.

In the WebSocket model, reverse proxies must support HTTP Upgrade, forward required headers, and maintain bidirectional connections. Check idle timeouts, connection limits, TLS termination, and the `/rsocket` path.

Never assume a proxy tuned for short HTTP requests automatically works for long-lived realtime connections. Excessively short timeouts can close WebSocket connections when the application sends no data for a period.

## 9. Security for Both Port Models

For HTTP, TLS is usually configured on the web server or reverse proxy. For standalone RSocket TCP, configure TLS on the TCP listener when data traverses untrusted networks. The two listeners can have separate certificate, authentication, and firewall policies.

For RSocket WebSocket, use `wss://` to encrypt the WebSocket connection with the web server's TLS. If TLS terminates at a reverse proxy, evaluate securing the hop from the proxy to the application. Sharing the HTTP port does not mean RSocket is automatically authenticated or authorized.

In both models, the application must still authenticate peers and check route permissions. Never treat a successful TCP connection or WebSocket Upgrade as proof that a user is authorized to invoke business logic.

## 10. Diagnosing Wrong-Port Connection Failures

| Symptom | Common Cause | How to Check |
|---|---|---|
| REST API works, but RSocket TCP connection refused | `spring.rsocket.server.port` not enabled or not published | Check `tcp` transport, listener port, Docker/Kubernetes, and firewall |
| RSocket client connects to `server.port` and fails | Confused HTTP port with RSocket TCP port | Use `spring.rsocket.server.port` in `connectTcp(...)` |
| HTTP request sent to RSocket TCP port fails | That port does not serve HTTP | Send HTTP to `server.port` |
| WebSocket handshake returns 404 | Wrong mapping path or proxy not forwarding path | Check `mapping-path` and client URI |
| WebSocket handshake does not return 101 | Proxy, TLS, or Upgrade headers misconfigured | Check reverse proxy and web server |
| WebSocket connects, but route not found | Confused mapping path with RSocket route | Check route metadata and `@MessageMapping` |
| Works locally, but container unreachable | Bound only to loopback or port not published | Check bind address and port mappings |

An effective diagnostic workflow:

1. Identify whether RSocket uses TCP or WebSocket.
2. Read `server.port`, `spring.rsocket.server.transport`, `spring.rsocket.server.port`, or `mapping-path`.
3. Verify the listener is actually open on the expected address and port.
4. Confirm the client uses the right API: `connectTcp(host, port)` or `connectWebSocket(uri)`.
5. Check whether Docker, Kubernetes, firewalls, and proxies forward the right port/path.
6. Once the transport connects, inspect RSocket SETUP, metadata, and business routes.

## 11. Deployment Checklist by Environment

| Environment | HTTP | RSocket TCP | RSocket WebSocket |
|---|---|---|---|
| Local development | `localhost:8080` | `localhost:7000` | `ws://localhost:8080/rsocket` |
| Docker | Publish 8080 | Publish 7000 separately | Publish web port 8080 |
| Internal Kubernetes | Service HTTP port | Dedicated Service TCP port | Use HTTP Service port and mapping path |
| Behind reverse proxy | HTTP host/path | Dedicated TCP forwarding | WebSocket Upgrade over host/path |
| TLS | HTTPS | TLS over TCP transport | `wss://` |

Before release, ensure clients are configured with the target environment's address rather than hardcoding `localhost` in containers or clusters. Use environment variables or Spring profiles to switch hosts, ports, and URIs without modifying source code.

## 12. Conclusion

`server.port` configures the web server's HTTP port. When RSocket runs over TCP, `spring.rsocket.server.port` configures a dedicated TCP listener. When RSocket runs over WebSocket, the endpoint attaches to the web server and shares `server.port`, while `spring.rsocket.server.mapping-path` defines the Upgrade path.

Clearly separate transport host/port from WebSocket mapping path and RSocket business routes. Proper configuration across Spring Boot, clients, Docker, Kubernetes, and proxies avoids wrong-port connection failures and enables reliable realtime deployments.
