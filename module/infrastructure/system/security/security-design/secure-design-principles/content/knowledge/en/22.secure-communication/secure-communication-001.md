# Designing Secure Communication Channels

A SaaS application has an HTTPS gateway, internal APIs, a task processing queue, and webhooks from a payment partner. Users log in via a browser, submit an invoice export request, and a worker reads data from the database and sends the file to object storage. The development team concludes that the system is secure because "all external traffic goes over HTTPS."

In reality, HTTPS at the internet boundary is only part of the story. If a load balancer decrypts TLS and sends plaintext to a service over a shared network, the data travels across a segment unprotected by TLS. If the worker uses an unscoped token or the queue lets any producer publish a refund command, transport encryption does not prevent privilege escalation. If a webhook has a valid signature but is replayed multiple times, a single transaction can be processed repeatedly. If certificate verification errors are ignored to "avoid downtime," the connection can be routed to an untrusted server.

**Designing secure communication channels** is the process of selecting and combining mechanisms so that **the right principals exchange the right data with the right recipients**, preventing eavesdropping, spoofing, tampering, replay, and control abuse across the relevant boundaries. The design must make explicit **the start and end points of each protection layer**, the privileges of the participating parties, the key and certificate lifecycle, failure behavior, data passing through intermediaries, and testable evidence.

The lesson **"Designing Secure Communication Channels"** belongs to the **Secure communication** chapter of the **Secure Design Principles** module. Its content connects the principles of least privilege, secure defaults, defense in depth, fail secure, trust boundary identification, attack surface reduction, and evaluating architectural decisions before implementation.

**Learning objectives:** After this lesson, the reader can map communication paths and protection endpoints; distinguish encryption, peer authentication, authorization, and message-level protection; design protocols for browser/API, service-to-service, queue, webhook, and third-party integrations; and produce checklists, test matrices, and ADRs for a real-world architecture.

## 1. What does a "secure communication channel" mean?

A **communication channel** is a path for exchanging data or commands between two or more principals. This path may span multiple hops: browser → CDN → load balancer → API gateway → backend → broker → consumer → database. Data is not necessarily protected by the same mechanism from end to end.

For each channel, the following properties must be clarified:

| Property | Security question | Example |
|---|---|---|
| **Confidentiality** | Who can read the content in transit? | TLS protects application data between TLS endpoints, assuming appropriate configuration and endpoints. |
| **Integrity** | Can data or commands be modified in transit without detection? | TLS record authentication mechanisms or message signatures/MACs. |
| **Peer authentication** | Which server or workload are we actually talking to? | Verifying server certificates and hostnames; mTLS/workload identity when needed. |
| **Authorization** | Does the authenticated party have permission to perform this action on this resource? | User A cannot download tenant B's invoice even with a valid token. |
| **Freshness/replay resistance** | Can an old message resent again cause a new side effect? | Event ID, timestamp/nonce, state, and idempotency. |
| **Availability** | Can one party exhaust connections, quotas, or shared resources? | Timeouts, request rate limits, backpressure, and per-tenant quotas. |
| **Auditability** | When an operation occurs, can we determine who requested it, who executed it, and the outcome? | Correlation ID, principal, action, resource, and outcome without secrets. |

**No single protocol replaces all properties.** TLS can provide confidentiality and integrity for an established connection, but it does not by itself determine whether a user has permission to issue a refund, does not prevent application-layer retries of a business command, and does not protect copies of data already delivered to a legitimate but compromised endpoint.

### 1.1. Channel authentication is not business authorization

mTLS can verify that the connecting service is `report-worker-prod`. That **does not prove** the worker is allowed to read every report, use every KMS key, or move tenant A's data to tenant B. The system must check **subject, action, resource, tenant, and context** at the point of use.

Similarly, a properly signed access token is not automatically valid for a given API: the receiver must also verify issuer, audience, expiration, token type, permissions/scopes, and API-specific rules.

### 1.2. Schema-valid data is not necessarily trustworthy

An HTTP request encrypted over TLS with schema-valid JSON can still contain someone else's `invoiceId`. A properly signed webhook can still carry a stale event that no longer matches the current payment state. **Verifying provenance, integrity, freshness, and business authorization are distinct decisions.**

## 2. Threat model: what can we assume an attacker can do?

Before choosing TLS or message signing, we must describe who can affect the channel and which assets need protection.

Capabilities to consider depending on the system:

1. **Network observation:** reading traffic on Wi-Fi, the internet, or an uncontrolled internal network.
2. **Interception and tampering:** forging responses, redirecting destinations, injecting messages, dropping packets, or forcing a weaker channel if the protocol allows it.
3. **Impersonating a communicating party:** standing up a rogue server, using leaked credentials, or compromising a legitimate service.
4. **Replay:** resending a previously valid webhook, request, or message to trigger side effects again.
5. **Abuse of legitimate privileges:** a tenant A user calling tenant B resources, or a low-privilege producer sending commands to a high-privilege worker.
6. **Endpoint or runtime compromise:** stealing tokens/secrets from servers, browsers, plugins, or CI/CD, then using the encrypted channel as a legitimate caller.
7. **Channel disruption:** sending excessive handshakes, requests, oversized messages, retry storms, or holding connections open.
8. **Metadata observation:** observing IPs, DNS, hostnames, timing, traffic volume, or URLs containing secrets even when the payload is encrypted.

Not every system needs to defend against all scenarios with the same intensity. **The threats and asset sensitivity** determine whether mTLS, message-level encryption, tenant isolation, strong replay resistance, or an alternative data distribution path is required.

### 2.1. Security invariants to write up front

For a multi-tenant document export service:

- User A cannot use any channel to read tenant B's data outside granted scope.
- No service accepts a connection merely because the caller self-asserts "internal" or "admin."
- No protected side effect occurs without evidence of valid authorization at the point of execution.
- A replayed message must not cause additional business effects that violate policy.
- When partner identity or channel trustworthiness cannot be verified, sensitive data must not be sent over a weaker path.
- Secrets, private keys, and raw access tokens must not be written to logs, URLs, or unnecessary messages.
- Protection layers still have clear limits if a CDN, API gateway, broker, vendor, or control plane is compromised.

The more concrete the invariants, the easier they are to turn into tests.

## 3. Mapping data flows and marking protection endpoints

A diagram that simply says "everything uses HTTPS" often skips the question: **where does TLS terminate?** Who can see plaintext after decryption? Do subsequent hops use separate credentials or permissions?

~~~mermaid
flowchart LR
    U["Browser / mobile client"]
    CDN["CDN / edge TLS endpoint"]
    GW["API gateway / identity"]
    API["Document API / PEP"]
    Q["Broker / export queue"]
    W["Worker / distinct identity"]
    DB[("Multi-tenant DB")]
    OBJ[("Private object storage")]
    V["External webhook/provider"]
    U -->|"TLS 1: browser to edge"| CDN
    CDN -->|"TLS 2: edge to gateway"| GW
    GW -->|"TLS 3: gateway to service"| API
    API -->|"Broker auth + TLS"| Q
    Q -->|"Consumer identity + TLS"| W
    W -->|"DB TLS + scoped DB role"| DB
    W -->|"HTTPS + workload IAM"| OBJ
    V -->|"Authenticated webhook ingress"| GW
~~~

This diagram shows **independently protected hops**, not end-to-end TLS from browser to database. The edge and gateway can view the content after decryption unless additional application-layer end-to-end payload encryption is in place. If the gateway forwards plaintext because the internal network is considered trusted, that risk and the rationale for accepting it must be documented explicitly.

### 3.1. Information to attach to every arrow

| Attribute | Example to record |
|---|---|
| Source and destination | `report-api-prod` → `export-broker-prod`. |
| Protocol/transport | HTTPS, gRPC over TLS, AMQPS, database TLS, or Unix socket. |
| Who authenticates whom | Client verifies server certificate; broker verifies workload credential. |
| Data | `jobId`, reports, PII, tokens, object keys, event IDs. |
| Permissions | Which topics a producer may publish to; which jobs/tenants a consumer may read. |
| Plaintext points | CDN, API gateway, consumer, proxy, or vendor. |
| Key management | Where private keys and trust roots are stored, rotation, and revocation. |
| Failure policy | Cert error, timeout, duplicate message, policy unavailable. |
| Testing | Tests for TLS verification, producer ACL, object authorization, replay. |

