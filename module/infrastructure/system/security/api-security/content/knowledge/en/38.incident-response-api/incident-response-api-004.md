# Preserving Request, Audit, and Dependency Evidence

When an API security incident occurs, responders must answer fundamental questions: which requests occurred, who or which workload sent them, what decisions the gateway and application made, what data was read or modified, which dependencies participated, and which credentials and policies were in effect at that time. If logs are overwritten, traces are lost to sampling, queue messages are deleted, gateway configurations change, or secret versions can no longer be traced, determining scope and root cause becomes far harder.

Evidence preservation is part of API incident response. The goal is to retain data reliable enough to build a timeline, determine impact, test hypotheses, and support remediation. Evidence must have clear provenance, integrity, access controls, and retention periods. Collection must also protect personal data, tokens, API keys, and sensitive business content.

Not every log is complete evidence. Access logs may lack bodies; traces may be sampled; application logs may be altered by a compromised workload; timestamps across regions may drift; external providers may retain request IDs only briefly. Combine multiple independent sources, state limitations clearly, and preserve original data intact whenever possible.

## 1. What Is Evidence in an API Incident?

Evidence is data or an artifact that helps verify an event, security decision, or state change. In API systems, evidence can come from the edge, gateway, identity provider, application, database, queue, service mesh, cloud control plane, and external systems.

| Evidence Group | Examples | Questions It Helps Answer |
|---|---|---|
| Request/response | Method, route, timestamp, status, request ID, body hash | Which requests arrived and how did the server respond? |
| Authentication | Issuer, client ID, pseudonymized token ID, verification result | Which credentials were accepted or rejected? |
| Authorization | Principal, action, object reference, tenant, policy version, decision | Why was a request allowed or blocked? |
| Gateway/WAF | Route, rule ID, decision, upstream, rate limit | Which edge layers did the request cross and which rules handled it? |
| Application | Trace ID, operation ID, validation result, state transition | What did business logic execute? |
| Database | Audit record, transaction ID, commit time, row/version reference | What data changed and did the transaction commit? |
| Queue/event | Topic, partition, offset, message ID, retry/DLQ metadata | Which events were published, received, retried, or processed? |
| Dependency | Provider request ID, DNS, TLS, JWKS, secret version metadata | Which external components or configs participated? |
| Deployment/config | Image digest, release ID, config/policy hash, feature flag version | Which code and policies were running? |
| Cloud/control plane | IAM events, security groups, KMS events, workload identity | Which infrastructure or permissions changed? |

### 1.1. Distinguishing Logs, Traces, Metrics, and Audits

- **Logs** record events or messages at a single component. Logs can lack broader context and easily record too much sensitive data.
- **Traces** link spans of a request across multiple services. Traces help understand paths and latency, but are often sampled and not always complete.
- **Metrics** aggregate counts, rates, or latencies. Metrics excel at detecting anomalies but are usually insufficient to pinpoint a specific request.
- **Audit records** record security- or business-significant actions with actor, action, target, timestamp, and outcome. Audits require stricter modification/deletion controls and read permissions than ordinary operational logs.

Do not substitute traces for audits on sensitive operations. Even if trace sampling drops a request or truncates a span, an audit record must still exist for actions requiring auditing.

## 2. Determining Scope and Preservation Order

During incident response, evidence can disappear quickly due to log rotation, short retention, queue acknowledgements, cache eviction, autoscaling, pod restarts, or provider retention windows. Prioritize volatile and high-value sources.

Reference order:

1. Record detection time, discoverer, incident ID, and suspected scope.
2. Identify relevant services, endpoints, tenants, credentials, and dependencies.
3. Preserve logs, traces, and audits at risk of rotation or deletion.
4. Capture appropriate snapshots of queues, databases, workloads, or configs before making changes, provided it does not delay critical containment.
5. Record runtime state, deployments, policies, secret version metadata, and infrastructure.
6. Request providers or partners to preserve evidence by request ID and specific time window.
7. Once critical evidence is secured, proceed with containment, credential revocation, patching, or system isolation based on urgency.
8. Log all response actions, as responder actions also change system state.

The safety of people, data, and systems under active attack always takes priority. Never delay blocking harmful behavior solely to collect a non-essential artifact. When immediate containment is required, note which data could not be collected beforehand and why.

### 2.1. Defining the Time Window

Do not grab only a few minutes around an alert. An incident may begin with a credential leak, initial probing requests, or a policy change before any alert fired.

Identify:

- Earliest time of reliable indicators.
- Detection time and containment start time.
- Window during which credentials/keys may have been exposed.
- Retention period of each log source.
- Times of deployments, config changes, key rotations, or policy updates near the incident.
- Post-containment window to confirm the behavior stopped.

