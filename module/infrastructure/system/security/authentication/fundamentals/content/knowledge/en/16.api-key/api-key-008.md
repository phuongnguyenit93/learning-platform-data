# API key audit — Auditing the API key lifecycle and usage activity

> **Chapter:** API key  
> **Topic:** API key audit  
> **Scope:** Security Authentication Fundamentals — managing, verifying, tracking, and revoking API keys; binding machine/service identities, enforcing permissions, and detecting login abuse with bearer credentials.

## Learning Objectives

After this lesson, you can:

1. Explain which principal an API key represents and distinguish API key authentication from request authorization.
2. Design an API key lifecycle covering creation, issuance, storage, usage, rotation, revocation, and expiration.
3. Identify events to record during key issuance, permission changes, key verification, API usage, and revocation.
4. Design traceable audit logs without leaking keys or sensitive data.
5. Detect anomalous usage patterns such as shared keys, leaks, scope misuse, credential stuffing, or post-revocation access.
6. Build workflows for investigation, rotation, and key revocation while maintaining operational continuity for legitimate integrations.

## 1. What is an API key and why audit it?

An **API key** is a credential issued to a client, application, or workload to prove control of a secret value when calling an API. The server verifies the key and maps it to a principal, integration, or service account. The system then applies the corresponding authorization policy.

API keys are commonly used in:

- Backend services calling another platform's API;
- Automation scripts or scheduled tasks;
- Partner integrations, webhooks, and data systems;
- Administrative tools or internal applications;
- Certain public APIs needing client identification and quota enforcement.

Most API keys operate as **bearer credentials**: anyone who obtains the secret value and sends it properly can use the key, unless the system adds other binding mechanisms. Consequently, a leaked key can allow an attacker to impersonate the integration to which the key was issued.

**API key auditing** is the activity of recording and analyzing the lifecycle and usage of keys to answer:

1. Who or which system requested the key's creation?
2. Which principal, tenant, application, and environment does the key belong to?
3. Which permissions and lifetime were granted, and who approved them?
4. When was the key used, from where, which APIs were called, and with what outcome?
5. Are there signs of key sharing, leakage, misuse, or privilege escalation?
6. Has the key been rotated/revoked; have dependent systems stopped accepting the old key?

Good auditing aids incident investigation, enforces least privilege, satisfies governance requirements, and surfaces integrations that are no longer needed. It does not stop every attack on its own; it must be combined with verification, authorization, rate limiting, secret management, and monitoring.

## 2. What does an API key authenticate?

When a request contains a valid API key, the server can conclude the request presented a credential issued to a principal or integration. This **does not automatically prove**:

- Which real human is operating behind the integration;
- That the sending machine is a managed device;
- That the request is used solely for its original purpose;
- That the principal has permissions on every endpoint or every tenant;
- That the key has not been copied to another machine;
- That the request is valid business-wise or approved by the end user.

### Distinguishing authentication and authorization

| Layer | Question | Example |
| --- | --- | --- |
| **Identification** | Which principal is the request claiming? | Key ID maps to inventory-sync integration |
| **Authentication** | Does the request present the right credential for that principal? | Server verifies the API key's secret |
| **Authorization** | Does the principal have permission to call this endpoint and operation? | Allowed only to read orders of the granted tenant |
| **Accounting/audit** | What did the request do, when, and with what result? | Log order-data read event, status, and request ID |

A valid key calling a refund endpoint outside its scope must be rejected. **Never use successful key authentication as the sole authorization decision.**

### How do API keys differ from access tokens?

| Attribute | API key | OAuth access token |
| --- | --- | --- |
| Common role | Identifies a client/integration or service | Grants access to a resource server per grant/scope |
| Format | Typically an opaque string with a random secret | Can be opaque or JWT |
| Lifecycle | Can be long-lived until expiration/rotation/revocation | Typically short-lived; can be reissued via refresh token |
| Revocation | Typically server-side key status lookup | Depends on opaque introspection, JWT TTL, denylist, or other mechanisms |
| End-user identity | Does not inherently carry end-user identity | Can represent user or client depending on grant |

Do not call every string in an `Authorization` header an API key. Understand which model issued the credential to audit the right principal and permissions.

