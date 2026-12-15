# Suspend key — Temporarily suspending key usage in the cryptographic lifecycle

## 1. What is Suspend key?

**Suspend key** is the action of **temporarily halting permission to use a cryptographic key** under policy, typically to investigate an incident, contain the impact of misconfiguration, execute a controlled change, or limit risk when insufficient information is available to decide on revocation or destruction.

In the **key lifecycle** model, a key can enter the **Suspended** state: key material remains managed and may still exist in the keystore, KMS, or HSM, yet cryptographic usage operations are **denied per the suspension policy**. This state is normally **reversible** after an appropriate approval and verification workflow; by contrast, **destroy** eliminates the key material and is generally irreversible.

Example: an invoice-signing system detects numerous `Sign` requests from a service account outside release schedules. The response team temporarily suspends the signing key and the service account's permissions to stop new signatures while analyzing logs. If the investigation concludes the private key was not exposed and the root cause is fixed, the organization may consider restoring it with approval. If the private key was stolen, **you must never merely re-enable the old key** and treat the incident as resolved.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic connects the entire **generation, provisioning, storage, usage, rotation, revocation, and destruction** cycle with symmetric/asymmetric cryptography, digital signatures, HMAC, KMS/HSM, envelope encryption, access control, and auditing.

> **Principle:** Suspend is a **governance decision that must be enforced on the key-usage path**. Merely writing `status=SUSPENDED` into a database while KMS/HSM still accepts `Sign`, `Decrypt`, or `Unwrap` means the key **has not actually been suspended for security objectives**.

### Learning objectives

After this lesson, learners can:

1. Distinguish **Suspend**, **Disable**, **Deactivate**, **Revoke**, **Compromised**, and **Destroy**.
2. Identify which operations must be blocked immediately and impacts on previously created data/signatures/sessions.
3. Design key suspension and restoration workflows with **IAM, approvals, auditing, and fail closed**.
4. Understand the real-system consequences of disabling a **KEK, DEK, signing key, HMAC key, or static ECDH key**.
5. Build incident runbooks, cutover plans, and negative tests through KMS/HSM APIs.

## 2. Where does Suspend sit in the key lifecycle?

A common lifecycle model distinguishes logical states such as **Pre-activation, Active, Suspended, Deactivated, Compromised, and Destroyed**. Exact names, permitted transitions, and recoverability depend on key management policy and enforcement systems; the diagram below is **conceptual**, not a universal interface across every KMS.

~~~mermaid
stateDiagram-v2
    [*] --> PreActivation: Create/establish key
    PreActivation --> Active: Approve activation
    Active --> Suspended: Risk/policy/emergency requirement
    Suspended --> Active: Security review + approval
    Suspended --> Deactivated: Officially retire from use
    Suspended --> Compromised: Exposure confirmed or concluded
    Active --> Deactivated: End of new-business usage
    Active --> Compromised: Compromise detected
    Deactivated --> Destroyed: Dependencies and retention ended
    Compromised --> Destroyed: Response + destroy per procedure
    PreActivation --> Destroyed: Destroy before activation
    Destroyed --> [*]
~~~

**Not every transition in the diagram is permitted across all standards or products.** For instance, a policy may forbid returning a *compromised* key to active; that state must never be restored merely by clicking an "Enable" button.

### Table distinguishing states and actions

| Concept | Meaning | Reversibility | Example |
| --- | --- | --- | --- |
| **Suspend** | Temporarily block key usability per target/policy | Possible, after review | Halt `Sign` on suspected abuse |
| **Disable** | KMS/HSM product operation or state blocking product-defined operations | Product-dependent | KMS resource set to `Disabled` |
| **Deactivate** | Key retired per lifecycle, specifically no longer used for new protections | Policy-dependent; usually an end-stage | Stop `Encrypt` with DEK v1; may still need `Decrypt` for old data |
| **Revoke permission/grant** | Withdraw permissions of a principal or capability | Can be re-granted after approval | Revoke `kms:Sign` of a compromised workload |
| **Revoke certificate** | Change certificate trust status in PKI | Normally not viewed as a simple "pause" | Revoke signing certificate after key leak |
| **Compromised** | Key no longer meets confidentiality/integrity assumptions or is treated as exposed | **Do not restore trust by re-enabling** | Private key copied externally |
| **Destroy** | Destroy key material via a verified mechanism | Usually irreversible | Delete key material after retention ends |

Key point: **logical lifecycle state** and KMS technical **`Enabled/Disabled` state** are not necessarily equivalent. A KMS may block **all** operations when `Disabled`, while business policy only wants to stop new signing while keeping the ability to verify old signatures with the public key.

## 3. Purposes and reasons to suspend

### 3.1. Emergency suspension triggered by security signals

Common scenarios:

