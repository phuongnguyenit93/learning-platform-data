# Deprecated APIs Retaining Credentials or Data

## 1. Why is a deprecated API still a security risk?

An API marked as deprecated typically continues operating for a transition period so clients can migrate. However, if the old endpoint remains reachable, old credentials remain valid, or old data continues to be returned, the system's attack surface still persists.

An API may have vanished from public documentation yet still be used by legacy mobile apps, batch jobs, partners, operational scripts, or a little-known internal service. An older API version may also share databases, object storage, caches, or credentials with the newer version. Consequently, deleting a route from source code or adding a deprecated label does not prove the API has been safely removed.

Common scenarios include:

- Old endpoints remain exposed via a gateway, ingress, or alternate hostname.
- Old API keys, OAuth client secrets, refresh tokens, or certificates have not been revoked.
- Previously issued tokens still carry audiences and scopes for the old API.
- Old service accounts still hold permissions to read data or call internal services.
- Sensitive data still persists in databases, caches, search indices, object storage, queues, logs, or backups.
- Ownerless clients continue calling the API using shared credentials.
- The new API is better protected, while the old API bypasses newer authorization, validation, or auditing.
- The old endpoint is exploited as a backdoor to access data that the new API restricts.

Within the scope of **SECURITY_API_SECURITY**, inventory and discovery do not stop at listing endpoints. Teams must track the credentials, principals, data stores, consumers, and network paths associated with each API. Retiring an API must close access paths and handle data per policy while proving no legitimate consumers still depend on the old version.

After this lesson, learners will be able to:

1. Distinguish between deprecated, sunset, and shutdown.
2. Locate active legacy APIs from multiple inventory and runtime sources.
3. Link APIs to owners, consumers, credentials, scopes, and data.
4. Plan the revocation of API keys, OAuth clients, tokens, certificates, and service accounts.
5. Detect leftover data in caches, queues, logs, backups, and replicas.
6. Execute controlled deprecation, migration, shutdown, and verification.
7. Handle cases where old APIs or old credentials are still used after the sunset date.

## 2. Distinguishing deprecated, sunset, and shutdown

These three states carry different meanings and must be managed separately.

| State | Meaning | Behavior |
|---|---|---|
| Active | API is currently supported | Continues serving per current contract |
| Deprecated | API is announced for end-of-support | May continue operating during transition; requires warnings and monitoring |
| Sunset scheduled | End-of-service date has been announced | Consumers must migrate before the deadline |
| Disabled/Shutdown | API no longer accepts business requests | Requests are rejected or the route no longer exists |
| Retired | Credentials, permissions, routes, and dependencies have been processed per procedure | No valid access paths remain outside approved exceptions |

Deprecated does not mean disabled. If an API is only marked in OpenAPI or documentation while the server still processes requests normally, the API remains part of the attack surface.

Shutdown does not necessarily complete retirement either. A route may be turned off while an API key still works on another endpoint; data may still sit in exports or backups; an old certificate may still be trusted by another service.

A complete process must manage separately:

- API lifecycle: whether routes and implementations are still running.
- Credential lifecycle: whether keys, tokens, clients, certificates, and service accounts remain valid.
- Authorization lifecycle: whether principals still hold scopes, roles, or data bindings.
- Data lifecycle: where data still resides, who may read it, and when it is deleted.
- Consumer lifecycle: whether clients, jobs, SDKs, and integrations have migrated.

## 3. Why do API inventories often miss older versions?

Inventories can be incomplete because endpoints exist across multiple layers and repositories.

For example, a system might have:

- `/v1/orders` inside the application.
- `/legacy/orders` routed by the gateway to an older service.
- `api-old.example.com` pointing to a separate ingress.
- An old mobile app calling the old hostname directly.
- A scheduled job calling a private endpoint.
- A partner calling the API over a VPN or allowlisted IP.
- An older deployment still running in a secondary region or disaster recovery cluster.

API documentation typically reflects intended design, whereas runtime traffic reflects what is actually being called. Source code shows routes that may exist, while gateways, DNS, service meshes, and network configs show whether routes are actually exposed.

Do not conclude an API is unused merely because it is absent from OpenAPI, the main repository, or a single gateway traffic dashboard. Cross-check multiple sources and determine each source's visibility scope.

## 4. Discovering legacy APIs from multiple sources

A reliable inventory process combines static data and runtime data.

