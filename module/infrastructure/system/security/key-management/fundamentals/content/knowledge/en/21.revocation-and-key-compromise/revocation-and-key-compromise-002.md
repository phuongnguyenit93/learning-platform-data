# Indicators of Compromise — Recognizing When Cryptographic Keys May Be Exposed or Abused

## 1. What is an indicator of compromise?

An **indicator of potential key compromise** is an observation or piece of evidence giving an organization reason to suspect that **cryptographic key material has lost confidentiality, key-usage capability has been hijacked, key control policies have been bypassed, or key-related security guarantees can no longer be trusted**.

An indicator **does not necessarily prove raw key bytes were copied**. For example:

- The system detects anomalous `Sign` calls using a private key in an HSM. That may be **abuse of signing permissions**, even if key material never left the HSM.
- A log file contains a plaintext AES DEK. That is **evidence of key material appearing outside its permitted boundary**, even if it is not yet known who read the log.
- IAM records `AccessDenied` for hundreds of `Decrypt` requests. That is an **indicator of permission probing or misconfiguration**, not proof that data was decrypted.
- An AES-GCM nonce is repeated under the same DEK. The system can lose cryptographic guarantees even with **no evidence the raw key was stolen**.

This lesson belongs to the **Revocation and compromise** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module. Its goal is to identify risks across the entire key lifecycle—from **generation, provisioning, storage, usage, rotation, and revocation to destruction**—connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, and auditing.

> **Investigative principle:** Distinguish **indicator**, **hypothesis**, **confirming evidence**, **actual impact**, and **response decision**. Never infer an unproven conclusion from a single log entry or a single alert.

### Learning objectives

After this lesson, learners can:

1. Classify indicators of **key-material exposure, unauthorized key use, policy compromise, cryptographic failure, and trust compromise**.
2. Identify telemetry sources from **KMS, HSM/PKCS#11, IAM, applications, CI/CD, filesystems, backups, and PKI**.
3. Understand indicators specific to **DEKs, KEKs, private signing keys, HMAC keys, KDF masters, and key-agreement keys**.
4. Assess **evidence quality, confidence, false positives, and priority**.
5. Design event schemas, correlation rules, and alerts that **do not log raw keys or sensitive plaintext**.
6. Perform **evidence preservation, permission isolation, and rotation/revocation** tailored to the incident type.
7. Test detections and build a checklist to distinguish **“no events occurred”** from **“no observation path exists”**.

## 2. Distinguishing incident, indicator, suspicion, and confirmed compromise

| Concept | Meaning | Example |
| --- | --- | --- |
| **Indicator** | An observation requiring clarification | A new role calls `Decrypt` late at night |
| **Detection/alert** | A rule or system raising a signal | SIEM fires an alert exceeding baseline |
| **Suspicion** | A plausible risk hypothesis lacking full conclusion | Reader credentials suspected stolen |
| **Confirmed misuse** | Evidence that an unauthorized key operation occurred | Provider records `Sign SUCCESS` on an unapproved manifest |
| **Confirmed material exposure** | Evidence that raw secret/private material exists outside its permitted zone | Raw DEK appears in a public artifact |
| **Impact assessment** | Identifying affected data/trust/outputs | 200 wrapped DEKs may have been unwrapped |
| **False positive** | An explainable signal shown by evidence not to be malicious | Approved batch migration called `Decrypt` 10,000 times |
| **Unknown** | Missing telemetry to confirm or rule out | KMS logs did not capture a set of APIs during the incident window |

### “Suspected compromise” does not mean waiting for certainty

For high-risk keys, **waiting to confirm raw key theft** can allow further damage. The incident team can **revoke credentials, block grants, pause new-use, and generate replacement keys** according to risk tier while continuing the investigation.

### “No evidence” may mean “unobservable”

An HSM might not log every `C_Sign` call; an application might cache a DEK and decrypt offline without calling KMS. Therefore:

~~~text
No KMS Decrypt seen today
    ≠ no AES Decrypt at the application.

No ExportRawPrivateKey seen
    ≠ no unauthorized signatures.

No successful API seen in missing logs
    ≠ proof that no API succeeded.
~~~

**Conclusions must state telemetry scope and limitations clearly.**

## 3. Which assets are “compromised” and what are the risks?

It is not only secret material. An incident can touch multiple layers.

| Asset or permission | What must be protected | Notable indicators |
| --- | --- | --- |
| **Raw symmetric DEK** | Confidentiality of encrypted data | DEK in logs, dumps, or out-of-policy secret stores |
| **KEK in KMS/HSM** | Path wrapping/unwrapping multiple DEKs | Unusual `Unwrap`, policy changes, admin key export |
| **Private signing key** | Authority to produce trusted signatures | `Sign` outside workflows, modified certificates/JWKS |
| **HMAC secret** | Message authentication between parties | Valid HMAC from unknown source, partner leak, replay |
| **KDF master/seed** | Origin of multiple subkeys | Root/PRK/seed appearing in artifacts or memory |
| **Agreement private key** | Shared secrets/session establishment | Key material leak, wrong peer trust, session anomalies |
| **IAM credential/grant** | Authority to invoke operations | Stolen credentials, overly broad role trust |
| **Key policy/alias** | Mapping and usage constraints | `ChangePolicy`, `CreateGrant`, alias changed outside change request |
| **Backup and recovery media** | Key copies for recovery | Snapshots downloaded externally, unauthorized restores |
| **Audit pipeline** | Trustworthy evidence | Logging disabled, event gaps, retention altered |

**A single incident can affect multiple assets simultaneously.** For example, abuse of `Unwrap` permissions can **expose plaintext DEKs** even while the raw KEK inside the HSM remains non-exportable.

## 4. Building a threat model before reading logs

A secure key management system must know:

- **Who holds legitimate permissions?** Workloads, key owners, custodians, auditors, incident responders.
- **Where do keys reside?** Managed KMS, HSM/PKCS#11, Java keystores, secret managers, mobile clients, memory/caches.
- **Can keys cross boundaries?** Raw export, wrapped export, `GenerateDataKey`, backup/restore.
- **Which operations cause impact?** `Encrypt`, `Decrypt`, `Sign`, `GenerateMac`, `Wrap`, `Unwrap`, `Derive`.
- **Which data depends on them?** Ciphertexts, wrapped DEKs, tokens, signatures, TLS sessions, published artifacts.
- **What indirect permission paths exist?** Modifying IAM, creating grants, CI/CD deploys, process debugging, log admin.
- **What happens when logs are absent?** Cached keys, offline cryptography, network outages, missing collectors.

~~~mermaid
flowchart TD
    K[Key material and key usage] --> Storage[KMS/HSM/keystore/backup]
    K --> App[Application + in-memory DEK]
    K --> Trust[Certificate/JWKS/partner trust]
    Storage --> LS[Provider and admin audit]
    App --> LA[Business requests and host telemetry]
    Trust --> LT[PKI/JWKS/issuer change logs]
    LS --> Correlation[Correlate key ID/version + principal + time]
    LA --> Correlation
    LT --> Correlation
    Correlation --> Hypothesis[Compromise hypothesis]
    Hypothesis --> Action[Isolate + investigate + remediate by impact]
~~~

**No single log source observes every key-related action.** Models must reflect the real system rather than taking cloud provider A's API list to guess how device B behaves.

## 5. Which telemetry sources are trustworthy and which have blind spots?