When exact start time is unknown, capture a wider window based on retention and narrow via correlation. Document assumptions and reasons for selecting the window.

### 2.2. Scope Across Requests and Dependencies

An API request may traverse multiple layers:

~~~mermaid
flowchart LR
    C[Client] --> E[CDN / WAF / Edge]
    E --> G[API Gateway]
    G --> I[Identity / Policy]
    G --> A[Application]
    A --> D[Database]
    A --> Q[Queue / Event bus]
    A --> U[Upstream provider]
    A --> S[Secret manager / KMS]
    E --> L[Central evidence store]
    G --> L
    I --> L
    A --> L
    D --> L
    Q --> L
    U --> P[Provider evidence request]
    S --> L
~~~

The list of sources to preserve depends on the actual path. For instance, a WAF-blocked request might never reach the application; webhooks might enter a queue before processing; service-to-service calls might use mTLS and bypass the public gateway.

## 3. Preserving Request and Response Evidence

Request evidence helps reconstruct callers, endpoints, timing, context, and outcomes. However, storing full request/response bodies indefinitely creates another sensitive data store. Designs must predefine which fields are logged, which must be redacted, and when raw artifacts must be retained under control.

### 3.1. Minimal Request Metadata

Typically useful fields:

| Field | Purpose | Notes |
|---|---|---|
| Timestamp and time source | Place request on timeline | Store UTC and timestamp source |
| Request/correlation/trace ID | Link components | IDs must propagate across gateway and services |
| HTTP method and route template | Identify action | Prefer route template over path containing sensitive IDs |
| Host/service/environment | Identify processing target | Do not leak internal topology in responses |
| Source IP/network | Investigate origin | Trust forwarded IPs only from configured proxies |
| TLS metadata | Identify connection | Record protocol, peer identity, or certificate fingerprint appropriately |
| Content type and body size | Analyze request | Avoid storing unnecessary bodies |
| Body hash | Verify integrity | Hashes do not replace origin proof |
| Authentication result | Know if credential was accepted | Never log tokens verbatim |
| Principal/client reference | Link caller | Use internal ID or pseudonymized value |
| Tenant/object reference | Determine data scope | Log only what is necessary per privacy policy |
| Authorization decision | Explain decision | Log action, policy version, and reason code |
| Response status and size | Know HTTP outcome | Do not log sensitive response bodies by default |
| Upstream/operation ID | Link downstream | Never log credentials in URLs/headers |

### 3.2. Headers to Keep and Headers to Strip

It may be necessary to keep headers like request ID, content type, user agent, forwarded metadata from trusted proxies, and provider event IDs. Headers that generally must be redacted or never logged verbatim:

- `Authorization`.
- `Cookie` and `Set-Cookie`.
- API key headers.
- Proxy authorization.
- Headers carrying session tokens, passwords, or client secrets.
- Internal headers carrying unnecessary personal data.

Use an allowlist of permitted headers to log rather than logging all headers and trying to redact afterward. Redaction must be tested because headers can vary in name, casing, or repetition.

### 3.3. Bodies and Raw Requests

For many APIs, metadata and body hashes suffice for initial investigation. When raw bodies must be preserved, such as for webhook signatures or disputed transactions:

- Collect only within the required scope and timeframe.
- Encrypt in transit and at rest.
- Separate read access for raw payloads from read access for metadata.
- Record the SHA-256 hash of the exact stored byte sequence.
- Record content type, encoding, size, and capture timestamp.
- Do not modify or normalize the original.
- Create a separate redacted working copy if analysts need to inspect it.
- Apply retention and legal holds per policy.

Never put access tokens, passwords, API secrets, or private keys into evidence bodies. If a raw body contains credentials or PII that cannot be stripped without destroying evidentiary value, store it in a restricted evidence zone, enforce case-based access control, and audit every access.

### 3.4. Body Hashing in a Java Application

Example computing SHA-256 over captured raw bytes:

~~~java
byte[] digest = MessageDigest.getInstance("SHA-256")
    .digest(rawRequestBody);

String bodySha256 = HexFormat.of().formatHex(digest);
~~~

Hashing detects artifact modification during verification. It does not prove who sent the request or where the artifact was captured. Link the hash with the request ID, capture source, timestamp, collector identity/agent, and a protected manifest. Do not hash a re-serialized parsed JSON object if the goal is verifying against the original raw bytes.

### 3.5. Response Evidence

Record status, response timestamp, response size, allowlisted response headers, error codes, and operation state. For write operations, also record transaction/operation IDs and commit results. Do not store responses containing full PII or secrets unless required. If raw artifacts must be kept, apply the same encryption, hashing, access control, and retention requirements as request bodies.

