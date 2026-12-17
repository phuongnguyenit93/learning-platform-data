# TLS and mTLS Between Applications, Collector, Query, and Backend

Jaeger stores traces that may contain service names, API paths, error details, and business attributes. When data traverses the network between applications, the OpenTelemetry Collector, Jaeger v2, the Query Service, and the storage backend, both confidentiality and the identity of both endpoints must be protected. TLS encrypts the transport channel and authenticates the server; mutual TLS (mTLS) adds certificate authentication for both the client and the server.

In a Jaeger v2 system, there is not a single connection that needs TLS enabled. There are multiple independent hops with different roles:

- Applications send OTLP to a Collector or Jaeger receiver.
- The Collector forwards traces to a Jaeger v2 ingest endpoint or another gateway.
- Browsers/operators access the Jaeger UI and Query API.
- The Query Service reads traces from Elasticsearch, OpenSearch, or another backend.
- The storage exporter writes spans to the backend.

Each hop needs its own trust store, certificates, hostnames, access permissions, and rotation policy. TLS at the ingress does not automatically protect internal connections behind the ingress. Similarly, mTLS does not replace authorization: a certificate proves workload identity, while what that identity is permitted to do must still be controlled at the gateway or backend.

## How Do TLS and mTLS Differ?

TLS establishes an encrypted channel, verifies data integrity, and typically authenticates the server's identity using a digital certificate. The client verifies the server certificate against a trusted CA and hostname/SAN. With one-way TLS, the server does not require the client to present a certificate.

mTLS is TLS in which both sides authenticate each other's certificates:

1. The client verifies the server certificate and hostname.
2. The server requests a client certificate.
3. The server verifies the client certificate against a trusted CA.
4. Both sides complete the handshake and then transmit data over the encrypted channel.

| Mechanism | Server certificate | Client certificate | Authenticated parties |
| --- | --- | --- | --- |
| Plaintext | No | No | No authentication at the TLS layer |
| One-way TLS | Yes | Optional | Client authenticates server |
| mTLS | Yes | Yes, required by server | Client and server mutually authenticate |

One-way TLS is suitable when clients need assurance they are sending traces to the legitimate Collector or backend. mTLS is suitable when the server also needs to verify which workload is connecting—for instance, allowing only applications within an internal trust domain to send OTLP.

### TLS Is Not Synonymous with User Authentication

An mTLS certificate typically authenticates a workload or device, not automatically the human user opening the Jaeger UI. For query interfaces, an appropriate login mechanism, SSO, reverse proxy authentication, or authorization is still required.

Nor should a client with a valid certificate automatically be allowed to query every tenant or every trace. Map certificate identities to specific access permissions at the gateway/API when the architecture supports it.

## Hops to Protect in a Jaeger v2 Architecture

~~~mermaid
flowchart LR
    A["Application / OTel SDK"] -->|"OTLP TLS or mTLS"| B["Collector receiver"]
    B -->|"OTLP TLS or mTLS"| C["Jaeger v2 ingest"]
    C --> D[("Trace storage")]
    Q["Operator / Browser"] -->|"HTTPS or mTLS"| G["Ingress / API gateway"]
    G -->|"Internal TLS or mTLS"| E["Jaeger Query Service"]
    E -->|"TLS or mTLS"| D
    C -->|"TLS or mTLS"| D
~~~

The diagram illustrates independent transport paths. The Collector sits on the ingest path; the Query Service sits on the read path. Normally, the Collector does not send traces to the Query Service. The Collector sends data to a receiver/ingest pipeline or storage exporter, while the Query Service reads data from the backend to serve the UI and API.

| Connection | Protection Goal | Commonly Used Mechanism |
| --- | --- | --- |
| SDK → Collector OTLP receiver | Prevent eavesdropping and ingest endpoint spoofing | TLS; mTLS if per-workload authentication is required |
| Collector → Jaeger v2 OTLP receiver | Authenticate gateways/collectors allowed to send traces | TLS or mTLS |
| Browser → Jaeger UI/API gateway | Protect user sessions and query data | HTTPS; mTLS for administrative environments if appropriate |
| Gateway → Query Service | Protect internal hop after TLS termination | mTLS or TLS within private network |
| Query Service → Elasticsearch/OpenSearch | Protect traces when reading from storage | HTTPS; mTLS if backend requires client certificate |
| Jaeger storage exporter → backend | Protect spans when writing to storage | HTTPS/TLS; mTLS per backend policy |

