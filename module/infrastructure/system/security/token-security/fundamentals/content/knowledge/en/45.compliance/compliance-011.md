# Never Keep Tokens Longer Than Needed: Applying Data Minimization and Storage Limitation

## 1. Context and Objectives

Tokens are credentials carrying access rights. An access token can authorize API calls; a refresh token can mint new access tokens over extended periods; an ID token carries user authentication assertions for OIDC. Retaining tokens too long increases the window and blast radius during which stolen tokens can be exploited. Retaining unnecessary metadata also increases exposure of user, client, tenant, permission scope, and access history details.

The principle of **never keeping tokens longer than needed** combines two controls:

- **Data minimization:** collect and retain only data necessary for a defined purpose.
- **Storage limitation:** retain data only for the period required by that purpose, then delete, anonymize, or transition to controlled archival where a valid basis exists.

In **Security Token Security Fundamentals**, this principle applies across JWTs, opaque tokens, access tokens, refresh tokens, ID tokens, token introspection, sessions, caches, logs, backups, and audit data. An expired token does not automatically mean every copy of it has vanished; copies may linger in logs, traces, caches, database replicas, backups, or client devices.

After this lesson, learners can:

- Identify which token data is necessary at the authorization server, resource server, and OAuth client.
- Distinguish token validity lifetime from token data retention period.
- Build retention schedules based on purpose, token type, and risk.
- Design TTLs, revocation, cleanup, and data deletion across affected systems.
- Reduce token exposure in logs, traces, metrics, caches, analytics, and backups.
- Prove deletion/retention via auditing, testing, and exception governance.

## 2. Tokens, Metadata, and Related Data

An authentication system stores more than raw token strings. It may store issuance states, fingerprints, grants, sessions, consents, cache entries, introspection results, revocation trails, and security events. Each data type has a distinct purpose and lifespan.

| Data | Common Purpose | Risk When Kept Too Long |
| --- | --- | --- |
| Access token | Call resource servers for a short duration. | Exposed tokens remain replayable while valid; log copies can be misused. |
| Refresh token | Mint new access tokens when current ones expire. | Can sustain long-term access if stolen. |
| ID token | Convey user authentication outcome to OIDC clients. | Can expose identity claims and be misused if mistaken for an access token. |
| Opaque token record | Look up state, expiry, client, grant, and revocation. | Metadata can link behavior and identity; stale records increase cost and exposure surface. |
| JWT claims/logged payload | Troubleshooting or statistics. | Can contain subject, email, tenant, scope, and personal data; raw JWT is a bearer credential if it is an access token. |
| Token fingerprint/hash | Look up tokens or detect reuse. | Still linkable to tokens/users and not inherently anonymous data. |
| Session/grant metadata | Maintain login state, consent, and client-user links. | Can preserve access or link identities after purpose ends. |
| Introspection/cache entry | Reduce calls to the authorization server. | Stale `active` metadata can delay recognizing revoked tokens. |
| Audit/security event | Investigate, prove actions, and detect abuse. | Keeping overly detailed or overly long logs builds a secondary sensitive data store. |

Tokens are not always personal data in isolation. However, tokens and metadata become identifying or linkable data when tied to subjects, clients, sessions, tenants, IP addresses, or access behavior. Classify them based on linkability and actual usage purpose.

## 3. Distinguishing Token Expiry from Data Retention

`exp` in a JWT or expiry stored at the authorization server defines when the token is no longer accepted per policy. The **retention period** defines how long related data remains stored in the system. These two milestones are related but distinct.

Example:

1. An access token expires after 10 minutes.
2. The resource server keeps its introspection cache for another 5 minutes.
3. A reverse proxy logged the bearer token in access logs retained for 30 days.
4. Database backups containing token metadata are kept for 90 days.

The token lost validity in step 1, yet data persists across steps 2–4. If logs hold raw bearer tokens, token expiration does not eliminate claim exposure or retention violations; if the token remains valid due to clock skew or differing policies, the risk is even higher.

Distinguish four timeframes:

- **Validity:** until when the token is accepted.
- **Operational retention:** data needed for authentication, refresh, revocation, caching, and operations.
- **Security/audit retention:** minimal data needed for investigation, replay detection, or proving actions.
- **Backup retention:** how long copies are kept per recovery policies and storage mandates.

Never lengthen `exp` simply to retain logs longer. Nor should you keep raw tokens in logs just because audits must record events. Retain data matched to each layer's specific purpose.