## 4. Preserving Authentication and Authorization Audits

In API incidents, "who sent the request?" and "why was the request permitted?" must be answered independently. A token may verify successfully while the policy is wrong; the principal may be valid while tenant context was spoofed; the gateway may log 200 while the application denied object-level authorization.

### 4.1. Authentication Evidence

Retain:

- Authentication mechanism and issuer/provider.
- Client ID or workload identity.
- Token ID (`jti`) or pseudonymized fingerprint where appropriate.
- Key ID (`kid`) or certificate fingerprint.
- Validation result and internal reason code.
- Authentication timestamp and policy/config version.
- Revocation/introspection state if applicable.
- Gateway/application instance handling the request.

Never store raw access tokens, refresh tokens, API keys, or private keys. If you need to prove a specific credential was used, use an identifier/fingerprint designed so it cannot be replayed as a credential.

### 4.2. Authorization Evidence

For sensitive actions, audit records should contain:

- Actor or service principal.
- Verified tenant context.
- Requested action/function.
- Object reference or resource type.
- Policy/role/scope version.
- Decision: allow/deny.
- Investigable reason code.
- Request ID, operation ID, and timestamp.
- Side effect or transaction outcome.

Avoid storing entire object data inside audits. Use internal object IDs or appropriate references and apply access controls matching sensitivity.

### 4.3. Preserving Policy Evidence

An authorization decision can only be interpreted accurately if the active policy is known. Keep:

- Policy bundle/version/hash.
- Role/permission mapping version.
- Tenant membership version or relevant state.
- Feature/config version if it affects endpoints.
- Gateway route/WAF rule version.
- Timestamp when the policy was loaded by the instance.

Do not keep only the current post-incident policy. Preserve the version in effect at request time, as policies often change during containment.

## 5. Preserving Logs, Traces, and Audit Trails

Logs, traces, and audits must be gathered from multiple layers while preserving origin and context. When a service is suspected of compromise, logs residing on that service alone may no longer be fully trustworthy; corroborate with gateways, brokers, cloud audits, or independent storage systems.

### 5.1. Operational Logs

Retain logs from:

- CDN/WAF/edge.
- API gateways/load balancers.
- Identity providers/token services.
- Applications and workers.
- Service meshes/sidecars.
- Databases, caches, and message brokers.
- Secret managers/KMS.
- Cloud control planes and deployment platforms.

Collect original log files/streams when possible, along with source, log group, partition, time range, filter/query, and export timestamp. Do not save only dashboard screenshots or filtered grep outputs without preserving the query and origin.

### 5.2. Distributed Traces

Traces link requests across gateways, services, and upstreams. Preserve:

- Trace IDs and span IDs.
- Parent/child relationships.
- Service name, version, and instance.
- Start/end timestamps and duration.
- Status/error attributes.
- Normalized peer services and dependency targets.
- Sampling decisions and collector/exporter metadata.

Traces may be sampled or spans dropped when collectors overload. Document trace completeness; never infer "no span" means "no request." If sensitive actions require complete auditing, emit audit events independently of tracing.

### 5.3. Immutable Audit Trails

For critical audits, use storage with modification/deletion controls, such as append-only, write-once retention, or appropriate object locks. Protect:

- Audit write permissions separated from read/delete permissions.
- Workloads unable to delete their own audits.
- Admin changes to retention/locks audited.
- Replication to an independently protected region/account when appropriate.
- Hashes/checksums or integrity verification mechanisms.
- Monitoring when audit pipelines stall or develop gaps.

Never declare logs "immutable" simply because they sit in object storage. Verify retention locks, administrative privileges, high-privilege account deletion capabilities, and audit procedures.

## 6. Preserving Dependency Evidence

APIs rely on many different systems. An incident may originate in or be amplified by a dependency. Preserve evidence from participating components even if they are not directly administered by the API team.

### 6.1. Gateway, WAF, and Edge

Collect:

- Active route and upstream mappings.
- WAF rule IDs, actions, and versions.
- Rate-limit decisions and non-sensitive bucket dimensions.
- TLS termination metadata and certificate versions.
- Request IDs, edge locations, and timestamps.
- Config deployment/rollback events.
- Related IP allowlists, origin access rules, and security groups.

If gateway configs changed after the incident, preserve the old snapshot/version and timestamp of the change. Never export only the current configuration.

### 6.2. Identity Provider, JWKS, and Key Management

Retain:

- Issuer metadata and JWKS document version/hash.
- `kid` used to verify tokens.
- Publish/remove timestamps for public keys.
- Resource server JWKS cache age/refresh results if available.
- Token introspection result metadata, excluding the token.
- Signing key rotation/revocation events.
- KMS/HSM key IDs, versions, operation metadata, and access audits.

