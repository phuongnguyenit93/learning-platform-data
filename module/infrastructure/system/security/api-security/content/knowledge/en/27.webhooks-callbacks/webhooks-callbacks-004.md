# Provider and Callback Endpoint Allowlisting

Webhooks allow one system to push events to another without requiring the receiver to poll continuously. A provider can push events to your enterprise API; conversely, your platform can send callbacks to URLs registered by customers. Both directions introduce a network boundary that requires control: inbound webhooks must originate from valid providers, while outbound callbacks must only be delivered to verified endpoints within permitted configuration boundaries.

**Provider and callback endpoint allowlisting** defines which providers are permitted to send webhooks, which addresses/hostnames are allowed to receive callbacks, and which conditions must be met before accepting or establishing a connection. Allowlisting reduces the attack surface, but it does not replace webhook signatures, service authentication, authorization, replay protection, or SSRF controls.

Within `SECURITY_API_SECURITY`, webhooks must be designed around endpoints, tenants, event types, and business workflows. Two flows must be distinguished: providers sending into the system (inbound) and the system sending out to customer callbacks (outbound). Each direction has a distinct trust model and allowlist management approach.

## 1. Two webhook directions and trust boundaries

```mermaid
flowchart LR
    P[Webhook Provider] -->|Inbound HTTPS event| G[Webhook Gateway/API]
    G --> V[Provider verification and signature check]
    V --> Q[Validated event queue]
    Q --> S[Business service]
    S --> O[Outbound callback dispatcher]
    O -->|HTTPS callback| C[Customer callback endpoint]
```

| Flow | Who initiates the connection? | What does the allowlist control? | Primary authentication evidence |
|---|---|---|---|
| Inbound webhook | Provider calls the enterprise endpoint | Provider network ranges/egress identity and accepted endpoint routes | Payload signature, timestamp, event ID; optionally mTLS |
| Outbound callback | System calls URL registered by tenant | Permitted callback hostname, scheme, port, DNS/IP, and path | Endpoint ownership/verification, TLS, and callback sender secret/signature |

Do not merge these two lists into one. Provider webhook IPs are inbound connection sources; callback URLs are outbound connection destinations. A provider may use multiple IPs or CDNs that change over time, whereas callback endpoints may be independently managed by each tenant.

## 2. Provider allowlisting for inbound webhooks

Inbound webhook endpoints are typically exposed on the public Internet so providers can reach them. The system must identify valid providers and which events each provider is permitted to send.

### 2.1. Registry of supported providers

Manage providers in a server-side configuration registry, for example:

| Provider ID | Inbound route | Verification mechanism | Accepted events |
|---|---|---|---|
| `payment-a` | `/webhooks/payment-a` | HMAC signature + timestamp | `payment.succeeded`, `payment.failed` |
| `shipping-b` | `/webhooks/shipping-b` | Public-key signature | `shipment.updated`, `shipment.delivered` |
| `identity-c` | `/webhooks/identity-c` | mTLS + signature per contract | `identity.changed` |

These names are examples only. Each provider needs an owner, protocol documentation, secret/key versions, endpoint route, event allowlist, retry semantics, and a rotation procedure. Never take `providerId` from the request body and trust it as the originating source. The provider must be determined by the route/configuration and corresponding authentication evidence.

### 2.2. Provider IP allowlisting

If a provider publishes stable source IP ranges, inbound traffic can be restricted by CIDR at the firewall, load balancer, API gateway, or reverse proxy. This drops unrelated traffic before it hits the application.

When using an IP allowlist:

- Obtain IP ranges from the provider's official documentation or official support channels.
- Record the source, verification timestamp, owner, and next review date.
- Support multiple IPv4/IPv6 CIDRs if published by the provider.
- Update before the provider changes IPs; monitor network change announcements.
- Filter early at the firewall/gateway rather than checking only inside the controller.
- Maintain a rollback plan in case a CIDR update drops legitimate webhooks.
- Never overly broaden IP ranges as a temporary workaround for an incident.

