# Webhook sender

A webhook sender is the component that actively dispatches HTTP requests to registered endpoints when an event occurs in the system. For example, an application sends an `order.created` event to a partner system, a `payment.completed` notification to an accounting service, or a `security.alert` to a monitoring platform. Webhooks enable near-real-time integration without requiring recipients to poll continuously.

Within message and integration attack surface management, a webhook sender generates outbound traffic to destinations that may be supplied by users, tenants, or partners. Consequently, key risks extend beyond whether requests are signed. Senders can be abused to reach internal networks, cloud metadata, or administrative services if URLs are unvalidated; they can leak data if payloads are overly broad; they can be used to send spam or generate load; and they can replay events if retries, timestamps, or idempotency are poorly designed. Receiver endpoints, delivery queues, signing secrets, subscription configs, and control planes also belong to the attack surface.

The objective is to inventory all webhook endpoints, event subscriptions, tenants, data sources, credentials, network egress, and delivery workers; verify endpoint ownership; restrict URLs and network destinations; sign requests per explicit protocols; protect payloads; govern retries/replays; and monitor the entire delivery lifecycle. Inventories must link endpoints to owners, tenants, event types, destination domains, verification statuses, auth methods, secret references, network policies, retry policies, and test evidence.

## 1. What is a webhook sender?

A webhook sender is a service that sends HTTP requests to a URL when matching events occur. Senders typically consume internal events, resolve subscribers, construct payloads, sign requests, enqueue deliveries, and dispatch requests via workers.

A typical flow:

1. The application emits a business or system event.
2. An event broker or webhook service receives the event.
3. A subscription resolver identifies the tenant and endpoints subscribed to that event.
4. A payload builder selects only authorized fields for transmission.
5. The sender attaches an event ID, timestamp, and signature.
6. A delivery queue stores the job with required metadata.
7. A worker enforces destination policies and dispatches the HTTPS request.
8. The sender records status, latency, attempt count, and response metadata.
9. When needed, the sender retries per policy or routes the job to a dead-letter queue.

Webhooks generally operate with at-least-once semantics: an event may be delivered multiple times if responses are lost or the sender cannot confirm whether the receiver finished processing. Receivers require idempotency; senders require stable event IDs and bounded retries.

## 2. Where does a webhook sender sit in the integration attack surface?

A webhook sender connects multiple assets and trust boundaries:

| Component | Role | Risks to assess |
|---|---|---|
| Subscription API | Create, edit, pause, and delete endpoints | Unauthorized destination changes |
| Endpoint registry | Store URLs, tenants, events, and verification state | SSRF, ownership gaps, secret exposure |
| Event source | Emit business events | Event spoofing, overcollection |
| Event broker | Buffer and distribute events | Queue access, message tampering, backlogs |
| Payload builder | Select and serialize data | Data leakage, injection, schema drift |
| Signing service | Generate signatures and manage secrets | Key exposure, faulty signing |
| Delivery worker | Send outbound HTTP requests | SSRF, egress abuse, resource exhaustion |
| Retry scheduler | Schedule retries | Replays, retry storms, duplicate deliveries |
| Receiver endpoint | Receive and process events | Receiver compromise, response abuse |
| Admin console | Administer integrations | Privilege abuse, cross-tenant access |
| Logs/metrics | Record deliveries and errors | Payload/secret leakage, weak auditing |
| Cloud/network layer | DNS, proxy, NAT, firewall, and egress | Private network reachability |

Webhooks may be configured by customer admins, partner operators, or internal automation. Explicitly document who can create endpoints, approve destinations, choose event types, and view delivery histories.

## 3. Trust boundaries and data flow

Webhook senders ingest events from internal systems, yet destinations usually lie outside the sender's administrative control. URLs, DNS records, redirects, and receiver HTTP responses must all be treated as untrusted data.

```mermaid
flowchart TD
    E[Internal Event Source] --> B[Event Broker]
    B --> S[Subscription Resolver]
    S --> P[Payload Builder]
    P --> Q[Delivery Queue]
    Q --> W[Isolated Webhook Worker]
    W --> V[Destination and Egress Policy]
    V --> R[External Receiver]
    K[Signing Key Store] --> W
    W --> O[Delivery Result / Observability]
    A[Admin Identity] --> C[Subscription Control Plane]
    C --> S
```

Critical boundaries:

- **Event source-to-webhook service:** events require valid schemas, producer identities, and emission authorization.
- **Tenant-to-endpoint registry:** tenants may manage only endpoints belonging to their own tenant.
- **Payload builder-to-queue:** payloads and metadata must be controlled, encrypted, and governed by retention.
- **Worker-to-destination:** URLs and DNS records may change or point to untrusted networks.
- **Worker-to-secret store:** workers may read only signing keys or credentials for the exact target endpoint.
- **Receiver-to-sender response:** status codes, headers, bodies, and redirects are all untrusted.
- **Operator-to-control plane:** changes to endpoints, event scopes, and secrets must be audited.

