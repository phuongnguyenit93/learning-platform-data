# TLS, mTLS, Headers, and Authentication Credentials

Java/Spring Boot applications send traces, metrics, and logs to the OpenTelemetry Collector over OTLP. Telemetry data may contain internal service names, routes, errors, runtime details, and certain business attributes. If the connection is unprotected, data can be read or modified in transit; if the Collector does not authenticate senders, an unauthorized workload could push forged data or increase ingest load.

TLS protects the transport channel and authenticates the server the application connects to. Mutual TLS (mTLS) adds client-side certificate authentication so the Collector can verify the sending workload. Headers can carry bearer tokens, API keys, or tenant routing metadata; they must be sent over TLS and managed as secrets. These mechanisms address different parts of the trust boundary, so configuration must be aligned across the Java Agent, Collector receivers, and Collector exporters to backends.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the exporter is where telemetry leaves the Java/Spring Boot process. Configuring TLS, mTLS, headers, and authentication credentials ensures traces, metrics, and logs are sent securely to the Collector or OTLP endpoint in your deployment environment.

## 1. Distinguishing TLS, mTLS, and headers

| Mechanism | Who is authenticated? | Primary purpose | Configuration components |
|---|---|---|---|
| One-way TLS | Client authenticates server via server certificate | Channel encryption, preventing endpoint spoofing | Java exporter trusts CA; Collector holds server certificate |
| mTLS | Client authenticates server and server authenticates client | Verify both ends of the connection | Mutual CA trust, server certificate, and client certificate/key |
| Authorization header | Server verifies credentials sent by client | Application-layer authentication/authorization | Java exporter headers and verification mechanism on Collector/gateway |
| Routing header | Backend/gateway identifies tenant or ingest route | Telemetry routing | Header allowlist and policies at gateway/Collector |

TLS alone does not determine which applications are allowed to send telemetry; it primarily authenticates the server endpoint and protects data in transit. mTLS additionally verifies the client certificate, though you still need policies mapping certificate identities to workloads/permissions. Bearer tokens or API keys can supply application-layer identity/authorization. Both mTLS and tokens can be combined when you need to authenticate both the workload and specific access rights.

## 2. How does TLS protect an OTLP connection?

When a Java exporter connects to a Collector over HTTPS or TLS-enabled gRPC:

1. The client connects to the Collector's hostname and port.
2. The Collector sends its server certificate and associated certificate chain.
3. The Java runtime/exporter verifies the signature, validity period, CA chain, and hostname/SAN.
4. Both sides negotiate a supported cipher suite and TLS version.
5. Once the handshake succeeds, OTLP payloads are encrypted over the channel.

The application must trust the CA that signed the server certificate. When using a private CA, provide the CA certificate to the exporter or the appropriate trust store. Never disable certificate verification just to make connections succeed.

The server certificate must have a Subject Alternative Name (SAN) matching the hostname used by the application. For instance, if the endpoint is `otel-collector.observability.svc`, the certificate needs a corresponding DNS SAN. Connecting by IP when the certificate only lists a DNS SAN can fail hostname verification.

## 3. Configuring TLS for the OpenTelemetry Java Agent

The Java Agent supports configuring OTLP exporters via environment variables. With OTLP gRPC, an example using an HTTPS endpoint and an internal CA:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.pem
```

`OTEL_EXPORTER_OTLP_CERTIFICATE` points to the CA certificate or certificate bundle that the exporter uses to verify the Collector. Never put the server's private key in this variable. If the system uses a public CA already present in the default trust store, specifying a separate CA file may not be necessary.

With OTLP/HTTP protobuf, the endpoint typically uses port 4318:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.pem
```

When using a shared endpoint with OTLP/HTTP, the exporter automatically appends per-signal paths such as `/v1/traces`, `/v1/metrics`, and `/v1/logs`. When setting dedicated per-signal endpoints, provide full URLs with the exact paths expected by the receiver.

Configuration variable names and exporter capabilities depend on the Java Agent/SDK version. Use the same tested BOM or agent distribution version, and verify supported TLS options in your running release.

## 4. mTLS: authenticating both the Java application and Collector

In mTLS, the Collector presents a server certificate for the application to verify, and the application sends a client certificate for the Collector to verify. Both certificates are typically signed by a CA managed specifically for the workload or environment.