### 3.2. Channel maps must include secondary paths

Do not map only user-facing APIs. Commonly forgotten paths include: health/admin/debug endpoints, metrics exporters, backups, migrations, database replication, WebSockets, callbacks, support tools, webhook retries, dead-letter queues, CI/CD deployments, secret distribution, and telemetry sent to vendors.

If data can leave a service by **any path**, that path must fall within an appropriate review scope.

## 4. Choosing protection mechanisms by need, not slogans

| Need | Common suitable mechanism | What that mechanism does **not** replace |
|---|---|---|
| Protect browser ↔ web server | HTTPS with properly configured TLS and certificate verification. | Object read permissions, endpoint data protection. |
| Authenticate both workloads on a connection | mTLS or a vetted workload authentication protocol. | User authorization and per-request binding. |
| Protect messages across brokers/intermediaries | Signatures/MACs, or application-level payload encryption when required by the threat model. | State checks, replay checks, and data protection after endpoint decryption. |
| Grant API access | Access token/scope/capability with appropriate issuer, audience, and TTL. | Transport encryption and resource authorization. |
| Protect stored data | Encryption at rest, KMS/secret policy, access control. | Transit security and business authorization. |
| Prevent duplicate command processing | Event ID, idempotency key, ledger/state guard. | Sender authentication and verifying caller authorization. |
| Reduce metadata leakage | Minimizing data in URLs/logs, appropriate network/privacy architecture. | TLS alone, since some metadata may still be exposed. |
| Maintain availability | Timeouts, rate limits, quotas, backpressure, bulkheads. | Confidentiality and identity authentication. |

### 4.1. Do not roll your own cryptography

Prefer maintained and vetted TLS stacks, cryptographic primitives, and libraries in the target ecosystem. Never invent a "custom encryption protocol" by combining hashes, XOR, or non-standard signing schemes. Even a strong algorithm choice fails if **keys, nonces, peer authentication, authorization, or token lifecycles** are handled incorrectly.

## 5. What does TLS protect, and where does it stop?

**Transport Layer Security (TLS)** allows two endpoints to establish a cryptographically protected channel, typically providing content confidentiality and transit integrity over that connection along with server authentication when the client properly verifies the certificate. TLS can also use client certificates when mutual authentication is needed.

### 5.1. TLS 1.3 and TLS 1.2

Prefer **TLS 1.3** when clients, servers, and platforms support it; some systems still require **TLS 1.2** for compatibility under security policy. Avoid enabling deprecated protocol versions and cipher suites that do not meet current requirements. Concrete choices should be based on policy and maintained TLS libraries, rather than assuming a familiar-sounding cipher suite is always safe.

- Do not disable certificate verification to work around issuance errors.
- Do not allow downgrades to plaintext when the channel is required to be protected.
- Manage TLS versions, cipher configurations, and library updates in platform configuration, backed by real tests.
- Note that legacy clients, reverse proxies, ingress controllers, database drivers, and worker connections may operate under different policies.

### 5.2. TLS protects individual connections, not every copy

Consider a model:

~~~text
Browser --[TLS A]--> CDN --[TLS B]--> API --[TLS C]--> Worker/API

Content is decrypted at the CDN and API depending on architecture.
The CDN may cache or log; the API may emit events or files.
TLS B and TLS C have separate authentication sessions and trust configurations.
Do not automatically call the entire path end-to-end encryption between Browser and Worker.
~~~

If a CDN needs to inspect or cache content, seeing plaintext at the CDN can be an **intentional decision**. However, the designer must clearly understand which intermediaries are trusted, what permissions they have over the data, and what protections apply as data continues into the system.

### 5.3. TLS does not hide all metadata

Depending on protocol and configuration, an observer may still see IP addresses, routing information, timing, traffic volume, and certain destination signals; DNS may occur outside the HTTPS channel. Using TLS does not guarantee anonymity or hide all metadata. Do not place tokens, sessions, or personal data in URLs/query strings where they easily appear in logs, browser history, and telemetry.

### 5.4. TLS 1.3 early data / 0-RTT

Some implementations support early data to reduce latency on session resumption, but **early data has replay properties**. Do not allow early data by default for operations with non-idempotent side effects such as refunds, money transfers, privilege grants, or order creation. When actually used, specific stack/proxy replay policies and testing are required.

## 6. Verifying server identity: certificates and hostnames

A client connecting to `https://api.example.test` does not just need an encrypted connection. It must know it is **talking to the right authorized endpoint**.

Server verification typically includes:

1. The certificate and certificate chain match the configured trust anchors.
2. The certificate is within its validity period and appropriate for the intended usage.
3. The expected hostname/identity matches the identifiers in the certificate according to stack rules.
4. Keys and algorithms/policies meet current requirements.
5. Trust/revocation management mechanisms are appropriate for the PKI type and product.
6. When verification fails, do not silently ignore it or fall back to an unauthenticated channel.

**An unexpired certificate is not enough** if it is for a different hostname. Conversely, a domain name that looks like an internal service name is not proof of trust either.

### 6.1. Anti-pattern: disabling verification to "fix" an environment

~~~typescript
// UNSAFE: conceptual illustration only, never use in production.
const insecureClientOptions = {
  rejectUnauthorized: false
};
// If a TLS client skips certificate/hostname verification, the connection
// can be routed to a third party without the application detecting it.
~~~

Test environments may use a private CA; the right approach is to **provision and configure valid trust anchors/identities** for testing, not disable verification and carry that configuration into production. Also avoid setting environment variables or global settings that disable certificate verification for the entire process.

### 6.2. Private CAs and internal certificates

For mTLS/service mesh or internal APIs, a private PKI can be suitable if the following are managed:

- Issuance and revocation processes so one service cannot claim another service's identity.
- Trust roots distributed, updated, and scoped to the right domains.
- Identities in certificates match authorized services/workloads.
- Private keys protected, never baked into container images or source code.
- Lifetimes, rotation, and clock skew handling.
- RBAC/IAM for who can issue certificates, modify trust policies, or change ingress configs.

### 6.3. Certificate pinning requires an operational plan

Pinning is not a default choice for every application. It can increase rotation costs and risk locking out clients when keys/CAs change, especially for mobile apps that are hard to update. If the threat model requires pinning, suitable backup pins, rotation, and recovery must be designed and tested before rollout.

## 7. Client authentication and mTLS in service-to-service communication

With **mutual TLS (mTLS)**, both sides use TLS mechanisms to authenticate identities according to PKI configuration, instead of only the client checking the server. mTLS is useful when multiple internal workloads need to verify each other before exchanging data or calling sensitive APIs.

### 7.1. What part does mTLS solve?

- The receiver can verify that the client possesses the private key corresponding to a valid certificate for an issued identity.
- The sender can verify the server according to trust configuration and identity.
- The channel has cryptographic protection at the transport level.
- Policies can restrict connections to permitted workload identities.

mTLS **does not by itself decide** how much a user may be refunded, which tenant owns a resource, or whether a queued message genuinely has `approved=true`.

### 7.2. Separating workload identity from end-user identity

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Report API
    participant W as Export worker
    participant DB as Data service

    U->>API: Authenticated request for report A-17
    API->>API: Check user action/resource permission
    API->>W: Approved job reference over authenticated channel
    W->>DB: mTLS as export-worker-prod
    DB->>DB: Authorize workload + scoped data operation
    DB-->>W: Rows within allowed scope
    Note over W,DB: mTLS confirms workload, not user's object permission
~~~

Requester information should be persisted or bound to an **authoritative job registry/server-side context**, rather than merely attached as a self-asserted `userId` header sent over mTLS. The consumer must verify the appropriate job/scope/state before execution.

### 7.3. Do not treat the internal network as authorization

