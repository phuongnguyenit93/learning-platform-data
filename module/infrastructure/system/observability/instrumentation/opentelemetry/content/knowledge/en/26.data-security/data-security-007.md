# Managing Certificates, Tokens, and Credential Lifecycles

Java/Spring Boot applications send traces, metrics, and logs via OTLP to the OpenTelemetry Collector; the Collector forwards that data to backends. Every connection crossing a trust boundary must define how peers are authenticated, how identity is verified, how transport is encrypted, and how permissions are granted. TLS certificates, client certificates, and tokens are common credentials across this chain.

Credential management does not stop at generating a token or installing a certificate. You must manage the entire lifecycle: issuance, distribution, usage, expiration tracking, rotation, revocation, and incident handling. If a certificate expires or a token leaks, exporters can stop sending telemetry; if secrets are stored in source code or logs, observability data can become a new leak path.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, focusing on protecting telemetry export paths from Java/Spring Boot through the Collector to backends.

## 1. Identify Authentication Boundaries

A typical topology can have multiple distinct connections:

~~~mermaid
flowchart LR
    APP["Java / Spring Boot"] -->|"OTLP + TLS / token"| AGENT["Collector agent"]
    AGENT -->|"OTLP + mTLS"| GATEWAY["Collector gateway"]
    GATEWAY -->|"TLS + backend credential"| BACKEND["Telemetry backend"]
~~~

Each hop needs its own policy:

- Applications authenticate the Collector receiving telemetry.
- Collector agents authenticate the gateway.
- The gateway authenticates the receiving backend.
- The backend may authenticate the service or tenant identity sending data.
- Operators and automation need separate permissions to read or modify configs/secrets.

Do not assume security at one hop protects the entire path. For instance, an application sending OTLP over TLS to an agent does not mean agent-to-gateway or gateway-to-backend is also encrypted.

Diagram the source, destination, protocol, client identity, server identity, and credential used for every connection before deployment.

## 2. Distinguish Certificates, Tokens, and Secrets

| Component | Role | Example |
|---|---|---|
| CA certificate | Verifies certificates issued by an accepted trust anchor | Internal CA signing Collector certificates |
| Server certificate | Proves identity of the receiving endpoint | OTLP gateway certificate |
| Client certificate | Proves client identity when using mutual TLS | Collector agent certificate |
| Private key | Lets the holder prove ownership of a certificate | Private key matching the client certificate |
| Bearer token | Supplies credential in request headers | Token sent to OTLP receiver or backend |
| API key | Credential issued by backend or gateway | Per-tenant/project key |
| Kubernetes Secret | Mechanism distributing sensitive data to Pods | Tokens, certificates, private keys |

Certificates and tokens are not the same. TLS certificates participate in handshake authentication and bind to a public/private key pair. Bearer tokens are typically sent in request headers, and whoever holds the token can use it within its granted permissions.

A Secret is a way to store or distribute sensitive data; it does not by itself define identity, permissions, or rotation mechanisms. Combine Secrets with RBAC, encryption at rest, access policies, and lifecycle procedures.

## 3. How Does TLS Protect Connections?

TLS provides encryption in transit, server authentication, and data integrity protection. In standard one-way TLS:

1. Client connects to the endpoint.
2. Server sends its certificate and certificate chain.
3. Client checks the certificate, hostname, and trust chain.
4. Both parties establish session keys.
5. OTLP data travels inside the encrypted channel.

If the client does not verify the certificate or hostname, connections can be redirected to a rogue server. Never disable TLS verification to work around certificate errors in production.

TLS protects data while traveling over the network; it does not automatically protect data in memory, queue files, logs, backups, or backends. Those layers require separate controls.

## 4. Mutual TLS Authenticates Both Parties

Mutual TLS (mTLS) requires both client and server to present certificates for mutual authentication. For example:

- Collector gateway presents a server certificate to the agent.
- Agent presents a client certificate to the gateway.
- Gateway verifies the client certificate against a trusted CA.
- Agent verifies the gateway's server certificate and hostname.

mTLS is well suited when authenticating workloads by certificate identity rather than relying solely on static tokens. However, a valid certificate proves only PKI identity; permission to send specific signals, tenants, or routes still requires an authorization policy.

Do not treat mTLS as a complete authorization mechanism. After authenticating the client, the receiver or proxy still needs to decide which data that client is permitted to send.

