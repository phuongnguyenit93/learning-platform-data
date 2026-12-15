# Auditing key operations

In an OAuth 2.0 / OpenID Connect system, the **Authorization Server (AS)** issues JWT access tokens using a signing key stored in KMS/HSM; **Resource Servers (RS)** such as `orders-api` or `payments-api` use the public verification key to validate signatures and claims. If a midnight burst of anomalous `Sign` operations hits the issuer key, engineers need to know **who** called it, **which key** was used, whether it was **allowed or denied**, whether signing **succeeded or not**, and whether those operations correspond to **legitimate token issuances and grants**.

**Auditing key operations** means recording, protecting, and analyzing verifiable evidence of cryptographic key usage, administration, and state changes. It goes far beyond logging `KMS.Sign succeeded`. A system must correlate **workload identity, key reference/version, operation, authorization decision, outcome, timestamp, correlation IDs, policy version, and OAuth issuance context**, while **never writing private keys, HMAC secrets, raw access/refresh tokens, or sensitive payloads** into logs.

This lesson belongs to the **Key management** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects trust models and lifecycles of JWTs and opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, `iss`/`aud`/`scope` validation, storage, revocation, and defense against token theft/replay. The focus here is **auditing key operations** across AS, RS, OAuth Clients, KMS/HSM, and Secret Managers—not replacing API authorization.

> **Principle:** Record **enough trustworthy metadata to investigate incidents** without turning your logs into a second secret store. `Sign=SUCCESS` only proves the signer signed whatever input it received; it **never proves that input contained valid claims** without correlated evidence of AS client, grant, subject, and scope checks.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **key usage audits**, **key administration audits**, **AS token issuance audits**, **RS token validation audits**, and **business authorization audits**.
2. Enumerate key operations requiring visibility: `Generate`, `Import`, `Sign`, `Verify`, `Encrypt`, `Decrypt`, `Wrap/Unwrap`, `Rotate`, `Disable`, `Destroy`, `Export Attempt`, and `PolicyChange`.
3. Design structured events capturing actor, key reference/version, algorithm, purpose, phase, decision, outcome, timestamps, and correlation.
4. Distinguish **attempt** from **succeeded**, **denied**, **failed**, and **outcome unknown** when requests time out.
5. Correlate KMS `Sign` calls with AS token issuance and OAuth grants without logging raw JWTs, private keys, or credentials.
6. Specify retention, access controls, integrity protection, clock synchronization, and dropped-event detection.
7. Write detection rules for signing spikes, unauthorized decrypt/export attempts, anomalous `Sign` IAM grants, JWKS rotation errors, and cross-tenant access.
8. Apply least-privilege IAM across KMS/HSM, Vault/Secret Manager, OAuth client signers, and RS verifiers.
9. Emit safe audit events in Java/Spring without leaking raw signing inputs or tokens.
10. Build negative tests, forensic correlation, and incident response playbooks for key compromise or audit tampering.

## 2. What is key-operation auditing, and how does it differ from token auditing?

### 2.1. Evidence layers

| Layer | Sample event | Proves | Does NOT prove on its own |
|---|---|---|---|
| **KMS/HSM operation audit** | `SIGN_SUCCEEDED`, keyRef K7, actor AS. | The provider executed the key primitive as observable. | That JWT `scope` matched an approved grant. |
| **Key administration audit** | `KEY_POLICY_UPDATED`, `KEY_DISABLED`. | A permission or key-state change occurred. | That every RS already stopped trusting the old key. |
| **AS token issuance audit** | `ACCESS_TOKEN_ISSUED`, scope/audience/grant. | AS decided to mint a token for client/grant per workflow. | That KMS completed signing unless correlated. |
| **RS token validation audit** | `INVALID_SIGNATURE`, `WRONG_AUDIENCE`. | RS verified and rejected/accepted per its config. | Whether the user legitimately requested that token. |
| **Business authorization audit** | `ORDER_READ_DENIED` per object/tenant. | Object-level policy executed. | That the signing key itself remained safe. |

Investigating an unauthorized `payments:refund` claim requires examining **AS grant policy, signer operations, RS validations, and business authorization** together—not just confirming a valid signature.

### 2.2. Auditing is not authorization

A service successfully calling KMS `Sign` never implies that service **was authorized to mint `sub=admin`**. The issuance layer must verify client registration, grant, consent, principal/tenant, scope, and audience **prior to signing**. Audits help detect and reconstruct violations; **they never substitute for IAM or claims validation**.

### 2.3. Auditing is not key or token storage

Raw HMAC/private keys are secret material. Raw access or refresh tokens are replayable bearer credentials even without the signing secret. **Never copy them into audit pipelines.** Log internal opaque references, operation IDs, statuses, key versions, trusted actors, and outcomes instead.

### 2.4. Not every operation demands per-request logging

KMS/HSM `Sign`, `Decrypt`, and policy changes carry high audit value. High-throughput **local RS `Verify`** calls may rely on metrics/counts plus security-decision logs tailored to risk and retention policy. Collecting **every event vs aggregates** depends on provider support, compliance rules, and threat models; never assume every KMS logs every data-plane call identically by default.

## 3. Taxonomy: which operations must be audited?

| Operation class | Examples | Primary risk | Metadata to record |
|---|---|---|---|
| **CREATE/GENERATE** | Create RSA issuer pair, AES KEK. | Wrong algorithm, strength, or environment. | Actor, keyRef, algorithm class, purpose, approval. |
| **IMPORT/RESTORE** | Import wrapped key, restore HSM backup. | Reviving revoked keys, untrusted provenance. | Redacted provenance, source class, approval, key version. |
| **SIGN/MAC** | KMS Sign JWT JWS, HSM HMAC. | Issuer impersonation, token forgery. | Workload, keyRef, algorithm, purpose, outcome, correlation. |
| **VERIFY** | HSM Verify, RS JWT verification. | Algorithm confusion, wrong issuer/audience. | Key/profile metadata, error counts, outcome. |
| **ENCRYPT/GENERATE_DEK** | Wrap DEK, AEAD data at rest. | Wrong context/tenant, data leakage. | Key purpose, resource class, operation, result. |
| **DECRYPT/UNWRAP** | Unwrap token-store DEK, decrypt DB field. | Unauthorized data access. | Actor, keyRef, trusted tenant/context, decision. |
| **READ_SECRET** | Vault read of HMAC/client secret. | Raw secret exfiltration. | Actor, secretRef/version, outcome (never the secret). |
| **POLICY_CHANGE** | Grant `Sign` to RS, modify HSM role. | Privilege escalation. | Actor, approver, sanitized policy diff, policy version. |
| **ROTATE/ACTIVATE** | K1 -> K2, switch active signer. | Token outages, trusting stale keys. | Key IDs, phases, change request, JWKS publication. |
| **DISABLE/ENABLE** | Temporarily disable K1. | Service outage or reviving compromised key. | Actor, reason, incident/change ref, outcome. |
| **DELETE/DESTROY** | Destroy key version/KEK. | Loss of decryption/recoverability. | Dependency checks, dual approval where needed, confirmation. |
| **EXPORT_ATTEMPT** | Attempt extracting private JWK or HMAC secret. | Credential leak. | Actor, keyRef, denied/allowed, policy (zero raw bytes). |
| **BACKUP/REPLICATE** | HSM backup, cross-region replication. | Expanding secret copies, cross-region permissions. | Actor, destination class, version, approval, result. |

### 3.1. Management plane vs data plane

**Management plane:** creation, rotation, policy edits, disable/delete, alias updates, lifecycle controls. **Data plane:** `Sign`, `Verify`, `Encrypt`, `Decrypt`, `Wrap/Unwrap`. Even with stable IAM, a key can suffer anomalous data-plane signing abuse—never audit IAM changes alone.

### 3.2. Suggested risk ranking

**Highest sensitivity:** issuer private signing keys, multi-RS shared HMAC secrets, KEKs guarding tokens/PII, client authentication private keys, and high-privilege signing operations. **Lower confidentiality sensitivity:** fetching public JWKs—though altering RS trust anchors or publishing broken JWKS remains a critical integrity event.

### 3.3. Never assume provider API names are standardized

One provider calls it `AsymmetricSign`, another `Sign`. Audit normalization should keep `provider_operation` (if available) while mapping to a canonical `operation_class=SIGN`. Tag unfamiliar operations as `UNKNOWN` for investigation rather than misclassifying them.

## 4. Actor identity and trust boundaries

### 4.1. Actor identity must come from trusted authentication

~~~text
Human operator:
  verified corporate identity + role + session / MFA assurance

Authorization Server:
  workload/authorization-server/prod

Resource Server:
  workload/orders-resource-server/prod

Automation:
  key-rotation-controller + approved change/trigger

External OAuth client:
  registered client_id + authenticated client identity
~~~

Never record `actor=user-admin` solely from a self-asserted HTTP body or `X-User-Id` header.

### 4.2. Signing actor differs from token subject

~~~text
KMS Sign actor:
  workload/authorization-server/prod

OAuth user subject:
  user-742

OAuth client:
  shop-bff

Access token audience:
  orders-api
~~~

KMS sees **the AS workload**. It cannot independently tell whether `user-742` granted consent or holds a role; link KMS operations to **AS authorization decision logs** via correlation IDs.

### 4.3. Identity delegation via proxies or sidecars

If KMS requests traverse a proxy, the provider may see only the proxy identity. Enforce **authenticated source-workload propagation** and integrity-protected proxy logs—never trust arbitrary `X-Original-Actor` headers from public traffic.

### 4.4. Workload identity and environment isolation

KMS/HSM IAM must validate service principal, namespace, environment, key ID/operation, credential lifetimes, and context. **Dev/staging workloads must never sign with production issuer keys** solely due to matching app names. Break-glass human credentials require expiration, approvals, and dedicated auditing.

## 5. Designing structured audit events

### 5.1. Example allowed `Sign` event

