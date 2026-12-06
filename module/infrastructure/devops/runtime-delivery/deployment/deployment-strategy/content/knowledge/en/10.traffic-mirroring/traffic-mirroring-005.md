# Masking Sensitive Data and Controlling Access to the Mirror Stream

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, traffic mirroring sends a copy of production requests to a shadow environment to test a new version without altering responses returned to users. This lets teams observe the new version's behavior on near-real traffic patterns. However, copied requests may contain personal data, payment details, credentials, tokens, cookies, or internal business data.

Therefore, the mirror stream must be protected like a production data stream. Before copying, the team must identify what data is genuinely needed, strip or transform sensitive fields, restrict which users and services can receive copies, encrypt in transit and at rest, audit access, set retention periods, and delete data on schedule. The shadow environment must also be isolated so test requests do not trigger real payments, emails, notifications, or side effects.

Among the four strategies in this module, Recreate replaces workloads after stopping the old version; Rolling Update replaces instances in batches; Blue-Green shifts traffic between two environments; Canary gradually increases the traffic share to the new version. Traffic mirroring adds a way to test a new version with copies of production requests, typically running alongside stable without returning shadow responses to users. Consequently, controlling data and access on mirrored copies is essential for testing these release strategies safely.

## 1. What can traffic mirroring copy?

A mirror copy may include the entire request or only selected parts depending on the proxy and configuration:

- Method, URL, path, query string, headers, and protocol metadata.
- Request body, JSON, forms, multipart, attachments, or binary payloads.
- Cookies, session identifiers, authorization headers, API keys, or tokens.
- Trace metadata, client info, IP addresses, and request timestamps.
- In some systems, responses or response metadata may also be copied.

Do not assume copying only requests excludes sensitive data. For instance, `GET /account?email=...` can expose personal information in the query string; the `Authorization` header can hold a bearer token; cookies can allow session hijacking; JSON bodies can hold account numbers or addresses. Proxy logs, traces, and mirror queues can also accidentally persist these values.

Before enabling mirroring, draw a data-flow diagram from the origin to every sink: proxies, sanitizers, shadow services, queues, logs, traces, dashboards, dumps, and storage systems. Every copy created is a location requiring control.

## 2. Classifying and minimizing data before copying

### 2.1. Data classification

Classify by impact if data is exposed or misused. An initial matrix might look like:

| Data category | Examples | Default handling before mirroring |
|---|---|---|
| Public or non-sensitive | API version, general device type, route name | Can keep if genuinely needed for testing |
| Internal business data | Order ID, processing status, product category | Minimize; use pseudonymous IDs or synthetic data where possible |
| Personal data | Full name, email, phone number, address, user identifier | Strip, partially mask, or tokenize per test objective |
| Financial or payment data | Account number, card data, transaction info | Never mirror sensitive fields; use fixtures or test tokens |
| Authentication secrets | Passwords, API keys, bearer tokens, cookies, session secrets, private keys | Strip completely; never send to shadow |
| Highly protected special data | Health records, biometrics, or policy-restricted data | Never copy real data without approved basis and safeguards |

Classification must be driven by schemas and organizational regulations. Field names do not always reflect contents: a field named `note`, `description`, `metadata`, or `custom_fields` may contain free-form sensitive data.

### 2.2. Copy only minimal data

Define the testing goal before selecting payloads. If you only need to evaluate latency or route compatibility, mirroring only method, normalized path, body size, status code, and a few non-sensitive headers may suffice. If business logic must be tested, determine exact required fields and safe transformations.

Prioritize in order:

1. Do not mirror bodies if metadata suffices to answer the test question.
2. Strip all unnecessary fields rather than copying and masking later.
3. Use synthetic data or pre-built fixtures if scenarios can be reproduced.
4. If data structure must be preserved, transform sensitive fields before copies leave the trusted zone.
5. Use unmodified payloads only with explicit approval, matching access controls, and the shortest needed retention.

### 2.3. Redaction, masking, and tokenization