- IAM credentials of a service permitted to call `Sign`, `Decrypt`, `GenerateMac`, or `Unwrap` are suspected exposed.
- Audits detect anomalous cryptographic calls: from an unapproved principal, address, or environment.
- A private key may have been exported to a file, logged, backed up to the wrong place, or embedded in an artifact.
- RNG/DRBG source used for key generation shows signs of flaws weakening generated keys.
- A certificate bound to a signing key requires investigation for identity mismatch or possible revocation.

**Do not wait for investigation completion to isolate when ongoing risk is high.** However, suspension measures must account for availability impact; e.g., disabling a KEK used by thousands of records can prevent the system from decrypting data.

### 3.2. Operational or policy-change suspension

- Major changes to key ownership, access permissions, or usage terms.
- Key used in the wrong environment, wrong tenant, or outside cryptoperiod.
- Preparing to migrate algorithms, key versions, or key storage locations.
- Needing to verify backup/restore quality or resolve an HSM anomaly.
- Investigating an application bug causing business misuse of a key.

For non-emergency cases, use a **change window** and impact assessment. Do not use "Suspend" to replace routine deactivation/rotation when legacy data compatibility periods are needed.

### 3.3. Suspend does not prove the key was compromised

Temporary suspension can be a **precautionary measure** before sufficient evidence exists. Post-investigation outcomes might be no compromise, IAM abuse without material leakage, misconfiguration, or genuine private-key theft. Outcomes lead to **different decisions** on resume, rotate, revoke, or destroy.

## 4. What can a Suspended key still do?

A common mistake is lumping all operations into "the key is inactive" without considering the difference between **creating new protections** and **processing old data/signatures**.

| Operation | Risk while key is Suspended | Conservative default |
| --- | --- | --- |
| **Encrypt** new data | Continues creating ciphertexts dependent on a questioned key | Block |
| **Decrypt** old data | Can yield more plaintext to a compromised principal | Block on security suspension; exceptions must be approved |
| **WrapKey** new DEKs | Creates further dependency on a paused KEK | Block |
| **UnwrapKey** old DEKs | Blocking can stop data reads; opening can expose DEKs | Block by default; separate break-glass decision if permitted |
| **Sign** new content | Produces more signatures carrying legal/business impact | Block |
| **Verify** old signatures with **trusted public key** | Normally needs no private signing key | May continue in independent verification systems, per trust/revocation |
| **GenerateMac** | Produces MACs for new messages when secret is questioned | Block |
| **VerifyMac** with HMAC secret | May need secret/KMS call tied to the same key | Block in KMS if whole key disabled; exceptions need analysis |
| **DeriveKey/ECDH** | Produces more shared secrets/sessions from questioned agreement key | Block |
| **DescribeKey/GetPublicKey** | Metadata/public information | May allow per IAM; does not substitute for usage rights |
| **Admin: rotate/disable/audit** | Incident management | Authorized roles only, logged and approved |

**The default policy on suspected compromise is blocking secret-using operations**, except actions explicitly approved for response/recovery. However, *suspending one specific operation* can be done by revoking grants/IAM instead of disabling the entire key if supported by the product and risk model.

### Distinguish signature Verify from MAC Verify

- **Asymmetric digital signatures:** Recipients normally verify using the **public key**, needing no private signing key. Thus new signing can stop while historical signature verification continues via an appropriate trust system.
- **HMAC:** Both creating and verifying tags rely on **the same secret key**. If KMS blocks the entire HMAC key, MAC verification APIs may also be blocked; never assume it behaves like digital signatures.

Even when old signatures still verify **mathematically**, the system must check **certificates, revocation status, signature timestamps, trust policies**, and key incidents. Suspending a private key **does not automatically revoke a certificate**.

## 5. Suspension mechanisms in KMS/HSM and applications

### 5.1. `Disabled` state is often a blunt technical measure

Some KMS services offer **disable key** and **enable key** operations. Once disabled, cryptographic APIs fail per service semantics. However, never assume:

- The provider has an API named `SuspendKey`.
- Every operation is blocked identically.
- `GetPublicKey`, `Verify`, admin, and restore obey the same rules.
- Disabling takes effect instantaneously and uniformly across all regions/caches/replicas.
- A disabled key has been deleted from devices/backups.

**Check the API documentation, states, effective timing, and consistency guarantees of the actual product.** Never infer a complete mapping from one state value.

### 5.2. Application policy gates must accompany provider-side blocking

~~~mermaid
flowchart TD
    R[Sign/Decrypt/Unwrap request] --> A[Identity + authorization]
    A --> P[Key lifecycle policy gate]
    P -->|Suspended: deny| D[Deny and record audit]
    P -->|Active + right operation| K[KMS/HSM checks IAM + key state]
    K -->|Blocked at provider| D
    K -->|Allowed| C[Cryptographic operation]
    C --> L[Audit, key ID/version, principal, result]
    D --> L