Never assume an endpoint registered once remains safe indefinitely. DNS, redirects, endpoint ownership, and network routes can change over time.

## 4. Endpoint registration and ownership verification

Endpoint registration decides where the sender transmits data. If users can register arbitrary URLs without verification, the sender can act as a proxy into internal systems or leak data to unauthorized third parties.

Registration workflows should:

- Require the registrant to hold integration-management permissions for the tenant.
- Validate URL syntax and scheme; allow HTTPS only in production barring approved exceptions.
- Reject URLs containing usernames/passwords or embedded credentials in the authority.
- Normalize hostnames, ports, and paths per explicit rules.
- Verify domain or endpoint control via a time-limited nonce challenge.
- Bind the endpoint to a specific tenant, owner, purpose, and event types.
- Require re-verification when changing hostnames, ports, or significant destination properties.
- Audit creates, verifications, edits, pauses, and deletes.
- Maintain revocation workflows when owners or integrations cease validity.

One verification method sends a random challenge token to the endpoint and requires the endpoint owner to echo it via a defined verification flow. Challenges must expire, remain single-use, and not be treated as proof that every path on the domain is safe.

Do not verify domain ownership solely via email if email does not prove control over the receiving endpoint. For internal or approved partner integrations, allowlists and onboarding reviews can replace public challenges.

## 5. URL validation and SSRF prevention

Server-side request forgery (SSRF) occurs when an attacker tricks the sender into reaching destinations accessible to the sender that the user is unauthorized to access directly. Webhook senders are classic SSRF surfaces when destinations are user-supplied.

Destinations to block by policy:

- IPv4 and IPv6 loopback addresses.
- Private IPv4 ranges and IPv6 unique-local addresses.
- Link-local addresses.
- Multicast, unspecified, reserved, and special-use ranges.
- Cloud instance metadata and service discovery endpoints.
- Kubernetes APIs, node management, control planes, and internal admin services.
- Internal domains, non-public hostnames, or suffixes reserved by the organization.
- IP addresses or ports outside integration allowlists.

Controls must handle both hostnames and IP addresses:

1. Parse URLs using standard libraries; never hand-roll simplistic parsers.
2. Permit only policy-approved schemes, ports, and hostnames.
3. Normalize IDNA, trailing hostname dots, IPv4/IPv6 literals, and alternative address representations.
4. Resolve all A/AAAA records and inspect every returned IP address.
5. Reject if any resolved address lies in prohibited ranges or outside allowlists.
6. Pin the actual connection to the validated address to prevent DNS rebinding.
7. Verify the TLS certificate against the original hostname.
8. Enforce network egress policies as an independent defense layer.

Never check hostnames only at registration time. DNS can change between validation and delivery; workers must enforce policies at connection time. If proxies are used, determine whether proxies perform DNS resolution and at which hop policy enforcement occurs.

## 6. DNS rebinding, redirects, and live connections

DNS rebinding can make a legitimate hostname resolve to an internal address at connection time. A one-time DNS check at endpoint creation cannot stop this.

Mitigations:

- Resolve and validate destinations immediately prior to opening connections.
- Pin or bind validated IPs to the outbound socket while preserving the hostname for TLS SNI and certificate verification.
- Revalidate when establishing new connections; avoid uncontrolled DNS caching.
- Handle IPv4, IPv6, and special address formats consistently.
- Disable redirects by default.
- If business logic requires redirects, cap hop counts and re-validate scheme, hostname, DNS, IP, and port at every hop.
- Disallow HTTPS-to-HTTP downgrades on redirects.
- Never forward Authorization, Cookie, or custom secret headers across hosts.
- Log actual destination IPs in audit metadata without recording credentials.

HTTP clients may follow redirects or honor proxy environment variables automatically. Configurations must disable uncontrolled behaviors and verify libraries do not silently bypass destination policies.

## 7. Network egress isolation

Application-level URL validation is necessary, yet bugs or parser-vs-network-stack discrepancies can occur. Network egress policies add an independent layer if the sender is abused.

Design:

- Run webhook workers in dedicated subnets or isolated network zones.
- Block outbound traffic to private, loopback, link-local, and management networks by default.
- Permit only required DNS resolvers, proxies, and destination classes.
- Use egress proxies or firewalls enforcing hostname/IP/port policies where appropriate.
- Separate webhook workers from services holding database, control-plane, or metadata access.
- Never attach broad cloud instance roles to workers.
- Block worker access to metadata services unless strictly needed.
- Restrict network paths to Kubernetes APIs, node agents, and admin endpoints.
- Capture flow logs and alert on out-of-policy outbound attempts.

Reaching partner endpoints on the Internet does not require granting workers access to the entire Internet and internal networks. Define destination zones and limit egress per the threat model.

## 8. HTTP clients, proxies, and transport configuration

The sender's HTTP client is a security dependency. Default behaviors may follow redirects, honor environment proxies, pool connections, attach default headers, or accept invalid certificates if misconfigured.

Review:

- Certificate verification enabled using an appropriate trust store.
- Hostname verification never disabled.
- Redirects disabled or governed by per-hop validation policies.
- Proxy configuration strictly controlled, never read from user input.
- Connect timeouts, read timeouts, and total deadlines enforced.
- Response body size capped.
- Connection pools and concurrent connections bounded.
- Cookie jars never shared across destinations.
- Credentials never forwarded automatically across host changes.
- HTTP protocol negotiation and connection reuse compatible with proxies/receivers.
- DNS resolution and socket destinations auditable.

Never share an HTTP session across tenants if the session holds cookies, client certificates, or per-endpoint credentials. Isolate connection pools by trust context or avoid storing auth state across destinations.

## 9. TLS and server authentication

Webhook senders regularly transmit business payloads over the Internet. TLS protects confidentiality and integrity in transit while authenticating the server when clients validate certificates properly.

Requirements:

- Require HTTPS for production endpoints.
- Verify certificate chains, hostnames, and validity windows.
- Never allow tenant configurations to disable certificate validation.
- Use supported, up-to-date TLS policies.
- Monitor certificate expiration and handshake failures.
- Never send sensitive payloads over cleartext HTTP.
- For high-assurance integrations, evaluate mTLS or private connectivity to partners.
- When using mTLS, manage client certificates per endpoint/tenant with rotation and revocation.

TLS does not confirm that an endpoint is authorized to receive a particular event type. Senders still require endpoint ownership verification, authorization, and payload scoping.

## 10. Request signing with HMAC

Request signing lets receivers verify a request genuinely originated from a sender holding the signing secret and was not altered in transit. A common pattern uses HMAC-SHA256 over the raw request body combined with a timestamp.

Illustrative header example:

```http
POST /hooks/events HTTP/1.1
Content-Type: application/json
X-Webhook-Id: evt_01JEXAMPLE
X-Webhook-Timestamp: 1795867200
X-Webhook-Signature: v1=hex_encoded_hmac
```

Signatures can be computed over the timestamp, separator, and raw body bytes. Both sender and receiver must agree precisely on algorithm, encoding, header names, timestamp units, and canonicalization. Never sign parsed and re-serialized JSON if byte representations can differ between parties.

Principles:

- Use HMAC-SHA256 or an organization-approved algorithm.
- Use high-entropy random secrets unique to each endpoint or integration.
- Sign raw body bytes and timestamp per the defined format.
- Include a signature version to allow algorithm upgrades.
- Never place secrets in URLs, payloads, logs, or dashboards.
- Never rely on unkeyed checksums as authentication proof.
- Never compute signatures over a different body than the bytes actually transmitted.
- Maintain shared test vectors for senders and receivers.

Pseudocode example:

```text
signed_content = timestamp + "." + raw_body
signature = HMAC_SHA256(endpoint_secret, signed_content)
header = "v1=" + HEX(signature)
```

Pseudocode illustrates the principle only. Production implementations must standardize byte encodings and verification; receivers should use constant-time comparisons.

## 11. Timestamps, replay protection, and event identity

A validly signed request can still be intercepted and replayed if receivers do not verify timestamps and event identities. Timestamps bound replay windows; event IDs catch duplicate deliveries.

Design:

- Send timestamps in a consistent unit and format.
- Receivers accept timestamps only within an allowed skew window.
- Event IDs remain stable across every retry of the same event.
- Receivers store processed event IDs for a window aligned with retry/replay durations.
- Endpoint ID, event ID, and timestamp may be included in signed content.
- Never generate a new event ID per retry.
- Define clock-skew handling and time synchronization.
- Record duplicates/replays without repeating side effects.

Webhook delivery is usually at-least-once, so legitimate duplicates happen. Receivers need idempotency; senders must retry with the same event identity and avoid treating duplicate responses as security errors if the protocol permits them.

## 12. Secret lifecycle and rotation

Signing secrets are credentials capable of spoofing webhooks if exposed. Secrets must be managed per endpoint with clear lifecycles.

Controls:

- Generate secrets using a cryptographically secure random generator.
- Store secrets in a controlled secret manager or vault.
- Provision unique secrets per endpoint/tenant; avoid global secrets.
- Permit only workers delivering to an endpoint to read its secret.
- Never return full secrets via APIs after initial creation.
- Support rotation with time-bounded overlap periods.
- Support key IDs/versions so receivers know which key signed the request.
- Revoke old secrets after verifying receivers have migrated.
- Audit secret creation, rotation, revocation, and access.
- Never log signing inputs, secrets, or sensitive request headers.

Rotations need outage-free workflows: generate a new key, distribute over a secure channel, begin signing with the new key, have the receiver accept both keys during a transition period, then revoke the old key. Overlap periods should be short and monitored.

## 13. Payload minimization and data classification

Webhooks often cross organizational boundaries to external systems. Payloads must carry only data the receiver requires to process the event rather than sending entire records out of convenience.

Practices:

- Define event schemas and purposes per subscription.
- Include only approved fields.
- Classify personal, financial, secret, and internal data.
- Supply reference IDs so receivers fetch additional data via authenticated APIs when needed.
- Redact tokens, passwords, private keys, session IDs, and internal metadata.
- Avoid transmitting full objects, audit histories, or unrelated fields.
- Segregate sensitive event types and require dedicated approvals/contracts.
- Support payload versioning and schema evolution.
- Assess retention and read permissions for payloads stored in queues, retry stores, and logs.

Larger payloads amplify the impact of endpoint compromises, queue leaks, and log exposure. Data minimization mitigates risk right at the source.

## 14. Event schemas, serialization, and injection

Payloads require clear schemas, versions, and event identities. Senders must serialize using standard JSON libraries rather than string concatenation or unsafe template interpolation.

Fields to consider:

| Field | Purpose |
|---|---|
| id | Stable event ID across retries |
| type | Registered event type |
| created_at | Event occurrence timestamp |
| sent_at | Delivery attempt timestamp |
| version | Schema version |
| tenant_ref | Tenant reference without leaking extra data |
| data | Minimal classified payload |

Review:

- Data types, lengths, and required fields validated.
- Field names and event types allowlisted.
- JSON escaping handled by the serializer.
- Tenants disallowed from supplying arbitrary raw headers, raw HTTP methods, or arbitrary bodies.
- Templates or scripts never evaluated from event payloads.
- Event data never interpolated into shell commands, URL paths, or query strings.
- Payloads bounded in size and nesting depth.
- Schema versions compatible with a documented deprecation process.

If receivers verify signatures over payloads, senders must sign the exact final serialized byte sequence. Never alter bodies after generating signatures.

## 15. Tenant isolation and subscription authorization

Multi-tenant webhook services must ensure tenants manage only endpoints, secrets, events, and deliveries belonging to their own tenant.

Review:

- Derive tenant identity from authenticated sessions/tokens rather than trusting body values.
- Enforce ownership checks in APIs before create, update, pause, test, rotate, and delete.
- Scope delivery history queries by tenant and endpoint.
- Bind secret references to endpoints and tenants.
- Event routers must never dispatch tenant A events to tenant B endpoints.
- Subscriptions must not let tenants register for internal events or out-of-scope data.
- Admin/support cross-tenant access requires approvals, audits, and expiration.
- Cache keys and queue partitions must not mix tenant data.
- Retry workers revalidate tenant/endpoint bindings prior to delivery.

Do not enforce permissions solely at the management API. Event routing and background workers must also enforce tenant bindings; otherwise cross-tenant delivery can occur if metadata is altered or queue messages are forged.

## 16. Event subscriptions and reception permissions

Tenants or partners may select which event types an endpoint receives. Subscribers should not be permitted to subscribe to every event by default.

Controls:

- Maintain an event-type catalog with data descriptions and classifications.
- Restrict subscriptions to event types approved for the tenant/partner.
- Require elevated roles or approvals for sensitive events.
- Allow scoped resource filtering without letting users write arbitrary queries.
- Cap subscription counts and frequencies.
- Review or revoke subscriptions when tenant permissions change.
- Suppress events if underlying resources are deleted or consent/purpose expires per policy.
- Provide a mechanism for test events using synthetic data.

Never emit test events containing real data. Clearly mark test events so receivers do not trigger real business workflows.

## 17. Delivery queues and message integrity

Queues decouple event generation from HTTP delivery, supporting retries and absorbing traffic spikes. However, queues store payloads, destination references, and delivery metadata, requiring protection as sensitive datastores.

Review:

- Which producers may publish delivery jobs?
- Which consumers/workers may read and ack queues?
- Do queue messages enforce schema validation and integrity protection?
- Are destinations pulled and verified from the registry rather than trusting URLs embedded in messages?
- Are payloads/metadata encrypted in transit and at rest?
- Are queue retention and dead-letter retention bounded?
- Can visibility/leases and acknowledgments cause duplicates?
- Do queue partitions separate tenants or trust domains when required?
- Do replays or redrives require auditing and approval?

Never treat queue messages as trustworthy merely because they come from an internal broker. If a producer or queue is compromised, workers might receive spoofed destinations/payloads. Workers must resolve endpoint IDs and policies from a trusted registry rather than following arbitrary URLs in job payloads.

## 18. Retries, backoff, and delivery semantics

Retries overcome transient network errors, yet unbounded retries create load spikes or repeated sends.

Policies must define:

- Maximum attempt count and event lifespan.
- Exponential backoff with jitter to avoid synchronized retry storms.
- Bounded handling of `Retry-After` headers.
- Retryable errors: network timeouts, `408`, `429`, and selected `5xx` statuses per policy.
- Non-retryable errors by default: most `4xx` request/schema/auth errors except specific cases like `408`/`429`.
- `3xx` responses governed by redirect policies; never automatically treat redirects as success.
- `2xx` responses defined by receiver contracts.
- Routing to dead-letter queues and notifying owners past retry limits.
- Retries preserving original event IDs and signature identities aside from designed timestamp/attempt metadata.