## 4. Defining Purposes and Retention Bases

Before picking a TTL or retention period, system owners must answer:

1. Which function does this data serve: request authentication, token refresh, revocation, replay detection, incident handling, or retention mandates?
2. Which components genuinely need the data: authorization server, resource server, BFF, mobile app, logging platform, or security operations?
3. Can the goal be met with less sensitive data, such as an internal token ID instead of a raw token?
4. When does the purpose end: token expiry, grant revocation, session logout, user offboarding, or investigation closure?
5. Do any valid legal, contractual, investigative, or legal hold mandates require preserving a subset of data?
6. Who approves the duration and who is accountable for deleting data upon expiry?

The principles of data minimization and storage limitation appear across data protection frameworks, such as GDPR Articles 5(1)(c) and 5(1)(e). Specific obligations depend on jurisdiction, industry, contracts, and processing purposes. Organizations must map applicable legal mandates into approved retention schedules rather than deriving one universal timeframe for every token type.

## 5. Building a Retention Schedule

A retention schedule defines data categories, purposes, durations, start triggers, and post-expiry actions. Do not leave each service to invent TTLs without shared standards.

Illustrative reference framework—concrete durations must be adjusted to threat models and applicable requirements:

| Data Category | Illustrative Operational Duration | Action Upon Expiry / Purpose Completion |
| --- | --- | --- |
| Access token in client memory | Only while needed for API calls or until `exp`. | Drop references and avoid writing to storage/logs. |
| JWT access token at resource server | Usually no need to store raw token after request ends. | Clear from memory/request context; retain only aggregate metrics. |
| Opaque access token state | Until expiry plus short window for cleanup, introspection consistency, or minimal audit. | Mark expired, then delete record per policy. |
| Active refresh token | Until expiry, revocation, or end of grant/family. | Revoke at AS and delete client-side credential per process. |
| Consumed refresh token | Retain fingerprint/status long enough for reuse detection and investigation. | Delete or reduce identifiability once detection window ends. |
| ID token | While needed to complete login/session bootstrap per architecture. | Never use as API credential; purge from unnecessary storage. |
| Introspection cache | Short TTL, never exceeding revocation policy bounds or token expiry. | Evict; never use stale `active` results. |
| Tokens in logs/traces | Never log raw tokens by default. | Redact at source; if accidentally logged, handle per incident and log retention. |
| Security audit events | Per investigation, audit, and legal mandates. | Keep minimal fields; delete/anonymize at end of retention. |
| Backup metadata | Per RPO/RTO, backup cycles, and retention mandates. | Delete per retention lock; ensure restores do not resurrect revoked tokens. |

This table is a starting point, not a universal default config. Systems requiring refresh token reuse detection may retain consumed token fingerprints longer than access token lifetimes. Conversely, there is no reason to retain raw bearer tokens in logs for the duration of audit retention.

### 5.1. Defining the Start Trigger

Retention must have an unambiguous start milestone. Depending on the data, the trigger may be:

- `issued_at`: token was issued.
- `expires_at`: token became invalid.
- `revoked_at`: grant/family was revoked.
- `last_used_at`: last usage timestamp.
- `session_ended_at`: session terminated.
- `incident_closed_at`: incident/investigation closed.
- `backup_created_at`: backup snapshot created.

Do not use `created_at` for every data type if purpose requires measuring from another event. For instance, audit retention for investigations may start when an event occurs or a case closes per policy, whereas cache retention must tie to expiry/revocation.

### 5.2. Absolute Lifetime and Idle Lifetime

Refresh tokens should enforce both absolute lifetimes and idle lifetimes where policy requires. Rotation must never inadvertently extend a family infinitely simply because a token is used regularly. Each successor token must inherit the grant/family's maximum ceiling and never exceed initial permissions.

## 6. Policies by Token Type

### 6.1. Access Tokens

Access tokens should have lifetimes suited to API sensitivity, revocation capability, and client experience. With JWTs, resource servers verify signatures and claims; raw JWTs do not need to be retained after request handling. With opaque tokens, the authorization server needs state for introspection, yet records can be purged after expiry and the needed operational window.

Controls:

- Keep access tokens in memory for the shortest feasible duration.
- Never store in URLs, query strings, browser history, or logs.
- Never write tokens into business databases merely for debugging convenience.
- Use narrow scopes and audiences to bound impact if leaked.
- Choose expiry based on latency, refresh capability, revocation, and sensitivity.
- When revoked, update introspection/caches/denylists within the committed detection bound.

