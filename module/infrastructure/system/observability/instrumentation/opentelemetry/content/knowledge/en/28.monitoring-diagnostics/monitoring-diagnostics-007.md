# Distinguishing Endpoint, Protocol, TLS, and Authentication Errors

When a Java/Spring Boot application sends traces, metrics, or logs to the OpenTelemetry Collector, export failures often look identical on the surface: telemetry fails to appear in the backend. Yet the root cause can lie in several different layers: unreachable hostname/port, wrong OTLP protocol used by the client, failed TLS certificate verification, or receiver rejection of credentials. Fixing the wrong layer—such as increasing retries or changing sampling—will not resolve a connectivity error.

Effective diagnosis checks sequentially from endpoint and network, to OTLP protocol, TLS handshake, authentication, and only then pipeline and backend. Each layer has distinct error signatures and verification methods. This lesson focuses on connectivity from the Java Agent/OpenTelemetry SDK to the Collector; the same principles apply when one Collector forwards telemetry to another Collector.

## 1. Four Layers to Distinguish

| Layer | Question to Answer | Common Error Examples |
|---|---|---|
| Endpoint and network | Can the client reach the right hostname, IP, and port? | DNS resolution failure, connection refused, timeout, Service has no endpoints |
| Protocol | Do client and receiver both use OTLP gRPC or OTLP HTTP Protobuf? | gRPC sent to HTTP port, HTTP sent to gRPC port, wrong path or content type |
| TLS | Can both sides establish an encrypted connection and verify certificates? | Untrusted CA, SAN hostname mismatch, expired certificate, mTLS missing client cert |
| Authentication | Does the receiver accept the client's token/credentials? | HTTP 401/403, gRPC `Unauthenticated` or `PermissionDenied` |

```mermaid
flowchart TD
    A[Java Agent / SDK] --> B{Endpoint reachable?}
    B -->|No| X[DNS / port / network / Service]
    B -->|Yes| C{Protocol matches?}
    C -->|No| Y[gRPC vs HTTP / path / content type]
    C -->|Yes| D{TLS handshake valid?}
    D -->|No| Z[CA / SAN / expiry / client certificate]
    D -->|Yes| E{Authentication accepted?}
    E -->|No| U[Token / headers / authenticator / policy]
    E -->|Yes| F[Collector receiver and pipeline]
    F --> G[Exporter and backend]
```

A failure at a later layer can only occur after earlier layers succeed. For example, HTTP 401 typically indicates the client reached the HTTP server and passed TLS if HTTPS is used; investigate authentication rather than changing DNS.

## 2. Identifying the Actual Endpoint

The endpoint is the address the client uses to connect to the OTLP receiver. In Kubernetes, the endpoint is typically the Service DNS name and the port exposed by the Service, such as:

```text
otel-gateway.observability.svc:4317
otel-gateway.observability.svc:4318
```

Common default ports:

| OTLP Transport | Default Port | Protocol |
|---|---:|---|
| OTLP gRPC | 4317 | gRPC over HTTP/2 |
| OTLP HTTP Protobuf | 4318 | HTTP with Protobuf payload |

Ports can be changed in the Collector receiver and Kubernetes Service. Do not infer protocol solely from port numbers; verify the actual configuration across client, Service, and receiver.

Example Collector enabling both receivers:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      exporters: [otlp/backend]
```

If the receiver only enables `grpc`, an HTTP Protobuf client cannot send to that endpoint. Likewise, enabling the HTTP receiver does not make an HTTP port understand gRPC.

## 3. Configuring the Endpoint in Java Agent or SDK

The Java Agent supports configuring OTLP endpoints via environment variables. Example using gRPC:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway.observability.svc:4317
```

Example using HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway.observability.svc:4318
```

`OTEL_EXPORTER_OTLP_ENDPOINT` sets the general endpoint across signals. You can override individual signals with `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, or `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`; per-signal variables take higher precedence than the general variable when exporters support autoconfiguration.

If the application constructs OTLP exporters directly in Java SDK code, environment variables only apply if that code reads them. A programmatic exporter may use a different endpoint or protocol than the Java Agent. Identify which component owns the SDK/exporter before changing environment variables.

## 4. Path Rules for OTLP HTTP Endpoints

OTLP HTTP uses per-signal paths:

| Signal | Standard Path |
|---|---|
| Traces | `/v1/traces` |
| Metrics | `/v1/metrics` |
| Logs | `/v1/logs` |