Never export private keys or secret values to "keep evidence." Instead, preserve key identifiers, versions, policies, access events, and operation outcomes. If a private key was compromised, handle the key under incident procedures and specialized admin privileges.

### 6.3. Secret Manager

Useful evidence includes:

- Secret path/reference and version ID.
- Workload identity reading the secret.
- Timestamp, action, and allow/deny result.
- Token/lease issuance, renewal, and revocation metadata.
- Policy/auth method/role version.
- Secret rotation events and change references.
- Audit sink status.

Never put secret values, AppRole SecretIDs, Vault tokens, or cloud credentials into evidence packages. If you must identify which credential was used, correlate the secret version with outbound request IDs and provider account references without copying the secret value.

### 6.4. Databases and Data Stores

Collect:

- Database audit logs and authentication events.
- Transaction IDs, commit/rollback outcomes, and timestamps.
- Query templates or operation names; redact literals containing PII/secrets.
- Necessary object IDs/tenant references.
- Row/version or change data capture references if available.
- Backup/snapshot/WAL/binlog metadata where feasible.
- Database roles, grants, and schema/permission changes.

Never run investigative queries that modify data. If snapshots are needed, record snapshot ID, consistency point, and creation method. Remember data may change during capture; a snapshot does not necessarily reflect state at the exact request time.

### 6.5. Queues and Event Buses

Retain:

- Topics/queues, partitions, and offsets/sequences.
- Message IDs, event IDs, correlation IDs.
- Producer/consumer identities.
- Publish/consume/ack timestamps.
- Delivery counts, retry schedules, and DLQ reasons.
- Schema versions, payload hashes, and verification metadata.
- Broker ACL/config changes and retention settings.

If messages contain raw webhooks or PII, store them under restricted permissions. Never replay messages during collection just to see how handlers behave; replaying can trigger side effects. Use an isolated copy or an analysis environment lacking production write access.

### 6.6. Upstream Providers and Partners

Record:

- Provider name, account reference, and API version.
- Provider request/correlation IDs.
- Endpoints/operations, timestamps, and response statuses.
- TLS peer/certificate metadata when needed.
- Retries/timeouts/response body hashes.
- Webhook event IDs, delivery IDs, and signature key IDs.
- Tickets or preservation requests sent to the provider, recipient, and timestamp.

Providers may have short retention windows. Send preservation requests early, specifying request IDs, accounts, time ranges, and log types to retain. Never send unnecessary tokens, secrets, or customer data in support requests.

### 6.7. DNS, TLS, and Network Evidence

For incidents involving routing, SSRF, certificates, or upstream spoofing, keep:

- DNS queries/responses, resolvers, and TTLs.
- Records before/after changes and propagation timestamps.
- TLS version, cipher, certificate chain/fingerprint, and SNI.
- mTLS client identities or peer certificate metadata.
- Firewall/security group/network flow logs.
- Proxy egress destinations and policy decisions.
- Service mesh routing/identity/authorization events.

DNS and certificates can change rapidly. Save snapshots or metadata from the relevant period; current DNS queries do not prove a hostname resolved to the same IP in the past.

## 7. Time Synchronization and Timeline Construction

Distributed systems have multiple clocks: clients, edge, gateways, containers, databases, brokers, and providers. Unsynchronized timestamps can cause investigators to invert event ordering.

### 7.1. Time Normalization

- Store timestamps in UTC with explicit timezone markers.
- Keep original source timestamps; never overwrite them with ingestion time.
- Record collector/ingest timestamps separately when receiving data.
- Track NTP sources and node clock offsets.
- Record monotonic durations for latency if supported.
- Never assume client timestamps are trustworthy.
- Document clock precision and skew bounds.

### 7.2. Timelines with Sources and Confidence Levels

A good timeline records:

| UTC Time | Event | Source | Correlation | Confidence/Notes |
|---|---|---|---|---|
| 10:00:01.120 | Edge received request | WAF log | request ID | Edge timestamp |
| 10:00:01.145 | Gateway verified token | Gateway audit | request ID | Pseudonymized `kid` and issuer |
| 10:00:01.170 | Authorization allow | Policy audit | request ID | Policy version 42 |
| 10:00:01.220 | Database commit | DB audit | transaction ID | Confirmed commit |
| 10:00:01.250 | Provider timeout | Outbound trace | operation ID | Provider-side outcome unknown |

The values above are examples only. If a source has a 500 ms clock skew, record that offset rather than adjusting timestamps without keeping the original. Timelines can represent intervals or relative ordering when exact timing cannot be determined.

