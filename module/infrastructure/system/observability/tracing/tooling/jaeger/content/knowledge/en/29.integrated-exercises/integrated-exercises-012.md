# Deploying with TLS, Authentication, and Appropriate Access Scope

Jaeger v2 ingests traces from applications, processes them through an OpenTelemetry Collector pipeline, writes data to storage, and exposes the UI and Query API. Every connection has its own trust boundary: applications sending OTLP, operators querying Jaeger, the Jaeger process connecting to storage, and Kubernetes provisioning configuration to Pods. Enabling HTTPS only on the UI does not protect the entire data path.

This hands-on exercise builds a Jaeger v2 deployment on Kubernetes with TLS/mTLS for OTLP, user authentication at the Query entry point, TLS and credentials for storage, plus NetworkPolicy and RBAC restricting access scope. After deploying, you will test both valid connections and cases that must be rejected.

## Objectives

After completing this exercise, you can:

- Identify trust boundaries and data flows requiring protection in Jaeger v2.
- Create Kubernetes Secrets for certificates, CAs, keys, and credentials.
- Configure the OTLP receiver to require TLS or mTLS.
- Protect the Jaeger UI/Query API using TLS and authentication at a gateway or reverse proxy.
- Protect connections from Jaeger to storage with TLS and least-privilege credentials.
- Restrict access using internal Services, NetworkPolicy, and RBAC.
- Verify valid connections succeed, invalid clients are rejected, and queries stay within authorized scope.

## 1. Security Architecture of the Exercise

The model consists of three main flows:

    Instrumented application
        |
        | OTLP/gRPC + mTLS
        v
    Kubernetes Service (ClusterIP)
        |
        v
    Jaeger v2 OTLP receiver
        |
        v
    Processors and storage exporter
        |
        | TLS + credentials
        v
    Storage backend

    Operator
        |
        | HTTPS + OIDC/Basic Auth
        v
    Ingress / API Gateway
        |
        | TLS to Query if TLS enabled on backend
        v
    Jaeger Query / UI
        |
        v
    Storage backend

    Kubernetes Operator
        |
        | Scoped RBAC
        v
    OpenTelemetryCollector and Jaeger Pods

Protection layers serve different purposes:

| Flow | Required protection | Access scope |
|---|---|---|
| Application → OTLP | TLS or mTLS; verify CA and hostname | Only workloads issued an identity can send traces |
| Operator → Query | HTTPS, OIDC, or equivalent authentication mechanism | Only authorized groups can view traces |
| Jaeger → Storage | TLS, backend auth, and least privilege | Jaeger account holds only permissions needed to write/read |
| Operator → Kubernetes API | API server TLS and RBAC | Operator manages only required resources |
| Pod → Secret | Secret volumes/env, encryption at rest, minimal Kubernetes RBAC | Only designated workloads receive secrets |
| Internal network | ClusterIP Services and NetworkPolicy | Only required namespaces/workloads can connect |

TLS provides encryption and peer identity verification when properly configured. TLS alone does not decide whether a user may view traces or an application may emit data. Authentication establishes identity; authorization and NetworkPolicy constrain which actions or network paths that identity may use.

## 2. Preparing Namespace, Operator, and Certificates

This exercise assumes:

- A Kubernetes cluster whose CNI enforces NetworkPolicy.
- OpenTelemetry Operator installed with the `OpenTelemetryCollector` CRD ready.
- An internal CA or PKI system to issue certificates.
- A storage backend supporting TLS and authentication, such as Elasticsearch.
- An ingress controller or API gateway supporting TLS and user authentication.
- Key/certificate files generated and stored in a protected directory outside Git.

Create the namespace:

    kubectl create namespace observability

If the namespace already exists, skip creating it. Check the Operator and CRD:

    kubectl get pods -n opentelemetry-operator-system
    kubectl get crd opentelemetrycollectors.opentelemetry.io

Issue certificate pairs tailored to each identity. Do not share one private key across all applications. Prepare at least:

| Certificate | Subject / Consumer | Required data |
|---|---|---|
| OTLP server certificate | Jaeger receiver | Certificate, private key, SAN containing Service DNS |
| Client CA | Jaeger receiver | CA used to verify client certificates |
| Client certificate | Applications sending traces | Dedicated certificate and private key per workload |
| Query server certificate | Jaeger Query or gateway | Certificate, private key, SAN containing access hostname |
| Query client CA (if internal mTLS used) | Query gRPC listener | CA verifying client certificates |
| Storage CA | Jaeger storage client | CA verifying the storage server certificate |

The SAN of the OTLP server certificate must match the hostname applications call, such as the full in-cluster Service name. If applications connect via another hostname, the certificate must list that SAN. Never work around hostname errors by disabling certificate verification in production.

## 3. Storing Certificates and Credentials in Kubernetes Secrets

Secrets must reside in the same namespace as the `OpenTelemetryCollector`. Example creating the OTLP server Secret:

    kubectl create secret tls jaeger-otlp-server \
      --cert=./private/otlp-server.crt \
      --key=./private/otlp-server.key \
      -n observability

Create the Secret containing the CA used to verify client certificates:

    kubectl create secret generic jaeger-otlp-client-ca \
      --from-file=ca.crt=./private/clients-ca.crt \
      -n observability

Create the Secret for the Query server:

    kubectl create secret tls jaeger-query-server \
      --cert=./private/query-server.crt \
      --key=./private/query-server.key \
      -n observability

Create the Secret containing the CA for Query gRPC to verify internal clients, if enabling mTLS on this listener:

    kubectl create secret generic jaeger-query-client-ca \
      --from-file=ca.crt=./private/query-clients-ca.crt \
      -n observability

Create the Secret for the storage CA:

    kubectl create secret generic jaeger-storage-ca \
      --from-file=ca.crt=./private/storage-ca.crt \
      -n observability

Create the Secret holding storage credentials from protected files:

    kubectl create secret generic jaeger-storage-auth \
      --from-file=username=./private/storage-username.txt \
      --from-file=password=./private/storage-password.txt \
      -n observability

If the gateway uses Basic Authentication, generate an `htpasswd` file with bcrypt. The following command prompts interactively for the password:

    htpasswd -cB ./private/jaeger-query.htpasswd jaeger-reader

Load the file into a Secret so the gateway or ingress controller can mount it per platform deployment patterns:

    kubectl create secret generic jaeger-query-auth \
      --from-file=htpasswd=./private/jaeger-query.htpasswd \
      -n observability

These commands demonstrate creating Secrets from files; in production, source data directly from a secret manager or PKI pipeline. Never pass passwords directly as command-line arguments, never commit private files, and never log Secret contents.

Inspect metadata without printing values:

    kubectl get secrets -n observability
    kubectl describe secret jaeger-otlp-server -n observability
    kubectl describe secret jaeger-storage-auth -n observability

Base64 in a Kubernetes Secret's `data` field is encoding, not encryption. Enable encryption at rest for etcd, protect backups, restrict RBAC, and control Pod creation permissions in namespaces containing Secrets.

## 4. Declaring Secrets in OpenTelemetryCollector

The OpenTelemetry Operator manages Pods based on the `OpenTelemetryCollector` resource. Fields `env`, `volumes`, and `volumeMounts` inject credentials and certificates into the Jaeger process. Secret volumes should be mounted read-only.

Example spec declaration:

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-secure
      namespace: observability
      labels:
        app.kubernetes.io/name: jaeger
        app.kubernetes.io/instance: secure
    spec:
      mode: deployment
      replicas: 2
      image: jaegertracing/jaeger:<jaeger-v2-version>
      env:
        - name: ES_USERNAME
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: username
        - name: ES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: password
      volumes:
        - name: otlp-server-tls
          secret:
            secretName: jaeger-otlp-server
        - name: otlp-client-ca
          secret:
            secretName: jaeger-otlp-client-ca
        - name: query-server-tls
          secret:
            secretName: jaeger-query-server
        - name: query-client-ca
          secret:
            secretName: jaeger-query-client-ca
        - name: storage-ca
          secret:
            secretName: jaeger-storage-ca
      volumeMounts:
        - name: otlp-server-tls
          mountPath: /etc/jaeger/otlp-server
          readOnly: true
        - name: otlp-client-ca
          mountPath: /etc/jaeger/otlp-client-ca
          readOnly: true
        - name: query-server-tls
          mountPath: /etc/jaeger/query-server
          readOnly: true
        - name: query-client-ca
          mountPath: /etc/jaeger/query-client-ca
          readOnly: true
        - name: storage-ca
          mountPath: /etc/jaeger/storage-ca
          readOnly: true