An IP allowlist is a network-origin signal; it does not prove the payload is unaltered or which tenant an event belongs to. IPs can be shared via cloud egress, CDNs, or proxies; an allowed IP might also be used by other workloads on the same infrastructure. Therefore, signatures and event context must still be verified.

### 2.3. Never rely on IP allowlisting as the sole authentication layer

If an attacker can send requests from an allowed IP—such as via shared infrastructure or a compromised host—they can bypass an IP filter. HMAC or digital signatures over the raw request body verify that the payload was created by the party holding the corresponding key.

For HMAC:

- Each provider or endpoint should have its own secret.
- Compare signatures using constant-time comparison.
- Compute signatures over the exact raw body / canonical string specified by provider documentation.
- Do not parse and re-serialize JSON before verification if the protocol signs raw bytes.
- Support key IDs/versions for rotation and selecting the right secret.
- Do not log secrets or full signatures unless necessary.

For public-key signatures, the provider signs with a private key and the system verifies with a trusted public key. Manage key IDs, allowed algorithms, issuers, rotation, and trust lifetimes. Never fetch an arbitrary public key URL from the payload and automatically trust it.

### 2.4. mTLS and connection-layer identity

Mutual TLS can verify the provider's client certificate at the gateway or service. Certificates must be validated for chain, SAN/identity, expiry, revocation, and the appropriate trust store. Do not merely accept a certificate signed by any public CA; bind the identity to the specific provider.

mTLS protects connection identity, whereas signatures protect event integrity across proxies/queues and enable application-layer verification. Both can be combined if the threat model warrants it. Never assume TLS termination at the load balancer means the application has verified provider identity; pass the identity over a trusted channel or re-verify at the service.

## 3. Inbound endpoints must bind provider to route and event type

Prefer dedicated routes per provider, or a shared route backed by a registry and verifier that explicitly selects the provider. Dedicated routes generally help isolate configurations, keys, and parsers by protocol.

Example:

```text
POST /webhooks/provider-a
POST /webhooks/provider-b
POST /webhooks/provider-c
```

Do not use a single endpoint accepting all payloads and guessing the provider solely from a `source` field in JSON. If a shared endpoint is necessary, verify credentials before accepting `providerId`, and enforce separate schemas/event allowlists per provider.

After verifying the signature, also check:

- Is the event type in the provider's allowlist?
- Are the event ID and timestamp valid?
- Does the account/merchant/project reference map to a registered tenant?
- Does the resource ID belong to that tenant and integration?
- Is the event valid for the current business state?
- Does the payload conform to the expected schema/version, size limit, and content type?

A valid signature proves only that the event was signed by the key holder; it does not automatically authorize the event to modify arbitrary objects in the system. Enforce tenant/object scoping and business invariants before side effects.

## 4. Managing CIDR allowlists and updating provider IPs safely

Provider IP ranges can change due to region expansion, CDN migrations, or infrastructure changes. An update procedure should include:

1. Official source and signature/authentication if the provider offers a feed.
2. Validation of CIDR syntax, address classes, and reasonable scope.
3. Review of unusual changes, especially overly broad ranges or entries covering private/reserved space.
4. Recording allowlist versions and effective timestamps.
5. Atomic firewall/gateway updates or controlled overlap windows.
6. Monitoring rejected webhook rates and provider delivery failures.
7. Rollback capability to the previous version if issues arise.

Never load IP lists from a URL supplied by a request or tenant. If auto-syncing from a provider, the source URL must be statically configured, TLS/issuer verified, and content-validated. CIDR feeds affect network trust and therefore require restricted change permissions and auditing.

Avoid caching allowlists indefinitely or leaving gateway instances with divergent versions for long periods. Monitor the active version on each node and alert on configuration drift.

## 5. Callback endpoint allowlisting for outbound webhooks

Outbound callbacks typically allow tenants to register URLs to receive events. This is a sensitive feature because the backend opens network connections to customer-supplied addresses. Left unchecked, callback URLs become an SSRF primitive for probing metadata endpoints, private networks, or management services.

### 5.1. Store callback endpoints as managed resources

A callback endpoint should have clear metadata:

| Field | Purpose |
|---|---|
| `endpoint_id` | Internal identifier, not a secret |
| `tenant_id` | Owner of the endpoint |
| `url` | Parsed/normalized URL stored/encrypted per policy |
| `status` | `PENDING_VERIFICATION`, `ACTIVE`, `PAUSED`, `REVOKED` |
| `allowed_events` | Event types the tenant is subscribed to receive |
| `verification_method` | Challenge, secret proof, or ownership verification workflow |
| `secret_version` | Signing secret version used to sign callbacks |
| `created_at`, `verified_at` | Lifecycle auditing |
| `last_delivery_at` | Recent activity tracking |
| `failure_count` | Operational signal; not used alone to conclude abuse |

Never allow a client to submit `tenant_id` and write it directly into the endpoint record without authorization checks. Derive the tenant from the trusted principal/context. Only users/services authorized to manage the tenant's integrations may create, edit, verify, or revoke callback endpoints.

### 5.2. URL policy and scheme

For public callbacks, prefer allowing only `https`. Permit `http` only in local/test environments or explicitly approved use cases; never allow production tenants to pick HTTP arbitrarily since payloads may carry business data.

Parse URLs with a standard library and validate:

- Allowed scheme.
- Valid hostname after canonicalization.
- Port in allowlist, typically 443 for HTTPS.
- No userinfo such as `user:password@host`.
- No fragments or unnecessary components.
- Path within length limits and free of unusual characters/control sequences.
- No credentials embedded in query strings.

Never validate URLs with `startsWith("https://")` or naive regexes. Different URL parsers interpret userinfo, Unicode/IDN, IPv6 literals, percent-encoding, and trailing dots in hostnames differently. Use a single canonical parser, persist the normalized representation, and use that exact representation at dispatch time.

### 5.3. Blocking internal addresses and SSRF

If callback URLs allow arbitrary hostnames, resolve DNS on every delivery and check all A/AAAA records. Reject loopback, private, link-local, unspecified, multicast, reserved, and internal organizational subnets. Handle IPv4-mapped IPv6 and special IP formats using a reliable IP/CIDR library.

Do not check DNS only when the tenant registers the endpoint. DNS can change after verification; an attacker can use DNS rebinding to return a public IP at registration time and a private IP at callback delivery time. Validate at connection time and ensure the HTTP client connects to the exact verified IP while keeping TLS hostname verification and SNI set to the original hostname.

If safe pinning of the validated destination is not possible, use a dedicated egress proxy with SSRF protection. Combine this with network firewalls blocking private/link-local/metadata ranges and administrative subnets. Never rely on application URL validation as the sole defense.

### 5.4. Redirects and callback destinations

Disable auto-follow redirects for callback delivery by default. A redirect can move traffic from a verified public hostname to an internal IP or a non-allowlisted domain. If the product must support redirects:

- Cap the maximum hop count to a small number.
- Revalidate scheme, host, port, DNS/IP, and policy for every `Location`.
- Never forward signing secrets, authorization headers, or cookies to a new origin.
- Enforce total timeout and byte budgets across the entire chain.
- Audit the normalized redirect host without logging signed query secrets.

Redirects are not a valid way for tenants to move callbacks to a different endpoint without going through the update and verification process. It is better to require tenants to update the endpoint and re-verify.

## 6. Verifying callback endpoint ownership

Before sending real data, verify that the tenant controls the endpoint or is authorized to configure it. Common methods:

### 6.1. Challenge verification

The system generates a short-lived random challenge and sends it to the callback URL. The tenant's endpoint must echo the challenge in a defined response format. Bind the challenge to `endpoint_id`, tenant, and expiry; never reuse it across endpoints.

A challenge only proves the endpoint can receive and respond at the time of verification. It does not prove the endpoint always belongs to the tenant or remains network-safe in the future. Every delivery still requires SSRF destination checks.

### 6.2. DNS TXT or domain ownership proof

If the product uses custom domains, you can require tenants to publish a DNS TXT record or complete a domain challenge. Domain ownership verification proves control of the domain, but does not automatically guarantee every path/port on that host is safe. If a tenant can subsequently point DNS to an internal IP, connection-time DNS/IP validation is still mandatory.

### 6.3. Secret proof or signed challenge