| Source | What it can detect | Limitations |
|---|---|---|
| API gateway/ingress | Routes, hostnames, versions, policies, and traffic | May miss endpoints bypassing the gateway |
| DNS and certificate inventory | Hostnames, aliases, active certificates | Does not prove a hostname has an active API |
| Source repositories | Controllers, routes, versions, and middleware | Code may not be deployed or may be deployed elsewhere |
| OpenAPI/GraphQL schemas | Published contracts, operations, and versions | Documentation may be stale or incomplete |
| Service mesh | Service-to-service calls and workload identities | May not see traffic outside the mesh |
| Load balancers/firewalls | Connections, listeners, ports, and sources | Lacks full API semantics |
| Application access logs | Endpoints, statuses, caller metadata | May be incomplete, sampled, or short-retention |
| APM/distributed tracing | Dependencies and call flows | Not every request is traced |
| CI/CD and deployment inventory | Versions, images, clusters, regions | Manual deployments outside pipelines may persist |
| Client SDK/mobile inventory | Released consumers and versions | Hard to measure installed apps that are inactive |
| Partner/contract register | External integrations and owners | May miss out-of-process integrations |
| Job schedulers/event brokers | Batches, consumers, and background workloads | Consumers may not generate standard HTTP access logs |

### 4.1. Reconciling source routes with runtime routes

Finding routes in source code is a starting point, not a conclusion. Compare:

- Routes defined in the application.
- Routes configured at the gateway/ingress.
- Hostnames and listeners capable of routing traffic to the application.
- Artifact versions running in each environment.
- Observed traffic by endpoint, method, and caller.
- Firewall or private network rules permitting connections.

If a route exists in source code without a deployment, mark it code-only or dormant. If a route is absent from newer source code yet the gateway still routes to an old service, that is an exposure requiring action.

### 4.2. Using sufficiently long traffic history

Having zero requests for a few days does not prove an API has no remaining consumers. An API might only be called at month-end, quarter-end, during reconciliation, or in disaster recovery scenarios.

The observation window should span an appropriate business cycle. For periodic jobs, know the run schedule; for rarely active consumers, verify owners and configurations instead of relying solely on traffic.

### 4.3. Finding legacy hostnames and aliases

APIs can be called via multiple hostnames, CNAMEs, or private DNS zones. When retiring, look for:

- Public and private hostnames.
- Old aliases and vanity domains.
- Listeners in other regions or clusters.
- Routes over VPN, peering, or private links.
- Certificates still bound to old hostnames.
- Redirects or proxy routes leading to old endpoints.

Deleting a DNS record is not a credential revocation mechanism. DNS caches, static IP client configs, or alternate private paths can still reach the service.

## 5. Building an actionable inventory record

An API record with only a name and URL is insufficient for managing retirement. Store fields supporting owner, risk, and dependency mapping.

| Field | Purpose |
|---|---|
| API ID | Stable identifier for the API |
| Service/owner | Technical and business teams accountable |
| Environment/region | Where the API is running |
| Hostname/route/method | Exact access path |
| API version | Version or contract |
| Lifecycle status | Active, deprecated, sunset, disabled, retired |
| Data classification | Types of data processed |
| Authentication | API key, OAuth, mTLS, session, or other mechanism |
| Principal/client | Verified consumer or workload |
| Credential reference | Reference to key/certificate/secret record; never store plaintext |
| Scopes/permissions | Granted permissions |
| Tenant/data scope | Data boundary |
| Consumer/owner contact | Who depends on it and who must be notified |
| Last seen | Most recent usage timestamp and measurement source |
| Sunset date | Announced deadline |
| Dependencies | Databases, queues, storage, and downstream services |
| Evidence | Links to tickets, dashboards, contracts, or approvals |
| Retirement state | Completed steps and verification evidence |

Do not store API secrets, private keys, or raw tokens in the inventory. Store only safe references or identifiers so operations teams know which credentials to review.

### 5.1. Assigning owners to both APIs and consumers

An API may be operated by team A while consumed by many other teams. Both the API owner and each consumer owner are required. With only a generic owner, it becomes hard to determine who must migrate or who holds authority to approve exceptions.

Consumers may include:

- Frontend or mobile applications.
- Internal services or microservices.
- Scheduled jobs, batches, or workers.
- External partners.
- Data pipelines or analytics jobs.
- Support tools or admin consoles.
- Test automation and operational scripts.

If a consumer has no owner, explicitly mark it unknown and treat it as a risk to investigate. Do not automatically assume unfamiliar traffic is an attacker or low-volume traffic is harmless.

## 6. Classifying risk levels of deprecated APIs

Not all legacy APIs carry the same risk. Prioritize by reachability, data sensitivity, and permissions the remaining credentials still hold.

Factors to evaluate:

- Does the API have public Internet exposure or is it internal-only?
- Is there authentication or anonymous access?
- Are credentials still active and used by multiple consumers?
- Does the API hold personal, financial, trade secret, or sensitive data?
- Does the API have write, delete, export, or administrative permissions?
- Does authorization enforce object/tenant checks or rely solely on broad roles?
- Are audit logs complete?
- Do consumers have an owner and a migration plan?
- Does the API share credentials with a newer version?
- Are there unmanaged old deployments or regions?

Example priority matrix:

| Level | Characteristics | Action |
|---|---|---|
| Critical | Public, unauthenticated, or shared high-privilege credentials; accesses sensitive data | Isolate/revoke urgently per incident process |
| High | Active credentials, broad permissions, or critical data | Set near-term sunset, reduce privileges, and monitor closely |
| Medium | Identified consumers, bounded permissions, lower-sensitivity data | Plan migration and retirement with a deadline |
| Low | No runtime route, no active credentials, and verified evidence | Complete verification and close the inventory record |

Risk ratings must be evidence-based. Do not mark low solely because a dashboard shows zero traffic if the dashboard lacks coverage or logs have aged out of retention.

## 7. Which credentials can remain valid after an API is deprecated?

Credentials do not automatically expire when a route is marked deprecated. Compile a list of credentials tied to the API and verify whether they are used elsewhere.

| Credential | Residual risk | Handling |
|---|---|---|
| API key | Old key still authenticates or is shared across multiple APIs | Map key ID to client, scopes, and endpoints; revoke or narrow privileges |
| OAuth client secret | Old client still obtains new tokens | Disable client or rotate secret per migration |
| Access token | Previously issued tokens remain valid and accepted by resource servers | Narrow audience, shorten TTL, use introspection/denylist if needed |
| Refresh token | Can continue minting access tokens | Revoke token family/grants per authorization server capabilities |
| mTLS certificate | Old certificate remains trusted | Revoke/expire, update trust bundles and identity mappings |
| JWT signing key | Old public key remains trusted to verify tokens | Manage key rotation, overlap, and remove key after token lifetime |
| Service account | Principal retains permission to call APIs or read data | Disable account, remove bindings, and rotate secrets |
| Basic auth/password | Old credentials can still log in | Rotate/revoke and locate storage places |
| Webhook signing secret | Old secret still verifies or signs messages | Rotate, define overlap window, and retire old secret |

### 7.1. Credentials shared across multiple APIs

If an API key was issued for an entire integration rather than a single endpoint, revoking the key may break the new API. Conversely, keeping the key so the new API stays working may inadvertently keep access open to the old API.

Separate permissions by client, resource, audience, and scope. Whenever possible, issue new credentials for the new API with explicit scopes; then migrate consumers and revoke the old credentials. Never retain an overly broad key just to avoid configuration changes.

### 7.2. Distinguishing client registration from credential instances

An OAuth client can have multiple secrets, certificates, or token grants. Disabling one secret may not disable the client; rotating a certificate may not revoke previously issued tokens.

The inventory should link:

- Client ID.
- Credential version/identifier.
- Token grants and refresh token families if applicable.
- Audience and scopes.
- Service principal/owner.
- Creation, expiration, and revocation timestamps.
- APIs/resource servers accepting the credential.

### 7.3. Never put secrets into tickets or inventories

When hunting down old credentials, never copy raw keys into spreadsheets, issues, chats, or logs. Use key IDs, certificate fingerprints, secret references, or safe fingerprints designed for reconciliation.

If a plaintext secret is found in a repository, artifact, or log, treat it as an exposure requiring rotation/revocation. Deleting a file in a new commit does not invalidate an already leaked credential.

## 8. Mapping credentials to APIs and consumers

Know which credentials can call which APIs and who uses them. A simple relationship:

```mermaid
flowchart TD
    A["Consumer: legacy mobile app"] --> B["Client identity"]
    B --> C["API key / OAuth grant"]
    C --> D["Deprecated API v1"]
    D --> E["Legacy database view"]
    D --> F["Old export bucket"]
    G["New backend service"] --> H["New client credential"]
    H --> I["API v2"]
    I --> J["Current data service"]
```

When API v1 is retired, verify every branch:

- Legacy consumers have migrated to v2 or stopped running.
- Old credentials are no longer accepted for v1.
- If credentials are shared, v1 scopes have been stripped.
- Old database views or services no longer retain unnecessary access.
- Export buckets and old data have retention/deletion decisions.
- API v2 continues operating with new credentials and proper permissions.

Do not merely delete the API v1 node from the diagram. The credential, data store, and new consumer branches are where residual access often lingers after retirement.

## 9. Time-bound deprecation process

Deprecation needs a clear timeline, an owner, and completion criteria.

### 9.1. Phase 1: Announce

- Announce the deprecated API/version.
- State the reason, endpoint scope, and replacement version.
- Announce the sunset date and post-sunset behavior.
- List changes to contracts, authentication, scopes, and data semantics.
- Notify owners of known consumers.
- Provide a migration guide and test environment.

If the API processes sensitive data or carries a critical vulnerability, timelines may need shortening alongside temporary compensating protections.

### 9.2. Phase 2: Observe

During the transition window:

- Track traffic by API version, route, client/key ID, and tenant.
- Identify unmigrated consumers.
- Monitor errors, latency, and rejected request rates.
- Check whether old credentials are being used on other APIs.
- Check periodic jobs and long business cycles.
- Send warnings to owners as sunset approaches.

Do not log raw credentials to identify consumers. Use verified principal, client, or key identifiers.