Avoid rules like "if the IP belongs to the cluster, allow it" as the sole control. DNS, hosts, or networks can be misconfigured; a compromised container can reach other services. Network segmentation reduces attack paths, but **workload authentication + operation/resource authorization** is what binds calls to specific permissions.

### 7.4. A service mesh does not replace policy review

A service mesh can automate identity, TLS, and routing. However, you must verify which paths pass through the sidecar/proxy, whether port/localhost/direct-IP bypasses exist, what policies the control plane can alter, and whether the application continues to enforce business authorization. **"Mesh enabled" is not proof that every flow is protected.**

## 8. Browser ↔ API: HTTPS, sessions, and browser content

A secure web channel must coordinate transport security with session management and protection of browser interactions.

### 8.1. HTTPS-only and HSTS

- Move all sensitive endpoints to HTTPS and avoid mixed content.
- Configure HTTP-to-HTTPS redirects safely; do not process sensitive credentials over HTTP before redirecting.
- When HTTPS-only is deployed consistently, consider **HTTP Strict Transport Security (HSTS)** so browsers remember the HTTPS access policy.
- Exercise caution with `includeSubDomains`/`preload`: ensure all relevant domains support HTTPS and have a recovery plan.
- WebSockets should use `wss://` on HTTPS pages for sensitive content.

### 8.2. Cookies and tokens are capabilities to protect

For session cookies, the `Secure` attribute restricts transmission to HTTPS channels; `HttpOnly` limits JavaScript access to the cookie; `SameSite` helps mitigate certain CSRF contexts. These attributes **do not replace full CSRF defense, XSS defense, or authorization**.

For bearer access tokens:

- Restrict audience, scope, lifetime, and issuance method.
- Do not log tokens in URLs, logs, or errors.
- Do not pass tokens to frontends/plugins or third parties unless needed.
- Protect token storage appropriately for the environment and threat model.
- Design revocation, rotation, and behavior upon token compromise.

A request with a valid cookie can still cause harm if exploited via CSRF or broken object authorization. The TLS channel is only one layer.

### 8.3. CORS is not an authentication mechanism

**Cross-Origin Resource Sharing (CORS)** governs when a browser allows JavaScript from one origin to read cross-origin responses. It does not protect APIs from non-browser clients and **does not replace server-side access control**. A narrow CORS configuration reduces cross-origin reading surfaces in browsers, but the server must still authenticate and authorize requests.

### 8.4. Browsers, extensions, iframes, and `postMessage`

Content scripts, iframes, and web pages can have different trust levels. When exchanging messages via `postMessage`, the receiver must verify origin, source, schema, and business semantics; avoid sending secrets via wildcard `targetOrigin` or DOM elements observable by other scripts. A message from the right origin still **does not prove the user has permission for `resourceId`**.

## 9. API authentication: tokens, scopes, and authorization

An HTTPS channel can be established to the right API and still lack policy on who can do what.

### 9.1. Context-appropriate token validation

If an API receives an access token, it must validate per protocol/configuration: signature or appropriate token verification, issuer, audience, expiry/not-before, relevant scopes/claims, and revocation status as required. Do not use a **client-intended ID token** as an API access token unless the protocol design permits it.

### 9.2. Do not accept self-asserted identities

~~~typescript
// UNSAFE: caller directly controls identity and tenant.
async function readInvoice(req: HttpRequest) {
  const userId = req.headers["x-user-id"];
  const tenantId = req.headers["x-tenant-id"];
  return db.findInvoice(req.params.invoiceId, tenantId, userId);
}
~~~

A gateway may attach identity headers after verification, but it must **strip/overwrite client-supplied headers** and protect the gateway → backend link so external callers cannot hit the backend directly with forged headers. Safer still is building a verified request context via trusted middleware and checking permissions at the PEP.

### 9.3. Permission checks must be bound to the resource

~~~typescript
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

async function getInvoicePdf(
  principal: VerifiedPrincipal,
  invoiceId: string
) {
  const meta = await invoices.getAuthorizationMetadata(invoiceId);
  if (!meta) return { status: 404 };

  const decision = await policy.evaluate({
    subjectId: principal.userId,
    action: "invoice.downloadPdf",
    resourceId: meta.id,
    resourceTenantId: meta.tenantId,
    requesterTenantId: principal.tenantId,
    resourceVersion: meta.version
  });

  if (decision === "DENY") return { status: 404 };
  if (decision !== "ALLOW") return { status: 503 };

  return invoiceFiles.readScopedPdf({
    invoiceId: meta.id,
    tenantId: principal.tenantId,
    expectedVersion: meta.version
  });
}
~~~

**Illustrative code:** `VerifiedPrincipal` must be constructed from a genuine authentication channel; the repository must enforce scoped permissions, exception/TOCTOU handling, output masking, auditing, and alternative path protections. A valid TLS connection does not make a self-asserted `tenantId` authoritative.

## 10. How does message-level encryption differ from TLS?

TLS protects **each established hop**. In architectures with brokers, CDNs, proxies, object storage, or multiple subscribers, payloads may be decrypted and stored at intermediaries. Sometimes **the message itself** needs protection independent of transport.

### 10.1. When are message-level signatures/MACs needed?

- Messages are stored in queues, retried, sent to DLQs, or forwarded across multiple services.
- Provenance and integrity must be verified after the message leaves its initial TLS session.
- The receiver cannot rely solely on the transport identity of the final hop.
- Events need to be bound to issuer, audience, business type, and expiration.

Digital signatures or MACs protect integrity and authenticate provenance under a key management model; **they do not inherently keep content confidential**. When only tamper protection is needed, never claim data is hidden simply because it is signed.

### 10.2. When is payload encryption needed?

- The broker or intermediary must not see plaintext under the threat model.
- Data must stay confidential while stored/queued at an intermediary.
- Certain consumers must not see content even though they share the transport.

In such cases, consider **authenticated encryption** with appropriate key management and purpose binding. Encryption is only meaningful if unauthorized parties lack decryption keys and the final receiving endpoint is protected.

### 10.3. Rules for message cryptography

- Use maintained libraries and primitives; do not invent ad-hoc "encrypt-then-hash" schemes.
- Protect keys; separate signing keys from encryption keys by purpose.
- Bind critical metadata such as issuer/audience/event type/tenant into the authenticated scope appropriately.
- Manage nonces/IVs per algorithm requirements; never reuse nonces improperly.
- Maintain key IDs/versions, rotation, revocation/disabling, and handling for older messages.
- Constrain size, format, schema, and accepted algorithms.
- Do not let clients choose weak protection modes or bypass verification.
- Account for replay, because a valid signature **does not prove a message was sent only once**.

### 10.4. Do not confuse JWS, JWE, and TLS

Conceptually, token/message signatures/MACs verify source/integrity, payload encryption provides confidentiality, and TLS protects a connection. These mechanisms can be combined as needed, but **they do not replace authorization, state validation, and replay/idempotency**.

## 11. Freshness, replay, and idempotency at the application layer

A request can be valid when created yet dangerous if resent multiple times or delayed relative to current state.

### 11.1. Do not confuse the three issues

| Issue | What must be proven | Example |
|---|---|---|
| **Authenticity** | The message comes from an accepted source/key. | Webhook has a valid MAC/signature. |
| **Freshness/replay** | The message is recent enough and not abused via replay. | Timestamp/nonce/event ID and replay store. |
| **Idempotency** | A logical operation does not cause unintended effects on retry. | Refund operation ID executes only once per contract. |

A receiver can verify a valid signature and still suffer replay of an old event. An idempotent consumer can also execute **an unauthorized refund command the first time** if authorization is missing.

### 11.2. Designing replay checks

Depending on the protocol, timestamps, nonces, sequence numbers, event IDs, and durable state can be used. You must define:

1. Acceptance time window and clock skew.
2. Uniqueness scope of event IDs/nonces per issuer or tenant.
3. Where "already processed" markers are stored, especially across multiple instances.
4. Distinction between receipt/validation and a committed business operation.
5. Behavior for valid late or out-of-order events.
6. Handling when the replay store is unavailable; do not allow sensitive actions by default.