~~~

If you **only** set `SUSPENDED` in a database while the service account still holds permission to call KMS directly, an attacker can **bypass the policy gate**. If you **only** disable KMS while the application holds plaintext DEKs in cache, some operations continue **without calling KMS**.

Therefore, aim for at least these layers:

1. **Control plane** issues signed/authorized suspension decisions with key ID/version, reason, and time.
2. **KMS/HSM policy/state** blocks corresponding operations on the specified key within product capabilities.
3. **Application/data-plane gate** checks current state, exact operation, tenant, and purpose.
4. **Cache/session containment** invalidates or narrows issued key material, grants, sessions, and tokens per incident scope.
5. **Auditing and negative tests** prove requests are genuinely blocked, including direct provider calls.

### 5.3. Suspending a key is not suspending a principal

An adversary may have stolen **IAM credentials** to call multiple keys, or extracted **raw key material**. Disabling one key while credentials still access other keys leaves the incident ongoing. Conversely, locking a service account when the key was exported to a file does not neutralize external copies.

Incident response must identify **what needs isolation**: key, version, principal, grant, certificate, application session, wrapped DEK, plaintext cache, or a combination thereof.

## 6. Impact on DEKs, KEKs, and envelope encryption

### 6.1. Suspending a DEK: record-level data protection

A **DEK (Data Encryption Key)** is normally a symmetric AES-GCM key directly encrypting records. If a DEK is suspected compromised:

- Stop using that DEK to encrypt new data.
- Identify ciphertexts protected by the DEK, corresponding IVs/nonces, and AAD.
- Assess whether the adversary holds a **DEK copy** or historical ciphertexts.
- If the DEK genuinely leaked, evaluate **rotating the DEK and re-encrypting data**; merely stopping new usage does not reverse readability of old ciphertexts.

If the DEK sits **plaintext in application caches**, disabling the KEK in KMS does not immediately stop the application from using the DEK. Design cache invalidation, workload isolation, or data-plane permission revocation.

### 6.2. Suspending a KEK: risk of losing data unwrapping

A **KEK (Key Encryption Key)** protects DEKs via wrap/envelope encryption. Disabling a KEK can cause **Unwrap/Decrypt DEK** via KMS to fail. Consequently, services cannot read records whose DEKs are wrapped by this KEK, even though ciphertexts and wrapped DEKs remain intact.

~~~mermaid
flowchart LR
    DB[(Ciphertext + wrapped DEK)] --> U[App needs to unwrap DEK]
    U --> K{Is KEK suspended?}
    K -->|Yes, API blocked| X[Cannot unwrap; data reads may fail]
    K -->|No and authorized| D[DEK unwrapped under control]
    D --> G[AEAD decrypt data]
    C[Plaintext DEK still in cache] --> G
~~~

Danger point: the **cache** branch lets one service keep decrypting data for a while right after KEK suspension, while a freshly restarted service fails. This creates **inconsistent behavior across instances** and misleads operators about containment effectiveness.

### 6.3. Is break-glass for old data appropriate?

Sometimes an organization needs to **temporarily restore controlled `Unwrap`/`Decrypt`** to recover data, export evidence, or migrate to a new key. This **is not a default exception** when a key is suspected compromised.

A break-glass workflow, if permitted by policy, should include:

- Independent approval, reason, explicit data scope, and time limit.
- Dedicated identity, least privilege, environment restrictions, and full auditing.
- Blocking re-opening of `Encrypt/Wrap` for new data if the goal is solely processing old data.
- Monitoring every usage; re-locking immediately upon completion.
- Evaluating data exposure risk before reusing a questioned key.

**If the KEK/DEK is confirmed compromised, reuse may be prohibited**; follow incident response and key replacement instead of using break-glass to evade security decisions.

## 7. Impact on signing keys, certificates, and digital signatures

A private signing key may sign invoices, JWTs, build artifacts, or server certificates. Suspending a signing key requires examining both **new-signing permissions** and **trust in existing signatures**.

### 7.1. Blocking new signing

- Reject `Sign` in services and HSM/KMS; revoke grants or suspected compromised identities.
- Pause pending signing queues; identify requests submitted **before suspend** that completed afterward.
- Record key ID/version, request timestamp, API result, and artifact/document identifier.
- Never silently return a dummy signature or fall back to an **unapproved** old key.

**Blocking new signing does not delete or erase already-created signatures.** Algorithmically valid signatures may still validate against the corresponding public key.

### 7.2. Verification and certificate status

Using an independent public key, systems can keep verifying old signatures mathematically without the suspended private key. However:

- If private key leakage is suspected, **trustworthiness** of new/old signatures must be assessed by time, certificates, and evidence.
- Revoking certificates via PKI, updating allowlists/JWKS/trust stores, and notifying partners are **separate actions**; suspending a key in an HSM does not update them automatically.
- **Already-signed tokens/JWTs** may still be accepted by recipients until they expire or verification policies update. Suspending signing rights does not automatically revoke issued tokens.
- For long-lived documents, **trusted timestamps and CRL/OCSP** can aid historical signature analysis; a timestamp alone does not prove the key was uncompromised at signing time.

### 7.3. Never swap a signing key with arbitrary other keys by default

When a signing key is suspended, any temporary fallback must be an **approved backup signing key** whose public key/certificate is already trusted by recipients. Never switch automatically to a test key, a key sharing an alias with the wrong algorithm, or an undistributed new key pair.

## 8. Impact on HMAC, ECDH, and established sessions

### 8.1. HMAC keys

HMAC is a symmetric MAC, meaning creator and verifier depend on the same secret key.

- Disabling an HMAC key can block both `GenerateMac` and `VerifyMac` if the provider blocks the whole key.
- Previously sent webhooks/MAC tags may need the old key for verification during retry windows.
- If an HMAC key is suspected leaked, **do not continue blindly trusting MACs** created with that key; evaluate forgery and rotate key versions.
- During key transition, clearly define the acceptance window for `v1`/`v2`, secret distribution conditions, and anti-replay checks.

### 8.2. Static ECDH agreement keys

Suspending a **static ECDH private key** typically aims to stop deriving shared secrets for new sessions. It **does not automatically destroy** shared secrets or traffic keys already derived for running sessions.

If a static agreement private key was stolen, impact on past sessions depends on the protocol (static/static, static/ephemeral, ECDHE) and captured traffic. Never state broadly that suspending an ECDH key makes all old ciphertexts secure again.

### 8.3. Ephemeral keys and TLS

In protocols like TLS 1.3, ephemeral ECDHE private keys typically exist only for the handshake/session lifetime. On detecting long-term compromise, **blocking new handshakes**, replacing authentication certificates/keys, and terminating relevant sessions may matter more than putting each ephemeral key into a `SUSPENDED` resource state.

**Active sessions can continue using derived traffic keys** even after the authentication key used in an earlier handshake is disabled. Scope assessment must cover session lifetimes, connection pools, resumption tickets, and product session-revocation mechanisms.

## 9. Key suspension runbook: from signal to containment

Suspension must be operated as **a repeatable and verifiable procedure**, not ad-hoc manual edits.

### Step 1 — Receive event and identify the exact key

Confirm:

- Actual `keyId` **and** `keyVersion` (not just a repointable alias).
- `environment`, `region`, `tenant`, `purpose`, and `algorithm`.
- Whether key is a **DEK, KEK, HMAC, private signing key, or ECDH key**.
- Owner, custodian, applications, and dependents.
- Risk level/incident ID and reason: suspected compromise, policy bug, planned recovery.

### Step 2 — Assess active usage paths

Map everywhere operations can invoke the key: microservices, batch jobs, CI/CD, HSM partitions, KMS grants, serverless functions, native libraries, caches, secret managers, and backups. Check which operations are actually used and potential availability loss on blocking.

### Step 3 — Decide initial isolation measures

Choose based on goal and product capabilities:

- **Block principal/grant** when the risk source is a compromised identity and blocking all apps is unnecessary.
- **Disable key resource** when needing to block all provider-defined operations.
- **Per-operation policy deny** if only `Sign/Encrypt/Wrap` should stop while keeping a policy-permitted legacy read path.
- **Application kill switch / routing block** for additional business-layer blocking.
- **Revoke sessions/tokens and flush caches** when distributed secrets risk bypassing the provider.

In emergencies, actions may start under pre-defined responder permissions with post-facto approval per policy; **never create permanent unlimited operator exceptions**.

### Step 4 — Execute and verify

- Apply state and IAM/key policies on KMS/HSM/control plane.
- **Negative test** from real application identities against blocked operations on the exact key/version.
- Verify instances, regions, and replicas per provider consistency guarantees.
- Monitor API errors/successes, latency, backup/restore flows, and signing/encryption queues.
- Log before/after audit: who, when, why, what changed, and test results.

**Never test by creating sensitive data or exporting a private key in production** just to "see if it's blocked." Use approved checks and safe test data; when direct negative testing is required, ensure test requests cannot produce business side effects.

### Step 5 — Investigate and manage impact

Assess whether key material actually leaked or only permissions were abused, potentially affected ciphertexts/signatures/tags/sessions, pre-suspend activity, and data outside KMS control.

### Step 6 — Decide next branch

Three primary branches:

1. **Resume:** Incident explained/fixed, key material still trustworthy, approvals and security/availability tests passed.
2. **Rotate/Deactivate:** Key no longer suitable, cryptoperiod ended, or controlled replacement needed; prevent new data creation with the old key.
3. **Compromised/Destroy per procedure:** Key concluded exposed/untrustworthy; replace key material, revoke trust/permissions, handle historical data, then destroy when no dependencies remain.