## Preparing Certificates and CAs

Before configuring, determine who issues certificates, who verifies certificates, and which DNS names each side uses to connect.

An internal PKI typically consists of:

- **Root CA**: root CA trusted by workloads.
- **Intermediate CA**: intermediate CA signing server/client certificates.
- **Server certificate**: certificate bound to the endpoint's DNS SAN.
- **Client certificate**: certificate identifying an application, collector, or service account.
- **Private key**: secret key corresponding to the certificate; must be protected separately.

Do not share the same certificate/key across all services. Each workload should have a distinct identity so it can be revoked, rotated, and audited independently.

### Subject Alternative Name (SAN)

Clients verify an endpoint by the hostname they connect to. The server certificate must include a DNS SAN matching that hostname. For example, if the Collector is called at:

~~~text
otel-collector.observability.svc.cluster.local
~~~

then the certificate must have the corresponding DNS SAN. Placing the name only in the Common Name (CN) is generally insufficient; modern clients rely on SANs for hostname verification.

If clients connect through a load balancer or ingress, the certificate must match the public name the client uses. Internal connections from a gateway to the Query Service must verify the separate internal hostname if TLS is used on that hop.

### Extended Key Usage

A server certificate must have the appropriate usage purpose for TLS server authentication. A client certificate requires client authentication. Using the wrong EKU can cause the handshake to fail even when the certificate is signed by a trusted CA.

Also verify:

- Not Before and Not After validity periods.
- Full certificate chain up to the trusted CA.
- Key Usage and Extended Key Usage.
- Signature algorithm and key length accepted by policy.
- Certificate serial number and revocation procedure.

### Separating CAs per Trust Domain

You can use a shared internal CA or multiple CAs per environment/service. Separating CAs helps limit the blast radius of trust: a CA dedicated to applications sending traces need not be used to issue identities for administrators accessing the Query API.

Do not put private keys into images, Git, or ConfigMaps. Use Kubernetes Secrets, a secret manager, or an appropriate workload identity/certificate agent. Secrets must restrict read permissions and be mounted read-only into containers.

## Protecting the OTLP Receiver: Applications Sending Traces to Collector

OTLP typically uses gRPC on port 4317 or HTTP/protobuf on port 4318. The receiver can enable TLS so applications verify the server certificate. If mTLS is required, the receiver must require a client certificate and verify it against the configured CA.

Example OpenTelemetry Collector OTLP receiver configuration with server TLS:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          min_version: "1.2"
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          min_version: "1.2"
~~~

This configuration enables server TLS for both OTLP gRPC and HTTP. Clients need to trust the CA that signed the certificate and connect using a hostname present in the SAN. The TLS option structure should be checked against the Collector and receiver version in use.

### Enabling mTLS on the Receiver

To require client certificates, configure the CA used to verify client certificates. Example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          client_ca_file: /etc/otel/certs/workload-client-ca.crt
          min_version: "1.2"
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/certs/collector-server.crt
          key_file: /etc/otel/certs/collector-server.key
          client_ca_file: /etc/otel/certs/workload-client-ca.crt
          min_version: "1.2"
~~~

In Collector configurations supporting `client_ca_file`, the receiver uses this CA to verify client certificates and requires client authentication per server TLS config semantics. Check documentation for the exact receiver/version to confirm behavior and client-auth options. When mTLS is enabled, applications without a valid certificate cannot send OTLP even if the network route and endpoint are reachable.

### Configuring the OpenTelemetry SDK as Client

With SDKs supporting OTLP TLS environment variables, applications can configure the HTTPS/gRPC endpoint, trusted CA, and client certificate:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/collector-ca.crt
OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/app-client.crt
OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/app-client.key
~~~

These variables are examples for SDKs/exporters supporting the corresponding configuration. With gRPC, the endpoint and scheme may be interpreted differently depending on the SDK implementation; check documentation for the language in use. Not all older SDK versions support the same set of environment variables or endpoint formatting.

If using one-way TLS only, the client needs the CA to verify the server but does not need a client certificate/key. Never set options to skip certificate verification in production.

## Protecting the Collector-to-Jaeger v2 Ingest Connection

