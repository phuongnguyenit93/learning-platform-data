# Token Metadata Retention

> **Chapter:** Compliance  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Secure token lifecycle management in authentication and authorization; distinguishing JWTs, opaque tokens, access tokens, refresh tokens, and OAuth 2.0/OIDC; controlling claims, scope, audience, storage, revocation, and preventing token theft or replay.

## Learning Objectives

After this lesson, learners can:

1. Explain **token metadata retention** and distinguish token lifetime from the retention period of related metadata.
2. Identify the metadata that must be retained for operations, revocation, replay protection, auditing, and compliance proof.
3. Classify sensitive data, identifying data, and technical data to apply appropriate retention periods.
4. Design retention policies based on purpose, token lifecycle, risk level, and applicable legal/contractual requirements.
5. Manage metadata for JWTs, opaque access tokens, refresh token families, token revocation, and token exchange.
6. Test TTL, data deletion, backups, legal holds, access controls, pseudonymization, and traceability without storing raw tokens.

## 1. What Is Token Metadata Retention?

**Token metadata** is data describing a token or token-related events, used to manage lifecycle, verify state, investigate incidents, and prove security decisions. **Retention** is how long and how that data is kept, stored, archived, deleted, or anonymized after its purpose ends.

For example, an Authorization Server issues a refresh token to an application. The system may need to keep metadata to know which client and subject the token belongs to, when it was issued, when it expires, whether it has been revoked, and which token is next in the same family. This information helps detect reuse or process revocation. However, the system does not need to store raw refresh tokens in logs to achieve that goal.

Three lifecycles must be distinguished:

- **Token lifetime:** how long a credential is permitted to be used—for example, an access token expiring after a short period.
- **Metadata retention:** how long records describing a token are kept to verify state, support revocation, investigate, and audit.
- **Audit retention:** how long evidence of security events, authorization decisions, revocations, or data access is kept.

These three periods can differ. Token expiration does not mean metadata must be deleted immediately; conversely, audit needs are not a reason to keep raw tokens indefinitely.

~~~mermaid
flowchart LR
    A["Token issued"] --> B["Active token<br/>metadata needed for validation/revocation"]
    B --> C["Token expired or revoked"]
    C --> D["Metadata moves to<br/>post-validity retention"]
    D --> E["Retention purpose ends"]
    E --> F["Delete / aggregate / anonymize"]
    G["Audit event"] --> H["Separate retention by<br/>purpose and obligations"]
~~~

**Principle:** Store only the metadata necessary for a defined purpose, for the necessary duration, with appropriate access controls and deletion mechanisms. Do not turn token stores, logs, or backups into repositories of bearer credentials.

## 2. Distinguishing Tokens, Metadata, and Audit Events

| Category | Examples | Purpose | Risk |
|---|---|---|---|
| Raw credential | JWT access token, opaque token, refresh token, client assertion | Prove access rights | Anyone who obtains it can use the credential |
| Token metadata | token ID/hash, issuer, client ID, subject reference, audience, scope, issued_at, expires_at, status | Manage state and lifecycle | Can reveal identity, permissions, or system relationships |
| Authorization context | tenant, actor, grant, consent reference, resource | Interpret permission scope | Can expose personal data and tenant relationships |
| Audit event | token issued, exchanged, revoked, introspection denied | Investigate and prove actions | Can build long-term activity profiles |
| Operational telemetry | token counts, latency, validation errors | Monitor system health | High cardinality or identifying labels cause leakage |

Raw credentials must be protected under stricter requirements than metadata. If opaque tokens must be stored for later server verification, store a hash or appropriate verifier rather than a directly usable token value. For refresh token rotation, design a dedicated token store with encryption, access control, and constant-time/secure comparison.

Metadata can still be sensitive data. For instance, subject, client ID, tenant ID, audience, or scope can reveal which organization a user belongs to, which applications are active, or what permissions they hold. Therefore, never assume metadata is public data.

## 3. Metadata Typically Requiring Management

Depending on architecture, a token metadata record may include:

| Field | Meaning | Notes |
|---|---|---|
| token_reference | Internal ID or hash identifying the token | Do not use raw token as lookup key |
| token_type | access_token, refresh_token, or other type | Distinguish token type and purpose |
| token_format | jwt or opaque | Select appropriate status check workflow |
| issuer | Issuing Authorization Server | Prefer issuer alias when logging |
| client_id | Authenticated OAuth client | Can be mapped to client alias |
| subject_reference | Principal represented by the token | Pseudonymize if possible |
| audience/resource | Permitted receiving Resource Server | Keep only necessary identifiers |
| scope/permissions | Granted permissions | Avoid storing unnecessary claims |
| issued_at | Issuance timestamp | Supports lifecycle and investigation |
| expires_at | Expiration timestamp | Used to compute cleanup time |
| status | active, revoked, expired, consumed | Must have consistent semantics |
| revoked_at | Revocation timestamp | Present only when token is revoked |
| revoke_reason | Standardized reason | Do not record raw exceptions/requests |
| parent/family reference | Links refresh token rotation | Do not store raw parent/child credentials |
| actor/client context | Related service or actor | Distinguish subject and actor |
| created_at/updated_at | Metadata update timestamps | Synchronize clocks and timezones |
| policy_version | Token issuance policy version | Useful when investigating past decisions |

Not every system needs all fields. With offline-verified JWTs, a resource server may not store individual tokens. With opaque tokens, the Authorization Server typically manages token state and introspection metadata. With refresh tokens, the server typically needs state, family, reuse detection, and rotation relationships.

### Avoid Overly Broad Storage Schemas

Do not copy the entire JWT payload into a JSON column just for debugging convenience. Claims may contain emails, names, groups, tenants, permissions, identifying data, or private data. Identify the specific fields needed for validation, revocation, or auditing and store only those fields.

If a policy snapshot is needed to reconstruct a token issuance decision, store the policy version or a minimized decision record rather than storing full tokens or claims by default.

## 4. Retention by Token Type

### 4.1. JWT Access Token

JWTs typically carry expiration in the **exp** claim. Resource servers can verify the signature and claims without looking up per-token state. Therefore:

- Do not store raw JWTs in a database solely for signature verification.
- Issuance metadata may be stored at the Authorization Server if needed for auditing or revocation.
- If using a denylist by **jti**, retain entries only long enough until the token can no longer be accepted.
- If using token version or session state, retention must meet revocation objectives.
- Metadata about signing keys/`kid` and issuers has a lifecycle separate from individual tokens.

A JWT expires at `exp`, but logs of issuance/revocation events may be kept longer under a separate retention policy. Do not extend token `exp` merely to satisfy audit needs.

### 4.2. Opaque Access Token

Opaque tokens typically reference state stored at the Authorization Server or token store. Metadata may need to exist while the token is active plus a post-validity window to:

- Determine whether the token was revoked or expired.
- Serve introspection during the period when the system may still receive in-flight/old requests.
- Detect reuse after revocation.
- Support auditing and incident reconciliation.

Once the required period expires, token records can be purged or converted to non-identifying aggregated data. Do not retain active records indefinitely simply because no cleanup job exists.

### 4.3. Refresh Token

Refresh tokens generally carry higher risk than access tokens because they can mint new access tokens. With rotating refresh tokens:

- Each successful use can issue a successor token and invalidate the prior token.
- Metadata must track the family/chain, consumed/revoked state, and usage timestamps.
- Reuse of an old token can signal credential theft.
- Family data must be kept long enough to detect reuse within the family's lifetime and policy window.
- When a family is revoked, member tokens must no longer be accepted according to Authorization Server semantics.

Do not store raw refresh tokens in logs, audit events, or analytics. If incoming tokens must be verified, use a hash/verifier suitable for the design and protect the data store.

### 4.4. ID Token and Session Metadata

OIDC ID tokens primarily serve OIDC clients and login authentication info. Do not use ID tokens in place of access tokens for APIs. Session metadata, nonce, authentication time, and session references may require separate retention to support logout, session management, or auditing. Do not copy full ID tokens into logs.

## 5. Defining Retention by Purpose

Do not set a single retention period for all metadata. First define the storage purpose.