~~~json
{
  "schema_version": "1.0",
  "event_id": "6b9d7cf4-66ca-459e-a831-a4c750aca068",
  "event_type": "crypto.key.operation",
  "operation_class": "SIGN",
  "phase": "COMPLETED",
  "outcome": "SUCCEEDED",
  "occurred_at": "2026-11-23T02:12:44.227Z",
  "observed_at": "2026-11-23T02:12:44.310Z",
  "producer": "authorization-server",
  "actor": {
    "type": "WORKLOAD",
    "identity_ref": "workload/authorization-server/prod"
  },
  "target": {
    "provider": "managed-kms",
    "key_ref": "kms/prod/as-jwt-signing/v7",
    "key_version": "7",
    "algorithm": "RS256",
    "purpose": "ACCESS_JWT_SIGN"
  },
  "authorization": {
    "decision": "ALLOW",
    "policy_version": "kms-policy-19"
  },
  "context": {
    "issuer": "https://login.example.com",
    "audience_ref": "orders-api",
    "tenant_ref": "tenant-beta"
  },
  "correlation": {
    "trace_id": "d7b19c34d2e149cf995d72ce96b73ace",
    "logical_operation_id": "sign-6d9bb0f9",
    "attempt_id": "sign-6d9bb0f9-attempt-1",
    "grant_ref": "internal-grant-2481"
  },
  "result": {
    "provider_request_ref": "kms-request-48c1",
    "latency_ms": 23
  }
}
~~~

This is an **educational schema**, not a mandatory KMS/RFC/OpenTelemetry standard. Even internal references can act as PII/correlation identifiers; minimize fields and restrict RBAC/retention. Provider audit logs rarely know `grant_ref`; retain the grant mapping inside AS audits linked via operation IDs.

### 5.2. Field trust sources and prohibitions

| Field | Trusted source | Must NOT do |
|---|---|---|
| `actor.identity_ref` | Authenticated workload / IAM principal. | Copy user ID from request body. |
| `target.key_ref` | Trusted server key mapping / provider response. | Use caller JWT `kid` as KMS keyRef. |
| `algorithm` | Signer policy / provider operation. | Trust attacker `alg` bypassing allowlists. |
| `authorization.decision` | Verified IAM/policy enforcement result. | Mark `ALLOW` merely because an event exists. |
| `outcome` | Provider/result observed by producer. | Treat every timeout as `FAILED_NOT_EXECUTED`. |
| `issuer/audience_ref` | AS-issued token policy context. | Parse from raw unverified tokens and trust blindly. |
| `occurred_at` | Synchronized producer/provider clock. | Trust client-supplied timestamps. |
| `observed_at` | Collector ingestion clock. | Treat as exact operation execution time. |
| `grant_ref` | Internal authorization store. | Store raw refresh tokens or auth codes. |

### 5.3. Data that must NEVER be logged by default

~~~text
private_key_pem / private_jwk.d
symmetric_jwk.k / hmac_secret
plaintext_dek / hsm_pin
client_secret / token endpoint credentials
raw_access_token / raw_refresh_token
raw_authorization_code / raw_signed_client_assertion
Authorization / Cookie / Set-Cookie headers
raw KMS Sign message or digest if sensitive under policy
raw decrypted plaintext / arbitrary ciphertext
~~~

Even `SHA256(email)` or digests over small domains can be guessed or correlated. Prefer **opaque internal references** or keyed pseudonyms strictly where needed, protected with access controls and bounded retention.

### 5.4. Schema versions and trace IDs

Include `schema_version`, `event_id`, `trace_id`, `logical_operation_id`, and `attempt_id`. On retries, **one logical operation spans multiple real attempts**; never collapse distinct attempts during deduplication. Correlation IDs must remain non-secret identifiers without embedded JWTs or token strings.

### 5.5. Producer vs provider audits

The AS may emit `SIGN_REQUESTED`, KMS emits `Sign authorized/succeeded`, and AS emits `ACCESS_TOKEN_ISSUED`. These three sources carry different trust weights. **Never treat an application-emitted event alone as proof the provider signed.** Correlate producer identities, request IDs, and provider logs.

## 6. Attempts, denials, successes, timeouts, and duplicates

### 6.1. Execution milestones

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant KMS as KMS/HSM
    participant A as Audit Pipeline
    AS->>A: SIGN_REQUESTED operation O1
    AS->>KMS: Sign with allowed keyRef
    KMS->>KMS: Evaluate caller IAM and key state
    alt Allowed and completed
        KMS-->>AS: Signature plus request ref
        KMS->>A: Provider SIGN_SUCCEEDED
        AS->>A: AS SIGN_SUCCEEDED
    else Permission denied
        KMS-->>AS: Access denied
        KMS->>A: Provider SIGN_DENIED
        AS->>A: AS SIGN_REJECTED
    else Timeout or uncertain response
        AS--xKMS: No confirmed response
        AS->>A: SIGN_OUTCOME_UNKNOWN
    end
~~~

### 6.2. A timeout does not prove `Sign` did not happen

~~~text
AS -> KMS: Sign O1
KMS: Sign completed
Network: drops response
AS: timeout
~~~

AS must log **OUTCOME_UNKNOWN** whenever confirmation is lost. Retries use a fresh `attempt_id`, reconciled against provider request IDs to count actual signing executions. Never mark timeouts as `SIGN_FAILED_NOT_EXECUTED`.

### 6.3. Signing succeeded != token issued

~~~text
GRANT_APPROVED
SIGN_REQUESTED
SIGN_SUCCEEDED
TOKEN_ISSUANCE_COMMITTED
TOKEN_RESPONSE_ATTEMPTED
~~~

`SIGN_SUCCEEDED` proves a signature was computed; `TOKEN_ISSUANCE_COMMITTED` proves the AS persisted metadata/grant/token state per contract. Even writing bytes to a socket **does not prove the client received them**. Never merge these phases into a single unproven `token_delivered=true` event.

### 6.4. Denied events matter too

A KMS `AccessDenied` on `ExportPrivateKey` or cross-tenant `Decrypt` is an important investigative signal. Log actor, operation, keyRef, **redacted** reason code, and policy version—never echo secrets, raw plaintext, PII, or detailed internal policies back to untrusted callers.

### 6.5. Duplicate audit events and retries

Collectors usually deliver **at least once**, causing duplicates. Deduplicate identical `event_id`/`source_event_id` entries when aggregating, without merging distinct signing attempts bearing different `attempt_id`s. Order events by source versions, sequence numbers, or `occurred_at`—not merely SIEM arrival order.

## 7. Linking KMS `Sign` to OAuth token issuance

### 7.1. A valid signature never proves a valid grant

Suppose client `shop-bff` holds a grant for `orders:read` yet asks for `payments:refund`. The **Authorization Server (AS)** must check client registration, grants, consent, principal/tenant permissions, scope, and audience before calling KMS. KMS/HSM only knows **which workload may sign with which key**, lacking full OAuth grant tables or object-level authorization.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant POL as Grant Policy
    participant K as KMS/HSM
    participant AUD as Protected Audit
    C->>AS: Token grant request
    AS->>POL: Verify client, subject, scope, audience
    POL-->>AS: Approved claims and grant reference
    AS->>AUD: GRANT_EVALUATED + grant_ref
    AS->>AUD: SIGN_REQUESTED operation_id=O1
    AS->>K: Sign exact approved JWS input
    K->>AUD: Provider Sign audit with request_ref=R1
    K-->>AS: Signature
    AS->>AUD: TOKEN_ISSUANCE_COMMITTED + operation_id=O1
    AS-->>C: Token response; no raw JWT in logs
~~~

### 7.2. Three identifiers never to conflate

| Identifier | Used to | Never used as |
|---|---|---|
| `grant_ref` | Look up internal OAuth grant/consent decisions. | Raw refresh token or authorization code. |
| `logical_operation_id` | Link signing intent to issuance business logic. | `sub` or raw token value. |
| `provider_request_ref` | Look up the operation in KMS/HSM logs. | Standalone proof of a valid OAuth grant. |

Because provider logs rarely include `grant_ref`, AS persists the mapping `logical_operation_id -> grant_ref + provider_request_ref` in an access-controlled audit store, omitting raw JWTs, `client_secret`s, and plaintext signing inputs.

### 7.3. Reconciling `Sign` vs token issuance

~~~text
Last 5 minutes:
  KMS Sign succeeded = 15,000
  AS committed access/ID JWT issuance = 7,000
  Known canary, retries, special signatures = 300

Unexplained: investigate by purpose, operation ID and keyRef
~~~

This is an **illustrative example**, not an automatic formula proving an attack. One transaction might sign multiple tokens, retries sign without delivery, and keys may serve multiple legitimate profiles. Reconcile **purpose, signer, provider request ID, issuer, and AS committed issuances**.

### 7.4. Refresh-token audits are a separate class

~~~text
REFRESH_TOKEN_ROTATED / FAMILY_REVOKED
    -> server-side token/grant state

KMS_SIGN_SUCCEEDED
    -> key operation for newly signed access JWT

ACCESS_TOKEN_ISSUED
    -> AS issuance outcome
~~~

Refresh tokens are typically opaque credentials redeemed at the AS token endpoint. Never log raw R1/R2 values. Rotation and reuse detection depend on token-family state, **not on rotating the JWT signing key**.

### 7.5. AS emitting wrong claims while the key remains safe

If an AS issuance policy bug emits `scope=payments:refund` to an unauthorized client, KMS `Sign=SUCCEEDED` was still **valid per IAM**. Find the bug by comparing **requested scopes, registered scopes, active grants/consent, subject privileges, and emitted scopes**; cryptographic key audits do not replace business authorization checks.

## 8. Protecting audit log integrity

### 8.1. How attackers cover their tracks

A compromised workload may:

- Continue invoking KMS `Sign` under existing IAM grants.
- Disable application loggers or SDK instrumentation.
- Alter/delete local log files or filter out `SIGN_SUCCEEDED`.
- Emit fake `SIGN_DENIED` events to mask successful calls.
- Skew local process clocks or perform log injection.
- Flood queues with junk events to drop real logs.

Independent sources—**provider-side KMS/HSM audits** and **IAM/control-plane change logs**—are vital for cross-checking AS logs. Verify exact data-plane logging behavior per provider configuration rather than assuming defaults.

### 8.2. Recommended pipeline

~~~mermaid
flowchart LR
    AS[Authorization Server audit] --> COL[Authenticated Collector]
    KMS[KMS and HSM audit] --> COL
    IAM[IAM and Key Policy audit] --> COL
    COL --> Q[Durable Queue]
    Q --> ARC[Immutable or WORM Archive]
    Q --> SIEM[SIEM Detection]
    ARC --> IR[Controlled Forensic Export]
    SIEM --> SOC[Alerts and Triage]