These techniques serve different purposes:

| Technique | How it works | When appropriate | Limitations |
|---|---|---|---|
| Redaction | Removes the field or replaces it with a fixed placeholder like `[REDACTED]` | Credentials, tokens, data unneeded for testing | May break relationships or structures needed by some tests |
| Masking | Keeps part of the value, e.g., only the last few characters | Display for cross-checking or controlled debugging | Remainder may still identify individuals when combined with other data |
| Pseudonymization | Replaces real identifiers with linkable pseudonymous IDs across requests | Testing multi-step flows or cross-record relationships | Still counts as personal data if re-linkable |
| Tokenization | Replaces values with random or service-scoped tokens while keeping mappings separate | Preserving format/relationships in test environments | Token mapping store must be protected; tokens do not automatically equal anonymization |
| Synthetic data | Generates new data not drawn directly from real user records | Functional, load, and edge-case testing | Ensure synthetic data has properties matching test objectives |

Plain hashing is not always enough to anonymize data. Emails, phone numbers, or small-domain IDs can be reversed by testing common inputs. If stable identifiers are needed to correlate requests, use random tokens or HMAC with a protected secret key; never send the key or mapping table to the shadow environment. Pseudonymized data must still be protected as sensitive data if re-identification is possible.

## 3. Performing data masking in the right place

The most important rule is transforming data before copies enter a zone with broader access. If the proxy already sent raw payloads to shadow and the application strips sensitive fields afterward, data was already exposed in transit and may have appeared in logs or traces.

A safe flow can be designed as follows:

```mermaid
flowchart LR
    C[Client] --> P[Production Proxy]
    P -->|Original request| S[Production Service]
    P -->|Copy inside trusted zone| R[Mirror Filter / Sanitizer]
    R -->|Minimized payload| M[Mirror Gateway]
    M -->|mTLS + policy| H[Shadow Environment]
    H --> O[Metrics / Test Results]
    R -.->|Strip sensitive fields| X[Drop / Redact]
```

The sanitizer should sit at the proxy or a controlled intermediary before data crosses into the shadow network, queue, or namespace. If the mirroring tool does not support payload filtering prior to dispatch, consider mirroring metadata only, placing a dedicated sanitization proxy inside the trusted zone, or building an isolated test dataset. Never enable full-body mirroring assuming the target environment will handle it safely on its own.

### 3.1. Handling headers and query strings

Build an allowlist of required headers instead of merely blocklisting a few known headers. For example, keep `Content-Type`, `Accept`, normalized `X-Request-Id`, and certain routing headers; strip by default:

- `Authorization`, `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`.
- Headers containing API keys, session tokens, or signatures.
- Internal headers carrying identity info or secrets.
- Query parameters containing passwords, access tokens, emails, phone numbers, or identifying data.

If shadow requires authentication to call dependencies, issue dedicated shadow credentials. Never pass production credentials into mirrored copies.

### 3.2. Handling request bodies

For JSON, use schema-aware transformation to handle nested fields, arrays, dynamic objects, and field name variations across API versions. Example:

```json
{
  "customer": {
    "id": "user_7f3a",
    "email": "[REDACTED]",
    "phone": "[REDACTED]"
  },
  "order": {
    "id": "order_1024",
    "total": 125000,
    "currency": "VND"
  },
  "payment": {
    "card_number": "[REMOVED]",
    "access_token": "[REMOVED]"
  }
}
```

The example above illustrates a transformed payload; the customer ID must also be a pseudonym that cannot directly link back to real identities inside the shadow environment. For multipart, file uploads, protobuf, gRPC metadata, GraphQL variables, or compressed payloads, use format-aware filters. If a payload cannot be decoded or inspected, the safe option is dropping the body from the copy.

### 3.3. Avoiding leaks through logs and traces

Redaction on the mirror stream does not automatically protect logs of the production proxy or tracing agents. Configure them separately so bodies, tokens, cookies, and sensitive query parameters are not logged. For distributed tracing, attach only needed attributes to spans; never place payloads or credentials into baggage/headers propagated across services.

