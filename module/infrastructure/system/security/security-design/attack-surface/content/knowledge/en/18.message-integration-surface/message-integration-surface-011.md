# Third-party API

A third-party API is a programming interface provided or operated by an external organization that an application uses to exchange data or request functionality. Examples include payment gateways, identity services, email/SMS platforms, maps, shipping, data analytics, storage, fraud detection, and business partner APIs. Integrations may involve internal applications actively calling a provider's API, or providers invoking webhooks/callback APIs exposed by the organization.

Within the message and integration attack surface, every integration introduces an additional trust boundary. An application may transmit internal data externally, ingest third-party-controlled data, issue credentials to providers, or let external systems trigger actions inside its environment. Even APIs protected by TLS and valid tokens can return malformed data, suffer compromises, change behavior, or experience outages. Consequently, controls must span outbound requests, inbound responses, inbound webhooks, and the partner lifecycle.

Secure third-party API management requires inventorying providers and endpoints, defining purposes and exchanged data, constraining identities and permissions, controlling network egress, verifying responses and webhooks, bounding error handling, protecting logs/secrets, tracking API contract changes, and preparing revocation workflows for incidents.

## 1. Common integration models

Third-party APIs can integrate into systems in several ways:

| Model | Primary flow | Risks to control |
|---|---|---|
| Outbound request | Application calls the provider's API | Credential/data exposure, SSRF, malicious responses |
| Inbound webhook | Provider invokes the organization's endpoint | Forged requests, replays, malicious payloads |
| Bidirectional integration | Both parties invoke each other's APIs | Unclear bidirectional privileges and handling duties |
| API gateway/aggregator | An intermediary service calls multiple providers | Concentrated credentials and data; large blast radius |
| SDK/client library | Application embeds provider-published libraries | Supply-chain risk, dependencies, and telemetry |
| Embedded/managed integration | SaaS platform connects directly to internal systems | Delegated rights, long-lived tokens, and data sharing |
| Batch/file API | Files exchanged via APIs or storage endpoints | Malicious files, excessive data, and async processing |

A single integration often combines multiple models. For instance, an application sends a request to initiate a transaction, and the provider later emits a webhook reporting the outcome. Model the entire lifecycle rather than auditing only the initial outbound call.

## 2. Integration inventory and ownership

Every integration needs a record establishing accountability, which endpoints are used, and what data leaves or enters the organization.

| Field | Information to record |
|---|---|
| Integration ID | Unique identifier |
| Provider | Vendor and service name |
| Business owner | Accountable business team |
| Technical owner | Engineering team operating the integration |
| Purpose | Business purpose and utilized capabilities |
| API base URL | Hostname, environment, and API version |
| Direction | Outbound, inbound webhook, or bidirectional |
| Identity | OAuth client, API key, mTLS certificate, or workload identity |
| Scopes/permissions | Granted scopes and accessible resources |
| Data exchanged | Requests, responses, webhooks, and data classification |
| Network path | Egress proxies, firewalls, DNS, and ingress gateways |
| Dependencies | SDKs, gateways, queues, secret managers, and downstream |
| Contract | SLAs, rate limits, retention, and support terms |
| Lifecycle | Start date, review schedule, expiry, and offboarding process |
| Evidence | Approvals, tests, security reviews, and audit references |

The inventory must capture integrations added directly by developers via SDKs, automation, low-code tools, or SaaS connectors. Relying solely on procurement lists risks missing directly provisioned API keys, test endpoints, or legacy webhooks.

## 3. Threat model and trust boundaries

Identify actors and assets prior to designing an integration:

- Internal applications or workloads invoking the API.
- The provider and its operational systems.
- Staff or administrators authorized to configure the integration.
- CI/CD pipelines and secret managers holding credentials.
- Intermediary API gateways, proxies, or adapters.
- End users capable of triggering requests or supplying data.
- Attackers controlling endpoints, DNS, SDKs, credentials, or partner accounts.

Scenarios to evaluate:

- API keys or OAuth client secrets exposed in source code, logs, or pipelines.
- Overly broad credentials permitting access to data beyond intended purpose.
- Provider responses returning malformed data or malicious content.
- DNS, redirects, or input URLs causing the app to send requests to internal networks.
- Forged or replayed webhooks altering transaction states.
- Provider compromises distributing malicious payloads or directives.
- API version shifts causing clients to misprocess data or bypass checks.
- Retry storms overloading internal systems or the provider.
- Retired integrations leaving active credentials and permissions behind.
- Personal data sent beyond approved purposes or retention limits.

For each scenario, document source, destination, identity, data, privileges, impact, detection capability, and mitigations. Never assume a third party is trustworthy merely because it cleared procurement or holds security certifications.

## 4. Verifying the provider and service scope

Before integrating, confirm the exact legal entity, product, environment, and official endpoints. Providers frequently operate distinct API hosts across production, sandboxes, regions, and products.

Clarify:

- Legal entity name and operating unit.
- Official API hostnames and documentation.
- Sandbox/test vs. production environments.
- Data storage and processing regions.
- Subprocessors or dependent services.
- Incident notification and security-change processes.
- SLAs, rate limits, support channels, and maintenance windows.
- Data retention, export, and deletion policies.
- Credential authentication, rotation, and revocation mechanisms.
- Service deprecation and vendor transition procedures.

Never adopt endpoints from emails, tickets, or unverified docs if they can receive production credentials or data. Maintain hostname and certificate allowlists from official sources, reviewing whenever providers make changes.

## 5. Authentication and credential selection

Authentication mechanisms must fit the integration pattern and provider capabilities:

- **OAuth 2.0 client credentials:** suitable for service-to-service calls where the client represents an application rather than a user.
- **OAuth authorization code:** suitable when the app needs delegated rights on behalf of a user; use PKCE for public clients per supported models.
- **API keys:** typically identify an app or project; enforce scopes, rotation, and permission limits.
- **mTLS:** authenticates clients via certificates at the connection layer.
- **HMAC request signing:** verifies request integrity and origin using a shared secret.
- **Workload identity/federation:** exchanges workload identities for short-lived credentials where supported by the provider.

Do not pick a mechanism solely for convenience. Assess whom the credential represents, which resources it accesses, its lifespan, revocation mechanics, and whether it can be constrained by environment or network.

Separate production credentials from sandbox, developer, and CI credentials. Never use personal employee API keys for long-lived integrations. Every application or environment should hold its own client identity to ease revocation and investigation.

## 6. OAuth scopes, audiences, and token lifecycles

For OAuth, constrain permissions using appropriate scopes and audiences. Scopes define granted permissions; audiences identify the intended resource server or API. Tokens issued for one API must not be accepted by another API merely because they share an issuer.

Verify:

- Trusted authorization server/issuer.
- Client ID and client authentication method.
- Scopes limited strictly to required integration permissions.
- Audience matching the target API.
- Appropriately short access token lifetimes.
- Refresh tokens protected and issued only when needed.
- Token caches never shared improperly across users, tenants, or environments.
- Revocation, secret rotation, and compromised-client workflows.
- Claims and signatures verified against official metadata.

Never decode a JWT and trust its claims without verifying signature, issuer, audience, expiry, and required conditions. Never pass access tokens in URL query strings, as URLs appear in logs, browser histories, and referrers.

## 7. Storing and rotating API keys and secrets

API keys, client secrets, private keys, and HMAC secrets grant access to external systems. Protect them as sensitive data.

Controls:

- Store in secret managers or controlled credential vaults.
- Allow only required workloads to read secrets.
- Never hardcode in source code, Dockerfiles, images, public configs, or notebooks.
- Never commit to Git, even in private repositories.
- Never print credentials in logs, exceptions, or telemetry.
- Avoid passing secrets via command-line arguments visible in process listings.
- Provision unique credentials per integration and environment.
- Rotate periodically or per policy; support short overlap periods during key switches.
- Revoke immediately on suspected leaks or integration termination.
- Audit backups, caches, and CI artifacts for lingering old secrets.

Rotations require operational discipline: mint new credentials, update secret stores, confirm successful requests, revoke old credentials, and check logs. Never leave two keys active indefinitely without justification.