| Source | What it can prove | What it cannot prove by itself |
| --- | --- | --- |
| **KMS API logs** | Principal/request/key operation and result if enabled and supported | Local AES-GCM using a DEK already returned to a client |
| **HSM native audit** | Token logins, admin actions, object operations, key usage depending on device | Business context and exact approved artifact |
| **IAM/control-plane logs** | Who created grants, altered key policies, role trusts, and resources | Whether raw keys were actually extracted via another API |
| **Application/gateway** | User/tenant, data scope, business approval, and outcome | Whether the provider actually performed the crypto operation, if app logs err |
| **Host/EDR/OS audit** | Processes, file reads, debuggers, snapshots, dumps, network | Whether raw material was definitely read from memory |
| **Secret manager** | Secret access/version/rotation | Subsequent uses of the raw secret after retrieval |
| **CI/CD, config audit** | Deployed revisions, environment variables, artifact publication | Who actually called offline decryption |
| **Database/object storage** | Reads of wrapped DEKs/ciphertexts, snapshot exports | Reading ciphertext does not equal successful decryption |
| **PKI/JWKS** | Changes to public keys, certificates, and trust | Whether the private signing key was copied |
| **Backup/DR** | Backups, downloads, restores/replications | Whether copies of the secret outside that backup were deleted |

### Provider success differs from application success

A `Decrypt SUCCESS` event at KMS shows that **the provider processed the request per API semantics**, not necessarily that the end user was authorized to read that record. Applications must log **business authorization** and data-return outcomes separately.

An `AccessDenied` shows the operation **was rejected at the recorded enforcement point**. It does not by itself prove the caller could not obtain the same data via another API.

## 6. Indicators of key material appearing outside protected boundaries

This group is usually **high priority** because once a secret has been copied, revoking API access at the source may no longer stop an adversary from using the copy.

### Places to monitor

1. Raw DEK, KEK, HMAC secret, private key, or seed written to **application logs**.
2. PEM private keys, PKCS#12/JKS with exposed passwords, or key bytes in **public repositories**.
3. Docker image/container layers, build artifacts, CI job outputs, or IaC state containing keys.
4. Crash dumps, heap dumps, core files, or debugger sessions exfiltrated.
5. Backups, snapshots, and object versions containing key material read by unauthorized principals.
6. Clipboard, terminal history, process arguments, or temporary files holding secrets.
7. Raw key exports from export-capable systems occurring without approval.
8. Private keys imported into an HSM where the **pre-import copy** still exists.
9. Recovery shares/escrow material collected in violation of policy.
10. Key bytes sent over chat/email/tickets or HTTP requests without secret-protection workflows.

### Judging severity accurately

Detecting **a pattern resembling a private key** is only an **initial signal**. You must verify whether the artifact actually holds a valid, active key associated with production resources or merely a **test fixture/public example**.

**Do not re-print secrets into logs or SIEM for “verification.”** Use restricted secret-scanning workflows, artifact/byte-range references, and policy-designed fingerprints or evidence without spreading raw material.

### Never assume “safe because the file was deleted”

Once a raw secret appears in a repo/log, it may exist in **git history, forks, caches, archived logs, backups, or downloaded copies**. Investigate, rotate, and revoke appropriately rather than merely deleting the visible line.

## 7. Indicators of anomalous KMS key use

KMS is typically a primary observation point for KEKs and cryptographic APIs.

| Signal | Hypothesis | Checks to perform |
| --- | --- | --- |
| `Decrypt`/`Unwrap` from an uncommon service | Credential leak or overly broad grant | Principal, key ID, IAM policy history |
| Burst of `Unwrap` in a short window | Data/DEKs may be harvested | Business batch approvals, wrapped DEK scope |
| `Sign` calls outside release schedule | Signing oracle abused | Manifest approvals, release pipeline |
| Spike in `GenerateDataKey` | Plaintext DEKs may be over-provisioned | API semantics, workload, tenant |
| `CreateGrant` followed by many `Decrypt` | Self-escalation or abnormal change | Approver, actor, policy revision |
| Unexpected `DisableKey`/`ScheduleDeletion` | Availability sabotage or cover-up | Change ticket, owner, dependencies |
| Alias switched from prod key to unknown resource | Redirecting key usage | Before/after mapping, environment |
| Repeated denies across multiple key IDs | Permission probing or misconfiguration | Key enumeration, user agent, host |
| Usual logs missing | Collector/configuration failure | Health checks, baseline event flow |

### Do not over-infer

- A `Decrypt SUCCESS` on a **KEK/managed key** does not by itself prove the raw KEK left the system.
- `GenerateDataKey` may return a **plaintext DEK** to the client, depending on the API; distinguish this from exporting the KEK.
- A legitimate business batch may call `Decrypt` thousands of times; high volume **is not automatically an attack**.
- Many `AccessDenied` events may stem from an **IAM misdeployment**, though it still warrants investigation.

**Every alert should include a risk rationale and corroborating context, not just an arbitrary threshold.**

## 8. Indicators of HSM/PKCS#11 abuse or lost assurances

An HSM can hold private keys non-exportably, yet compromise paths remain:

- **Security Officer** or key custodian logins at invalid times or from invalid devices.
- Multiple failed HSM PIN attempts, role changes, or abnormal sessions.
- `C_Sign`, `C_Decrypt`, `C_DeriveKey`, `C_WrapKey`/`C_UnwrapKey` invoked outside allowlists, **if the device audits these operations**.
- Creating/importing/deleting objects, altering attributes, changing wrapping keys or key aliases outside change requests.
- Backup/restore or cluster replication to unintended devices/partitions.
- Changes to firmware, mechanism policy, or audit configuration.
- Tamper alarms, self-test errors, entropy/DRBG failures.
- Full log buffers, stopped audit daemons, HSM clock drift, or desynchronization.
- Out-of-band management paths used without authorization.

### Attributes to correlate

| Typical attribute | Role in assessment |
| --- | --- |
| `CKA_EXTRACTABLE` | Ability to wrap/export material off the token per policy |
| `CKA_SENSITIVE` | Restricts querying raw key value |
| `CKA_SIGN`/`CKA_DECRYPT` | Key object permitted to perform corresponding operation |
| `CKA_WRAP`/`CKA_UNWRAP` | Key used to protect/recover other keys |
| `CKA_DERIVE` | Capability to derive new key material |
| `CKA_ID`/`CKA_LABEL` | Object mapping; **uniqueness not guaranteed** |
| `CKA_ALWAYS_SENSITIVE`/`CKA_NEVER_EXTRACTABLE` | Provenance under token semantics; **does not prove history prior to import** |

**Never assume every HSM logs every API call.** Verify actual device configuration and documentation; never infer an operation did not occur from missing events.

### A tamper alarm is not a single conclusion

An HSM may zeroize material or lock operations under certain tamper conditions; exact behavior depends on model, firmware, and configuration. **Never claim keys were destroyed or unexposed** before reading device evidence and following the vendor's incident procedure.

## 9. IAM and control plane: indicators of permission bypass paths

Many incidents begin not by breaking cryptography, but via **indirect permission paths**.

### Typical sequence

~~~mermaid
sequenceDiagram
    participant A as Suspect principal
    participant IAM as IAM/key policy
    participant KMS as KMS/HSM
    participant SOC as Detection
    A->>IAM: ChangePolicy/CreateGrant allowing Decrypt
    IAM-->>SOC: Administrative audit event
    A->>KMS: Decrypt/Unwrap with new permission
    KMS-->>SOC: Cryptographic use audit event
    A->>IAM: Revoke grant/restore policy
    IAM-->>SOC: Administrative audit event
    SOC->>SOC: Correlate actor, key, time, and approval
~~~

### Which permissions should be checked?