When using the general `OTEL_EXPORTER_OTLP_ENDPOINT` with OTLP HTTP, the exporter treats the endpoint as a base URL and automatically appends the signal path. Example:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.example.internal:4318
```

The traces exporter sends to `/v1/traces`, metrics to `/v1/metrics`, and logs to `/v1/logs`.

When setting per-signal endpoints, the endpoint value is used as the full URL for that signal. Example:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://otel-gateway.example.internal:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=https://otel-gateway.example.internal:4318/v1/metrics
```

A common mistake is putting `/v1/traces` into the general endpoint, causing the exporter to append the signal path a second time. The result can become `/v1/traces/v1/traces`, causing the receiver/proxy to return 404. Check the actual path in gateway or Collector access logs.

## 5. Distinguishing DNS, Port, and Network Errors

Common signs:

| Sign | Likely Cause | Next Check |
|---|---|---|
| `UnknownHostException`, `no such host` | Wrong or unresolvable DNS name | Test DNS from inside the application Pod |
| `connection refused` | Host reachable, no listener on port, or wrong Service target | Check receiver bind, Service port/targetPort, and Pod readiness |
| `i/o timeout`, `context deadline exceeded` | NetworkPolicy, firewall, routing, or unresponsive endpoint | Check network path and endpoint slices |
| Connecting to `localhost` fails | Client runs in a different container | Use Service DNS or the proper sidecar address |
| Intermittent connectivity | Unready replicas, load balancer, rollout, or unstable network | Check endpoints, readiness, and restarts |

In Kubernetes, `localhost` inside a container refers to the Pod/container network namespace loopback. If the application and Collector are not in the same Pod/network namespace, `localhost:4317` usually points to the wrong place. Use Service DNS such as `otel-gateway.observability.svc` or an explicitly designed sidecar address.

Commands to test from the application environment or an equivalent debug Pod:

```bash
getent hosts otel-gateway.observability.svc
nslookup otel-gateway.observability.svc
nc -vz otel-gateway.observability.svc 4317
nc -vz otel-gateway.observability.svc 4318
```

Not every application image includes `getent`, `nslookup`, or `nc`. You can use an ephemeral debug container per cluster operational procedures. An open TCP port only proves a TCP connection can be established; it does not confirm OTLP protocol, TLS, or authentication.

## 6. Checking Kubernetes Service and Receiver Listener

In Kubernetes, inspect the Service and EndpointSlice:

```bash
kubectl get svc -n observability otel-gateway -o yaml
kubectl get endpointslices -n observability \
  -l kubernetes.io/service-name=otel-gateway
kubectl get pods -n observability -o wide
```

Verify:

- Does Service `port` match the port called by the client?
- Does `targetPort` point to the right receiver port inside the container?
- Do selectors match the Collector Pods?
- Does the EndpointSlice list Ready Pod addresses?
- Is the receiver bound to an interface reachable by the Service?
- Does any NetworkPolicy allow application Pods to reach that port?

If the Collector receiver only binds `127.0.0.1`, Services from other Pods normally cannot reach it. For traffic over the Pod network, receivers usually bind `0.0.0.0` or an appropriate interface protected by NetworkPolicy/firewalls. Never open receivers to every network without access controls.

## 7. Distinguishing OTLP gRPC and OTLP HTTP Protobuf

Both transports share the OTLP data model but differ in how data travels:

| Aspect | OTLP gRPC | OTLP HTTP Protobuf |
|---|---|---|
| Protocol | gRPC over HTTP/2 | HTTP request/response with Protobuf body |
| Default port | 4317 | 4318 |
| Path | OTLP service RPC method | `/v1/traces`, `/v1/metrics`, `/v1/logs` |
| Content | gRPC framing and metadata | Protobuf payload, typically `application/x-protobuf` |
| Proxy requirement | Requires end-to-end gRPC/HTTP2 support or proper proxying | Requires forwarding HTTP POST and body to the right path |
| Java protocol value | `grpc` | `http/protobuf` |

If a client uses `grpc` against an HTTP receiver port, you can get HTTP/2 errors, unexpected HTTP statuses, or protocol negotiation failures. If a client uses `http/protobuf` against a gRPC receiver, requests are not handled as OTLP HTTP.