~~~mermaid
flowchart TD
    Alert[Alert or suspend request] --> Id[Identify keyId + version + principal]
    Id --> Impact[Assess security/availability impact]
    Impact --> Block[Block operations at IAM/KMS/HSM and app]
    Block --> Test[Negative test + audit]
    Test --> Investigate[Investigate key material, permissions, sessions, caches]
    Investigate --> Q{Is key still trustworthy?}
    Q -->|Yes; flaw fixed; approved| Resume[Controlled Resume]
    Q -->|Retire/replace version| Rotate[Rotate / Deactivate]
    Q -->|Exposed or unsafe| Comp[Compromised: replace key + handle dependents]
    Comp --> Destroy[Destroy after data and retention review]
~~~

## 10. Resume key: restoration conditions after suspension

**Resume** must never be "click Enable because the maintenance window ended." It must be a decision **backed by evidence that suspension triggers are resolved** and reopening the key does not reintroduce risk.

### Minimum prerequisites

1. **Root cause identified:** False alarm, IAM misconfiguration, faulty device, or exposed material? Conclusions must rest on proper evidence.
2. **Key material still trustworthy:** No unresolved compromise evidence; if exposed, **generate a new key** instead of resuming the old one.
3. **Independent approval:** Key owner and security authority authorize resume; key custodian executes per procedure.
4. **Permissions fixed:** IAM/grants, network guardrails, service identities, rate limits, and purpose-aligned policies.
5. **Operational readiness:** Applications handle key versions, already-created data, queue backlogs, and traffic spikes on reopening.
6. **Key within cryptoperiod:** Never resume a key past its new-use deadline or already moved into deactivated/compromised.
7. **Verify actual state:** Key enabled if needed, yet only permitted operations work; unauthorized callers remain blocked.
8. **Audit and monitoring:** Record reason, policy version, approver, timestamp, verification tests, and post-resume alerts.

### TOCTOU flaws and state caching

Between an app reading `ACTIVE` from a DB and calling the KMS API, the key may have been suspended. Checking **once** beforehand and then using a cached DEK/handle indefinitely can defeat the suspension decision.

Therefore, design an **authoritative state source**, risk-aligned cache TTLs, invalidation mechanisms, and **enforcement at the operation execution point**. Targets like "block within X seconds" should only be promised once measured on the real configuration, never extrapolated from a single API call.

## 11. Java 11+ example: policy gate rejecting Suspended keys

The following Java example illustrates **rejecting operations on a key in `SUSPENDED`** while checking purpose and cryptoperiod. The code processes mocked metadata only — **no real keys created, no KMS/HSM calls**. It is a supplementary control layer and **cannot replace permissions and states enforced at the provider**.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.EnumSet;

public final class SuspendKeyPolicyDemo {
    enum KeyState {
        PRE_ACTIVATION,
        ACTIVE,
        SUSPENDED,
        DEACTIVATED,
        COMPROMISED,
        DESTROYED
    }

    enum Operation {
        ENCRYPT, DECRYPT, SIGN, GENERATE_MAC, VERIFY_MAC, DERIVE_KEY, WRAP, UNWRAP
    }

    static final class KeyRecord {
        final String keyId;
        final long revision;
        final KeyState state;
        final EnumSet<Operation> allowedOperations;
        final Instant validFrom;
        final Instant newUseUntil;

        KeyRecord(String keyId, long revision, KeyState state,
                  EnumSet<Operation> allowedOperations,
                  Instant validFrom, Instant newUseUntil) {
            if (keyId == null || keyId.isEmpty()
                    || revision < 0 || state == null
                    || allowedOperations == null
                    || validFrom == null || newUseUntil == null
                    || !validFrom.isBefore(newUseUntil)) {
                throw new IllegalArgumentException("Invalid key metadata");
            }
            this.keyId = keyId;
            this.revision = revision;
            this.state = state;
            this.allowedOperations = allowedOperations.clone();
            this.validFrom = validFrom;
            this.newUseUntil = newUseUntil;
        }
    }

    static void requireActiveNewUse(
            KeyRecord key, Operation operation, Clock clock) {
        if (key == null || operation == null || clock == null) {
            throw new SecurityException("Missing authorization context");
        }

        // Fail closed: Suspended and any state other than ACTIVE are blocked.
        if (key.state != KeyState.ACTIVE) {
            throw new SecurityException(
                    "Key is not active: " + key.keyId);
        }
        Instant now = clock.instant();
        if (now.isBefore(key.validFrom) || !now.isBefore(key.newUseUntil)) {
            throw new SecurityException("Outside cryptoperiod");
        }
        if (!key.allowedOperations.contains(operation)) {
            throw new SecurityException("Operation denied for this key");
        }
    }