## 3. API key lifecycle to audit

A key should have an explicit status and owner. Lifecycle example:

`````````mermaid
stateDiagram-v2
    [*] --> REQUESTED: Request key creation
    REQUESTED --> PENDING_APPROVAL: Review purpose and permissions
    PENDING_APPROVAL --> ACTIVE: Approve and issue
    PENDING_APPROVAL --> REJECTED: Reject
    ACTIVE --> ROTATING: Begin key replacement
    ROTATING --> ACTIVE: New key active, old key in grace period
    ROTATING --> REVOKED: Revoke old key
    ACTIVE --> EXPIRED: Expired
    ACTIVE --> REVOKED: Emergency revocation or no longer needed
    EXPIRED --> [*]
    REVOKED --> [*]
    REJECTED --> [*]
`````````

This diagram is an illustrative model; systems may use different states. Precisely define which states are verified and which must not be accepted.

| Stage | Events to Audit | Control Questions |
| --- | --- | --- |
| Request | Requester, principal, purpose, owner, tenant | Is there a business need and accountable owner? |
| Approval | Approver, timestamp, policy/version, reason | Is the approver authorized? Is separation of duties needed? |
| Issuance | Key ID, prefix, scope, expiry, environment | Was the secret displayed once and transmitted securely? |
| Activation | Timestamp when key becomes effective | Was the key activated after proper checks? |
| Usage | Request, endpoint, principal, outcome, source | Does it match expected scope and behavior? |
| Rotation | New/old key IDs, overlap start/end, actor, reason | Have consumers switched to the new key? |
| Revocation | Who revoked, reason, timestamp, propagation | Which APIs still accept the old key? |
| Expiration | Expiration, last-used reference, owner | Are there stale unused keys not yet revoked? |

### Every key needs an owner

Do not issue keys without knowing who is accountable. A metadata record can include:

`````````yaml
api_key:
  key_id: key_7f2a91
  owner_type: service_account
  owner_id: inventory-sync
  tenant_id: tenant-42
  environment: production
  scopes:
    - orders.read
  created_at: "2026-11-22T05:00:00Z"
  expires_at: "2027-02-20T05:00:00Z"
  status: active
  last_used_at: null
`````````

This is illustrative metadata, not a standard format. **Do not store raw secret values in this record.** Key ID is a public/non-secret identifier for lookup and auditing; it is not a credential.

## 4. Issuing and storing API keys safely

### Key generation

Keys must be created using a **cryptographically secure random number generator (CSPRNG)** with sufficiently high entropy. Avoid timestamps, sequence numbers, emails, tenant IDs, or predictable strings as secrets.

A practical format can separate:

- **Prefix/key ID:** aids fast lookup and environment identification, not a secret;
- **Secret:** high-entropy random portion, displayed to the creator only at issuance;
- **Metadata:** owner, tenant, scope, expiry, status, creation/approval reference.

Illustrative format example:

`````````
ak_prod_<public-key-id>_<random-secret>
`````````

Do not use this exact example string as a real key. Prefixes help distinguish environments or key types and can aid searching when a key leaks; do not embed personal data or sensitive permissions in the prefix.

### Store verifiers instead of plaintext secrets

Normally the server only needs to check whether the submitted key matches an issued credential. It can store:

- Key ID/prefix to locate the record;
- Hash or HMAC verifier of the secret;
- Key metadata and status;
- Algorithm/pepper version information to support rotation.

API keys generated with high entropy differ from user passwords. An appropriate cryptographic hash can be used to store verifiers; HMAC with a pepper kept in a KMS/secret store provides an additional protective layer if the database is breached. The specific choice depends on format, entropy, and threat model.

**Never store plaintext keys just for the convenience of redisplaying them.** If a user loses the secret, the proper workflow is usually creating a new key and revoking the old key.

### Transmission and usage

- Use HTTPS/TLS.
- Send via a clearly specified header, such as `Authorization` or a dedicated API key header.
- Never transmit secrets in query strings, URLs, browser history, or referrers.
- Never place keys in source code, repositories, image/container layers, or public config files.
- Use a secret manager, vault, or appropriate runtime secret injection mechanism.
- Restrict secret read permissions and keep keys out of logs, tracing, crash dumps, or support messages.

