# TLS, mTLS, and Telemetry Receiver Authentication

Java/Spring Boot applications typically send traces, metrics, and logs to the OpenTelemetry Collector via OTLP. The Collector's receiver is a data ingestion point in the observability infrastructure; if the endpoint is unprotected, unauthorized parties can send forged telemetry, read or tamper with data in transit, exhaust resources, or inject sensitive data into storage systems.

TLS protects the connection and authenticates the server identity. Mutual TLS (mTLS) adds client certificate verification so the Collector accepts connections only from workloads or clients holding trusted certificates. Application-layer authentication such as Basic Auth, bearer tokens, or OIDC can add identity verification and authorization to send telemetry. These layers solve different problems and can be combined depending on the deployment model.

## 1. Three Protection Layers to Distinguish

- **TLS:** encrypts data in transit and lets clients verify the Collector using a server certificate.
- **mTLS:** both sides present certificates; the Collector verifies the client certificate against a configured CA.
- **Authentication:** verifies credentials or tokens at the application layer, typically through an authenticator extension attached to the receiver.

```mermaid
flowchart LR
    A[Java Agent / SDK] --> B[TLS handshake]
    B --> C{Server certificate valid?}
    C -->|Yes| D[Optional client certificate]
    D --> E{mTLS client trusted?}
    E -->|Yes| F[OTLP receiver authentication]
    F --> G{Token / credentials valid?}
    G -->|Yes| H[Collector pipeline]
    C -->|No| X[Reject connection]
    E -->|No| X
    G -->|No| X
```

TLS does not replace authentication. A client can connect securely to the Collector and still lack permission to send telemetry. Conversely, a bearer token sent over unencrypted HTTP does not protect the token or data from eavesdropping. Production should use TLS and an authentication policy suited to the trust boundary.

## 2. Protecting the OTLP Receiver with TLS

The OTLP receiver can expose gRPC and HTTP Protobuf endpoints. Configure TLS on the receiver so clients connect via `https` or gRPC TLS instead of plaintext.

Example Collector configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otelcol/tls/tls.crt
          key_file: /etc/otelcol/tls/tls.key
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otelcol/tls/tls.crt
          key_file: /etc/otelcol/tls/tls.key

processors:
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

`cert_file` points to the server certificate; `key_file` points to the matching private key. Both paths must exist on the Collector process filesystem and the Collector must have read permission. This example uses the `debug` exporter for verification; replace it with an appropriate backend exporter before production.

The gRPC and HTTP receivers can share a certificate if the endpoint DNS and certificate SAN match. If different hostnames are used, the certificate needs corresponding DNS SANs or separate certificates configured per endpoint as supported.

## 3. Server Certificates, CAs, and SANs

TLS clients verify server certificates using a trust store/CA and hostname. Certificates must:

- Be signed by a CA trusted by clients, or be a self-signed certificate securely distributed to trust stores.
- Be valid, unexpired, and include the full certificate chain required by clients.
- Include a Subject Alternative Name (SAN) matching the hostname the application connects to.
- Have appropriate key usage for server authentication.
- Have a protected private key never baked into application images.

For example, if an application connects to `otel-gateway.observability.svc`, the certificate needs that matching DNS SAN, or the exact DNS name the client uses. A Common Name alone should not be relied on as a substitute for SAN in modern TLS clients.

If clients call the endpoint by IP, the certificate must include the matching IP SAN. Avoid fixing hostname errors by disabling certificate verification; fix DNS or issue a certificate with the right name.

## 4. Configuring the Java Agent/SDK to Verify Server TLS

The Java Agent or SDK OTLP exporter needs the CA used to verify the Collector's certificate. Example with OTLP gRPC:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
```

With OTLP HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
```

`OTEL_EXPORTER_OTLP_CERTIFICATE` points to the CA/trust certificate the exporter uses to verify the server; it is not the client private key. Endpoint, protocol, and port must match the actual receiver. If separate per-signal endpoints are used, verify the URL/path rules of the exporter in use.

For a manually configured Java SDK instead of environment autoconfiguration, configure TLS on the OTLP exporter builder via your SDK version's API. Do not assume environment variables apply if the application builds exporters manually without autoconfiguration.

## 5. mTLS: Collector Verifying Client Certificates

In mTLS, the client verifies the server certificate and the Collector verifies the client certificate. The Collector needs a trusted CA to verify client certificates. On the OTLP receiver, `client_ca_file` points to the CA bundle used to validate client certificates.