    public static void main(String[] args) {
        Clock demoClock = Clock.fixed(
                Instant.parse("2030-05-02T12:00:00Z"), ZoneOffset.UTC);
        Instant from = Instant.parse("2030-05-01T00:00:00Z");
        Instant until = Instant.parse("2030-08-01T00:00:00Z");

        KeyRecord active = new KeyRecord(
                "invoice-signing-v3", 17L, KeyState.ACTIVE,
                EnumSet.of(Operation.SIGN), from, until);
        requireActiveNewUse(active, Operation.SIGN, demoClock);
        System.out.println("ACTIVE/SIGN: allowed");

        // New revision record issued by a trusted control plane.
        KeyRecord suspended = new KeyRecord(
                "invoice-signing-v3", 18L, KeyState.SUSPENDED,
                EnumSet.of(Operation.SIGN), from, until);

        try {
            requireActiveNewUse(suspended, Operation.SIGN, demoClock);
            throw new AssertionError("Suspended key must be rejected");
        } catch (SecurityException expected) {
            System.out.println("SUSPENDED/SIGN: denied");
        }

        try {
            requireActiveNewUse(active, Operation.DECRYPT, demoClock);
            throw new AssertionError("Unapproved operation must be rejected");
        } catch (SecurityException expected) {
            System.out.println("ACTIVE/DECRYPT: denied");
        }
    }
}
~~~

**Expected output:**

~~~text
ACTIVE/SIGN: allowed
SUSPENDED/SIGN: denied
ACTIVE/DECRYPT: denied
~~~

### Why is this example insufficient for production?

- The `active` record already in memory still allows `SIGN` because it does not automatically learn revision 18 was published. This **is the exact stale state/cache risk**.
- No **principal identity**, IAM, approval record, tenant scope, audit, or capability to lock a compromised principal.
- Does not call real **KMS/HSM APIs**; an attacker bypassing the application can still use the key if the provider permits.
- Does not solve state-update transactions, multi-region consistency, event ordering, established sessions, or cached material.
- The function only models **new use** when `ACTIVE`; cases requiring historical `Decrypt` or `VerifyMac` when deactivated/suspended need **separate policies**, never ad-hoc exceptions on this path.
- Internal key IDs and policy details should not be exposed to end users if metadata leakage poses a risk; demo messages are for learning only.

In real deployments, the **control plane signs/authorizes the suspension decision**, enforces it at the provider, and pushes signals to services. Any resume policy must verify `revision`, key version, state, and a trusted data source; **never rely on callers passing `ACTIVE` themselves**.

## 12. Permissions and separation of duties during suspend/resume

Emergency and recovery actions carry different risk profiles:

| Role | Reasonable permissions/responsibilities | What should not be granted by default |
| --- | --- | --- |
| **Key owner** | Define risk tolerance, approve suspension scope, decide resume/rotate | Directly hold raw keys or `Decrypt/Sign` rights |
| **Key custodian** | Execute disable/enable, IAM, key policy, and rotation per approval | Sign production data or decide resume while under investigation |
| **Security/incident responder** | Emergency isolation per runbook, preserve evidence, review principals | Permanently destroy keys before assessing dependent data |
| **Application owner** | Shed traffic, update routing, support testing and recovery | Unilaterally alter key state to bypass security decisions |
| **Auditor** | Reconcile timestamps, reasons, requesters/approvers, events, negative tests | Modify audit logs or use private keys |
| **Recovery operator** | Execute granted `Unwrap/Decrypt` inside special windows if any | Expand permissions indefinitely across all data |

### Emergency suspend may need to move faster than standard workflows

Some organizations grant **emergency suspend** rights to responders to stop ongoing damage, while requiring **post-facto approval, time limits, and auditing**. **Resume** permissions should be stricter, since reopening key usage can re-expose the compromise.

**Never share one high-privilege identity** for: key creation, key usage, key policy edits, suspension, restoration, and audit deletion. Assess indirect privilege escalation: who can issue grants to themselves or swap service accounts?

## 13. Logs, alerts, and audit evidence

A sample suspend event at **non-secret metadata** level:

~~~yaml
eventType: KEY_SUSPENDED
keyId: "billing-kek-v3"
keyVersion: "v3"
previousState: "ACTIVE"
newState: "SUSPENDED"
reasonCategory: "SECURITY_INVESTIGATION"
incidentRef: "INC-2030-041"
requestedBy: "security-responder"
approvedBy: "incident-commander"
effectiveAtUtc: "2030-05-02T10:15:00Z"
controlPlaneRevision: 118
providerAction: "DisableKey"
providerResult: "SUCCESS"
negativeTestResult: "DENIED"
correlationId: "request-abc"
~~~