If a Collector gateway forwards traces to Jaeger v2 over OTLP, this is a new client-server connection. The Jaeger receiver's certificate must have a SAN matching the hostname the Collector calls; the Collector must trust the CA that signed that certificate.

Example OTLP exporter with TLS and client certificate:

~~~yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc:4317
    tls:
      ca_file: /etc/otel/certs/jaeger-server-ca.crt
      cert_file: /etc/otel/certs/collector-client.crt
      key_file: /etc/otel/certs/collector-client.key
      min_version: "1.2"
~~~

This is an example for an OTLP exporter supporting TLS client configuration. `ca_file` verifies the server; `cert_file` and `key_file` provide the client identity for mTLS. If the Jaeger receiver enables only one-way TLS, omit the client certificate/key and do not configure the server to require mTLS.

Jaeger v2 uses the Collector pipeline and can receive OTLP via the corresponding receiver. Enable TLS on the receiver according to the configuration of the distribution in use; do not assume every Jaeger image shares identical components or configuration structure. Verify the binary and configuration schema of the deployed version before applying.

## Protecting Jaeger UI and the Query API

The Query Service serves the Jaeger UI and trace-reading API. This is the operator access path, not the OTLP ingest path. Place the UI/API behind an ingress or API gateway with HTTPS, authentication, and authorization.

### TLS at the Ingress

In Kubernetes, an Ingress can reference a TLS Secret to serve HTTPS:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-query
  namespace: observability
spec:
  tls:
    - hosts:
        - jaeger.example.internal
      secretName: jaeger-ui-tls
  rules:
    - host: jaeger.example.internal
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-query
                port:
                  number: 16686
~~~

The example above illustrates TLS termination at the ingress. Configure the controller, certificate issuer, DNS, and service port to match the actual deployment. Ingress TLS does not automatically enable mTLS, nor does it automatically encrypt the hop from the ingress to the Query Service.

### Protecting the Ingress-to-Query Service Hop

If end-to-end encryption is required, configure the ingress/gateway to call the Query Service over internal TLS. With mTLS, the Query Service or a sidecar/proxy in front of it must verify the ingress/gateway's client certificate. The exact configuration depends on the ingress controller, service mesh, and TLS capabilities of the Query component in the Jaeger version.

If the Query Service in the deployed version does not directly support TLS, you can place a reverse proxy or service mesh sidecar in front of the Query Service to terminate TLS/mTLS. In that setup:

- The gateway authenticates the browser/client certificate.
- The gateway authenticates the Query Service on the upstream hop if TLS is used.
- The Query Service is reachable only from the gateway via NetworkPolicy.
- Do not expose the Query Service internal port directly to the user network.

### mTLS for Users Accessing the UI

Browser mTLS is suitable for internal administrative interfaces with managed devices and a user PKI. Consider certificate enrollment experience, revocation, browser behavior, and mapping certificate identities to users/roles. For larger user bases, SSO/OIDC is often easier to operate; mTLS can complement it as a device or gateway authentication layer.

Do not treat a valid client certificate as sufficient permission to view all traces. Enforce authorization by group, tenant, environment, or data scope when isolation is required.

## Protecting Connections Between Jaeger Query and the Storage Backend

The Query Service reads traces from the storage backend. The storage exporter also writes spans to the backend. These are two distinct connections; they may use the same endpoint, yet authentication and TLS must be configured on both read and write sides.

With Elasticsearch/OpenSearch, use an HTTPS endpoint and trusted CA:

~~~text
https://elasticsearch.observability.svc:9200
https://opensearch.observability.svc:9200
~~~

The backend may require a username/password, API key, or client certificate depending on its security configuration. If mTLS is used, the backend must trust the CA issuing certificates for the Query Service and storage exporter; clients must verify the server certificate.

### Storage Configuration Is Component-Specific

In Jaeger v2, storage is configured through a specific Storage Extension/backend. Fields for TLS, CA, client certificates, authentication, and secret references depend on the implementation and backend version. Do not copy OTLP exporter TLS fields into an Elasticsearch/OpenSearch backend if the storage component's schema does not support those fields.

Configuration workflow:

1. Use an HTTPS URL for the backend when TLS is enabled.
2. Configure the trusted CA to verify the backend certificate.
3. Configure the client certificate/key if the backend requires mTLS.
4. Configure authentication/authorization according to the backend's mechanism.
5. Grant read permissions to the Query Service and appropriate write permissions to the storage exporter.
6. Verify hostname/SAN, certificate chain, and index permissions.
7. Test both query and write operations before shifting production traffic.