### 9.3. Phase 3: Migrate and reduce privilege

- Consumers transition to the new API.
- Issue dedicated credentials or appropriate new scopes.
- Progressively reduce permissions of old credentials.
- Isolate tenant/data scopes if previously overly broad.
- Confirm the new API enforces equivalent or stronger authorization, validation, and auditing.
- Verify business outcomes before shutting down the old API.

### 9.4. Phase 4: Sunset and shutdown

At the deadline:

- Reject requests to the old API.
- Revoke credentials dedicated solely to the old API.
- Remove scopes/resource permissions for the old API from shared credentials.
- Remove unnecessary routes, deployments, ingresses, and listeners.
- Block old network paths.
- Handle data according to retention policies.
- Archive shutdown evidence and verification results.

### 9.5. Phase 5: Verify and retire

Post-shutdown, monitor for an appropriate period to confirm no legitimate consumers remain. Check runtime sources, credential registries, gateways, service meshes, database access, and storage. Mark the status retired only after owner confirmation and evidence for every item.

## 10. Revoking old API keys and credentials

### 10.1. API keys

For API keys dedicated to the old API:

1. Identify key ID, client ID, owner, and scopes.
2. Check where the key is still used.
3. Migrate consumers to a new key if needed.
4. Mark the old key revoked.
5. Verify all relevant APIs reject the old key.
6. Record an audit event and revocation timestamp.

If a key is shared across multiple APIs, strip permissions to the old API at the policy layer or issue a new appropriately scoped key before revoking the old key. Never change only the route status while leaving an overly broad key intact.

### 10.2. OAuth clients, access tokens, and refresh tokens

Disabling a client or rotating a client secret does not necessarily revoke all already-issued access tokens. Consider:

- Whether access tokens are opaque or self-contained JWTs.
- Whether resource servers check introspection or only verify signature and expiration.
- Whether refresh tokens enforce rotation and reuse detection.
- Whether token family/grant revocation is supported.
- Whether the token audience is scoped solely to the old API or valid on other resources.
- The maximum window during which old tokens can still be accepted.

For self-contained JWTs, resource servers may continue accepting tokens until expiration unless a denylist, introspection, or revocation state check is enforced. When rapid shutdown is needed, reduce TTLs in advance, revoke grants, and apply appropriate blocking at resource servers.

### 10.3. Certificates and mTLS

Old certificates may remain trusted in trust stores or service meshes. You must:

- Map fingerprints/subjects/SANs to workloads and APIs.
- Update certificate mappings and trust bundles.
- Revoke or expire certificates per PKI procedures.
- Rotate credentials on consumers.
- Check whether already-open connections continue to be accepted.
- Verify old certificates can no longer authenticate after the effective cutoff.

Simply deleting a certificate from one repository does not mean every verifier has stopped trusting it.

### 10.4. Signing keys and JWKS

If an old API accepted JWTs signed by a shared key, do not remove the public key immediately when starting rotation if valid tokens still need verification on the new API.

The process must determine:

- Which Key ID (`kid`) signed tokens for the old API.
- Token audiences and lifetimes.
- Whether signing keys can be separated by issuer/audience.
- Required overlap duration.
- When all old tokens have expired or been revoked.
- When the old public key is removed from JWKS/trust configurations.

Do not remove a key actively used by the new API. Likewise, do not keep an old key indefinitely merely because remaining consumers are unknown.

## 11. What data can remain after an API shuts down?

An old API may have written or returned data across multiple systems. Turning off an endpoint does not delete copies.

| Location | Possible residual data | What to review |
|---|---|---|
| Primary database | Rows, tables, views, stored procedures | Owner, access grants, retention |
| Read replicas | Copies of old data | Replication and access permissions |
| Object storage | Export files, uploads, snapshots | Bucket policies, object lifecycles, signed URLs |
| Cache/CDN | Responses, cached objects, stale copies | TTLs, purging, and cache keys |
| Search index | Indexed documents | Index retention and deletion propagation |
| Message queues | Unprocessed messages | Queues, retries, dead-letter queues |
| Data lake/warehouse | Extracts and aggregations | Lineage, retention, access policies |
| Logs/traces | Headers, payloads, identifiers | Redaction, retention, and read permissions |
| Backups/snapshots | Database/file copies | Retention, encryption, restore controls |
| Client devices | Offline caches, local databases, exports | App lifecycles and deletion guidance |
| Reports/downloads | Downloaded files | Owners, access links, and retention |
| Test/staging | Production data copies | Masking, isolation, and deletion |

### 11.1. Identifying data lineage

For each legacy endpoint, determine:

- Which data does the API read or write?
- Who is the data owner?
- From which source was the data created?
- Was it replicated to caches, search indices, or warehouses?
- Was it exported to consumers or partners?
- Do retention rules or legal holds apply?
- Does deletion propagate to replicas and downstream stores?