This **is not a specific KMS API schema**; fields must bind to IAM/incident response systems and integrity-protected logs.

### Which questions should audits answer?

1. Who detected, who requested, and who approved the suspension?
2. What are the key ID/version, algorithm, purpose, and environment?
3. Were IAM/key policies modified, provider disabled, or specific operations blocked?
4. Which `Sign/Decrypt/Unwrap` calls were **in-flight** or completed after the decision?
5. Which instances or regions still used cached key material?
6. Were any ciphertexts, signatures, MACs, sessions, or wrapped DEKs generated during the incident window?
7. What were the **negative test** results from real identities and effective provider timestamps?
8. Upon resume/rotation, which investigation evidence, approvals, and policies were applied?

### Monitoring

Set alerts for:

- Anomalous `Sign`, `Decrypt`, `Unwrap` usage preceding suspension.
- Calls to keys reported suspended yet succeeding on the data plane.
- Policy/grant edits or key enables **lacking proper approvals**.
- Keys suspended too long with no follow-up remediation decision.
- Decryption error spikes after KEK disable, stalled signing jobs, incomplete cache invalidations.
- Break-glass `Decrypt/Unwrap` rights staying open past approved limits.

**Never log** private keys, DEKs, KEKs, HMAC keys, ECDH shared secrets, raw reset tokens, sensitive plaintext, or RNG seeds.

## 14. Case study: suspected leak of a software package signing key

Suppose a release pipeline uses **private signing key** `release-signing-v4` in an HSM. An unapproved job invokes the `Sign` API 50 times overnight. The system does not yet know whether the job merely abused permissions or the private key leaked outside the HSM.

### Suspension plan

1. Responders record the incident ID and actual key ID/version; pause the release pipeline.
2. Revoke credentials/grants of the suspect job; block `Sign` on `release-signing-v4` in HSM/KMS per platform capabilities.
3. Prove the block via safe negative tests from the relevant service principal.
4. Trace all 50 signing outputs to artifact IDs/digests, timestamps, principals, and approval workflows; identify which artifacts shipped.
5. Halt new releases; assess clients still trusting `v4` public keys/certificates.
6. If key material remains intact while permissions were abused, decide **whether to resume or move to a new key** per impact and policy.
7. If the private key leaked or is untrusted, generate `v5` in a secure boundary, issue/distribute verification info, update trust, and handle the `v4` certificate per PKI; never resume `v4`.
8. Report and fix root causes: IAM, CI roles, approval of signed payloads, HSM policies, and auditing.

### Limitations of suspend

- **HSM rejecting new signing** does not erase already-issued signatures.
- **Signatures on malicious artifacts** may still be accepted by recipients trusting the old public key. Remediate distribution channels, release metadata, trust/revocation, and notifications.
- Even if a signing key only works inside an HSM and was never exported, API abuse can cause severe harm; **non-exportable does not replace validating content before signing**.
- Switching an alias to `v5` without updating verifiers causes new artifacts to be distrusted or rejected.

## 15. Case study: disabling a KEK causes data outage

An invoicing system uses **envelope encryption**: each record batch is encrypted with a **DEK**, wrapped by **KEK `billing-kek-v3`** in KMS. Security discovers KEK grants are overly broad and chooses to disable immediately.

### What can happen?

| Time | Status | Consequence |
| --- | --- | --- |
| Before suspend | Apps unwrap DEKs normally | Reads/writes succeed |
| Immediately after disabling KEK | KMS rejects related operations per API | Instances needing fresh unwraps may fail |
| Some instances still hold DEKs in cache | May continue decrypting/encrypting with cached DEKs | Blocking KEK **does not guarantee stopping all data access** |
| Service restarts post-disable | Caches cleared, must call KMS | Suddenly unable to read dependent records |
| Decision to rotate/replace KEK | Needs valid unwrap path and rewrap procedure | Never delete `v3` before data is migrated/resolved |

### Designing the response

- Separate **risk from principals/grants** from **risk in the KEK itself**. If only one role was compromised, prioritize revoking that role/grant and monitoring rather than blocking all data access; choice depends on urgency.
- Map **wrapped DEK → key version** to scope impact.
- Reduce uncontrolled cache risk: isolate compromised workloads, enforce appropriate TTL/invalidation, and check instances still holding key material.
- If migrating to another KEK, **rewrap DEKs** via an authorized workflow; ensure data remains accessible before retiring the old key.
- If **DEKs were stolen**, rewrapping under a new KEK does not stop adversaries holding DEK copies; evaluate **replacing DEKs and re-encrypting data**, alongside historical impact.
- Never use permanent deletion to simulate suspend. Deleting a KEK while dependent wrapped DEKs remain can destroy decryption capability.

## 16. Common mistakes