If Query and the exporter share a single backend account, a misconfiguration or credential leak can allow both reading and writing beyond the intended scope. When the backend supports it, use separate identities and roles for Query and ingest.

## Managing Certificates in Kubernetes

Certificates and private keys are commonly mounted from Secrets or automatically provisioned by a certificate controller. Example creating a Secret from issued files:

~~~bash
kubectl -n observability create secret tls jaeger-query-tls \
  --cert=server.crt \
  --key=server.key
~~~

A standard TLS Secret holds `tls.crt` and `tls.key`. CA bundles or client certificates can be stored in separate Secrets with appropriate keys. Do not put private key contents into ConfigMaps or public manifests.

### Mounting Secrets into a Pod

~~~yaml
spec:
  containers:
    - name: collector
      volumeMounts:
        - name: otel-certs
          mountPath: /etc/otel/certs
          readOnly: true
  volumes:
    - name: otel-certs
      secret:
        secretName: otel-collector-certificates
        defaultMode: 0440
~~~

The example illustrates mounting a Secret only. Add appropriate `securityContext`, UID/GID, and filesystem permissions so the process can read the certificate without being able to modify the private key.

### Rotating Certificates

Certificates have expiration dates. Establish a process to renew and deploy new certificates before old ones expire:

1. Issue a new certificate from the trusted CA.
2. Add the new CA to the trust bundle first if transitioning CAs.
3. Update the Secret or certificate resource.
4. Verify the workload has read the new certificate.
5. Test new connections and inspect handshake logs.
6. Revoke or remove the old CA/certificate after all clients/servers have transitioned.

Some components automatically reload certificates when files change; others read certificates only at startup. Do not assume a Secret volume update means the process has reloaded the certificate. Check reload capabilities of the Collector, Jaeger, ingress controller, and backend; if needed, perform a controlled rollout.

### Avoiding Downtime When Changing CAs

When replacing a CA, deploy in phases:

- Phase 1: clients/servers trust both the old CA and the new CA.
- Phase 2: issue new certificates and migrate workloads one by one.
- Phase 3: confirm no old certificates remain in traffic.
- Phase 4: remove the old CA from the trust bundle.

If the old CA is removed before all workloads switch certificates, existing active connections may keep running while new connections fail.

## Verifying TLS and mTLS

### Verifying the Server Certificate with OpenSSL

~~~bash
openssl s_client \
  -connect otel-collector.observability.svc:4317 \
  -servername otel-collector.observability.svc \
  -CAfile collector-ca.crt \
  -verify_return_error
~~~

This command checks the TLS handshake and verifies the server certificate against the CA along with SNI. If the endpoint is gRPC, the command still helps verify the TLS handshake, though it does not replace testing the OTLP Export RPC.

### Verifying mTLS with a Client Certificate

~~~bash
openssl s_client \
  -connect otel-collector.observability.svc:4317 \
  -servername otel-collector.observability.svc \
  -CAfile collector-server-ca.crt \
  -cert app-client.crt \
  -key app-client.key \
  -verify_return_error
~~~

If the receiver requires a client certificate, connections without a valid certificate must be rejected. Also check server logs to confirm the client certificate is verified against the right CA.

### Verifying the HTTPS Query API

~~~bash
curl --fail \
  --cacert jaeger-query-ca.crt \
  https://jaeger.example.internal/api/services
~~~

If the gateway requires mTLS:

~~~bash
curl --fail \
  --cacert jaeger-query-ca.crt \
  --cert operator-client.crt \
  --key operator-client.key \
  https://jaeger.example.internal/api/services
~~~

These commands check only TLS and the basic API endpoint. If the Query API requires login, add the corresponding authentication mechanism; do not put sensitive tokens into shell history.

## Troubleshooting TLS/mTLS Errors