Without data lineage, operations teams may delete data from the primary database while missing exports, caches, or downstream copies.

### 11.2. Distinguishing source data from derived data

An old API may return data aggregated from multiple sources. When retiring, determine which data is the source of truth, which data is a derived copy, and who has authority to delete it.

Do not delete source data simply because one API stops operating if that data still serves other business functions. Instead, remove the old API's access permissions, retain data per retention policy, and dispose of copies no longer serving a purpose.

### 11.3. Signed URLs and download links

Files granted signed URLs can continue being downloaded until the URL expires or permissions are revoked. Check URL lifetimes, object ACLs, bucket policies, and revocation capabilities. If links cannot be revoked individually, rotating signing keys or changing object access via an impact-assessed procedure may be required.

Do not treat removing an API download route as sufficient if file URLs remain directly reachable.

## 12. Handling caches, CDNs, and stale responses

Caches can continue serving data after an API has shut down or authorization has changed.

Items to check:

- Browser caches and mobile offline caches.
- Reverse proxy and API gateway caches.
- CDN caches.
- Application caches/Redis.
- Search result caches.
- Downstream service caches.
- Whether cache keys include tenant/user context.
- Whether responses containing private data were publicly cached.

### 12.1. Purging and invalidation

When data or access must be revoked, identify which caches can be purged/invalidated. Short TTLs limit persistence windows but do not substitute for revocation when sensitive data is exposed.

If cache keys do not separate tenants or principals, one user's data may have been cached and served to someone else. This is an authorization/cache isolation bug requiring separate investigation, not merely a retirement issue.

### 12.2. Stale caches and shutdown

A gateway may continue serving cached responses even when the upstream API is turned off. Test both cache hits and cache misses. If an endpoint is shut down due to a security vulnerability, consider purging caches and disabling cached routes immediately rather than waiting for TTLs to expire.

### 12.3. Do not cache credentials or sensitive responses

Credentials, tokens, sessions, and responses containing sensitive data require explicit cache policies. Use appropriate `Cache-Control` headers and configure gateways/CDNs per actual semantics. Never assume application headers are always honored by every proxy.

## 13. Queues, events, and background jobs still depending on legacy APIs

Stopping a synchronous API does not halt already-enqueued tasks or retrying consumers.

Review:

- Unprocessed messages in queues.
- Retry topics or delayed queues.
- Dead-letter queues (DLQs).
- Scheduled jobs calling old endpoints.
- Workers running older versions.
- Event schemas tied to older API versions.
- Consumer offsets and replay mechanisms.
- Webhook callbacks still pointing to old hostnames.

If messages contain sensitive data or credentials, queue retention and access policies must be reviewed. Never embed raw API keys or bearer tokens inside messages just so workers can continue calling APIs.

### 13.1. Stopping producers and consumers in the right order

A typical sequence includes:

1. Identify producers, consumers, and owners.
2. Block creation of new messages for the old workflow.
3. Let consumers process or quarantine remaining messages per policy.
4. Update consumers to the new contract.
5. Handle DLQs and replay permissions.
6. Revoke old credentials.
7. Verify no jobs or consumers still call the old API.

Do not delete a queue immediately if business messages remain to be processed or audit requirements apply. Decisions to drain, migrate, or purge must be confirmed by the data owner and business owner.

## 14. Logs, traces, and data copies

Logs and traces typically outlive APIs. If an old API ever logged Authorization headers, request bodies, or sensitive data, that information may persist inside observability platforms.

Review:

- API gateway access logs.
- Application logs and exceptions.
- Distributed trace/span attributes.
- APM transaction samples.
- SIEM/security events.
- Audit logs.
- CI/CD outputs and test reports.
- Support tickets, incident attachments, and exports.
- Backups of logging systems.

Do not delete mandatory audit logs solely to scrub traces of an old API. Instead, govern read access, retention, masking, and legal holds. If logs contain still-valid credentials, revoke the credentials first and handle copies under incident/data policies.

### 14.1. Secret redaction

If logs previously captured raw API keys, access tokens, cookies, or webhook secrets, enabling redaction today does not retroactively fix historical logs. You must:

1. Revoke/rotate the exposed secrets.
2. Identify affected logging systems and timeframes.
3. Restrict access immediately.
4. Apply redaction/deletion per policy and legal requirements.
5. Document remediation evidence.
6. Verify pipelines do not continue logging new secrets.

## 15. Retention, deletion, and legal holds

Not all old data should be deleted immediately when an API retires. Decisions must be grounded in purpose, data owners, contracts, regulations, and retention policies.

Categories:

- **Operational data:** data no longer needed by the retired service; can be deleted or archived upon owner confirmation.
- **Business records:** data required to be kept by business processes or regulations.
- **Security/audit records:** needed for investigations and operational proof; access must be restricted.
- **Backups:** scheduled retention copies; may not support immediate per-record deletion.
- **Legal hold:** data required to be preserved for investigations or disputes.