You can send a signed challenge or require the endpoint to prove possession of a secret provisioned through an administrative channel. Secrets used for callback verification must be scoped per endpoint/tenant and support rotation and revocation. Never pass secrets in URLs or write them to logs.

### 6.4. Endpoint lifecycle

An endpoint transitions to `ACTIVE` only after verification succeeds. If the URL changes, revert to `PENDING_VERIFICATION` and re-verify the new destination. When a tenant is suspended, an integration is revoked, or an endpoint exhibits abuse, pause or revoke the endpoint. Every state transition requires actor, timestamp, reason, and an audit event.

## 7. Hostname allowlisting and callback models for tenants

Three common models exist:

| Model | How it works | Flexibility and control |
|---|---|---|
| Provider-managed destinations | Send only to fixed partner hostnames | High control, minimal SSRF surface |
| Tenant allowlisted domains | Tenant registers domains, proves ownership, and gets approval | Moderate flexibility, requires lifecycle and DNS checks |
| Arbitrary public HTTPS URLs | Tenant can register almost any public URL | High flexibility, requires SSRF-safe fetcher and strong egress isolation |

If the business does not need arbitrary URLs, do not offer that capability. For example, tenants can pick from preconfigured integration providers instead of typing a raw URL. When arbitrary URLs must be supported, restrict them to public HTTPS endpoints, block private/internal destinations, and enforce checks on every dispatch.

Never allow callbacks to internal hostnames simply because a tenant claims the endpoint is valid. If a private-connectivity use case with partners exists, build a dedicated connectivity model such as VPN/private link, workload identity, or a managed egress connector; never open private IPs globally for all tenants.

## 8. Outbound callback signing

When sending callbacks, the provider should sign payloads so receivers can verify origin and integrity. A common header format:

```http
POST /hooks/events HTTP/1.1
Content-Type: application/json
X-Webhook-Id: evt_01J...
X-Webhook-Timestamp: 1795000000
X-Webhook-Key-Id: key_v3
X-Webhook-Signature: v1=...
```

The signature can be computed over the timestamp combined with the raw body per the published protocol, for example:

```text
signed_payload = timestamp + "." + raw_request_body
signature = HMAC_SHA256(endpoint_secret, signed_payload)
```

The receiver must:

- Select the secret based on the registered endpoint/key ID.
- Recompute the signature over the exact bytes and compare in constant time.
- Verify the timestamp falls within the acceptance window.
- Check that the event ID has not been processed to prevent replay.
- Validate content type and enforce body size limits.
- Process idempotently since webhooks may be redelivered.

Do not sign parsed and re-serialized JSON unless both sides share an identical canonical JSON specification. Key ordering, whitespace, and encoding can change the signature. Use raw bodies or an explicitly specified canonicalization.

Callback secrets must be unique per endpoint or at least per tenant/integration, never a single global system secret. Support time-bounded rotation: receivers can verify both old and new keys during a published window before the old key is revoked. If a secret is exposed, perform an emergency revocation rather than keeping an indefinite overlap.

## 9. Inbound signatures, timestamps, and replay protection

For inbound webhooks, verify the signature before trusting any field in the payload. Reference order:

1. Check request size, content type, and method.
2. Identify the provider from route/configuration.
3. Extract raw body and signature headers per protocol.
4. Verify signature and key ID.
5. Check timestamp and time window.
6. Check event ID/idempotency to detect replays.
7. Parse payload and validate schema/event type.
8. Map provider account/reference to the verified tenant/object.
9. Enqueue or execute idempotent business logic.

Do not trigger business side effects before verifying the signature. If a fast `2xx` response is needed so the provider stops retrying, verify and durably persist the event to a queue/outbox first, then process asynchronously.

### 9.1. Timestamp window

Timestamps bound how long old requests can be replayed. The window must account for clock skew and the provider's retry policy. Never rely on timestamps alone for replay defense: an attacker can replay the same payload within the valid window. Combine persisted event IDs with a unique constraint / idempotency store.

### 9.2. Event ID and idempotency