### 11.3. Idempotency for side effects

An operation ID can be attached to a refund request, backed by a ledger/unique constraint or provider-supported idempotency. When a connection times out, do not assume the side effect did not occur; query the outcome or reconcile before resending.

## 12. Webhooks: verifying provenance, freshness, and business logic

Webhooks travel from external systems to your API and commonly carry the risk of **a lower-trust message triggering a high-privilege worker**.

### 12.1. Verification layers to separate

1. **Ingress:** HTTPS with proper server verification on the client side when supported by the protocol; limits on size, rate, and processing time.
2. **Provenance:** verify MAC/signature per the provider's protocol, over the exact specified bytes and metadata.
3. **Freshness:** check timestamp/window/nonce/event ID when supported by the provider to limit replay.
4. **Schema:** accept only appropriate event types/versions/fields.
5. **Business mapping:** look up your own record by `providerRef`, merchant/account/tenant; do not trust self-asserted `tenantId` in the payload.
6. **State authorization:** transition state only if the operation fits actual state and business permissions.
7. **Idempotency:** an event or logical operation must not cause unintended effects on duplicates.
8. **Audit/recovery:** distinguish transient errors from invalid events, with bounded retries and DLQs.

### 12.2. Example webhook endpoint with a clear contract

~~~typescript
async function handleProviderWebhook(
  rawBody: Uint8Array,
  headers: Headers
) {
  if (rawBody.byteLength > MAX_WEBHOOK_BYTES) {
    return { status: 413 };
  }

  // Use an official/vetted verifier; do not parse and re-serialize
  // before verification if the protocol signs raw bytes.
  const verified = await providerSignatureVerifier.verify(rawBody, headers);
  if (!verified.valid) return { status: 401 };

  const event = providerEventSchema.safeParse(verified.payload);
  if (!event.success) return { status: 400 };
  if (!ALLOWED_EVENT_TYPES.has(event.data.type)) return { status: 400 };

  const payment = await paymentRegistry.findByProviderReference(
    event.data.providerReference
  );
  if (!payment || payment.providerAccountId !== verified.accountId) {
    return { status: 202 };
  }

  const outcome = await paymentWorkflow.applyVerifiedEventOnce({
    paymentId: payment.id,
    providerEventId: event.data.id,
    verifiedIssuer: verified.accountId,
    expectedVersion: payment.version
  });

  await audit.recordProviderOutcome(payment.id, outcome);
  return { status: 200 };
}
~~~

**Pseudocode:** the verifier must perform timestamp/replay checks per provider or that step must be added at the appropriate layer; `applyVerifiedEventOnce` must implement genuine transactions/state guards/idempotency. You must decide behavior when auditing fails and how the provider interprets status codes for retries. Signatures cannot be replaced by comparing an arbitrary secret string inside the request body.

### 12.3. Do not forward full webhook payloads over topics

A raw webhook may contain PII or sensitive metadata; publishing the entire payload to a multi-subscriber topic exposes data beyond necessary control domains. Prefer a minimal internal event containing event ID, verified payment reference, and server-side scope, so consumers needing more data fetch it from an authorized API/registry.

## 13. Queues, brokers, and asynchronous communication

A queue is a **multi-party, multi-time communication channel**, not just a socket path.

### 13.1. Boundaries to map

~~~mermaid
flowchart LR
    P["Producer / API"]
    BROKER["Broker: transport + ACL"]
    Q[("Topic + retention")]
    C["Consumer / privileged worker"]
    JOB[("Trusted job registry")]
    DB[("Scoped DB role")]
    DLQ[("Dead-letter queue")]
    P -->|"Authenticated publish"| BROKER
    BROKER --> Q
    Q -->|"Authenticated consume"| C
    Q --> DLQ
    DLQ -->|"Controlled replay"| C
    C --> JOB
    C --> DB
~~~

During review, determine who may publish and subscribe, how the broker uses TLS, how long messages are retained, who can access the DLQ, whether replay tools can modify payloads, and what privileges the consumer runs with.

### 13.2. Layered controls

- **Transport:** client-broker and broker-consumer connections encrypted/authenticated as required.
- **ACL:** producer/consumer identities restricted to the exact topics/queues and operations.
- **Message contract:** schema/version/type/size, plus provenance if crossing untrusted intermediaries.
- **Business authorization:** consumer cross-checks requester/job/tenant/resource against an authoritative source.
- **State/time:** whether permissions remain valid or the job was canceled/revoked, version, and idempotency.
- **Storage:** retention, message encryption if needed, no excess secrets logged.
- **Availability:** quotas, backpressure, bounded retries, DLQ.
- **Audit:** producer, requester, consumer identity, `jobId`, and outcome.

### 13.3. Anti-pattern example

~~~json
{
  "eventType": "ExportReport",
  "tenantId": "tenant-b",
  "reportId": "B-93",
  "approved": true,
  "accessToken": "example-token-never-put-real-tokens-here"
}
~~~

A consumer must not trust `approved=true` or `tenantId` in a message as proof of authorization. Avoid putting user access tokens in queues because tokens can expire, have the wrong audience, leak via retention/subscribers, or be reused out of context.

### 13.4. Better design

The message carries only `jobId` or a narrowly designed, verified capability. The consumer fetches the job registry: requester, tenant, resource, allowed fields, version, expiry, status, and provenance; enforces policy authorization; and uses restricted IAM/DB roles. **The source of truth lies in server-created data and enforcement points**, not in calling the queue internal.

### 13.5. Retries/DLQs must still check permissions

A message previously denied (`DENY`) does not become valid when replayed by an operator. Payload editing, replay, and policy bypass are separate capabilities; emergency actions need dedicated authorization/audit workflows, not an arbitrary caller-specified `force=true` flag.

## 14. Service-to-service and API gateways: avoiding the confused deputy

An API Gateway typically authenticates external users. However, backends or workers may hold broader privileges than the caller. When a service receives a request and acts using its own authority, it risks becoming a **confused deputy**.

### 14.1. Risk example

~~~text
User tenant A → HTTPS → Report API
Report API → mTLS → Generic Worker
Generic Worker → DB admin credential → all tenants

If Report API or the worker trusts a self-asserted reportId/tenantId,
user A can make the worker read tenant B's report even when every hop uses TLS.
~~~

### 14.2. Placing controls in the right spots

- The API checks requester permissions on the action/resource before creating the job.
- The worker verifies job origin, job registry, state, and business scope at execution time.
- DB roles/RLS restrict the worker's technical privileges and readable data.
- Do not hand raw DB clients, KMS Sign, or broad tokens to lower-trust callers.
- The gateway strips forged identity headers, and the backend maintains its own trust boundary.
- Token audience matches each service; do not reuse a single bearer token across all backends.
- Service call channels use TLS/mTLS or transport security per the threat model.

### 14.3. Separating decision from enforcement

A policy decision point (PDP) can return ALLOW/DENY based on subject, action, resource, and context. The policy enforcement point (PEP) **must ensure** no side effects occur on DENY/INDETERMINATE, including in workers, download brokers, webhook consumers, or admin paths. TLS does not provide a business PEP.

## 15. Databases, storage, and infrastructure connections

Connections from applications to databases, caches, object storage, secret managers, and telemetry are channels that can carry sensitive data or capabilities.

### 15.1. Database TLS and role scoping

- Verify endpoint/database identity with proper certificate configuration; do not use "encrypt but trust any certificate" as the default solution.
- Do not use a DB superuser for a workload that only needs to read reports.
- Apply schema/table/row permissions or RLS where appropriate, and check bypass roles.
- Do not log raw SQL parameters if they contain secrets/PII.
- Manage credentials/rotation via a secret manager or supported identity.
- Check whether connection pools carry tenant/session state from request A to request B.

TLS protects the path; **DB authorization still decides who can view/modify which data**.

### 15.2. Object storage