A deletion decision should record:

- Data owner and approver.
- Affected datasets, objects, and stores.
- Reason for retention or deletion.
- Retention period.
- Deletion or archival method.
- Impact on replicas, indices, caches, and backups.
- Completion evidence.
- Exceptions and next review date.

Do not arbitrarily delete backups or audit trails. If backups do not support selective deletion, document retention and ensure data cannot be accessed through production systems; upon restore, apply deletion tombstones or cleanup processes before re-exposing data.

## 16. New APIs must not inherit weak permissions from old APIs

Migration is not merely swapping URLs. The new API must undergo a review of contracts and security controls.

Compare:

| Component | Old API | New API must verify |
|---|---|---|
| Authentication | Shared API key? | Dedicated principals and owned credentials |
| Authorization | Broad roles or missing object checks? | Scope, object, tenant, and property checks |
| Validation | Permissive parser? | Explicit schemas, sizes, and content types |
| Data access | Direct database access? | Data service with policies and auditing |
| Rate limits | None or IP-only? | Keyed by identity, key, client, tenant, and cost |
| Logging | Contains raw tokens/payloads? | Redaction and safe auditing |
| Transport | Legacy TLS or weak trust? | Policy-compliant TLS and service identity |
| Egress | Calls arbitrary URLs? | Destination allowlists and network policies |
| Error handling | Stack traces or internal details? | Stable, non-leaking error contracts |
| Monitoring | Lacks owner/metrics? | Traffic, deny, quota, and anomaly alerts |

Do not blindly replicate all behavior from the old API into the new API without review. Migration is an ideal moment to strip unneeded permissions and fix BOLA/IDOR, tenant isolation, and missing validations.

## 17. Blocking old APIs at multiple layers

For a reliable shutdown, remove access paths everywhere requests could arrive.

### 17.1. Gateway and ingress

- Delete or disable old routes.
- Remove unused hostnames/virtual hosts.
- Delete obsolete policy exceptions and IP allowlists.
- Check gateway caches and rewrite rules.
- Ensure the route is not recreated by old configs or another pipeline.

### 17.2. Application and service runtime

- Disable controllers/handlers or deploy a version with the endpoint removed.
- Remove old feature flags and fallback routes.
- Delete unused service accounts or role bindings.
- Narrow database permissions.
- Stop old workers/jobs.
- Check all regions, clusters, and disaster recovery environments.

### 17.3. Network and DNS

- Narrow listeners and firewall rules.
- Block remaining private/direct paths.
- Delete DNS records after confirming no dependencies remain.
- Inspect certificates and aliases.
- Do not rely on DNS deletion to revoke credentials or block direct IP access.

### 17.4. Post-shutdown responses

`410 Gone` can be returned when explicitly communicating that a resource/API has been permanently removed. `404 Not Found` may be appropriate if avoiding revealing route existence or matching general contracts. `401`/`403` are not default substitutes for shutdown because they convey different authentication/authorization semantics.

Responses must be consistent and leak no internal details. Never answer requests with stale data payloads just to appease unmigrated clients.

## 18. Handling old credentials still used after sunset

If requests using old credentials are still observed after the sunset date, determine whether they come from an unmigrated consumer, leaked credentials, or spoofed traffic.

Procedure:

1. Identify the API route, credential ID, client/service principal, and tenant.
2. Verify which gateway and environment the request passed through.
3. Locate the consumer owner via the inventory.
4. Classify as legitimate traffic, misconfiguration, or suspicious behavior.
5. If the credential is dedicated solely to the old API, revoke it per incident/retirement policy.
6. If the credential is shared, remove permissions to the old API and evaluate issuing a new credential.
7. Investigate data read/written and downstream side effects.
8. Update inventory, audit, and incident records.

Do not log raw credentials while investigating. Use key IDs, client IDs, certificate fingerprints, or verified principals.

If there is evidence a credential was leaked, do not wait for consumer migration confirmation before revoking it. Prioritize containment and issue new credentials per incident response procedures.

## 19. End-to-end retirement scenario

Example: an API `GET /v1/customer-export` is replaced by `POST /v2/exports`.

```mermaid
flowchart TD
    A["Inventory API v1"] --> B["Map consumers, owners, and credentials"]
    B --> C["Map data, caches, queues, and storage"]
    C --> D["Announce sunset and migration plan"]
    D --> E["Consumers migrate to API v2"]
    E --> F["Observe traffic and verify outcomes"]
    F --> G{"Legitimate consumers still using v1?"}
    G -->|Yes| H["Owners handle migration or time-bound exceptions"]
    H --> F
    G -->|No| I["Disable v1 route"]
    I --> J["Revoke old keys/scopes/tokens/certificates"]
    J --> K["Remove deployments, jobs, and network paths"]
    K --> L["Handle caches, exports, queues, and data retention"]
    L --> M["Test deny behavior, check runtime and audits"]
    M --> N["Close inventory: retired"]
```