| Purpose | Required Metadata | End Condition |
|---|---|---|
| Active token verification | Token reference, status, exp, revoke state | Token can no longer be accepted and check window has elapsed |
| Revocation | Token reference/`jti` or session/family reference, status | Token is no longer valid and denylist is no longer needed |
| Refresh token reuse detection | Family reference, token generation, consumed/revoked state, timestamps | Lifetime and reuse detection window per policy have elapsed |
| Token issuance audit | Issuer/client/subject reference, time, grant, outcome | Approved audit retention period ends |
| Incident investigation | Reason code, trace/request reference, minimal token metadata | Investigation/security retention period ends |
| Operational metrics | Counts, latency, outcomes with low-cardinality labels | Per metrics/monitoring cycle |
| Compliance reporting | Aggregated data, policy version, control evidence | Per legal/contractual requirements and reporting purpose |

Retention must derive from purpose, applicable legal/contractual obligations, and risk. Do not assign an arbitrary universal day count across all organizations. Retention periods must be approved by data owners, security, privacy/legal, and operations within the actual context.

### One Way to Build a Retention Schedule

For each data category, document:

1. **Data owner:** who is accountable?
2. **Purpose:** why is the data kept?
3. **Data fields:** which exact fields are stored?
4. **Start event:** does the retention clock start at issuance, expiration, revocation, or incident closure?
5. **Retention period:** the approved duration.
6. **Storage locations:** primary database, replicas, caches, logs, SIEM, backups, data lakes.
7. **Access roles:** who can read, export, or delete?
8. **Deletion method:** hard delete, purge, cryptographic erase, or aggregation.
9. **Exceptions:** legal hold, incident hold, or mandatory storage obligations.
10. **Evidence:** cleanup job logs, verification results, and audit trails.

## 6. Example Retention Schedule

The table below is a structural template for an organization to populate according to its policies; concrete duration values should not be inferred from this example.

| Data | Start Trigger | Approved Duration | Post-Expiry Action |
|---|---|---|---|
| Active opaque access token metadata | issued_at | Per `exp` and revocation/introspection window | Purge or minimal archive |
| JWT denylist entry | revoked_at | Until token can no longer be accepted | Delete entry |
| Refresh token family metadata | family created/revoked | Per family lifetime and reuse detection policy | Purge/aggregate |
| Token issuance audit | event timestamp | Per audit schedule | Archive or delete |
| Security incident evidence | incident closure or policy milestone | Per incident/legal schedule | Legal review, archive, or delete |
| Subject pseudonym mapping | mapping created | Per correlation purpose | Delete mapping/key per policy |
| Metrics aggregate | observation window | Per monitoring schedule | Downsample or delete |
| Backups containing token metadata | backup creation | Per backup lifecycle | Expire backup or cryptographic erase |

**Note:** A revoked token record may need to remain in the denylist until the token's `exp` passes. Deleting the entry too early can cause resource servers to accept an unexpired token again. Conversely, keeping denylists forever creates unnecessary data and increases cost.

## 7. Designing TTL and Cleanup for Metadata

Metadata may be stored in relational databases, key-value stores, caches, or dedicated token services. Distinguish logical TTL from physical data deletion.

### Logical TTL

A record may include:

- **expires_at:** when the token becomes invalid.
- **purge_after:** earliest timestamp when metadata deletion is permitted by policy.
- **revoked_at:** revocation timestamp.
- **status:** current state.

Example rules:

~~~text
if token is active:
    keep metadata while token may be accepted

if token is revoked:
    keep revocation evidence until token can no longer be accepted
    and the required security window has passed

if retention deadline has passed:
    purge or aggregate metadata
    unless a documented hold applies
~~~

### Illustrative SQL

~~~sql
CREATE TABLE token_metadata (
    token_ref_hash   VARCHAR(128) PRIMARY KEY,
    issuer_alias     VARCHAR(80) NOT NULL,
    client_alias     VARCHAR(100),
    subject_ref      VARCHAR(128),
    audience_alias   VARCHAR(100),
    token_type       VARCHAR(32) NOT NULL,
    token_status     VARCHAR(24) NOT NULL,
    issued_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at       TIMESTAMP WITH TIME ZONE,
    purge_after      TIMESTAMP WITH TIME ZONE NOT NULL,
    policy_version   VARCHAR(40) NOT NULL
);
~~~

The table above is only a minimal metadata example. `token_ref_hash` must be generated from a token reference using an appropriate mechanism; do not store raw tokens in the primary key. Aliases and `subject_ref` should be pseudonymized/allowlisted per policy. Avoid storing sensitive scopes or claims without a specific need.

A cleanup job can run periodically:

~~~sql
DELETE FROM token_metadata
WHERE purge_after < CURRENT_TIMESTAMP
  AND token_status IN ('expired', 'revoked', 'consumed');
~~~

This is a simplified example. Production needs to handle batch sizes, indexing, lock contention, transaction duration, partitioning, replica lag, audit evidence, and legal holds. If the table has foreign keys or token family relationships, delete in order or under a tested cascade policy. Never delete records under an active hold.

### Cache TTL Differs from Database Retention

Token/introspection caches may need short TTLs to reduce latency. Cache TTLs do not replace database/audit retention policies. Upon revocation, provide cache invalidation or bound staleness according to security requirements.

## 8. Revocation and Metadata Retention Time

OAuth 2.0 Token Revocation (RFC 7009) lets clients request token revocation via a revocation endpoint. Token status and how resource servers learn about revocation depend on token type and architecture.

### Self-Contained JWT

If resource servers verify JWTs offline, revoking a token at the Authorization Server does not automatically inform every resource server that the token is revoked. Common designs use:

- Short token lifetimes.
- Denylists by `jti` or token reference.
- Token introspection instead of purely offline verification.
- Session/token version checks.
- Key rotation in compromise scenarios within an appropriate scope.

If using a denylist, metadata must be kept until the JWT can no longer be accepted. For example, if a token is revoked while still within its validity period, deleting the denylist entry before `exp` could allow the token to be accepted again by resource servers with caches or no other state.

### Opaque Token

Opaque tokens typically have centralized state. Introspection (RFC 7662) can return `active=false` after revocation, though caching at resource servers can delay enforcement. Retention must account for introspection cache TTL, retries, replicas, and propagation time.

### Refresh Token Family

When refresh token reuse is detected, the server may revoke the token family or session per policy. Family metadata must persist long enough to distinguish an old replayed token from an unrelated token. Do not delete generation history immediately upon issuing a new token if reuse detection relies on that history.

## 9. Metadata and Replay Protection

Metadata can assist replay detection, though it does not prevent replay on its own. Common mechanisms include:

- **jti:** unique JWT ID usable for lookups or detecting duplicate tokens per profile.
- **Refresh token family:** detecting reuse of old refresh tokens.
- **Nonce/replay cache:** storing nonces or request identifiers for a short window if required by the protocol.
- **DPoP proof metadata:** tracking proof identifier/`jti` and timestamp to detect proof replay per profile.
- **mTLS certificate binding:** verifying tokens bound to client certificates; do not merely store a thumbprint while skipping actual certificate verification.

### How Long Should Replay Metadata Be Retained?

Replay cache retention usually ties to the protocol's **replay acceptance window** and clock skew. Deleting a nonce/`jti` too early allows a proof/token to be replayed while still valid. Keeping it too long bloats the cache unnecessarily.

Determine:

- How long is the proof/token lifetime?
- How much clock skew is permitted?
- Can legitimate requests be retried?
- Does replay detection need to distinguish idempotent retries?
- Do nodes share a replay store or synchronize state?
- When the store is unavailable, does the system fail closed or apply what fallback mode?

Do not use raw access tokens as replay keys. Use an appropriate identifier or hash with a TTL and namespace by issuer/client/protocol.

## 10. Pseudonymization and Metadata Minimization

Fields such as subject, tenant, or client ID can be transformed to reduce direct identifiability.

### Pseudonymization

A subject reference can be derived using HMAC-SHA-256:

~~~text
subject_ref = HMAC-SHA-256(
    dedicated_key,
    purpose + environment + issuer + tenant + subject
)
~~~

This enables correlation within the designed scope without recording raw subjects. The HMAC key must be managed separately with versioning, rotation, and least-privilege access. Pseudonymization is not anonymization; `subject_ref` can still link activities and must be protected.

### Field-Level Minimization

| Field | Minimization Technique |
|---|---|
| issuer | Alias from allowlist |
| client_id | Client alias or client class |
| subject | HMAC reference or subject category |
| tenant_id | Tenant alias/pseudonymous reference |
| audience | Resource alias |
| scope | Store only needed scopes or scope summary |
| jti | Hash/reference if correlation is required |
| timestamps | Precision appropriate to purpose |
| IP address | Truncate/pseudonymize if full IP is unnecessary |
| user-agent | Store only required type/version if sufficient |

