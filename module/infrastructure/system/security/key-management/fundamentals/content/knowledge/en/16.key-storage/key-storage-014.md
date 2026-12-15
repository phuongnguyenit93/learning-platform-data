# Access Auditing for Key Storage — Auditing Cryptographic Key Repository Access

## 1. What Is Access Auditing for Key Storage?

**Access auditing for key storage** is the process of **recording, protecting, reconciling, and analyzing evidence of every security-relevant access, use, or modification involving cryptographic keys and their storage environments**. Its goal is not only answering "who opened the key store?" but also:

- **Who** (principal, workload, admin, service account) made the request?
- **Which asset was accessed** (key ID, key version, KMS/HSM partition, keystore, backup)?
- **What action occurred** (reading metadata, invoking a key, editing policy, creating grants, backup, rotation, destruction)?
- **Why** was it valid (purpose, approval, ticket, emergency session, data scope)?
- **When and from where** (trusted clock timestamp, environment, session, caller origin)?
- **What decision and outcome** resulted (allow/deny, success/failure, provider outcome)?
- **Is the evidence intact, complete, and searchable?**

For example, Billing Service uses KEK `billing-kek-v3` in KMS to unwrap DEKs, which then encrypt invoices via AES-GCM. KMS `Unwrap` logs identify which service account requested unwrapping, yet **do not necessarily capture every subsequent invoice read** if the app keeps plaintext DEKs in RAM/caches. Comprehensive data-access auditing requires **correlating KMS logs with application logs and cache controls**.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, access auditing connects **key storage**, the **key lifecycle** (generation, provisioning, storage, usage, rotation, revocation, and destruction), symmetric/asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, IAM, and incident response.

> **Core takeaway:** **Auditing proves what events were observed and recorded; auditing does not prevent unauthorized actions by itself.** You need **authorization enforcement**, **trustworthy logs**, **anomaly detection**, and **incident response actions** together.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **access-permission audits**, **key-usage audits**, **administrative-change audits**, and **data-access audits**.
2. Identify which events must be logged across KMS, HSM/PKCS#11, Java keystores, applications, and control planes.
3. Design event schemas containing **identity, action, resource, context, decision, outcome, and correlation IDs**.
4. Explain audit blind spots once a **DEK is unwrapped**, keys are cached, or key material is exported externally.
5. Protect logs against tampering/deletion while avoiding accidentally logging **private keys, DEKs, KEKs, PINs, or sensitive plaintext**.
6. Design alerts, reconciliations, verification tests, and responses when anomalous activity surfaces.

## 2. How Does Access Auditing Differ from Access Control?

**Access control** decides whether a request is **allowed or denied**. **Access auditing** creates and preserves evidence of **the request, the decision, and what actually occurred**.

| Component | Core Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the principal? | Workload identity authenticated with cloud IAM |
| **Authorization** | May the principal use that key/operation? | Allow `Sign` but deny `Decrypt` |
| **Business authorization** | Should this content/data be processed for this purpose? | Only finalized invoices may be signed |
| **Access auditing** | Who asked, what was decided, what did the provider do? | Event recording key ID, operation, outcome |
| **Monitoring/detection** | Is there an anomalous usage pattern? | Spike in `Unwrap` outside batch windows |
| **Incident response** | Must we isolate, rotate, or investigate? | Revoke grants and inspect dependent data |

A KMS may return **`AccessDenied`**. That is a **security decision** worth logging, not evidence an adversary read data.

Conversely, an API returning **success** does not prove business validity: a service permitted `Sign` might sign an unapproved artifact. Both **provider logs and business-decision logs** are needed.

### Request Events vs. Completion Events

Never record only a boolean `success=true`. For long-running or retried operations, distinguish:

- **Request received:** request arrived with which ID.
- **Authorization decision:** allow/deny, policy revision, safe reason code.
- **Provider execution:** whether the API actually ran, which operation, and provider result.
- **Business outcome:** invoice issued, data returned to customer, or job rolled back.
- **Final reconciliation:** catching missing/mismatched events across distributed failures.

An "approved" log **does not prove KMS executed**; a "KMS executed" log **does not prove the output was used properly**.

## 3. Which Key Storage Locations Require Auditing?

**Key storage** spans more than an HSM. It includes KMS, keystores, secret managers, backups, and everywhere key copies exist.

| Storage or Usage Path | Observable Audit Trail | Limitations |
| --- | --- | --- |
| **Managed KMS** | API key usage, key policies, grants, states, rotation per provider | Blind to offline operations using already-returned plaintext DEKs |
| **HSM / PKCS#11** | Logins, sessions, object management, `Sign`/`Decrypt`/`Wrap` per firmware/config | Not every token logs every call or captures business context |
| **Java KeyStore/PKCS#12 files** | File opens, process identities, keystore decryption, app events | OS file-open logs do not show how private keys were used inside the JVM |
| **Secret manager** | Reads/rotations/versions/access policies of secrets | Once raw secrets return, downstream usage outside the vault is hard to observe |
| **Database holding wrapped DEKs** | Reads/writes of ciphertexts, wrapped DEKs, key versions | Does not indicate whether DEKs were unwrapped or plaintext read |
| **Backups/DR** | Creation, downloads, copies, restores, deletions, backup permissions | Snapshots may hold secrets invisible to application logs |
| **Application** | Business requests, data scope, decisions, key versions | Must be protected from callers forging events or disabling logs |
| **CI/CD/configuration** | IAM edits, policies, KMS aliases, key-mapping deployments | Does not replace provider logs confirming real operations |
| **Memory/caches** | Controlled cache hit/miss metrics or events | Never dump DEKs/secrets to "audit" memory |

### Avoid Confusing Key Location with Log Source

A KMS may run on HSMs behind the scenes, yet customers receive **service API audits**, not automatically all low-level internal HSM logs. Self-managed HSMs may require configuring a **native audit facility**; never assume one universal log schema across appliances.

**Verify each platform's logging capabilities, activation settings, event coverage, latency, and drop risks.**

## 4. Three Essential Audit Layers

~~~mermaid
flowchart TD
    R[User / workload request] --> A[Application: authentication and business policy]
    A -->|Deny| AD[Application deny audit]
    A -->|Allow| C[Control plane: IAM, purpose, key state]
    C -->|Deny| CD[Policy deny audit]
    C -->|Allow| P[KMS/HSM: key operation]
    P --> PL[Provider log: operation and result]
    P --> D[Application processes ciphertext / signature / plaintext]
    D --> DL[Business outcome + data access audit]
    AD --> SIEM[Collector / SIEM]
    CD --> SIEM
    PL --> SIEM
    DL --> SIEM
    SIEM --> X[Correlate key ID + request ID + time + actor]
    X --> DET[Anomaly detection / response]