~~~

- Collectors authenticate producers and enforce schema and rate limits.
- Archives block modification or deletion by the signer workload itself.
- SIEM queries a derived/indexed copy without write access over raw evidence.
- WORM/append-only protects **events once ingested**, not proof that producers logged honestly or dropped nothing beforehand.

### 8.3. Tamper-evident hash chains

Where stronger integrity evidence is needed, an explicitly ordered/partitioned stream can chain entries:

~~~text
h0 = trusted anchor
h1 = SHA256(domain_separator || h0 || canonical_event_1)
h2 = SHA256(domain_separator || h1 || canonical_event_2)

checkpoint = Sign(audit_attestation_key, h2 || range || timestamp)
~~~

This is **pseudocode**: implementations must define canonical serialization, ordering, partitioning, trusted initial anchors, protected checkpoints, and replay/retention rules. Never reuse the **issuer JWT signing key** for audit checkpoints when key separation is feasible: audit attestation and token issuance obey distinct trust and lifecycles.

Hash chains never replace independent log collection. If an attacker controls the producer and **never emits a `Sign` event**, an intact hash chain fails to prove the operation never happened.

### 8.4. Access control and source authentication

- Enforce TLS/mTLS across producer -> collector -> archive hops where appropriate.
- Permit only authenticated providers/workloads to write to their designated source streams.
- Reject caller-supplied `X-Audit-Actor` headers as trusted identity.
- Separate key admins, audit admins, and signing workloads; signers cannot purge archives.
- Restrict raw archive access; give SOC sanitized/normalized views.
- Audit changes to **log retention, collector rules, and SIEM RBAC**, since the audit pipeline itself is a target.

## 9. Reliability and dropped-event defenses

### 9.1. Synchronous, outbox, and asynchronous logging

| Approach | Advantage | Risk |
|---|---|---|
| **Synchronous receipt pre-op** | Intent reaches collector before signing runs. | Adds latency; audit outages halt issuance; intent != signing success. |
| **AS transactional outbox** | Intent/issuance commits atomically inside AS DB transaction. | No automatic distributed transaction with KMS; needs relay/retry. |
| **Asynchronous buffered logging** | Minimal request overhead. | Drops events on process crashes, queue overflow, or bad deploys. |

Choose per criticality. Actions like **Destroy/Export/PolicyChange** warrant durable audit/approval persistence upfront; high-QPS `Sign` paths balance evidence completeness against availability per risk policy.

### 9.2. Audit outages must never trigger insecure fallbacks

~~~text
if audit sink unavailable:
    do NOT log raw JWT/private key to local debug file
    do NOT skip signature verification
    do NOT automatically grant KeyAdmin or Export permissions
~~~

High-risk key management actions can **fail closed** when required audit trails fail. For token signing, decide upfront whether to operate in a **bounded degraded mode** or halt issuance—with immediate telemetry-loss alarms and provider-side reconciliation.

### 9.3. Detecting dropped events

- Producer heartbeats alerting on unexpected silence.
- `produced`, `accepted`, `persisted`, `dropped`, and queue-lag metrics.
- Provider `Sign` counts reconciled against AS audit counts per time window.
- Source sequence numbers/counters where available and well-defined.
- Replay from durable queues after collector/normalizer errors.
- Alerts on IAM/logging disablement, policy edits, and archive retention reductions.

**Missing audit events never prove zero key operations occurred** unless pipeline completeness is verified.

### 9.4. Duplicates and out-of-order delivery

At-least-once delivery emits duplicates. Deduplicate by `source_event_id`/`event_id` for the **same event**, while keeping distinct `attempt_id`s intact. Never trust SIEM ingestion time for strict causal ordering; use provider timestamps, source sequences/versions, logical operation IDs, and explicit clock uncertainty bounds.

## 10. Timestamps, ordering, and multi-region consistency

### 10.1. One operation carries multiple timestamps

~~~text
02:12:44.227Z  KMS completes Sign (occurred_at)
02:12:44.310Z  Collector ingests provider audit (observed_at)
02:13:01.000Z  SIEM indexes event (searchable_at)
~~~

Producer/provider timestamps and collector timestamps diverge due to **networking, queuing, batching, and clock skew**. Forensic analysis requires synchronized clocks, lag monitoring, and documented uncertainty bounds. Never conclude KMS signed after AS committed merely because provider logs hit the dashboard later.

### 10.2. Trace IDs do not impose global causal order

~~~text
AS region A -> queue A -> SIEM
KMS region B -> provider audit stream -> queue B -> SIEM

Result:
  AS issuance event may be indexed before KMS Sign event,
  even if KMS Sign happened first.
~~~

Reconcile using `logical_operation_id`, provider request IDs, AS grant/issuance state, source sequences, and clock uncertainty. Where evidence cannot settle exact ordering, record **uncertain order** rather than guessing.

### 10.3. Audit timeline for key rotation

~~~text
K2_GENERATED
K2_PUBLIC_JWKS_PUBLISHED
K2_ISSUER_SIGNER_ACTIVATED
K1_STOPPED_SIGNING
K1_LAST_AUTHORIZED_TOKEN_EXPIRED
K1_PUBLIC_KEY_RETIRED
~~~

During planned rotations, RSs continue verifying unexpired K1 JWTs. If private K1 leaks, an **emergency cutoff** diverges and cuts K1 trust prior to expiry. Audits track key states, rollouts, and confirmation that every RS picked up the policy change.

### 10.4. Client-supplied timestamps are untrusted

Never let caller-supplied `X-Used-At` or `request.timestamp` govern forensic ordering. Rely on managed server/provider clocks and trusted source identities. For OAuth token assertions, token claim timestamps **never replace provider operation timestamps**.

## 11. Privacy, retention, and audit access controls

### 11.1. Audit metadata remains sensitive

Even without raw bearer tokens, subjects, tenants, audiences, client IDs, timestamps, and API usage reconstruct user activity. Never give every engineer unrestricted visibility across the full stream.

| Role | Legitimate need | Must restrict |
|---|---|---|
| SOC analyst | Key group, operation, outcome, actor risk category, anomalies. | Raw keys, tokens, out-of-scope PII. |
| AS on-call | Signer latency/errors, issuance correlation, rollout state. | Decrypted PII and unrelated service secrets. |
| Key administrator | Key policy/lifecycle and provider audit metadata. | Deleting/editing immutable archives; raw user token values. |
| Privacy / compliance | Policy/retention/access-approval reports. | Unredacted details beyond need. |
| Forensic investigator | Approved evidence exports. | Altering original evidence or querying outside case scope. |
| AS signer workload | Emit authenticated events. | Deleting or altering its own audit history. |

### 11.2. Retention aligned to purpose and regulation

- **Key policy/rotation/deletion events** generally outlive high-volume RS verification logs.
- **Provider audits** and **normalized SIEM views** may maintain separate retention windows.
- Minimize user/tenant fields once operational windows pass; use authorized pseudonymization rather than assuming unsalted email hashes confer true anonymity.
- Encrypt audit stores at rest with dedicated keys—never reuse the issuer JWT signing key for audit encryption.
- Reconcile privacy deletion obligations with WORM archives upfront; immutability does not waive all legal duties.
- Audit edits to retention windows, archive policies, and log-viewer permissions themselves.

### 11.3. Forensic exports and chain of custody

1. Authenticate the investigator and case scope.
2. Record incident/change ID, approval, and export justification.
3. Export raw source events alongside schema/provider versions.
4. Preserve original logs read-only; run analysis on copies.
5. Generate checksums/manifests, signed with a **dedicated audit attestation key** when required.
6. Document gaps, clock skew, queue lag, and confidence bounds.
7. Never paste raw JWTs, private keys, or unredacted PII into unprotected tickets or chat.

### 11.4. Prevent token enumeration via audit APIs

Never implement `GET /audit?token=RAW_BEARER`: that leaks tokens into URLs, proxies, and browser histories. Query via internal opaque references under strict RBAC verifying caller authority. Under RFC 7662, `active=false` never permits exposing token owners/subjects to unauthorized callers.

## 12. Metrics and SIEM detection rules

### 12.1. Suggested metrics

~~~text
crypto_key_operation_total{service,key_group,operation,outcome}
crypto_key_operation_latency_seconds{service,key_group,operation}
crypto_key_permission_denied_total{service,operation}
crypto_key_export_attempt_total{key_group,result}
crypto_key_policy_change_total{environment,result}
crypto_key_audit_delivery_total{source,status}
crypto_key_audit_pipeline_lag_seconds{source}
oauth_token_issuance_total{issuer,profile,result}
oauth_sign_unmatched_operation_total{issuer,key_group}
jwks_key_rotation_phase{issuer,phase}
oauth_resource_invalid_signature_total{resource}
~~~

Never put untrusted attacker-supplied `kid`s, user IDs, grant/family IDs, emails, or token bytes into metric labels. Aggregate metrics catch spikes yet cannot replace full metadata audits for investigations.

### 12.2. Detection matrix

| Rule | Signal | Response |
|---|---|---|
| **Unexpected Sign actor** | Non-allowlisted workload invokes issuer key. | High alert; inspect IAM and AS issuance correlation. |
| **Sign rate spike** | Abnormal KMS `Sign` spike per key/purpose. | Cross-check login bursts, retries, issuances, and deploys. |
| **Unmatched Sign operations** | Provider `Sign` lacks matching AS issuance/job after reconciliation. | Investigate misuse or audit drops. |
| **Cross-tenant decrypt** | Key/tenant context mismatches record policy. | Alert; inspect object-level authorization. |
| **Private key export attempt** | Any `ExportPrivateKey` call, even denied. | Triage actor, source, token, policy; never log key bytes. |
| **IAM policy broadened** | Wildcard `Sign`/`Decrypt` or improper KeyAdmin grants. | Alert and verify change approval. |
| **Unexpected key disable** | Disable/delete/enable outside approved workflows. | Check account compromise or outage trigger. |
| **JWKS secret exposure** | Public JWKS leaks private `d` or `kty=oct` secret. | Block deploy; launch emergency incident handling. |
| **Rotation inconsistency** | K2 signs before prepublish or K1 signs post-cutoff. | Fix rollout; inspect RS caches and alerts. |
| **Audit stream silence** | Signing continues while app audit producer goes quiet. | Check logger tampering or dropped events. |
| **Secret read anomaly** | Surge of Secret Manager reads by unfamiliar identity. | Investigate exfiltration; rotate per risk. |