## 8. TLS, certificates, and endpoint validation

Outbound APIs must use HTTPS/TLS with certificate chain and hostname verification enabled. Never ignore certificate errors, enable insecure modes, or trust arbitrary certificates in production.

Requirements:

- Use official hostnames and validate certificates.
- Maintain trust stores and CA rotation workflows.
- Monitor certificate expirations and endpoint changes.
- Use mTLS if required by the provider or threat model.
- Protect client certificate private keys.
- Inspect redirects and never forward credentials to other hosts.
- Constrain TLS versions/ciphers per supported baselines.
- Verify TLS across every hop when proxies or gateways are involved.
- Never assume TLS termination at a proxy means downstream internal traffic is protected.

TLS protects transport to a verified endpoint. It does not validate business correctness of responses, ensure proper provider data handling, or replace authorization.

## 9. Network egress and outbound destination control

Applications calling third-party APIs need egress to the Internet or partner networks. Allowing every workload to connect everywhere lets SSRF bugs or compromised credentials open broad outbound paths.

Designs should:

- Grant egress only to workloads requiring the integration.
- Use centralized egress proxies or gateways where suitable.
- Allowlist provider hostnames/domains and required ports.
- Monitor DNS resolution and IP address changes.
- Block access to loopback, link-local, private networks, and cloud metadata endpoints.
- Prevent services holding sensitive data from calling arbitrary user-supplied URLs.
- Log destinations, identities, and integration IDs.
- Audit IPv4/IPv6, proxy bypasses, and direct egress paths.
- Separate production egress from development and sandbox egress.

Static IP allowlists can break for providers behind CDNs or dynamic IPs. In those cases, pair proxy/FQDN-aware controls with TLS hostname verification and update endpoints from official feeds. Never allowlist entire cloud provider IP ranges just to avoid maintaining allowlists.

## 10. SSRF, redirects, and URL manipulation

If an application accepts URLs from users or messages to call third-party APIs, attackers can abuse those requests to reach internal services or metadata endpoints.

Controls:

- Prefer selecting providers/endpoints from trusted configs rather than accepting arbitrary base URLs.
- Parse URLs with standard libraries; never validate via substring checks.
- Allowlist required schemes, hostnames, ports, and paths.
- Block loopback, link-local, private IPs, and metadata endpoints unless a valid use case exists.
- Inspect DNS resolution and resolved IPs prior to connecting.
- Mitigate DNS rebinding and mid-connection IP shifts within HTTP client/proxy capabilities.
- Disable redirects or limit redirects, re-validating hosts at every step.
- Never forward `Authorization` headers or client credentials across hosts.
- Enforce timeouts, response size limits, and redirect caps.
- Enforce network-layer egress controls for defense in depth.

Do not assume an initially valid hostname stays safe if the client follows redirects automatically. Validate final destinations and prevent credential forwarding.

## 11. Request construction and data minimization

Transmit only fields necessary for the approved capability. Each request requires an explicit schema, purpose, and data classification.

Review:

- Are unnecessary PII, payment details, credentials, or internal data sent?
- Can reference/tokenized IDs replace full records?
- Do query parameters carry secrets or personal data?
- Do headers carry unneeded internal details, hostnames, or user identities?
- Do request bodies carry debug fields or extraneous metadata?
- Are request sizes and record counts capped?
- Are consent, purpose, and tenant checked prior to sending?
- Is application-layer encryption or tokenization applied when needed?

Data minimization limits impact if the provider, logs, or API credentials are compromised. Never ship whole internal objects simply because the API accepts them. Map permitted fields through an adapter and review schemas whenever providers add new fields.

## 12. Response validation and handling returned data

Responses from third-party APIs are untrusted input. Providers can be compromised, emit malformed errors, change schemas, or echo data controlled by another party.

Requirements:

- Verify HTTP status and `Content-Type`.
- Cap response size, nesting depth, and element counts.
- Parse using maintained libraries.
- Validate schemas, data types, ranges, and business invariants.
- Handle missing fields, unknown fields, and differing API versions.
- Never trust IDs, tenants, roles, or statuses merely because the provider returned them.
- Never pass responses directly into SQL, shells, templates, file paths, or URLs.
- Verify signatures or checksums if provided by the protocol.
- Never expose raw provider error bodies to end users.
- Retain provider request IDs for troubleshooting without logging sensitive payloads.

An HTTP 200 confirms only protocol-level handling. It does not prove data accuracy, transaction completion, or valid business state. Verify business status and reconcile actions involving financial or critical data impacts.

## 13. Inbound webhooks and signature verification

Webhooks are requests pushed by providers to organizational endpoints when events occur. Webhook endpoints must authenticate request origin before executing side effects.

Controls:

- Enforce HTTPS and dedicated endpoints per integration where appropriate.
- Verify HMAC or asymmetric signatures per provider documentation.
- Compute signatures over exact raw request bodies and specified canonicalization.
- Compare MACs using constant-time functions.
- Validate timestamps and enforce acceptance windows to curb replays.
- Deduplicate via event IDs.
- Cross-check account/merchant/tenant references against registered records.
- Never trust source IP alone unless the provider commits to and maintains fixed IP ranges.
- Respond quickly post-verification and offload heavy work to secure queues.
- Execute zero business actions before signature verification completes.

When providers use shared secrets, manage key versions and rotation. When using public keys or certificates, check issuers, key IDs, and key-rollover processes. Across multiple providers, never share one secret across all webhooks.

## 14. Replay protection and handling duplicate webhooks

Webhooks can be redelivered due to timeouts, provider retries, or malicious replays. Webhook consumers must be designed idempotently.

Requirements:

- Validate timestamps or nonces per protocol.
- Track unique event IDs and processed state.
- Enforce unique constraints on appropriate event keys.
- Never rely solely on webhook arrival order.
- Verify transaction statuses via official APIs for critical events.
- Record duplicates without re-executing side effects.
- Retain deduplication records long enough to span retry windows.
- Handle late-arriving and stale-status events.
- Reconcile transactions periodically with the provider if required by business logic.

Never assume a provider sends events only once or in strict order. For instance, payment webhooks may arrive duplicated or an update may trail a completion event. Use state machines and versions/sequences whenever feasible.

## 15. Rate limits, timeouts, and retries

Third-party APIs impose quotas, rate limits, and concurrency caps. Clients must respect these bounds to prevent overload or cascading outages.

Principles:

- Configure connect timeouts, read timeouts, and overall deadlines.
- Honor HTTP `429` and `Retry-After` headers when present.
- Use exponential backoff with jitter for transient errors.
- Cap retry attempts and total duration.
- Retry only operations safe to retry.
- Pass idempotency keys on mutating/creation calls when supported by the provider.
- Never retry validation, authentication, or authorization errors as transient failures.
- Use circuit breakers and bulkheads to isolate failing providers.
- Cap concurrency and queue depth.
- Track quotas per client, tenant, and provider.

Retrying a `POST` without idempotency can create duplicate transactions if the provider processed the request before the response dropped. For critical operations, rely on idempotency keys, status queries, or reconciliation rather than blind retries.

## 16. Pagination, batches, and response sizes

List or export APIs can return massive datasets. Consumers must bound page counts, page sizes, durations, and total bytes.

Requirements:

- Use provider-bounded page sizes.
- Validate cursors/next links prior to subsequent calls.
- Cap total pages and overall deadlines.
- Confirm next URLs belong to permitted hostnames.
- Avoid buffering entire datasets in memory.
- Persist checkpoints to resume safely after job interruptions.
- Deduplicate records across pages or batches.
- Cap file sizes and record counts.
- Check compression ratios to guard against decompression bombs.
- Never save exports to public or unprotected storage.

If providers return `next` links in responses, never follow arbitrary URLs blindly. Parse and verify host/path, or combine cursor tokens exclusively with configured base URLs.

## 17. API versioning and contract management

Third-party APIs may alter endpoints, schemas, authentication, field semantics, or deprecate versions. Minor provider shifts can cause client misinterpretation or inadvertent data expansion.