A valid HTTPS/SDK connection does not grant a user permission to download any object. Bucket policies, object ACLs, workload IAM, prefix/tenant scoping, private-by-default, and download brokers must be designed explicitly. Presigned URLs are a form of expiring bearer capability with exposure risks via logs, emails, and analytics.

### 15.3. Cache and search

Private data in caches/CDNs can be returned cross-user if cache keys rely solely on URL or `resourceId`. Search can leak filenames, snippets, or counts/facets of unauthorized documents. Reviews must cover **authorized datasets** and cache keying by subject/tenant/context, not just transport encryption.

## 16. Managing keys, certificates, and channel secrets

An encrypted channel is only secure when **cryptographic material and administrative privileges** are controlled.

### 16.1. Inventory to manage

| Material | Least privilege | Required lifecycle |
|---|---|---|
| **TLS private key** | Only the issued endpoint identity needs it; restrict read/export. | Issuance, secure storage, rotation, revocation, and replacement on suspected compromise. |
| **CA/trust roots** | Only trust administrators/systems may modify. | Distribution, versioning, deprecation, and rollover. |
| **Client certificate/workload identity** | Bound to a specific service/role, not shared arbitrarily. | Provisioning, TTL, automated renewal, and revocation. |
| **Webhook signing secret/key** | Only the appropriate receiver/provider; never exposed to plugins/logs. | Rotation with overlap/dual-key support when the protocol allows. |
| **Access token/API key** | Audience, scope, TTL; never written to URLs/logs. | Issuance, revocation, rotation, incident response. |
| **Message encryption/signing key** | Scoped by purpose, tenant, or consumer as needed. | Key ID/version, rotation, handling in-flight/backlog messages. |
| **KMS policy/grant** | Sign/Decrypt/Encrypt permissions scoped to the task. | Auditing, revocation, key policy review, and recovery. |

### 16.2. Rotation must be designed, not just written as "rotate regularly"

You must answer: who initiates the new key, which endpoints receive it, which clients accept the new trust, how long old and new keys coexist, how older messages are handled, whether safe rollback exists, and how access is forcibly revoked on suspected secret leakage. Rotating too fast can cause outages; accepting old keys indefinitely can prolong incident impact.

### 16.3. Privilege to modify trust policy is also privileged access

A developer without a private key who can alter the signing proxy image or a service's trust roots can indirectly compromise the channel. CI/CD, deployments, secret managers, CA administration, KMS policies, and gateway config permissions must be treated as a **sensitive control plane**.

### 16.4. Do not pass secrets across unnecessary interfaces

Instead of `getProviderApiKey()` returning plaintext to every caller, provide a narrow operation via a connector holding the key, such as `submitApprovedPayment(paymentId)`. Yet if that operation accepts an arbitrary amount/`keyId` without verifying permissions, the connector can still be abused. **Hiding secrets and enforcing business limits must go together.**

## 17. Protecting outbound third-party communication and preventing SSRF

A backend with broad network access that accepts user- or plugin-controlled URLs can be abused to call internal endpoints, metadata services, or unauthorized systems. That is **server-side request forgery (SSRF)**; HTTPS on the abused path does not stop the service from connecting to the wrong destination.

### 17.1. Restrict generic HTTP APIs

~~~typescript
// UNSAFE when URL is user-controlled and the client has broad egress.
async function fetchForUser(url: string) {
  return privilegedHttpClient.get(url);
}
~~~

For a feature that fetches invoices from a partner, a better interface is `fetchInvoiceFromApprovedPartner(partnerId, invoiceRef)`, where the host determines the endpoint from server-side configuration.

### 17.2. Control egress according to the threat model

- Allow only necessary providers, hosts, protocols, and methods.
- Validate DNS, actual resolved connection addresses, redirects, and hostname transformations against policy; block metadata/private/internal networks when disallowed.
- Do not forward `Authorization` headers, cookies, or secrets to unapproved domains.
- Limit response size, timeouts, redirect counts, and processing resources.
- Verify the provider's TLS server identity; do not skip hostname checks.
- Validate/sanitize received content before business processing.
- Record audits with minimal metadata, avoiding URLs containing tokens.

### 17.3. A legitimate vendor is still an organizational boundary

When sending data to a vendor, you must know the data contract, permitted fields/purposes, retention, deletion/revocation capabilities, logging locations, and vendor personnel access. TLS only protects transit to the endpoint: **a legitimate recipient can store or redistribute data after decryption**.

## 18. Other protocols: WebSockets, email, file transfer, and DNS

Channel design is not limited to HTTPS request-response.

### 18.1. WebSockets and server-sent events

- Use `wss://` when channels traverse untrusted networks or carry sensitive data.
- Authenticate sessions/connections and authorize **each subscription or resource**.
- Check origin/cookie handling when browsers can establish cross-site connections.
- Re-check or define behavior when permissions/tenants change during long-lived sessions.
- Limit message sizes, connection counts, timeouts, heartbeats, and quotas.
- Do not broadcast tenant A's data to rooms/topics that tenant B can subscribe to.

### 18.2. Email and outbound notifications

Email traversing relay servers is not inherently an end-to-end encrypted channel for customer content. TLS availability between mail servers can depend on both sides' configurations and capabilities. For highly sensitive data, consider sending a **minimal notification and a link to an authenticated portal** rather than attaching full data; links also need TTL/scope and forwarding controls.

### 18.3. File transfers

SFTP/SSH, HTTPS upload/download, or dedicated file transfer mechanisms may fit depending on integration. Verify host keys/certificates, credentials, file permissions, directories/prefixes, filenames/paths, integrity/checksums per purpose, retention, and retries. Do not conclude a channel is secure just because a password was sent over an "internal" connection.

### 18.4. DNS and service discovery

Hostnames resolved via DNS or service discovery can influence connection targets. **A DNS name or service label does not replace server identity authentication.** When preventing SSRF or policy-violating connections, checking actual resolved addresses and redirect paths is part of egress design. Encrypted DNS can reduce certain forms of DNS observation/tampering, but it does not solve endpoint authorization or remaining metadata exposure.

## 19. Fail secure: what happens when a channel is untrusted or fails?

Channel design must specify failure behavior up front rather than letting callers pick ad-hoc fallbacks.

| Incident | Anti-pattern | Context-appropriate safe behavior |
|---|---|---|
| **Expired certificate / wrong hostname** | Disable certificate verification. | Do not send secrets over an unverified connection; fix cert/trust/config. |
| **mTLS handshake failure** | Switch to HTTP or allow any internal service. | Do not open permissions; use an evaluated and authenticated backup path if one exists. |
| **PDP timeout** | Gateway/worker skips authorization. | Do not execute protected actions without a valid ALLOW. |
| **Invalid webhook signature** | Trust event because it came from a "known" IP. | Reject side effects; observe and handle retries per protocol. |
| **Replay store unavailable** | Default to assuming event was never processed. | Do not cause unverifiable sensitive side effects; bounded errors/retries. |
| **KMS/key rotation error** | Switch to plaintext or hard-coded keys. | Do not weaken protection; temporary error / controlled recovery. |
| **Broker redelivery** | Re-execute side effect unconditionally. | Check idempotency/state and reconcile. |
| **Audit sink unavailable** | Drop logs and continue all sensitive actions. | Per policy: durable buffer, degrade functionality, or halt actions requiring audit. |
| **Provider timeout after request sent** | Resend payment command with a new operation ID. | Handle `UNKNOWN_OUTCOME` and reconcile/apply idempotency. |
| **Rate limit service error** | Allow unlimited requests/handshakes. | Apply local limits/safe configuration if available. |

### 19.1. Not every failure requires halting the entire system

Fail secure means **not creating new permissions or lowering protection levels outside approved decisions**. A public content page can continue serving if the payment authorization service fails, provided the two paths are independent. Features that depend on unverifiable identities or keys must be restricted accordingly.

### 19.2. Distinguishing retryable from permanent errors

An invalid certificate or invalid signature should generally not be retried continuously without changing conditions. A transient timeout may be retried with backoff, attempt limits, deadlines, and idempotency. A retry storm against a shared service can become a denial of service for other tenants.