### 6.2. Refresh Tokens

Refresh tokens are generally longer-lived credentials than access tokens and require strict protection. Keep them only at components genuinely needing to call the token endpoint. For web apps with backends, a BFF typically keeps refresh tokens server-side and issues session cookies to browsers.

- Authorization servers can store hashes/fingerprints alongside family, client, grant, and expiry state.
- Backend clients needing recoverable tokens to refresh should store ciphertext via AEAD with keys managed in KMS/HSM.
- Mobile apps use OS secure storage.
- Browsers should not keep long-lived refresh tokens in `localStorage` if a BFF architecture is viable.
- Apply rotation/reuse detection or sender-constrained tokens per threat model.
- Delete client-side credentials upon logout, revocation, offboarding, or family compromise.

When a refresh token is consumed, do not erase all traces immediately if the authorization server needs fingerprints/status to detect reuse. Retain minimal metadata for the detection window, never raw tokens.

### 6.3. ID Tokens

ID tokens are assertions for OIDC clients, not access tokens for calling APIs. Clients only need to retain them for the duration and scope needed to verify login or establish sessions per architecture. Avoid copying full ID tokens into logs or analytics. If an application needs only a subject reference and approved claims, store those minimal fields rather than the full token.

### 6.4. Opaque Tokens and JWTs

Opaque tokens typically require server-side state/introspection; JWTs can carry self-contained claims verified by signature. This difference shapes metadata retention:

- For opaque tokens, retain fingerprints and status needed for introspection/revocation, then purge once the needed window ends.
- For JWTs, avoid storing raw tokens; if pre-`exp` revocation is required, retain minimal denylists or grant states with appropriate TTLs.
- Never assume JWTs need no retention policy simply because resource servers are stateless.
- Never retain denylists indefinitely once tokens expire and can no longer be accepted; purge based on time plus clock skew and relevant policies.

## 7. Minimizing Data in Logs, Traces, and Metrics

Logging is one of the primary places tokens survive longer than intended. HTTP access logs, reverse proxies, API gateways, exception trackers, APM agents, and debug logs can capture URLs, headers, or bodies containing tokens.

### 7.1. Never Log Bearer Secrets

Never log:

- `Authorization: Bearer ...` or raw access/refresh tokens.
- Token endpoint bodies containing `refresh_token`, `access_token`, `id_token`, or authorization codes.
- Client secrets, private keys, HMAC secrets, PKCE verifiers.
- Full JWT payloads containing personal claims or access permissions.

Redact where data enters logging pipelines, not only via dashboard filtering rules. Inspect reverse proxies, gateways, web servers, framework security filters, HTTP client wire logging, APM agents, and error reporting SDKs.

### 7.2. Keep Audit Events Minimal

Replace raw tokens with internal identifiers or structured events:

```json
{
  "event": "refresh_token.revoked",
  "client_alias": "web-bff",
  "token_family_ref": "family-ref-opaque",
  "reason": "user_logout",
  "occurred_at": "2026-11-23T10:00:00Z",
  "request_ref": "correlation-ref"
}
```

The example above illustrates structure only. `token_family_ref` and `request_ref` still require protection because they can link to profiles or other events. Never attach raw tokens or raw token hashes to logs merely for lookup convenience.

### 7.3. Keep Personal Identifiers Out of Metrics

Metrics should use bounded labels such as `outcome=active|inactive|error`, `client_type=web|mobile|service`, `issuer=primary|partner`, or `reason=user_logout|admin_revoke|reuse_detected`. Never use `sub`, email, arbitrary tenant IDs, `jti`, token hashes, session IDs, or request IDs as labels. High cardinality raises cost and makes linked data hard to govern.

## 8. Caches and Active Metadata Lifetimes

Caching introspection improves performance yet lengthens the window during which resource servers rely on stale results. TTLs must align with revocation detection commitments.

For instance, if policy requires revoked tokens to be detected within 60 seconds, active caches must not live for 10 minutes. Set TTLs lower than that ceiling to budget for network, clock skew, and propagation.

Rules:

- Active cache TTLs must not exceed `exp` or revocation policy limits.
- Use shorter TTLs for sensitive tokens or operations.
- Trigger cache invalidation upon receiving trusted revocation events.
- Never cache timeouts or network errors as `active=true`.
- Negative caches for inactive tokens also need dedicated TTLs and bounds.
- When issuers, keys, or policies change, define which cache entries must be invalidated.