Manage:

- API versions and sunset dates.
- OpenAPI/schemas or contract references.
- Changelogs and change-notification channels.
- Compatibility testing in sandboxes.
- Rules for handling new or unknown fields.
- Version pinning in SDKs/client libraries.
- Rollback or fallback strategies.
- Owners monitoring provider announcements.
- Update deadlines ahead of version retirement.

Never auto-accept schema changes without review. New fields may introduce sensitive data, alter states, or shift semantics of existing fields. Contract tests should catch breaking changes prior to deployment.

## 18. SDK and supply-chain risks

SDKs speed up integration yet introduce dependencies and third-party code running with application privileges. SDKs may harbor vulnerabilities, unintended telemetry, transitive dependencies, or automatic data collection.

Before adopting an SDK:

- Verify the official publisher and repository.
- Review maintainers, release cadence, and security advisories.
- Pin versions and maintain lockfiles.
- Scan direct and transitive dependencies.
- Review permissions, network destinations, and telemetry.
- Avoid dynamic downloads of executables or plugins outside controlled pipelines.
- Inspect how the SDK stores tokens, retries, and logs requests.
- Track license and dependency changes.
- Retain the ability to swap the SDK for a plain HTTP client or adapter if necessary.

Never assume an "official" SDK is automatically safe. Verify exact package names, namespaces, and registries to prevent dependency confusion or typosquatting.

## 19. API gateways, adapters, and isolating integrations

A dedicated adapter or integration service isolates third-party logic from the core domain application. The adapter handles provider authentication, schema mapping, error normalization, data minimization, and retries.

Designs should:

- Expose stable internal interfaces rather than coupling domain models to provider schemas.
- Store credentials in secret managers accessible solely to the adapter.
- Restrict adapter network egress exclusively to required providers.
- Enforce timeouts, rate limits, circuit breakers, and request size caps.
- Normalize error codes and capture provider request IDs.
- Never forward raw provider responses to end clients.
- Separate queues and workers per provider when isolation is warranted.
- Log integration IDs and business correlation IDs.
- Provide feature flags to disable integrations during provider incidents.
- Prevent adapters from acting as open proxies to arbitrary URLs.

API gateways enforce authentication, quotas, and logging, yet they do not replace business validation or target-service authorization. Understand where each control runs to avoid gaps between gateway and adapter.

## 20. Logging, privacy, and observability

Integration logs help troubleshoot errors and monitor providers, yet requests/responses routinely contain sensitive data.

Log:

- Integration ID and provider.
- Normalized endpoint paths excluding secret query strings.
- HTTP methods and status codes.
- Latency, retry counts, and timeouts.
- Provider request/correlation IDs.
- Verified principal or workload identity.
- Webhook authentication and signature verification outcomes.
- API version and schema version.
- Data classification or business operation type.
- Error categories and outcomes.

Never log by default:

- `Authorization` headers, API keys, or access/refresh tokens.
- Cookies, private keys, or HMAC secrets.
- Payment details or full PII.
- Reusable webhook signatures.
- Full request/response bodies.
- URL query parameters containing tokens or personal data.

Redact prior to logging rather than masking only in dashboard UIs. Define retention, log access controls, storage regions, and data-deletion handling. Avoid high-cardinality metric labels like user IDs, tokens, or full URLs.

## 21. Availability, fallbacks, and business continuity

Third-party APIs can slow down, fail, hit quota limits, or shut down. Integrations must define behavior during provider outages.

Clarify:

- Which capabilities can continue functioning when the provider fails?
- Can requests be queued for deferred processing?
- Which data may be cached and for how long?
- Do fallbacks reduce accuracy or elevate risk?
- When must the system fail closed rather than relying on stale data?
- Are backup providers or manual fallback procedures available?
- How are in-flight requests with unknown outcomes reconciled?
- Who decides to toggle integrations and notify users?

Never use stale responses for sensitive decisions like access control, payment status, or identity verification unless explicitly permitted by business policy. Review fallbacks as dedicated security logic branches.

## 22. Integration security testing