Create a unique key on provider + event ID or an equivalent namespace. If the event has already been processed, return an appropriate response per protocol without repeating side effects. Retain status long enough to cover retry/replay windows and audit requirements. Same event ID with differing payload/signature must be treated as an anomaly and investigated.

### 9.3. Never trust IP, User-Agent, or provider name in the body

Source IP, User-Agent, and a body `provider` field are secondary metadata. They do not replace signatures. If a proxy overwrites `X-Forwarded-For`, trust headers only from configured proxies; never use values sent directly by Internet clients to select a provider.

## 10. Outbound retries, timeouts, and delivery policies

Webhook delivery can fail when customer endpoints are temporarily unavailable. Retries must be bounded to avoid retry storms.

- Enforce explicit connect, read, and total timeouts.
- Use exponential backoff with jitter.
- Honor published retry windows and delivery policies.
- Cap the number of retries and event retention duration.
- Keep the event ID stable across all retry attempts.
- Do not permit unbounded concurrent deliveries to a single endpoint.
- Implement a dead-letter/failure state and a controlled replay mechanism.
- Isolate queues/concurrency per tenant or endpoint so one failing endpoint cannot starve all workers.

Interpret status codes strictly per the delivery contract. For example, `2xx` normally indicates receipt; `4xx` may not be retried or only retried on specific codes; `5xx`/timeouts may be retried. Never apply a blanket rule if the provider/receiver contract specifies otherwise.

If an endpoint returns a redirect, treat it as a delivery failure by default and ask the tenant to update the URL. Auto-following redirects both shifts the destination and complicates SSRF and credential-forwarding controls.

## 11. Tenant isolation and authorization for callback endpoints

Callback endpoints are tenant-owned resources. Management operations require specific permissions:

| Action | Suggested permission | Additional checks |
|---|---|---|
| Create endpoint | `webhooks:endpoints:create` | Per-tenant endpoint quota, URL policy |
| View metadata | `webhooks:endpoints:read` | Tenant scope, never return secret |
| Update URL | `webhooks:endpoints:update` | Re-run ownership verification |
| Select event types | `webhooks:subscriptions:update` | Only events the tenant is authorized to receive |
| Rotate secret | `webhooks:secrets:rotate` | Show secret only once, audit |
| Pause/revoke | `webhooks:endpoints:manage` | Verify owner and state |
| Replay delivery | `webhooks:deliveries:replay` | Check permission, idempotency, and quota |

Never allow tenant A to read, modify, pause, or replay tenant B's endpoint by swapping `endpoint_id`. Endpoint queries must be scoped by the tenant from the principal, such as `findByIdAndTenantId`, and the policy service must check ownership/action. Endpoint IDs are not secrets and do not replace object authorization.

Never expose callback signing secrets in list/detail APIs. Display a secret exactly once at creation or rotation; if lost, issue a new secret. Audit events must record actor, tenant, endpoint ID, action, and outcome without recording the secret.

## 12. Callback URL validation does not stop at registration

A common flaw is checking a URL only when a tenant creates an endpoint and assuming it stays safe forever. DNS, CNAMEs, redirects, domain ownership, and network routing can all change. Therefore:

- Validate the URL on create and update.
- Execute an ownership challenge.
- Revalidate DNS/IP right before every delivery or use a tightly controlled short-lived pin/lease mechanism.
- Connect directly to the validated destination while keeping TLS hostname verification active.
- Never auto-follow redirects.
- Block private/link-local/metadata ranges at the egress firewall.
- Revoke or pause endpoints if policy compliance fails.

If a callback URL points to a valid hostname whose DNS returns both public and private addresses, policy must reject it or strictly select a verified address per fetcher design. Never let the HTTP client arbitrarily pick a different record after the application checked another.

## 13. Resource limits and webhook abuse prevention

Both inbound webhook endpoints and outbound callback dispatchers can be abused to exhaust resources.

Inbound:

- Cap body size, header size, event count, and rate per provider.
- Limit concurrent requests and signature verification duration.
- Enforce rate limits at the gateway; do not rely solely on IP because providers may use CDNs/shared egress.
- Check event IDs and idempotency to avoid duplicate work.
- Enqueue into bounded queues; never let queues grow without limit.