## 5. Audit logs: what needs to be recorded?

Audits should be split into **lifecycle management events** and **runtime usage events**.

### Lifecycle events

| Event | Suggested Data Fields |
| --- | --- |
| `api_key.requested` | Request ID, actor, owner, tenant, purpose, requested scopes |
| `api_key.approved` | Approver, approval policy, reason code, timestamp |
| `api_key.issued` | Key ID, prefix, owner, scopes, expiry, environment |
| `api_key.updated` | Key ID, changed metadata fields, safe before/after |
| `api_key.rotated` | Old/new key IDs, overlap start/end, actor, reason |
| `api_key.revoked` | Key ID, actor, reason, timestamp, incident/change reference |
| `api_key.expired` | Key ID, expiry, owner, last-used reference |
| `api_key.reenabled` | If permitted by the system, actor, approval, and reason |

### Usage events

| Event/field | Purpose |
| --- | --- |
| `event_id`, `occurred_at` | Event identifier and server-recorded timestamp |
| `request_id`, `trace_id` | Link gateway, application, and downstream logs |
| `key_id` | Identify which key was used without storing the secret |
| `principal_id`, `owner_id`, `tenant_id` | Know which principal and scope the key represents |
| `auth_result`, `reason_code` | Success, invalid key, revoked, expired, or rate-limited |
| `method`, `route`, `operation` | Called endpoint and operation |
| `http_status`, `latency_ms` | Outcome and operational characteristics |
| `source_ip`, `user_agent` | Investigative signals; must comply with data policies |
| `scope_decision` | Which scopes were requested, allowed, or denied |
| `environment`, `service_name` | Distinguish production/staging and receiving service |
| `bytes_in`, `bytes_out` | Assist traffic-anomaly detection when appropriate |
| `rate_limit_decision` | Track abuse and throttling |

### Data that must never be written to routine audit logs

- Full API key secrets;
- Raw `Authorization` headers;
- Passwords, OTPs, TOTP seeds, private keys, or refresh tokens;
- Queries/bodies containing secrets or unnecessary personal data;
- Partially masked credential values that still allow reconstructing the secret.

To investigate a specific key, use the **key ID** or a pre-designed safe fingerprint. Never log secrets simply for search convenience.

## 6. Designing trustworthy audit logs

Audit logs are only useful when data is complete, from trusted sources, and hard to tamper with or delete without authorization.

### Principles

1. **Server-side generation:** authentication and authorization decision events must be emitted by trusted gateways/verifiers/resource servers, never taken from client-supplied claims.
2. **Append-oriented:** prefer appending new events; never silently alter history when owners, scopes, or statuses change.
3. **Integrity:** restrict write/delete permissions, keep independent copies, or apply appropriate tamper-resistance controls.
4. **Time integrity:** synchronize clocks, record server-side timestamps, and handle event delays.
5. **Correlation:** link events via request ID, trace ID, change ID, and key ID.
6. **Access control:** separate permissions for reading audits, managing keys, and deleting data per retention.
7. **Retention:** retain data per security, contractual, and legal policies; delete/anonymize on schedule.
8. **Data minimization:** record IPs, user agents, payload metadata, or user identifiers only when genuinely needed and permitted.

### Distinguishing audit trails from application logs

| Application Log | Audit Trail |
| --- | --- |
| Supports debugging and operations | Supports action traceability and accountability |
| May contain high technical detail | Has stable schema and business events |
| Typically has shorter retention | Has policy-driven retention and integrity controls |
| May be sampled in some environments | Must not drop mandatory security events due to sampling |
| Format may change frequently | Needs schema versioning and reconciliation |

A system can send the same event to both operational logs and an audit store, though their goals differ. Debug logs do not automatically replace audit trails.

## 7. Controlling API key authorization and scope

API keys typically represent clients/service accounts. Because keys can be long-lived, **least privilege** is critical.

A key should be restricted by:

- **Principal/owner:** one dedicated integration or service account; avoid sharing keys across multiple applications.
- **Tenant:** only data of the granted organization.
- **Environment:** separate production, staging, and development.
- **Scope/action:** only genuinely needed operations, e.g., `orders.read` instead of full admin privileges.
- **Resource:** restrict projects, data stores, endpoint groups, or specific resources.
- **Expiry:** lifetime matching purpose and operational cycle.
- **Rate/quota:** request, burst, cost, and consumption limits.

### Authorization pattern

`````````
authorizeApiRequest(keyRecord, request):
    require(keyRecord.status == ACTIVE)
    require(not keyRecord.expired)
    require(keyRecord.environment == request.environment)
    require(keyRecord.tenantId == request.tenantId)
    require(request.action in keyRecord.scopes)
    require(resourceBelongsToAllowedScope(request.resource, keyRecord))
    enforceRateAndQuota(keyRecord, request)
    return ALLOW
`````````

This is illustrative pseudocode. `tenantId`, `action`, and `resource` must be determined/verified server-side against trusted data; never trust a client-sent tenant ID as the permitted scope.

**A valid key does not equal a valid request.** For instance, a reporting service key has scope to read orders; if it calls an order-deletion endpoint, the API must deny and audit that decision.

### Shared keys destroy accountability

If five systems use the same key, logs only show that key called the API. Pinpointing which application leaked or generated anomalous traffic becomes difficult. Issue **a dedicated key per integration/workload**, with its own owner and lifecycle. If the API needs to know the end user behind the service, use delegated identity or an appropriate on-behalf-of token; never infer end-user identity from a service's API key.

## 8. Detecting anomalous API key usage

Audits must be analyzed against baselines and context. A key may be cryptographically valid yet misused.

### Notable signals

| Signal | Example | Investigative Action |
| --- | --- | --- |
| **New/unusual source** | Key normally used from fixed infrastructure suddenly appears from another country or ASN | Check owner, deployment, and possible key leak |
| **Time-window shift** | Nightly-only job starts sending continuous requests during the day | Verify deployment schedule or unauthorized automation |
| **Request spike** | Traffic jumps several times above baseline | Check buggy loops, scraping, or abuse |
| **New endpoints** | Read-only key begins calling export/delete endpoints | Check scopes, app changes, and privilege escalation |
| **Error-rate surge** | Many invalid key attempts or 401/403 responses | Credential stuffing, stale key, misconfiguration, or replay |
| **Concurrent disparate IPs** | Same key appears from multiple unrelated networks | Possible key sharing or secret leak |
| **Post-revocation usage** | Requests continue carrying a revoked key | Check propagation, caches, and unrotated consumers |
| **Long-inactive key** | Key with no requests for months yet still active | Confirm with owner and revoke redundant key |
| **Unusual data access** | Large response sizes, cross-tenant exports | Check data exfiltration and authorization |
| **Bulk key creation** | One actor creates many keys or unusually broad scopes | Check admin privileges, automation, and approvals |

No single signal proves a key is compromised. VPNs, cloud deployments, failovers, or provider changes can produce valid new source IPs. Combine multiple signals, verify with the owner, and cross-check change records before concluding.

### Example detection rule

`````````
IF key.status == ACTIVE
AND request.source_asn NOT IN key.approved_asns
AND request.rate > key.baseline_rate * 5
THEN alert("API_KEY_USAGE_ANOMALY")
`````````

This rule is illustrative only. Baselines, thresholds, and approved source lists must fit the workload; fixed thresholds can cause many false positives or miss slow attacks.

## 9. Rotation and revocation

Long-lived API keys widen the window an attacker can use a credential after leakage. **Rotation** replaces an old key with a new one; **revocation** stops accepting a key.

### Rotation with overlap

A rotation workflow can:

1. Verify owner and permission to request rotation.
2. Generate a new key, store verifier, and distribute the secret once over a secure channel.
3. Issue the new key with equal or narrower scope/tenant/environment per review.
4. Update consumers to the new key.
5. Monitor requests from both old and new keys during a bounded grace period.
6. Revoke the old key on schedule; verify gateways/resource servers stop accepting it.
7. Audit the outcome and notify the owner of completion.