~~~

### 4.1. Application Audits

The application knows **document type, tenant, end user, approval state, and business outcome**. KMS generally does not know whether an invoice was finalized or a token was minted for the right audience.

### 4.2. Control-Plane Audits

Captures decisions and changes to **policies, grants, key states, key aliases, owners/custodians, cryptoperiods, and rotation approvals**—vital when an admin can **self-grant privileges**.

### 4.3. Data-Plane / Provider Audits

Records **`Sign`, `Decrypt`, `Unwrap`, `GenerateMac`, `DeriveKey`, `GenerateDataKey`**... per real APIs. Providers differ in logging limits, event granularity, and whether exact key-material versions appear.

**These layers complement each other.** Selecting only one never proves all key access was captured.

## 5. Classifying Events by Risk

Each event class needs matching **priority, retention, and alert routing**.

| Category | Example Events | Why Important |
| --- | --- | --- |
| **Discovery/metadata** | `DescribeKey`, list keys, read key inventory | Reveals system topology even without key exposure |
| **Authentication** | HSM logins, PIN failures, role switches, session opens | Detects anomalous identity usage |
| **Cryptographic use** | `Encrypt`, `Decrypt`, `Sign`, `VerifyMac`, `GenerateMac`, `Derive` | Tracks active usage of key capabilities |
| **Key material exposure** | Exports where supported, backups/restores, plaintext data keys returned | Risk of secrets leaving boundaries |
| **Key lifecycle** | Generate, import, activate, disable, rotate, schedule deletion, destroy | Changes protection or recoverability |
| **Authorization changes** | Grant creation, key/IAM policy edits, role changes, trust updates | Can open unintended key usage paths |
| **Routing/versioning** | Alias swaps, current key versions, JWKS/certificate mappings | Affects new outputs and verification |
| **Incident/break-glass** | Recovery grants, emergency disables, resumes | Needs justification, TTLs, and post-review |
| **Audit infrastructure** | Log config edits, log deletions, stopped collectors, retention edits | Can conceal all activity above |

### Do Not Assume `Verify` or `GetPublicKey` Is Always Harmless

Public keys are public, yet metadata/certificate queries still reveal **system identities or dependency graphs**. Tier alerts by risk—not every public-key read warrants high-severity paging.

### Understand What "Key Export Events" Really Mean

A non-exportable KMS may **offer no API exporting raw KEKs/private keys**, yet `Decrypt` on a wrapped DEK returns a **plaintext DEK** to the application. Audits must account for an API's **actual material effect**, not just whether its name is `Export`.

## 6. Which Fields Must Key-Storage Audits Record?

A useful record includes **identity, policy context, action, outcome, and correlation links**.

| Field | Content | Purpose |
| --- | --- | --- |
| `eventId` | Unique event ID | Deduplication and ingest tracking |
| `requestId` / `correlationId` | Cross-layer linker | Joins app ↔ policy ↔ provider |
| `eventTimeUtc` | Source timestamp with explicit timezone | Timelines and lag detection |
| `observedAtUtc` | Collector receipt time | Measures delay and missing logs |
| `source` | Application, KMS, HSM, IAM, backup | Evidence origin |
| `actor` | Workload/service identity or administrator | Accountability |
| `onBehalfOf` | End user/delegator when verified | Traces back to business request |
| `keyId` / `keyVersion` | Specific resource and material/version | Avoids alias ambiguity |
| `purpose` | Approved usage purpose | Detects cross-purpose misuse |
| `action` | API/operation and event class | Clarifies impact |
| `decision` | Allow/deny or not-applicable | Separates authorization from execution |
| `outcome` | Success/failure/timeout/unknown | Avoids inferring from requests |
| `policyRevision` | Evaluated policy version | Investigates permission shifts |
| `environment` / `tenantScope` | Verified scope | Prevents prod/test/tenant mix-ups |
| `approvalRef` | Related approval or ticket | Dual control and exceptions |
| `providerEventRef` | Matching KMS/HSM event ID | Ground-truth reconciliation |
| `reasonCode` | Denial or action code | Triage and categorization |
| `logSchemaVersion` | Schema version | Parsing historical events |

**Not every event carries every field.** For instance, an HSM sees only token roles and key handles, while the app knows the real tenant. Mark missing fields `UNKNOWN` or `NOT_APPLICABLE` per schema—**never fabricate** principals or approvals just to populate columns.

### Never Log Aliases Alone

Aliases can flip from key v1 to v2 after a request starts. For investigations, log the **actual key resource ID and version used by the provider** where APIs expose it; retain aliases/routing as **supplemental metadata**, never replacing material identifiers.

## 7. Example Audit Event — Authorized KEK Usage

The following YAML is an **illustrative internal schema**, not a standard output from a specific KMS:

~~~yaml
schemaVersion: "1"
eventId: "evt-2030-000042"
requestId: "req-9b6c"
correlationId: "corr-billing-5512"
eventTimeUtc: "2030-05-10T14:20:00Z"
observedAtUtc: "2030-05-10T14:20:02Z"
source: "kms-api"
actor:
  type: "WORKLOAD_IDENTITY"
  id: "billing-reader-prod"
resource:
  keyId: "billing-kek-v3"
  keyVersion: "v3"
  purpose: "DEK_KEY_WRAPPING"
  environment: "production"
  tenantScope: "tenant-a"
action: "UnwrapKey"
authorization:
  decision: "ALLOW"
  policyRevision: "policy-24"
  approvedOperation: "UnwrapKey"
execution:
  outcome: "SUCCESS"
  providerEventRef: "provider-event-ref"
businessContext:
  operationClass: "READ_ENCRYPTED_RECORD"
  approvedDataScopeRef: "scope-ref"
  dataRecordCount: 1
audit:
  sensitivity: "SECURITY_METADATA"
  classification: "RESTRICTED"
~~~

Even with `outcome=SUCCESS`, this **does not prove** the user successfully read the right invoice. KMS sees only its own scope. Correlate with **application data-access events** to verify decryption and delivery occurred.

### What Must Never Be Logged

**Exclude** from logs:

- Raw **DEKs, KEKs, HMAC secrets, private keys, ECDH shared secrets**, or RNG seeds.
- **HSM PINs, passwords, access tokens, session cookies, recovery codes, reset tokens**.
- Plaintext invoices or personal/sensitive data unneeded for auditing.
- Memory dumps, stack traces, or HTTP bodies holding secrets.
- Full **ciphertexts/wrapped keys** unless specifically required and protected.
- **Encryption context/AAD** carrying PII or secrets if systems log those fields.

**Even hashes of sensitive values require caution**: over small or predictable domains, hashes enable guessing. Use event IDs/references, pseudonymization, or threat-modeled digests.

## 8. Who Can Access the Key Store?

Audit **both direct identities and indirect privileges**.

### 8.1. Workload Identities

Microservices hold `Decrypt`, `Sign`, or `Unwrap`. If compromised, KMS logs still record a **valid principal**. Correlate **deploy revisions, request lineage, regions, batch IDs, and business context** to spot abuse.

### 8.2. Key Custodians and HSM Admins

They create keys, edit policies, run backups, rotate, or disable. They **should not hold `Sign`/`Decrypt` by default**. Monitor high-privilege actions and especially **self-escalation**.

### 8.3. Key Owners and Approvers

Owners approve purposes, cryptoperiods, recovery, and destruction. "Approved" events must bind to **immutable requests, key IDs/versions, operations, expirations, and authenticated identities**.

### 8.4. Cloud / Root Administrators

Admins lacking direct `Decrypt` rights who can **edit IAM/key policies, create grants, alter role trust, disable logs, or grant themselves access** require close monitoring.

### 8.5. Backup / DR Operators

Operators able to create/restore backups touch boundaries holding key material per provider mechanics. Classify `Restore` as a high-sensitivity operation, not routine storage work.

### 8.6. Anyone Able to Disable Auditing

**Collector, log-storage, and SIEM admins** can tamper with evidence. Enforce separation of duties so key users cannot **erase their own tracks** undetected.

## 9. Auditing HSMs and PKCS#11

With an **HSM**, a Java app calls PKCS#11 via a provider or native client. Distinguish **app API calls**, **token events**, and **external IAM/role decisions**.

~~~mermaid
sequenceDiagram
    participant App as Java application
    participant P11 as PKCS#11 provider
    participant HSM as HSM token
    participant CL as HSM audit/collector
    participant AL as Application audit
    App->>P11: Signature.initSign(private key handle)
    P11->>HSM: Authenticate/session + Sign mechanism
    HSM-->>P11: Signature or error
    P11-->>App: Result/exception
    HSM-->>CL: HSM event if configured/supported
    App->>AL: Business approval, key ref, request outcome
    CL->>AL: Correlate timestamp/key handle/correlation if available
~~~

### Events to Verify on Each HSM

- Token initialization, partition management, Security Officer logins.
- User logins/logouts, session opens/closes, authentication failures.
- Key generation/import/wrap/unwrap, attribute edits, object deletions.
- Key usage `C_Sign`, `C_Decrypt`, `C_DeriveKey`, etc., **when logged by the product**.
- Firmware, policy, role, backup/restore, and quorum changes.
- Tamper alarms, self-tests, entropy/DRBG warnings, hardware faults.
- Audit logging config and log buffer/export health.

**Never assume every `C_Sign` call emits a standalone HSM audit event.** Devices vary in verbosity and logging levels; check documentation, configuration, testing, and assurance specs.

### Key Handles Alone Are Insufficient for Correlation

In PKCS#11, object/session handles may only have session or token scope. Maintain reliable mappings from **`CKA_ID`, key labels, certificate fingerprints, or provider key IDs** to **key inventory IDs/versions**. Labels may not be unique, and renaming labels does not alter key material.

### Be Careful Logging HSM Errors

Exceptions can leak driver internals, native library paths, token labels, or application inputs. **Sanitize** errors before shipping to central logs; record error class, event code, correlation ID, and vendor reference sufficient for investigation.

## 10. Auditing Managed KMS and High-Privilege APIs

Managed KMS platforms typically emit audits via cloud platform logging. **Exact API names, logging depth, fields, and latency depend on the provider.**

### Monitor Two Operational Groups

**Data-plane cryptographic use**, e.g.:

~~~text
GenerateDataKey / Encrypt / Decrypt
Sign / Verify / GenerateMac / VerifyMac
Wrap / Unwrap / ReEncrypt / Derive (if supported by provider)
~~~

**Control-plane administration**, e.g.:

~~~text
CreateKey / ImportKey / EnableKey / DisableKey
RotateKey / UpdateKeyPolicy / CreateGrant / RevokeGrant
ScheduleDeletion / CancelDeletion / DeleteKey
ChangeAlias / ChangeRole / ChangeAuditConfiguration
~~~

This list is **conceptual**; exact operation names vary across APIs.

### Auditing Key Use Does Not Reveal Inputs

KMS logs `Decrypt` and caller identity without necessarily logging plaintext or ciphertext—that is **a privacy/data-protection feature, not a bug**.

To trace business actions, applications should log **request IDs, data types, versions, and access scopes** without logging secrets. Keep PII out of encryption contexts or request metadata that flows into provider audits.

### Admin Actions Must Be Correlated

A `CreateGrant` command can alter key permissions hours or months later. Audits must monitor not only `Decrypt` calls but **who granted `Decrypt` in the first place**.

## 11. Java Keystores, File Permissions, and Host Audit Blind Spots

When keys reside in **JKS/PKCS#12, PEM, or sensitive files**, auditing faces different limits from HSM/KMS.

### OS File-Open Logs Do Not Prove Key Usage

An OS event showing a process opened `/secure/keystore.p12` may reflect only startup loading. The app may then hold the private key in memory and generate thousands of signatures **without reopening the file**. Auditing usage requires **instrumentation at `Signature`/`Cipher` call sites or gateways**.

### Audit Both File Access and File Modifications

- ACLs, owners, modes, groups, mounts, and process privileges.
- File reads, copies, restores, replacements, and overwrites.
- Keystore password updates, credential sources, and alias edits.
- Backups/snapshots, debuggers, heap dumps, crash dumps, and RAM read paths.
- Secrets injected via env vars, CI/CD, or container volumes.

Not every OS or agent captures all of these events. Choose controls **matching risk**—never claim "OS auditing is on so private keys cannot leak."

## 12. Envelope Encryption: Why KMS Logs Have Blind Spots

**Envelope encryption** uses **DEKs** to encrypt/decrypt data and a **KEK** in KMS/HSM to wrap/unwrap DEKs.