- Who can `CreateGrant`, modify key policies, alter IAM trusts, or modify roles?
- Who can **impersonate workload identities** and obtain service tokens?
- Who can modify code in the encryption/signing gateway and deploy it?
- Who can use **break-glass roles**, under what conditions, and who approves?
- Who can disable auditing or shorten retention?
- Can anyone **swap a key alias** without changing material?
- Can a staging principal pivot permissions into production?

A role **currently lacking `Decrypt`** can still be dangerous if it holds permission to **grant itself `Decrypt` and erase traces**.

### SoD and dual control

**Separation of duties (SoD)** separates requester, approver, executor, and auditor for key-policy changes. **Dual control** fits high-risk actions like exporting a KEK/private key, restoring a root key, or opening special `Sign/Decrypt` access, without requiring two people to approve every routine AES-GCM operation.

## 10. Indicators of private signing key abuse

For a private signing key, compromise can mean **losing control over signing**, not necessarily raw private material leakage.

### High-value signals

1. `Sign SUCCESS` with a key restricted to a **release window** occurring out of schedule.
2. HSM receives digests not originating from an **approved artifact/manifest**.
3. Validly signed JWT whose `issuer`, `audience`, `claims`, or `issuedAt` are inconsistent.
4. Volume of signed JWTs/certificates/invoices far exceeding normal behavior.
5. Sudden change in `kid` or signing certificate mismatching key inventory.
6. JWT/JWKS endpoint pointing to an unknown resource's public key.
7. Compromised signing service account used from non-allowlisted hosts/regions.
8. CI/CD pipeline releasing signed artifacts lacking **approval or build provenance**.
9. Unauthorized certificate issuance or revocation via a CA/intermediate key.
10. Root/CA HSM backups or signing credentials accessed outside a key ceremony.

### Do not confuse a valid signature with a valid business action

A verified RSA-PSS/ECDSA/Ed25519 signature **proves cryptographic linkage to the corresponding key**, yet **does not prove the content was approved by the owner** if the system lets a caller sign arbitrary digests.

A **signing oracle** is a key-use authorization issue: the raw private key may still sit inside a non-exportable HSM, while an overly permissive `Sign` API produced unauthorized signatures.

### Handling aftermath

Investigate **signed artifacts, issued tokens, public trust, certificate validity, and timestamps**. Key pair rotation and trust updates may be needed, though neither automatically renders all historical signatures valid or invalid. Decisions depend on evidence and verification policies.

## 11. Indicators of compromise for DEKs and AES-GCM

A **DEK** directly encrypts data. Certain indicators weaken data security without involving a raw DEK leak.

### 11.1. DEK appearing in logs or RAM dumps

If `SecretKey.getEncoded()`, byte arrays, or plaintext DEKs appear in broadly accessible logs, traces, or dumps, that is a serious **exposure path**.

### 11.2. Repeated AES-GCM nonces

With GCM, **the same nonce must never be reused for different encryptions under the same key**. Failures can arise from:

- Hardcoded nonces.
- Multi-node counters all starting from 0.
- Snapshot/restore causing RNG/counter repetition.
- Retrying encryption of a different payload with the old nonce.
- Deriving nonces from IDs not guaranteed unique.
- Exceeding key usage limits accepted by the design.

Nonce reuse can compromise **confidentiality and integrity** even without evidence that the raw DEK was copied. Assess affected ciphertexts, replace the key, and fix the nonce source before continuing.

### 11.3. Unusual spikes in authentication tag failures

Frequent AES-GCM tag verification failures can be caused by:

- Modified ciphertext/tag.
- Wrong DEK or key version used.
- AAD mismatch on tenant/record/schema.
- Storage/replication corruption.
- Migration bugs or active attacks.

**Tag failures do not by themselves prove an attacker holds the key**; many cases are simply corrupted data or misimplementation. Never ignore tag failures to “temporarily read” plaintext; doing so breaks the authentication boundary.

### 11.4. Old-key new-use after cutover

If key-v1 is deactivated yet continues producing new ciphertexts, there may be **stale writers, stale caches, unrevoked grants, or policy bypasses**. Correlate the actual key material version rather than alias names alone.

## 12. Envelope encryption: KEK, wrapped DEK, and audit blind spots

In **envelope encryption**:

~~~text
DATA_CIPHERTEXT = AEAD-Encrypt(DEK, plaintext, nonce, AAD)
WRAPPED_DEK = Wrap(KEK, DEK)

The KEK typically resides in KMS/HSM.
The DEK may be received by the application in temporary plaintext form to process data.
~~~

~~~mermaid
flowchart TD
    Data[(Ciphertext + wrapped DEK)] --> App[Application reader]
    App --> Cache{Plaintext DEK cached?}
    Cache -->|No| KMS[KMS/HSM Unwrap DEK]
    KMS --> Mem[Plaintext DEK in RAM per API]
    Cache -->|Yes| Mem
    Mem --> AES[AES-GCM Decrypt/Verify]
    AES --> Result[Business data access]
    KMS --> KLog[KMS audit]
    Result --> ALog[Application audit]
    KLog --> Correlate[Correlate key/version, actor, request]
    ALog --> Correlate
~~~

### Conclusions you must not draw

- **“The KEK is non-exportable so no DEK can leak”** — false if `Unwrap` returns a plaintext DEK.
- **“No new `Unwrap` seen means no data was decrypted”** — false when DEKs are cached.
- **“Disabling the KEK means no application can decrypt”** — not guaranteed if plaintext DEKs remain in RAM.
- **“Rotated the KEK so data exposed under the old DEK is safe again”** — rewrapping does not change the raw DEK.
- **“Obtaining a wrapped DEK equals having the plaintext DEK”** — not necessarily; check unwrap capability/KEK.

### Questions that must be investigated

1. Which **Decrypt/Unwrap/GenerateDataKey** operations could the suspect credential call?
2. Were there **provider SUCCESS** events returning plaintext DEKs?
3. Which wrapped DEKs were downloaded from the database/object storage?
4. Which DEK version encrypted which data?
5. Are there DEK caches, dumps, application logs, or copies outside KMS?
6. Could an adversary use the DEK offline after receiving plaintext?
7. If the DEK could be exposed, which ciphertexts/backups need re-encryption assessment?

**The blast radius of a KEK differs from that of a DEK**, so never decide rotation based solely on one API name.

## 13. HMAC keys: indicators of message forgery and replay

**HMAC** uses a shared secret to generate and verify MACs. When two parties hold the same secret, compromise can come from either side.

### Indicators

- Webhooks with valid MACs arriving from an invalid **client/partner identity**.
- Repeated message IDs, anomalous timestamps, out-of-order sequences, or replays above thresholds.
- Partner reporting the secret was committed to a repository, ticket, or log.
- A single secret reused across multiple partners, widening scope.
- MAC verification succeeding with an **old key version** after cutover.
- Changes in message canonicalization or key lookup causing one tenant to use another tenant's key.
- `GenerateMac` API at KMS/HSM invoked outside normal workflows/hosts.

### A valid MAC does not prove a key leak by itself

A valid HMAC can also come from a **legitimate sender** via a replayed request or mismatched identity metadata. Correlate **peer authentication, transport, request ID, message freshness, and business permissions**.

### Anti-replay is a separate layer

Rotating the HMAC secret does not automatically block **replay of old messages** unless the system verifies nonces/timestamps/message IDs. Define acceptance time windows and store replay state appropriately.

## 14. KDF masters, RNGs, and key generation flaws

A flawed master secret or RNG can impact **many keys** without producing any anomalous `Export` or `Decrypt` events.

### Indicators of master compromise