### 7.3. Correlation IDs Are Not Proof of Identity

Request IDs, trace IDs, and correlation IDs help link records, but can be client-supplied or reused if the system does not regenerate them at trust boundaries. Gateways should generate or validate IDs per policy, and record both client-supplied and internally assigned IDs if needed. Never use a correlation ID as an authorization credential.

## 8. Chain of Custody and Evidence Integrity

Chain of custody documents who created, collected, transferred, accessed, analyzed, and stored evidence, when, and using what tools. The goal is to prove artifacts were not altered outside control and all operations are traceable.

### 8.1. Information Required per Artifact

- Unique Evidence ID.
- Incident/case ID.
- Artifact name and description.
- Source system, related tenant, or account.
- Time range and timezone.
- Collector identity and approver if required.
- Tool/version and query/filter used to export.
- Capture and ingest timestamps.
- Size, format, and SHA-256 hash.
- Storage location and classification.
- Access history, transfers, and analysis copy references.
- Retention/legal hold state.

### 8.2. Sample Manifest

~~~json
{
  "incidentId": "INC-2026-0042",
  "evidenceId": "EV-00017",
  "source": "api-gateway-audit",
  "sourceAccount": "prod-platform",
  "timeRange": {
    "from": "2026-11-18T02:00:00Z",
    "to": "2026-11-18T02:30:00Z"
  },
  "capturedAt": "2026-11-18T03:10:00Z",
  "collector": "incident-response-role",
  "tool": "approved-log-exporter",
  "artifact": "gateway-audit-part-01.ndjson",
  "sizeBytes": 184320,
  "sha256": "example-digest-placeholder",
  "classification": "restricted",
  "original": true
}
~~~

The digest in the example is a placeholder, not a real hash. Manifests should be stored alongside artifacts or in a controlled evidence registry. Hashes must be computed over the exact exported file bytes; if files are compressed/converted, keep hashes of both originals and derivatives.

### 8.3. Hashes, Signatures, and Timestamps

SHA-256 detects file modifications when compared against recorded digests. However, an attacker with write access to both could modify the file and the manifest. Increase assurance by:

- Storing manifests in a permission-separated or append-only store.
- Signing manifests with a separate signing identity.
- Using trusted timestamps or independent audit systems when required.
- Protecting manifest signing keys in KMS/HSM.
- Verifying hashes on ingest, transfer, and before analysis.
- Keeping originals read-only; analyzing on working copies.

Never rely on a hash as sole proof of provenance. Hashes only verify byte consistency against a trusted digest; origin, timestamps, and chain of custody must be recorded separately.

### 8.4. Originals and Working Copies

Preserve original artifacts untouched after collection. If parsing, redacting, normalizing, or enriching is required:

1. Create a working copy.
2. Record the parent evidence ID and original hash.
3. Log the tool/version and transformation steps.
4. Compute a hash for the derived copy.
5. Never overwrite the original.

This ensures analysts can reproduce analyses and distinguish source data from responder interpretations.

## 9. Protecting Personal Data and Secrets in Evidence

Evidence may contain customer data, payment details, tokens, API keys, session cookies, or identifying information. Preservation does not mean unbounded collection.

### 9.1. Data Minimization

- Collect only endpoints, tenants, timeframes, and fields needed for investigation.
- Use pseudonymized principal/object references when direct values are unnecessary.
- Redact PII from working copies and dashboards.
- Retain raw payloads only with explicit justification.
- Separate less-sensitive metadata from restricted raw artifacts.
- Enforce retention and deletion per policy/legal hold.

### 9.2. Do Not Expose Credentials

Never place the following into manifests, tickets, chats, or ordinary logs:

- Access/refresh tokens.
- API keys and client secrets.
- Passwords and session cookies.
- Private signing keys.
- Vault tokens and AppRole SecretIDs.
- Database passwords or cloud credentials.

When investigating credential usage, use token IDs, key IDs, certificate fingerprints, secret version IDs, or safe hashes/fingerprints. If an exposed credential must be preserved as an artifact, store it in a restricted evidence store with specialized permissions; never copy it into standard reports.

### 9.3. Encryption and Access Control

Evidence must be encrypted in transit and at rest. Read access should follow incident roles and case assignments. Separation of duties:

- Collectors can export but cannot delete evidence themselves.
- Analysts can read working copies but cannot alter originals.
- Incident commanders approve access scope.
- Custodians manage retention, transfers, and legal holds.
- Auditors can inspect access history without reading raw secrets.

Every access to restricted artifacts must be audited. Never use a single shared bucket or share broadly accessible to the entire engineering team.

## 10. Phased Evidence Collection Process