~~~mermaid
flowchart LR
    DB[(Ciphertext + wrapped DEK)] --> App[Application]
    App --> Gate{DEK in cache?}
    Gate -->|No| KMS[KMS/HSM Unwrap DEK]
    KMS --> Cache[Temporary plaintext DEK in memory]
    Gate -->|Yes| Cache
    Cache --> AES[AES-GCM Decrypt + verify tag]
    AES --> Result[Data accessed after business authorization]
    KMS --> KL[KMS audit event]
    Result --> AL[Application data-access audit]
    Cache --> MET[Cache/security telemetry without DEK]
    KL --> Join[Correlate by key version and request]
    AL --> Join
    MET --> Join
~~~

### Two Distinct Facts

1. **KMS observes `Unwrap`**: one unwrap request reached KMS with a logged outcome.
2. **Application observes data `Decrypt`**: may run many times after one unwrap if DEKs are cached.

Never assume:

~~~text
1 KMS Unwrap success == 1 record read
0 KMS Unwraps today == 0 records decrypted today
Disable KEK == all apps instantly stop using cached DEKs
~~~

All three assumptions are **false when plaintext DEKs are cached or held outside KMS**.

### Multi-Layer Audit Design

- Log **unwrap calls** with KEK ID/version and workload identity.
- Log **business data accesses** with access-controlled record/scope references, principals, and decisions.
- Observe **cache policies** (TTLs, aggregate hit/miss counts, invalidations) without printing DEKs.
- Maintain mechanisms to **invalidate cached DEKs** on suspension, compromise, or principal revocation.
- Link **ciphertext ↔ wrapped DEK ↔ KEK version** for investigations and rotation.
- Verify behavior across restarts, failovers, and multi-region deployments.

### Why Not Simply Disable DEK Caching?

Skipping caches narrows blind spots yet increases latency and cost, without eliminating plaintext DEKs in RAM during decryption. Base caching choices on threat models and real controls—**neither inherently wrong nor inherently harmless**.

## 13. Auditing Administrative Privileges: Grants, Policies, and Dual Control

**Control-plane** actions can cause far more damage than thousands of valid data operations—for example, an admin editing a key policy to grant themselves `Decrypt`, using it, and reverting the policy.

~~~mermaid
flowchart TD
    R[Request: permission change / restore / destroy] --> Q[Immutable request: key ID, action, scope, revision]
    Q --> O[Key owner approval]
    Q --> S[Independent security approval when required]
    O --> C{Sufficient authority and still valid?}
    S --> C
    C -->|No| D[Deny and log]
    C -->|Yes| E[Executor checks latest state and revision]
    E -->|Failed| D
    E -->|Passed| K[Execute at IAM/KMS/HSM]
    K --> P[Provider audit event]
    P --> A[Reconcile request/approval/provider outcome]
    D --> A
~~~

### A Trustworthy Approval Audit Trail Needs

- Request ID and **immutable payload** or protected digest.
- Key ID/version, action, principal, scope, and expiration.
- Requester, approvers, and executor—strongly authenticated with valid authority at approval time.
- Policy rules: **two independent people** or bounded emergency access?
- Timestamp, decision, expiry, policy revision, and request state.
- Matching provider event and post-change test results.

### Preventing Self-Approval and Self-Escalation

Dual control fails if one person can:

- Edit approval tables, roles, identity providers, or workflow code.
- Use two accounts under their personal control.
- Edit key policies to grant themselves `Sign`/`Decrypt`/`Unwrap`.
- Delete provider logs or change retention post-execution.

**Audits must track indirect escalation paths**, not just `Decrypt` events.

## 14. Protecting Logs: Integrity, Tamper Resistance, and Queryability

Logs hold sensitive forensic evidence. If attackers can erase or edit logs after abusing keys, initial logging yields no trustworthy investigation trail.

### 14.1. Separate Writers from Storage

Typical architecture:

~~~mermaid
flowchart TD
    K[KMS/HSM audit] --> C[Transport-protected collector]
    A[Application audit] --> C
    IAM[IAM and control-plane audit] --> C
    C --> S[Security log storage with dedicated retention & permissions]
    S --> I[Integrity controls / append-only / WORM where appropriate]
    S --> Q[SIEM search, detection, correlation]
    Q --> IR[Incident response]
    C --> H[Health + lag + missing-events monitoring]
~~~

**Append-only storage**, **WORM/immutable retention**, sequence-number reconciliation, record signing, or hash chains can improve tamper detection depending on system and assurance goals.

### 14.2. What Are the Limits of Hash Chains?

Example:

~~~text
h0 = trustedInitialDigest
h1 = H(h0 || canonical(event1))
h2 = H(h1 || canonical(event2))
...
~~~

A hash chain detects post-write tampering **if a trusted anchor is stored outside the attacker's modification reach**. If an attacker can recompute the entire chain and overwrite the anchor too, the chain proves nothing. It also **never guarantees events were logged in the first place**.

### 14.3. Time Synchronization

Record **UTC timestamps and clock-source accuracy/drift** as needed. Distributed systems experience ingest lag and clock skew; never assume sorting logs from three systems by timestamp alone establishes absolute causal order.

Use **request IDs, event IDs, provider sequences, and causal links** where available; distinguish **event time** from **ingestion time**.

### 14.4. Retention Varies by Purpose

Log retention depends on asset classification, regulatory/compliance mandates, investigation needs, and privacy policies—never assume "keep forever." Designs require:

- Sensitivity classification and **read-only access** for auditors/SOC.
- Retention, legal holds, and expiry deletion workflows.
- Ability to query historical records across schema versions.
- Log backups/DR and restore testing.
- Alerts detecting **stopped collectors** or policy tampering.

## 15. Logging Safely: Audits Must Never Become Secret Vaults

One of the gravest risks in **access auditing for key storage** is logging **the very key material you are protecting**.

### Never Do This

~~~java
// ANTI-PATTERN - DO NOT USE:
logger.info("New DEK: " + java.util.Arrays.toString(dekBytes));
logger.info("HSM PIN = " + new String(pinChars));
logger.info("Decrypted invoice = " + plaintext);
~~~

These lines ship keys, PINs, or decrypted data to **SIEMs, observability vendors, log archives, backups, and broad log readers**.

### Use Minimal Metadata Instead

~~~text
operation: DECRYPT_RECORD
keyId: billing-dek-v7
kekId: billing-kek-v3
actor: billing-reader-prod
tenantScopeRef: tenant-token
requestId: request-123
decision: ALLOW
outcome: SUCCESS
recordCount: 1
~~~