The snippet above covers the Secret declarations of the custom resource; combine it with the full `config` field in subsequent sections. Replace the image placeholder with a tested, pinned Jaeger v2 tag. Verify the installed OpenTelemetry Operator CRD schema before applying, as fields and API versions vary by release.

Environment variables read values from Secrets when the Pod is created. When credentials change, running Pods do not pick up new env values automatically; perform a controlled rollout. Secret volumes are updated by kubelet with eventual consistency, yet the process must support reloading or undergo a controlled restart to use new certificates.

## 5. Enabling TLS/mTLS on the OTLP Receiver

The OTLP receiver is the ingestion point for traces from applications. TLS encrypts data in transit and authenticates the server certificate. mTLS requires clients to present certificates so Jaeger verifies application identity.

Receiver configuration in Jaeger v2:

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert

With mTLS, the receiver accepts only clients presenting valid certificates issued by a trusted CA. If enabling one-way TLS only, omit `client_ca_file` and `client_auth_type`; applications must still validate the server certificate.

Applications sending OTLP/gRPC can use these OpenTelemetry SDK environment variables if supported by the SDK/language:

    OTEL_EXPORTER_OTLP_ENDPOINT=https://jaeger-secure-collector.observability.svc.cluster.local:4317
    OTEL_EXPORTER_OTLP_PROTOCOL=grpc
    OTEL_EXPORTER_OTLP_CERTIFICATE=/var/run/otel-certs/ca.crt
    OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE=/var/run/otel-certs/tls.crt
    OTEL_EXPORTER_OTLP_CLIENT_KEY=/var/run/otel-certs/tls.key

In this example, the CA verifying the server is set via `OTEL_EXPORTER_OTLP_CERTIFICATE`; the client certificate and key authenticate the application to the receiver. Mount client certificates into application Pods from a separate Secret in the application namespace. Never mount application private keys into Jaeger Pods.

If using OTLP/HTTP, configure the corresponding endpoint and protocol and verify the HTTP path per SDK. Do not confuse gRPC port 4317 with HTTP port 4318. Never use insecure configurations or skip CA verification in production.

## 6. Securing Storage with TLS and Authentication

Jaeger v2 connects to storage to write and query traces. When using Elasticsearch, declare the backend inside the `jaeger_storage` extension, referencing credentials from environment variables and the CA from a Secret volume.

Example configuration:

    extensions:
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
              auth:
                basic:
                  username: ${env:ES_USERNAME}
                  password: ${env:ES_PASSWORD}
              tls:
                ca_file: /etc/jaeger/storage-ca/ca.crt
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [jaeger_storage_exporter]

This snippet illustrates key bindings; combine it with the mTLS receiver, `memory_limiter`/`batch` processors, and chosen Query listeners. Authentication and TLS schemas depend on the backend. Never copy Elasticsearch settings verbatim to Cassandra, OpenSearch, or another backend without checking documentation for that exact version.

Jaeger's storage account should have only required permissions. If your topology separates ingest and Query, consider a write account for the Collector and a read account for Query if supported by the backend and deployment model. Avoid using cluster admin accounts or accounts shared with business applications.

When Jaeger connects to storage over HTTPS, hostnames in the server certificate must match `server_urls`. The CA must verify the certificate chain. Never disable TLS verification to bypass certificate errors; fix the CA, SAN, or hostname instead.

## 7. Securing Jaeger Query and UI

Jaeger Query can return span attributes, exceptions, and business data. Never expose the Query port directly to the Internet. Keep the Service as `ClusterIP` and allow access through an Ingress or API Gateway enforcing TLS and authentication.