### 10.1. Detection and Triage Phase

1. Open an incident/case ID and assign an incident commander.
2. Record detection time, alert source, and reporter.
3. Identify potentially involved APIs, services, tenants, and credentials.
4. Record request IDs, trace IDs, provider event IDs, or transaction IDs from alerts.
5. Check retention periods to spot sources about to expire.
6. Designate an evidence custodian and artifact storage location.

### 10.2. Preservation Phase

1. Export logs/audits from independent sources before retention expires.
2. Record queries, filters, time ranges, sources, and export timestamps.
3. Capture active config, policy, and deployment versions.
4. Snapshot queues/databases/workloads when needed and authorized.
5. Request providers retain logs by request ID.
6. Compute hashes, create manifests, and verify artifacts.
7. Place originals into read-only/retention-locked storage.
8. Log all transfers and accesses.

### 10.3. Containment and Recovery Phase

1. Block harmful routes, accounts, keys, or sources to the necessary degree.
2. Revoke tokens, keys, certificates, or secrets at the issuing system.
3. Update gateway/WAF/policies and record change IDs/versions.
4. Isolate affected workloads/tenants if needed.
5. Keep evidence of containment actions and their outcomes.
6. Restore services via canary and verify security invariants.
7. Reconcile transactions, queues, and provider states to prevent duplicate side effects.

### 10.4. Analysis and Closure Phase

1. Build a timeline from independent sources.
2. Identify affected actors, endpoints, objects, tenants, and operations.
3. Distinguish verified facts from hypotheses.
4. Assess read/modified/deleted data or exposed credentials.
5. Document evidence limitations and visibility gaps.
6. Verify remediations with tests or telemetry.
7. Determine legal holds, retention, and post-incident access controls.
8. Finalize reports, lessons learned, and action owners.

## 11. Evidence for Common API Scenarios

### 11.1. Suspected BOLA or Cross-Tenant Access

Retain:

- Request ID, method, route template, and object reference.
- Verified principal/tenant context.
- Authentication result and pseudonymized token ID.
- Authorization decision, policy version, and reason code.
- Database transaction/audit records.
- Response status/size and operation state.
- Related list/search/bulk requests.

Correlate gateway, application, and database. A 200 at the gateway does not prove data was returned; a 403 at the application does not prove a query did not read the object first. Inspect query order, response serialization, and transactions.

### 11.2. Suspected Token/API Key Exposure

Retain:

- Key/token ID, issuer, client, scope, and expiry.
- Authentication successes/failures by endpoint.
- Secret manager access audits and secret version metadata.
- API key last-used, source network, and provider request IDs.
- Rotation/revocation events and propagation status.
- Related CI/CD, repository, artifact, or log access events.

Never put raw credentials into reports. Revoke at the issuer/provider and verify every instance receives revocation status. For offline JWTs, check JWKS caches, denylists, or session states rather than just looking at logout logs.

### 11.3. Suspected SSRF via Outbound Integration

Retain:

- Redacted request input sufficient to prove the submitted URL/hostname.
- URL validation decision and allowlist/policy version.
- DNS queries/answers at request time.
- Egress proxy/firewall flows and destination IP/port.
- TLS SNI, peer certificate fingerprint, and hostname verification results.
- Service identity and outbound credential reference/version (not values).
- Provider responses/request IDs and timeouts/retries.

Never rely solely on a current DNS lookup to conclude historical destinations. Flow logs or resolver logs from the incident timestamp are required. If redirects occurred, preserve each hop and validation outcome.

### 11.4. Suspected Forged or Replayed Webhooks

Retain:

- Restricted raw body or hash of the exact raw bytes.
- Signature header metadata, timestamp, and key ID.
- Verification result/reason code and policy version.
- Provider account, event ID, and delivery ID.
- Queue topic/partition/offset, message hash, and retry/DLQ history.
- Inbox/idempotency records and domain transactions.

Never record the signing secret. If re-verification is needed, use the key inside a controlled investigative environment; never embed secrets in the evidence package.

### 11.5. Suspected Abuse or Credential Stuffing

Retain:

- Request rates by IP/network, principal, client, and endpoint.
- Authentication failure reason codes.
- Rate-limit bucket decisions and policy versions.
- WAF/bot/challenge decisions.
- Account lockouts, password resets, or MFA events.
- Retry patterns and source distributions.

Minimize personal data on dashboards; use aggregates and pseudonymous identifiers when possible. Never treat a single IP alone as definitive proof of an individual's identity.

## 12. Databases, Queues, and Indeterminate Side Effects

During incidents, timeouts can occur after a database commit or provider transaction succeeds, while the response never returns. Evidence must be preserved to avoid wrong conclusions and prevent replays causing duplicate side effects.