Do not pseudonymize in a way that breaks security objectives. For example, if tokens must be revoked by `jti`, the server needs a stable comparable identifier; a consistently computed hash/reference can be stored. Check how collisions and key rotation affect lookups.

## 11. Audit Retention vs. Operational Retention

Do not use a single stream for every need.

### Operational Logs

Used for operations and troubleshooting:

- Token validation, introspection, and token exchange errors.
- Response times, outcomes, reason codes.
- Issuer/client aliases and subject references per policy.
- Trace IDs, service names, deployment versions.

Operational logs typically require minimal schemas and shorter retention than audits unless other obligations apply.

### Security Audit

Used to reconstruct security actions:

- Who or which actor requested token issuance or revocation?
- Which client was authenticated?
- Which token type, grant type, audience, and scope were issued?
- Which policy decision was applied?
- Which event triggered revocation, reuse detection, or access denial?
- Who viewed or exported sensitive metadata?

Audit records require integrity, access control, time synchronization, and retention per approved policy.

### Compliance Evidence

Compliance evidence can include policy versions, retention configurations, cleanup results, access reviews, and periodic tests. Raw tokens are not needed to prove that retention policies are enforced. Minimized evidence, hash manifests, or summary reports can be stored as required.

## 12. Legal Holds, Incident Holds, and Retention Exceptions

In certain situations, data that would otherwise expire must be preserved for incident investigation, dispute resolution, or legal/contractual obligations. This is a controlled exception, not a reason to disable cleanup across the entire system.

A hold requires:

- Authorized person/department approval.
- Specific purpose and data scope.
- Start timestamp and accountable owner.
- Affected systems and copies.
- Restricted access and auditing of reads/exports.
- Review date and release conditions.
- Deletion workflow once the hold ends and no other purpose remains.

Do not assume all token data must be retained indefinitely just in case disputes arise. Legal hold decisions must follow the organization's legal/privacy procedures and actual scope of obligations.

## 13. Data Deletion, Backups, and Replicas

A `DELETE` statement in the primary database does not mean data has disappeared everywhere. Metadata can persist in:

- Read replicas or lagging replicas.
- Caches, search indexes, and materialized views.
- Log aggregation/SIEM systems.
- Data lakes, warehouses, and export files.
- Backups, snapshots, and archives.
- Crash dumps, support bundles, or temporary files.
- Replication streams and dead-letter queues.

### Designing a Deletion Workflow

1. Identify token metadata records and all replicas per the data inventory.
2. Check for legal/incident holds.
3. Delete or anonymize at the primary source per policy.
4. Invalidate caches and remove search indexes/derived data.
5. Ensure backup copies expire on schedule or use cryptographic erase if supported by the architecture.
6. Record deletion events without raw tokens/PII.
7. Verify via restricted-access checks without recreating deleted data.
8. Retain deletion evidence per compliance evidence retention.

If backups do not support per-record deletion, the policy must specify backup retention periods, restore restrictions, procedures to reapply deletion tombstones after restore, and how expired data is prevented from returning to production.

### Cryptographic Erase

If data is encrypted with a data encryption key dedicated to a tenant or data group, destroying the key can render the data undecryptable. This is meaningful only if all ciphertext copies depend on that key and no plaintext or key copies exist elsewhere. Do not treat cryptographic erase as an automatic guarantee if the key management architecture has not been verified.

## 14. Java Example for Managing Purge Deadlines

A function calculating a purge deadline should rely on configured retention policies rather than hardcoding one shared duration for all tokens:

~~~java
import java.time.Instant;
import java.time.Duration;

public record TokenRetentionPolicy(
        Duration postExpiryWindow,
        Duration auditRetention
) {
    public Instant purgeAfter(Instant tokenExpiry) {
        return tokenExpiry.plus(postExpiryWindow);
    }
}
~~~

This example only illustrates the calculation. Real policies must distinguish operational metadata, denylists, refresh families, and audit events. For revoked tokens, the purge time may need to be based on `max(exp, revoked_at + security_window)` plus approved retention.

Do not let services choose retention based on client-supplied data. Policy configuration must have versioning, ownership, and change auditing. Handle timestamps in UTC and synchronize clocks to avoid premature purging.

### Illustrative General Rule