## 5. Certificate Chains and Trust Stores

A server certificate is typically signed by an intermediate CA, which in turn is signed by a root CA. Clients need a trust store containing the appropriate CA to verify the chain.

~~~text
Root CA
  +-- Intermediate CA
        +-- Collector server certificate
              +-- private key kept separately on the server
~~~

Principles:

- Distribute CA certificates through trusted channels.
- Trust only CAs necessary for the environment and connection.
- Never distribute CA private keys to application Pods.
- Do not share a single certificate across all workloads if distinct identities are needed.
- Verify SAN/hostname, validity period, key usage, and extended key usage.
- Use certificates with matching purposes: server authentication vs. client authentication.
- Restrict private key read permissions and mount read-only.

An expired certificate or SAN/hostname mismatch can cause the OTLP exporter to refuse connections. Verify both the CA chain and hostname instead of merely checking that a certificate file exists.

## 6. Configuring the Java OTLP Exporter for TLS

The OpenTelemetry Java SDK or Java Agent can be configured to use TLS endpoints and certificate trust. Common environment variables for the OTLP exporter include:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/client.key
~~~

Meaning:

- `ENDPOINT` specifies the Collector receiving telemetry.
- `PROTOCOL` selects an OTLP protocol supported by the exporter.
- `CERTIFICATE` specifies the CA certificate used to verify the server.
- `CLIENT_CERTIFICATE` and `CLIENT_KEY` provide client identity when the server requires mTLS.

Variable names and support depend on the SDK/Java Agent and exporter version. Check documentation for the deployed version. For OTLP/HTTP, endpoint/path and transport configuration can differ from gRPC; do not copy a gRPC endpoint mechanically to HTTP.

Certificate/key files should be mounted from a secret volume or secret provider. Never bake private keys into application images or commit them to repositories.

## 7. Bearer Tokens and Header Authentication

Some OTLP receivers or backends require a bearer token. Clients send the token in the HTTP `Authorization` header or corresponding transport metadata.

~~~http
Authorization: Bearer <short-lived-token>
~~~

Tokens typically represent a service, project, or tenant. The receiver must verify the signature or look up the token, expiration, audience, issuer, and granted permissions per system design.

When configuring the OTLP exporter, use header configuration supported by the SDK/exporter. In Java, OTLP headers can be configured via environment variables or system properties of the matching version. Header values must follow the format required by the exporter; some configurations require URL-encoding for values.

Never hardcode tokens in source code, committed config files, command history, or logs. Avoid printing all environment variables in diagnostic dumps because they can contain credentials.

## 8. Authenticating the OTLP Receiver in the Collector

The Collector can use an authentication extension to authenticate clients connecting to a receiver. Illustrative example with bearer token authentication:

~~~yaml
extensions:
  bearertokenauth/server:
    scheme: Bearer
    token: ${env:OTLP_INGEST_TOKEN}

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: bearertokenauth/server

service:
  extensions: [bearertokenauth/server]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

This example is for a distribution containing a bearer token authentication component. Verify the extension exists in the Collector binary and the configuration structure matches the exact version. The token is sourced from an environment variable instead of hardcoded in YAML.

If using mTLS, the receiver can configure a TLS server certificate and require client certificates. Combining mTLS and tokens adds another authentication layer; clearly define authorization policies and operational workflows to avoid redundant or conflicting configurations.

## 9. Configuring the Collector to Export to a Backend with TLS and Tokens

A gateway can use a CA certificate to verify the backend while sending credentials in request headers. Example:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.example.net:4317
    headers:
      Authorization: "Bearer ${env:BACKEND_OTLP_TOKEN}"
    tls:
      ca_file: /var/run/backend-certs/ca.crt
      min_version: "1.2"

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

In this example, the token is injected via Collector environment variables and the CA file is mounted separately. The Collector config provider supports environment variable substitution per the syntax of the running version; ensure the variable is supplied before the process starts.

If the backend requires mTLS, the exporter needs an appropriate client certificate and private key:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend.example.net:4317
    tls:
      ca_file: /var/run/backend-certs/ca.crt
      cert_file: /var/run/backend-certs/collector-client.crt
      key_file: /var/run/backend-certs/collector-client.key
      min_version: "1.2"
~~~