An illustrative timeline:

| Phase | Activity | Required evidence |
|---|---|---|
| T-60 days | Announce deprecation and sunset | Notice, owner, migration guide |
| T-30 days | Monitor consumers and narrow privileges | Traffic report, credential mapping |
| T-14 days | Remind unmigrated consumers | List of owners and exceptions |
| T-7 days | Check readiness | New API tests, rollback plan |
| T0 | Disable route and revoke old permissions | Gateway config, revocation events |
| T+1 to T+30 | Verify zero remaining access | Deny logs, inventory scan, owner sign-off |

Timelines are illustrative; high-risk APIs may require faster execution. Do not extend sunset indefinitely because one consumer lacks an owner or fails to respond.

## 20. Testing retirement and credential revocation

Do not test only that the new API works. Prove that the old API and old credentials are rejected.

### 20.1. Route testing

- Call the old endpoint via the primary hostname.
- Call the old endpoint via aliases and private hostnames.
- Call via alternate gateways/ingresses.
- Call the service directly if network paths allow.
- Call using different HTTP methods and path variants.
- Test both cache hits and cache misses.
- Check all relevant regions, clusters, and environments.

### 20.2. Credential testing

- Old API keys are rejected.
- Old OAuth clients cannot obtain new tokens.
- Old access tokens are rejected per expiration/revocation policy.
- Old refresh tokens cannot mint access tokens.
- Old certificates cannot authenticate workloads.
- Old service accounts retain zero permissions.
- Shared credentials no longer carry scopes for the old API.
- Old signing keys are retained only during the defined overlap window and removed on schedule.

### 20.3. Data testing

- Old export links no longer permit unauthorized access.
- Old caches do not return data after purge or expiry policies.
- Search indices do not retain records requested for deletion.
- Queues/DLQs contain no credentials or out-of-retention data.
- Old database permissions have been narrowed.
- Backup restores execute appropriate cleanup/tombstone steps.
- Clients can no longer retrieve data via old endpoints.

### 20.4. Testing zero impact on the new API

- New credentials continue working.
- New API retains accurate audiences/scopes.
- Migrated consumers complete business workflows.
- Rate limits and auditing apply accurately.
- Tenant isolation remains intact.
- Error responses and retry behaviors match the contract.

## 21. Monitoring and retirement evidence

Post-shutdown, continue monitoring to catch old routes or credentials resurfacing.

Useful signals:

- Requests to deprecated routes/versions.
- `401`/`403`/`404`/`410` responses on old APIs.
- Revoked key IDs or client IDs still being attempted.
- Old certificate fingerprints appearing in mTLS logs.
- DNS queries or connections to old hostnames/IPs.
- Old workers or scheduled jobs continuing to run.
- Access to database views/tables serving only the old API.
- Requests to old object storage or export links.
- Cache hits from old namespaces or keys.
- Old credentials appearing in repositories, CI logs, or secret scans.

### 21.1. Measuring completion

Useful metrics include:

- Percentage of deprecated APIs with an owner.
- Percentage of APIs with consumer mappings.
- Count of active credentials tied to deprecated APIs.
- Count of consumers yet to confirm migration.
- Count of legacy routes retaining public/internal exposure.
- Count of data stores lacking retention decisions.
- Count of shutdown APIs still receiving requests.
- Count of overdue exceptions.
- Time from sunset until all associated credentials are revoked.

Never rely on a single aggregate metric to declare safety. For example, 100% of routes disabled is still insufficient if an old key holds privileges on another API or old data remains public in object storage.

### 21.2. Evidence to retain

A retirement record should contain:

- Retired API ID/version and routes.
- Owner and approver.
- Consumer list and migration status.
- Credential IDs and revocation evidence.
- Gateway, deployment, DNS, and network changes.
- Data stores and retention/deletion decisions.
- Test results for old routes and credentials.
- Monitoring window and traffic results.
- Remaining exceptions with owners and deadlines.

## 22. Example of API lifecycle enforcement inside an application

An application may hold lifecycle metadata for routes, though this metadata is only one layer of enforcement. Illustrative Java example:

```java
public enum ApiLifecycle {
    ACTIVE,
    DEPRECATED,
    SUNSET,
    DISABLED
}

public record ApiRoutePolicy(
        String routeId,
        ApiLifecycle lifecycle,
        Instant sunsetAt
) {}

public void enforceLifecycle(ApiRoutePolicy policy, Clock clock) {
    if (policy.lifecycle() == ApiLifecycle.DISABLED
            || policy.lifecycle() == ApiLifecycle.SUNSET) {
        throw new ApiGoneException("API version is no longer available");
    }

    if (policy.lifecycle() == ApiLifecycle.DEPRECATED
            && policy.sunsetAt() != null
            && !clock.instant().isBefore(policy.sunsetAt())) {
        throw new ApiGoneException("API version is no longer available");
    }
}
```