- Master/PRK/seed appearing in CI logs, env dumps, or out-of-policy backups.
- HSM/KMS key derivation API invoked with a **context outside its intended purpose**.
- Same key material imported for multiple tenants/purposes.
- Parent key suspected exposed while child keys remain in use for new protections.
- Ambiguous HKDF `info` concatenation causing context collisions across roles/tenants.
- Root/KEK backed up/restored onto targets outside the trust domain.

### Indicators of RNG/DRBG failure

- Application generating keys using `java.util.Random`, timestamps, PIDs, or predictable seeds.
- Evidence of two production keys sharing identical material outside design.
- HSM reporting entropy/DRBG health test failures.
- Snapshot/restore or container startup causing **RNG/counter state** to repeat.
- Nonces/ciphertexts exhibiting repeating patterns inconsistent with expected randomness.
- Published firmware/provider defects affecting key generation in the deployed version.

**Do not infer RNG safety merely because a few hundred key bytes look different.** Quality comes from DRBG/CSPRNG design, entropy, providers, health checks, and methodical testing.

### HKDF domain separation

Example:

~~~text
PRK = HKDF-Extract(salt, master)
DEK = HKDF-Expand(PRK, "billing/v2/data-aes-gcm", 32)
MAC = HKDF-Expand(PRK, "billing/v2/webhook-hmac", 32)
~~~

The two labels separate purposes under HKDF security assumptions, **yet if the master leaks, an adversary can recompute both subkeys**. Changing labels on the **same compromised master** does not restore confidentiality.

## 15. Agreement keys, TLS, certificates, and public-key trust

### Static agreement keys

A compromised ECDH/X25519 private key can affect associated shared secrets or sessions depending on the key schedule/protocol. Indicators include:

- Private agreement key appearing in out-of-policy backups/logs.
- Peer public key or trust binding altered.
- Static key used across multiple peers/trust domains improperly.
- Anomalous session/key derivation activity.

**ECDH alone does not authenticate peers.** Missing peer authentication can enable MITM without leaking raw private keys.

### TLS certificate private keys

Indicators include unexpected certificate issuance, private keys exposed in repos/hosts, certificate/key mismatches, or compromised servers. Distinguish **public certificates being visible** (normal) from **private key exposure**.

Modern TLS can provide forward secrecy via ephemeral key agreement, yet **does not guarantee all historical traffic is safe** if host/session secrets or ticket keys were also taken. Impact assessment must separate **authentication keys, handshake/session keys, and ticket encryption keys**.

### Changes to public trust

- JWKS endpoint showing a `kid` absent from inventory.
- Certificate chain, issuer/trust anchor altered out of schedule.
- DNS/config redirecting to an untrusted key source.
- Operational anomalies at CRL/OCSP or distribution points.
- Verifier accepting algorithms or keys dictated by untrusted input.

Public keys may be public; **changing the trust source** is the indicator requiring analysis, not fetching a public key itself.

## 16. Backups, CI/CD, and runtime environments as secret leak sources

A key may be safely stored in KMS while leaking through **pipelines and places where outputs appear**.

### Operational signals

| Location | Indicator |
| --- | --- |
| **CI/CD** | Private keys or secrets appearing in build output; runners downloading artifacts holding keys |
| **Containers** | Secrets in image layers, env dumps, init scripts, startup diagnostics |
| **Kubernetes/secret stores** | Secret read/list calls from out-of-scope service accounts |
| **OS/process** | Unapproved heap/core dumps, debugger attachments, memory inspection |
| **Network** | Raw key uploads to unpermitted endpoints, off-baseline traffic |
| **DB/object store** | Bulk downloads of wrapped DEKs + ciphertexts outside business requests |
| **Backup** | Out-of-schedule snapshots/restores, copies moved across regions or unknown accounts |
| **DR** | Keys restored into test environments, missing recovery audits |
| **Config management** | Key aliases, secret references, CA trust stores altered without change tickets |

### Do not turn the investigation into a new incident

When hunting raw secrets in artifacts, **do not copy full secrets into case tickets or chat**. Use authorized scanning workflows and store only **artifact references, pattern types, discovery locations, timestamps, and verification outcomes**. Documents/evidence holding secrets must reside in a **vault or appropriate forensics store**.

## 17. Evidence quality ladder and confidence levels

The ladder below is **classification guidance only**, not a formula replacing incident responders.

| Evidence level | Example | What can be stated |
| --- | --- | --- |
| **Weak signal** | Unusual KMS call timing | Needs investigation; misuse unknown |
| **Contextual signal** | `Decrypt` from new role + missing change approval | Suspected privilege abuse |
| **Provider operation evidence** | Correlated `Sign SUCCESS` outside allowlist | Signing operation using the key occurred per logs |
| **Business misuse evidence** | Signed artifact hash mismatches approved manifest | Signed output may be invalid from a business standpoint |
| **Material exposure evidence** | Production secret bytes verified in public artifact | Key material appeared outside boundary |
| **Data impact evidence** | Logs/data trail show records read and returned out of scope | Indications/confirmation of impact per evidence reliability |
| **Insufficient telemetry** | Log collector down during incident window | Cannot conclude “no compromise” |

### Confidence is not severity

- **Confidence:** certainty that the hypothesis is true.
- **Severity:** potential impact and urgency.
- A raw CA private key **possibly exposed** without full certainty can still be a **very high severity** event.
- A confirmed `AccessDenied` failure has high confidence yet potentially low impact.

Record **both** to avoid confusing “uncertain” with “no response needed.”

## 18. Audit event fields needed to detect compromise

A useful schema must enable joining **actor–action–resource–time–decision–outcome–purpose–scope**.

~~~yaml
schemaVersion: "1"
eventId: "evt-2030-0301"
eventTimeUtc: "2030-05-12T09:12:00Z"
observedAtUtc: "2030-05-12T09:12:02Z"
source: "KMS_AUDIT"
correlationId: "corr-billing-1001"
actor:
  principalId: "billing-reader-prod"
  identityAssurance: "WORKLOAD_IDENTITY"
  sourceEnvironment: "production"
resource:
  keyId: "billing-kek-v3"
  materialVersion: "v3"
  registeredPurpose: "DEK_KEY_WRAPPING"
request:
  operation: "Unwrap"
  intendedPurpose: "READ_INVOICE"
  tenantScopeReference: "tenant-a"
authorization:
  decision: "ALLOW"
  policyRevision: "kms-policy-24"
execution:
  outcome: "SUCCESS"
  providerEventReference: "provider-event-id"
review:
  observedAnomaly: "UNWRAP_OUTSIDE_BUSINESS_REQUEST"
  incidentConfidence: "INVESTIGATING"
  approvalReference: "NONE_FOUND"
  containsKeyMaterial: false
~~~

**The schema above is illustrative**, not a universal standard audit structure across all providers.

### Not every source can populate every field

An HSM token log may know the key handle, operation, and token role, yet **not know the tenant/business purpose**. Event collectors should represent missing fields as **UNKNOWN/NOT_APPLICABLE** rather than fabricating an end user.

### Do not log these items

- Raw DEKs/KEKs/HMAC secrets/private keys/KDF masters/seeds.
- Sensitive plaintexts, HSM PINs, session tokens, passwords.
- Full request bodies or encryption contexts carrying unnecessary PII.
- Raw heap dumps directly in SIEM.
- Full wrapped keys/ciphertexts unless required and appropriately protected.

**Auditing must aid investigation without becoming a new secret store.**

## 19. Correlating log layers to reconstruct a timeline

An alert often makes sense only when joined with other events.