Example:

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
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otelcol/tls/server.crt
          key_file: /etc/otelcol/tls/server.key
          client_ca_file: /etc/otelcol/client-ca/ca.crt
```

`client_ca_file` must contain the CA that signed the client certificates. Collector distributions/versions may differ in TLS options and client authentication behavior; check the schema of the running receiver and confirm that client certificates are actually required, checked, and rejected when invalid. Do not assume mTLS is enforced merely because a CA file exists.

In this model, issue separate certificates per workload or workload group per trust boundary. Avoid sharing one client private key across all applications if you need to revoke or distinguish individual workload identities.

## 6. Java Agent Sending Client Certificate and Private Key

The Java OTLP exporter supports configuration variables for client certificates on mTLS connections:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
```

The three files serve different roles:

- `collector-ca.crt`: CA used to verify the Collector's certificate.
- `client.crt`: client identity certificate sent to the Collector.
- `client.key`: private key proving the client owns that certificate.

Never put private keys into ConfigMaps, images, Git repositories, or logs. Mount keys from a Kubernetes Secret or secret manager, grant read access only to the application container, and set appropriate file permissions. Verify that the Java agent/SDK version supports the corresponding TLS variables.

## 7. Authentication at the Receiver Layer

TLS/mTLS verifies the connection and certificate identity. A receiver authenticator can additionally check credentials at the application layer. The OpenTelemetry Collector uses extensions as authenticators; the extension must be declared at top level, enabled in `service.extensions`, and referenced by the receiver under `auth`.

Example using the Basic Auth authenticator on the server:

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

exporters:
  debug:
    verbosity: basic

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

This example requires a Collector distribution that includes the `basicauth` extension and a receiver supporting authenticators. The `htpasswd` file stores user/password hashes in a format supported by the extension; never store plaintext passwords in YAML. Basic Auth should only be used over TLS because credentials are sent in the HTTP `Authorization` header and can be intercepted over unencrypted connections.

## 8. Sending Basic Auth from the Java Exporter

The Java OTLP exporter can send authentication headers via `OTEL_EXPORTER_OTLP_HEADERS`. Example:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_HEADERS=Authorization=Basic%20<base64-user-password>
```

`<base64-user-password>` is a placeholder for a securely provisioned `base64(username:password)` value. Base64 is not encryption; use only over TLS and never write real header values into logs or shell history. In production, store the header value in a Kubernetes Secret and inject it into containers via a Secret reference. Verify how your agent version's header parser handles commas, special characters, and URL encoding.

If using a bearer token, the header typically takes the form `Authorization=Bearer%20<token>`. Tokens should be issued by an identity provider or secret manager, have an appropriate audience/scope, and have a finite lifetime. Do not use non-expiring tokens or one shared unrevocable token across all workloads.

## 9. OIDC, Bearer Tokens, and Authenticator Extensions

For larger systems, Basic Auth may not satisfy identity lifecycle, rotation, and authorization needs. You can use an authenticator extension suited to your identity provider, such as verifying bearer tokens/JWTs or OIDC depending on components available in the Collector distribution.

Before selecting an extension, verify:

- The extension runs on the server/receiver side and supports the receiver protocol in use.
- How issuer, audience, signature, expiry, and claims are validated.
- How signing keys/JWKS are fetched and behavior when the identity provider is unavailable.
- How claims map to identities/attributes or policies.
- How client secrets or tokens are rotated.
- That the component exists in the Collector binary and the schema matches the version.

Do not copy an OIDC configuration example from a different extension for `authenticator` without verifying the schema. Extension names, fields, and token verification behavior depend on the component. Authentication also does not automatically create per-tenant authorization; if permissions by service/namespace/tenant are required, enforce policies at a gateway or appropriate receiver path.

## 10. Combining mTLS and an Authenticator

You can use mTLS to verify workload identity at the connection layer and an authenticator to verify tokens at the application layer. For example:

- Only workloads with certificates issued by the internal CA can connect.
- Among those workloads, only clients with a valid bearer token can send to the pipeline.
- A gateway can additionally inspect claims or tenants before forwarding telemetry.

Layering controls reduces the risk of credentials being used from untrusted environments. However, avoid deploying two uncoordinated mechanisms that make rotation difficult or create multiple failure points. Clearly define which identity is verified by TLS, which by tokens, and which system owns authorization.

If TLS terminates at an ingress/proxy before the Collector, the Collector may see connections from the proxy rather than the workload's original certificate. In that case, do not assume end-to-end mTLS still exists; redesign the trust boundary, use mTLS from proxy to Collector, or pass verified identity via a trusted authentication mechanism.

## 11. Kubernetes Secrets and Mounting Certificates

In Kubernetes, Collector server certificates/private keys can be stored in a TLS Secret:

```bash
kubectl create secret tls otel-receiver-tls \
  --cert=server.crt \
  --key=server.key \
  -n observability