Never log plaintext records or raw keys, and never auto-log **entire request bodies**. Keep PII out of key labels, key IDs, event names, and custom encryption contexts, as those metadata fields propagate across multi-layer logs.

### Data Minimization and Privacy

Investigations sometimes require tracing access by user/tenant, yet logs need not expose **names, emails, or national IDs**. Use **reference IDs, pseudonymization, and query access controls** per policy, ensuring authorized investigators can still resolve identities.

Never mistake pseudonymization for **absolute anonymity**: correlation IDs or tenant references can remain sensitive when joined with external datasets.

## 16. Java 11+: Example Generating Audit Events Without Key Material

This code demonstrates a **policy gate** and audit events for key operations. It **does not create or use real keys**, call KMS/HSM, or replace IAM. Its goal is illustrating **logged denials**, **distinguishing success from allow**, and **logging only permitted metadata**.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public final class KeyStorageAccessAuditDemo {

    enum Operation {
        SIGN, DECRYPT, UNWRAP, CHANGE_POLICY, DESTROY_KEY
    }

    enum State {
        PRE_ACTIVATION, ACTIVE, SUSPENDED,
        DEACTIVATED, COMPROMISED, DESTROYED
    }

    enum Decision {
        ALLOW, DENY
    }

    enum Outcome {
        NOT_EXECUTED, SUCCEEDED, FAILED
    }

    static final class KeyMetadata {
        final String id;
        final String purpose;
        final State state;
        final String approvedPrincipal;
        final long policyRevision;

        KeyMetadata(String id, String purpose, State state,
                    String approvedPrincipal, long policyRevision) {
            this.id = Objects.requireNonNull(id);
            this.purpose = Objects.requireNonNull(purpose);
            this.state = Objects.requireNonNull(state);
            this.approvedPrincipal = Objects.requireNonNull(approvedPrincipal);
            this.policyRevision = policyRevision;
        }
    }

    static final class AuditEvent {
        final Instant eventTime;
        final String requestId;
        final String actorId;
        final String keyId;
        final Operation operation;
        final Decision decision;
        final Outcome outcome;
        final long policyRevision;

        AuditEvent(Instant eventTime, String requestId, String actorId,
                   String keyId, Operation operation, Decision decision,
                   Outcome outcome, long policyRevision) {
            this.eventTime = Objects.requireNonNull(eventTime);
            this.requestId = Objects.requireNonNull(requestId);
            this.actorId = Objects.requireNonNull(actorId);
            this.keyId = Objects.requireNonNull(keyId);
            this.operation = Objects.requireNonNull(operation);
            this.decision = Objects.requireNonNull(decision);
            this.outcome = Objects.requireNonNull(outcome);
            this.policyRevision = policyRevision;
        }

        // Encodes event as fixed-delimiter fields using only
        // trusted synthetic IDs in this example.
        String safeSummary() {
            return "time=" + eventTime
                    + " req=" + requestId
                    + " actor=" + actorId
                    + " key=" + keyId
                    + " op=" + operation
                    + " decision=" + decision
                    + " outcome=" + outcome
                    + " policyRev=" + policyRevision;
        }
    }

    interface AuditSink {
        void append(AuditEvent event);
    }

    static final class ConsoleAuditSink implements AuditSink {
        public void append(AuditEvent event) {
            // Demo only. Production uses tamper-resistant structured
            // loggers/collectors with redaction and health monitoring.
            System.out.println(event.safeSummary());
        }
    }

    static Decision decide(
            KeyMetadata key, String actor, Operation operation) {
        if (key == null || actor == null || operation == null) {
            return Decision.DENY;
        }
        if (key.state != State.ACTIVE
                || !key.approvedPrincipal.equals(actor)) {
            return Decision.DENY;
        }
        // Demo permits UNWRAP only for the approved purpose.
        return operation == Operation.UNWRAP
                && "DEK_KEY_WRAPPING".equals(key.purpose)
                ? Decision.ALLOW
                : Decision.DENY;
    }

    static void handleRequest(
            KeyMetadata key, String actor, Operation operation,
            String requestId, Clock clock, AuditSink sink) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(actor);
        Objects.requireNonNull(operation);
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(clock);
        Objects.requireNonNull(sink);

        Decision decision = decide(key, actor, operation);

        // Demo audits only the DECISION without calling HSM/KMS.
        // Because nothing executed, outcome is always NOT_EXECUTED.
        AuditEvent event = new AuditEvent(
                clock.instant(), requestId, actor, key.id,
                operation, decision, Outcome.NOT_EXECUTED,
                key.policyRevision);
        sink.append(event);

        if (decision == Decision.DENY) {
            throw new SecurityException("Key operation denied");
        }

        // In production, invoke the provider only after this point.
        // Emit an additional EXECUTION result event with
        // providerEventRef and correlationId.
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2030-06-01T12:00:00Z"), ZoneOffset.UTC);
        AuditSink sink = new ConsoleAuditSink();

        KeyMetadata key = new KeyMetadata(
                "billing-kek-v3", "DEK_KEY_WRAPPING", State.ACTIVE,
                "billing-reader-prod", 24L);

        handleRequest(key, "billing-reader-prod",
                Operation.UNWRAP, "req-001", clock, sink);

        try {
            handleRequest(key, "unexpected-workload",
                    Operation.UNWRAP, "req-002", clock, sink);
            throw new AssertionError("Unauthorized actor must fail");
        } catch (SecurityException expected) {
            System.out.println("Denied request confirmed");
        }

        KeyMetadata suspended = new KeyMetadata(
                key.id, key.purpose, State.SUSPENDED,
                key.approvedPrincipal, 25L);

        try {
            handleRequest(suspended, "billing-reader-prod",
                    Operation.UNWRAP, "req-003", clock, sink);
            throw new AssertionError("Suspended key must fail");
        } catch (SecurityException expected) {
            System.out.println("Suspended request denied");
        }
    }
}
~~~

**Illustrative output:**

~~~text
time=2030-06-01T12:00:00Z req=req-001 actor=billing-reader-prod key=billing-kek-v3 op=UNWRAP decision=ALLOW outcome=NOT_EXECUTED policyRev=24
time=2030-06-01T12:00:00Z req=req-002 actor=unexpected-workload key=billing-kek-v3 op=UNWRAP decision=DENY outcome=NOT_EXECUTED policyRev=24
Denied request confirmed
time=2030-06-01T12:00:00Z req=req-003 actor=billing-reader-prod key=billing-kek-v3 op=UNWRAP decision=DENY outcome=NOT_EXECUTED policyRev=25
Suspended request denied
~~~