~~~mermaid
flowchart LR
    IAM[Policy/grant changes] --> Join[Correlation engine]
    KMS[Key-use events] --> Join
    APP[App authorization/data access] --> Join
    CICD[Deployment/CI history] --> Join
    BACKUP[Backup/restore activity] --> Join
    Join --> T[Timeline: key ID + actor + request ID + UTC]
    T --> H[Hypotheses: misuse/exposure/config error]
    H --> R[Risk assessment + evidence preservation]
~~~

### What should be linked?

- **Key ID/material version:** not merely a “current” alias.
- **Principal identity:** service account, impersonated roles, and session lineage.
- **Correlation/request ID:** ties KMS requests to business operations where available.
- **Policy revision:** at the time of the operation, who had granted permission?
- **Event time/ingest time:** detects clock skew and log delays.
- **Tenant/environment/region:** cross-scope/cross-environment use.
- **Approval reference:** release, migration, backup, incident break-glass.
- **Provider result:** allow vs success; timeout vs deny.
- **Data/asset reference:** wrapped DEKs, ciphertexts, artifact digests, certificate fingerprints.

### Ordering may not be obvious

Clock skew and ingest lag can make event B appear in a dashboard before event A even when A happened earlier. Use **causal/request IDs, provider sequences, revisions, and trusted timestamps** when possible. Avoid mechanically joining strictly to the millisecond across unsynchronized clocks.

## 20. Useful detection rules

The rules below are **logical patterns**, not SIEM queries runnable verbatim across every platform.

| Rule | Illustrative condition | Why worth investigating |
| --- | --- | --- |
| **Unexpected Sign** | `Sign SUCCESS` outside release window and lacking approved digest | Key may be used as a signing oracle |
| **Grant → Decrypt** | `CreateGrant` then `Decrypt` by same key/actor within short window | Potential self-escalation |
| **Cross-environment** | staging identity invoking production key | Trust boundary flaw or credential leak |
| **Unwrap without business request** | Provider `Unwrap` without corresponding app authorization | Potential application-path bypass |
| **Old key new-use** | Deactivated key still recording `Encrypt`/`Sign SUCCESS` | Fencing/rotation ineffective |
| **Export/Backup anomaly** | Export, restore, snapshot outside change request | Potential material copying |
| **HSM admin anomaly** | Unusual SO login/partition change | Risk to key objects/roles |
| **Audit configuration change** | Logging disabled or retention reduced near key-use event | Potential cover-up |
| **GCM integrity spike** | Tag failures rising on same keyVersion and shard | Wrong key/AAD/corruption or attack |
| **Secret discovery** | Validated production secret appears in artifact | Direct material exposure |
| **Public trust change** | JWKS/cert issuer/key differs from inventory | Key substitution or faulty rollover |
| **KDF context misuse** | Derivation with another tenant's context | Cross-purpose/tenant key access |

### Example relational event query

~~~sql
-- PSEUDO SQL: table/column names and time handling depend on SIEM.
SELECT g.actor, g.key_id, g.event_time AS grant_time,
       d.event_time AS decrypt_time, d.provider_ref
FROM key_events g
JOIN key_events d
  ON g.key_id = d.key_id
 AND g.actor = d.actor
WHERE g.action = 'CREATE_GRANT'
  AND g.outcome = 'SUCCESS'
  AND d.action IN ('DECRYPT', 'UNWRAP')
  AND d.outcome = 'SUCCESS'
  AND d.event_time >= g.event_time
  AND d.event_time < g.event_time + INTERVAL '10' MINUTE;
~~~

**A match does not prove malicious behavior.** Compare against **approved changes, business migrations, source identity, and key purpose**.

### Never automatically disable an entire KEK from a single anomaly

Auto-containment requires risk tiers and guardrails; if a key protects critical data, disabling it can cause widespread outage. You can **block a specific principal/grant** first, while escalating severity when evidence indicates raw exposure or root/signing-key abuse.

## 21. Baselines, false positives, and prioritization

### Use contextual baselines

A legitimate backup job may call `Decrypt/Unwrap` at high volume at month-end; a signing CA root may sign only a few times a year. Never apply one threshold to every key.

Build baselines by:

- Key **purpose/risk tier**.
- Workload principal and deployment revision.
- Operating hours, release schedules, scheduled migrations/backups.
- Tenant, region, environment, and data classification.
- `allow/deny` ratios and `errorCode` distributions.
- Key state, cryptoperiod, and key usage limits.
- Completeness of audit sources.

### Illustrative severity × confidence matrix

| Indicator | Initial confidence | Potential severity | First decision |
| --- | --- | --- | --- |
| 10 denies from newly deployed service | Low/medium | Low to medium | Check config/IAM |
| `Sign SUCCESS` outside approved release | Medium/high if logs trusted | High | Block signing path, investigate output |
| Raw production DEK verified in public artifact | High | High | Secret exposure incident, replace key |
| Anomalous HSM root/CA private key export | Depends on evidence; urgent verification | Very high | Isolate permissions, PKI/HSM incident |
| High `Decrypt` volume matching approved batch | Medium on event | Depends on scope | Correlate approval, do not auto-escalate |
| Audit collector loses all logs | High on telemetry loss | Potentially high | Restore logging and investigate blind window |

**Specific severity depends on the system.** A rare event with massive impact may require immediate action even before proving an attacker.

### When ruling out an alert

Document **why** it was a false positive, which evidence was reviewed, and which change ticket applied. Never create a permanent allowlist for a principal solely because of one legitimate batch run.

## 22. Java 11+: example detecting suspicious event sequences

The code below illustrates **audit metadata analysis** without touching raw keys. Its goal is to spot indicators of:

1. `Sign SUCCESS` outside an approved release window.
2. `Unwrap SUCCESS` from a principal outside permitted workloads.
3. `CreateGrant SUCCESS` followed by `Unwrap SUCCESS` on the same key/principal within a short interval.
4. A `DEACTIVATED` key still logging `Encrypt SUCCESS`.