Recommended pattern:

    Browser
       |
       | HTTPS
       v
    Ingress / API Gateway
       |
       | OIDC or Basic Authentication
       | Group-based Authorization
       v
    Jaeger Query Service (ClusterIP)
       |
       v
    jaeger_query extension

The gateway can integrate with organizational OIDC/SSO to authenticate users and restrict which groups may view traces. For small environments, Basic Authentication via `htpasswd` supported by the gateway can be used. Do not assume every Ingress controller supports the same annotations or auth mechanisms; configure according to your controller's documentation.

There are two ways to protect the connection from the gateway to Query:

- **TLS termination at the gateway:** the gateway accepts HTTPS and forwards HTTP to Query over a tightly restricted cluster network. Use only when network policy and threat model permit.
- **TLS re-encryption or passthrough:** the gateway connects via HTTPS to Query or passes TLS through. Configure the backend protocol per controller; if Query enforces TLS, the gateway must not send plaintext HTTP to that port.

If enabling TLS directly on Query HTTP, mount Secret `jaeger-query-server` and declare:

    extensions:
      jaeger_query:
        storage:
          traces: primary
        http:
          endpoint: 0.0.0.0:16686
          tls:
            cert_file: /etc/jaeger/query-server/tls.crt
            key_file: /etc/jaeger/query-server/tls.key

If clients use Query gRPC, expose port 16685 only within required internal networks. You can enable TLS/mTLS on the gRPC listener with dedicated server certs and client CA; never expose gRPC Query externally without explicit justification. Authentication at an HTTP gateway does not automatically protect a separately exposed gRPC listener.

The Ingress example below illustrates edge TLS. Replace hostname, `ingressClassName`, and Service name with real values; OIDC/Basic auth and backend TLS must be configured per controller:

    apiVersion: networking.k8s.io/v1
    kind: Ingress
    metadata:
      name: jaeger-query
      namespace: observability
    spec:
      ingressClassName: <ingress-class>
      tls:
        - hosts:
            - jaeger.example.internal
          secretName: jaeger-query-edge-tls
      rules:
        - host: jaeger.example.internal
          http:
            paths:
              - path: /
                pathType: Prefix
                backend:
                  service:
                    name: <jaeger-query-service>
                    port:
                      number: 16686

This Ingress resource only declares routing and edge TLS termination. It does not automatically configure OIDC, Basic Auth, authorization, or TLS re-encryption to the backend. Add ingress controller policies and ensure no alternate path bypasses the gateway to reach Query Service directly.

## 8. Restricting Network Scope with Services and NetworkPolicy

Use `ClusterIP` Services for the OTLP receiver and Query inside the cluster network. Only create `LoadBalancer` or `NodePort` Services with an approved architectural requirement.

NetworkPolicy should enforce:

- OTLP receiver accepts traffic only from authorized application namespaces or workloads.
- Query accepts traffic only from ingress/gateway and necessary internal operational groups.
- Jaeger connects only to storage and essential infrastructure services.
- Application Pods cannot connect directly to Query or storage.
- Unrelated namespaces cannot reach the receiver merely because internal Service DNS exists.

Example policy restricting OTLP ingress to application namespaces with matching labels. Verify namespace and Pod labels in the cluster before applying:

    apiVersion: networking.k8s.io/v1
    kind: NetworkPolicy
    metadata:
      name: jaeger-allow-otlp-from-apps
      namespace: observability
    spec:
      podSelector:
        matchLabels:
          app.kubernetes.io/instance: secure
      policyTypes:
        - Ingress
      ingress:
        - from:
            - namespaceSelector:
                matchLabels:
                  observability-access: otlp
          ports:
            - protocol: TCP
              port: 4317
            - protocol: TCP
              port: 4318

Labels in `podSelector` must match actual Pod labels created by the OpenTelemetry Operator. Do not assume custom resource labels propagate verbatim to Pods. Check with `kubectl get pods --show-labels` before applying.

Create a separate policy for Query allowing only the ingress controller or gateway namespace on port 16686. If using gRPC Query, permit port 16685 only from authorized internal clients. When applying default-deny egress, allow DNS and storage endpoints; otherwise Pods may fail Service name resolution or trace writes.