Do not share one TCP port for both protocols unless a proxy/gateway is configured to differentiate and route accurately. The simpler approach is separate listeners/Service ports such as 4317 and 4318.

## 8. Signs of Protocol or Path Mismatch

| Sign | Possible Cause |
|---|---|
| HTTP 404 | Wrong path, duplicated path, or request hit the wrong HTTP service |
| HTTP 405 | Wrong HTTP method, e.g., GET instead of POST |
| HTTP 415 | Content-Type/payload incompatible with receiver/proxy |
| HTTP 400 | Malformed Protobuf body, invalid payload, or proxy altered request |
| HTTP 426 / HTTP2 negotiation error | Proxy requires another protocol or gRPC is not forwarded properly |
| gRPC `UNIMPLEMENTED` | Endpoint does not expose OTLP RPC service, wrong route/proxy, or wrong service |
| gRPC `UNAVAILABLE` immediately on connect | Listener/network/proxy not ready or connection closed |
| Log reports unexpected HTTP status when using gRPC | Client speaking gRPC to a non-gRPC endpoint |

A `curl GET /v1/traces` returning 404 or 405 is not enough to conclude the OTLP receiver is broken: OTLP HTTP export uses POST with a Protobuf body. Use a real OTLP client or integration test to verify the protocol. `curl` helps verify DNS/TLS/HTTP routing, but it is not a full test of OTLP export.

## 9. Checking HTTP Protobuf Endpoints

When using HTTP Protobuf, confirm:

1. Collector enables `protocols.http`.
2. Client sets `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`.
3. Endpoint points to the right HTTP receiver port.
4. Requests go to the right per-signal path.
5. Proxies do not strip or modify `Content-Type`, body, or path.
6. TLS/auth is properly configured if the endpoint uses HTTPS.

Client example:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
```

If only traces fail while metrics succeed, check per-signal endpoints, the `/v1/traces` path, and the dedicated traces exporter. Signal-specific endpoints can override the general endpoint; avoid assuming all three signals share the same value.

## 10. Checking gRPC and HTTP/2

OTLP gRPC requires HTTP/2. Some ingresses, reverse proxies, or service meshes may terminate HTTP/2 and forward upstream over HTTP/1.1 if misconfigured. That can cause gRPC handshakes or RPCs to fail even when the TCP port is open.

When using gRPC, verify:

- The proxy supports gRPC and HTTP/2 on the client-facing listener.
- Upstream communication to the Collector also supports gRPC/HTTP2.
- TLS ALPN negotiation selects `h2` when using gRPC over TLS.
- HTTP/2 idle timeouts and connection timeouts are not too short.
- Load balancers do not route gRPC requests to HTTP-only backends.
- The Collector receiver actually enables `grpc` on the port exposed by the Service.

If a proxy does not support gRPC end-to-end, consider using OTLP HTTP Protobuf or configuring an appropriate gateway. Do not switch only the client to HTTP while forgetting to enable the HTTP receiver and update ports/paths on the Collector.

## 11. TLS Handshake: Server Certificate Verification

When endpoints use HTTPS or gRPC TLS, the client verifies the server certificate. Common failures:

- Signing CA is not in the client's trust store.
- Intermediate certificate is missing from the chain.
- SAN does not match the hostname used by the client.
- Certificate is expired or not yet valid.
- System clock skew causes validity checks to fail.
- Client uses the wrong CA file or mounts the wrong path.

The Java Agent can specify a custom CA file:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
```

`OTEL_EXPORTER_OTLP_CERTIFICATE` is the CA/trust certificate to verify the server; it is not the client private key. The Collector's certificate must contain a SAN matching the endpoint hostname, e.g., `otel-gateway.observability.svc`.

Never fix errors by disabling certificate verification or enabling insecure TLS in production. Fix the trust chain, hostname, or certificate issuance.

## 12. Using OpenSSL to Verify TLS

Test TLS from the same network path as the application:

```bash
openssl s_client \
  -connect otel-gateway.observability.svc:4317 \
  -servername otel-gateway.observability.svc \
  -CAfile collector-ca.crt \
  -verify_return_error
```

Observe:

- Whether the full certificate chain is sent.
- Whether the Subject Alternative Name matches the hostname.
- Whether the certificate is within its validity window.
- Whether the verify return code succeeds.
- Whether TLS version and ALPN negotiation are appropriate.