**This is an educational rule engine; it does not conclude compromise or invoke APIs to disable keys.** Production must ingest events from authenticated sources and handle approvals, scope, event completeness, backfill, and clock skew.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class KeyCompromiseSignalsDemo {

    enum Action { CREATE_GRANT, UNWRAP, SIGN, ENCRYPT, CHANGE_POLICY }
    enum Outcome { SUCCESS, DENIED, FAILED, UNKNOWN }
    enum KeyState { ACTIVE, SUSPENDED, DEACTIVATED, COMPROMISED }

    static final class Event {
        final String eventId;
        final Instant time;
        final String actor;
        final String keyId;
        final Action action;
        final Outcome outcome;
        final KeyState keyState;
        final boolean approvedBusinessWindow;

        Event(String eventId, String time, String actor, String keyId,
              Action action, Outcome outcome, KeyState keyState,
              boolean approvedBusinessWindow) {
            this.eventId = eventId;
            this.time = Instant.parse(time);
            this.actor = actor;
            this.keyId = keyId;
            this.action = action;
            this.outcome = outcome;
            this.keyState = keyState;
            this.approvedBusinessWindow = approvedBusinessWindow;
        }
    }

    static final class Finding {
        final String reason;
        final String keyId;
        final String eventId;

        Finding(String reason, String keyId, String eventId) {
            this.reason = reason;
            this.keyId = keyId;
            this.eventId = eventId;
        }

        public String toString() {
            return "reason=" + reason + " key=" + keyId
                    + " event=" + eventId;
        }
    }

    static List<Finding> detect(List<Event> input,
                                Set<String> approvedUnwrapActors) {
        List<Event> events = new ArrayList<>(input);
        events.sort(Comparator.comparing(e -> e.time));
        List<Finding> findings = new ArrayList<>();
        Set<String> seenIds = new HashSet<>();
        List<Event> grants = new ArrayList<>();

        for (Event event : events) {
            // Use ID to prevent double counting; production also needs schema validation.
            if (event.eventId == null || !seenIds.add(event.eventId)) {
                continue;
            }

            if (event.action == Action.CREATE_GRANT
                    && event.outcome == Outcome.SUCCESS) {
                grants.add(event);
            }

            if (event.outcome != Outcome.SUCCESS) {
                continue;
            }

            if (event.action == Action.SIGN
                    && !event.approvedBusinessWindow) {
                findings.add(new Finding(
                        "SIGN_OUTSIDE_APPROVED_WINDOW",
                        event.keyId, event.eventId));
            }

            if (event.action == Action.UNWRAP
                    && !approvedUnwrapActors.contains(event.actor)) {
                findings.add(new Finding(
                        "UNEXPECTED_UNWRAP_PRINCIPAL",
                        event.keyId, event.eventId));
            }

            if (event.action == Action.ENCRYPT
                    && event.keyState == KeyState.DEACTIVATED) {
                findings.add(new Finding(
                        "NEW_USE_AFTER_DEACTIVATION",
                        event.keyId, event.eventId));
            }

            if (event.action == Action.UNWRAP) {
                for (Event grant : grants) {
                    boolean sameActorAndKey =
                            grant.actor.equals(event.actor)
                            && grant.keyId.equals(event.keyId);
                    long seconds = Duration.between(
                            grant.time, event.time).getSeconds();
                    if (sameActorAndKey
                            && seconds >= 0 && seconds <= 600) {
                        findings.add(new Finding(
                                "GRANT_THEN_UNWRAP",
                                event.keyId, event.eventId));
                        break;
                    }
                }
            }
        }
        return findings;
    }

    public static void main(String[] args) {
        List<Event> events = Arrays.asList(
            new Event("e1", "2030-05-10T09:00:00Z",
                "migration-worker", "billing-kek-v3",
                Action.CREATE_GRANT, Outcome.SUCCESS,
                KeyState.ACTIVE, true),
            new Event("e2", "2030-05-10T09:03:00Z",
                "migration-worker", "billing-kek-v3",
                Action.UNWRAP, Outcome.SUCCESS,
                KeyState.ACTIVE, true),
            new Event("e3", "2030-05-10T10:15:00Z",
                "release-signer", "release-signing-v5",
                Action.SIGN, Outcome.SUCCESS,
                KeyState.ACTIVE, false),
            new Event("e4", "2030-05-10T10:16:00Z",
                "old-writer", "billing-dek-v1",
                Action.ENCRYPT, Outcome.SUCCESS,
                KeyState.DEACTIVATED, false)
        );

        Set<String> approvedUnwrapActors =
                new HashSet<>(Arrays.asList("billing-reader-prod"));

        for (Finding finding : detect(events, approvedUnwrapActors)) {
            System.out.println(finding);
        }
    }
}
~~~

### Illustrative output

~~~text
reason=UNEXPECTED_UNWRAP_PRINCIPAL key=billing-kek-v3 event=e2
reason=GRANT_THEN_UNWRAP key=billing-kek-v3 event=e2
reason=SIGN_OUTSIDE_APPROVED_WINDOW key=release-signing-v5 event=e3
reason=NEW_USE_AFTER_DEACTIVATION key=billing-dek-v1 event=e4
~~~

### Explicit limitations of the demo

- The `approvedBusinessWindow` field in code is **simulated data**, not a trusted approval source. Production must verify business decisions against an independent approval system.
- `grant.actor == unwrap.actor` is incomplete for a **grant delegatee**: in reality the grant creator and grant recipient are often **different**. Inspect exact grant targets, resources, IAM lineage, and provider policy semantics.
- The `DEACTIVATED` state attached to the event is illustrative; production needs **state at event time**, not inferred from current state.
- Rules do not check scope/tenant, trusted event sources, tampering, clock skew, late events, or duplicate IDs across different sources.
- Code only processes in-memory input; production needs windowed streaming, deduplication, persistence, event schema validation, replay, and backfill.
- There is no mechanism to prevent key misuse; a **finding is not enforcement**.
- Do not log raw keys/private material; IDs still require **input encoding** to avoid log injection when sourced from untrusted data.
- Each finding is an **investigative lead**, not automatic confirmation of compromise.

## 23. From indicator to response: what do the first 15 minutes require?

The initial goal is **reducing ongoing risk and protecting evidence**, not necessarily destroying keys immediately.

### Conceptual runbook

1. **Open incident:** assign ID, owner/incident commander, severity/confidence, and initial scope.
2. **Verify signal:** log source, event ID, UTC time, operation, key ID/version, actor, outcome.
3. **Preserve evidence:** snapshot policy revisions, KMS/HSM audits, app logs, approvals, CI/CD, and backup events.
4. **Determine exposure window:** earliest plausible exposure, detection time, last known operation.
5. **Isolate suspect paths:** revoke credentials, grants, sessions; block direct `Sign/Decrypt/Unwrap` paths.
6. **Assess availability:** which data does the key decrypt and what does disabling affect?
7. **Classify material:** raw key exposure vs API misuse vs crypto/nonce/RNG flaw?
8. **Notify owner/custodian/security/partners** per policy.
9. **Prepare new keys in a clean zone** if risk assessment calls for it; never generate using an RNG/host suspected compromised.
10. **Open investigation and remediation plan** with assigned owners, status, and evidence.

There is no **universal 15-minute SLA** across all organizations; the heading emphasizes **early-priority** actions.

### Preserve without spreading secrets

Evidence that might contain raw keys must be handled inside a **forensic vault or high-protection investigative channel** with least privilege. Never attach plaintext private keys to tickets for convenience.

## 24. When to rotate, revoke, or suspend usage?

These actions have distinct meanings.

| Action | Effectiveness | Limitations |
| --- | --- | --- |
| **Revoke IAM credential/grant** | Stops one provider API call path | Does not erase exported raw keys or DEK caches |
| **Suspend/disable key** | Blocks key operations per provider/state | May also block legitimate readers; does not clear cached DEKs |
| **Rotate key material** | Creates new material and switches new-use | Does not delete old ciphertexts/secrets copied by an attacker |
| **Rewrap DEK** | Replaces the KEK protecting the DEK | Does not change the data DEK or ciphertext |
| **Re-encrypt data** | Replaces the DEK protecting managed data | Does not revoke historical plaintext/ciphertext copies |
| **Reissue/revoke certificate** | Updates PKI and trust status | Verifiers/caches must update; historical signatures need analysis |
| **Rotate HMAC secret** | Blocks new MACs under old secret after cutover | Requires party coordination and anti-replay |
| **Destroy key** | Deletes/zeroizes material per provider/policy | Can cause data loss; does not erase external copies |

### Never apply one action automatically to every indicator

**An exposed KMS credential** may require immediate credential revocation along with investigating whether `Unwrap` returned plaintext DEKs. **An abused HSM signing key** may require halting the Sign API and addressing trust, even though private bytes are non-exportable.

### Pay attention to cryptoperiod and lifecycle

`ACTIVE`, `SUSPENDED`, `DEACTIVATED`, `COMPROMISED`, and `DESTROYED` carry distinct meanings. **Marking `COMPROMISED` does not by itself stop a provider from using a key** if policy is not enforced; conversely, a provider's `Disabled` state may not remove local decryption via cached DEKs.