NetworkPolicy takes effect only when the CNI supports enforcement. A YAML policy that looks valid provides no boundary if the CNI ignores it. After applying, test both allowed connections and connections that must be denied.

## 9. Restricting Kubernetes Permissions with RBAC

The OpenTelemetry Operator needs permissions to watch custom resources and manage workloads. Grant those permissions only to the Operator's ServiceAccount per official release manifests—never copy them onto the ServiceAccount running Jaeger.

The Jaeger process typically needs no permissions to read Secrets via the Kubernetes API once Secrets are mounted as volumes or referenced via `secretKeyRef`. Never grant `cluster-admin` or `list`/`watch` across all Secrets to Jaeger Pods merely to consume credentials.

RBAC principles:

- Separate the Operator's ServiceAccount from the Jaeger workload ServiceAccount.
- Grant only Kubernetes resource read permissions actually needed by the process.
- Never grant trace-emitting applications permission to create Pods, Deployments, or Secrets.
- Scope Secret `get`/`list`/`watch` strictly by namespace and controller need.
- Control Pod creation permissions in the `observability` namespace because anyone able to create Pods can typically mount Secrets in that namespace.
- Use `Role`/`RoleBinding` when permissions are single-namespace; use `ClusterRole`/`ClusterRoleBinding` only when operator capabilities genuinely require cluster scope.

Verify effective permissions with impersonation commands matching a test account:

    kubectl auth can-i get secrets -n observability --as=system:serviceaccount:observability:jaeger-runtime
    kubectl auth can-i list secrets -n observability --as=system:serviceaccount:observability:jaeger-runtime
    kubectl auth can-i create deployments -n observability --as=system:serviceaccount:observability:jaeger-runtime

Substitute the actual workload ServiceAccount name. Expected output returns `yes` only for approved permissions. Running `auth can-i --as` requires impersonation privileges; if unavailable, follow your cluster administrator's RBAC verification process.

## 10. Deploying the Integrated Configuration

Once Secrets and policies are ready, assemble the following into one `OpenTelemetryCollector`:

- Pinned Jaeger v2 image.
- `env` pulling storage username/password from Secret.
- `volumes` and `volumeMounts` for OTLP server certificate, client CA, Query certificate, and storage CA.
- OTLP receiver with TLS/mTLS enabled.
- `jaeger_storage` and `jaeger_storage_exporter` using TLS/auth.
- `jaeger_query` reading the right backend and exposing only necessary listeners.
- `memory_limiter` and `batch` processors.
- Services exposing the appropriate OTLP and Query ports.
- NetworkPolicies permitting only required sources.

Abbreviated pipeline example:

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert
          http:
            endpoint: 0.0.0.0:4318
            tls:
              cert_file: /etc/jaeger/otlp-server/tls.crt
              key_file: /etc/jaeger/otlp-server/tls.key
              client_ca_file: /etc/jaeger/otlp-client-ca/ca.crt
              client_auth_type: require_and_verify_client_cert

    processors:
      memory_limiter:
        check_interval: 1s
        limit_percentage: 75
        spike_limit_percentage: 15
      batch:
        timeout: 5s

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [jaeger_storage_exporter]

This pipeline snippet pairs with the extensions and storage backend shown earlier. Ensure every declared component exists in your Jaeger v2 image. Validate the complete config against the schema of your pinned Jaeger and OpenTelemetry Operator versions.

Apply the manifest after saving it in configuration management:

    kubectl apply -f jaeger-secure.yaml

Inspect the custom resource, Pods, Services, and events:

    kubectl get opentelemetrycollector jaeger-secure -n observability
    kubectl get pods,services -n observability
    kubectl get endpointslices -n observability
    kubectl describe opentelemetrycollector jaeger-secure -n observability

Deployment and Service names created by the Operator can vary by version. Use actual cluster names when configuring Ingress, port-forwarding, and NetworkPolicy.

## 11. Testing Valid and Invalid Connections

A secure deployment must prove both that valid connections succeed and that invalid ones are rejected. Testing only a working request does not prove policies actually restrict access.

### 11.1. Testing Valid OTLP mTLS

From an application Pod with an issued client certificate and trusted CA:

- Send a test trace with an easily recognizable service name.
- Verify Service DNS and OTLP port connectivity.
- Confirm zero TLS handshake or client authentication errors.
- Find the trace in Jaeger Query by service name or trace ID.
- Verify root span, child spans, and required attributes.

When using `telemetrygen` or an SDK, configure the CA, client certificate, and private key as supported by that tool. Never print private keys on command lines or in output.

### 11.2. Testing a Client Without a Certificate

From a Pod without a mounted client certificate, attempt sending OTLP to the mTLS receiver. The connection must fail at the TLS handshake or client authentication step. Check receiver logs and confirm no trace appears in Query.

If the request still succeeds, check whether the receiver actually enabled `client_ca_file` and `client_auth_type`, whether the Service points to the properly configured Pods, and whether any unprotected endpoint still exists.

### 11.3. Testing Query Authentication

Access the Jaeger UI via the Ingress hostname:

- Without credentials or a login session: request must be rejected or redirected to the login flow.
- Valid user outside authorized groups: gateway must deny access per authorization policy.
- Authorized user in permitted groups: UI and Query API return data within granted permissions.

Test both direct API calls and access through the gateway. Ensure no unintended `LoadBalancer` or `NodePort` Service exposes Query around the gateway.

### 11.4. Testing Storage Authentication and TLS

From the Jaeger Pod:

- Confirm the storage hostname matches the server certificate's SAN.
- Confirm the CA bundle validates the certificate chain.
- Confirm credentials can write and Query can read traces.
- Test in a staging/test environment with wrong or missing credentials to verify backend rejection.
- Check exporter logs contain no passwords or tokens.

Never test bad credentials by altering an active production Secret. Use a test namespace and storage instance or a dedicated test credential.

## 12. Verifying Access Scope with NetworkPolicy

Build an access matrix before applying policies:

| Source | OTLP receiver | Query/UI | Storage |
|---|---|---|---|
| Authorized trace-emitting apps | Allow | Deny | Deny |
| Ingress/Gateway | Deny unless tasked with sending traces | Allow | Deny |
| Operations team via gateway | No direct access needed | Allow per auth | Direct access denied |
| Jaeger workload | Internal listeners per config | Internal if needed | Allow |
| Unrelated namespaces | Deny | Deny | Deny |

After applying policies, test connectivity from at least two Pods: one in an allowed namespace and one in a disallowed namespace. Results must match the matrix.

When defining egress policies, allow Jaeger to reach storage by namespace/Pod selector and actual port. Also allow DNS to `kube-dns`/CoreDNS. Missing DNS rules break storage hostname resolution while logs look like backend connection failures.

## 13. Rotating Certificates and Credentials

Secrets require an explicit lifecycle: issuance, distribution, usage, rotation, and revocation.

### 13.1. Rotating the Storage Password

1. Create a new least-privilege credential on the backend.
2. Update the Secret or create a new Secret version.
3. If using `env` `secretKeyRef`, roll out Jaeger Pods to pick up the new value.
4. Confirm the exporter writes and Query reads traces.
5. Revoke the old credential after verification.
6. Log the timestamp and change owner.

If the backend allows only one active credential at a time, schedule a change window to prevent downtime. Never revoke the old credential before new Pods have connected successfully.

### 13.2. Rotating Certificates

1. Check expiration dates, SANs, key usage, and CA chain.
2. Issue new certificates and new private keys.
3. If rotating a CA, deploy a trust bundle holding both old and new CAs during transition.
4. Update Secrets.
5. Reload certificates via supported hot-reload or perform a controlled Pod rollout.
6. Test TLS/mTLS handshakes and send a test trace.
7. Once all clients have migrated, drop the old CA and revoke old certificates per PKI policy.

Secret volumes update on the filesystem, yet processes do not automatically reload files. Environment variables on running Pods never update when Secrets change. Verify component reload behavior or execute a controlled rollout.

### 13.3. Handling Exposed Credentials

If a password, token, or private key leaks into logs, traces, tickets, or Git:

- Revoke or rotate the credential immediately per incident response procedures.
- Determine access scope and exposure window.
- Audit logs for unauthorized access.
- Purge unnecessary copies per retention policy.
- Fix instrumentation or pipelines so secrets are not logged again.
- Never merely delete traces while skipping credential revocation.