```

Client CA and htpasswd/auth data can be stored in separate Secrets. When running the Collector under the Operator, configure volume mounts and Secret references according to the schema of the installed `OpenTelemetryCollector` version. Do not assume all PodSpec fields are permitted on the CR; check the CRD and mounting mechanisms supported by the Operator.

Secret management principles:

- Separate Secrets by purpose: server key, client CA, client key, and auth credentials.
- Restrict Secret read RBAC by namespace and ServiceAccount.
- Mount Secrets only into Pods/containers that need them.
- Never put private keys or tokens in ConfigMaps.
- Never commit Secret manifests containing real values into repositories.
- Enable encryption at rest for Kubernetes Secrets per cluster policy.
- Use an external secret manager if centralized rotation and auditing are needed.
- Verify file permissions, ownership, and readability by the Collector/Java process.

Kubernetes Secret volumes generally update when a Secret changes, but applications do not necessarily reload files automatically. Verify whether the Collector/agent supports certificate reload or requires a rollout/restart. Do not assume a newly mounted file means the TLS listener has loaded the new certificate.

## 12. Rotating Certificates and Tokens

Certificates expire. Rotate them before expiration to avoid interrupting telemetry. A safe rotation workflow typically includes:

1. Issue the new CA/certificate and verify chain/SAN/expiry.
2. Add the new CA to client or server trust bundles during a transition window.
3. Update server or client certificates via a controlled rollout.
4. Confirm new connections succeed from representative workloads.
5. Monitor handshake errors and export failures.
6. Remove the old CA/certificate after all clients/servers have migrated.
7. Revoke old credentials if there is exposure risk.

If both the CA and server certificate are replaced simultaneously before clients trust the new CA, all exporters may stop sending. If the old CA is removed too early, un-rolled-out workloads will lose connectivity. Use a trust overlap period when appropriate and maintain a rollback plan.

Tokens require similar rotation: issue a new token, allow an overlap window, roll out the Secret reference, verify exports, and then revoke the old token. Avoid logging tokens in events, logs, trace attributes, or exception messages.

## 13. Receiver TLS Differs from Exporter TLS

The Collector has two distinct TLS roles:

- **Receiver TLS:** the Collector is the server, accepting connections from Java Agents/SDKs or upstream Collectors. Configure server certificate, client CA for mTLS, and receiver authenticator.
- **Exporter TLS:** the Collector is the client, connecting to a telemetry backend or downstream Collector. Configure CA and client certificate if the backend requires mTLS.

Example exporter to a backend using its own CA:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.internal:4317
    tls:
      ca_file: /etc/otelcol/backend-ca/ca.crt
      cert_file: /etc/otelcol/backend-client/tls.crt
      key_file: /etc/otelcol/backend-client/tls.key
```

This is the client-side TLS configuration of a Collector exporter. It does not enable TLS on the receiver. If the Collector both receives OTLP and sends OTLP, configure receiver and exporter separately for their two distinct trust relationships.

## 14. Network Boundaries and Access Limits

Do not expose the OTLP receiver to the public Internet without a gateway and appropriate protection policies. Even with TLS/mTLS enabled, an endpoint can still be flooded by credentialed clients or misconfigured traffic.

Additional measures:

- Bind receivers only to needed interfaces; avoid listening on all interfaces unnecessarily.
- Use internal Kubernetes Services and NetworkPolicies to restrict which namespaces/pods can connect.
- Separate internal receivers from receivers ingesting from external networks if trust levels differ.
- Use an ingress/gateway with rate limiting, auth, and auditing if ingestion spans multiple networks.
- Limit Collector resources, request size, memory, and queues.
- Monitor connection counts, rejected requests, auth failures, and receiver errors.
- Do not treat IP allowlists as a replacement for TLS or workload authentication.

TLS protects confidentiality/integrity on the wire; NetworkPolicy restricts network paths; authentication verifies clients; authorization decides which data clients may send. Design should combine all four layers.

## 15. Verifying Connectivity and Certificates