The Java Agent needs the CA to verify the Collector and a client certificate/private key pair to prove the application's identity:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.pem
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/checkout-client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/checkout-client.key
```

Certificate and key files must form a valid pair, be within their validity window, and include Extended Key Usage appropriate for client authentication. The private key needs minimal read permissions restricted to the JVM process. Never package private keys into source repositories or Docker image layers.

mTLS only verifies the certificate chain and cryptographic identity at the TLS layer. The Collector or gateway still needs policies deciding which certificate subjects/SANs may send traces, metrics, or logs to which pipelines. If any valid client certificate is allowed to push into the same receiver, consider the risk of one workload spoofing Resource attributes of another workload.

## 5. Enabling TLS and mTLS on the Collector receiver

The OTLP receiver must provide a server certificate and private key to accept TLS connections. With mTLS, the receiver also needs the CA used to verify client certificates and must be configured to enforce client authentication according to the deployed Collector version.

Example TLS configuration for OTLP gRPC and HTTP receivers:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/tls/collector-server.crt
          key_file: /etc/otel/tls/collector-server.key
          client_ca_file: /etc/otel/tls/workload-client-ca.crt
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/tls/collector-server.crt
          key_file: /etc/otel/tls/collector-server.key
          client_ca_file: /etc/otel/tls/workload-client-ca.crt
```

This configuration illustrates the certificate and CA fields. To enforce mTLS, check the `client_auth`/client authentication policy supported by your exact Collector version and set the mode requiring and verifying client certificates; merely declaring a CA file should not be taken as proof that the receiver enforces mTLS. Validate the config against the actual binary/distribution before deployment.

Do not mount the server private key into every application workload. Only the Collector receiver needs the server key; applications only need the CA trust and, when using mTLS, their own workload client key.

## 6. Headers for OTLP authentication and routing

OTLP headers can carry bearer tokens, API keys, or tenant metadata. With the Java Agent, you can set a shared header across all signals:

```bash
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer ${OTEL_INGEST_TOKEN}"
```

Or configure headers separately for traces, metrics, and logs when each pipeline has different credentials or ingest routes:

```bash
OTEL_EXPORTER_OTLP_TRACES_HEADERS="Authorization=Bearer ${OTEL_TRACES_TOKEN}"
OTEL_EXPORTER_OTLP_METRICS_HEADERS="Authorization=Bearer ${OTEL_METRICS_TOKEN}"
OTEL_EXPORTER_OTLP_LOGS_HEADERS="Authorization=Bearer ${OTEL_LOGS_TOKEN}"
```

Header values must follow the `key=value` format supported by your OTLP exporter version. When passing multiple headers, separate them per exporter syntax; avoid commas in values unless escaped according to exporter rules. Some gateways require `x-tenant-id`, `x-api-key`, or other routing headers; send only the fields required by the endpoint.

Headers do not replace TLS. A bearer token sent over plaintext HTTP can be intercepted in transit. Likewise, never put tokens into Resource attributes, span attributes, log bodies, baggage, or command output.

## 7. Verifying headers on the Collector or gateway side

The application only sends headers; a receiving component must verify them. This component can be an API gateway, ingress, service mesh, or a Collector receiver configured with an authenticator.

Questions to answer:

- Which system issued the token, and does its audience match the OTLP endpoint?
- Which component verifies the token's signature, issuer, expiration, and scopes?
- Which signals and tenants is the token authorized to send?
- When a token expires or is revoked, what status does the OTLP request receive?
- Are request rates and payload sizes limited per workload/tenant?
- Does the Collector trust client-declared Resource attributes, or should they be enriched/overwritten from the authenticated identity?

If using a Collector authenticator extension, enable the extension in `service.extensions` and reference it from the receiver as documented by that extension. Do not assume every Collector distribution includes the same authenticators; verify component availability in the deployed binary.

## 8. Combining mTLS and bearer tokens

mTLS and bearer tokens can complement each other:

- mTLS authenticates the workload at the connection layer.
- A bearer token identifies access rights or tenant at the application layer.
- The Collector/gateway maps both identities to ingest policies.

For example, in a cluster with multiple namespaces: the certificate confirms the pod belongs to a managed workload; the token identifies the tenant or permission to send logs. This enables finer-grained authorization than relying on network location alone.

Do not deploy both mechanisms without a clear purpose. Every credential needs an owner, expiration, rotation procedure, revocation mechanism, and audit logging. If a token is already bound to workload identity, evaluate whether mTLS still provides a necessary additional layer of defense.

## 9. TLS on the Collector-to-backend hop

Connections to secure are not limited to the Java application-to-Collector hop. The Collector may forward OTLP to trace, metrics, or logs backends across a different trust boundary. Each exporter needs CA trust and credentials appropriate for its target backend.

Example OTLP exporter configuration in the Collector with TLS:

```yaml
exporters:
  otlp/traces:
    endpoint: traces-backend.observability.svc:4317
    tls:
      ca_file: /etc/otel/backend-certs/backend-ca.pem

  otlp/metrics:
    endpoint: metrics-backend.observability.svc:4317
    tls:
      ca_file: /etc/otel/backend-certs/backend-ca.pem
```

If the backend requires mTLS, additionally configure the client certificate and private key on the exporter according to the TLS schema of your Collector version. If the backend requires tokens, configure the authenticator/headers on the exporter using supported components. Do not share a single client certificate or token across all backends if they have different trust domains and permissions.

TLS between the application and the Collector does not automatically protect the Collector-to-backend connection. Each hop requires its own transport security configuration.

## 10. Separating credentials by signal and environment

Traces, metrics, and logs may pass through the same Collector yet require different permissions. Logs may contain more sensitive data; metrics may need tenant routing; traces may have distinct retention policies. If the system requires separate permissions, use dedicated endpoints/headers or identities per signal.

A configuration matrix helps operations teams verify alignment:

| Signal | Endpoint | Credential | Least-privilege permissions |
|---|---|---|---|
| Traces | Trace gateway or OTLP receiver | Trace client cert/token | Ingest traces only for permitted workloads |
| Metrics | Metrics gateway or OTLP receiver | Metrics client cert/token | Ingest authorized metrics only |
| Logs | Logs gateway or OTLP receiver | Logs client cert/token | Ingest logs only; apply stricter data controls |

Splitting endpoints is not mandatory if the Collector enforces proper routing and authorization policies. What matters is avoiding over-privileged credentials and not trusting client-supplied tenant IDs without verification.

## 11. Managing certificates and private keys

Certificates expire and private keys must be protected. An operational workflow should include:

1. Issue certificates from a managed CA.
2. Set SANs matching actual hostnames/identities.
3. Verify expiration dates, CA chains, and Extended Key Usage.
4. Store private keys in a secret manager or protected Kubernetes Secret.
5. Mount secrets into the right containers with minimal file permissions.
6. Monitor expiration dates and alert before certificates expire.
7. Rotate certificates ahead of expiration and confirm new connections succeed.
8. Revoke old certificates once cutover is complete.

During CA rotation, a transition window trusting both the old CA and new CA may be required to avoid disruption. Remove the old CA only after all clients and servers have switched to new certificates. Avoid rotating CAs and client certificates simultaneously without a rollback plan.

## 12. Managing secrets in Docker and Kubernetes

Never write tokens or private keys directly in Dockerfiles, image layers, Git, ConfigMaps, or public manifests. In Kubernetes, mount certificates/keys from a Secret or Secret Store CSI; mount them only into containers that need those credentials.

Example mounting a Secret containing the CA and client identity:

```yaml
spec:
  containers:
    - name: checkout-api
      env:
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: https://otel-collector.observability.svc:4317
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: grpc
        - name: OTEL_EXPORTER_OTLP_CERTIFICATE
          value: /var/run/otel-certs/ca.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE
          value: /var/run/otel-certs/tls.crt
        - name: OTEL_EXPORTER_OTLP_CLIENT_KEY
          value: /var/run/otel-certs/tls.key
      volumeMounts:
        - name: otel-client-identity
          mountPath: /var/run/otel-certs
          readOnly: true
  volumes:
    - name: otel-client-identity
      secret:
        secretName: checkout-otel-client-identity
```

This example assumes the Secret contains `ca.crt`, `tls.crt`, and `tls.key`. When using tokens, mount them from a Secret and inject them into exporter headers via a platform-supported secret injection mechanism. Avoid rendering tokens as plaintext values in Helm output or log pipelines.

## 13. Rotating tokens and certificates

Static credentials set via environment variables are typically read at exporter initialization. Do not assume the Java Agent automatically reloads tokens when a Secret file changes or refreshes OAuth tokens on its own. Certificate reloading capabilities also depend on the exporter and integration version.

A safe rotation procedure:

1. Issue the new credential while the old credential remains valid.
2. Update the Collector/gateway to accept the new credential.
3. Update the workload or secret volume.
4. Reload/restart the component in a supported manner so the exporter picks up the new credential.
5. Verify OTLP exports succeed and the old credential is no longer used.
6. Revoke the old credential.

For workloads requiring zero-downtime rotation, use a secret provider and authentication extension that support refresh. Test the actual behavior of the Java exporter and Collector; do not rely solely on a file changing on disk to conclude a TLS session or exporter has loaded a new certificate.

## 14. Distinguishing TLS, mTLS, and header errors

Failures can occur at different stages:

| Symptom | Stage | Common cause | Check |
|---|---|---|---|
| `PKIX path building failed` | Server certificate verification | Missing CA or incomplete trust chain | Check CA bundle and certificate chain |
| Hostname/SAN mismatch | Server identity verification | Endpoint uses a hostname absent from SAN | Use matching DNS name or issue cert with proper SAN |
| Certificate expired | TLS handshake | Expired certificate or clock skew | Check validity period and time synchronization |
| `bad certificate` / handshake failure | mTLS | Client cert not trusted by CA, mismatched key, or wrong EKU | Check client chain, key pair, and `clientAuth` EKU |
| `401 Unauthorized` | HTTP/application authentication | Missing, expired, or wrong issuer/audience token | Check auth policy and headers |
| `403 Forbidden` | Authorization | Valid identity but missing permission/tenant | Check policies and identity mapping |
| `404` on OTLP/HTTP | Routing/protocol | Wrong `/v1/traces`, `/v1/metrics`, or `/v1/logs` path | Check shared/per-signal endpoints |
| `UNAVAILABLE` or connection refused | Connectivity | Wrong host/port, DNS, or receiver not listening | Check network and Collector health |
| Export fails after rotation | Credential reload | Exporter still holds old credential | Verify reload/restart and secret mount |

TLS handshake errors usually occur before the OTLP request is processed. By contrast, `401`/`403` indicates the connection progressed far enough to receive an HTTP/gateway response; investigate authentication/authorization instead of changing CAs randomly.

## 15. Verifying connections and certificates

Before debugging the exporter, confirm the endpoint is reachable from the application's actual network namespace. Check DNS, ports, certificate chains, SANs, and expiration dates. You can use TLS tools from the operational environment to inspect certificates; never send private keys or tokens into diagnostic commands or tickets.

With Java, if the exporter uses a separate CA file, verify the path exists inside the container and the process has read permissions. Host paths do not necessarily exist inside containers. With mTLS, verify that the client certificate and private key are mounted from the same secret version.

Enable TLS debug or Java SSL debug logging only for short-term diagnostics. Output can contain internal hostnames, certificate metadata, and connection details; treat it as sensitive operational logging.

## 16. Common misconfigurations

| Mistake | Consequence | Fix |
|---|---|---|
| Using `http://` to a receiver requiring TLS | Handshake/protocol failure | Use `https://` or gRPC TLS matching the endpoint |
| Disabling certificate verification to bypass errors | Loses server authentication, vulnerable to MITM | Install proper CA and hostname/SAN |
| Configuring client certificate without CA trust | Client cannot verify Collector | Configure CA certificate on the exporter |
| Providing client CA on Collector without enforcing client auth | Receiver may still permit clients without certificates | Set policy requiring and verifying client certificates |
| Sending bearer tokens over plaintext | Credentials can be intercepted | Use TLS/mTLS |
| Putting tokens into Resource or logs | Secrets exported to telemetry backend | Place tokens only in secret/header transport config |
| Sharing one certificate/key across all workloads | Difficult individual revocation and larger blast radius | Separate identities per workload or permission group |
| Certificate SAN does not match endpoint | TLS hostname verification fails | Use matching hostname or issue an appropriate certificate |
| Failing to rotate certificates before expiry | Exports stop abruptly when cert expires | Monitor expiration and rotation |
| Assuming Java Agent auto-refreshes tokens | Exports keep using old credentials | Use a supported refresh mechanism or controlled reload/restart |

## 17. Secure OTLP deployment workflow

1. Identify trust boundaries: application to Collector, Collector to gateway, and Collector to backend.
2. Choose TLS or mTLS for each hop based on workload authentication requirements.
3. Issue server certificates with SANs matching endpoints and a managed CA chain.
4. For mTLS, issue separate client certificates/keys and configure the Collector to require client certificate verification.
5. Configure Java Agent endpoints, protocol, CA files, and client certificates/keys as needed.
6. Configure `Authorization` headers or authenticators when endpoints require tokens.
7. Store secrets in a secret manager/Kubernetes Secret, restrict permissions, and keep them out of images/repositories.
8. Configure TLS/auth separately for Collector exporters to backends.
9. Test handshakes, certificate expiry, hostnames, `401`/`403` handling, and exports across traces, metrics, and logs.
10. Establish rotation, credential revocation, and certificate expiration alerts.
11. Verify Resource identity and telemetry data at the backend; ensure no credentials are logged in telemetry.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, TLS protects the OTLP channel and authenticates the Collector; mTLS additionally authenticates the sending workload; headers carry application-layer credentials or routing metadata. When each hop has its own trust policy, certificates and tokens are managed as secrets, and rotation is tested, traces, metrics, and logs can flow safely through the Collector while preserving cross-service diagnostics for Java/Spring Boot.