| Symptom | Probable Cause | How to Check |
| --- | --- | --- |
| unknown authority | Client does not trust the CA signing the server cert or missing intermediate | Inspect CA bundle and certificate chain |
| certificate has expired | Certificate expired or not yet valid | Check NotBefore/NotAfter and time synchronization |
| Hostname/SAN mismatch | Client connects via a DNS name absent from SAN | Use correct DNS name or reissue certificate with matching SAN |
| bad certificate | Client cert invalid, wrong EKU, or untrusted CA | Inspect client CA, chain, EKU, and key pair |
| certificate required | Server enabled mTLS but client sends no certificate | Configure client certificate/key |
| Handshake failure | Incompatible TLS version/cipher or faulty certificate | Inspect min/max TLS versions and logs on both ends |
| connection refused | Wrong endpoint/port or service not listening | Inspect Service, EndpointSlice, and listener |
| Plaintext/TLS protocol error | Client sends plaintext HTTP/gRPC to TLS port or vice versa | Compare endpoint scheme with listener config |
| Browser fails while curl succeeds | Browser lacks client cert, uses a different trust store, or differs in gateway auth | Inspect browser certificate store, ingress, and SSO |
| Collector receives OTLP but Jaeger has no traces | First hop TLS succeeded, but exporter/storage hop failed | Inspect exporter logs, backend TLS, and Query storage |
| Query storage error | Query identity lacks CA, client cert, or read permission | Inspect backend connection and Query role |
| Errors only after cert rotation | Process did not reload, trust bundle out of sync, or old CA removed too early | Inspect mounted files, reload behavior, and rollout |

### Hop-by-Hop Isolation Process

1. Test from application to OTLP receiver using `openssl s_client` or an appropriate gRPC/HTTP tool.
2. Inspect receiver logs to confirm handshake and client identity.
3. Test Collector exporter to Jaeger ingest endpoint.
4. Test Query UI/API through ingress/gateway.
5. Test gateway to Query Service if internal TLS is enabled.
6. Test Query Service to storage backend.
7. Test storage exporter to backend using its separate write identity.
8. Cross-check DNS SAN, CA chain, validity period, client certificate, and access permissions at each hop.

Do not disable certificate verification or revert to plaintext as a permanent fix. If rapid root-cause isolation is needed in staging, use test certificates and handshake logs, then restore full verification configuration.

## TLS, mTLS, and Network Isolation Complement Each Other

TLS protects data in transit; NetworkPolicy restricts which workloads can connect; authentication establishes identity; authorization decides what that identity is allowed to do. No single layer replaces the others.

Example access policy:

| Workload | Allowed Destination | Permission |
| --- | --- | --- |
| Application | Collector OTLP receiver | Send traces |
| Collector gateway | Jaeger ingest receiver | Send traces |
| Jaeger Query | Storage backend | Read traces and metadata |
| Jaeger storage exporter | Storage backend | Write traces/indices as needed |
| Operator via gateway | Jaeger UI/Query API | Query by role |
| Regular application | Query API or direct storage | Not permitted without an explicit need |

Do not open Elasticsearch/OpenSearch ports to all application namespaces. Only required workloads should be allowed to reach the backend, even when the backend already requires mTLS.

## Best Practices

- Map every ingest, query, and storage hop before enabling TLS.
- Enable TLS for all network connections; use mTLS when workload authentication at both ends is needed.
- Issue distinct certificates for applications, Collectors, Query gateways, and storage clients.
- Ensure DNS SAN matches the actual hostname; do not rely on Common Name.
- Use CA bundles matching the trust domain and include full intermediate certificates.
- Never disable certificate verification in production.
- Separate authentication and authorization from TLS; a valid certificate does not implicitly grant read access to all traces.
- Place Query UI/API behind an ingress or gateway with HTTPS, authentication, and network restrictions.
- Protect both the ingress-to-Query Service hop and Query Service-to-storage backend hop.
- Use HTTPS for Elasticsearch/OpenSearch and separate identities for read/write permissions when the backend supports it.
- Store private keys in Secrets/secret managers; never commit to Git, images, or ConfigMaps.
- Rotate certificates with an overlapping old/new CA trust phase and verify reload behavior.
- Monitor certificate expiry, handshake errors, authentication failures, and backend connection failures.
- Test valid connections, expired certificates, wrong SANs, missing client certs, and untrusted CAs in staging.
- Combine TLS/mTLS with NetworkPolicy, RBAC, backend roles, and audit logs.

## References

- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector – TLS configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry OTLP exporter specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/)
- [OpenTelemetry Protocol – OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes – TLS Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#tls-secrets)
- [Kubernetes – Ingress TLS](https://kubernetes.io/docs/concepts/services-networking/ingress/#tls)
- [OpenSSL – s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