### 12.3. Baselines curb false positives

A morning login wave or AS restart legitimately raises `Sign` QPS; a key rotation can briefly bump `unknown_kid`. Baseline metrics by **issuer, key group, purpose, region, time of day, deploy windows, and token profile**. Never auto-disable an issuer key on threshold crossings without an approved playbook and blast-radius assessment.

### 12.4. Investigating `Sign` exceeding issuances

If KMS records 1,000 `Sign` calls while AS commits 900 access tokens, check ID tokens, metadata signing, valid multi-use keys, retries, cache/queue lag, missing AS logs, and incomplete correlations. When evidence is inconclusive, classify the remaining 100 as **unknown/under investigation**, rather than instantly labeling all 100 as token forgeries.

## 13. Key lifecycle and key rotation auditing

### 13.1. State machine for issuer signing keys

~~~mermaid
stateDiagram-v2
    [*] --> GENERATED
    GENERATED --> PREPUBLISHED: Publish public K2 in trusted JWKS
    PREPUBLISHED --> ACTIVE: Sign new JWTs with K2
    ACTIVE --> VERIFY_ONLY: Stop signing old key K1
    VERIFY_ONLY --> RETIRED: Last authorized K1 token expired
    ACTIVE --> COMPROMISED: Private key exposure
    VERIFY_ONLY --> COMPROMISED: Exposure detected
    COMPROMISED --> DISABLED: Emergency deny/cutoff
    RETIRED --> DESTROYED: Approved final destruction
    DISABLED --> DESTROYED: Approved final destruction
~~~

This is a **logical model**, not mandatory JOSE/KMS state enums. Encryption KEKs often require `DECRYPT_ONLY` to read historical data. Any symmetric HMAC secret retained to verify **can still compute MACs**; unlike asymmetric public keys, HMAC has no true verify-only split.

### 13.2. Full normal-rotation audit trail

~~~text
K2_GENERATED
K2_PUBLIC_JWKS_PUBLISHED
K2_VERIFIER_CANARY_PASSED
K2_ISSUER_SIGNER_ACTIVATED
K1_STOPPED_SIGNING
K1_LAST_VALID_TOKEN_EXPIRED
K1_PUBLIC_KEY_RETIRED
~~~

Record actor, approved change ID, keyRef/`kid`, old/new state versions, issuer, affected RSs, timestamps, and verification canary results. Never log just a coarse `ROTATION_DONE` event that hides which stage broke into widespread 401s.

### 13.3. Emergency cutoff vs routine retirement

If **private signing key K1 leaked**, keeping public K1 inside trusted JWKS lets attackers mint valid forged tokens. Incident response may mandate **immediate distrust of K1**, token revocation/reissuance, RS/JWKS cache purging, and propagation measurement—accepting planned downtime. Audit the cutoff justification and verification that every RS dropped K1.

### 13.4. Encryption keys and key destruction

For KEK/DEKs, `REWRAP`/`DESTROY` audits must capture key versions, remaining wrapped DEK dependencies, backup/DR restore checks, and approvals. **Never log plaintext DEKs** to "prove" rotation worked. If a DEK leaked, merely rewrapping it under a new KEK **fails to protect previously copied ciphertexts**; evaluate full re-encryption.

## 14. IAM and separation of duties

| Principal | Appropriate permissions | Must NOT hold |
|---|---|---|
| **AS signer workload** | `Sign` on specific issuer private key. | Export private key, delete key, or decrypt arbitrary data stores. |
| **Orders Resource Server** | Read trusted public JWKS, verify JWS. | `Sign` issuer keys or read other services' HMAC secrets. |
| **Confidential OAuth client** | Invoke client-owned key for `private_key_jwt`. | Use AS private keys to mint access tokens. |
| **Token metadata decryptor** | `Decrypt`/`Unwrap` on approved KEK/context. | Arbitrary cross-tenant/cross-record decryption. |
| **Rotation controller** | Stage/activate per approved workflow. | Self-grant full KeyAdmin or purge audit archives. |
| **Auditor / SOC** | Read sanitized audits, investigate. | Export raw keys or edit original events. |
| **Break-glass operator** | Short-lived privilege, reason, approval. | Standing unlogged root/admin rights. |

### 14.1. Denied operations are security evidence too

If an RS attempts calling `KMS.Sign` on an issuer key, KMS must deny it. When providers audit denials, ingest those events and investigate **why an RS attempted to sign**—never "silence red logs" by granting `Sign` to the RS.

### 14.2. Auditing IAM policy diffs

A policy change event should capture:

~~~json
{
  "event_type": "crypto.key.policy_changed",
  "key_ref": "kms/prod/as-signing/v7",
  "change_ref": "CHG-1045",
  "actor_ref": "operator-ref-17",
  "approved_by_ref": "review-ref-62",
  "policy_version_before": "18",
  "policy_version_after": "19",
  "added_permission": "SIGN",
  "added_principal_ref": "workload/as/prod",
  "result": "SUCCEEDED"
}
~~~

Never log secrets, tokens, or unredacted sensitive policy contents. Confirm the approver held authority, the diff matches the resulting live policy, and the change request was authentic.

### 14.3. Break-glass and two-person approval

High-tier issuer keys and KEKs may enforce dual approval for disablement, export, deletion, or IAM escalation. Break-glass requires expiry, auditing, ticket/case tracking, and post-use review. These controls **never replace non-exportable keys, least-privilege IAM, or `Sign`-misuse alerting**.

### 14.4. Multi-tenant context

A client/actor allowed `Decrypt` on Tenant Beta's KEK **must never** exercise it on Tenant Anpha's data. Audit metadata should capture a **verified `tenant_ref`** (or security compartment) where applicable. Never use untrusted `X-Tenant-Id` headers as IAM evidence; enforce grant/record/encryption-context checks inside the service.

## 15. Audit sources across key store technologies

### 15.1. KMS/HSM operation-based keys

Providers/HSMs audit `Sign`, `Decrypt`, key administration, and denials per product features and settings. Verify empirically:

- Is data-plane auditing enabled, and is any sampling applied?
- Do events include authenticated principal, key version, and outcome?
- What are operation ID, latency, and timestamp semantics?
- Which account, project, or region stores the logs, and for how long?
- Who can disable or alter audit settings?
- Does `Sign` omit raw signed content (it should) while supporting AS correlation?
- How do alerts fire if provider audit streams stop?

**Never assume all providers log every `Sign` or share one schema.**

### 15.2. Secret Manager / Vault: reading secrets differs from `Sign`

~~~json
{
  "event_type": "secret.version.accessed",
  "operation": "READ_SECRET",
  "actor_ref": "workload/authorization-server/prod",
  "secret_ref": "secret/prod/jwt-hmac",
  "secret_version": "14",
  "outcome": "SUCCEEDED"
}
~~~

This logs policy-governed access to **raw secret bytes**, unlike non-exportable KMS `Sign`. Any RS reading a shared HMAC secret gains MAC-forging ability; monitor unusual secret reads and rotate/contain on leaks. Never write `k` or HMAC secrets into events.

### 15.3. File-based PKCS#12 / Java KeyStores

Loading a private key from `issuer.p12` into the Java heap and invoking JCA `Signature.sign()` typically **emits zero independent provider audits**. Instrument an application signing wrapper, OS/file access auditing per threat model, and guard memory dumps/diagnostics. KeyStore passwords protect files at rest—**they do not audit individual signatures**.

### 15.4. Browser / mobile key stores for DPoP

DPoP private keys can be non-extractable `CryptoKey`s or hardware-backed mobile keys. Auditability varies by platform. Non-exportability deters raw key theft, yet XSS or malware can still **call signing APIs inside the compromised context**. Log proof failures and replay signals at AS/RS per profile without logging full sensitive DPoP proof payloads.

### 15.5. Separate mTLS certificates from issuer keys

Client mTLS private keys and certificate-bound tokens prove client identity and sender binding, wholly separate from the AS key signing access JWTs. Audit cert issuance, rotation, revocation, and auth failures appropriately; never reuse mTLS client keys as issuer token signers just because both are RSA/EC keys.

## 16. Java: allowlist-based audit event design

Prevent leaks structurally by **never passing raw tokens or keys into logger methods**. Construct immutable events from allowlisted types and IDs populated only from verified metadata.

### 16.1. Simple strongly typed event

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class KeyAudit {
    private KeyAudit() {}

    public enum Operation {
        SIGN, DECRYPT, ENCRYPT, GENERATE_KEY, ROTATE,
        DISABLE, POLICY_CHANGE, EXPORT_ATTEMPT
    }

    public enum Outcome {
        REQUESTED, SUCCEEDED, DENIED, FAILED, UNKNOWN
    }

    public record Event(
        String eventId,
        Instant occurredAt,
        String trustedActorRef,
        String trustedKeyRef,
        Operation operation,
        Outcome outcome,
        String logicalOperationId,
        String providerRequestRef,
        String policyVersion
    ) {
        public Event {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(occurredAt);
            Objects.requireNonNull(trustedActorRef);
            Objects.requireNonNull(trustedKeyRef);
            Objects.requireNonNull(operation);
            Objects.requireNonNull(outcome);
        }
    }

    public static Event newEvent(
            String trustedActorRef,
            String trustedKeyRef,
            Operation operation,
            Outcome outcome,
            String logicalOperationId,
            String providerRequestRef,
            String policyVersion
    ) {
        return new Event(
            UUID.randomUUID().toString(),
            Instant.now(),
            trustedActorRef,
            trustedKeyRef,
            operation,
            outcome,
            logicalOperationId,
            providerRequestRef,
            policyVersion
        );
    }
}
~~~

### 16.2. Boundaries of this example