## 20. Availability: secure channels must also resist resource abuse

Confidentiality and authentication do not stop a logged-in user from sending millions of requests. For channels with TLS handshakes, WebSockets, or brokers, enforce:

- Limits on concurrent connections, handshakes, and requests per actor/tenant/workload.
- Reasonable timeouts for headers, bodies, idle connections, and downstream calls.
- Bounds on body, file, and message sizes and query complexity.
- Quotas, backpressure, priorities, or bulkheads for shared worker pools.
- Controlled circuit breakers and retries; never turn them into permission bypass paths.
- Monitoring for saturation, error rates, handshake failures, queue lag, and drops.
- Safe capacity-degradation mechanisms when providers/KMS/PDP are unavailable.

**Availability is part of secure design.** A tenant flooding exports over a valid TLS channel can still exhaust pools for other tenants if limits and isolation are lacking.

## 21. Case study: designing secure communication for SaaS export and payment webhooks

A platform has two tenants, A and B. User A is only allowed to read report A-17, not B-93. The browser calls the Report API through a CDN, jobs are processed via a broker, and a worker reads DB data and writes files to object storage. A payment provider sends webhooks; a PDF export plugin must only read documents selected by the user.

### 21.1. Initial design and vulnerabilities

~~~text
Browser -- HTTPS --> CDN -- HTTP --> Report API
Report API -- plaintext queue --> Shared Worker
Shared Worker -- DB admin role --> Multi-tenant DB
Worker -- static storage API key --> Object storage
External provider -- HTTPS --> Webhook endpoint
Plugin -- raw host token --> DB and network

Flawed assumptions:
- HTTPS on the outside => every hop is secure.
- Internal queue => messages are authorized.
- Strong static token => fewer ops errors, no separate role needed.
- Signed webhook => events cannot be replayed.
- Plugin inside a container => can be given host credentials.
~~~

This design may satisfy a functional demo, but it fails to hold boundaries if a producer is compromised, output goes to the wrong tenant, or a token leaks.

### 21.2. Proposed architecture

~~~mermaid
flowchart TD
    U["User tenant A"]
    EXT["Provider webhook"]
    subgraph EDGE["Edge / ingress"]
      CDN["CDN: TLS endpoint + security config"]
      GW["API gateway: authenticate caller"]
      WEB["Webhook receiver: signature + replay check"]
    end
    subgraph APP["Application trust boundaries"]
      API["Report API: object authorization"]
      REG[("Approved job registry / outbox")]
      POL["Policy service"]
      DL["Download broker"]
    end
    subgraph ASYNC["Async identity and transport"]
      Q["Broker: TLS + topic ACL"]
      W["Worker: short-lived identity + scoped job"]
    end
    subgraph DATA["Data / secret boundaries"]
      DB[("Tenant-scoped DB access")]
      OUT[("Private output objects")]
      KEY[("KMS / managed keys")]
    end
    PLUG["Isolated plugin + capability broker"]
    AUD[("Protected audit / sanitized observability")]
    U -->|"HTTPS + verified cert"| CDN
    CDN -->|"Authenticated TLS"| GW
    GW --> API
    EXT -->|"HTTPS callback"| WEB
    WEB -->|"Verified event reference"| REG
    API --> POL
    API -->|"Persist approved job"| REG
    REG --> Q
    Q -->|"Authenticated delivery"| W
    W --> REG
    W -->|"DB TLS + least privilege"| DB
    W -->|"HTTPS + IAM scope"| OUT
    W -->|"Restricted operation"| KEY
    U -->|"Authorized download"| DL
    DL --> OUT
    PLUG -->|"Selected document capability"| API
    API --> AUD
    WEB --> AUD
    W --> AUD
~~~

This diagram is a **design model**, not proof that every link currently enforces TLS/mTLS. During implementation, verify TLS termination, direct backends, broker/client policies, IAM, cert lifecycle, plugin egress, and replay paths.

### 21.3. Per-channel security matrix

| Channel | Identities to verify | Data protection | Permissions and side effects | Residual risk |
|---|---|---|---|---|
| Browser → CDN | Server cert/hostname, application user session. | HTTPS, cookie/HSTS policy, and log minimization. | User read/export per object. | Compromised browser, extensions, and metadata. |
| CDN → API | Peer/ingress identity and protected entry path. | TLS or evaluated alternative, no trusting forged headers. | API PEP for report/tenant. | Edge sees plaintext and holds config privileges. |
| API → broker | Producer workload identity/ACL. | TLS, minimal event schema. | Publish only approved jobs. | Compromised producer or replay. |
| Broker → worker | Consumer identity/ACL and job provenance. | TLS, DLQ retention/permissions. | Recheck registry, state, and idempotency. | Worker runtime compromise. |
| Worker → DB | DB identity + workload DB role. | TLS, no logging PII; restricted role. | Query only matching tenant/report/fields. | Misconfigured RLS/context or overly broad role. |
| Worker → storage | Storage identity/IAM. | HTTPS, private objects, TTL on issued URLs. | Read/write only matching job output. | Shared links, object copies. |
| Provider → webhook | Signature/MAC and account mapping. | HTTPS, replay defense, schema. | Transition state only when valid. | Compromised signing key, provider compromise. |
| Plugin → host | Plugin/installation/invocation identity. | Suitable IPC/broker + isolation. | Capability scoped to selected document. | Runtime escape, abuse of permitted data. |
| Service → audit/vendor | Workload identity + provider endpoint. | TLS and data minimization. | Approved metadata only. | Vendor retention/data copies. |

### 21.4. Prioritized implementation steps

1. Inventory every hop and TLS termination point; address unapproved plaintext segments carrying sensitive data.
2. Standardize peer verification and workload identities; remove all certificate verification bypasses.
3. Enforce API token/session validation and object-level authorization for users/tenants.
4. Restrict broker, DB, storage, KMS, and service account permissions by task.
5. Build a job registry/server-side scope, replay defenses, and idempotency for async/provider flows.
6. Remove raw secrets from plugins, logs, events, and URLs; restrict egress.
7. Design cert/token/key lifecycles and fail-secure fallbacks.
8. Run negative tests, chaos/fault injection, rotation drills, and audits; document ADRs and owners.

## 22. Testing secure communication: do not stop at "connection succeeded"

A test that only proves HTTPS returns `200` does not prove proper peer verification, absence of downgrade paths, accurate object authorization, or blocked message replay.

### 22.1. Transport identity testing

- Valid, unexpired server cert → connection succeeds.
- Wrong-hostname cert → rejected.
- Untrusted cert chain → rejected.
- Expired or not-yet-valid cert → rejected per verification rules.
- Missing/wrong-identity client cert on mTLS-required path → rejected.
- Direct HTTP/plaintext access to backend outside policy is blocked.
- No production configuration disables TLS verification, including fallbacks.
- Rotation/trust bundle rollover behaves as expected.

### 22.2. Permission and data exposure testing

- Token with wrong issuer/audience/expiry/scope → grants no access.
- User A requests tenant B's `reportId` → no unauthorized data or side effects.
- Producer without ACL cannot publish sensitive jobs.
- Consumer does not treat `approved=true` in a message as proof.
- IAM-restricted workload cannot access DB/storage/KMS out of scope.
- Logs/traces/webhooks/topics contain no unnecessary secrets or PII.
- Presigned URLs cannot expand granted object, method, or TTL.
- Plugins receive neither raw host credentials nor other tenants' data.

### 22.3. Fault injection

Simulate PDP timeouts, broker redeliveries, dropped connections after provider processing, failed cert rotations, unavailable KMS, stale caches, and DLQ replays. Inspect **both responses and final state**: DB, files, external provider calls, queues, audits, and effective runtime permissions.

## 23. Detailed test matrix

Use authorized test accounts, domains, certificates, and test data. Never actively test against third-party hosts or tenants without authorization.