Never leave grace periods open-ended. If the old key is suspected of leaking, prioritize **emergency revocation** rather than keeping overlap for migration convenience.

### Emergency revocation when a key leaks

- Mark the key revoked at the authoritative source.
- Propagate revocation status to gateways and resource APIs; handle caches/replicas.
- Block new requests; stop jobs or integrations using the key.
- Determine the suspected exposure window and query audits by key ID.
- Audit executed operations, read/exported data, and downstream credentials that may be affected.
- Issue a new key after verifying the owner, cleaning the environment, and narrowing scopes.
- Record incident/change references and watch whether the old key still appears.

### Revocation latency

If an API gateway caches key status, a revoked key may still be accepted during the cache lifetime. Set a clear SLA, such as “requests using a revoked key must be rejected within at most X seconds of revocation commit.” X is a risk-driven architectural requirement, not a universal constant across all systems.

For sensitive endpoints, check key/credential status at a trusted source or use fast invalidation. Never rely solely on the key disappearing from the admin UI.

## 10. Investigating incidents using audit trails

When signs of a key leak emerge, investigate in sequence:

1. **Identify the key:** look up by key ID/prefix/fingerprint; never ask users to send secrets via chat or tickets.
2. **Determine scope:** owner, tenant, environment, scopes, endpoints, and dependent systems.
3. **Determine timeline:** last legitimate use, first anomalous timestamp, detection time, and revocation time.
4. **Find suspicious activity:** new sources, bursts, unusual endpoints, auth errors, response sizes, and write/delete actions.
5. **Correlate changes:** deployments, rotations, tickets, approvals, and network changes.
6. **Contain and preserve evidence:** revoke the key, collect relevant audits, and protect integrity.
7. **Assess impact:** data read/exported, business modifications, and downstream tokens or credentials potentially exposed.
8. **Recover:** issue a new key with least-privilege scope, update consumers, and monitor behavior.
9. **Lessons learned:** root cause, detection/revocation time, logging gaps, or overly broad privileges.

### Example audit query

`````````sql
SELECT
    occurred_at,
    key_id,
    principal_id,
    source_ip,
    method,
    route,
    http_status,
    reason_code,
    request_id
FROM api_key_usage_audit
WHERE key_id = :key_id
  AND occurred_at >= :incident_start
  AND occurred_at < :incident_end
ORDER BY occurred_at;
`````````

This is illustrative SQL. Restrict query permissions, partition data by time, protect identifiers, and never put secrets in query predicates.

### Inability to conclude from incomplete audits

If a gateway logs only 401/200 without logging key ID, route, or request ID, investigations may fail to identify which requests came from a specific key. Conversely, logging the entire `Authorization` header turns logs into a secondary credential store. Audit schemas must balance **traceability and secret protection**.

## 11. Multi-tenant and attribution

In multi-tenant SaaS, API keys must bind to tenant scope server-side. Questions to check:

- In which tenant was the key created?
- Is the key-owning principal permitted to call resources of another tenant?
- Is the tenant ID in the request compared against the tenant bound to the key?
- Can the key be shared across tenants or only used within one integration?
- When a tenant closes or a subscription expires, are keys disabled/revoked?

Never let clients alter tenant IDs in requests to expand scope. Every decision must rely on the **verified key record and policy**, followed by checking the actual resource.

### End-user attribution

A service account's API key usually identifies only the service. If a service calls APIs on behalf of multiple staff members, audits may need all of:

- **Calling principal:** integration/service account authenticated by the key;
- **Delegated subject:** end user authenticated by a separate mechanism;
- **Actor/action context:** specific action and authorization source;
- **Request/transaction reference:** link to the business workflow.

Never record an arbitrary client-supplied user ID as an authenticated identity. When delegated identity is needed, use a signed token or assertion with the right audience/scope, verified per protocol.

## 12. Audit retention and privacy policies

Audits may contain IPs, user agents, tenants, principals, endpoints, and service usage information. Depending on context, this can be sensitive or personal data.

Designs must:

- Define collection purposes and minimal data fields;
- Restrict who can read audits and track audit access;
- Set retention per security, contractual, and legal requirements;
- Anonymize/pseudonymize data where possible while preserving investigative capability;
- Protect logs when exporting to SIEM, data lakes, or external providers;
- Avoid storing full business payloads if metadata suffices to detect anomalies;
- Ensure deletion requests do not violate mandatory retention obligations, with exceptions approved.

Never keep audits indefinitely “just in case.” Retention must be justified, controlled, and enforceable.

## 13. Real-world scenario: integration key leaked

An inventory sync service uses a production API key with `orders.read` and `inventory.write` scopes. The key is configured in a worker's environment variable. After a deployment, the key appears in debug logs because the application prints full headers on failed requests.

Two hours later, audits detect the same key used from an unfamiliar ASN, calling the order-data export endpoint in high volumes with a sharp request-rate spike.

### Analysis

1. The key is a bearer credential; whoever obtained the secret can impersonate the integration.
2. Logging the `Authorization` header created an extra copy of the secret outside the secret manager.
3. The `orders.read` scope allows reading data, yet if the export API lacks tenant/volume limits, it can be abused for bulk extraction.
4. Auditing by key ID and request ID links anomalous activity without storing the secret.
5. If key status is cached for a long time, database revocation may not block requests immediately.

### Recommended remediation

1. Revoke the leaked key and verify gateways/resource APIs block it within SLA.
2. Stop or pause the worker; remove logs containing the secret per evidence-preservation and access-control procedures.
3. Query all requests by key ID within the suspected exposure window; identify exported data and executed writes.
4. Check whether the secret sits in log aggregation, backups, CI artifacts, or tickets.
5. Create a new key with narrower scopes; if the integration only needs to read orders, drop `inventory.write`.
6. Update the secret via secret manager, deploy consumers, and verify no requests remain using the old key.
7. Add redaction for the `Authorization` header, test log masking, and alert on anomalous ASNs/volumes.

### Design lessons

- Secrets must be redacted at gateways, application loggers, APM, and tracing.
- Separate keys per integration help isolate blast radius during incidents.
- Scopes and quotas must limit blast radius.
- Rotation must be rehearsed; never wait until a key leaks to learn which consumers use it.
- Audits need enough data for investigation while strictly never storing secrets.

## 14. Operational metrics and alerts

| Metric | Suggested Definition | Operational Value |
| --- | --- | --- |
| **Active key inventory** | Count of ACTIVE keys by owner, tenant, environment, and scope | Understand existing credential surface |
| **Unowned key count** | Active keys missing an owner/accountable team | Detect orphaned credentials |
| **Stale key count** | Keys unused beyond policy-defined thresholds | Find redundant keys for review/revocation |
| **Key age distribution** | Age from issuance to present | Evaluate rotation cadence |
| **Revocation propagation latency** | Time from revocation commit until all enforcement points reject | Measure revocation effectiveness |
| **Post-revocation accepted requests** | Requests accepted after effective revocation timestamp | Detect cache/propagation failures |
| **Invalid key attempt rate** | Rate of requests presenting invalid keys | Detect key probing or stale configs |
| **Usage anomaly count** | Alerts from unusual source, volume, endpoint, or timing | Track signs of leakage/abuse |
| **Scope violation count** | Requests denied due to scope/tenant mismatch | Detect misbehaving integrations or privilege probing |
| **Rotation completion rate** | Rotations completed before deadline / planned rotations | Measure secret-governance discipline |

Denominators must be defined. For example, a “100% rotation completion rate” is meaningless if the list of keys needing rotation has not been inventoried. Reconcile against actual inventories, owners, and consumers.

### High-priority alerts

- Revoked keys still being accepted;
- Production keys appearing in staging/development environments or non-baseline sources;
- Administrative keys used from new workloads;
- A key calling sensitive endpoints outside its scope;
- Keys missing owners or past expiration yet still active;
- Multiple key creations/rotations/revocations from an unusual actor;
- Sudden spikes in key volume/response size;
- Disrupted audit ingestion or missing critical events.

## 15. Acceptance test suite