Cache keys can rely on internal token fingerprints, yet never emit fingerprints into logs/metrics. When caches store claims, keep only fields needed for authorization decisions with bounded lifetimes.

## 9. Expired Data Deletion Workflow

A cleanup job requires explicit scope, predicates, and behavior. Never simply execute `DELETE WHERE expires_at < now()` if records still relate to families, audits, reuse detection, or legal holds.

### Step 1 — Classify Before Deleting

Separate data by state and purpose:

- Active tokens: retain until expiry/revocation per policy.
- Consumed tokens: retain fingerprint/status across the reuse detection window.
- Revoked tokens: retain minimal metadata as needed for auditing and propagation.
- Expired tokens: retain short-term metadata if needed for delayed requests, clock skew, or reporting; then purge.
- Audit events: follow a separate retention schedule.
- Legal holds / incident holds: place under approved exception scope with review dates and owners.

### Step 2 — Bounded Batch Deletion

- Run small batches to avoid table locks or heavy load spikes.
- Index expiry/status/retention date columns.
- Partition by time to drop expired partitions quickly if the data model allows.
- Log expected row counts, deleted row counts, duration, and per-batch errors.
- Use appropriate transactions and idempotent retry handling.
- Never delete a token family while active tokens or unprocessed events remain.

### Step 3 — Propagate Deletion

Delete or invalidate across related layers:

- Primary databases and read replicas per replication mechanisms.
- Distributed caches, local caches, and in-memory caches.
- Search indexes, data warehouses, analytics exports, and reporting tables.
- Logs, traces, and error trackers per retention/redaction processes.
- Client credential stores and devices where management channels exist.
- Backups upon retention expiry; for immutable backups, track lock expiration and never restore snapshots containing expired-retention data into production without replaying deletion/revocation state.

### Step 4 — Verify and Audit

After cleanup, verify remaining counts by status and scope. Save aggregated results, job version, timestamp, policy version, deleted/retained counts, and retention reasons. Never include raw tokens in cleanup reports.

## 10. Backups, Restores, and Data Deletion

Backups can retain data after primary records are deleted. Therefore, retention schedules must clarify:

- How long backups are retained and who can read/restore them.
- Whether backups carry immutable retention or legal holds.
- Upon restore, how revocation/deletion events occurring after the snapshot are reapplied.
- Upon backup retention expiry, the procedure for deleting objects, replicas, snapshots, and key material.
- When early deletion is required under valid requests, whether selective deletion, crypto-erasure, or waiting for backup expiry applies under policy/law.

Never claim data is completely deleted while it remains in immutable backups. Record status accurately: primary deleted, caches invalidated, backups still within retention with a specific expiration date. On restore, prevent revoked or deleted tokens/data from returning to life; replay tombstones/revocation events or apply broader revocation if state cannot be verified.

Cryptographic erasure can help when data is encrypted with a dedicated key destroyed under control, rendering ciphertext undecryptable. However, verify whether key copies/backups exist, whether the key is shared with other data, and whether the method satisfies applicable deletion mandates. Destroying a shared key can destroy valid out-of-scope data.

## 11. Exceptions: Legal Holds, Investigations, and Preservation Mandates

Data may need to be preserved beyond normal retention—such as for incident investigations, disputes, regulatory requests, or contractual/legal obligations. Exceptions must be governed:

1. Define the exact data scope and preservation purpose.
2. Document the approver, basis, start date, and review date.
3. Retain only needed fields; prefer token IDs/family references and events over raw bearer tokens.
4. Separate legal hold access from routine operational access.
5. Encrypt and audit all accesses and exports.
6. Review periodically whether the preservation basis remains valid.
7. Delete or anonymize immediately once the hold ends and no valid purpose remains.

Legal holds are never an excuse to disable all cleanup jobs or retain all user tokens. Exceptions must have tight boundaries and must never restore revoked tokens to valid status.

## 12. Accountability and Compliance Controls

Clear accountability ensures retention policies are enforced:

| Role | Responsibility |
| --- | --- |
| Product/service owner | Define purpose, data types, and business needs. |
| Security architect | Evaluate token risk, expiry, revocation, caching, and storage. |
| Privacy/legal/compliance owner | Map applicable obligations, retention periods, and exceptions. |
| Platform/data owner | Implement TTLs, cleanup, backup lifecycles, and deletion propagation. |
| SRE/operations | Monitor jobs, alerts, RPO/RTO, and handle deletion/restore failures. |
| Auditor/security assurance | Inspect evidence, access controls, exceptions, and drill results. |