~~~text
purge_after =
    max(
        token_expiry,
        revoked_at + required_revocation_window,
        family_reuse_detection_until
    )
    + approved_metadata_retention
~~~

This is an illustrative model, not a formula applicable to every system. Keep only milestones relevant to the record type; do not arbitrarily add durations if policy defines an absolute deadline.

## 15. Testing Retention Policies

Retention must be tested as a security and compliance control, not merely a database cleanup job.

| Test Case | Setup | Expected Result |
|---|---|---|
| Active token | `expires_at` in the future | Metadata is not purged |
| Recently expired token | `purge_after` not yet reached | Metadata retained per policy |
| Expired token past retention | `purge_after` has passed | Record purged/aggregated |
| Revoked token still in replayable window | Denylist/revocation metadata still needed | Not deleted early |
| JWT `jti` denylist | Token still before `exp` | Entry still blocks token |
| Refresh family with consumed old token | Within reuse detection window | Family metadata retained |
| Refresh family past retention | No active holds | Metadata deleted per policy |
| Legal hold active | `purge_after` has passed | Record retained strictly within hold scope |
| Legal hold released | No remaining retention purpose | Record enters cleanup |
| Backup restore | Deletion tombstones present | Past-retention data does not return to active store |
| Stale cache | Token revoked | Cache invalidated within SLA |
| Replica lag | Record purged on primary | No out-of-policy active copy created |
| Subject pseudonym rotation | New key version | Lookup/correlation per policy without falling back to raw subject |
| Access review | Unauthorized user | Cannot read/export sensitive metadata |
| Log redaction | Issue/revoke token | No raw token, secret, or Authorization header |
| Job failure mid-batch | Cleanup stops partway | Idempotent retry with no missed records |
| Clock skew | Node time skewed within bounds | No premature purge before deadline |
| Duplicate events | Duplicate revoke/expire events | Consistent metadata status with no erroneous side effects |

### What Should Deletion Tests Prove?

- Records no longer exist in active stores.
- Caches/indexes are invalidated.
- Backups follow expiration schedules or restore processes do not resurrect deleted data.
- Deletion events contain no credentials.
- Legal holds are not bypassed by cleanup.
- Jobs can rerun safely after failures.
- Deleted/retained record counts can be reconciled without exposing record contents.

Do not test record counts alone. Test representative records across storage layers, while avoiding printing raw subjects/tokens in test reports.

## 16. Monitoring and Operational Evidence

Useful metrics include:

- Metadata record counts by status and token type.
- Number of records past `purge_after` awaiting processing.
- Maximum age of expired/revoked records still in the active store.
- Count of refresh token reuse detection events.
- Count of revocation requests and propagation time.
- Cleanup job success/failure, batch duration, and retries.
- Number of records under legal/incident hold.
- Cache invalidation latency.
- Number of restores detecting deletion tombstones requiring application.

Do not put raw subjects, token IDs, or high-cardinality client IDs into metric labels. Use bounded sets such as token type, issuer alias, outcome, environment, and reason code.

### Compliance Reporting

A report can show:

- Retention policy version and approval date.
- Metadata categories in scope.
- Cleanup job success rate.
- Number of overdue records awaiting processing.
- Hold exceptions and owners.
- Access review and deletion test results.
- Open issues and remediation deadlines.

Reports do not need to include raw tokens or subject lists. When specific records must be inspected, use an audited access workflow.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using token `exp` as retention for all data | Audits deleted too early or metadata kept too long | Separate schedules for tokens, metadata, and audits |
| Storing raw JWTs/refresh tokens in logs | Credentials exposed via SIEM or backups | Allowlist metadata, redact before log sinks |
| Deleting denylists immediately upon revocation | Unexpired JWTs can be accepted again | Retain entries until tokens can no longer be accepted |
| Retaining refresh families indefinitely | Data bloat and privacy risk | Purge after lifetime and reuse detection window |
| Deleting only from primary database | Metadata remains in caches, backups, SIEM | Deletion inventory and multi-layer workflow |
| Cleanup ignoring legal holds | Loss of evidence required to be preserved | Hold registry and pre-purge checks |
| Using raw subject as partition/metric label | Leakage and high cardinality | Pseudonymization/aliases and aggregation |
| Not versioning retention policies | Hard to explain why records were kept/deleted | Attach policy version and audit changes |
| Clock skew between nodes | Premature deletion or over-retention | UTC, NTP, and safety margins |
| Non-idempotent cleanup jobs | Missed deletions or retry side effects | Batch transactions and idempotent design |
| Restoring backups without applying deletion tombstones | Deleted data reappears | Reapply deletion policy after restore |
| Legal holds without expiry/review | Exceptions turn into indefinite storage | Owner, review date, and release workflow |