| Mistake | Why it is dangerous | Mitigation |
| --- | --- | --- |
| Only updating DB status to `SUSPENDED` | KMS/HSM may still accept operations | Enforce permissions/state at provider and app |
| Treating KMS `Disable` as equivalent to every suspend policy | May block needed legacy decrypt/verify | Evaluate exact semantics and operations |
| Thinking disabling KEK stops all data access | Plaintext DEKs may remain in cache | Cache/session containment, isolate workloads, verify |
| Thinking suspending a leaked private key makes it secret again | Adversaries retain copies | Generate new key, revoke trust/rights, assess old data |
| Suspending signing key then ignoring old JWTs/signatures | Verifiers may still accept issued artifacts | Handle revocation, trust, expiry, and distribution channels |
| Allowing automatic fallback to old/test keys | Uses unapproved keys | Route by key version and fail-closed policy |
| Destroying KEK "to guarantee it cannot be used" | Risk of unrecoverable data loss | Reversible suspend, inventory wrapped DEKs and retention |
| Not checking other principals/grants | Credentials may still access other keys | Investigate identities, IAM, privilege escalation |
| Ignoring in-flight operations | Signatures/ciphertexts may complete around block time | Reconcile request time, completion time, and audits |
| Ignoring distributed systems and caches | One region/node keeps using old key | Consistency rules, invalidation, and negative tests |
| Resuming right after infra outage clears | May reopen a compromised key | Investigation evidence + independent approval |
| Conflating HMAC with digital signatures | Verify HMAC needs secret; Verify signature uses public key | Design distinct policies per key type |
| Keeping break-glass `Decrypt/Unwrap` open indefinitely | Exception path becomes permanent privilege | Scope/TTL/approval/audit and revoke |
| Never rehearsing suspend/resume | Downtime surprises discovered only during incidents | Test in staging/safely per policy, runbooks, and DR |

## 17. Production checklist for Suspend key

1. **Asset identification:** know exact key ID/version, owner/custodian, algorithm, purpose, environment, and dependents?
2. **Reason:** suspending to investigate compromise, fix IAM, pause business operations, or prepare rotation? Decision backed by evidence?
3. **Operation scope:** must block `Sign`, `Encrypt`, `GenerateMac`, `DeriveKey`, `Wrap`, `Decrypt`, `Unwrap`, `VerifyMac`, or all? Which exceptions are approved?
4. **Actual KMS/HSM behavior:** how does the provider support `Disable`, policy deny, or grant edits? What are effective timing and consistency?
5. **Fail closed:** blocked at both service and provider, negative-tested with real principals, no unauthorized fallbacks?
6. **Compromised principals:** revoked sessions/tokens/grants and checked other keys reachable by that identity?
7. **Caches and key material:** do DEKs/shared secrets/traffic keys or private keys sit in process memory, snapshots, or backups? Remaining usage paths isolated?
8. **Data impact:** for KEK/DEK, know which records become unreadable/unwritable post-suspension and have preservation plans?
9. **Digital signatures:** for signing keys, how are old signatures, artifacts, JWTs, certificates, public keys, and timestamps handled?
10. **Key agreement:** for ECDH/TLS, blocked new sessions and assessed already-issued session keys?
11. **Lifecycle:** governed `SUSPENDED` state, review schedule, and criteria for transitioning to `ACTIVE`, `DEACTIVATED`, or `COMPROMISED`?
12. **Operational permissions:** who can emergency suspend, who can resume, and who approves break-glass? Separation of duties enforced?
13. **Auditing:** logged reason, incident ID, principal, key ID, before/after state, policy revision, API outcomes, and negative tests?
14. **Rollback/resume:** do restoration criteria require trustworthy key material, resolved root cause, and security/availability tests?
15. **Rotation and destruction:** if compromised, replaced material, handled data/trust, and checked retention before destruction?
16. **Testing:** rehearsed KEK disable, caching, multi-region, and in-flight KMS requests?
17. **Compliance:** mapped logical states accurately to product/standard semantics without equating `Disabled` with `Destroyed`?

### Key takeaway

**Suspend key** is a measure to **temporarily pause key usage under control**, not key deletion, nor proof that leaked secret copies are gone. For suspension to take effect, block at **IAM/KMS/HSM and the data plane**, while addressing principals, caches, sessions, and in-flight operations. For **DEKs/KEKs**, suspending can disrupt decryption while cached DEKs remain active; for **private signing keys**, new signing stops while old signatures may continue verifying via public keys; for **HMAC/ECDH**, evaluate secret keys and existing sessions/tags. Resumption is only permitted once the root cause is fixed and key material remains trustworthy; **genuinely compromised keys must be replaced**, never simply re-enabled. Separation of duties, auditing, rotation, recovery planning, and historical data handling turn the Suspended state into an effective key lifecycle governance control rather than an on/off toggle introducing new risks.