- `trustedActorRef` comes from verified workload context, **never** an arbitrary HTTP header.
- `trustedKeyRef` comes from trusted signer config/provider metadata, never a self-asserted JWT `kid`.
- `logicalOperationId` is server-generated with size/format limits, never carrying token bytes.
- `Event` exposes **no `token`, `privateKey`, `rawSignInput`, `plaintextDEK`, or `clientSecret` fields**, curbing accidental leaks.
- `Event` alone does not guarantee durable or cryptographically signed logs; ship via authenticated collectors/queues into protected archives.
- `UUID.randomUUID` serves here solely as an **event correlation ID**, never as a bearer token or auth code in place of `SecureRandom`.
- Never dump unchecked `Exception.getMessage()` strings into events, as HTTP/provider exceptions can embed request bodies or credentials.

### 16.3. Sink adapters must constrain output fields

~~~java
public interface KeyAuditSink {
    // Sends only allowlisted metadata.
    // Implementations must provide source auth, retry and delivery metrics.
    void publish(KeyAudit.Event event) throws AuditUnavailableException;
}

public final class AuditUnavailableException extends Exception {
    public AuditUnavailableException(String message) {
        super(message);
    }
}
~~~

When the audit sink goes down, policy dictates whether to fail closed or run in a bounded degraded mode. **Never fall back to dumping `Authorization` headers or signing inputs to local debug files.**

## 17. Java/Spring: wrapping `Sign` without logging raw JWTs

### 17.1. Separating intent, provider result, and issuance result

Assume the AS has validated grants/claims and built a spec-compliant `jwsSigningInput`:

~~~text
Authorization policy approves claims
  -> persist or publish SIGN_REQUESTED with logical_operation_id
  -> trusted signer calls KMS/HSM key reference
  -> record provider result:
       SIGN_SUCCEEDED or SIGN_DENIED or SIGN_OUTCOME_UNKNOWN
  -> assemble JWS and commit issuance record
  -> record ACCESS_TOKEN_ISSUANCE_COMMITTED
~~~

A conceptual **wrapper** maintains correlation and redacted error codes. The Java abstractions below **do not call a live KMS** or assemble JWS on their own; real signer adapters must satisfy JOSE `RS256`/`PS256`/`ES256` signature encoding rules.

### 17.2. Signer interface and verified result

~~~java
public interface ExternalSigner {
    SignedBytes sign(
        String trustedKeyRef,
        byte[] exactJwsSigningInput
    ) throws ProviderDeniedException, ProviderUnavailableException;
}

public record SignedBytes(
    byte[] signature,
    String providerRequestRef
) {}

public final class ProviderDeniedException extends Exception {
    public ProviderDeniedException(String safeCode) {
        super(safeCode);
    }
}

public final class ProviderUnavailableException extends Exception {
    public ProviderUnavailableException(String safeCode) {
        super(safeCode);
    }
}
~~~

`providerRequestRef` is the **provider-returned request ID**, never a raw private key or token. The adapter must authenticate the workload, pin keyRef/alg per issuer policy, and refuse arbitrary signing from untrusted callers.

### 17.3. Controlled wrapper pseudocode

~~~text
function issueSignedAccessToken(verifiedGrant, trustedASContext):
    assert grant, client, subject, scope, aud and purpose authorized
    operationId = newOpaqueOperationId()
    keyRef = activeSigningKeyFromTrustedServerConfig()
    publishAudit(SIGN_REQUESTED, operationId, keyRef,
                 actor=authenticatedASWorkload)

    try:
        result = kms.sign(keyRef, exactJwsSigningInput)
        publishAudit(SIGN_SUCCEEDED, operationId,
                     providerRequestRef=result.requestRef)
    catch ProviderDenied:
        publishAudit(SIGN_DENIED, operationId, safeReasonCode=AUTHZ_DENIED)
        reject issuance
    catch TimeoutOrLostReply:
        publishAudit(SIGN_OUTCOME_UNKNOWN, operationId)
        reconcile provider side; do not claim key was not used
        reject or retry only under controlled policy

    token = assembleCorrectJws(result.signature)
    commitAuthorizedTokenIssuance(verifiedGrant, tokenMetadataRef)
    publishAudit(TOKEN_ISSUANCE_COMMITTED, operationId, grantRef)
    return tokenResponseToAuthorizedClient()
~~~

**Never log `exactJwsSigningInput`, full token strings, or `result.signature` by default.** Even though signatures aren't private keys, pairing full messages with signatures in logs can expose JWTs/PII or create risky correlation trails.

### 17.4. When audit publishing fails mid-flight

Suppose `SIGN_SUCCEEDED` finishes and the AS crashes prior to `TOKEN_ISSUANCE_COMMITTED`. Never assume the client received the token. Reconcile provider requests, AS DB/outbox tables, and bounded HTTP response metrics. Consider a **transactional outbox for AS DB events**, without promising cross-system atomic transactions between KMS and the AS database unless backed by explicit distributed protocols.

### 17.5. Never log raw exception chains verbatim

HTTP/KMS SDK exceptions frequently embed request headers, bodies, or credentials. Instead of:

~~~java
// UNSAFE:
logger.error("KMS failed for token {}", rawJwt, exception);
~~~

log safely:

~~~java
// Illustrative: safe constants/error codes and operation ID only.
logger.warn(
    "KMS sign outcome unknown; operationId={}, keyGroup={}",
    operationId,
    trustedKeyGroup
);
~~~

Bound and validate key group and operation ID strings. Restrict scrubbed exception details to dedicated diagnostic channels only when genuinely required, rather than serializing full `Throwable`s by default.

## 18. Java/Spring Security: validation audits differ from signing audits

### 18.1. RS needs only public verification keys

A Spring Security Resource Server configures trusted issuer/JWKS settings without KMS `Sign` access:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
          jwk-set-uri: https://login.example.com/oauth2/jwks
~~~

This illustrates key sourcing only; RS still requires **audience validators, token purpose checks, scopes, and object/tenant authorization**. Both `issuer-uri` and `jwk-set-uri` come from trusted settings, never `jku` inside raw JWTs.

### 18.2. Which failures should RS log?

| Error category | Safe event / metric | Avoid |
|---|---|---|
| Signature invalid | `JWT_SIGNATURE_INVALID`, issuer config ID, algorithm class. | Printing full token/signature/raw JWT. |
| Unknown `kid` | `JWT_UNKNOWN_TRUSTED_KEY` count per issuer. | Attacker-supplied `kid` in metric labels; fetching arbitrary URLs. |
| Wrong audience | `JWT_AUDIENCE_DENIED` per resource. | Copying unverified claims/PII into audits. |
| Token expired | `JWT_EXPIRED` counter. | Logging raw expired tokens. |
| Insufficient scope | `ACCESS_DENIED_SCOPE`, route template, required scope class. | Exposing full user roles/scopes in public logs. |
| Wrong tenant/object | `OBJECT_AUTHZ_DENIED` with trusted record/tenant ref. | Dumping full orders or PII unnecessarily. |
| Revoked opaque token | `INTROSPECTION_INACTIVE` per issuer/resource. | Leaking token owner/revocation reason to callers. |

Never collapse `SIGNATURE_INVALID` (crypto), `INVALID_TOKEN` (auth), `INSUFFICIENT_SCOPE`, and `OBJECT_DENIED` into one vague "bad key" label that corrupts triage.

### 18.3. Endpoint access auditing needs data minimization

For `GET /api/orders/{orderId}`, log the **route template** rather than raw URLs/queries carrying PII or tokens. When checking service ACLs, record `decision=DENY` plus safe internal subject/object references per policy, omitting full bearer tokens.

### 18.4. Opaque token introspection

If an RS validates opaque tokens via RFC 7662 introspection, `active=false` rejects the caller/context and **is not a signing-key event**. Audit the authoritative layers: introspection decision, AS token/grant state, and resource policy. Where a separate KMS key encrypts token stores, `Decrypt` audits live on that separate layer.

## 19. Threat model for auditing key operations

| Threat / flaw | Consequence | Mitigation |
|---|---|---|
| **Logging raw private keys / JWK `d`** | Leaks issuer key enabling forged tokens. | Never collect key material; secret scanning + emergency rotation. |
| **Logging HS256 secrets / JWK `oct.k`** | Verifier/attacker can forge valid MACs. | Strict allowlisted fields, secret storage, access reviews. |
| **Logging raw access/refresh tokens** | Bearer replay, refresh grant takeover. | Scrub Authorization/bodies; reference-based correlation. |
| **Logging plaintext DEKs or decrypted plaintext** | Compromises encrypted data or master record keys. | Zero payload logging; safe metadata only. |
| **App logs `Sign=SUCCESS` unconfirmed by provider** | Fabricates evidence or masks skipped operations. | Provider-side logs, clear outcome semantics, request correlation. |
| **Provider audit off while app keeps signing** | Forensic blind spot. | Completeness checks, bounded degraded/fail-closed rules. |
| **Application holds archive-delete rights** | Compromised signer erases audit trails. | Separate IAM, WORM/immutable archives, out-of-band copies. |
| **Audit producer identity spoofing** | Attacker injects fake alerts or suppresses alarms. | Authenticated collectors, source verification, signed streams. |
| **JWT `kid` placed in metric labels** | High-cardinality DoS and log injection. | Normalize/cap lengths; keep raw inputs out of metric labels. |
| **KMS `Sign` lacks issuance correlation** | Cannot map signatures to minted tokens. | Operation IDs + AS issuance ledger reconciliation. |
| **Logging timeouts as `FAILED_NOT_EXECUTED`** | Denies signatures that KMS actually produced. | Log `OUTCOME_UNKNOWN` and reconcile provider side. |
| **Counting duplicate events as distinct signs** | False alerts and inflated counts. | Deduplicate by `source_event_id` while keeping distinct `attempt_id`s. |
| **Clock skew** | Corrupted forensic event ordering. | NTP/clock monitoring, occurred vs observed timestamps. |
| **Key policy audits log only "success"** | Hides who added wildcard `Sign`. | Sanitized before/after diffs, approvers, policy versions. |
| **Signer holds KeyAdmin rights** | Compromised AS can wipe keys and logs. | Least privilege, separation of duties, denial tests. |
| **RS granted KMS `Sign`** | Compromised RS impersonates issuer. | Verify-only public keys at RS, tight IAM. |
| **AS signs claims without checking grants** | Over-scoped tokens carry valid signatures. | Issuance policy validation and AS/RS audit correlation. |
| **Treating export attempts as noise** | Misses early exfiltration probing. | Alert on unexpected denied `ExportPrivateKey`/`ReadSecret`. |
| **Overly short audit retention** | Missing evidence on delayed breach discovery. | Risk-based retention and protected backups. |
| **Unbounded indefinite retention** | Accumulates sensitive PII/trace stores. | Data minimization and lifecycle retention schedules. |
| **Hash chain without independent checkpoints** | Attacker recomputes tampered chain cleanly. | Independent attestation keys / pinned checkpoints. |
| **Mistaking intact hash chains for completeness** | Forged or omitted events stay "validly hashed." | Provider sources, authenticated streams, completeness monitoring. |
| **Public JWKS leaks private fields** | Publishes token-signing secret globally. | Automated public-only schema tests + emergency incident plan. |
| **Key rotation logs lack phase visibility** | Unexplained 401/unknown-kid outages. | Key-state/issuer/JWKS/RS canary timeline events. |
| **Audit query API takes raw tokens in URLs** | Tokens leak into HTTP logs and histories. | Internal opaque references behind RBAC query APIs. |