### What the Example Demonstrates

1. **Allow differs from execution success**: `ALLOW` in the demo means only that the policy gate approved; **no real unwrap occurred**.
2. **Denials carry high audit value**: calls by wrong principals or against suspended keys must be recorded.
3. **Zero secret logging**: no DEKs, KEKs, plaintext, PINs, or access tokens appear in events.
4. **Policy revision** helps investigate why a request failed under a specific policy version.
5. **Time-source considerations**: code uses `Clock` for deterministic testing, while production needs synchronized clocks and skew monitoring.

### Production Limitations to Address

- **Never trust caller-supplied actor, key ID, or request ID**. Pull them from trusted identity providers/control planes, validate formats, and encode/redact before logging.
- `safeSummary()` suits only **controlled demo IDs**; untrusted inputs cause **log injection** via newlines/control chars. Use structured loggers with proper schemas and encoding/redaction.
- **`AuditSink` writes to console**: lacks integrity, durable delivery, retries, backpressure, and failure alerts; never use as a production audit system.
- Omits real key usage, tenant/data scopes, business approvals, cryptoperiods, and provider conditions.
- Lacks a post-KMS/HSM **execution-result event**, provider request ID, and audit correlation.
- If auditing is **mandatory before sensitive operations**, define sink-failure behavior (*fail closed* or durable journal/queue per risk). Never assume `stdout` guarantees saved evidence.
- Does not handle TOCTOU, event ordering, transactions, retries, duplicates, or externally cached key material.

**Lesson:** audit code must **never spread secrets** and must be explicit about **the limits of the evidence it produces**.

## 17. Access Auditing and Key Lifecycle States

A key request valid yesterday can be **invalid today** as key states, cryptoperiods, IAM, or policies shift.

| State / Event | What Audits Must Verify | Risk |
| --- | --- | --- |
| **Pre-activation** | Key unused in production; denials recorded | Premature use before approval |
| **Active** | Exact principal/operation/purpose and validity window | Off-purpose key usage |
| **Suspended** | New operations blocked per policy; denials and exceptions audited | Cache, session, or API bypass |
| **Deactivated** | No new use; legacy decrypt/verify only if allowed | Old writers still using v1 |
| **Compromised** | Investigate all key uses, credentials, wrapped DEKs, trust | Disabling alone while ignoring historical data |
| **Rotation** | New outputs use key v2; v1 data handled per plan | Alias swapped without changing key material |
| **Destroyed** | Provider confirms destruction and zero dependent data remains | Loss of decrypt/restore capability |

### Never Confuse `Disabled` with `Destroyed`

**Disabling** in KMS blocks operations while material persists. **Pending deletion** differs from **destruction completed**. Audits must capture **actual provider states** and transitions, never inferring from UI button labels.

### Auditing After Rotation

Verify:

- Which key an alias pointed to at request time.
- Which key ID/material version **actually generated new ciphertexts/signatures**.
- Which wrapped DEKs still depend on old KEKs.
- Which backups remain unmigrated.
- Which legacy `Decrypt`/`Unwrap`/`Verify` APIs stay enabled.
- Who approved and verified readiness to destroy v1.

## 18. Anomaly Detection: From Logs to Action

Auditing yields high value when **it surfaces shifting risk and triggers timely action**.

### 18.1. Signals to Watch

| Detection | Risk Hypothesis | What to Inspect |
| --- | --- | --- |
| Unusual spike in `Sign` outside release schedules | Signing oracle or abuse | Principal, artifact/digest approvals, pipeline |
| Bulk `Unwrap` in an unfamiliar tenant | Exposed grant or data exfiltration | Scope/tenant, data-access logs, caches |
| `Decrypt` from staging against production keys | Broken boundary or stolen credential | Identity, IAM, network, configs |
| `CreateGrant` immediately followed by `Decrypt` | Self-escalation or flawed workflow | Admin edits, approvals, provider events |
| Burst of `AccessDenied` on one key | Permission probing or misconfiguration | Principal, API sequence, root cause |
| Success on a `SUSPENDED` key | Bypass, consistency lag, or cached secret | Key state, caches, sessions, regions |
| `ScheduleDeletion` on KEK with dependent data | Data-loss risk | Wrapped DEK mappings and backups |
| Auditing disabled or retention edited near key use | Cover-up attempt | Log-admin privileges and timeline |
| Zero provider calls while app still decrypts | Cached DEK or out-of-band execution | App telemetry and data-access audits |

### 18.2. Avoid Arbitrary Thresholds

A legitimate batch job might invoke `Unwrap` thousands of times, whereas **one** unapproved `Sign` on a root CA key is a critical incident.

Tune alerts around:

- **Key purpose/risk tier**.
- Principal and **normal workload baselines**.
- Time of day, region, tenant, and environment.
- Call volume, deny/success ratios, and preceding/following changes.
- Presence of **matching approvals**.
- Actual downstream impact on data/signatures.

### 18.3. Never Look at Events in Isolation

A sequence **`policy changed → grant created → decrypt burst → logging disabled`** is far more alarming than four isolated events. Correlation engines must link events by **actor, key ID, policy revision, and reasonable time windows**, accounting for ingest lag.

## 19. Incident Response Driven by Key Storage Audits

When a key-storage alert fires, first determine **what was genuinely accessed**.

### Conceptual Runbook

1. **Validate the event:** source, key ID/version, principal, API, timestamp, and event ID—never trust only a summary dashboard.
2. **Reconcile identity:** was the principal authorized, or was a credential compromised or self-escalated?
3. **Check nearby changes:** IAM/key policies, grants, aliases, key states, deployments, backups, and log settings.
4. **Controlled containment:** revoke credentials/grants, suspend keys, or block operations per risk tier; weigh KEK availability impacts.
5. **Preserve evidence:** provider logs, application audits, key inventory, approvals, data-access logs, request correlations, and collector health.
6. **Classify impact:** raw private key/KEK/DEK leaked, or API abuse only? Were cached DEKs, signed outputs, JWTs, or wrapped DEKs affected?
7. **Historical data scope:** list impacted ciphertexts, DEKs, signatures, HMAC tags, and ECDH/TLS sessions.
8. **Remediate:** rotate keys/credentials, rewrap or re-encrypt appropriately, revoke certs/JWKS/trust as needed.
9. **Re-verify:** negative tests, cross-region consistency, key states, IAM, audit ingestion, and business recovery.
10. **Postmortem:** evidence report, root cause, impact window, added controls, and owners.