## 18. Practical Scenarios

### Scenario A — Expired JWT Whose Audit Must Be Retained

A JWT access token has passed its `exp`. Resource servers no longer accept it. However, the audit event showing which client and audience received the token and whether it was revoked is still needed for investigation during the approved period.

**Analysis:** Token lifetime has ended, but audit retention serves a separate purpose. Retain the minimal pseudonymized event, not the raw JWT.

### Scenario B — Denylist Deleted Too Early

An unexpired JWT is revoked. The cleanup job deletes the denylist entry immediately after revocation. Resource servers verify offline without other state, so the token can still be accepted.

**Analysis:** Denylist metadata must persist long enough for the token to become invalid across all verifiers. Cleanup must account for `exp`, clock skew, and cache/policy propagation.

### Scenario C — Refresh Token Reuse After Rotation

Refresh token v1 was used to issue v2. An attacker replays v1 while the family is still monitored. If v1 metadata was deleted immediately upon issuing v2, the Authorization Server may fail to recognize reuse.

**Analysis:** Keep family generations/state throughout the reuse detection window. Do not keep raw refresh tokens; use references/hashes and consumed/revoked states.

### Scenario D — Backup Restore Brings Back Data

A metadata record was deleted from the primary database but remained in a snapshot. When the environment is restored, the record reappears and is treated as active.

**Analysis:** Backup restores must apply deletion tombstones or cleanup policies before opening the system to traffic. Never let past-retention records re-enter authentication flows.

### Scenario E — Investigation Requires Raw Subject

The security team needs to find the real subject after detecting token abuse. Operational logs only contain `subject_ref`.

**Analysis:** If mapping is required, use a break-glass/authorized lookup process with justification, approval, auditing, and data minimization. Never enable raw subject logging across all of production by default for investigative convenience.

## 19. Pre-Production Token Metadata Retention Checklist

- Have token lifetime, metadata retention, and audit retention been distinguished?
- Is there an inventory for JWTs, opaque tokens, access tokens, refresh tokens, token families, denylists, and introspection metadata?
- Does each field have a clear purpose, owner, sensitivity, and retention deadline?
- Is storage of raw tokens, refresh tokens, Authorization headers, secrets, and private keys avoided?
- Are subjects/clients/tenants pseudonymized or aliased where possible?
- Are denylists and replay metadata retained long enough that tokens/proofs cannot be re-accepted?
- Do refresh token families retain enough metadata to detect reuse within the policy window?
- Are cleanup jobs idempotent, batch-safe, observable, and legal-hold-aware?
- Are caches, replicas, SIEM, data lakes, and backups included in the deletion inventory?
- Do restores apply deletion tombstones before putting data back into service?
- Are access controls, encryption, search/export auditing, and metadata read-access reviews in place?
- Are clock skew, job retries, cache invalidation, revocation propagation, and backup restores tested?
- Has the retention schedule been approved by security/privacy/legal/data owners per applicable obligations?
- Is there proof of retention enforcement without storing raw credentials?

## 20. Summary

**Token metadata retention** is the management of how long data describing tokens and related events is retained to support state verification, revocation, replay protection, investigation, and auditing. It must be designed specifically for each token type and storage purpose.

JWTs, opaque access tokens, refresh tokens, denylist entries, token families, introspection caches, and audit events have different lifecycles. Metadata serving revocation or replay detection must persist long enough that tokens cannot be re-accepted; audit records may require separate retention. When the purpose ends, data must be deleted, aggregated, or anonymized per policy, including across caches, replicas, archives, and backups.

In OAuth 2.0/OIDC systems, do not store raw access tokens, refresh tokens, client secrets, or private keys in logs for compliance. Prefer token references/hashes, issuer/client aliases, pseudonymized subject references, policy versions, and reason codes. **A sound retention policy retains sufficient evidence and state for security while limiting the lifespan of identifying data and credentials across the entire system.**