### 19.1. Not every security event is a full incident

A single `ACCESS_DENIED` may be a config typo rather than an attack. Yet an unregistered workload probing key export alongside policy edits and a `Sign` spike forms an urgent chain. Ground conclusions across **multiple sources and evidence quality**.

### 19.2. Protecting privacy inside audits matters just as much

Audit streams often aggregate subjects, tenants, and grants revealing user behavior. Enforce RBAC, justification checks, retention bounds, cross-region controls, and investigator access reviews like sensitive security data—never use "security" as an excuse to collect raw token payloads.

## 20. Incident response: suspected key misuse

### 20.1. Scenario

SOC receives an alert:

~~~text
Time window: 10 minutes
Key: as-jwt-signing K7
Unexpected actor: workload/legacy-batch/prod
Provider Sign succeeded: 4,500
AS access/ID token committed: 1,200
Audit pipeline health: some delay in region B
~~~

Do not jump straight to "3,300 forged tokens exist." Reconcile ID/access tokens, retries, provider audit lags, and legitimate batch jobs first while triaging the anomaly.

### 20.2. Playbook

1. **Validate the alert:** true actor, keyRef/version, data-plane outcomes, and provider timestamps.
2. **Cross-check sources:** KMS/HSM logs, AS signer logs, OAuth grants, IAM diffs, and deployment events.
3. **Contain:** suspend `Sign` for the anomalous workload per approved incident policy without unnecessarily taking down unrelated issuers.
4. **Scope blast radius:** determine whether the key signs ID tokens, access tokens, or client assertions; which audiences/RSs trust it; and active lifetimes/sessions.
5. **Classify compromise mode:** **raw private key leak**, **HS256 shared secret leak**, or **`Sign` API misuse**—each requires a distinct response.
6. **Preserve evidence:** lock down raw provider events, AS ledgers, access logs, and sanitized correlation mappings; block tampering/deletion.
7. **Token/grant containment:** revoke affected tokens/refresh families where applicable; if private bytes leaked, consider emergency cutoff of key trust across all RSs.
8. **Verify RS convergence:** check where tokens signed by the disabled key still pass—JWKS caches across regions, stale auth state, and issuer mappings.
9. **Fix root causes:** eliminate wildcard IAM, lock down workload identities, fix AS policies, harden key custody, and close audit blind spots.
10. **Post-incident review:** measure time-to-detect, time-to-contain, forensic gaps, and add tests/detection rules.

### 20.3. Key compromise vs bearer token theft

A leaked bearer JWT allows replay within its lifetime and claims. A compromised **issuer private signing key** allows minting unbounded forged JWTs until RSs stop trusting that key, often necessitating key rotation/disablement and token reissuance. Never rotate keys system-wide to handle an ordinary session logout when token revocation suffices.

### 20.4. HMAC secret leaks vs public JWK leaks

Public RSA/EC/OKP verification JWKs are meant to be published. **Private JWK `d` or symmetric `oct.k` appearing in public JWKS** is a critical exposure requiring immediate rotation/cutoff, before-and-after JWKS audits, and verifier validation checks.

### 20.5. Suspected tampered audit sources

If a breached AS instance injected false logs, never overwrite original records; segregate source trust, preserve provider logs, and inspect independently. Clearly state **gaps and confidence bounds** in incident reports rather than upgrading unverified events to provider-confirmed successes.

## 21. Test matrix for auditing key operations

### 21.1. Test fixtures and scope

~~~text
Test issuer:    https://login.test.example
Test token API: orders-api
Test signing key: test-as-signing K1, RSA, RS256
Test rotation key: test-as-signing K2
Test HMAC key: test-shared-hmac H1 (not exposed in public JWKS)
Test KEK: test-token-store-kek
Test OAuth client: shop-bff
Test subject: user-test-742
Test tenant: tenant-beta

Actors:
  as-signer-prodlike
  orders-rs-prodlike
  rogue-batch
  key-rotation-controller
  audit-collector
  forensic-readonly

Audit sources:
  KMS test operation log
  AS signing/issuance ledger
  IAM/key-policy change log
  RS validation/authorization decisions
  protected collector/archive
~~~

These run inside an **isolated sandbox/test environment**—never using live production private keys, HMAC secrets, or real raw tokens. Reset key/grant state cleanly and isolate test clocks and trace IDs.

### 21.2. Operation and IAM tests

| Test | Condition | Expected outcome |
|---|---|---|
| AS signer calls `Sign` on allowed key | IAM grants workload permission. | Operation succeeds; actor/key/alg/outcome audited. |
| RS holds public verifier only | Orders RS tries `KMS.Sign`. | Denied; security event logged where supported. |
| Rogue batch invokes issuer key | Actor lacks permission. | Denied; unexpected-actor alert fires. |
| AS signer tries `ExportPrivateKey` | Non-exportable key/operation blocked. | Denied; export-attempt audited and alerted. |
| Auditor tries `Decrypt` on token store | Auditor holds log-read only. | Denied; audit role never grants crypto access. |
| KeyAdmin updates IAM policy | Approved change request. | Sanitized before/after diff, actor, approver, version logged. |
| KeyAdmin grants wildcard `Sign` | Unapproved policy expansion. | Policy gate rejects/alerts and audits attempted change. |
| Expired break-glass role | Token/role past TTL. | Denied and attempt recorded. |
| Dev workload invokes prod key | Environment/identity mismatch. | Denied; identical app name never grants cross-env access. |
| Cross-tenant `Decrypt` | Tenant Beta accesses Tenant Anpha record. | Denied per context/record authorization. |
| HSM key disablement | Approved operator per policy. | State transition audited accurately. |
| Deleting KEK with live data | Wrapped DEKs still unmigrated. | Blocked by dependency/approval guard or safely audited failure. |
| Secret Manager read of H1 | Authorized actor/version. | Read event logs metadata only, zero secret values. |
| HMAC secret exposed in JWKS | JWKS contains `kty=oct`/`k`. | Security gate fails and flags key exposure. |

### 21.3. Event schema, privacy, and correlation tests

| Test | Action | Expected outcome |
|---|---|---|
| Complete `Sign` event fields | Emit `SIGN_SUCCEEDED`. | Includes eventId, timestamp, trusted actor, keyRef, outcome, source. |
| Actor spoofing | Client sends `X-Audit-Actor=admin`. | Collector ignores header as trusted principal. |
| Raw JWT inside exception | Signer throws error carrying request payload. | Logger/event allowlist strips raw token. |
| Raw refresh token | Simulate refresh credential flow. | Audit uses internal grant/family ref only. |
| Private JWK in event | Inject `d`/`k` material. | Schema/logger scrubs or blocks; security test fails. |
| Plaintext DEK in decrypt event | Inject canary DEK. | Zero occurrences in logs, archives, or traces. |
| Sensitive digests | Digest over guessable usernames/PII. | Blocked unless covered by valid policy and protection. |
| Untrusted `keyRef` | HTTP call supplies `keyRef=prod-root`. | AS uses trusted config only; never logs rejected input as active key. |
| KMS request ID correlation | Provider event meets AS ledger. | Joins cleanly via logical operation/attempt per schema. |
| Fake grant correlation | Client submits forged `grant_ref`. | AS verifies server-side; never links to another user's grant. |
| Duplicate delivery | Collector replays identical `source_event_id`. | Aggregates deduplicate while preserving raw evidence. |
| Distinct retry attempts | Retries within same logical operation. | Preserves `attempt-1` and `attempt-2` cleanly. |
| Timeout outcome | KMS signs cleanly, reply dropped. | AS logs `UNKNOWN`; provider reconciliation resolves truth. |
| Token issuance vs `Sign` | `Sign` succeeds, AS DB commit fails. | Never logs `TOKEN_ISSUANCE_COMMITTED` on failed commit. |
| Negative provider events | Unauthorized `Sign`. | Denials logged and alerted alongside successes. |
| Raw token in audit query | Client hits `?token=...`. | Rejected and scrubbed; lookup accepts internal refs only. |

### 21.4. Tamper resistance and audit reliability

| Test | Action | Expected outcome |
|---|---|---|
| Signer deletes archive | Workload IAM attempts log purge. | Denied. |
| Forged event sent to collector | Unauthenticated producer. | Rejected with security alert. |
| Tampered event post-checkpoint | Alter historical record under hash chain. | Integrity check catches failure. |
| Recomputed rogue hash chain | Attacker rebuilds chain lacking trusted checkpoint. | Forensics rejects untrusted chain. |
| Dropped producer events | AS logger disabled while provider `Sign` runs. | Completeness alert fires. |
| Queue overflow | Surge beyond capacity. | Dropped-event metric/alert fires; zero silent loss. |
| Collector timeout | Sink briefly unreachable. | Follows bounded retry/queue policy without dumping raw inputs. |
| Crash post-`Sign` | KMS succeeds, AS dies before commit log. | Reconciliation flags gap/unknown. |
| Out-of-order arrival | Issuance log arrives ahead of `Sign` log. | Correlation holds; never infers causality from ingest order. |
| Clock skew | Producer drifts by 90 seconds. | Drift alert fires; timestamps track source/uncertainty. |
| Log injection | Client input contains newlines/JSON braces. | Escaped/serialized safely within size bounds. |
| Retention reduction | IAM actor lowers retention unapproved. | Denied/alerted; policy change audited. |
| Cross-region audit copy | Logs cross regional boundary. | Data residency and retention enforced. |
| Forensic export | Authorized investigator exports case. | Records approval, manifest/checksum, chain of custody. |