Never retry infinitely. A failing endpoint can build backlogs and exhaust worker pools; enforce circuit breakers, endpoint pausing, and quotas.

## 19. Idempotency and duplicate deliveries

Senders cannot always determine whether receivers completed processing. For instance, a receiver may finish processing while the response drops; the sender times out and resends. Consequently, duplicate delivery is normal under at-least-once semantics.

Principles:

- Event IDs remain identical across attempts.
- Attach distinct delivery attempt IDs to differentiate individual sends.
- Receivers deduplicate using event IDs or idempotency keys.
- Senders record event IDs, endpoint IDs, attempt counts, and outcomes.
- Retries create no new side effects at sender or receiver.
- Maintain idempotency record retention longer than retry windows.
- Define handling for out-of-order events.
- When events require ordering, use sequences/versions per aggregate or partition.

Never promise exactly-once delivery over standard queues and HTTP requests. Document actual semantics in contracts and design idempotent receivers.

## 20. HTTP responses and receiver behavior

Receiver responses are untrusted data. Senders need only status codes and minimal metadata to decide retries; they do not need to download or parse arbitrary response bodies.

Controls:

- Cap response body size and read timeouts.
- Never execute response contents.
- Never follow links or callback URLs supplied by response bodies.
- Never let response headers alter destinations, secrets, or event scopes.
- Redact sensitive bodies/headers in logs.
- Safely parse `Retry-After` headers and cap wait durations.
- Handle status codes per explicit contracts.
- Prevent large response bodies from exhausting worker memory.
- Never reflect raw response bodies into dashboards or admin APIs.

Receivers may return HTML, malformed JSON, redirects, or anomalous data. Senders must treat responses as untrusted input and retain only needed metadata.

## 21. Timeouts, concurrency, and rate limiting

Webhook endpoints can be slow, hang, or intentionally hold connections open. Without resource limits, a handful of endpoints can exhaust workers, sockets, or queues.

Limits to define:

- DNS/connect/TLS handshake timeouts.
- Read timeouts and total request deadlines.
- Response body size limits.
- Payload size limits.
- System-wide concurrent deliveries.
- Per-tenant and per-endpoint quotas.
- Connection pool sizes.
- Retry queue depth and event age.
- Events per second and burst allowances.
- Worker job lease durations.

Use bulkheads so slow endpoints cannot starve other tenants. Circuit breakers can pause endpoints when error rates or timeouts cross thresholds before probing recovery per policy. Rate limits must protect both senders and receivers; prevent one tenant's bursts from degrading other systems.

## 22. Headers, credentials, and outbound authentication

Webhook senders typically transmit content type, event ID, timestamp, and signatures. Some integrations require bearer tokens, basic auth, or client certificates; these are credentials vulnerable to exposure if mishandled.

Principles:

- Senders control HTTP method, `Host`, `Content-Length`, `Content-Type`, and security headers.
- Disallow users from arbitrarily setting `Host`, `Cookie`, `Authorization`, or hop-by-hop headers.
- Never send internal application cookie jars or credentials.
- When bearer tokens are used, store them in secret managers scoped per endpoint.
- Never place tokens in URL query strings.
- Never forward credentials on redirects to other hosts.
- Prefer HMAC signing when receivers can verify signatures rather than broad-scoped tokens.
- For OAuth, enforce constrained audiences, scopes, expiries, and refresh flows.
- For mTLS, maintain per-integration certificates with revocation.

Tenant-supplied custom headers require name allowlists, size caps, and blocks on headers capable of altering routing, proxy behavior, or authentication outside policy.

## 23. Endpoint changes, verification, and pausing

Changing a destination redirects data to a new host. This is a sensitive action akin to changing a financial payout account.

Workflow:

- Require tenant endpoint-administration permissions.
- Re-verify new hostnames/destinations.
- Enforce SSRF and egress validation at both update and delivery time.
- Emit audit events recording actor, old/new destination references, and reason.
- Consider requiring approvals for endpoints receiving sensitive data.
- Suppress event deliveries while endpoints remain pending verification.
- Support immediate pausing when endpoint compromise is suspected.
- On deletion, handle queued jobs per policy: cancel, expire, or drain controllably.
- Revoke old secrets and purge credentials per retention policies.

Do not merely disable subscriptions in the UI while pending jobs remain in queues. Workers must re-check endpoint/subscription status immediately before delivery or rely on clear revocation/versioning mechanisms.

## 24. Payload privacy, queue retention, and data deletion

Payloads can persist across brokers, retry stores, dead-letter queues, delivery logs, and backups. Deleting an endpoint does not automatically erase previously generated payloads.

Review:

- Are queue retention and dead-letter retention bounded?
- Are payloads encrypted at rest and in transit?
- Who holds permissions to read queues or redrive messages?
- Do logs store payloads or response bodies?
- Can payloads carry PII, payment details, or confidential data?
- When tenants request deletion, how are unsent queued events handled?
- Do backups/replicas retain payloads post-deletion?
- Can purges be scoped by tenant/endpoint/event class?
- Does delivery history store minimal metadata instead of full bodies?