Check error messages, exceptions, dead-letter queues, debug dumps, packet captures, and dashboards as well. A field masked in the request can still show up in an exception or log when a parser throws an error.

## 4. Controlling access to the mirror stream

### 4.1. Authentication and authorization

Only workloads and users with explicit responsibilities should send, receive, or view mirror data. Separate permissions by role:

- **Publisher:** component authorized to create copies from the production proxy.
- **Mirror gateway:** authenticates publishers, enforces policies, applies rate limits, and forwards filtered payloads.
- **Shadow consumer:** receives only the mirror stream needed for its assigned service or version.
- **Observer:** views metrics and test results; has no default permission to view payloads.
- **Operator:** manages mirror configurations per approval workflow; has no default permission to read raw data.
- **Security/Audit:** reviews access logs and policy changes.

Use separate service accounts per workload, least privilege, and short-lived credentials when supported by the platform. Do not share a single admin account across publisher, gateway, and shadow consumer. Separate Secret read permissions from log or metric viewing permissions; users who only inspect results do not need payload access.

### 4.2. Network and workload isolation

Place the shadow environment in a dedicated namespace, network segment, or project. Deny inbound/outbound traffic by default, then open only necessary flows:

- Allow authenticated publishers to send to the mirror gateway.
- Allow the mirror gateway to forward data to the intended shadow service.
- Allow shadow to call mocked or approved dependencies.
- Block shadow from directly accessing production databases, payment systems, email, SMS, or external side-effecting services.
- Block administrative access from public networks; use controlled bastions or access gateways when operational access is needed.

Kubernetes NetworkPolicy can restrict Pod and namespace connectivity, but does not replace application-layer authentication or L7 policies. Combine NetworkPolicy with mTLS, service mesh authorization policies, or equivalent authentication. In cloud environments, apply security groups, firewall rules, private endpoints, and IAM along the same principles.

Illustrative NetworkPolicy allowing only Pods labeled `role=mirror-gateway` to send traffic to the shadow workload on port 8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-mirror-gateway
  namespace: shadow
spec:
  podSelector:
    matchLabels:
      app: checkout-shadow
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: traffic-mirror
          podSelector:
            matchLabels:
              role: mirror-gateway
      ports:
        - protocol: TCP
          port: 8080