### 12.1. Transaction Evidence

Record:

- Operation ID and pseudonymized idempotency key reference.
- Database transaction ID and commit/rollback state.
- Outbox event ID and publish outcome.
- Provider request ID and response/timeout.
- Current business state and state-transition history.

Never assume an HTTP timeout means the transaction failed. Check operation/idempotency records and reconcile with the provider before retrying financial operations.

### 12.2. Queue Evidence

Preserve the original message, offset, delivery count, ack state, and retry schedule. If replay is needed for inspection, make a copy in an isolated environment, strip production write permissions, and use provider/database stubs. Replaying directly in production can alter evidence and create duplicate transactions.

## 13. Evidence Collection When Workloads or Control Planes Are Compromised

If an attacker holds privileges on a pod, VM, gateway, or cloud account, logs on that component itself may be deleted or altered. Prioritize independent sources:

- Central log/trace collectors running under a separate identity.
- Cloud audit trails stored in an independently protected account.
- Gateway/WAF logs outside the application cluster.
- Database audits emitted by managed database services.
- Broker audits and immutable topic archives if present.
- KMS/secret manager audits.
- CI/CD audits, image registry digests, and deployment controller history.
- Network flow logs or egress proxies.

### 13.1. Runtime Snapshots

Filesystem, container image, pod metadata, or memory snapshots can be useful, yet often contain secrets, tokens, and user data. Require approvals, narrow scopes, encryption, and restricted storage. Note whether snapshots were captured before or after isolation/restart; capturing itself can change runtime state.

### 13.2. Image and Deployment Provenance

Retain:

- Image digests and registry references.
- Source commit/build IDs.
- CI workflow/run IDs and actors.
- SBOMs/signatures/attestations if present.
- Deployment events, rollout histories, and rollbacks.
- Runtime config/policy hashes.
- Admission/security policy decisions.

Image tags can be moved; digests provide a more immutable reference to identify which artifact actually ran. Never record only tags like `latest` or `production`.

## 14. Evidence Manifests and Registries

An incident involves many artifacts from many sources. An evidence registry tracks which artifacts were collected, who holds them, sensitivity classifications, and verification statuses.

Suggested fields:

| Field | Content |
|---|---|
| `evidence_id` | Unique ID |
| `incident_id` | Related case |
| `source_system` | Gateway, app, DB, queue, provider... |
| `source_reference` | Log group, partition, transaction, or request reference |
| `time_range` | Original time window and timezone |
| `collected_by` | Collector identity |
| `collected_at` | Capture timestamp |
| `artifact_hash` | SHA-256 of file bytes |
| `integrity_status` | Hash/signature verification result |
| `classification` | Internal, confidential, restricted... |
| `storage_reference` | URI/ID in evidence store |
| `parent_evidence_id` | Original artifact if this is a derivative |
| `access_history` | Access audit reference |
| `retention/legal_hold` | Expiration date or hold state |

Do not embed secret values or sensitive data directly into registry metadata. Metadata itself needs access controls because tenant names, objects, or provider accounts may be sensitive.

## 15. Testing Evidence Preservation Capabilities

Evidence processes must be rehearsed prior to incidents. Test both successful collection and observability failure scenarios.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Request correlation | Request passes gateway, app, DB, and queue | Can be linked via request/operation IDs |
| Header redaction | Request contains Bearer token/cookie/API key | Standard artifacts contain no credentials |
| Body integrity | Capture raw body and compute hash | Hash matches consistently on original verification |
| Transformation | Create redacted/normalized copy | Original remains intact; manifest links derivative |
| Clock skew | Nodes have drifted clocks | Timeline keeps original timestamps and logs offsets |
| Trace sampling | Traces sampled or collector drops spans | Audits still contain records for mandatory actions |
| Log rotation | Incident window exceeds default retention | Export/retention process and alerts exist |
| Audit tampering | Workload tries to delete its own logs | Blocked or independent copy preserved |
| Evidence access | Non-case user opens raw payload | Access denied and audited |
| Hash verification | Artifact altered after capture | Integrity check fails |
| Provider retention | Provider about to purge logs | Preservation request procedure exists |
| Secret evidence | Collect secret manager audits | Path/version/actor present, no secret values |
| Queue replay | Analyst tests processing message | Isolated copy used, no production side effects |
| Containment record | Key revoked and policy changed | Actor, change ID, version, and timestamp recorded |
| Restore | Restore evidence backup | Hash, manifest, ACL, and retention verified |

### 15.1. Tabletop Exercise

A drill scenario might be: an API returns 200 to a request reading another tenant's invoice; afterward, gateway policies are updated, pods are restarted, and the provider retains logs briefly.