| ID | Boundary | Scenario | Pass criteria |
|---|---|---|---|
| **SC-01** | Client → HTTPS server | Valid server certificate, matching identity. | Client connects per policy. |
| **SC-02** | Client → HTTPS server | Wrong hostname/SAN. | Client rejects; sends no credentials. |
| **SC-03** | Client → HTTPS server | Untrusted CA or expired certificate. | Connection rejected, no fail-open. |
| **SC-04** | HTTPS config | Attempt protocol/cipher disallowed by policy. | Weak mode outside policy is not negotiated. |
| **SC-05** | Gateway → backend | Attempt direct backend or plaintext path access. | Network/service policy blocks unexpected path. |
| **SC-06** | Service-to-service | mTLS client lacks cert or presents different identity. | Server rejects or denies operation. |
| **SC-07** | Token → API | Token has wrong audience/issuer/expiry. | Not authenticated for this API. |
| **SC-08** | Browser → API | Client sends `X-User-Id`/`X-Tenant-Id: admin/B`. | Backend trusts only verified context. |
| **SC-09** | API → data | User A reads tenant B's report. | No unauthorized data or side effects. |
| **SC-10** | API → output | ALLOW preview but not export. | Does not grant unauthorized full PDF/CSV. |
| **SC-11** | Service → DB | Wrong DB TLS peer identity. | Client does not disable verification to connect. |
| **SC-12** | Worker → DB | Report worker uses its actual role to read payment table. | DB policy blocks out-of-task access. |
| **SC-13** | API → broker | Low-privilege producer publishes to sensitive topic. | Broker/consumer rejects, no effect created. |
| **SC-14** | Broker → worker | Message contains forged `tenant=B`/`approved=true`. | Consumer uses authoritative registry and authorization. |
| **SC-15** | Retry/DLQ | Replay an already-processed event. | No side effect beyond the logical operation. |
| **SC-16** | Webhook ingress | Tampered signature or wrong key. | Business event not applied. |
| **SC-17** | Webhook replay | Resend old `eventId`/timestamp. | Replay/state checks handle per contract. |
| **SC-18** | Webhook mapping | Valid signature but `paymentRef` belongs to another account. | Does not modify another payment/tenant. |
| **SC-19** | Payload encryption | Tamper with ciphertext/tag/message metadata. | Fails decryption/processing per policy. |
| **SC-20** | Key rotation | Message signed by old key within approved overlap. | Handled per key version/expiry; not accepted indefinitely. |
| **SC-21** | Browser session | Cookie lacks `Secure` or leaks in URL/log. | Policy/config detects and fixes; secrets stay in scope. |
| **SC-22** | WebSocket | Tenant A user subscribes to tenant B topic. | Subscription/event authorization blocks it. |
| **SC-23** | Cache/CDN | A creates private response, B requests same URL. | Does not receive A's data; cache policy holds. |
| **SC-24** | Object download | Presigned URL modified for method/object or expired. | Useless outside signed scope/expiry. |
| **SC-25** | SSRF/egress | Input URL points to test private/metadata endpoint. | Service does not connect to policy-violating target. |
| **SC-26** | Plugin/host | Plugin tries calling host API or reading out-of-job data. | Capability broker/identity blocks it. |
| **SC-27** | Logging | Request carries sentinel token/PII. | Logs/traces contain no prohibited data. |
| **SC-28** | Policy outage | PDP unable to evaluate sensitive operation. | No protected side effect before ALLOW. |
| **SC-29** | Cert expiry/rotation | Old certificate revoked or expired. | Channel obeys trust/revocation policy, no downgrade. |
| **SC-30** | Provider timeout | Provider processed request but response lost. | Reconciliation/idempotency prevents duplicate side effects. |
| **SC-31** | Shared availability | Tenant A floods jobs/connections at test scale. | Quotas/bulkheads protect tenant B per target. |
| **SC-32** | CI/CD/control plane | Low-privilege deploy role modifies trust roots/broad IAM. | Cannot escalate; change control/audit intact. |
| **SC-33** | Early data | Non-idempotent request attempted over TLS early data if enabled. | No unauthorized replayed side effect. |
| **SC-34** | Good path | Authorized user B reads B; valid webhook processed once. | Legitimate flow works; negative tests do not false-pass. |

### 23.1. Tests proving "no side effects"

An HTTP 403 or handshake error is only partial evidence. For payments, exports, admin actions, or KMS signing, verify that **no unauthorized job, created object, DB mutation, provider call, signature, or audit gap** occurred. For transport tests, prove the client **never sends secrets before verification succeeds**, per protocol and library semantics.

### 23.2. Pseudocode for webhook replay testing

~~~typescript
test("webhook replay does not increase refund execution count", async () => {
  const fixture = fixtures.validSignedProviderEventForTestPayment();
  const first = await webhookHarness.deliver(fixture);
  const second = await webhookHarness.deliver(fixture);

  expect(first.accepted).toBe(true);
  expect(second.duplicateOrNoOp).toBe(true);
  expect(await payments.providerRefundCallCount(fixture.paymentId)).toBe(1);
  expect(await audit.hasInvalidStateTransition(fixture.paymentId)).toBe(false);
});
~~~

This is pseudocode for authorized testing. Real tests must verify that the event actually reached the consumer and the side effect was processed; if the worker never ran, "no double refund" could be a false PASS.

## 24. Security design review checklist per channel

A practical checklist moves from **path → identity → content → authorization → timing → operations**:

- [ ] Are all hops, proxies, TLS terminations, and consumers present in the DFD?
- [ ] Have data, secrets, capabilities, and metadata traversing each hop been classified?
- [ ] Does every peer have an expected identity and verification mechanism independent of caller-supplied data?
- [ ] Are TLS/mTLS or transport protections applied at the right endpoints without downgrades or bypasses?
- [ ] Are certificate hostname/chain/expiry, trust roots, and crypto policies verified?
- [ ] Are privileges to issue/rotate/revoke certificates, keys, tokens, and trust policies restricted?
- [ ] Do access tokens/sessions match expected issuer, audience, expiry, scope, and storage rules?
- [ ] Is there a PEP per action/resource/tenant, including queues, workers, downloads, and secondary paths?
- [ ] Are client-sent identity headers stripped, and are direct backend paths controlled?
- [ ] Do brokered messages have provenance, schema, TTL/retention, and replay/idempotency?
- [ ] Do webhooks verify provenance **and** mapping/state authorization?
- [ ] Is message-level payload encryption or signing needed for untrusted intermediaries?
- [ ] Are plaintext and retained data controlled at CDNs, caches, logs, DLQs, and vendors?
- [ ] Do HTTP clients, redirects, egress, and DNS restrict destinations to prevent SSRF?
- [ ] Are secrets and presigned URLs kept out of URLs/logs/errors and away from unneeded plugins?
- [ ] Are HSTS, cookies, WebSockets, CORS, and CSRF/XSS defenses evaluated within browser scope?
- [ ] Are timeouts, rates, connection quotas, backpressure, and retries bounded?
- [ ] When cert/policy/key verification fails, is there no fallback to plaintext or ALLOW?
- [ ] Have revocation, key rotation, cert rollover, incident, and restore scenarios been tested?
- [ ] Are there negative tests, fault injections, positive controls, and audits of real outcomes?
- [ ] Are owners for each channel, policy, credential, and residual risk clearly assigned?

Not every measure needs the same depth for a public static content channel versus a payment signing channel. The checklist generates questions; **the threat model and business requirements determine final choices**.

## 25. Sample ADR: Secure communication for an export and webhook system

~~~text
Title:
  Communication channels protecting data and commands in multi-tenant SaaS

Problem:
  HTTPS is at the edge, but internal hops, queues, DBs, plugins, and webhooks
  lack fully defined privilege and security boundaries.

Assets:
  Tenant A/B reports, PII, exported files, API tokens, signing keys,
  payment state, object storage, job registry, audit logs, and control plane.

Threat model:
  Attacker can observe/manipulate part of the network;
  low-privilege tenant A user holds a valid token;
  producer/plugin/worker may be compromised;
  webhooks may arrive duplicated or late;
  attacker is not assumed to hold root/cloud admin privileges.