```

For this policy to take effect, the cluster network plugin must support NetworkPolicy and namespace/pod labels must be trusted and managed properly. This config is only an ingress example; a separate egress policy is required to restrict which dependencies shadow may call. NetworkPolicy neither encrypts data nor authenticates HTTP-layer application identities.

### 4.3. Encryption and secret management

- Use TLS in transit between proxies, mirror gateways, and shadow; prefer mTLS when mutual workload authentication is needed.
- Encrypt queues, object storage, logs, and volumes containing mirror data using platform encryption at rest or managed keys.
- Store certificates, tokens, and keys in a secret manager; restrict read permissions and rotate periodically.
- Never embed credentials in manifests, images, logs, or broadly readable environment variables.
- Never mount production Secrets into shadow without approved justification; prefer dedicated narrow-scoped credentials.

## 5. Preventing shadow from causing production side effects

Traffic mirroring sends request copies to a test environment without blocking or altering original requests. This means shadow requests can trigger write logic or external service calls if not designed safely.

For instance, a mirrored order-creation request can make shadow create another order; a payment request can call the real payment gateway; a registration request can send an email or SMS a second time. Therefore:

- Use a separate database or anonymized dataset; never allow shadow to write to production databases.
- Mock or sandbox side-effecting dependencies such as payments, emails, SMS, webhooks, and partner systems.
- Disable workers, schedulers, cron jobs, or consumers that could process real transactions in shadow.
- Use read-only dependency modes when the goal is only read or performance testing.
- If write paths must be tested, use a sandbox environment and synthetic data that can be safely deleted.
- Tag mirrored requests so shadow does not replay or forward copies to other production systems.

Do not rely on a header like `X-Mirror: true` as the sole protection if clients can spoof that header. Authenticate the mirror source at the gateway and enforce policy at the shadow service.

## 6. Rate limiting, sampling, and system protection

Mirroring can nearly double downstream request processing. If production receives 10,000 requests/second and copies everything to shadow, the infrastructure needs extra compute, network, queue, and dependency capacity. When shadow overloads, it must never back-pressure production.

Control measures:

- Sample by percentage or approved routes, tenants, and request types.
- Apply rate limits and concurrency limits at the mirror gateway.
- Drop copies when shadow is slow or queues are full; never wait for shadow before returning production responses.
- Cap body sizes, processing timeouts, and retry counts.
- Prioritize routes needing testing; skip health checks, static assets, or requests lacking comparison value.
- Monitor shadow queue lag, drop rates, timeouts, CPU, memory, and network bandwidth.
- Provide a mirror kill switch independent of the production request path.

Mirroring is a secondary task. Dispatching copies must be asynchronous or non-blocking relative to the original response. When the mirror gateway fails, production must keep serving as designed.

## 7. Auditing, retention, and data deletion

Every access to the mirror stream must be traceable. Audit logs should record who or which workload accessed it, when, service, environment, purpose, data type, action, and outcome. Audit logs must not contain sensitive payloads; use request IDs or synthetic tokens if record identification is required.

Define the data lifecycle before enabling mirroring:

1. Identify everywhere copies are stored: memory, queues, disk, object storage, logs, or traces.
2. Set a maximum retention period matching test objectives; never keep copies indefinitely.
3. Automatically purge queues, objects, snapshots, dumps, and logs containing mirror data upon expiration.
4. At the end of a test run, revoke temporary credentials, certificates, and access permissions.
5. Check secondary copies, backups, and dead-letter queues against applied deletion policies.
6. Retain deletion evidence or completion status of lifecycle jobs.

If mirror data is used for extended testing or offline analysis, obtain separate approval for purpose, authorized users, retention, and storage location. Never treat non-production environments as places to store production data freely.

## 8. Configuration and operations example on Kubernetes

An illustrative architecture has three components: the production proxy creating copies, the mirror gateway filtering data, and the shadow service receiving sanitized payloads. The shadow namespace has its own NetworkPolicy, dedicated service account, and zero read access to production Secrets.

Example service account for shadow workloads:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-shadow
  namespace: shadow
automountServiceAccountToken: false
```

If the application does not need to call the Kubernetes API, disabling automatic token mounting reduces unnecessary credentials. If API access is required, create a Role/RoleBinding granting only the exact verbs and resources needed; never assign `cluster-admin` to shadow workloads.

Pre-enablement verification workflow:

```bash
# Confirm shadow namespace and workloads
kubectl get namespace shadow
kubectl get pods,services,networkpolicy -n shadow

# Check the service account attached to the Pod
kubectl get pod <shadow-pod> -n shadow \
  -o jsonpath='{.spec.serviceAccountName}'

# Inspect applied NetworkPolicy
kubectl describe networkpolicy allow-mirror-gateway -n shadow
```

These commands only read state; replace namespace, Pod, and policy names with actual environment values. Complete access control also requires checking proxy or service mesh mTLS/authorization, egress policies, dedicated secrets, auditing, and data deletion mechanisms.

## 9. Procedure for deploying traffic mirroring safely