To check TLS ALPN for gRPC over TLS, verify the negotiated protocol is `h2` if required by client/proxy. `openssl s_client` checks the handshake; it does not send OTLP requests or test receiver authentication.

## 13. Distinguishing Server TLS from mTLS Client Certificates

Server TLS verifies the Collector's identity; mTLS requires the client to present a certificate too. When the Collector requires a client certificate and the Java Agent does not send one, the handshake can fail before the receiver reads the OTLP request.

The Java Agent can be configured with:

```bash
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
```

On the Collector receiver, `client_ca_file` points to the CA used to verify client certificates:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt
```

Verify the client certificate is unexpired, has a valid chain, includes client authentication key usage, and its private key matches the certificate. Do not confuse `OTEL_EXPORTER_OTLP_CERTIFICATE` with `OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE`: one verifies the server, while the other is the client's identity.

## 14. TLS Error or Authentication Error?

Distinguish by timing and response type:

| Sign | Layer to Check |
|---|---|
| TLS handshake fail, `x509` error, unknown CA | Trust chain / CA / SAN / expiry |
| Server requests client certificate but client lacks one | mTLS client cert/key |
| HTTPS request receives 401 | TLS succeeded; receiver/auth gateway rejected credentials |
| HTTPS request receives 403 | Credentials may be valid yet lack permission / denied by policy |
| gRPC `UNAUTHENTICATED` | Missing or invalid auth metadata/token |
| gRPC `PERMISSION_DENIED` | Identity recognized yet not authorized to send |

Status codes can be altered by a proxy/gateway. Check response headers, Collector receiver logs, and gateway logs to identify which component returned the error. Do not assume every HTTPS error is a certificate error.

## 15. Authentication via Header or Token

If the Collector receiver uses an authenticator, the client must send headers in the proper format. With the Java Agent, you can use `OTEL_EXPORTER_OTLP_HEADERS` or per-signal variables if needed:

```bash
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<url-encoded-token>
```

The token value in the example is a placeholder; URL-encode special characters according to exporter header syntax. Never write real tokens into manifests, command history, or logs. In Kubernetes, read headers from a Secret and inject them via environment variables or mounted volumes safely.

With Basic Auth, headers may carry `Authorization: Basic ...`; Base64 is encoding, not encryption. Only send credentials over TLS. With OIDC/JWT, verify issuer, audience, expiry, signature, and claims required by the receiver authenticator.

If only one signal receives 401 while other signals succeed, check `OTEL_EXPORTER_OTLP_TRACES_HEADERS`, `...METRICS_HEADERS`, `...LOGS_HEADERS`, and per-signal endpoints. Signal-specific settings can override general settings.

## 16. Collector Receiver Authentication

A Collector receiver can reference an authenticator extension. Illustrative Basic Auth example:

```yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/otelcol/auth/htpasswd

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: basicauth/server
      http:
        endpoint: 0.0.0.0:4318
        auth:
          authenticator: basicauth/server