Outbound:

- Enforce quotas on endpoints and events per hour per tenant.
- Cap concurrency per endpoint/tenant and total workers.
- Cap payload size, retry count, and delivery retention.
- Apply cooldowns or pause persistently failing endpoints per policy.
- Prevent tenants from registering massive numbers of callback URLs to turn the system into a network scanner.
- Monitor outbound costs and queue backlogs.

Never apply a single IP threshold that blocks all webhooks from a major provider. Combine provider identity, signatures, event rate, tenant mapping, and global capacity.

## 14. Logging, auditing, and monitoring

Record essential operational fields:

- Verified provider ID or tenant/endpoint ID.
- Inbound/outbound direction, event type, and event ID.
- Signature verification result, key version, and timestamp check result.
- Source IP or normalized destination hostname/IP per logging policy.
- Relevant CORS/route/network policy decisions.
- Delivery attempt, response status, latency, and retry count.
- Operation/correlation ID, queue state, and business processing result.
- Actor performing endpoint create/update/verify/rotate/pause/revoke actions.

Never log signing secrets, Authorization headers, cookies, full signatures unless required, signed query URLs, or full payloads containing sensitive data. For callback URLs, log filtered hostname/path; query strings can hold tokens or signed parameters.

Alerts should cover:

- Webhooks arriving from unrecognized IPs/providers.
- Spikes in invalid signatures or out-of-window timestamps.
- Replayed event IDs or same ID with differing payloads.
- Unexpected changes to provider CIDR allowlists.
- Callback endpoints resolving to private/link-local/metadata addresses.
- Rejected redirects or unusual DNS/IP changes.
- Endpoints with high timeout/5xx rates or large retry backlogs.
- Tenants creating abnormal numbers of endpoints or subscriptions.
- Secret rotations/revocations or endpoint URL changes.

Audit logs require restricted access, retention policies, and traceability. Avoid using high-cardinality raw IPs/hostnames as metric labels if your metrics backend cannot handle them; use controlled logs or aggregate by provider/tenant/route.

## 15. Testing provider allowlists and callback endpoints

Tests must verify both policy decisions and real network connections. Use mock providers and canary servers in an isolated test environment.

| Scenario | Expected outcome |
|---|---|
| Inbound from approved provider CIDR, valid signature | Accepted after timestamp/event/schema checks |
| Inbound from IP outside allowlist | Blocked at gateway/firewall if IP filtering is used |
| Valid IP but invalid signature | Rejected; no side effects |
| Valid signature but disallowed event type | Rejected or quarantined per policy |
| Timestamp too old or too far in the future | Rejected per replay window |
| Already processed event ID | Side effect not executed again |
| Same event ID with different payload | Alert raised and handled as anomaly |
| Provider IP list changes | Versioned rollout with audit, gateway nodes synchronized |
| Tenant A modifies Tenant B's endpoint | Denied by object/tenant authorization |
| Callback URL uses `http` or unknown scheme | Rejected under production policy |
| Callback URL is loopback/private/link-local | Rejected |
| DNS returns both public and private A/AAAA | Rejected or handled per proven-safe pinning policy |
| DNS rebinding between verification and dispatch | Connection cannot reach forbidden IP |
| URL redirects to private IP | Redirect rejected; no destination connection opened |
| Callback endpoint changes URL | Reverts to pending verification and revalidates |
| Endpoint ownership verification fails | Endpoint does not transition to ACTIVE |
| Callback receiver returns timeout/5xx | Bounded retries with backoff and jitter |
| Endpoint fails persistently | Paused/cooled down per policy without starving workers |
| Callback payload contains secret | Secret omitted from logs; signature still verifies |
| High volume of concurrent events | Bounded queues and concurrency limits enforced |

### 15.1. Testing the real network path

Do not unit test only `isAllowedIp()`. Stand up mock canaries on loopback/private/link-local addresses in a test network and verify no connections reach them. Test paths through proxies, service meshes, IPv4/IPv6, and DNS rebinding. Verify that the actual socket connects to the validated IP while TLS still checks the original hostname.

### 15.2. Testing provider rotation