Do not enable modes that skip server certificate verification to make connections work. Fix the trust bundle, SAN/hostname, system clock, or certificate chain instead.

## 10. Token Scope, Audience, and Least Privilege

A token should grant only the permissions required for one workload and one purpose:

- Send telemetry only to the designated project/tenant.
- Write only traces/metrics/logs if the backend enforces per-signal permissions.
- Grant no read permission if the exporter only writes.
- Do not use backend admin tokens for applications.
- Do not share tokens between production and staging.
- Separate tokens for agents, gateways, and individual services where supported.

Audience ensures a token is valid only for the intended resource/server. Scopes or roles restrict allowed operations. Short lifetimes reduce abuse windows if leaked.

Field names and how scopes/audiences are expressed depend on the identity provider or backend. Do not assume all OTLP backends share the same permission model; check specific policies and test with least-privilege credentials.

## 11. Token TTL, Refresh, and Expiration

Expiring tokens should be renewed before expiration. If a token expires mid-export, the backend may return authentication errors that exporters cannot recover from via endless retries.

A token lifecycle may include:

1. Workload authenticates to the identity provider.
2. Provider issues a token with appropriate TTL and audience.
3. Client uses the token when sending OTLP.
4. Client refreshes the token before expiry.
5. Old token expires or is revoked.
6. System records refresh failures and alerts before queues fill.

If an SDK or exporter reads a static token only at startup, updating a Secret or environment variable does not guarantee the running process updates its token. Use an auth provider/extension that supports refresh, or a controlled rollout process when credentials change.

Do not set TTLs so short that constant refreshes overload the identity provider; also do not set overly long TTLs for tokens with broad permissions.

## 12. Storing Secrets in Kubernetes

Kubernetes Secrets can distribute tokens, CA certificates, client certificates, and private keys to Pods. However, a Secret is not automatically a fully encrypted vault.

Principles:

- Enable encryption at rest for Secret data in etcd.
- Restrict `get`/`list`/`watch` RBAC on Secrets by namespace and service account.
- Do not mount every Secret in a namespace into the Collector.
- Use read-only volume mounts and mount only needed keys.
- Separate Secrets by workload, environment, and purpose.
- Never put Secrets in ConfigMaps.
- Never put Secrets in Helm values, public manifests, or CI logs.
- Consider an external secret manager or CSI driver to sync secrets from a central store.

Base64 in manifests is encoding, not encryption. Permission to read a Secret in Kubernetes can equate to reading the credentials inside.

## 13. Mounting Credentials into Pods

Example mounting a Secret containing CA, client certificate, and private key:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: otel-agent
  namespace: observability
spec:
  serviceAccountName: otel-agent
  containers:
    - name: collector
      image: otel/opentelemetry-collector-contrib:<version>
      volumeMounts:
        - name: otel-client-credentials
          mountPath: /var/run/otel-certs
          readOnly: true
  volumes:
    - name: otel-client-credentials
      secret:
        secretName: otel-client-credentials
        defaultMode: 0440
~~~

This example illustrates mounting only. In production, verify the Collector container UID/GID and file read permissions; avoid exposing private keys to unnecessary users or containers.

Do not mount gateway private keys into application containers if applications only need a CA certificate to verify the server. Each workload receives only the credentials needed for its connections.

## 14. Differences Between Environment Variables and File Mounts

| Distribution Method | Advantages | Limitations |
|---|---|---|
| Environment variable | Easy to configure across many SDKs/exporters | Values live in process environment and usually require a restart to update |
| Secret volume | Credentials live in files and can be updated by kubelet | Application must re-read files or reload; not all components auto-reload |
| External secret provider | Can centralize issuance, rotation, and auditing | Requires operating the provider, permissions, and dependencies |
| Mounted trust store | Separates CA/client identity from images | Must manage file permissions and reload |

Environment variables read at process startup generally do not change inside a running process when a Kubernetes Secret updates. Secret volumes update via Kubernetes eventual updates, yet the application still has to re-read files or reload configuration.

Secrets mounted via `subPath` do not receive content updates via standard volume projection. When using `subPath`, a Pod restart is usually required to pick up new files. Always test actual reload behavior of the Collector/SDK.

## 15. Rotating Certificates Without Interrupting Telemetry

Certificates have expiration dates. Replacing a certificate abruptly before clients trust the new CA or before the server installs the new certificate can disrupt OTLP connections.