### 21.5. Token and crypto lifecycle tests

| Test | Condition | Expected outcome |
|---|---|---|
| Valid RS256 JWT | AS signs with K1. | RS verifies with trusted issuer JWKS; audit matches. |
| Wrong-audience JWT | `aud=payments-api` sent to Orders. | RS rejects despite valid signature. |
| Wrong-issuer JWT | Unknown issuer token. | Rejected; validation audit does not blame signer compromise. |
| ID token presented as access token | `aud=shop-web` sent to Orders. | Rejected for wrong token purpose/audience. |
| OAuth scope escalation | Client requests ungranted `payments:refund`. | AS never invokes `Sign`; denial audited. |
| Revoked refresh family | R1/R2 revoked. | Issues zero new access tokens; token-store and signer audits stay distinct. |
| K2 prepublished | Public K2 added to JWKS before signing. | Verifiers fetch K2; rollout/canary audited cleanly. |
| K2 signer activated | AS emits `kid=K2`. | Provider calls and AS issuances track K2 consistently. |
| K1 verify-only | Uncompromised K1, live tokens remain. | RS verifies within overlap; AS stops K1 signing. |
| Compromised private K1 | Emergency cutoff. | Every in-scope RS drops K1 within emergency SLA; audited. |
| Random unknown-`kid` flood | Bursts of garbage key IDs. | Bounded refreshes and cardinality guards block amplification. |
| DPoP proof key mismatch | Wrong holder key. | RS rejects with safe proof-validation metadata. |
| mTLS key rotation | Client cert rotated. | Actor/cert binding audited and token rebound per profile. |

## 22. End-to-end test pseudocode and interpreting outcomes

### 22.1. End-to-end evidence for one `Sign` operation

~~~text
test "AS issuance correlates to provider Sign":
    grant = testAS.approveGrant(
        client="shop-bff", scope={"orders:read"},
        audience="orders-api", subject="user-test-742"
    )

    result = testAS.issueSignedAccessJwt(grant)
    assert result.token is not empty

    asEvent = audit.find(
        eventType="TOKEN_ISSUANCE_COMMITTED",
        logicalOperationId=result.operationId
    )
    kmsEvent = providerAudit.find(
        keyRef="test-as-signing/K1",
        requestRef=asEvent.providerRequestRef
    )

    assert kmsEvent.operation == "SIGN"
    assert kmsEvent.outcome == "SUCCEEDED"
    assert kmsEvent.actor == "as-signer-prodlike"
    assert asEvent.grantRef == grant.internalRef
    assert ordersRS.verifies(result.token)
    assert audit.containsNoRawTokenOrPrivateKey()
~~~

### 22.2. Never confuse timeout with confirmed failure

~~~text
test "sign result unknown after lost response":
    provider.completeSignButDropResponse(operationId="O2")
    result = testAS.trySign(operationId="O2")

    assert result.outcome == "UNKNOWN"
    assert audit.has("SIGN_OUTCOME_UNKNOWN", operationId="O2")

    providerEvent = providerAudit.lookup("O2")
    assert providerEvent.outcome == "SUCCEEDED"

    assert not audit.claims("SIGN_NOT_EXECUTED", operationId="O2")
    assert retriesHaveDistinctAttemptIds()
~~~

### 22.3. RS cannot invoke AS signing keys

~~~text
test "resource server has verify permission only":
    K1 = testIssuer.getTrustedPublicJwk()
    assert ordersRS.verifyJwtWith(K1) works

    assert iam.denies(
        principal="orders-rs-prodlike",
        operation="Sign",
        keyRef="test-as-signing/K1"
    )

    assert providerAudit.hasDeniedAttempt(
        actor="orders-rs-prodlike",
        keyRef="test-as-signing/K1"
    )
~~~

### 22.4. Cross-tenant decrypt audit

~~~text
test "tenant-bound KEK cannot decrypt unrelated record":
    betaRecord = encryptForTenant(
        tenant="tenant-beta", data=testPayload
    )

    expectDecryptSuccess(
        actor="allowed-beta-decryptor",
        record=betaRecord,
        trustedTenant="tenant-beta"
    )

    expectDecryptDenied(
        actor="anpha-decryptor",
        record=betaRecord,
        trustedTenant="tenant-anpha"
    )

    assert audit.neverIncludesPlaintextDEKOrRecord()
~~~

### 22.5. Log tampering and missing events

~~~text
test "provider audit reveals missing AS Sign event":
    testKms.signAsAuthorizedAS(operationId="O3")
    testAS.suppressApplicationLogForTest("O3")

    detection.reconcile(
        providerSignOperations,
        asSigningLedger,
        withinConfiguredWindow
    )

    assert detection.hasAlert(
        type="UNMATCHED_SIGN_OPERATION",
        operationId="O3"
    )

test "audit archive is not editable by signer":
    assert iam.denies(
        actor="as-signer-prodlike",
        operation="DeleteAuditArchive"
    )

test "tampered event is detected after checkpoint":
    archive.appendAndCheckpoint(testEvents)
    archive.corruptForIsolatedTest(eventId="E1")
    assert verifyAuditCheckpoint() == INTEGRITY_FAILURE
~~~

### 22.6. What tests prove—and what they do not

Pseudocode is not runnable directly; real integration tests require a test IAM/KMS/HSM sandbox, isolated AS/RS deployments, reliable message buses/collectors, controllable clocks, test keys/tokens, and real backend authorization checks. A test asserting `audit.has(...)` **never validates real provider auditing** if mocked application code generated every event itself. Test **provenance, permission denials, delivery outages, correlation, and forensic integrity**.

**Never run tests using live production signing keys, disable/delete production keys, or attempt extracting real credentials.**

## 23. Case exercises with answers

### Exercise 1 — KMS signs cleanly, AS fails to issue token

~~~text
10:00:00  AS receives a valid grant.
10:00:01  KMS logs Sign SUCCEEDED.
10:00:02  AS database transaction fails.
10:00:03  Client receives HTTP 500.
~~~

**Question:** Can you log `TOKEN_ISSUED=SUCCESS` simply because KMS signed cleanly?

**Answer:** **No.** KMS generated a signature, yet issuance commit and client delivery failed. Emit `SIGN_SUCCEEDED` alongside `TOKEN_ISSUANCE_FAILED/UNKNOWN` per real state, linked via grant record, operation ID, and provider request ID—never conflate the two stages.

### Exercise 2 — Timeout after `Sign`

AS sends `Sign`; KMS finishes signing, yet the network drops the reply and AS retries.

**Answer:** Record the first attempt as **OUTCOME_UNKNOWN** and assign a fresh `attempt_id` to the retry. Provider logs will confirm the first operation ran. Never declare "the key was not used" from a timeout, nor merge separate attempts simply because they share one grant.

### Exercise 3 — Dev workload granted production JWT signing rights

An IAM edit accidentally grants `kms:Sign` on `as-prod-key` to `workload/dev-batch`.

**Answer:** This is a **privilege escalation** warranting immediate alerts even before `dev-batch` signs anything. `KEY_POLICY_CHANGED` must reveal actor, approver, sanitized before/after diff, timestamp, and keyRef. Roll back permissions immediately and audit `Sign` attempts and issuances around that window.

### Exercise 4 — Is scraping public JWKS daily sufficient key auditing?

A team snapshots `/.well-known/jwks.json` once a day with no KMS operation logs.

**Answer:** **No.** Public JWKS shows only public verification keys at sample times—nothing about who invoked `Sign`, `Decrypt`, or edited IAM. You need provider/application operation audits, key activation timelines, permission audits, and AS issuance correlations.

### Exercise 5 — More KMS `Sign` calls than issued access tokens

KMS reports 1,500 `Sign` successes while AS commits 1,200 `ACCESS_TOKEN_ISSUED` records.

**Answer:** **Not enough proof** of 300 forged tokens. KMS may sign ID tokens, metadata, canaries, and retries; AS logs might lag or omit failed issuances. Reconcile logical operation IDs, key purposes, provider request IDs, queue lags, and AS grants before concluding.

### Exercise 6 — Logging a raw JWT Bearer token in audits

A developer proposes putting `Authorization: Bearer T1` inside `SIGN_REQUESTED` to simplify debugging.

**Answer:** **Strictly forbidden.** Live raw bearer tokens can be replayed, and refresh tokens are even riskier because they mint new access tokens. Use RBAC-protected internal token/grant references—keep raw tokens out of SIEMs, tickets, and metrics.

### Exercise 7 — Does a WORM archive prove zero unauthorized signs occurred?

A team sees an immutable archive with zero `SIGN_UNAUTHORIZED` events.

**Answer:** Not necessarily. WORM prevents editing **ingested events**, not proving producers didn't skip logging, KMS data-plane logs were enabled, or queues didn't drop records. Require independent provider audits, completeness metrics, heartbeats, reconciliation, and external evidence.

### Exercise 8 — Attacker weaponizes `kid` into thousands of metric labels

An actor sends millions of JWTs with random `kid` values while RS increments `jwt_unknown_kid_total{kid=...}`.

**Answer:** Classic high-cardinality DoS / telemetry abuse. **Never put raw `kid` inside metric labels.** Cap/sanitize values inside restricted logs, aggregate metrics by trusted issuer/resource, and bound JWKS refreshes.

### Exercise 9 — Compromised K1 kept verify-only

Private issuer key K1 leaked; engineers keep public K1 live for 30 minutes to avoid breaking existing JWTs.

**Answer:** Never mechanically follow normal rotation rules here. Attackers holding private K1 can forge brand-new tokens accepted by RS. Execute an emergency trust cutoff, revocation/reissuance, and verify every RS dropped K1—accepting availability trade-offs per the incident plan.

### Exercise 10 — Right key decryption for the wrong tenant

A token metadata store uses Tenant Beta's KEK. A workload holding broad `Decrypt` unwraps Beta's ciphertext while serving a Tenant Anpha request.

**Answer:** KMS might allow decryption under overly broad IAM, yet **business authorization failed**. Enforce record-level tenant ACLs, AAD/encryption contexts, and scoped key policies; log trusted actor/tenant context and denied/anomalous events **without exposing plaintext or DEKs**.