### Distinguishing Compromise Types

| Scenario | What Audits May Show | Investigation Path |
| --- | --- | --- |
| Stolen IAM credential | API calls from valid identity in odd context | Inspect grants and returned outputs, not just raw keys |
| Abused non-exportable signing key | Anomalous `Sign` volume | Which content was signed, where distributed, whether trust remains valid |
| Overly broad KEK unwrap grant | `Unwrap` across excessive scopes | Which DEKs could be unwrapped and matching data |
| Raw DEK leaked from app/cache | Potentially **zero new KMS events** | Heap/crash dumps, app logs, data access, host compromise |
| Key-bearing backup copied | Storage/backup access events | Recoverable material and accessor privileges |
| Compromised HSM admin | Policy/role/backup/destruction edits | Self-escalation, audit integrity, token states |

**Rotation cannot delete already-copied data**, and **disabling a private signing key does not erase issued signatures**. Audits clarify scope without undoing prior exposure.

## 20. Testing Auditing Capabilities in Production

Never see "logging enabled" in a config and stop checking.

### 20.1. End-to-End Trace Verification

~~~mermaid
sequenceDiagram
    participant T as Authorized test workload
    participant App as Application
    participant KMS as KMS/HSM
    participant L as Log collector/SIEM
    T->>App: Test request with request ID
    App->>KMS: Operation using test key
    KMS-->>App: Success or AccessDenied
    App-->>L: Business + decision event
    KMS-->>L: Provider event if supported
    L->>L: Correlate event IDs/key ID/actor
    L-->>T: Verify coverage, latency, and field completeness
~~~

### 20.2. Minimum Test Suite

1. **Allowed use:** valid operations emit matching app + provider events with correlated IDs.
2. **Denied use:** wrong principal, suspended key, or wrong operation emits denials with no unexpected provider success.
3. **Admin changes:** creating/revoking grants, policy edits, alias flips, and disables emit attributed audits.
4. **Approval bypass:** direct provider API calls bypassing workflows are blocked or fire high-priority alerts.
5. **Secret redaction:** synthetic-data tests confirm logs contain zero secrets, PINs, tokens, plaintext, or sensitive HTTP bodies.
6. **Cache paths:** one unwrap followed by many in-app decrypts emits **business data-access events** and cache telemetry.
7. **Collector outage:** dropped connections/full queues alert; mandatory-audit fail-closed policies trigger when configured.
8. **Replay/dedup:** re-sending events does not double-count or fabricate event sequences.
9. **Clock skew:** delayed events still correlate via request IDs and ingestion timestamps.
10. **Tamper simulation:** app/KMS users cannot edit/delete stored logs; audit-config edits trigger alerts.
11. **Backup/restore:** backup/DR accesses and key restores log cleanly and stay traceable.
12. **Lifecycle:** post-rotation, v1 and v2 trace accurately to **actual key material/versions**, not just aliases.
13. **Multi-region:** every region/partition/HSM cluster meets policy log coverage.
14. **Incident tabletop:** reconstruct a simulated key-leak timeline using only existing logs and inventory.

### 20.3. Measuring Audit Quality

| Metric | What It Measures |
| --- | --- |
| **Event coverage** | Share of critical operations emitting events |
| **Ingestion latency** | Gap between event time and arrival time |
| **Field completeness** | Share of events carrying key ID, principal, result, correlation |
| **Deduplication accuracy** | Freedom from retry/collector double-counting |
| **Provider–app correlation** | Share of operations linked across both layers |
| **Tamper resistance** | Who can edit/delete, and whether tampering is detected |
| **Detection effectiveness** | Whether alerts catch simulated risk scenarios |
| **Evidence retrieval** | Ability to query historical events across retention |
| **Secret leakage count** | Policy-violating secrets/PII detected in logs |
| **Missing-event alarms** | Whether stalled collectors trigger timely alerts |

**No single numerical benchmark fits every system.** Target coverage, latency, retention, and alerts must align with key risk tiers and approved requirements.

## 21. Case Study: Detecting Abuse of Billing's KEK

### Context

Billing Service uses a KMS KEK to unwrap invoice DEKs. An IAM misconfiguration grants a test-environment service account `Unwrap` permission on the production KEK.

### Events to Correlate

| Illustrative Time | Source | Event | Significance |
| --- | --- | --- | --- |
| 10:00 | IAM/control plane | `GrantCreated` for test identity | Permissions expanded |
| 10:02 | KMS | `Unwrap` success by test identity | Resource actually executed operation |
| 10:03 | Application | No matching prod business request | Sign of out-of-workflow execution |
| 10:04 | SOC rule | Cross-environment key access alert | Requires immediate investigation |
| 10:07 | IAM | Grant revoked | Specific grant path isolated |
| 10:10 | Incident log | Begin assessing wrapped DEKs and outputs | Cannot yet rule out data exposure |

Timings are illustrative only, not mandatory SLA targets.

### Accurate Analysis

- `Unwrap` success is significant: plaintext DEKs may have been returned **depending on operation semantics**.
- Absence of app read logs **does not prove data stayed unread**, as an adversary holding ciphertexts can decrypt externally with the DEK.
- If **DEKs leaked**, rotating the KEK or rewrapping DEKs alone is insufficient; evaluate replacing DEKs/re-encrypting and historical impact.
- Disabling the KEK globally can break legitimate reads; revoking the specific offending grant may be a more surgical containment depending on severity.
- Audit services holding **cached plaintext DEKs** and any other keys accessible to the test identity.

### Audit Lesson

**Never investigate using KMS logs alone.** Timelines require **IAM changes + KMS usage + application context + key inventory + ciphertext/wrapped-DEK maps**.

## 22. Case Study: HSM Signing Key Used Outside Release Windows

An artifact-signing pipeline uses a non-exportable private key in an HSM. Outside any scheduled release window, monitoring spots multiple successful `Sign` calls.

### Questions to Answer

1. Which principal invoked `Sign`? Which HSM session/role ran?
2. Was the signed digest/artifact ID on an approved release manifest?
3. Did two independent approvals bind the exact manifest where policy requires?
4. What were the key version, certificate, and timestamp?
5. Were any artifacts published or are devices trusting that signature?
6. Did `Sign` access stem from an old grant, policy edit, or stolen credential?
7. How must we suspend the key, revoke credentials, issue a new public verification key, or update trust?

### Limitation