A safe CA rotation process typically includes an overlap period:

~~~mermaid
flowchart TD
    A["Trust bundle has only old CA"] --> B["Add new CA to trust bundle"]
    B --> C["Roll out client trust stores"]
    C --> D["Switch server/client certificates to new CA"]
    D --> E["Verify all connections use new certificate"]
    E --> F["Remove old CA from trust bundle"]
~~~

Steps:

1. Issue the new CA and prepare a trust bundle containing both old and new CAs.
2. Update client trust stores to trust both CAs.
3. Roll out clients or reload trust stores.
4. Issue and deploy new server/client certificates.
5. Verify handshakes, hostnames, and identities across all hops.
6. Monitor exporter failures and certificate expiry.
7. Remove the old CA only after no valid certificates depend on it.

Do not replace the CA trust anchor and server certificate simultaneously if clients have not yet received the new CA. Overlap allows both certificate generations to verify during transition.

## 16. Client Certificate Rotation

Client certificates are often bound to workload identity. When rotating:

- Issue the new certificate with the correct SAN/identity.
- Preserve the trust chain accepted by the gateway.
- Distribute the new certificate and private key to the right workload.
- Confirm the Collector has loaded the new file or roll out the process.
- Verify the gateway recognizes the new identity and authorization policy remains valid.
- Revoke the old certificate after workloads migrate.
- Confirm no old replicas remain using expired certificates.

If the gateway maps certificate subject/SAN into policies, an identity change can break authorization even when the TLS handshake succeeds. Coordinate rotation with policy updates.

## 17. Revoking Tokens and Certificates

Credential revocation requires an emergency procedure when tokens or private keys leak, a workload is compromised, or permissions are no longer appropriate.

For tokens:

1. Invalidate the token at the identity provider/backend.
2. Issue a replacement token with minimal scope/audience.
3. Update the Secret or auth provider.
4. Restart/reload workloads if needed.
5. Confirm exports succeed with the new token.
6. Inspect audit logs and access scope of the old token.

For certificates:

1. Revoke the certificate per PKI policy.
2. Update trust/revocation policy at verifiers if supported.
3. Issue a replacement certificate.
4. Update client/server deployments.
5. Verify handshake and authorization with the new certificate.
6. Monitor for connections still using the old identity.

CRL/OCSP and revocation status checks depend on the TLS stack, proxies, Collector distribution, and PKI infrastructure. Do not assume every Collector or Java runtime checks revocation automatically in the same way. For severe incidents, you may need to remove the CA/certificate from trust policies or block the old workload at the network/auth layer.

## 18. Monitoring Certificate Expiry and Token Health

Expired credentials often cause export failures before operators discover the cause. Monitor proactively ahead of expiry:

- Certificate valid-from and valid-until dates.
- Days remaining until expiry.
- Token expiration times and refresh results.
- Authentication failure counts.
- TLS handshake failures per endpoint.
- Exporter retries, queue utilization, and dropped telemetry.
- Certificate rotation rollout status.
- Percentage of workloads still using old credential versions.

Configure alerts with enough lead time to act, such as early warnings weeks ahead and critical alerts near expiry. Exact thresholds depend on issuance cadence and rollout capability.

Never put tokens or private keys into metric labels or debug logs. You can record credential version, certificate serial number, or expiry timestamp if policy permits and that metadata does not expose secrets.

## 19. RBAC and Credential Access Permissions

Permission to read Secrets is sensitive. Restrict which users and workloads can read credentials:

- Collector service accounts read only required Secrets.
- Application Pods do not read backend tokens if they only send to the Collector.
- Operators have permission to rotate Secrets only within their assigned namespaces/scopes.
- CI/CD can create or update only Secrets required for deployment.
- Users view only needed metadata, not private keys/tokens.
- Audit Secret reads, edits, and deletions.
- Separate production permissions from staging/development.

Do not grant `cluster-admin` to the Collector just to read certificates or tokens. Use namespace-scoped Role/RoleBinding when possible; grant cluster-scoped permissions only when functionality genuinely requires them.

## 20. Prevent Credentials from Leaking into Logs or Telemetry

Credentials can leak via logs, exception messages, debug dumps, span attributes, or HTTP header capture.

Rules:

- Do not log the `Authorization` header.
- Do not log tokens, private keys, or Secret contents.
- Do not put credentials into span names, attributes, events, or baggage.
- Redact sensitive headers before exporting logs.
- Do not enable debug logging that can print request metadata in production without review.
- Do not attach all environment variables to diagnostic reports.
- Inspect crash dumps, heap dumps, and support bundles per security policy.
- Restrict access to telemetry backends because logs/traces may contain sensitive operational data.

If you suspect a credential has been recorded in telemetry, treat it as compromised: revoke/rotate first, then assess data scope and backend retention.

## 21. TLS Termination at Proxies or Service Meshes

In Kubernetes, TLS may terminate at an ingress, service mesh sidecar, or Collector. Know clearly how far each segment is encrypted.

For example:

- Application → mesh sidecar: mTLS.
- Mesh sidecar → Collector gateway: mTLS.
- Gateway → backend: TLS with separate token.

If a proxy terminates TLS, the segment from proxy to Collector may be plaintext unless TLS is additionally configured on the next hop. Do not assume the entire flow is encrypted simply because a service mesh enables mTLS.

Identify where certificates are issued, where private keys are stored, how proxies authenticate peers, and how the Collector receives verified identity. Avoid trusting a client-supplied identity header unless the proxy strips old headers and overwrites them with verified values.

## 22. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| TLS handshake failure | Untrusted CA, expired certificate, or protocol mismatch | Check trust bundle, validity, and TLS logs |
| Hostname verification failed | SAN does not match endpoint | Check DNS names in certificate |
| Client certificate rejected | Wrong CA, EKU, or identity policy | Check chain, `clientAuth` usage, and authorization |
| 401/Unauthenticated | Expired token, wrong audience, or missing header | Check token metadata and auth config; never print token |
| 403/Permission denied | Valid token but insufficient scope/role | Check backend policy |
| Continuous exporter retries | TLS/auth failure or endpoint error | Correlate exporter logs with certificate/token lifecycle |
| Secret updated but process still errors | Process uses old env or has not reloaded file | Check mount method and reload/restart mechanism |
| Some replicas export, others fail | Credential rotation rollout inconsistent | Compare Secret version and Pod revision |
| Errors appear after CA rotation | Client trust store missing new CA or server dropped old CA too soon | Check overlap window |
| Telemetry contains `Authorization` header | Header capture or missing redaction | Stop leaking export branch, rotate token, and fix filters |

## 23. Credential Management Checklist

- [ ] Diagrammed every OTLP hop and trust boundary.
- [ ] TLS enabled for connections across untrusted networks.
- [ ] Clients verify server CA chain and hostname.
- [ ] mTLS used when mutual identity verification is required.
- [ ] Certificates have appropriate SAN, validity, and key usage.
- [ ] Private keys are not in images, source code, or ConfigMaps.
- [ ] Tokens have minimal TTL, audience, and scope.
- [ ] Backend tokens separated from ingest tokens and separated per environment.
- [ ] Credentials distributed via controlled Secret managers/Kubernetes Secrets.
- [ ] Encryption at rest and RBAC configured for Kubernetes Secrets.
- [ ] Token refresh and certificate rotation workflows exist.
- [ ] CA rotation includes an overlap phase.
- [ ] Revocation and incident response procedures exist for exposed credentials.
- [ ] Processes have appropriate reload/restart mechanisms after Secret changes.
- [ ] Expiry, authentication failures, and TLS handshake failures are monitored.
- [ ] `Authorization` headers, tokens, and private keys do not appear in logs/traces.
- [ ] Rotation and revocation tested in a staging/test environment.

## 24. Conclusion

Certificates and tokens protect connections along the telemetry path, but they are effective only when managed across their entire lifecycle. TLS verifies servers and encrypts connections; mTLS adds client authentication; tokens provide scoped/audience-bound credentials; Secrets distribute sensitive values and must be protected with RBAC, encryption at rest, and auditing.

With Java/Spring Boot and the OpenTelemetry Collector, separate credentials per hop, apply least privilege, use certificates/tokens with appropriate lifetimes, and track expiration before exporters stop working. Rotations should include an overlap phase, rollouts must verify all replicas use new credentials, and revocations need emergency procedures. Never let tokens or private keys enter source code, images, or telemetry. Following these steps protects traces, metrics, and logs across the entire export chain while maintaining observability during credential changes.