This is an illustrative example. In practice, lifecycle policies must be enforced at both the gateway and application to prevent bypass paths. `ApiGoneException` must map to an appropriate response contract. Never rely on a date check in a single controller as a substitute for route removal, credential revocation, and network enforcement.

### 22.1. Do not rely solely on sunset dates

Sunset dates may shift due to approved exceptions or security incidents requiring early shutdown. Policies should maintain explicit states, change audits, and restricted administrative permissions. When multiple instances cache lifecycle configs, define propagation and maximum staleness windows for disabled states to take effect.

### 22.2. Credentials and routes are separate layers

Even if an application returns `410`, old credentials may still work on another route. Conversely, revoking credentials may not block an old anonymous endpoint. Retirement must therefore inspect both route exposure and credential registries.

## 23. Common design mistakes

1. **Only adding a deprecated label.** The API remains live and continues accepting credentials.
2. **Only deleting documentation.** Routes and deployments still exist.
3. **Only deleting the gateway route.** Other hostnames or private paths still reach the service.
4. **Only revoking individual API keys.** OAuth clients, tokens, certificates, or service accounts retain access.
5. **Rotating secrets while keeping old clients and broad scopes.** New credentials can still access unnecessary APIs.
6. **Keeping self-contained access tokens without a revocation strategy.** Old tokens remain accepted until expiry.
7. **Deleting DNS records and assuming the API is safe.** DNS caches or direct IPs remain reachable.
8. **Failing to identify consumers across business cycles.** Month-end batch jobs get overlooked.
9. **Observing traffic from only one gateway.** Private APIs or direct routes go unobserved.
10. **Failing to map credentials to APIs and consumers.** Unclear which credentials can be revoked without breaking other systems.
11. **Deleting data only in the primary database.** Caches, exports, indices, queues, and backups retain copies.
12. **Purging caches while forgetting signed URLs.** Files remain directly downloadable.
13. **Deleting queues immediately.** Can lose in-flight transactions needed for processing or auditing.
14. **Ignoring legal holds and retention.** Data gets deleted improperly or retained too long.
15. **Copying security weaknesses into the new API.** Migration preserves broad permissions and weak validation.
16. **Failing to test route aliases and secondary regions.** An old deployment continues serving traffic.
17. **Failing to monitor post-shutdown.** Old APIs or credentials can reappear.
18. **Failing to archive retirement evidence.** Unable to prove permissions and data were handled.

## 24. Safe API retirement checklist

Before marking an API retired, confirm:

- [ ] The API was discovered across source, gateways, DNS, deployments, and runtime.
- [ ] API ID, owner, environment, route, version, and data classification exist.
- [ ] Internal consumers, partners, mobile apps, jobs, and data pipelines have been identified.
- [ ] Traffic history covers an appropriate business cycle.
- [ ] Credentials are mapped by ID/reference without storing plaintext.
- [ ] API keys, OAuth clients, access/refresh tokens, certificates, and service accounts have been reviewed.
- [ ] Shared credentials have had scopes separated or been safely replaced.
- [ ] The new API enforces proper authentication, authorization, object/tenant checks, and validation.
- [ ] Consumers have migrated or hold an approved exception with a deadline.
- [ ] Routes are disabled at gateways, ingresses, and applications.
- [ ] Hostnames, aliases, regions, clusters, and private routes have been checked.
- [ ] Network paths and service accounts no longer hold unnecessary permissions.
- [ ] Caches, CDNs, search indices, and signed URLs have been handled.
- [ ] Queues, retries, DLQs, scheduled jobs, and webhook callbacks have been reviewed.
- [ ] Logs, traces, exports, backups, and client copies have retention/deletion decisions.
- [ ] Legal holds and archival requirements are respected.
- [ ] Tests confirm the old API and old credentials are rejected.
- [ ] Tests confirm the new API and migrated consumers continue working.
- [ ] Monitoring sees zero legitimate requests to the old API during verification.
- [ ] Evidence exists for revocation, shutdown, data handling, and owner sign-off.
- [ ] Inventory is updated to retired with any remaining exceptions recorded.

## 25. Conclusion

A deprecated API remains part of the attack surface if routes stay reachable, credentials remain valid, or data can still be read via copies. Marking an API deprecated only initiates the transition; it does not turn off the API, revoke keys/tokens/certificates, or delete data.

A safe retirement workflow must inventory APIs, consumers, principals, credentials, data stores, and network paths. After notifying and migrating consumers, systems must disable routes across layers, revoke appropriate permissions/credentials, handle caches, queues, exports, logs, and backups per retention policies, and verify through testing that old paths fail while new paths work.

Mark an API retired only when backed by evidence of shutdown, credential revocation, data handling, and monitoring. This discipline prevents an old API from becoming an unmonitored backdoor for accessing data or exercising privileges the current system no longer intends to grant.