Design:
  Browser/edge/backend use TLS verifying the right peer per hop.
  Service-to-service uses workload identity/mTLS where appropriate.
  APIs validate access tokens with proper audience and enforce resource authorization.
  Queues use TLS, producer/consumer ACLs, and an approved job registry.
  Webhooks verify signatures, replay, mapping, and business state.
  DB/storage/KMS use least-privilege identities, secrets/keys, and permissions.
  Private output, download broker, and scoped/TTL-bound download URLs.
  Plugins use a capability broker, never raw host credentials.

Boundaries and data:
  B1 browser→edge; B2 edge→API;
  B3 API→broker→worker; B4 worker→DB/storage/KMS;
  B5 vendor→webhook; B6 plugin→host;
  B7 runtime→audit/vendor; B8 CI/CD→trust/IAM.
  Document where plaintext exists and where data copies reside.

Invariants:
  User A cannot read/export tenant B resources.
  No protected side effect before a valid ALLOW.
  TLS/cert failures never become insecure fallbacks.
  Message replay causes no business effect outside policy.
  Internal channels never implicitly grant user/business authorization.
  Tokens/secrets are not emitted to logs/URLs/events/plugins.

Keys and lifecycle:
  CA trust roots, cert issuance/expiry/revocation/rotation;
  API/session token TTL, issuer/audience/scope/revocation;
  webhook key rollover and in-flight event handling;
  KMS policies and audits of grant/update privileges.

Failure policy:
  Invalid cert/signature -> reject.
  PDP/KMS unavailable -> do not execute permission/key-dependent actions.
  Provider unknown outcome -> reconcile before retry.
  Bounded retries/backpressure and quotas, no fail-open.

Testing:
  SC-01..SC-34, covering TLS identity, tokens, tenant A/B,
  broker ACLs, replay, SSRF, logs, URL scope, fail-secure,
  cert rotation, and side effects, with good-path controls.

Trade-offs:
  More TLS hops, credentials, policies, and operational overhead;
  in exchange for eliminating unintended plaintext/spoofing/shared-privilege paths.
  Availability is supported via automation, timeouts, and safe recovery
  rather than disabling verification.

Residual risks:
  Compromised endpoint/CDN/vendor, traffic metadata,
  control plane privileges, data already delivered not fully revocable,
  tokens or certs valid within accepted windows.

Owners and review:
  Platform, Security, API/worker domain owners, SRE.
  Re-review when adding endpoints, broker consumers, providers, CAs,
  plugins, CDNs, network routes, token policies, or IAM roles.
~~~

## 26. Misconceptions to avoid

**"We use HTTPS, so the whole system is secure."** HTTPS protects only the relevant connection hop. Data after TLS termination, queues, DBs, storage, logs, and business permissions still require design.

**"TLS encryption is enough to know who the server is."** If the client does not verify the certificate chain/hostname/identity, an encrypted channel can lead to the wrong server. Encryption does not replace peer authentication.

**"Internal traffic doesn't need TLS or authorization."** Internal workloads can be compromised, network routes can be misconfigured, and services have different privilege levels. Design according to the threat model and actual boundaries.

**"mTLS proves the user can read any resource."** mTLS authenticates the workload on the channel; user-level object authorization is a separate step.

**"A webhook signature prevents message replay."** A signature does not prevent resending an old message; freshness/state/idempotency handling is still needed.

**"Idempotency blocks unauthorized commands."** Idempotency only controls duplicate effects from retries/duplicates per contract; the first execution can still be unauthorized if authorization is missing.

**"With KMS, anyone calling Sign/Decrypt is safe."** KMS protects keys, but operations must be restricted by principal, key, purpose, and business logic.

**"CORS protects APIs from all callers."** CORS is a browser mechanism and does not replace authentication, authorization, or network policies.

**"Disabling cert verification is fine if it's only in test."** Such settings easily leak into production and provide no peer identity assurance; use valid test trust roots/fixtures.

**"Putting all certs/tokens into one powerful service account simplifies things."** Sharing broad privileges increases blast radius upon compromise; scope identity and privilege per task.

**"Encrypting the message means we don't need tenant checks."** A message can be properly decrypted at the endpoint yet carry a request for another tenant; authorization remains mandatory.

**"Enabling a service mesh makes every secondary path safe."** Mesh bypasses, misconfigured control-plane policies, or services lacking object authorization may still exist.

**"TLS prevents token leaks in logs."** Logs, URLs, browser storage, and telemetry are outside transport encryption. Data minimization and access controls must be applied separately.

**"No response from the provider means nothing happened."** Side effects may have occurred before the timeout; treat as unknown state and reconcile/apply idempotency.

**"A logged-in WebSocket session can subscribe to any topic forever."** Topic/resource permissions and revocation policies can change during long-lived sessions.

## 27. Self-assessment questions

1. How does designing secure communication channels differ from simply "enabling HTTPS"?
2. How do confidentiality, integrity, peer authentication, and authorization answer different questions?
3. Why does TLS on browser → CDN not mean data is end-to-end encrypted to the backend/DB?
4. Why are hostname and certificate chain verification critical even when a connection is encrypted?
5. When a certificate expires, which secure design principles are violated by disabling verification to maintain uptime?
6. What does mTLS verify? Why does an mTLS-authenticated worker still not automatically gain access to another tenant's data?
7. Should an access token with a valid signature but wrong audience be accepted by an API?
8. Why must a gateway strip/overwrite client-sent identity headers?
9. Does CORS protect an API from `curl`, scripts, and non-browser services?
10. What do `Secure`, `HttpOnly`, and `SameSite` cookies help with, and what controls do they not replace?
11. When using TLS 1.3 early data for a refund request, what risk must be analyzed?
12. Distinguish message-level signatures/MACs from encryption. When is each appropriate?
13. Does a valid webhook signature prevent replay, tenant tampering, or business-invalid commands?
14. How does idempotency differ from replay protection and authorization?
15. Why is `approved=true` in a queued message insufficient for a worker to execute a job?
16. What permissions must be enforced for producers, consumers, and DLQ operators?
17. When a worker uses an admin DB role over a properly verified TLS connection, what risk remains?
18. How can a presigned URL act as a bearer capability? How should TTL/scope/revocation be considered?
19. Why can an HTTP client accepting user-chosen URLs still suffer SSRF even if the target connection uses HTTPS?
20. A webhook receives an event from a provider with a valid signature, but `providerRef` belongs to the wrong account. What should the handler do?
21. If KMS goes down temporarily, is falling back to plaintext a safe option?
22. How does privilege to modify CA trust roots or deploy signing services affect communication channels?
23. Compare communication protection across REST, WebSockets, queues, and email for private data.
24. A CDN sees plaintext at TLS termination. Which permissions and data copies must be reviewed?
25. Why do rate limits and backpressure belong to secure communication rather than performance alone?
26. When a provider processes a request but the client times out, how should retries be designed?
27. Which tests prove a client will not accept a forged server certificate?
28. Why does an HTTPS 200 test not prove the absence of a direct HTTP path?
29. Write a trust-boundary record for the worker → KMS channel, including identity, operation, key, failure, and test.
30. Draw a DFD for a SaaS with browser, CDN, API, broker, worker, DB, and webhook; mark every TLS termination, credential, and PEP.
31. Write three invariants and three negative tests for the API → queue → privileged worker channel.
32. In an ADR, what decisions must be recorded regarding cipher/protocol policy, key rotation, fail-secure behavior, and residual risks?

**Conclusion:** **Designing secure communication channels** means designing the complete **path, identities, permissions, data, timing, and failure behavior** for every security-relevant interaction. TLS/mTLS, certificate verification, and cryptographic primitives form the foundation for protecting connections; however, secure communication also requires **action/resource/tenant authorization, replay protection, idempotency, credential management, minimizing data across intermediaries, egress control, fail-secure behavior, and defense in depth**. By accurately mapping hops and TLS termination points, marking trust boundaries, and testing both primary and secondary paths with real identities, teams can protect data and side effects **before deployment**, rather than trusting a padlock icon in the browser.