## 25. Case study A — Stolen KMS credential and bursts of Unwrap calls

### Context

The Billing service uses a **KEK** in KMS to wrap invoice DEKs. A workload identity with `Unwrap` rights is suspected exposed. KMS logs several hundred `Unwrap SUCCESS` calls outside batch hours.

### Evidence to correlate

| Observation | Source | Meaning |
| --- | --- | --- |
| Role trust changed before incident time | IAM audit | May have created the access path |
| `Unwrap SUCCESS` from suspect principal | KMS | Plaintext DEK may have been returned per API semantics |
| No corresponding business request | Application audit | Suspected direct call or bypass |
| Bulk download of wrapped DEKs | Database/object log | Adversary may hold both blobs and unwrap results |
| Reader cache still holds old DEK | Host telemetry | Disabling KEK did not stop all local decrypts |
| `CreateGrant` then `RevokeGrant` | Control plane | Investigate self-granting |

### Conclusions not to jump to

Not seeing a raw **KEK** leave KMS **does not mean** no DEK leaked. Conversely, an `Unwrap SUCCESS` does not by itself prove the adversary read every invoice; you need **wrapped DEK mappings, ciphertext availability, and app/host evidence**.

### Remediation path

1. Revoke credentials/grants and isolate the workload.
2. Correlate key IDs, invoked wrapped DEKs, and affected ciphertexts/tenants.
3. Generate new credentials and consider KEK rotation.
4. **Rewrap** DEKs under a new KEK when the goal is replacing the wrapping layer.
5. If DEKs could have reached the attacker in plaintext, assess **DEK replacement + re-encryption**.
6. Verify backups/replicas/old object versions; do not destroy the old KEK while unresolved dependencies remain.
7. Improve IAM, direct API prevention, audit correlation, and TTL/cache policy.

**Lesson:** Base the investigation on **material that could leave the boundary and encrypted assets**, not merely the name of a key API.

## 26. Case study B — Valid HSM signatures on unapproved artifacts

### Context

A non-exportable private signing key resides in an HSM to sign release artifacts. SOC detects multiple `Sign SUCCESS` calls with no approved release window.

### Two hypotheses

- **Hypothesis 1:** The private key was exported/copied without authorization.
- **Hypothesis 2:** An attacker holds a `Sign` credential and uses the HSM as a **signing oracle**.

Both are serious, yet require different evidence and have different impact scopes.

### Workflow

1. Block service credentials, grants, and direct Sign API paths outside the signing gateway.
2. Preserve HSM events, approved manifests/digests, and CI/CD provenance.
3. List **signed artifact digests** and where they were published.
4. Check private key attributes/provenance; do not infer a raw leak from `Sign SUCCESS` alone.
5. Generate a new signing key pair and prepare verification key/certificate distribution.
6. Bind signing to **exact digest/manifest approvals** and trusted workload identities.
7. Evaluate revoking trust/signatures/tokens per policy, temporal evidence, and impact.
8. Monitor the old key after stopping new-use.

**Lesson:** A non-exportable key reduces some raw-material leak paths, yet **cannot prevent unauthorized signatures when authorization is broken**.

## 27. Case study C — Public secret, faulty GCM nonce, and master-key reuse

### Scenario 1 — Raw HMAC key leaked via repository

A partner authenticates webhooks using an HMAC secret. The secret appears in a public repository.

- Confirm whether it is an **active production secret**.
- Do not copy the raw secret into tickets or chat.
- Create a **new partner-specific key**; provision over an authenticated channel.
- Stop accepting the old key per incident plan; review **replays/forged messages**.
- If the same secret was used for other tenants/DEKs, expand the impact assessment.
- Deleting the artifact is insufficient because git history and copies may persist.

### Scenario 2 — GCM nonce repetition after autoscaling

Two workers sharing an AES-GCM DEK initialize nonce counters from 0. KMS logs show nothing abnormal.

- The indicator is not in key APIs, but in **ciphertext/nonce metadata**.
- Confidentiality/integrity guarantees may be lost while the raw DEK remains secret.
- Halt faulty writers, replace the DEK, fix nonce allocation, and assess old ciphertexts.
- Check snapshot/restart, multi-region, usage limits, and data correctness.
- **Never fix this merely by increasing key entropy while leaving faulty nonce code intact.**

### Scenario 3 — Root master used to derive multi-purpose subkeys

A service stores a master in a CI variable for a debug task, and logs become public.

- HKDF subkeys with distinct `info` values **are not independent of the master**.
- Map parent–child lineage, tenants, services, epochs, and cryptoperiods.
- Generate a new master from a trusted source and replace descendant keys by purpose.
- Assess data, webhooks, sessions, and trust protected by descendants.
- **Changing `info` on the old master still lets an attacker compute the new subkeys.**

## 28. Testing compromise detection capability

Do not wait for a real incident to find out whether key auditing works.

### Permitted end-to-end tests

1. Use a **test key** to call legitimate `Decrypt`/`Sign`; verify source events and correlation.
2. Have an unauthorized principal call `Decrypt`/`Unwrap`; verify denial and alerting as expected.
3. Create a **test grant** in a controlled environment; confirm the rule correlates grant changes with key use.
4. Attempt `Sign` on an **unapproved test manifest**; check the signing gateway blocks it.
5. Alter AAD metadata on a test ciphertext; confirm AES-GCM tag failure without bypass.
6. Verify logs contain no raw test keys, HSM PINs, plaintext, or tokens.
7. Disable a collector in a **test environment** as planned; confirm missing-event/lag alerts fire.
8. Test backup/restore of a **test key** with approval and source/destination auditing.
9. Simulate old-key new-use after rotation cutover; verify writer fencing.
10. Test replay/old-version HMAC in a controlled use case.
11. Test multi-region timestamps, duplicate events, and late ingestion.
12. Run tabletops for raw DEK exposure, HSM signing misuse, and KDF master compromise.
13. Measure traceability of key ID/material version across inventory, data envelopes, and providers.
14. Verify SOC knows how to preserve evidence without spreading raw keys.

### Metrics to observe

| Metric | Meaning |
| --- | --- |
| **Event coverage** | High-risk operations have adequate audit sources |
| **Detection latency** | Time from event to alert |
| **Correlation success** | Ability to join app requests with provider/key IDs |
| **False-positive rate** | Incorrect or context-poor alerts |
| **Missed-event alarm** | Collector drops or disabled configs trigger alerts |
| **Provider/admin visibility** | Visibility into key use and policy changes |
| **Source trust/integrity** | Logs have access control, tamper resistance, and retention |
| **Secret leakage into logs** | Auditing does not become a key-exposure point |
| **Investigation readiness** | Ability to locate dependencies/backups and suspected exposure time |
| **Negative-test success** | Wrong purpose/tenant/principal/action rejected |

**No single ratio or threshold fits every system.** Targets depend on risk tier, workflow, volume, and compliance requirements.