The HSM **cannot tell whether a digest represents a legitimate or malicious artifact**. Audits showing only "HSM signed" **never prove** a release was authorized. Log business approvals, manifest/digest references, artifact provenance controls, and release logs.

Once a private key is compromised, replacing key pairs and updating **certificates/JWKS/trust** is a separate task; historical signatures must be analyzed against timestamps, evidence, and policies.

## 23. Common Mistakes When Auditing Key Storage

| Mistake | Impact | Fix |
| --- | --- | --- |
| Logging only `success=true` | Lacks actor, key, and operation | Explicit schema: identity/action/resource/outcome |
| Treating `allow` as crypto success | Conflates approval with execution | Log decision and provider outcome separately |
| Logging KMS only, skipping app | Misses business context and DEK caches | Correlate KMS + app + data access |
| Logging app only, skipping provider | Misses direct API bypasses | Enforce and log at IAM/KMS/HSM |
| Logging raw DEKs/KEKs/private keys "to debug" | Turns logs into secret vaults | Redaction, safe schemas, tests |
| Logging PINs/tokens or HTTP bodies | Leaks credentials and PII | Field allowlists; exclude sensitive payloads |
| Using alias as sole key identifier | Cannot distinguish v1 vs. v2 material | Log resource ID and material version |
| Skipping deny logs | Blind to permission probing | Log policy denials with flood controls |
| Omitting policy revisions in logs | Cannot reconstruct decision logic | Versioned policies + events |
| Skipping `CreateGrant`/policy-change audits | Admin self-escalation goes unseen | Control-plane audits and alerts |
| Trusting one collector always delivers everything | Silent event loss during outages | Health/lag/coverage monitoring |
| Letting same admin use keys and delete logs | Conceals abuse | SoD, immutable retention, independent audits |
| Relying on hash chains inside attacker reach | Chain can be recomputed and replaced | External anchors and integrity controls |
| Ignoring clock skew | Broken event timelines | Event/ingestion timestamps, request IDs |
| Skipping live HSM/provider log tests | Unsure whether usage actually logs | Test audit mechanisms per product |
| Equating 0 KMS calls with 0 data access | Cached DEKs decrypt outside KMS | Business data audits and cache telemetry |
| Treating `Disabled` as destroyed | Misstates lifecycle and data state | Verify provider lifecycle states |
| Skipping backup/DR reconciliation | Blind to key copies outside primary vault | Audit backups/exports/restores |
| Logging broad tenant/customer PII | Privacy violations | Data minimization, access controls, retention |
| Missing alerts when logging is turned off | Attackers blind defenders | Audit-the-auditor and tamper alerts |
| Assuming API success proves business validity | Signing/decrypt oracles | Business approvals and auditing |
| Purging logs too early or keeping forever | Missing evidence or excess data risk | Policy-driven retention and legal holds |

## 24. Checklist for Implementing Key Storage Access Auditing

1. **Inventory:** key IDs, versions, purposes, owners, custodians, environments, tenants, locations, and dependencies mapped?
2. **Access-point map:** covered KMS APIs, HSM/PKCS#11, file keystores, secret managers, backup/DR, admin consoles, and caches?
3. **Event coverage:** logging metadata reads, key use, policy/grant edits, key states, rotations, restores, and destruction?
4. **Identity:** authenticated principals attributable? Service accounts and shared admin credentials tracked?
5. **Business context:** data class, business approvals, purposes/scopes logged without leaking plaintext or unnecessary PII?
6. **Resources:** events record **exact key IDs/versions** used, not merely aliases or token slots?
7. **Decisions/outcomes:** distinguishes requests, allow/deny, provider execution, success/failure, and business outcomes?
8. **Correlation:** request IDs/event IDs link app, IAM, and KMS/HSM while tolerating delayed arrivals?
9. **KMS/HSM capability:** verified which events the vendor supports and confirmed logging is enabled?
10. **Java keystores:** for file/JVM-resident keys, usage audited at call sites rather than only at file open?
11. **DEK caches:** business data-access audits and cache policies eliminate KMS blind spots?
12. **Least privilege:** workloads restricted to needed keys/operations; custodians barred from default `Decrypt`/`Sign`?
13. **Indirect access:** monitoring admins editing IAM, grants, role trust, workflows, and audit policies?
14. **Dual control:** restores, exports, destruction, and high-risk signing require independent logged approvals linked to requests?
15. **Secret safety:** tested redaction blocking raw keys, HSM PINs, session tokens, plaintext, and sensitive context/AAD?
16. **Integrity:** log stores enforce separate permissions, protected retention, tamper detection, and admin audit evidence?
17. **Time:** UTC, source time, ingestion time, skew/lag tracking, and IDs support accurate timelines?
18. **Retention:** retention and legal holds defined with independent query rights and expiry deletion?
19. **Detection:** risk-tiered alerts catch anomalous `Sign`/`Unwrap`, cross-env access, and grant escalation?
20. **Incident response:** runbooks handle exposed IAM credentials, KEKs/DEKs, signing keys, HMAC keys, and recovery secrets?
21. **Rotation:** reconciled new outputs using new versions, legacy access, and wrapped DEKs still referencing old keys?
22. **Destruction:** verified provider confirmation, dependency checks, and backup/DR before concluding destruction?
23. **Negative tests:** wrong principal, tenant, purpose, operation, suspended key, and API bypasses rejected and logged?
24. **Collector faults:** ingestion, missing events, disk/queue/backpressure monitored with fail-closed rules where mandatory?
25. **DR drills:** restoring vault/logs preserves key metadata, approvals, and provider history for investigations?
26. **Periodic reviews:** owners/custodians/security/auditors regularly reconcile logs, policies, inventory, and anomalous access?

### Key Takeaways

**Access auditing for key storage** is the evidence system showing **who requested or executed which operation on which key, under which permissions and policies, with what outcome**. Distinguish **authorization decisions** from **executed operations**, and link **application audits, control-plane audits, and KMS/HSM provider logs**. In **envelope encryption**, KEK `Unwrap` logs **do not capture every use of cached DEKs**—supplement with application data-access audits. Logs must be **complete yet data-minimized**, free of raw keys, HSM PINs, tokens, or plaintext, and protected from editing/deletion under clear retention. Auditing achieves real value only alongside **IAM least privilege, key owner/custodian governance, dual control, anomaly monitoring, compromise response, rotation, and historical data checks**. The ultimate goal is not "more logs," but **reliably reconstructing and proving what happened to cryptographic keys—and catching unauthorized activity early**.