Simulate a provider rotating CIDRs or signing keys:

1. Add the new verified version.
2. Allow a scheduled overlap if safe.
3. Send test events from the new source and verify signatures.
4. Monitor traffic arriving under the old version.
5. Revoke the old CIDR/key on schedule.
6. Verify requests using old credentials are rejected.

If an old key or host is compromised, skip the normal overlap and perform an emergency revocation.

## 16. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Trusting only provider IPs | Requests from allowed IPs can still carry forged payloads | Verify signature/mTLS and event context |
| Overly broad IP allowlist | Attackers from unrelated sources reach the endpoint | Precise CIDRs, review, and audit |
| Reading provider from JSON body | Callers self-declare provider name to select verifier | Route/credential registry determines provider |
| Trusting `X-Forwarded-For` from the Internet | Spoofed source IP bypasses filters | Trust proxy chain, overwrite header at edge |
| Allowing arbitrary callback URLs unchecked | SSRF to private/metadata/internal services | HTTPS policy, DNS/IP validation, and egress isolation |
| Validating callback URL only at creation | Subsequent DNS rebinding leads to private IPs | Revalidate at dispatch time |
| Auto-following redirects | Callbacks redirected to forbidden destinations | Disable redirects or revalidate each hop |
| Checking domain ownership alone | Domain can later flip DNS to an internal IP | Ownership proof plus continuous DNS/IP policy |
| Sharing one signing secret | Compromising one tenant affects all tenants | Dedicated secret per endpoint/tenant |
| Missing replay/idempotency defenses | Old events cause repeated side effects | Timestamp + event ID + durable deduplication |
| Taking tenant ID from request | Tenant A can manage Tenant B's endpoints | Tenant scope from principal and repository query |
| Unbounded retries | Overloaded queues and workers | Retry budgets, bounded queues, and pause policies |

## 17. Provider allowlist and callback endpoint review checklist

- [ ] Provider registry defines owner, route, event allowlist, and dedicated verifier.
- [ ] Provider CIDRs come from official sources with versioning, reviews, and update schedules.
- [ ] IP allowlist acts only as a network filter; signatures or mTLS still verify the provider.
- [ ] Raw bodies are verified per protocol; secrets/keys are never logged.
- [ ] Timestamps, event IDs, replay protection, and idempotency are enforced.
- [ ] Providers/accounts/events map to tenants/objects via trusted data.
- [ ] Callback endpoints have explicit tenant owners, lifecycles, and admin permissions.
- [ ] URLs enforce scheme/port allowlists, canonical parsing, and clear hostname policies.
- [ ] Endpoint ownership is verified before transitioning to ACTIVE.
- [ ] DNS A/AAAA, IP literals, private/link-local/metadata ranges, and IPv6 are checked.
- [ ] DNS rebinding/TOCTOU is mitigated at connection time; TLS hostname verification stays enabled.
- [ ] Redirects are disabled by default or revalidated on every hop.
- [ ] Proxies/egress firewalls block internal networks with no bypass paths.
- [ ] Internal credentials or secrets are never forwarded to callback destinations.
- [ ] Callback signing secrets are unique per endpoint/tenant with rotation/revocation.
- [ ] Inbound/outbound body size, timeouts, concurrency, quotas, and retries are bounded.
- [ ] Tenant isolation is tested across create/read/update/replay/revoke operations.
- [ ] Audits/logs contain no secrets, signed queries, or sensitive payloads.
- [ ] Realistic tests cover IP/signatures, replays, DNS rebinding, redirects, proxies, and network canaries.
- [ ] Alerts exist for CIDR/key drift, invalid signatures, blocked destinations, and delivery backlogs.

Provider and callback endpoint allowlisting works best when bound to specific identities, tenants, and business workflows. For inbound webhooks, CIDRs filter sources while signatures, timestamps, event IDs, and authorization verify whether an event may be processed. For outbound callbacks, URLs require ownership verification, DNS/IP validation immediately prior to connection, redirect and egress restrictions, and signed payloads so receivers can verify origin. Combining these layers enables flexible partner webhook communication without turning public endpoints or callback dispatchers into unauthorized pathways into internal systems.