## 29. Common mistakes when evaluating indicators of compromise

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating every `AccessDenied` as a data breach | Over-escalated severity | Separate attempt, decision, execution |
| Treating `Decrypt SUCCESS` as raw KEK exposure | Confuses key boundary | Understand API semantics and outputs |
| Assuming non-exportable HSM prevents misuse | Misses signing/decrypt oracles | Check business authorization |
| Monitoring only `ExportKey` | Misses `Unwrap` returning plaintext DEKs | Threat-model all data-plane outputs |
| Assuming 0 KMS calls means 0 local decrypts | Blind spot for cached DEKs | App data-access audits and host telemetry |
| Not auditing `ChangePolicy`/`CreateGrant` | Misses self-escalation | Control-plane correlation |
| Using static volume thresholds for alerts | False positives/missed incidents | Baseline by purpose and schedule |
| Failing to distinguish signal from confirmed | Unsupported conclusions | Evidence ladder, confidence, severity |
| Failing to preserve logs early | Lost timeline/forensics | Incident evidence capture |
| Printing raw secrets to investigate | Creates a new exposure | Secure evidence handling and metadata refs |
| Using alias names as material versions | Unknown which real key was used | Key ID/material version mapping |
| Logging only app and skipping provider | Can be bypassed via direct API | KMS/HSM/IAM logs |
| Logging only provider and skipping app | Business purpose unknown | App/approval audits |
| Ignoring HSM audit capabilities | Assuming logs exist when they do not | Provider tests and coverage |
| Trusting absolute timestamp sorting | Clock skew breaks timeline | Correlation IDs and ingest times |
| Only rotating KEK after DEK leak | Old DEK still decrypts data | Re-encrypt and assess old copies |
| Rotating signing key while leaving Sign oracle open | New key gets abused too | Fix IAM/gateway approvals |
| Assuming revocation deletes issued signatures | Wrong trust semantics | PKI/JWT impact assessment |
| Treating public key visibility as private leak | False alarms | Distinguish asymmetric key materials |
| Assuming valid HMAC always means valid partner | Replay or shared key abuse | Peer auth, anti-replay |
| Ignoring KDF master compromise | Misses all descendants | Key hierarchy inventory |
| Fixing RNG only after regenerating weak keys | Keys remain compromised | Fix source before rotation |
| Reusing GCM nonces after uncontrolled key changes | Can reintroduce failures | Nonce strategy/usage limits |
| Forgetting backups/DR and object versions | Incomplete exposure scope | Dependency/restore inventory |
| Destroying keys immediately to “be safe” | Data/evidence loss | Containment + recovery plan |
| Declaring no incident when alerts stop | Vulnerability may persist | Root-cause fix, tests, closure evidence |

## 30. Operational and investigative checklist for indicators of compromise

### A. Observation and triage

1. **Key inventory:** Are key ID/material version, purpose, state, owner/custodian, tenant, and environment clear?
2. **Signal source:** Did the event come from KMS/HSM/IAM/app/host/backup/PKI?
3. **Evidence quality:** Is it a speculative alert, provider operation success, or verified material exposure?
4. **Confidence and severity:** Are certainty and potential impact recorded separately?
5. **Timeline:** Are UTC event time/ingest time, timezone, and clock skew captured?
6. **Actor:** Is the principal authenticated, and does it have impersonation or self-escalation rights?
7. **Operation:** Was it `Encrypt`, `Decrypt`, `Unwrap`, `Sign`, `GenerateMac`, `Derive`, export, or an admin change?
8. **Outcome:** Are allow/deny/timeout/provider success/business outcome distinguished?
9. **Purpose/tenant:** Is there cross-purpose, cross-tenant, or cross-environment activity?
10. **Approval:** Is there an authorized batch/release/migration/backup explaining the signal?
11. **Missing telemetry:** Are there blind spots in HSMs, cached DEKs, log collectors, servers, or regions?
12. **False positive:** Is there evidence explaining the event rather than merely assuming a schedule?

### B. Key material and impact scope

13. **Raw material:** Have DEKs/KEKs/HMACs/private keys/masters/seeds appeared in logs/repos/backups?
14. **DEK cache:** Do any hosts/apps retain plaintext DEKs, including after KMS disable?
15. **Wrapped DEK:** Which blobs/ciphertexts could have been taken or unwrapped?
16. **Signing:** Were artifacts/JWTs/certificates signed outside workflow?
17. **PKI trust:** Were certificates/JWKS/key sources altered without authorization?
18. **HMAC/partner:** Was there a shared secret leak, message replay, or out-of-version verification?
19. **KDF master:** Do subkeys depend on the same suspected root/seed?
20. **Nonce/RNG:** Is there AES-GCM nonce reuse or a DRBG/entropy issue?
21. **Agreement/TLS:** Are session/ticket/private-key materials or peer trusts affected?
22. **Backup/DR:** Have key copies, snapshots, archives, and restore activities been inventoried?
23. **Material provenance:** Was the key generated/imported/restored; did raw copies ever exist outside the boundary?
24. **Historical exposure:** Have earliest plausible exposure and old ciphertexts/outputs been analyzed?

### C. Isolation, rotation, and recovery

25. **Credentials/grants:** Have principals/roles been blocked and effective revocation verified?
26. **Provider key state:** Are `SUSPENDED`/`Disabled`/`COMPROMISED`/`Destroyed` and availability impacts understood?
27. **No fail-open:** During KMS errors, is there no fallback to suspected keys?
28. **New key:** If rotating, is new material generated from a **trusted source**, not a faulty RNG/master?
29. **Rewrap vs re-encrypt:** Was the right remediation selected for KEK vs raw DEK exposure?
30. **Signing trust:** Is the oracle blocked, verifiers/certificates updated, and historical signatures evaluated?
31. **HMAC coordination:** Have partners received the new secret with key versioning and anti-replay?
32. **Backup dependency:** Are old keys kept from destruction while needed ciphertexts/backups remain?
33. **Multi-region:** Have writers/readers/caches been fenced and updated?
34. **SoD:** Do key owner/custodian/security/incident roles have independent approvals where needed?
35. **Forensics:** Is sensitive evidence protected without copying raw secrets into tickets/logs?

### D. Verification and post-incident review

36. **Negative tests:** Are wrong principal/key/purpose/operation/state actually denied by the provider?
37. **Audit completeness:** Are provider, app, and control plane linked via key ID and correlation ID?
38. **Collector health:** Do dropped events or retention changes trigger alerts?
39. **Detection tuning:** Do rules account for baselines, release windows, backup jobs, and false positives?
40. **Dependencies:** Have all locations holding old raw keys/wrapped keys/data/trust versions been found?
41. **Residual risk:** Is it documented that rotation does not revoke copies already held by an attacker?
42. **Closure:** Is there sufficient evidence for incident decisions, remedial actions, and postmortem?
43. **Owner review:** Is someone accountable for fixing IAM, RNG, nonce, code, or key granularity root causes?
44. **Drill:** Is there a schedule of exercises with **test keys** and realistic recovery tests within allowed bounds?

## 31. Summary

**Indicators of compromise** are not just a log line saying “key leaked.” They can be **raw keys appearing outside protected zones**, **abused `Sign/Decrypt/Unwrap` APIs**, **altered grants/IAM**, **HSM tampering**, **RNG or AES-GCM nonce flaws**, **altered public trust**, or **copied backups containing secrets**. Each signal leads to a different hypothesis and impact scope.

A solid workflow must **distinguish suspicion from confirmation, identity compromise from key-material exposure, provider success from business authorization, KEK from DEK, and rotation from revocation/destruction**. KMS/HSM provides critical enforcement and evidence, yet **cannot see every operation performed on cached plaintext DEKs**; therefore it must be combined with **application audits, control-plane changes, host/backup telemetry, and key inventory**.

When indicators appear, prioritize **preserving evidence, isolating at-risk permissions, identifying the secret type and all dependent assets**, and then **replacing keys, rewrapping, re-encrypting, updating PKI/JWKS/HMAC trust, and verifying recovery** as appropriate. **Raw secrets or data already copied by an adversary do not vanish simply because a key is rotated.** Success is not “alerts stopped,” but **being able to explain what happened, limit damage, and prove abuse paths no longer work**.