### Exercise 11 — Should mTLS and DPoP keys be audited identically to issuer keys?

An OAuth client authenticates via mTLS and uses DPoP for sender-bound tokens.

**Answer:** Audit key creation/registration/rotation and proof/auth failures per profile, remembering **these are client/holder keys**, not issuer signing keys. Telemetry differs across OS/TPM/browser/HSM keystores—never treat a DPoP `Sign` event as proof the AS signed an access token.

### Exercise 12 — Investigator access rights

SOC asks for raw refresh tokens across all users to investigate a suspected issuer-key compromise.

**Answer:** Raw credentials aren't required for forensic correlation and worsen replay risk. Share sanitized evidence scoped by case ID, operation ID, client/grant refs, and appropriate permissions; protect original archives with RBAC/retention and audit the export itself.

### Exercise 13 — Audit sink outage during emergency key disablement

An operator disables a suspected leaked key while the audit collector is offline.

**Answer:** Separate **security containment** from durable audit pipelines. Rely on provider-side key-management logs or guarded break-glass procedures—never postpone disabling a compromised key just because the log sink is down, nor falsely declare full audit completion before verifying provider state and reconciling post-recovery.

### Exercise 14 — Does `Sign=SUCCESS` prove user MFA?

KMS signed an OIDC ID token containing `sub=user-742`.

**Answer:** No. KMS sees only the signer workload and byte payloads; user MFA/assurance must be enforced in the OP authentication flow and claims (`auth_time`/`acr`/`amr`) per OIDC profile. A `Sign` audit never replaces user authentication event evidence.

## 24. Implementation checklist for auditing key operations

- [ ] Maintain an inventory of keyRefs, versions, algorithms, purposes, owners, environments, and consumer dependencies.
- [ ] Separate **issuer signing**, **HMAC shared secrets**, **KEK/DEKs**, **OAuth client keys**, **DPoP/mTLS holder keys**, and public JWKS.
- [ ] Log operation metadata only—zero raw private/symmetric keys, HSM PINs, plaintext DEKs, raw access/refresh tokens, or authorization codes.
- [ ] Cover the full taxonomy: create/import/restore, `Sign`/`Verify`, `Encrypt`/`Decrypt`, `Wrap`/`Unwrap`, secret reads, rotate, disable/delete, export attempts, policy edits, and backups.
- [ ] Collect both management-plane and data-plane events matched to verified provider capabilities and risk rules.
- [ ] Include schema version, unique event ID, operation class, phase, outcome, timestamps, trusted actor, keyRef/version, algorithm, and source.
- [ ] Propagate `logical_operation_id`, `attempt_id`, and provider request references to join KMS `Sign` <-> AS token issuance.
- [ ] Derive actor/workload identity strictly from trusted IAM/auth, rejecting HTTP `X-User-Id` or body assertions.
- [ ] Pull keyRef, issuer, audience, token purpose, and policy fields solely from trusted server configs and verified grants.
- [ ] Never use untrusted JWT `kid`/`jku`/`x5u` as key sources, signer keyRefs, or metric labels.
- [ ] Distinguish `REQUESTED`, `SUCCEEDED`, `DENIED`, `FAILED`, and `OUTCOME_UNKNOWN`, especially on KMS timeouts.
- [ ] Never treat `Sign=SUCCESS` alone as `ACCESS_TOKEN_ISSUED` or a valid OAuth grant.
- [ ] Enforce AS client/grant/consent/subject/scope/audience validation prior to signing and audit policy decisions separately.
- [ ] Ensure RS checks issuer public verification keys, `iss`, `aud`, `exp`, token purpose, scope, tenant, and object-level authorization.
- [ ] Keep RS validation/authorization audits distinct from issuer signing audits.
- [ ] Audit RFC 7662 opaque token introspection and RFC 7009 revocation at the token/grant state layer.
- [ ] Pair AS loggers with independent provider-side KMS/HSM logs where supported, verifying actual coverage.
- [ ] Authenticate producers at collectors and validate schemas, sizes, log-injection escaping, and data minimization.
- [ ] Guard archives with RBAC and append-only/WORM controls; bar signer workloads from editing or deleting archives.
- [ ] Use protected hash chains/signed checkpoints for tamper-evidence where needed, using attestation keys separate from issuer signers.
- [ ] Instrument heartbeats, lag, dropped-event metrics, queue retries/reconciliation, and alerts on audit disablement.
- [ ] Deduplicate identical source events without erasing distinct `Sign` attempts bearing unique IDs.
- [ ] Capture timestamps from trusted producers/providers, tracking occurred vs observed times, skew, and ordering uncertainty.
- [ ] Encrypt audits at rest/in transit; apply purpose/privacy-driven retention and scoped investigator access.
- [ ] Require justification, approvals, manifests, checksums, read-only originals, and chains of custody on audit exports.
- [ ] Isolate IAM roles across AS Sign, RS Verify, KEK Decrypt, KeyAdmin, AuditAdmin, and forensic read-only.
- [ ] Alert on every `ExportPrivateKey` attempt, wildcard IAM expansion, and unexpected key disablement/deletion.
- [ ] Bound break-glass privileges by short lifetimes, approvals, and mandatory auditing; never leave standing root admins.
- [ ] Baseline `Sign` volume and provider-issuance reconciliation by key purpose, issuer, region, and deploy windows.
- [ ] Never equate missing audit logs with proof of zero operations without completeness guarantees.
- [ ] Audit full rotation timelines: K2 creation, public JWKS prepublish, signer cutover, K1 stop/retire, and RS canaries.
- [ ] Handle compromised keys separately from planned rotations, tracking trust cutoffs, reissuance, and RS convergence metrics.
- [ ] Include key versions, contexts, and restore checks in KEK/DEK rotate/rewrap audits without logging plaintext DEKs.
- [ ] Test actor spoofing, unauthorized Sign/Decrypt/Export, raw-token leaks, malformed events, and log tampering.
- [ ] Test unknown-outcome timeouts, duplicates/reordering, queue loss, disabled loggers, and provider reconciliation.
- [ ] Test wrong `iss`/`aud`/scope/tenant/token type, signature confusion, refresh-family revocation, and JWKS rotation.
- [ ] Maintain distinct incident runbooks for raw key exfiltration, `Sign` API misuse, token theft, audit tampering, and availability outages.
- [ ] Ensure audit outages never disable JWT signature/issuer/audience checks or relax `Decrypt`/`Sign` restrictions.
- [ ] Whenever key-operation authorization or token trust cannot be verified, **fail closed** per policy.

**Key takeaway:** **Auditing key operations** means recording verifiable evidence across cryptographic usage and key administration by **actor, operation, key/version, decision, outcome, time, and correlation**, while hardening the audit pipeline itself. **A successful KMS `Sign` never guarantees an OAuth token carries valid grants or claims**; reconcile provider logs with AS issuances and RS authorization. **Immutable storage alone does not guarantee every event was written**, requiring independent sources, completeness metrics, and reconciliation. Keep audit trails free of raw keys, JWT/opaque tokens, and unnecessary PII. On suspected private key exposure, execute emergency key cutoff; on stolen bearer tokens, execute token and grant revocation at the proper layer.

## 25. Standards and references

- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key roles, generation, storage, lifetimes, compromise, recovery, and auditing guidance.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** key-management policies, role separation, procedures, and accountability.
- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** Audit and Accountability (AU), Access Control (AC), Identification and Authentication (IA), System and Communications Protection (SC).
- **NIST SP 800-92 — Guide to Computer Security Log Management:** log generation, collection, storage, analysis, retention, and incident handling.
- **NIST SP 800-61 — Computer Security Incident Handling Guide:** incident preparation, analysis, containment, and evidence handling; apply your organization's active revision.
- **NIST SP 800-131A — Transitioning the Use of Cryptographic Algorithms and Key Lengths:** key-strength and algorithm migration.
- **RFC 7515 — JSON Web Signature (JWS):** signing inputs, protected headers, and signature semantics.
- **RFC 7516 — JSON Web Encryption (JWE):** encryption operations and ciphertext authentication.
- **RFC 7517 — JSON Web Key (JWK):** `kid`, `kty`, public/private key parameters, and JWKS representations.
- **RFC 7518 — JSON Web Algorithms (JWA):** `HS256`, `RS256`, `PS256`, `ES256`, key type/algorithm profiles.
- **RFC 7519 — JSON Web Token (JWT):** issuer, audience, expiry, and claims model.
- **RFC 8725 — JSON Web Token Best Current Practices:** key/algorithm confusion, issuer trust, token substitution, and validation.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `at+jwt` token purpose, audience, scope, and RS checks.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** AS/RS/client roles, grants, scopes, and access/refresh token issuance.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer replay/leakage and resource-server error handling.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token and authorization hardening, replay defenses, and OAuth security.
- **RFC 7662 — OAuth 2.0 Token Introspection:** server-side `active`/metadata checks for opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation requests.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** `private_key_jwt`-style client assertions and key roles.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound access tokens and client key roles.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** holder proof keys, replay resistance, and validation.
- **OpenID Connect Core 1.0 / Discovery 1.0:** ID tokens, OP JWKS/issuer trust, and claims verification.
- **OASIS PKCS #11 — Cryptographic Token Interface:** HSM token objects, operation semantics, and key attribute controls.
- **OWASP Logging Cheat Sheet:** what/when to log, integrity, sanitization, and sensitive data exclusion.
- **OWASP Key Management Cheat Sheet:** key access, lifecycle, rotation, storage, and compromise handling.
- **OWASP Secrets Management Cheat Sheet:** access auditing, workload identity, vault usage, and secret rotation.
- **OWASP JSON Web Token Cheat Sheet:** signing keys, token validation, storage, and revocation.
- **OpenTelemetry specification — Logs and Trace Context:** structured log events, severity, trace correlation, and context propagation subject to privacy/security policy.
- **Java Security Reference / Java Cryptography Architecture / Java KeyStore API:** `KeyStore`, `Signature`, `Mac`, `Cipher`, and provider-based operations.
- **Spring Security Reference — OAuth2 Resource Server JWT/Opaque Tokens:** `NimbusJwtDecoder`, opaque introspection, validators, and authorization events.
- **Spring Authorization Server Reference:** OAuth2 token issuance, signing keys/`JWKSource`, and authorized client/grant management.