Responders must:

1. Locate the request ID and open an incident.
2. Preserve gateway/app/DB audits before retention deletes them.
3. Identify the principal, tenant, and policy version at request time.
4. Check database queries and response serialization.
5. Determine what data may have been returned.
6. Record policy updates, pod restarts, and containment timestamps.
7. Generate manifests, hashes, and chain of custody.
8. State missing evidence and conclusion certainty levels.

Evaluate collection time, completeness, traceability, and whether additional sensitive data was exposed.

## 16. Roles and Access Controls During Incidents

Separating roles prevents a single person from collecting, editing, analyzing, and deleting evidence without oversight.

| Role | Responsibility |
|---|---|
| Incident commander | Decide scope, prioritize containment, and coordinate |
| Evidence custodian | Manage registry, originals, manifests, and chain of custody |
| Collector | Export from approved sources, generate hashes, and record metadata |
| Analyst | Analyze working copies, record hypotheses, and summarize results |
| Service owner | Provide architecture, dependencies, and business explanations |
| Security/platform operator | Execute containment, revocations, policy/deployment changes |
| Legal/privacy | Guide preservation, disclosure, retention, and legal holds |

Break-glass permissions require time limits, approvals, and auditing. Never use shared, untraceable admin accounts. When an incident ends, revoke temporary privileges and review access history.

## 17. Common Mistakes

- **Keeping only application logs:** misses gateway, identity, database, queue, or provider records.
- **Saving only dashboard screenshots:** loses raw sources, queries, and metadata.
- **Logging full request headers/bodies:** creates another store of tokens, PII, and secrets.
- **Redacting originals:** destroys ability to verify raw evidence.
- **Keeping only hashes:** leaves no artifact to analyze; hashes also do not prove provenance.
- **Omitting collector/time range:** makes exports irreproducible.
- **Trusting client timestamps:** can distort timelines.
- **Ignoring clock offsets:** causes distributed events to be ordered incorrectly.
- **Assuming traces are complete:** sampling and collector drops can omit spans.
- **Letting workloads delete their own audits:** attackers can erase tracks.
- **Exporting secret values for investigation:** introduces new compromise risks.
- **Omitting policy/config versions:** shows decisions without knowing which rules were active.
- **Replaying queues in production:** mutates state and creates duplicate side effects.
- **Querying only current DNS:** does not prove destinations at the time of the incident.
- **Forgetting provider retention:** external evidence expires before preservation requests are sent.
- **Omitting containment actions:** timelines cannot distinguish attacker behavior from responder actions.
- **Not testing restores:** backups may miss artifacts or lose integrity.
- **Retaining evidence indefinitely:** increases privacy risk and violates retention policies.

## 18. Pre-Release Checklist

- [ ] Evidence source inventory exists for edge, gateway, identity, app, DB, queues, and dependencies.
- [ ] Request IDs/trace IDs/operation IDs correlate across services.
- [ ] Route templates and metadata are logged without leaking unnecessary objects/PII.
- [ ] Authorization, authentication, and policy versions have dedicated audits for sensitive actions.
- [ ] Sensitive headers are allowlisted/redacted before logging.
- [ ] Raw bodies are retained only with justification, encryption, and access controls.
- [ ] Hashes are computed on exact original artifacts; derivatives link to parents.
- [ ] UTC timestamps, ingest times, and clock offsets are stored separately.
- [ ] Trace sampling is distinguished from audit completeness.
- [ ] Export procedures exist for gateway/WAF, JWKS, secret manager, KMS, and provider evidence.
- [ ] Database transactions and queue offsets/retries/DLQs are traceable.
- [ ] Policies, configs, deployment image digests, and key versions at request time are preserved.
- [ ] Evidence manifests record source, collector, time range, hash, and classification.
- [ ] Originals are read-only; analysis runs on working copies.
- [ ] Evidence stores have encryption, retention locks/legal holds, and access audits.
- [ ] Collector, analyst, custodian, and break-glass permissions are separated.
- [ ] Provider preservation requests specify request IDs and time ranges.
- [ ] No tokens, API keys, private keys, or secret values are placed in normal reports.
- [ ] Tests cover hash integrity, redaction, clock skew, log rotation, and restore.
- [ ] Tabletop exercises and pre/post-containment collection runbooks exist.

Preserving request, audit, and dependency evidence helps responders reconstruct what happened and prove why conclusions were reached. When data sources are mapped in advance, original artifacts stay intact, hashes/manifests and chain of custody are managed, and secrets and personal data are protected by permissions and retention policies, API investigations become more reliable and create less additional risk during incident handling.