Apply retention based on classification and purpose. When delivery proof is required, keep event ID, timestamp, destination reference, status, and payload hash rather than full content whenever feasible.

## 25. Observability, auditing, and alerting

Webhook services must log enough to identify who configured endpoints, which events were sent, where they went, using which credential version, and with what outcome—without recording secrets or sensitive payloads.

Events to log:

- Endpoint created, verified, updated, paused, resumed, and deleted.
- Actor, tenant, endpoint ID, destination domain reference, and approvals.
- Subscription event-type changes.
- Signing secret created/rotated/revoked and key versions.
- Delivery created, attempted, succeeded, failed, retried, expired, and dead-lettered.
- Destination IP/network policy decisions and redirect rejections.
- TLS/certificate failures and authentication errors.
- Rate limits, circuit breakers, and queue backlogs.
- Manual replays/redrives and executing actors.
- Egress policy violations and worker exceptions.

Never log URLs with embedded credentials, full `Authorization` headers, signing secrets, bearer tokens, raw payloads, or response bodies by default. Destination URLs may hold path tokens; redact paths/queries per policy.

Metrics:

- Delivery success/failure rates per endpoint/tenant.
- Latency, timeout, and response status distributions.
- Retry counts, event ages, and dead-letter volumes.
- Queue depth and worker saturation.
- Outbound destination policy rejections.
- Endpoint verification coverage.
- Secret rotation age and certificate expiration.
- Payload size distributions.
- Rate-limit/circuit-breaker activations.

Alert when production endpoints switch to unverified domains, workers attempt to reach blocked IPs, `4xx`/`5xx` rates spike, queue backlogs exceed thresholds, or a tenant generates anomalous delivery volumes.

## 26. Designing a webhook sender inventory

Inventories should document endpoints, tenants, event scopes, and outbound protections without storing real secrets or payloads.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | Endpoint ID, integration ID, tenant ID | Asset identification |
| Ownership | Business owner, technical owner, partner owner | Accountability |
| Destination | Scheme, hostname, port, path reference, `verified_at` | Destination control |
| Network | DNS/IP policy, egress zone, proxy, allowlist | SSRF prevention |
| Subscription | Event types, resource scope, payload schema | Data scoping |
| Identity | Tenant admin, service identity, worker role | Access management |
| Authentication | HMAC version, mTLS, OAuth/token reference | Request verification |
| Secret | Vault reference, key version, rotation date | Credential management |
| Delivery | Timeouts, retries, rates, concurrency, circuit breakers | Operational control |
| Replay | Event ID, timestamp window, idempotency contract | Replay/duplicate defense |
| Storage | Queues, DLQs, retention, encryption | Payload protection |
| Monitoring | Audits, metrics, alerts, log redaction | Anomaly detection |
| Lifecycle | Pending, verified, active, paused, revoked, retired | Lifecycle management |
| Evidence | Config source, test date, `observed_at` | Traceability and freshness |

Example record:

```yaml
webhook_endpoint_id: partner-orders-events
tenant: partner-tenant
owner: partner-integrations
destination:
  scheme: https
  hostname: hooks.partner.example
  port: 443
  verification_status: verified
  verified_at: recorded-in-evidence
network_policy:
  private_and_link_local_denied: true
  dns_rebinding_protection: enabled
  redirects: disabled
  egress_zone: webhook-workers
subscription:
  events:
    - order.created
    - order.cancelled
  payload_schema: orders-event-v2
  data_classification: confidential
authentication:
  signing: hmac-sha256
  secret_reference: vault://integrations/partner-orders
  key_version: v3
delivery:
  connect_timeout_seconds: 3
  total_timeout_seconds: 10
  max_attempts: approved-policy
  rate_limit: approved-policy
replay:
  stable_event_id: true
  timestamp_validation_contract: enabled
storage:
  queue_encryption: enabled
  retention: approved-policy
lifecycle_status: active
```

Values are illustrative only. Never store secrets, bearer tokens, raw payloads, or signed URLs in the inventory; use references to secret managers and audit systems.

## 27. Scoped webhook sender testing

Testing must define tenants, endpoints, event types, destination domains, worker environments, and allowed request types. Use team-controlled test receivers and synthetic payloads.

Plans should record:

- Webhook service, tenant, and endpoint IDs.
- In-scope destination hostnames/IPs and ports.
- Permitted event types and payload fields.
- Test signing keys and test receiver identities.
- Network egress sources, proxies, and destination allowlists.
- Limits on event counts, request rates, concurrency, and duration.
- Retry, replay, redirect, and timeout behaviors to verify.
- Excluded destinations/network ranges.
- Stop conditions, contacts, and test data cleanup procedures.
- Audit references, delivery IDs, and evidence to retain.

Safe verification steps:

1. Reconcile the endpoint registry with owners, tenants, and verification statuses.
2. Validate schemes, URL parsers, ports, DNS A/AAAA records, and IP classifications using test fixtures.
3. Confirm workers block loopback, private, link-local, metadata, and management destinations in a lab.
4. Test DNS rebinding and redirect handling using controlled test domains.
5. Verify TLS certificate/hostname validation.
6. Verify HMAC signatures over raw bodies and timestamps using test vectors.
7. Confirm event IDs remain stable across retries and receivers process idempotently.
8. Confirm payloads contain only permitted fields and omit secrets.
9. Verify tenant A cannot edit endpoints or view deliveries belonging to tenant B.
10. Test timeouts, response size limits, rate limits, backoff, and DLQs.
11. Reconcile audit logs, secret rotations, and egress logs.
12. Post-remediation, retest and update the inventory.

Never send requests to cloud metadata, internal production services, administrative systems, or out-of-scope hosts. Never flood partner endpoints or use real sensitive payloads. Test SSRF using canary services and team-controlled network labs.

## 28. Responding to webhook sender abuse

When anomalous outbound requests, unauthorized endpoint changes, or exposed signing secrets are detected, identify the involved destinations, payloads, tenants, and workers.

Response workflow:

1. Identify endpoint ID, tenant, event types, workers, delivery IDs, and timeframe.
2. Preserve audit events, queue metadata, network flows, and destination decisions.
3. Pause endpoints/subscriptions or block egress per the incident plan.
4. Check whether endpoints were edited, DNS changed, or redirects were followed.
5. Determine which events/payloads were dispatched, which receivers got them, and what data may be exposed.
6. Revoke/rotate associated signing secrets, bearer tokens, or client certificates.
7. Check whether workers accessed private networks, metadata, or other services.
8. Inspect queues, retries, and DLQs so stale jobs do not continue dispatching.
9. Restore endpoints from verified configurations and replay events per approval/idempotency policies if needed.
10. Update egress rules, endpoint verification, alerts, inventories, and incident findings.

Do not merely delete the endpoint registry record if queues still hold referencing jobs. Disable deliveries by endpoint/version and verify workers cannot continue sending to revoked destinations.

## 29. Risk prioritization and management metrics

Prioritize based on payload sensitivity, destination trust, worker network reachability, and privileges of principals managing subscriptions.

| Factor | Evaluation question |
|---|---|
| Destination trust | Has the endpoint verified ownership and does it have a current owner? |
| Network reachability | Can workers reach private, metadata, or management networks? |
| Payload sensitivity | Do events carry PII, financial data, tokens, or confidential info? |
| Identity | Who can create, edit, pause, or replay endpoints? |
| Signing | Do requests carry signatures, timestamps, and per-endpoint keys? |
| Replay | Are event IDs stable and do receivers enforce idempotency? |
| Delivery control | Are timeouts, retries, concurrency, and rate limits bounded? |
| Tenant isolation | Are endpoints, secrets, queues, and histories isolated per tenant? |
| Persistence | How long do queues, DLQs, logs, and backups retain payloads? |
| Confidence | Have URL validation, DNS pinning, and egress policies been tested at runtime? |

High-priority scenarios typically include:

- User-supplied endpoints invoked without URL/IP validation.
- Workers capable of reaching metadata, loopback, or private management networks.
- Automatic redirect following to unvalidated destinations.
- Sensitive payloads transmitted over HTTP or to endpoints lacking ownership verification.
- Single signing secrets shared across multiple tenants or integrations.
- Credentials embedded in URLs, logs, or uncontrolled custom headers.
- Tenants able to alter destinations or subscribe to unauthorized events.
- Unbounded retries generating delivery storms or uncontrolled replays.
- Queues/DLQs holding sensitive payloads with broad read permissions.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of endpoints with owners and verification status | Measures endpoint registry coverage |
| Percentage of deliveries using HTTPS only with certificate validation | Measures transport security |
| Outbound requests blocked due to destination policy | Detects SSRF attempts or misconfigurations |
| Percentage of workers in egress-isolated zones | Measures network containment |
| Percentage of endpoints using dedicated secrets with on-time rotations | Measures signing key hygiene |
| Percentage of events with stable IDs and timestamp contracts | Measures replay/idempotency readiness |
| Percentage of payloads complying with schemas/minimization policies | Measures data minimization |
| Retry/DLQ rates and event age | Monitors delivery health |
| Endpoints changing destinations outside workflows | Detects config tampering |
| Audit coverage percentage for endpoints/secrets/replays | Measures traceability |
| Time to pause/revoke endpoints during incidents | Measures containment effectiveness |

Define scope, denominators, data sources, and cadence for each metric. Do not evaluate security solely by the percentage of requests carrying HMAC; inspect destinations, egress, payloads, tenant authorization, and retry behavior.

## 30. Practical example: webhooks sending order events to partners