Testing should span outbound client requests, provider responses, webhooks, and credential lifecycle management.

Test categories:

1. **Endpoint allowlists:** clients reach only approved hostnames and paths.
2. **TLS:** verify certificates, hostnames, and redirects.
3. **Authentication:** invalid, expired, wrong-audience, or revoked credentials are rejected.
4. **Authorization:** provider scopes/permissions match minimum integration needs.
5. **Secret handling:** credentials absent from source, images, logs, and artifacts.
6. **SSRF:** URLs/redirects/DNS cannot reach metadata or unauthorized internal networks.
7. **Request minimization:** only required fields are transmitted.
8. **Response validation:** status, `Content-Type`, schema, size, and business invariants are checked.
9. **Webhook signatures:** tampered payloads or invalid signatures are rejected.
10. **Replay/duplicates:** repeated events or stale timestamps trigger zero duplicate side effects.
11. **Retry/idempotency:** timeouts after provider processing create no duplicate transactions.
12. **Rate limits:** `429`, `Retry-After`, and quotas are handled properly.
13. **Pagination:** out-of-allowlist next links are rejected.
14. **Version compatibility:** schema/API shifts are caught prior to release.
15. **Failure modes:** timeouts, `5xx`, DNS failures, and provider outages do not crash internal systems.
16. **Logging:** tokens and sensitive payloads are redacted.
17. **Offboarding:** old credentials and webhooks are revoked when integrations end.

Use sandboxes or mock servers with synthetic data. Never scrape large datasets, submit real transactions, or load-test provider production endpoints without explicit scope and approval.

## 23. Vendor lifecycles and offboarding

Integrations require ongoing governance throughout their lifecycle, not solely at onboarding.

Review triggers:

- Changes in purpose or transmitted data categories.
- Added scopes, endpoints, webhooks, or SDKs.
- Region migrations or subprocessor changes.
- Authentication, certificate, or API version updates.
- Provider incident notices or security advisories.
- SLA or quota changes.
- Unused integrations.
- Contract expirations or vendor replacements.

Offboarding steps:

1. Stop requests and webhooks per plan.
2. Revoke OAuth clients, API keys, certificates, and webhook secrets.
3. Delete or disable subscriptions, callbacks, and allowlists.
4. Remove obsolete egress/ingress rules.
5. Purge token caches and credentials from secret stores, CI, and runtimes.
6. Confirm data export or deletion per contractual terms.
7. Remove unused SDKs/configs.
8. Retain audit evidence and update the inventory.
9. Verify no lingering retry queues or scheduled jobs call the provider.
10. Monitor traffic post-shutdown to catch stray clients.

Do not stop at removing the API key from application config. Webhooks, IP allowlists, OAuth grants, provider-side service accounts, and data copies may remain active.

## 24. Incident response for provider or integration compromise

When a compromised provider, leaked credential, or anomalous data exchange is detected, contain flows and bound impact.

Reference workflow:

1. Identify integration ID, provider, endpoints, credentials, and involved workloads.
2. Preserve request/response metadata logs, webhook events, audits, and provider notices.
3. Pause or throttle the integration if continued exchange poses harm.
4. Revoke or rotate credentials, certificates, and webhook secrets.
5. Block affected endpoints or scopes per policy.
6. Determine what data was sent, received, accessed, or stored at the provider.
7. Inspect for spoofed webhooks, replays, anomalous responses, and side effects.
8. Reconcile transactions or business states against trusted internal data sources.
9. Recover using verified credentials and endpoints.
10. Fulfill notification obligations per contracts and regulations.
11. Update threat models, vendor reviews, and monitoring.
12. Confirm stale traffic and old permissions are fully revoked.

Never assume a provider will detect and report every incident. Maintain independent telemetry tracking shifts in volume, destinations, response patterns, and credential usage.

## 25. Third-party API management metrics

Track:

- **Percentage of integrations with owners and inventory entries:** measures governance coverage.
- **Percentage of integrations with security reviews:** weighted by sensitivity and granted privileges.
- **Percentage of dedicated, short-lived credentials:** curbs shared secrets.
- **Count of scopes/API keys exceeding purpose:** tracks least privilege.
- **Percentage of outbound endpoints on allowlists:** measures egress control.
- **Percentage of webhooks enforcing signatures and anti-replay:** measures inbound protection.
- **Percentage of requests/responses with schema validation:** reduces malformed data exposure.
- **Counts of timed-out, `429`, and `5xx` requests:** tracks provider stability.
- **Percentage of operations supporting idempotency/reconciliation:** curbs duplicate side effects.
- **Percentage of redacted logs:** limits credential and PII leaks.
- **Count of integrations on sunsetting APIs/SDKs:** supports lifecycle hygiene.
- **Time to revoke credentials on incidents/offboarding:** measures responsiveness.

Do not evaluate integrations solely by provider uptime or HTTP error counts. Combine business correctness, permissions, data protection, resilience, and lifecycle governance.

## 26. Common mistakes

- **Trusting providers based on contracts alone:** overlooks responses, credentials, and operational shifts.
- **Using personal API keys:** impedes lifecycle tracking and revocation when staff depart.
- **Granting broad scopes:** leaked credentials access more data than intended.
- **Sharing credentials across sandbox and production:** enlarges blast radius.
- **Skipping TLS validation:** allows connections to spoofed endpoints.
- **Accepting arbitrary URLs:** opens SSRF or forwards credentials across redirects.
- **Trusting HTTP 200 blindly:** skips schema and business state verification.
- **Trusting webhooks solely by source IP:** misses signatures and replays.
- **Retrying every request:** creates duplicate transactions or side effects.
- **Ignoring rate limits:** leads providers to throttle or suspend clients.
- **Logging full payloads:** leaks tokens and sensitive data via logs.
- **Using unpinned SDKs:** widens supply-chain risk.
- **Leaving pagination links unchecked:** calls unexpected external hosts.
- **Skipping offboarding:** leaves legacy credentials and webhooks active.
- **Skipping post-incident reconciliation:** internal state diverges from provider state.

## 27. Practical checklist

When designing or reviewing a third-party API integration, verify:

- [ ] Does every integration have a provider, owner, purpose, environment, and inventory record?
- [ ] Are production/sandbox endpoints verified from official sources?
- [ ] Are outbound requests, inbound webhooks, and bidirectional flows modeled?
- [ ] Are credentials unique per app/environment and scoped to least privilege?
- [ ] Are OAuth scopes, audiences, issuers, expirations, and refresh tokens verified?
- [ ] Are API keys, client secrets, and private keys stored in secret managers with rotation?
- [ ] Are TLS certificates and hostnames verified across every hop?
- [ ] Is egress restricted to needed hostnames/ports with DNS/IPv6 controlled?
- [ ] Are URLs, redirects, and pagination links checked against SSRF?
- [ ] Do requests transmit minimal data matching approved purposes?
- [ ] Are responses checked for status, `Content-Type`, schema, size, and business invariants?
- [ ] Do webhooks verify signatures, timestamps, event IDs, and tenant/account context?
- [ ] Are duplicate events and retries handled idempotently?
- [ ] Are timeouts, backoff, `Retry-After`, circuit breakers, and concurrency limits configured?
- [ ] Do SDKs/dependencies come from official sources with pinned versions and vulnerability reviews?
- [ ] Do logs/traces redact tokens, PII, payment details, and sensitive payloads?
- [ ] Do owners track API versions, changelogs, sunsets, and contract tests?
- [ ] Do fallbacks and reconciliation exist for provider outages or indeterminate responses?
- [ ] Is there an offboarding workflow to revoke keys, webhooks, grants, and network rules?
- [ ] Is there an incident playbook to pause integrations, rotate credentials, and assess data impact?

Third-party APIs extend application capabilities while expanding trust boundaries, data egress paths, and external identities holding access. When integrations are inventoried, endpoints verified, credentials and scopes restricted, egress/SSRF controlled, responses and webhooks authenticated, retries made idempotent, data minimized, and vendor lifecycles governed, organizations mitigate data exposure, event spoofing, and uncontrolled reliance on external systems.