Before debugging the application, check DNS, port, chain, and SAN from the same network namespace or an environment equivalent to the application Pod.

Example verifying the server certificate:

```bash
openssl s_client \
  -connect otel-gateway.observability.svc:4317 \
  -servername otel-gateway.observability.svc \
  -CAfile collector-ca.crt \
  -verify_return_error
```

With mTLS, add the client certificate/key:

```bash
openssl s_client \
  -connect otel-gateway.observability.svc:4317 \
  -servername otel-gateway.observability.svc \
  -CAfile collector-ca.crt \
  -cert client.crt \
  -key client.key \
  -verify_return_error
```

This command checks the TLS handshake and certificate verification; it does not confirm OTLP payloads, receiver authentication, or export pipelines work. After the handshake, send a test telemetry request using a compatible exporter/client and confirm the Collector receives the data.

## 16. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `x509: certificate signed by unknown authority` | Client does not trust CA or intermediate certificate is missing | Mount the proper CA bundle and verify chain |
| Hostname verification failed | SAN does not match endpoint DNS/IP | Use correct DNS or issue a certificate with matching SAN |
| Certificate expired / not yet valid | Certificate expired or clock skew | Rotate and verify time synchronization |
| TLS handshake failure | Incompatible protocol/cipher/certificate/key | Check server logs, TLS version, and key pair |
| mTLS reports missing client certificate | Client does not send cert or exporter lacks cert/key config | Configure client certificate/key and verify handshake |
| Client cert rejected | Client CA not trusted, wrong chain, or wrong EKU | Check `client_ca_file`, issuer, and certificate usage |
| HTTP 401/403 | Authenticator rejected token/credentials or policy denied | Check headers, expiry, issuer, audience, and auth logs |
| gRPC `Unauthenticated` | Auth header missing/invalid or extension not attached to receiver | Check receiver `auth.authenticator` and client headers |
| Connection succeeds but no telemetry | Wrong pipeline/receiver protocol or client exports to wrong endpoint | Check OTLP receiver, protocol, pipeline, and exporter |
| Pod cannot read key | Wrong Secret mount path or file permissions | Check volume mount and process permissions |
| Rotation breaks connectivity | Old CA removed before clients migrated or process did not reload | Use trust overlap and controlled rollout |
| Auth works via proxy but mTLS is no longer end-to-end | TLS terminated at ingress/proxy | Define trust boundary and protect proxy→Collector hop |

## 17. Production Checklist

- [ ] OTLP receiver is exposed only on required networks/interfaces.
- [ ] TLS server certificate is valid, with correct chain and SAN.
- [ ] Java Agent/SDK trusts the right CA and uses the matching endpoint hostname.
- [ ] mTLS is verified using client certificates issued by a trusted CA.
- [ ] Client certificates and private keys are stored in Secrets/secret managers.
- [ ] Receiver authenticator is declared, enabled in `service.extensions`, and referenced in `auth`.
- [ ] Basic Auth/bearer tokens are transmitted only over TLS and rotated.
- [ ] Authentication and authorization are designed separately per trust boundary.
- [ ] Receiver TLS and exporter TLS are configured independently.
- [ ] NetworkPolicy/gateway restricts sources allowed to send telemetry.
- [ ] No private keys/tokens stored in images, ConfigMaps, Git, or logs.
- [ ] Certificate/token rotation includes trust overlap and a rollback plan.
- [ ] Tested missing client certificate, wrong certificate, expired token, and wrong audience.
- [ ] Verified OTLP traces/metrics/logs end-to-end after securing the connection.
- [ ] Alerts configured for handshake errors, auth failures, export failures, and certificate expiry.

## 18. Design Principles

TLS protects the connection and authenticates the Collector; mTLS adds client certificate verification; receiver authenticators check tokens or credentials at the application layer. For Java/Spring Boot, configure OTLP endpoint/protocol and CA trust to match the receiver. When using mTLS, securely mount client certificate/private key and configure the Collector to trust the client CA. When using Basic Auth or bearer tokens, attach an authenticator extension to the receiver and send credentials over TLS.

Manage certificates, CAs, tokens, and private keys via Kubernetes Secrets or a secret manager; restrict network access and read permissions; plan rotations with an overlap window. Distinguish receiver TLS from exporter TLS because the Collector acts as a server at ingress and a client at egress. Test the handshake, client identity, receiver authentication, and telemetry flowing through the entire pipeline. This layered approach protects traces, metrics, and logs from applications to the Collector while maintaining operability and credential revocation capability.