An e-commerce platform lets partners register URLs to receive `order.created` and `order.cancelled`. The sender builds JSON payloads, signs with HMAC, and delivers via a queue. Upon review, the team discovered URLs were accepted as long as a parser could read them, workers automatically followed redirects, a single HMAC secret was shared across endpoints, and payloads sent entire customer objects.

| Observation | Risk | Remediation |
|---|---|---|
| URLs lacked DNS/IP checks | SSRF to private or metadata endpoints | Resolve/validate on every connection and block egress |
| Automatic redirect following | Redirects could route requests to internal hosts | Disable redirects or validate every hop |
| Shared secret | Exposure of one key impacts multiple partners | Per-endpoint secrets and rotation |
| Payloads containing full customer objects | Transmitting data beyond requirements | Minimal schemas sending only order references and approved fields |
| Retries lacking stable event IDs | Receivers could execute side effects multiple times | Stable event IDs and idempotency contracts |

The team added endpoint challenges, HTTPS-only, DNS/IP validation, egress isolation, disabled redirects, dedicated HMAC keys, and stable event IDs. Payloads were trimmed per schema. Workers bounded timeouts, response sizes, concurrency, and retries; endpoints can be paused to block pending jobs. Lab tests verified private IPs were blocked, signatures validated over raw bodies, duplicate events caused zero side effects, and tenants could not modify other tenants' endpoints.

This example illustrates that HMAC proves only request origin and integrity. It does not prevent senders from reaching the wrong host, constrain payloads, or prevent SSRF when network policies are weak.

## 31. Common mistakes

- **Validating URLs only at registration:** DNS can change afterward or undergo rebinding.
- **Assuming HTTPS is enough:** TLS does not prove the endpoint is authorized to receive data.
- **Following redirects automatically:** can route requests to unvalidated addresses.
- **Blocking hostnames without checking IPs:** misses private, link-local, or metadata addresses.
- **Validating only in the application:** lacks egress isolation if parsers or validation logic fail.
- **Using one signing secret for all endpoints:** expands blast radius when one key leaks.
- **Signing JSON after parsing and re-serializing:** sender and receiver may sign different bytes.
- **Omitting timestamps/event IDs:** increases replay and duplicate-processing risks.
- **Retrying infinitely:** creates retry storms and backlogs.
- **Treating HTTP 2xx as exactly-once:** receivers may process events while responses drop.
- **Sending entire objects:** amplifies impact on endpoint compromise.
- **Letting tenants set arbitrary headers:** can alter routing, auth, or proxy behavior.
- **Trusting internal queues:** workers can still receive forged jobs or invalid destinations.
- **Deleting endpoints while letting queues keep dispatching:** stale deliveries can still hit revoked destinations.
- **Logging raw payloads and credentials:** turns observability into a data leakage path.

## 32. Webhook sender management checklist

- [ ] Webhook services, endpoints, tenants, owners, event types, and consumers are inventoried.
- [ ] Endpoint registration requires authorization and ownership verification.
- [ ] Only HTTPS and policy-approved ports are allowed; URL parsing uses standard libraries.
- [ ] DNS A/AAAA records are checked; private, loopback, link-local, metadata, and special-use IPs are blocked.
- [ ] Destinations are validated at connection time to defend against DNS rebinding.
- [ ] Redirects are disabled or every hop is re-validated; HTTPS downgrades are blocked.
- [ ] Workers run in egress-isolated networks without unnecessary metadata/admin privileges.
- [ ] TLS certificate and hostname verification are enabled.
- [ ] Requests are signed with HMAC or approved authentication; keys are unique per endpoint.
- [ ] Timestamps, stable event IDs, and replay/idempotency contracts are defined.
- [ ] Secrets are stored in vaults, rotated/revoked, and excluded from logs/APIs.
- [ ] Payloads are minimized, classified, and schema-validated.
- [ ] Tenants manage only their own endpoints, secrets, events, and deliveries.
- [ ] Queue producers/consumers, message integrity, retention, and DLQs are protected.
- [ ] Retries are bounded with exponential backoff, jitter, and circuit breakers.
- [ ] Timeouts, response sizes, concurrency, quotas, and rate limits are configured.
- [ ] HTTP clients do not share cookies/credentials across destinations and do not trust responses.
- [ ] Endpoint pause/revocation stops queued delivery jobs as well.
- [ ] Logs redact URL tokens, headers, secrets, payloads, and response bodies.
- [ ] Audits cover endpoints, subscriptions, secrets, deliveries, replays, and egress decisions.
- [ ] Testing uses scoped plans, canary receivers, synthetic data, and stop conditions.
- [ ] Incident response includes egress containment, queue holds/purges, and secret rotation.
- [ ] Inventories track evidence, review dates, exceptions, and lifecycle states.

A webhook sender is an outbound service capable of transmitting internal data to external endpoints. When endpoints are verified, URLs and DNS are validated at connection time, workers are egress-isolated, payloads are minimized, requests are signed, and retries are controlled, organizations can deliver reliable integrations while limiting SSRF, data leakage, replays, and delivery abuse.