## 14. Diagnosing TLS, Authentication, and Access Scope Issues

| Symptom | Common cause | How to check |
|---|---|---|
| OTLP reports `unknown authority` | App missing CA or wrong CA bundle | Check CA chain and `OTEL_EXPORTER_OTLP_CERTIFICATE` |
| OTLP reports hostname mismatch | SAN does not match Service DNS | Check endpoint hostname and certificate SANs |
| mTLS handshake fails | Client cert untrusted by CA, expired, or missing private key | Check cert chain, expiry, and cert/key pair |
| Client without cert still sends data | Receiver uses one-way TLS or client auth not required | Check `client_ca_file`, `client_auth_type`, and backend Service |
| Storage returns 401/403 | Wrong credentials or account lacks permissions | Check Secret reference and backend account roles |
| Storage reports x509 error | Jaeger does not trust storage CA | Check CA volume, server URLs, and certificate chain |
| Query returns 401 | Invalid credentials or login session | Check gateway authentication and policies |
| Query reachable from unrelated namespace | NetworkPolicy not applied, wrong selector, or CNI not enforcing | Check labels, policy, CNI, and test from another Pod |
| Ingress returns 502/503 | Wrong backend Service, unready endpoints, or HTTP/HTTPS mismatch | Check Service, EndpointSlice, and backend protocol |
| Secret updated, connections still use old creds | Env not rolled out or process did not reload file | Check Pod revision, mounted files, and reload behavior |
| UI protected, but API exposed | Only UI path protected or another Service bypasses gateway | Check Query API, gRPC listener, `NodePort`, and `LoadBalancer` |

When debugging, record only Secret names, keys, certificate fingerprints, expiration dates, and error codes. Never print private keys, passwords, tokens, or entire Secret YAMLs.

## 15. Integrated Deployment Acceptance Checklist

- [ ] OpenTelemetry Operator and CRD are at tested versions.
- [ ] Jaeger v2 image is pinned by tag or digest.
- [ ] OTLP receiver enables TLS; mTLS is enabled where client identity verification is required.
- [ ] Certificate SANs match the Service DNS used by applications.
- [ ] Applications send traces only using provisioned CA and client certificates.
- [ ] Storage uses TLS and dedicated least-privilege credentials.
- [ ] `jaeger_storage_exporter` and `jaeger_query` reference the same backend.
- [ ] Query Service is internal and reachable only via the gateway.
- [ ] Gateway authenticates users and restricts authorized trace-viewing groups.
- [ ] Query gRPC is not exposed beyond intended scope; if enabled, it has dedicated TLS/mTLS and policies.
- [ ] NetworkPolicy allows only authorized apps, gateway, and storage; denies unrelated namespaces.
- [ ] Operator and workload RBAC are separated without broad permissions for Jaeger.
- [ ] Secrets are encrypted at rest, mounted read-only, and on a rotation schedule.
- [ ] Valid clients succeed and clients without certificates are rejected.
- [ ] Unauthenticated Query requests are rejected.
- [ ] Test traces are written and queried successfully.
- [ ] No passwords, tokens, or private keys exist in logs, traces, or repositories.

## References

- [Jaeger v2 - Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — TLS/mTLS, Query authentication, and securing storage connections.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — receivers, processors, exporters, extensions, and pipelines.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — installing and operating the OpenTelemetry Operator.
- [OpenTelemetry Collector - TLS Configuration](https://github.com/open-telemetry/opentelemetry-collector/blob/main/config/configtls/README.md) — configuring server/client TLS and mTLS.
- [OpenTelemetry Collector - Security Best Practices](https://opentelemetry.io/docs/security/config-best-practices/) — protecting Collector data and configuration.
- [Kubernetes - Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volumes, env vars, and managing sensitive data.
- [Kubernetes - Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, encryption at rest, and protecting Secrets.
- [Kubernetes - Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — restricting Pod ingress/egress traffic.
- [Kubernetes - RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, ClusterRoles, and permission bindings.
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — routing HTTP/HTTPS into Services.