1. **Define the goal:** document versions to compare, routes to mirror, metrics to collect, and run duration.
2. **Map data flows:** list headers, queries, bodies, metadata, logs, traces, and dependencies that may hold sensitive info.
3. **Choose minimization methods:** drop unneeded data; apply masking, tokenization, or synthetic data where structure is required.
4. **Place the sanitizer before the shadow zone:** verify copies are filtered before crossing the network or entering queues.
5. **Apply least privilege:** publisher, gateway, consumer, observer, and operator have distinct identities, permissions, and credentials.
6. **Isolate shadow:** restrict ingress/egress; block direct access to production databases or side-effecting services.
7. **Enable encryption and auditing:** TLS/mTLS, encryption at rest, access logs free of sensitive payloads.
8. **Start with low sampling:** measure shadow load, queue lag, drop rates, and confirm production latency is unchanged.
9. **Expand scope carefully:** increase sampling or open additional routes only after verifying data hygiene and access controls.
10. **Conclude and clean up:** disable mirroring, delete expired data, revoke credentials, and archive audit evidence.

## 10. Practice example: mirroring checkout requests without transferring customer data

Suppose a team wants to compare `checkout:v2` with production `v1`. Live requests include `customer.email`, `customer.phone`, `Authorization`, cookies, and payment details. The goal is testing `v2` order parsing, total calculation, and latency.

**Step 1 — Select required fields.** The team determines `order.items`, `quantity`, `currency`, simulated payment method type, and request ID suffice for most tests. Unnecessary emails, phone numbers, tokens, cookies, and card numbers are dropped.

**Step 2 — Transform before sending copies.** The proxy or sanitizer builds a shadow payload with a pseudonymous customer ID, preserving order structure and comparable values. If multiple requests from the same test customer must be linked, use a stable token that cannot reveal the original identity; never send the mapping table to shadow.

**Step 3 — Control the transport path.** The publisher sends filtered payloads to the mirror gateway over mTLS. The gateway accepts only authenticated publisher workloads and forwards solely to `checkout-shadow` in the shadow namespace.

**Step 4 — Isolate side effects.** `checkout-shadow` uses a sandbox database, payment simulator, and email mock. Its service account has no Kubernetes token if API access is unnecessary; NetworkPolicy allows only the mirror gateway and designated sandbox dependencies.

**Step 5 — Measure and observe.** The team compares total calculations, error rates, latency, and logs by request ID. Dashboards display only aggregated metrics; observers have no permission to read raw payloads.

**Step 6 — Conclude.** Once sufficient samples are gathered, the team disables mirroring, purges queues and test data per retention rules, revokes temporary certificates, and saves audit records. Production continues serving independently throughout.

## 11. Checklist for protecting the mirror stream

### Data

- [ ] Classified data in headers, queries, bodies, metadata, logs, and traces.
- [ ] Only fields required for test goals are copied.
- [ ] Credentials, cookies, tokens, API keys, and secrets are completely stripped.
- [ ] PII or sensitive business data is redacted, masked, tokenized, or replaced with synthetic data.
- [ ] Sanitizer executes before copies leave the trusted zone.
- [ ] Payloads that cannot be decoded/inspected are dropped or handled per safe policy.

### Access control and isolation

- [ ] Publisher, mirror gateway, shadow consumer, observer, and operator have distinct identities.
- [ ] Least-privilege permissions enforced; metric viewers cannot read payloads by default.
- [ ] Shadow isolated via namespace/NetworkPolicy/security groups and application-layer authentication.
- [ ] Data encrypted in transit via TLS/mTLS and encrypted at rest.
- [ ] Shadow cannot access production databases or side-effecting dependencies without approval.
- [ ] Audit logs record access and policy changes without storing sensitive payloads.

### Operations and lifecycle

- [ ] Sampling, rate limits, concurrency limits, and payload size caps in place.
- [ ] Mirroring never blocks production responses and has an independent kill switch.
- [ ] Dashboards monitor queue lag, drop rates, errors, and shadow resources.
- [ ] Retention limits, data deletion procedures, credential revocation, and secondary-copy checks defined.
- [ ] Mirror shutdown tested and production verified to operate normally.

Traffic mirroring is only safe when copies undergo data minimization before leaving the trusted zone, access is role-restricted, and the shadow environment cannot cause unintended production impact. Treat mirrored requests, logs, traces, and temporary stores as a single protected scope throughout the testing lifecycle.