| Case | Test Method | Expected Result |
| --- | --- | --- |
| **Valid key** | Call endpoint within scope | Request authenticated, principal mapped accurately |
| **Wrong key** | Send random secret | Rejected without leaking valid key information |
| **Expired key** | Call after expiration | Rejected |
| **Revoked key** | Call after revocation | Rejected within SLA |
| **Wrong tenant** | Tenant A key calls tenant B resource | Rejected on server |
| **Wrong scope** | Read-only key calls write/delete endpoint | Rejected and scope violation audited |
| **Wrong environment** | Staging key calls production | Rejected under environment-separation policy |
| **Header leak** | Trigger failed request and inspect app/gateway/APM logs | Secret does not appear |
| **Query-string key** | Send key in URL | Rejected or unsupported; URLs/logs store no secrets |
| **Concurrent revoke** | Call API concurrently with key revocation | Behavior follows defined effective boundary/SLA |
| **Rotation overlap** | Migrate consumer from old to new key | Both work only within approved window; old key blocked afterward |
| **Unowned key** | Create record without an owner | Activation blocked or alerted per policy |
| **Key sharing** | Use one key from multiple unrelated integrations | Anomaly/policy violation detected if configured |
| **Rate abuse** | Increase requests past quota | Throttled and audited |
| **Audit tampering** | Actor tries to alter/delete their own history | Prevented or detected by independent copy |
| **Audit outage** | Disrupt audit ingestion pipeline | Buffering/alerting and policy-driven behavior; no silent event loss |
| **Credential rotation failure** | Consumer still uses old key after deadline | Owner alerted and old key rejected |

Testing must be performed in authorized environments with test keys. Never use real production keys to test brute force, leaks, or sharing.

## 16. API key audit implementation checklist

- **Identity:** Is every key bound to a clear principal/owner, tenant, integration, and environment?
- **Issuance:** Do keys have high entropy, CSPRNG generation, show-once secret display, and proper approvals?
- **Storage:** Does the server store secure verifiers rather than plaintext, and do secret managers protect consumers?
- **Transport:** Are keys sent only over HTTPS/appropriate headers, absent from URLs, source code, logs, or tracing?
- **Authorization:** Are scope, tenant, resource, expiry, quota, and rate limits enforced server-side?
- **Lifecycle:** Are request, approval, issuance, activation, rotation, expiry, and revocation separately audited?
- **Audit events:** Do events include key ID, principal, request ID, route, outcome, timestamp, and reason code?
- **Secret hygiene:** Are `Authorization` headers, OTPs, passwords, private keys, and raw tokens redacted?
- **Integrity:** Do audits have separated read/write permissions, tamper protection, and clear retention?
- **Detection:** Are baselines set per key/owner to detect new sources, bursts, unusual endpoints, and post-revocation usage?
- **Incident response:** Can keys be found by ID, rapidly revoked, consumers identified, and activity investigated?
- **Attribution:** When end-user identity is needed, is verified delegated identity used instead of trusting client-supplied user IDs?
- **Offboarding:** When an owner/service/tenant ceases operation, are keys revoked?
- **Testing:** Have wrong keys, wrong scopes, tenant isolation, rotation, revocation, concurrency, and log redaction been tested?

### Self-check questions

1. Why does a valid API key not mean a request is permitted to execute?
2. Why shouldn't plaintext API key secrets be stored so they can be redisplayed to users?
3. How does sharing one API key across multiple integrations weaken auditing and incident response?
4. Which fields do audit logs need to investigate a leaked key without storing the secret?
5. If a key is revoked yet a gateway still caches ACTIVE status, what risk arises and what metric should be measured?
6. How does rotation with overlap differ from emergency revocation?
7. Why does a service's API key not prove an end user's identity on its own?
8. When should OAuth access tokens or workload identity be used instead of long-lived API keys?

## Conclusion

**API key auditing must cover both the credential lifecycle and every actual usage.** A system may verify keys accurately yet still remain insecure if keys lack owners, hold overly broad scopes, have secrets written to logs, lack anomaly detection, or fail to propagate revocations to all enforcement points. Good design uses high-entropy random keys, stores verifiers instead of plaintext secrets, binds keys to principal/tenant/environment, checks authorization separately, records audits via key ID and request context, and monitors rotation/revocation alongside propagation latency. Auditing must suffice for traceability and investigation without turning logs into a new credential store.