Every dataset requires an owner, purpose, classification, retention start event, retention period, deletion method, backup policy, and evidence location. Never let retention limits exist solely on paper without enforcing configs or cleanup jobs.

## 13. Testing Data Minimization and Retention

Tests must prove both that excess data is not collected and that data is deleted on time.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| RET-01 | Successful API request with bearer token. | Access logs contain no raw Authorization header. |
| RET-02 | Token endpoint returns new refresh token. | HTTP wire logs, traces, and error trackers contain no token response secrets. |
| RET-03 | JWT contains personal claims. | Raw JWT/payload not stored in analytics without approved purpose. |
| RET-04 | Access token expires. | Token no longer accepted; caches/metadata cleaned up per retention. |
| RET-05 | Refresh token revoked. | Client credentials deleted per policy; AS retains minimal metadata for detection/audit. |
| RET-06 | Refresh token consumed. | Fingerprint/status retained for reuse detection window, then purged. |
| RET-07 | Active introspection cache TTL expires. | Cache entry evicted; next request re-checks authoritative state. |
| RET-08 | Token revoked while cache active. | Invalidation/TTL meets committed revocation bounds. |
| RET-09 | Cleanup job runs repeatedly. | Idempotent job; does not erroneously delete active records or active families. |
| RET-10 | Record under legal hold. | Cleanup skips exact approved scope and records audit. |
| RET-11 | Legal hold released. | Data re-enters normal cleanup schedule. |
| RET-12 | Database replicas and caches. | Deletions/revocations propagate within SLA. |
| RET-13 | Backup contains old metadata. | Retention enforced; restore replays tombstones/revocation events. |
| RET-14 | Snapshot restored from before token revocation. | Token does not resurrect; newer state reapplied. |
| RET-15 | Inspect metric labels. | No tokens, hashes, subjects, tenants, or request IDs. |
| RET-16 | Inspect traces/APM. | No Authorization headers, token bodies, or sensitive claims. |
| RET-17 | Valid data deletion request. | Deleted within scope, with backup retention status and expiry date documented. |
| RET-18 | Token expired while audit event remains in retention. | Minimal event retained; bearer token not kept for audit purposes. |

Test using recognizable synthetic fixture values, then search logs, traces, databases, caches, and exports to confirm zero unexpected copies exist. Test data must be synthetic; never use production tokens to test redaction.

## 14. Implementation Checklist

- [ ] Maintain an inventory of tokens, metadata, caches, logs, traces, backups, and client storage.
- [ ] Assign purpose, owner, classification, and retention period to every data type.
- [ ] Distinguish token expiry from data retention.
- [ ] Never store raw access tokens in logs, URLs, or business databases.
- [ ] Keep refresh tokens only at components needing them, protected in appropriate storage.
- [ ] Keep ID tokens only within the scope needed by OIDC clients.
- [ ] Retain opaque token fingerprints/status long enough for introspection, revocation, and reuse detection, then purge.
- [ ] Align cache TTLs with expiry and revocation SLAs.
- [ ] Ensure cleanup jobs support batching, idempotency, legal holds, and auditing.
- [ ] Propagate deletions across replicas, caches, analytics, logs, and backups per policy.
- [ ] Ensure restores do not resurrect revoked/deleted tokens, grants, or metadata.
- [ ] Retention exceptions require approval, scope, and review dates.
- [ ] Keep raw bearer secrets and unnecessary data out of metrics/traces/audits.
- [ ] Test redaction, expiry, cleanup, backups, restores, and deletion requests.
- [ ] Maintain operating evidence proving retention policy enforcement.

**Key Takeaway:** Token expiration only ends token usability under policy; it does not erase copies lingering in logs, caches, backups, or client storage. Define explicit purposes and lifespans for every data category, retain only minimal metadata needed for revocation/auditing, and automatically delete or anonymize once the purpose ends.

## Reference Materials

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and token status handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active status and token metadata for resource servers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens, rotation, and replay detection.
- [GDPR — Regulation (EU) 2016/679, Article 5](https://eur-lex.europa.eu/eli/reg/2016/679/oj): principles of data minimisation and storage limitation when GDPR applies.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework): managing privacy risks and purpose-bound data governance.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): minimizing sensitive data in logs and protecting logs.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storage, access, rotation, and secret lifecycles.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): protecting stored data and key management.