service:
  extensions: [basicauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      exporters: [debug]
    logs:
      receivers: [otlp]
      exporters: [debug]
```

This example requires a Collector distribution containing the `basicauth` extension and an OTLP receiver supporting authenticators. The `htpasswd` file must be mounted at the right path with read permissions. For bearer/OIDC, use the corresponding extension included in your binary and configure the exact schema/version; do not assume every Collector distribution includes the same extensions.

If clients receive 401, verify the authenticator is enabled in `service.extensions` and referenced in `receivers.otlp.protocols.<protocol>.auth`. If the receiver does not reference an authenticator, sending headers from the client does not automatically enable authentication on the Collector.

## 17. Checking Headers and Credentials Without Leaking Secrets

When investigating auth failures:

1. Confirm the exact header name, typically `Authorization`.
2. Confirm the right scheme: `Bearer` or `Basic`.
3. Verify the token is unexpired and has the right audience/issuer.
4. Confirm the header is sent to the right exporter endpoint and signal.
5. Verify the Collector receiver uses the expected authenticator extension.
6. Confirm the `htpasswd`/token file is mounted and readable by the process.
7. Cross-check request IDs or timestamps in gateway/Collector auth logs.

Never enable a log level that prints entire `Authorization` headers. If you need to verify presence, log only a boolean or redacted scheme name, never the token value. After rotating credentials, confirm both the application and Collector loaded the new values.

## 18. Error Classification Table by Message

| Message / Symptom | Likely Layer | What to Check First |
|---|---|---|
| `UnknownHostException` | Endpoint/DNS | Service name, namespace, DNS search path |
| `connection refused` | Endpoint/listener | Port, `targetPort`, receiver bind, and Pod readiness |
| `deadline exceeded` / timeout | Network or overload | NetworkPolicy, latency, queue, and Collector load |
| `UNAVAILABLE` | Network/gRPC service | HTTP/2, proxy, listener, rollout, and connectivity |
| HTTP 404 | Protocol/path | OTLP HTTP path, base endpoint, and signal-specific endpoint |
| HTTP 405 | HTTP method | OTLP export must use POST; check client/proxy |
| HTTP 415 | Content type | Protobuf content type and proxy transformation |
| `x509: certificate signed by unknown authority` | TLS trust | CA bundle and certificate chain |
| `certificate is valid for ..., not ...` | TLS hostname | Endpoint hostname and SAN |
| `certificate has expired` | TLS lifecycle | Expiry, rotation, and clock |
| `bad certificate` / client cert required | mTLS | Client cert/key, CA, and certificate usage |
| HTTP 401 | Authentication | Authorization header, token, `htpasswd`/authenticator |
| HTTP 403 | Authorization | Scope/claim/policy and identity mapping |
| gRPC `UNAUTHENTICATED` | Authentication | Auth metadata and token validity |
| gRPC `PERMISSION_DENIED` | Authorization | Send permissions, tenant/claim, and gateway policy |
| Export succeeds yet backend shows no data | Pipeline/exporter/backend | Processor/filter, exporter errors, ingest, and query |

Error messages are clues, not absolute proof. A reverse proxy may return 404/401 instead of the Collector; identify which component generated the response using access logs and server logs.

## 19. Diagnostic Procedure from Client to Backend

Proceed sequentially to avoid changing multiple variables at once:

1. **Record client config:** service name, general endpoint, per-signal endpoints, protocol, port, TLS files, and auth headers (record variable names only, never secrets).
2. **Test DNS:** resolve the exact hostname from inside the application Pod.
3. **Test TCP:** connect to the exact port; reconcile Service/EndpointSlice/receiver listener.
4. **Verify protocol:** gRPC to gRPC receiver or HTTP Protobuf to HTTP receiver; verify paths and HTTP/2.
5. **Verify TLS:** CA, chain, SAN, expiry, clock, and ALPN if using gRPC TLS.
6. **Verify mTLS:** client cert/key and Collector-side CA if the server requires client certificates.
7. **Verify authentication:** scheme/header/token/issuer/audience/extension and authorization policy.
8. **Send test telemetry:** use the actual OTLP exporter/client, signal, and protocol.
9. **Inspect Collector receiver/pipeline:** check internal logs/metrics or debug exporter in an investigation environment.
10. **Inspect exporter/backend:** retries, queues, outbound TLS/auth, and backend ingest/query.

After each step, change only one configuration group. Changing endpoint, protocol, TLS, and tokens simultaneously makes it very difficult to know which change fixed the issue or introduced a new error.

## 20. Example: Java Agent Sending HTTP Protobuf over TLS

Suppose Collector Service `otel-gateway.observability.svc` receives OTLP HTTP on 4318, requiring TLS and a bearer token. The Java Agent can be configured as:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer%20<url-encoded-token>
```

Corresponding checks on the Collector:

- OTLP receiver enables `protocols.http` and listens on port 4318.
- Receiver TLS uses a server certificate with SAN `otel-gateway.observability.svc`.
- Collector trust/authenticator is configured for bearer tokens according to the active extension.
- Kubernetes Service maps port 4318 to the right container `targetPort`.
- NetworkPolicy allows application Pods to connect.
- Token has valid issuer, audience, and expiry.

With the general endpoint, the exporter appends `/v1/traces`, `/v1/metrics`, or `/v1/logs` automatically. If using per-signal endpoints, provide the full path. Tokens and CA files must be mounted securely; never put real tokens into example YAML or logs.

## 21. Example: Java Agent Sending gRPC over mTLS

Suppose the Collector enables OTLP gRPC on 4317, requires client certificates, and uses an internal CA. Java Agent:

```bash
OTEL_SERVICE_NAME=inventory-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
```

Collector receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt
```

If the handshake fails before a gRPC status is returned, check certificate/key and trust chain. If TLS succeeds yet `UNAUTHENTICATED` is returned, also inspect the receiver authenticator if the pipeline requires a token in addition to mTLS. mTLS verifies client certificates; it does not automatically replace every authorization policy in the system.

## 22. When One Signal Fails While Others Succeed

Traces, metrics, and logs can share an endpoint while still having separate per-signal settings. When only one signal fails:

- Check per-signal endpoints, protocols, and headers.
- Confirm the Collector has a pipeline for that signal.
- Confirm the receiver supports that signal and the matching exporter component exists.
- Check whether sampling/filtering applies only to traces or metric/log processors.
- Check dedicated exporter/backend endpoints for that signal.
- Check whether auth policies enforce different permissions per route/signal.

For example, traces working while logs return 404 can stem from a wrong path in `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` or a Collector lacking a logs pipeline. Do not change the general endpoint before checking whether signal-specific variables are overriding it.

## 23. Common Configuration Mistakes

| Misconfiguration | Consequence | Fix |
|---|---|---|
| `grpc` sent to HTTP port 4318 | Protocol negotiation fails | Switch client to HTTP Protobuf or use gRPC port 4317 |
| `http/protobuf` sent to gRPC port 4317 | Request not processed as OTLP HTTP | Use HTTP receiver port or switch protocol |
| General endpoint includes `/v1/traces` | Signal path may be appended twice | Use base URL for general endpoint |
| Signal-specific traces endpoint missing `/v1/traces` | Request hits wrong path | Use full signal endpoint |
| `localhost` points to wrong container | Connects to wrong loopback namespace | Use Service DNS or sidecar address |
| CA file contains client certificate instead of CA | Server verification fails | Mount the proper CA trust bundle |
| `client_ca_file` used as server cert | Receiver TLS fails to initialize properly | Use server cert/key and client CA in their proper roles |
| TLS enabled yet missing header/token | Receiver returns 401/Unauthenticated | Configure authenticator and client header |
| Valid token yet wrong audience | Authenticator rejects request | Issue token with matching audience |
| Credentials stored in ConfigMap | Secret exposure | Move to Kubernetes Secret / secret manager |
| Proxy downgrades gRPC HTTP/2 | RPC fails despite open TCP | Enable end-to-end gRPC/HTTP2 or use HTTP Protobuf |

## 24. Production Checklist

- [ ] Verified hostname, namespace, port, and Service `targetPort`.
- [ ] Tested DNS and TCP connectivity from the application's network path.
- [ ] Configured matching OTLP gRPC or HTTP Protobuf across client and receiver.
- [ ] General HTTP endpoint is a base URL; per-signal endpoints include full paths.
- [ ] Proxies support HTTP/2 when using gRPC.
- [ ] TLS server certificate has a valid chain, matching SAN, and is unexpired.
- [ ] Java Agent/SDK trusts the right CA; verification is never disabled in production.
- [ ] mTLS client cert/key and client CA are configured properly if required.
- [ ] Receiver authenticator is declared, enabled, and referenced properly.
- [ ] Bearer/Basic credentials are sent over TLS and sourced from a Secret.
- [ ] Tokens carry appropriate issuer, audience, expiry, and scope.
- [ ] Per-signal endpoints/protocols/headers do not mis-override general config.
- [ ] Logs/metrics exist to distinguish receiver, exporter, and backend failures.
- [ ] Tested one trace, metric, and log with production-like protocol/credentials.
- [ ] Certificate/token rotation process and expiry alerts are in place.

## 25. Design Principles

Classify errors in order: endpoint/network, protocol, TLS/mTLS, then authentication/authorization. A proper endpoint requires matching hostname, port, Service, and listener; protocol must agree between client and receiver; OTLP HTTP needs exact signal paths while gRPC requires HTTP/2; TLS requires valid CA, SAN, and validity period; mTLS requires client certificate/key; receiver authentication requires proper headers/tokens and authenticator setup.

With Java/Spring Boot, record endpoint/protocol variables and per-signal settings, test from inside the target Pod/network namespace, and verify each layer before looking at pipelines. Do not rely on `curl GET` to conclude OTLP HTTP export is broken, do not disable TLS verification to bypass certificate issues, and never log secrets. Once connectivity succeeds, proceed to inspect receivers, processors, exporters, and the backend to confirm telemetry is actually stored. Layered diagnosis finds the true cause and avoids unrelated configuration edits.
