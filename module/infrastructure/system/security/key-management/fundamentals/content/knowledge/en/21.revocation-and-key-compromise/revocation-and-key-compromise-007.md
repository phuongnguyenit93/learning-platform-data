# Impact on Existing Ciphertexts — When a Key Is Revoked or Compromised

> **Chapter:** Revocation and compromise  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connect symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning objectives

After this lesson, you can:

1. Explain why **revoking, disabling, retiring, or rotating a key cannot alter already-existing ciphertexts**.
2. Distinguish **revoking key-usage permissions**, **key material compromise**, **suspected key exposure**, **lost key**, **cryptoperiod expiry**, and **key destruction**.
3. Analyze impact on historical ciphertexts when **DEKs, KEKs, private decryption keys, signing-only private keys, HMAC keys, KMS credentials**, or a service account with unwrap rights are compromised.
4. Explain **harvest now, decrypt later** risks, copied data snapshots, and why re-encrypting today does not revoke information an adversary obtained yesterday.
5. Use a **key inventory and dependency graph** to trace ciphertexts, wrapped DEKs, key versions, tenants, archives, backups, and replicas in scope.
6. Clearly distinguish **KEK rotation, DEK rewrap, data re-encryption, and key revocation**, including the security limits of each action.
7. Understand the impact on **AES-GCM confidentiality and integrity** when a DEK leaks, along with the difference between **cryptographic integrity** and provenance of historical data.
8. Evaluate **forward secrecy**, including TLS with ephemeral key agreement versus key-transport/envelope encryption schemes relying on long-term keys.
9. Design appropriate **KMS/HSM IAM, decrypt-only states, cache invalidation, auditing, key retirement, backup/DR, and incident response**.
10. Read Java/SQL examples, analyze case studies, build checklists, and self-test with concrete scenarios.

## 2. Core question: after revocation, are old ciphertexts still safe?

The answer **depends on what was revoked/exposed and what the attacker holds**—there is no single conclusion valid for every system.

If a ciphertext was created yesterday and today the system calls `DisableKey` or deletes an IAM grant, **yesterday's ciphertext bytes do not change automatically**. Nor does the encryption algorithm send a signal to every ciphertext copy to “forbid decryption.”

If an attacker **already holds the plaintext Data Encryption Key (DEK)** and a copy of the ciphertext encrypted under that DEK, disabling the key in KMS today does not make the attacker forget the key. They can run the decryption algorithm **outside KMS**, provided they have the required parameters and the ciphertext is decryptable with the stolen key.

Conversely, if the attacker only saw ciphertexts and **never obtained the key or a valid unwrap path**, restricting permissions, keeping the KEK safe, and investigating the incident can protect historical data. You cannot conclude from “the key was revoked” alone that ciphertexts were read.

### 2.1. Three independent questions to answer

- **Who can still decrypt the ciphertext?** Who holds raw keys, key handles, authorized KMS paths, or backup/recovery keys?
- **What did the attacker take, and when?** Did they get ciphertexts, wrapped DEKs, plaintext DEKs, private keys, app memory, backups, or KMS permissions?
- **Which data needs future protection?** Ciphertexts still in the system, historical snapshots, data distributed to recipients, and copies the attacker may have taken?

### 2.2. Simple model

```mermaid
flowchart TD
    A["Old ciphertext under key K"] --> B{"Does attacker hold raw K or equivalent unwrap capability?"}
    B -->|"Yes"| C["Can decrypt ciphertexts using K that attacker obtained"]
    B -->|"No / unclear"| D["Analyze access, EDKs, KMS grants, logs, and evidence"]
    C --> E["Revocation today does not revoke copied raw K"]
    D --> F["Restrict future access; investigate history; do not assume plaintext leaked"]
    E --> G["Replace key, re-encrypt controlled data, assess historical exposure"]
    F --> G
```

**Principle:** Revocation governs **future usage paths that you control**. It **does not guarantee** undoing a past disclosure.

## 3. Distinguishing key states and key-related events

| Concept | What happens | Do old ciphertexts change automatically? | Effect and limits |
| --- | --- | --- | --- |
| **Revoke IAM grant** | Withdraws a principal's permission to call KMS/app | **No** | Blocks future API paths; does not erase raw keys/caches that left KMS |
| **Disable key** | KMS stops allowing key use per state/policy | **No** | Can block KMS decryption; does not erase copied plaintext keys |
| **Retire key** | Stops key from creating new ciphertexts | **No** | Reduces new-use risk; old decrypts may remain allowed |
| **Rotate key/alias** | Selects new key/material for new operations | **No** | Old ciphertexts still need the old key unless migrated |
| **Rewrap DEK** | Rewraps the same DEK under a new KEK | **No** | Protects future DEK unwrapping; does not change an exposed DEK |
| **Re-encrypt data** | Uses new DEK/profile to create new ciphertext | **Yes** | Protects controlled data; does not delete old copies attacker took |
| **Destroy key material** | Destroys key per assurance/policy | **Not necessarily** | Can make data unrecoverable; does not erase raw copies outside boundary |
| **Key compromise** | Raw key or unauthorized key-usage capability exposed/abused | **No** | Can threaten confidentiality, authenticity, integrity per key type |
| **Key loss** | Owner loses ability to retrieve the key | **No** | Can make valid ciphertexts permanently undecryptable too |
| **Cryptoperiod expiry** | Usage window ended per purpose | **No** | Requires deciding encrypt-new vs decrypt-old and retention |

### 3.1. Cryptographic revocation is not a mathematical inverse operation

There is no general operation:

```text
revoke(key-v1)
  -> all ciphertext-v1 across every device become useless to an attacker
```

if the attacker already holds the **right secret material**. Key management controls only paths where **permissions and operations remain inside your trust boundary**.

### 3.2. Key state and business authorization are two separate layers

An `ENABLED` KMS key does not mean every end user may read documents encrypted under it. Conversely, a user authorized to read a document cannot decrypt it if the KMS key is `DISABLED`.

You need all of:

- **Application authorization:** principal → tenant/object/action.
- **Key authorization:** workload → KMS key/material version → operation.
- **Key lifecycle:** active/new-use, historical-use/decrypt-only, disabled, pending deletion.
- **Data integrity:** valid ciphertext/metadata and passing AEAD tag.

### 3.3. Disabling a key can break availability

If a KEK wrapping millions of DEKs is disabled, applications may be unable to unwrap EDKs, causing an **outage** even with no attacker present. When revoking during an incident, balance containment against business continuity within policy—never silently re-enable keys or skip authentication merely to “save availability.”

## 4. DEKs, KEKs, and impact on historical ciphertexts

### 4.1. Two layers of envelope encryption

```mermaid
flowchart LR
    P["Plaintext asset"] --> E["AEAD Encrypt under DEK-X"]
    D["DEK-X"] --> E
    E --> C[("Data ciphertext + nonce/tag")]
    K["KEK-A in KMS/HSM"] --> W["Wrap DEK-X"]
    D --> W
    W --> ED[("Wrapped DEK / EDK")]
    ED --> S["Encrypted object envelope"]
    C --> S
```

A **DEK** directly protects data ciphertext; a **KEK** wraps/unwraps DEKs. Different roles result in different **blast radii**.

### 4.2. DEK exposure

If `DEK-X` leaks, ciphertexts encrypted under **that exact DEK-X** face confidentiality risk. With symmetric AEAD, anyone knowing the DEK can forge **cryptographically valid ciphertexts/tags** under that key—so data integrity/provenance relying solely on the key must also be assessed.

**Never assume** a DEK was used for only one object if the implementation reused DEKs across revisions, chunks, services, or tenants. Inventory actual usage.

### 4.3. KEK exposure

If `KEK-A` leaks, an attacker can unwrap **wrapped DEKs under KEK-A** that they obtain, and thereby decrypt the corresponding ciphertexts.

Risk depends on:

- How many EDKs were protected under that KEK.
- Whether the attacker obtained EDKs/ciphertexts from DB dumps, backups, or logs.
- Whether the KEK was used across other tenants/regions.
- Whether multiple recipients/alternate wrappers exist.
- Whether DEKs were unwrapped by the attacker before containment.

**One leaked KEK can impact thousands or millions of ciphertexts**, yet never assert every object was definitely read without evidence.

### 4.4. Non-exportable KEKs can still be abused

A KEK inside an HSM that never exports raw keys can still be abused by a workload with `KMS Decrypt/Unwrap` permission to open many EDKs. The attacker does not need the raw KEK if they can invoke the API and receive **plaintext DEKs**.

**Protecting key material** and **controlling API usage** must be done together.

### 4.5. One DEK, multiple wrappers

```text
Data ciphertext-1 -- DEK-X
                        |-- Wrapped under KEK-A
                        |-- Wrapped under KEK-B (DR)
                        |-- Wrapped for Partner-C
```

Deleting the wrapper under KEK-A does not ensure loss of decryptability if KEK-B or Partner-C still holds a path to recover DEK-X. Conversely, deleting one KEK can cause data loss for objects lacking other wrappers.

Key inventory must manage complete **key-to-data** and **key-to-key/recipient** dependencies.

## 5. Compromised key type determines the nature of damage

| Exposed secret | Which historical ciphertexts are affected? | Limits to remember |
| --- | --- | --- |
| **AES DEK** | Can decrypt all ciphertexts using the DEK and forge AEAD ciphertexts/tags under it | Actual scope depends on key reuse, versions, and data copies |
| **Plaintext KEK** | Can unwrap matching EDKs and decrypt data | Requires EDKs and ciphertexts; unwrapped DEKs may still stay with attacker |
| **KMS credential with Unwrap** | Can access EDKs via KMS while credential/grant works | Revoking grant stops new use, yet historical calls and cached keys must be investigated |
| **RSA-OAEP private decryption key** | Old encrypted DEKs/secret blobs sent to corresponding public key can be decrypted if captured | Static key transport lacks inherent forward secrecy |
| **Signing-only private key** | Does not directly decrypt ciphertexts from a separate encryption system | Can forge signatures; affects trustworthiness of historical signatures |
| **HMAC key** | Does not directly decrypt separate AES ciphertexts | Can forge MACs; if key was reused improperly across purposes, blast radius grows |
| **TLS server signing key** | In TLS sessions with proper forward secrecy, does not automatically decrypt past traffic from signing key alone | Check TLS version/handshake/PSKs/ticket secrets and endpoints |
| **Traffic/session encryption key** | Can read records encrypted under that exact traffic key if captured | Key updates and scopes vary by protocol |
| **Password-derived encryption key** | Historical data vulnerable to offline guessing if ciphertext and KDF metadata leak | Password/KDF/salt strength and attacker resources matter greatly |
| **Public key/public certificate** | Public key itself **is not secret**; publishing it does not expose ciphertexts | Key substitution/trust-anchor compromise is a separate problem |
| **Secret seed/DRBG state** | Can threaten multiple keys generated in the same period if attacker reconstructs them | Investigate RNG/DRBG, snapshots/forks/reseeds, and key provenance |
| **Database snapshot without keys** | Yields ciphertexts/EDKs to analyze or decrypt later after obtaining keys | Unencrypted metadata/columns may still leak immediately |

### 5.1. Not “every key leak” decrypts data

For example, a stolen **ECDSA/Ed25519 signing-only** private key does not provide a mechanism to open AES-GCM ciphertexts protected by an independent DEK. However, the attacker can forge signatures and break trust/authentication systems.

Investigations must link **key usage** to **data flow**, rather than lumping all keys together.

### 5.2. Reusing one key across multiple purposes amplifies damage

If developers used the **same raw key** for AES encryption and HMAC, or reused one private key across multiple protocols without domain separation, an incident can spread wider than the nominal design.

Prioritize **key separation, explicit purpose/key-usage attributes, KDF domain separation**, and policies forbidding off-purpose key use.

## 6. Compromise time vs when the attacker captured ciphertexts

Accurate analysis requires a **timeline**, not just a `compromised=true` flag.

### 6.1. Event milestones

```text
T0: Generate DEK-X / KEK-A; start encrypting objects
T1: Create ciphertext-v1 and backup copy
T2: Attacker takes snapshot containing ciphertext + wrapped DEK
T3: Attacker obtains raw KEK-A or Unwrap capability
T4: SOC detects anomaly
T5: Revoke grants, disable key, stop new use
T6: Create DEK-v2, re-encrypt production data
T7: Old data/backup dependencies handled per policy
```

If an attacker holds a **snapshot from T2** and obtains the **key at T3**, they can decrypt that old snapshot **even after production is re-encrypted at T6**.

### 6.2. Harvest now, decrypt later

Adversaries can:

1. Collect ciphertexts/EDKs today.
2. Wait for an IAM flaw, key leak, private-key theft, algorithm weakness, or operational mistake in the future.
3. Decrypt data stored years earlier.

Therefore, manage **ciphertext retention, key exposure, and long-term security**. Never treat old ciphertexts sitting in storage without plaintext as proof that risk is over.

### 6.3. Detection time is not necessarily exposure start time

If a key is spotted in logs at 16:00, never assume the attacker **only obtained the key at 16:00**. Find:

- When the raw key first started being logged.
- When logs were generated/backed up.
- Log read permissions and exfiltration indicators.
- When the key was provisioned to workloads/recipients.
- Which data versions were encrypted under the key across the entire interval.
- Whether evidence remains or expired past retention.

Separate:

- `firstKnownCompromiseAt`: earliest evidenced timestamp.
- `lastKnownSecureAt`: last time the key could be proven safe.
- `detectedAt`: when discovered.
- `containedAt`: when controlled leak paths were blocked.
- `impactWindow`: assumed window requiring assessment, including uncertainty.

### 6.4. Never claim “all old ciphertexts were exposed”

If a raw DEK leaked yet the attacker obtained zero ciphertexts, evidence does not support claiming data was read. Yet if ciphertexts sat in a public cloud bucket or the attacker dumped the DB, historical data exposure must be treated seriously.

**Assess risk and evidence accurately—neither exaggerate nor downplay.**

## 7. Confidentiality of old ciphertexts after compromise

### 7.1. Knowing the right DEK usually suffices to decrypt offline

For AES-GCM (or equivalent symmetric AEAD), anyone holding:

```text
Plaintext DEK K
nonce/IV N
ciphertext + tag CT
AAD (or enough metadata to reconstruct AAD)
algorithm/format
```

can run decrypt/verify outside KMS. Nonce/AAD are normally **not secrets**; an attacker can obtain them alongside the encrypted object.

**KMS `DisableKey` plays no role in offline decryption if the attacker already holds raw DEK K.**

### 7.2. Impact by key scope

| DEK scope | What one exposed DEK can impact | What to investigate |
| --- | --- | --- |
| **Per-record/object** | One object and versions/chunks reusing the key | Was it truly one-time DEK; are there backups? |
| **Per-batch** | All objects in the batch using that DEK | Batch IDs, encrypted versions, nonce strategy |
| **Per-tenant** | Many objects belonging to a tenant | Data asset inventory, exports, snapshots |
| **Service-wide shared** | Potentially multiple tenants/regions | Large blast radius, cross-service reuse |
| **Session/traffic key** | Records/frames within that key scope | Protocol epochs, key updates, capture windows |
| **Unknown reuse** | Unbounded so far | Treat unknown dependencies as findings; do not assume narrow scope |

### 7.3. DEKs can appear outside KMS

A `GenerateDataKey`-style KMS API may return **plaintext DEK + wrapped DEK**. Then:

- App RAM holds the plaintext DEK.
- Tracing/APM may accidentally capture KMS responses.
- Worker dumps can save keys.
- DEK caches may outlive grant revocation.
- A compromised application can exfiltrate both keys and plaintexts.

A non-exportable KEK **does not mean DEKs stay inside the HSM**.

## 8. Integrity and authenticity of historical ciphertexts are affected too

### 8.1. A valid AES-GCM tag is no longer proof of trusted origin once the key leaks

An AES-GCM authentication tag proves the ciphertext/AAD was produced or authenticated by **someone holding the matching key**, under valid cryptographic and nonce assumptions.

If an attacker holds the raw DEK, they can generate **cryptographically valid ciphertexts and tags** under that key. Therefore:

- A valid tag post-compromise **does not prove** the ciphertext came from an authorized application.
- An attacker with **storage write access** can replace blobs with forged ciphertexts.
- If the attacker only has read-only ciphertexts and cannot modify data, forgery capability does not imply they altered live records.
- Applications must still check authorization, object revisions, and expected data provenance.

### 8.2. AEAD tags do not provide anti-rollback

Even **before** compromise, an adversary with write access can replay an older valid ciphertext along with its nonce/tag/AAD. The tag will still verify.

To prevent rollback when the business requires it:

- Monotonic business/data revisions from a trusted source.
- Append-only audits/manifests with integrity protection.
- Database transaction integrity + version checks.
- Trusted timestamps or external freshness anchors.
- Full-state protection rather than protecting a single row.

Never treat an `updatedAt` column in the same DB where the attacker has rollback rights as an independent anchor.

### 8.3. AAD is not access control

AAD cryptographically binds metadata to the ciphertext. It does not prove **the caller is authorized to read** an object. If an attacker has the DEK, they can compute valid tags for chosen AAD; hence you need independent **authenticated principals, tenant/object policies, and trusted metadata**.

### 8.4. Investigation outcomes may require classifying historical data

An organization might classify records as:

- **Verified pre-compromise source:** strong independent integrity/provenance evidence.
- **Cryptographically valid but provenance uncertain:** AEAD tag passes, yet the key could have been used by an attacker.
- **Tampered/corrupt:** tag mismatch or invalid metadata.
- **Rollback-suspected:** anomalous version regression despite valid tag.
- **Unauthenticated legacy ciphertext:** older algorithm lacking MAC/tag, requiring separate risk controls.

Never automatically re-encrypt **unverified** data and declare it trustworthy just because the new target AES-GCM tag is valid. If the source was forged, re-encryption merely wraps forged data anew.

## 9. Revoking permissions differs from erasing knowledge of a key

### 9.1. KMS IAM revocation controls only the KMS path

A workload with `kms:Decrypt` can use the key via KMS. Revoking the grant stops **subsequent calls** per provider semantics and propagation.

Yet grant revocation **does not**:

- Erase plaintext DEKs sitting in app memory.
- Destroy raw DEKs copied to logs/backups.
- Delete old ciphertexts.
- Destroy alternate KEK/recipient wrappers.
- Revoke plaintext documents users already downloaded.
- Clear cached decryption results.

### 9.2. Caching is part of the incident blast radius

```mermaid
sequenceDiagram
    autonumber
    participant A as App worker
    participant K as KMS
    participant S as Encrypted storage
    A->>K: Unwrap DEK under approved grant
    K-->>A: Plaintext DEK
    A->>A: Cache DEK for a period
    Note over K: Grant revoked or KEK disabled
    A->>S: Read ciphertext old object
    S-->>A: Ciphertext + nonce/tag
    A->>A: Local decrypt using cached DEK
    Note over A: No KMS call => grant revoke cannot block local use
```

Designs must define **cache TTLs, max uses, scopes, invalidation, strict cutoffs, and memory exposure**.

### 9.3. When is a strict cutoff needed?

For instance, when a principal is offboarded or a service account is compromised, policy may demand **zero further decrypts** after the revocation timestamp.

Changing an IAM grant alone **is insufficient** if application caches hold plaintext keys. You may need:

- Stopping workloads/rotating credentials.
- Reliable cache invalidation/flushing.
- Per-request KMS-backed operations or reauthorization gates.
- Network isolation and fencing stale workers.
- Auditing every location holding raw key copies.
- Assessing data decrypted prior to the cutoff.

“Strict cutoff” can be asserted only within **endpoints you actually control**, never forcing an attacker to lose a raw key they already possess.

## 10. Where do old ciphertext copies live?

### 10.1. Storage is not just active database rows

Copies of a ciphertext may exist in:

- Database backups and full/incremental snapshots.
- Write-ahead logs (WAL), CDC topics, transaction logs.
- Read replicas, multi-region replicas, and failover snapshots.
- Object storage versioning, archive tiers, retention buckets.
- Search indexes, analytics lakes, ETL exports, and data warehouses.
- Caches/CDNs, client syncs, and offline downloads.
- Testing environments or support reproductions.
- Authorized third-party processors/partners receiving data.
- Logs, crash dumps, debugging bundles if misconfigured.
- Attacker-held snapshots or stolen media.

### 10.2. Different copy locations carry different risk profiles

| Copy location | Who can access | Risk when key leaks |
| --- | --- | --- |
| Active production DB | Workloads, DBAs, stolen DB credentials | Decryptable if matching key/EDK is obtained |
| Encrypted backup | Backup operators, DR roles, attacker with backup | Backup encryption is a separate layer; check dependencies |
| Historical object versions | Admins, restore readers | May keep ciphertexts encrypted under old DEKs |
| Client offline copy | Recipient who downloaded it | Server cannot force clients to delete local copies |
| Partner archive | Third parties under contract | Requires coordinated scoping/revocation/notification |
| Attacker snapshot | Outside your control | Re-encrypting production does not alter snapshot bytes |
| Logs/heap dumps | Observability/support/admins | May hold both plaintext keys and ciphertexts |
| Storage encrypted at rest | Storage provider/authorized services | Does not replace key wrapping/app-level authorization |

### 10.3. Backup retention and key retention are two separate schedules

If backups retain ciphertext-v1 for two years while `DEK-v1`/`KEK-v1` is deleted after 30 days, data may become unrestorable.

If old keys are kept to preserve restoreability, those keys **remain security dependencies** requiring appropriate IAM, decrypt-only constraints, and audits. Neither “delete keys immediately” nor “keep keys forever” fits every risk/retention policy.

### 10.4. Never equate copies you control with copies held by an attacker

An organization can migrate active/backup datasets per policy. It cannot force an attacker to erase stolen ciphertexts, nor revoke plaintexts already recorded by a legitimate recipient.

**Incident designs must reflect this limit in impact assessments and notices**, rather than promising re-encryption “wiped out past risk.”

## 11. Revoke, rewrap, and re-encrypt: picking the right response

### 11.1. High-level decision matrix

| Situation | Revoke/disable | Rewrap EDK | Replace DEK + re-encrypt data | What to investigate |
| --- | --- | --- | --- | --- |
| **Service role leaked, no raw DEK evidence** | Yes, stop API use | Possibly, depending on KEK/grant scope | Depends on probability DEKs were unwrapped | Audit calls, cached keys, snapshots, exfiltration |
| **Raw DEK confirmed leaked** | Needed for containment, **insufficient** | **Insufficient** if old DEK kept | Strongly consider for controlled data | All ciphertexts under DEK, copies, and history |
| **Raw KEK confirmed leaked** | Block key use, replace KEK | Usually yes if data keys unexposed | May be needed when DEKs were/could be unwrapped | EDKs, KMS calls, old backups, data scope |
| **KEK nearing new-use expiry, no compromise** | Transition state per policy | Can migrate old EDKs | Not always mandatory | Cryptoperiod, retention, and compliance |
| **Recipient private decrypt key leaked** | Revoke/rotate key pair and grants | Migrate encrypted keys to new recipient key | Possibly needed if attacker opened DEKs | Archived encrypted key blobs, sessions |
| **Signing-only key leaked** | Revoke signing auth/cert | Not directly tied to DEKs | Does not require re-encrypting data ciphertexts | Forged signatures, timestamps, provenance |
| **Customer intentionally revokes BYOK key** | Respect customer policy | Only with valid authorization | Never bypass unilaterally | Contracts, data accessibility, authorized recovery |
| **GCM nonce reuse** | Stop affected DEK new-use | Does not fix reuse | Consider new DEK + data re-encryption | Privacy/integrity impact on old ciphertexts |
| **Key lost, no recovery path** | Does not solve availability | Impossible if cannot unwrap | **Impossible** on undecryptable ciphertexts | Backups, alternate authorized recipients, DR |

**The matrix is investigative guidance**, not a substitute for security/legal decisions grounded in real data.

### 11.2. Rotating a KEK does not change the data

Example:

```text
Data CT_old = Encrypt(DEK-X, data)
EDK_old     = Wrap(KEK-A, DEK-X)
EDK_new     = Wrap(KEK-B, DEK-X)

CT_old is still CT_old; DEK-X is still DEK-X.
```

If an attacker already holds `DEK-X`, the new wrapper changes nothing for them. If the attacker does not know DEK-X and only holds `EDK_old`, evaluate whether KEK-A ever leaked and whether they could open `EDK_old`.

### 11.3. Re-encryption replaces the data ciphertext

```text
data P
  -> CT_old = AEAD_Encrypt(DEK-X, N1, AAD1, P)

migration inside trusted runtime:
  P = AEAD_Decrypt(DEK-X, N1, AAD1, CT_old)
  DEK-Y = approved fresh data key
  CT_new = AEAD_Encrypt(DEK-Y, N2, AAD2, P)
```

To protect controlled data, publish **CT_new + fresh nonce/tag + wrapped DEK-Y + key reference + format/AAD schema** atomically as a logical version.

### 11.4. Re-encryption is not “erasing traces”

If an attacker previously captured `CT_old` and `DEK-X`:

- `CT_new` is protected under the fresh `DEK-Y`.
- **`CT_old` in the attacker's hands remains decryptable with `DEK-X`.**
- Plaintext copies that left the system are not revoked.
- Data leak impact and compliance must still account for historical data.
- Re-encryption does not undo earlier data tampering.

Phrase accurately: *“Data within our control has been re-encrypted to protect future versions,”* never *“all previously exposed data is safe again.”*

### 11.5. Re-encryption does not fix compromised source integrity

If `DEK-X` leaked and an attacker had storage **write** access, `CT_old` might be forged ciphertext with a valid AEAD tag. Re-encrypting `CT_old` into `CT_new` under a new key simply **re-packages forged data** under a fresh tag.

Verify **independent provenance/business integrity** whenever the threat model includes adversary write access: version history, application audits, signed manifests, trusted sources, or reconciliation against verified ledgers/backups.

## 12. Priority order when handling a key compromise

A security incident typically has **two distinct objectives**:

- **Immediate containment:** stop the attacker from continuing to access or use keys through systems you control.
- **Historical impact/remediation:** determine which past data could have been read/modified and rebuild future protections.

### 12.1. Handling principles

```mermaid
flowchart TD
    A["Detect key compromise / suspected compromise"] --> B["Preserve evidence, validate incident scope"]
    B --> C["Contain: revoke grants, isolate workloads, stop new-use"]
    C --> D["Inventory: key type, material version, dependent EDKs, ciphertexts"]
    D --> E["Timeline: since when did attacker hold key, blobs, rights?"]
    E --> F{"Could key material/unwrap capability be exposed?"}
    F -->|"Yes or cannot exclude"| G["Risk-based new keys, rewrap/re-encrypt, data integrity review"]
    F -->|"Insufficient evidence"| H["Reduce permissions, monitor, and investigate further"]
    G --> I["Verify migration, replicas, backups, and third parties"]
    H --> I
    I --> J["Owner/SOC/compliance assessment and notifications as required"]
```

### 12.2. Preserving evidence without continuing to expose the key

When key material is discovered in logs:

- Restrict log read permissions and isolate copies containing the key if permitted.
- Maintain chain-of-custody/evidence per incident procedure.
- Never copy raw keys into chat/email/tickets for discussion.
- Extract **sanitized metadata** for investigation.
- Reconcile log copies, retention, backups, and forwarded logs.
- Identify which systems read or exported the logs.
- Never arbitrarily delete evidence ahead of investigative/legal holds.

### 12.3. Halt new-use while weighing historical availability

An old key may move to **Decrypt-only** if immediate disabling is not required and policy allows. In severe compromises, **immediate disable** may be needed for containment, interrupting historical data reads.

Define who approves that trade-off, which services are impacted, whether a valid DR/recovery path exists, and how outages are communicated. **Never carelessly re-enable a compromised key just to meet an SLO.**

### 12.4. Never apply one formula to every incident

- **IAM credential compromise:** revoke credentials/roles, inspect KMS logs and cached DEKs.
- **Raw DEK leak:** assess affected ciphertexts and replace DEK/re-encrypt.
- **Raw KEK leak:** assess all wrapped keys/EDKs and potential unwrapped DEKs.
- **Private decryption key leak:** urgently assess encrypted keys/records sent to that public key.
- **Signing key leak:** revoke new signing; examine historical signatures/trust records.
- **Lost key (no leak):** prioritize authorized recovery; data may be undecryptable.

## 13. Forward secrecy: why are some old ciphertexts affected differently?

**Forward secrecy** (historically called Perfect Forward Secrecy in TLS contexts) is a property of a **key-establishment protocol** in which a later compromise of long-term authentication keys **does not automatically reveal previously established session secrets**, under the protocol's assumptions.

### 13.1. TLS with ephemeral key agreement

In TLS 1.3 sessions using proper (EC)DHE and key schedules, the server's signing key/certificate private key mainly **authenticates the handshake**. Traffic keys are then derived from ephemeral shared secrets and transcripts per protocol.

If **only the server signing key** is taken later, an attacker who recorded earlier sessions **normally cannot** derive old traffic keys from that signing key alone.

Yet still verify:

- Were ephemeral private values or traffic secrets exposed?
- Were PSK/session resumption secrets or ticket keys compromised?
- Was there key logging/debugging, memory dumps, or endpoint compromise?
- What were the actual handshake suite/mode and session retention?
- Was the session properly authenticated and securely configured?

**Never claim “TLS 1.3 protects all past ciphertexts in every scenario.”**

### 13.2. Static RSA key transport is a different model

In a custom protocol wrapping DEKs with RSA-OAEP under a **long-term recipient RSA public key**:

```text
DEK-X -> RSA-OAEP(PublicKey_B, DEK-X) -> encryptedDEK
```

If an attacker collects `encryptedDEK` today and obtains **PrivateKey_B** later, they can decrypt old `encryptedDEK` blobs unless another independent layer protects them. That **is not forward secrecy**.

RSA-OAEP can still be valid key transport under a threat model, provided the dependence of historical ciphertexts on the **long-term safety of private key B** is accounted for.

### 13.3. HPKE and mode-dependent properties

HPKE (RFC 9180) combines KEM/KDF/AEAD; **never assume every HPKE mode gives every forward secrecy property**. If an encrypted payload is protected for a recipient's long-term private key, an attacker holding that private key plus recorded encapsulations/ciphertexts can recover payloads depending on mode and other secret inputs.

Assess the specific **HPKE mode/suite, key lifecycle, compromise assumptions, and protocol usage** rather than just looking at the “HPKE” label.

### 13.4. At-rest encryption usually lacks session-handshake forward secrecy

An object stored long-term under `DEK-X` typically requires **the same DEK-X** to decrypt years later. Thus if DEK-X leaks, corresponding ciphertexts can be read.

Blast-radius reduction techniques:

- **Per-object DEKs** or narrowly scoped DEKs.
- Rotation and re-encryption aligned with cryptoperiods.
- KMS/HSM protection of KEKs and IAM.
- Limiting plaintext DEK lifetimes in memory.
- Key derivation with domain separation where appropriate.
- Controlled backup/key lifecycles.

These techniques **shrink blast radius**; they do not turn all at-rest encryption into a forward-secret protocol.

### 13.5. Comparison diagram

```mermaid
flowchart LR
    subgraph S["TLS session with ephemeral secrets"]
      SK["Long-term signing key"] --> AUTH["Authenticate handshake"]
      EP["Ephemeral key agreement"] --> TK["Traffic keys"]
      AUTH --> TK
    end
    subgraph R["Static public-key key transport"]
      RP["Recipient long-term public key"] --> ENC["Encrypt archived DEK"]
      PRIV["Recipient long-term private key"] --> DEC["Decrypt archived DEK"]
      ENC --> DEC
    end
```

The diagram illustrates **key roles**, not a complete TLS/HPKE implementation.

## 14. Private keys, certificates, and historical digital signatures

### 14.1. Certificate revocation differs from breaking data ciphertexts

Revoking an X.509 certificate or signing credential mainly affects **trust evaluation when verifying identities/signatures**, without altering AES ciphertexts encrypted by a separate DEK.

Distinguish:

- **Encryption private key:** can decrypt encrypted DEKs/secret records addressed to its public key.
- **Signing private key:** creates signatures; does not automatically decrypt AES ciphertexts.
- **CA private key:** can severely impact certificate issuance and trust chains, requiring PKI incident policy.
- **TLS server signing key:** authenticates certain handshakes; not synonymous with traffic encryption keys.
- **Timestamping authority key:** can impact trustworthiness of signing-time proofs.

### 14.2. Are signatures made before compromise still valid?

There is no blanket rule “certificate revoked today automatically invalidates all prior signatures.” Nor may you **automatically** claim all prior signatures remain trustworthy.

Analyze:

- Is the **trusted signing time** proven by a trusted timestamp/countersignature or LTV evidence?
- Was the certificate valid and unrevoked **at that reliably proven time**?
- Was the revocation reason **keyCompromise, cessationOfOperation, affiliationChanged**, or something else?
- How do policy rules handle revocation/invalidity dates and historical CRL/OCSP evidence?
- When did compromise begin, and could forged signatures have occurred before detection?
- What do legal/PKI/verification software policies require?

A signature may mathematically **verify** under a public key even after the private key leaked. Yet **origin trust, timing, and authority** must be evaluated separately.

### 14.3. Separating mathematical verification from trust verification

```text
Verify(signature, publicKey, message) == true
    does not automatically prove:
      signer had authority?
      key was uncompromised at signing time?
      message was not replayed?
      certificate chain valid at evaluated time?
      timestamp trustworthy?
```

Likewise, a valid AES-GCM tag after DEK exposure does not prove the ciphertext was created by an authorized service.

### 14.4. Historical verification evidence

Long-term signing systems may need to archive:

- Certificate chains.
- Valid CRL/OCSP responses or revocation status evidence per profile.
- Trusted timestamp tokens.
- Signature format/version/algorithm.
- Policies and approval rationales.
- Audit logs/timelines.

Never rely solely on a **current OCSP result** to infer historical signing-time status. Follow your organization's signature verification standards and profiles.

### 14.5. Signing-key compromise should not trigger pointless data re-encryption

If a private key is signing-only and unrelated to DEKs/KEKs, focus on **stopping new signing, revoking certificates, replacing signing keys, and assessing historical signatures**. Re-encrypting all AES ciphertexts does not solve a signature trust problem and adds operational risk.

## 15. KMS/HSM, historical permissions, and cached plaintext keys

### 15.1. KMS auditing helps but is not absolute proof

KMS logs help find:

- `Decrypt/Unwrap` calls after grants were broadened.
- Caller identities, key resource IDs, timestamps, and outcomes.
- Unusual activity across accounts/regions/tenants.
- Policy/grant/key-state changes.
- Cross-account key usage, imported keys, and unusual error bursts.

However, a **cached plaintext DEK** used locally **does not emit a KMS Decrypt event per read**. Provider logs can also have latency, sampling, retention limits, or coverage settings.

Never conclude “zero KMS Decrypt logs => zero data decrypted.”

### 15.2. Historical decrypt-only differs from a disabled key

A key past its new-encryption period may still need `Decrypt/Unwrap` for historical ciphertexts. Governance model:

```text
PENDING
  -> ACTIVE_FOR_NEW_USE
  -> HISTORICAL_DECRYPT_ONLY
  -> DISABLED
  -> PENDING_DELETION
  -> DESTROYED
```

This is a **policy model**, not necessarily native KMS state names. Enforcement may require IAM, app checks, key alias mapping, and traffic admission gates.

### 15.3. IAM revocation may not be as instant as clearing RAM

Practical reality includes:

- Propagation of IAM/key policies.
- Cached tokens/roles and credential expirations.
- Queued/in-flight KMS operations.
- Application-side DEK caches.
- Partner services that already unwrapped keys.
- Recovery keys in DR.
- Offline copies or snapshots.

A strict cutoff plan must define a provable enforcement point and scope. **Never promise attacker-held raw keys were revoked solely because grants were revoked.**

### 15.4. Concrete limits of HSM non-exportability

A non-exportable KEK cannot have its raw bytes read via normal APIs, yet can still be **used by an actor holding an Unwrap grant**. If the API returns plaintext DEKs, subsequent DEK security depends on the application.

If the HSM supports opaque key handles and internal decrypt/import without exposing raw keys, that provides a stronger boundary for some use cases—yet **still does not replace IAM and authorized object access**.

### 15.5. Key sharing outside KMS

If a DEK was distributed to 3 recipients, the sender's KMS controls only **some usage paths**. Recipients may hold plaintext keys or rewrap them under their own keys.

Define shared responsibility, revocation rights, key destruction/rotation, data retention, and recipient attestations—without assuming every copy can be recalled.

## 16. Cryptoperiods and the role of decrypt-only

### 16.1. Two periods typically differ

- **Origination usage period:** interval during which a key may create new ciphertexts.
- **Historical/recipient usage period:** interval during which the key is needed to decrypt legitimately created past data.

A key can exit its **new encryption period** while still required for historical decryption under retention, legal hold, or DR.

### 16.2. Under compromise, decrypt-only is not automatically safe enough

If an attacker could have abused the old key, letting all workloads keep calling Decrypt for years can leave the hole open.

Options per incident policy:

- Disable completely, accepting a controlled outage.
- Restrict historical decrypt strictly to an isolated recovery workload.
- Minimize grants with time-bound approvals.
- Re-encrypt controlled data under fresh keys.
- Retain the old key solely for unmigrated data dependencies.
- Destroy once retention ends, evidence is secure, and approvals pass.

Never pick “decrypt-only” automatically for every compromise.

### 16.3. Key destruction does not make attackers forget the key

Destroying the original KEK/DEK in KMS prevents dependent apps from decrypting. Yet attackers who already captured raw keys keep them; cryptographic erasure can be concluded only after checking **all key/data recovery paths** under the threat model.

### 16.4. Key retention follows data retention

Examples:

- Session traffic keys have short protocol lifetimes.
- Object DEKs follow multi-year retention.
- KEKs wrap many DEKs across historical data.
- Signing keys may require preserving public verification artifacts rather than retaining private keys.
- Backup recovery keys may have long lifetimes under strict controls.

Never apply a blind “delete every key after 90 days” rule divorced from data dependencies and compliance.

## 17. Java 17: proving revocation does not alter existing ciphertexts

The example below simulates **encrypting the same plaintext under an old DEK and a new DEK**, showing that an actor holding the **old DEK** can still open the **old ciphertext**, even after the system forbids the old DEK for new encryptions.

This is an educational Java 17 program—it **does not** connect to a real KMS, perform exfiltration, or manage IAM.

### 17.1. Standalone AES-256-GCM demo

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class HistoricalCiphertextDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private HistoricalCiphertextDemo() {}

    record Envelope(byte[] nonce, byte[] ciphertextAndTag) {}

    static SecretKey newDek() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static Envelope encrypt(
            SecretKey dek, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        return new Envelope(nonce, cipher.doFinal(plaintext));
    }

    static byte[] decrypt(
            SecretKey dek, Envelope record, byte[] aad)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, record.nonce()));
        cipher.updateAAD(aad);
        // If tag mismatches, doFinal throws and returns no data.
        return cipher.doFinal(record.ciphertextAndTag());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        SecretKey oldDek = newDek();
        byte[] plaintext =
            "Invoice: example payload"
            .getBytes(StandardCharsets.UTF_8);
        byte[] aad = "tenant-42|invoice-1|format-v1"
            .getBytes(StandardCharsets.UTF_8);

        // Pre-incident: data encrypted with old DEK.
        Envelope archivedOldCiphertext =
            encrypt(oldDek, plaintext, aad);

        // Post-incident response: fresh key, new ciphertext.
        SecretKey newDek = newDek();
        byte[] sourceRecovered = null;
        byte[] attackerRecovery = null;
        byte[] newRecovered = null;

        try {
            sourceRecovered =
                decrypt(oldDek, archivedOldCiphertext, aad);

            Envelope newCiphertext =
                encrypt(newDek, sourceRecovered, aad);

            newRecovered = decrypt(newDek, newCiphertext, aad);

            // Simulation: actor retained old DEK and old CT pre-revoke.
            // No KMS calls here; local decryption still succeeds.
            SecretKey attackerHeldOldDek = oldDek;
            attackerRecovery = decrypt(
                attackerHeldOldDek, archivedOldCiphertext, aad);

            System.out.println(
                "New ciphertext verified: " +
                Arrays.equals(plaintext, newRecovered));
            System.out.println(
                "Old ciphertext STILL decryptable by old DEK: " +
                Arrays.equals(plaintext, attackerRecovery));

        } finally {
            Arrays.fill(plaintext, (byte) 0);
            if (sourceRecovered != null)
                Arrays.fill(sourceRecovered, (byte) 0);
            if (newRecovered != null)
                Arrays.fill(newRecovered, (byte) 0);
            if (attackerRecovery != null)
                Arrays.fill(attackerRecovery, (byte) 0);
        }
    }
}
```

### 17.2. Takeaways from the demo

- Re-encrypting under `newDek` produces a **valid new ciphertext**.
- `archivedOldCiphertext` remains intact, and **`oldDek` still opens it** in the example.
- The simulation never calls `KMS Decrypt`, because the actor holds the raw key.
- Revoking/disabling a key **is a policy/availability change**; it does not alter the mathematics of AES-GCM on old ciphertexts.
- A **genuinely independent `newDek`** isolates future ciphertexts, yet does not erase historical disclosure.

### 17.3. Why not use this code verbatim in production?

1. Keys are JCA-generated without KMS/HSM custody or IAM.
2. Both `oldDek` and `newDek` live as JVM objects; demo does not guarantee zeroization of key material.
3. `record Envelope` contains mutable `byte[]`; production requires defensive copies and size checks.
4. AAD here is an illustrative string; production needs **canonical trusted encoding/versioned context**.
5. Each DEK encrypts once in the demo; reusing a DEK across objects requires **system-wide nonce uniqueness and key usage limits**.
6. Lacks envelope metadata/EDKs, atomic DB writes, data-owner authorization, anti-rollback, or auditing.
7. Demo does not establish forward secrecy or breach occurrence.
8. Omits a real `DisableKey` lifecycle call, since the goal is illustrating **revocation limits**.

### 17.4. Do not fake “raw key revoked” with a boolean flag

```java
// WRONG IF TREATED AS PROTECTING EXPOSED RAW KEYS:
boolean keyRevoked = true;

// An app variable/flag cannot erase:
// 1. key byte[] already copied into another process;
// 2. keys exported to logs/backups;
// 3. ciphertexts inside an attacker-held snapshot.
```

Revocation must pair with **enforceable controls**: KMS IAM, key states, workload isolation, cache invalidation, key rotation, asset migration, and incident workflows.

## 18. Java: controlling historical decryption with explicit policy

When a key is retired without compromise, applications may need to allow **historical data decryption**. Conversely, a `COMPROMISED` key may require emergency handling or be blocked on normal read paths.

### 18.1. Sample policy gate

```java
import java.security.GeneralSecurityException;
import java.util.Objects;

public final class HistoricalKeyPolicy {
    enum LifecycleState {
        ACTIVE,
        DECRYPT_ONLY,
        DISABLED,
        COMPROMISED,
        DESTROYED
    }

    record KeyPolicy(
        String canonicalKeyId,
        String tenantId,
        LifecycleState state,
        boolean allowNewEncrypt,
        boolean allowHistoricalDecrypt) {}

    public void requireUse(
            KeyPolicy trustedPolicy,
            String authenticatedTenant,
            boolean encryptNew) throws GeneralSecurityException {

        Objects.requireNonNull(trustedPolicy);
        if (!trustedPolicy.tenantId().equals(authenticatedTenant)) {
            throw new GeneralSecurityException("Key scope mismatch");
        }

        if (trustedPolicy.state() == LifecycleState.DISABLED
                || trustedPolicy.state() == LifecycleState.COMPROMISED
                || trustedPolicy.state() == LifecycleState.DESTROYED) {
            throw new GeneralSecurityException(
                "Key blocked by lifecycle policy");
        }

        if (encryptNew) {
            if (trustedPolicy.state() != LifecycleState.ACTIVE
                    || !trustedPolicy.allowNewEncrypt()) {
                throw new GeneralSecurityException(
                    "New encryption not allowed");
            }
        } else if (!trustedPolicy.allowHistoricalDecrypt()) {
            throw new GeneralSecurityException(
                "Historical decrypt not allowed");
        }
    }
}
```

### 18.2. Important limitations

- `KeyPolicy` must come from a **trusted/authoritative source**, never from user requests or attacker-modifiable metadata.
- Callers must still pass **authentication and object-level authorization**; tenant matching alone is not enough.
- Actual operations must invoke KMS/HSM/Java crypto APIs under approved profiles.
- Real policies may restrict by time, grant, purpose, or emergency approvals beyond this sample enum.
- The gate stops application operations **within systems you control**, not offline decryption by an attacker holding raw keys.
- Strict cutoff requires handling **cached DEKs, in-flight requests, IAM propagation, and stale workers**.
- Rejecting compromised keys on production read paths can cause outages; recovery-only paths need separate approval/controls.

### 18.3. Audits without key bytes

A historical decrypt audit event should capture policy-compliant metadata:

```text
eventTime
principalId / workloadId
tenantId / objectId or scoped asset reference
actualKeyMaterialRef / keyVersion
operation: HistoricalDecrypt
policyVersion / outcome / reason
correlationId
```

**Never log plaintext keys, replayable ciphertexts, object plaintexts, or full KMS responses** just to prove which key was used.

## 19. Key inventory: finding every ciphertext still depending on an old key

### 19.1. Tracing a key to all data assets

An organization must be able to answer:

> “If `KEK-A` or `DEK-X` is compromised today, which data in production, archives, backups, and external recipients may be affected?”

```mermaid
flowchart TD
    A["KEK material version / provider key resource"] --> B["Wrapped DEKs / recipient envelopes"]
    B --> C["DEK family + key material identity"]
    C --> D["Ciphertext objects + old versions"]
    D --> E["Tenant/data owner/classification"]
    D --> F["Backup / snapshot / archive / CDC"]
    C --> G["Third-party recipients / cross-region copies"]
    A --> H["KMS grants, IAM, audit, lifecycle"]
```

**Having only a list of KEK resources in KMS is insufficient** to know data exposure. You need a **dependency graph**, data catalog, and tracking of systems holding historical ciphertexts.

### 19.2. A key can have multiple identifiers

Distinguish:

- **Logical key family:** e.g., `billing-kek`.
- **KMS resource identity:** key ID/ARN/URI and account/region.
- **Actual key material version:** per provider semantics.
- **Alias:** mutable pointer.
- **Wrapped DEK identity:** a specific encrypted data key blob.
- **Raw DEK identity:** may lack an independent ID outside object/DEK scope, yet dependencies must remain traceable.
- **Crypto format version:** ciphertext/AAD schema, **not key material version**.

An alias `current` pointing to v2 **does not prove** old blobs were rewrapped or migrated.

### 19.3. Illustrative PostgreSQL schema

```sql
-- Metadata registry; MUST NOT store raw KEKs/DEKs.
CREATE TABLE crypto_key_registry (
    key_ref                TEXT PRIMARY KEY,
    logical_key_family     TEXT NOT NULL,
    key_kind               TEXT NOT NULL,
    owner_team             TEXT NOT NULL,
    custodian_team         TEXT NOT NULL,
    environment            TEXT NOT NULL,
    lifecycle_state        TEXT NOT NULL,
    allow_new_use          BOOLEAN NOT NULL,
    last_reviewed_at       TIMESTAMPTZ,
    CHECK (key_kind IN ('KEK', 'DEK_REF', 'ASYMMETRIC_PRIVATE')),
    CHECK (lifecycle_state IN (
        'PENDING', 'ACTIVE', 'DECRYPT_ONLY',
        'DISABLED', 'COMPROMISED', 'PENDING_DELETION'
    ))
);

-- Each row is a logical version of an encrypted asset.
CREATE TABLE encrypted_asset_version (
    tenant_id              TEXT NOT NULL,
    object_id              UUID NOT NULL,
    object_version         BIGINT NOT NULL,
    crypto_format          SMALLINT NOT NULL,
    algorithm              TEXT NOT NULL,
    nonce                  BYTEA NOT NULL,
    ciphertext_and_tag     BYTEA NOT NULL,
    wrapped_dek            BYTEA NOT NULL,
    wrapping_kek_ref       TEXT NOT NULL
                           REFERENCES crypto_key_registry(key_ref),
    aad_schema             TEXT NOT NULL,
    storage_class          TEXT NOT NULL,
    is_current             BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, object_id, object_version),
    CHECK (object_version > 0),
    CHECK (octet_length(wrapped_dek) > 0),
    CHECK (octet_length(nonce) > 0)
);

-- Catalog of copies outside active objects.
CREATE TABLE encrypted_backup_dependency (
    backup_id              TEXT NOT NULL,
    data_asset_ref         TEXT NOT NULL,
    wrapping_kek_ref       TEXT NOT NULL,
    snapshot_created_at    TIMESTAMPTZ NOT NULL,
    retention_until        TIMESTAMPTZ,
    restore_test_status    TEXT NOT NULL,
    PRIMARY KEY (backup_id, data_asset_ref, wrapping_kek_ref)
);
```

This is an **illustrative schema**, not a production product structure. It omits many constraints/tenancy/RLS/indexes/partitions, omits EDK variants and multiple recipients, and tracks only **metadata known to the system**.

### 19.4. Querying active + historical objects depending on a KEK

```sql
SELECT wrapping_kek_ref,
       COUNT(*) AS encrypted_versions,
       COUNT(*) FILTER (WHERE is_current) AS current_versions,
       COUNT(DISTINCT tenant_id) AS tenants
FROM encrypted_asset_version
GROUP BY wrapping_kek_ref
ORDER BY encrypted_versions DESC;
```

**Never conclude 0 rows => 0 dependencies** if backups, object store versions, other services, KMS environments, or third-party recipients are not yet ingested.

### 19.5. Reconciling against the backup catalog

```sql
SELECT d.wrapping_kek_ref,
       COUNT(DISTINCT d.backup_id) AS backup_count,
       MAX(d.retention_until) AS latest_retention_until
FROM encrypted_backup_dependency AS d
GROUP BY d.wrapping_kek_ref
ORDER BY backup_count DESC;
```

A KEK may have zero active objects yet **still have backups holding EDKs under that key**. Before destroying a key, enforce clear backup and historical access policies.

### 19.6. Common inventory pitfalls

- Scanning only **current rows** while missing object versions.
- Recording aliases instead of canonical key IDs.
- Unaware a DEK was reused across multiple objects.
- Missing wrapped DEK copies in backups/DR.
- Unaware partners hold already-received plaintext DEKs.
- Failing to track key usage in CDNs/clients/offline exports.
- Missing owners/custodians and cryptoperiods.
- Not integrating KMS grants/audits.
- A failed scan leaving dashboards showing “100% covered.”
- Disabling a key while historical decrypt demand remains high.

**Publish denominators, scope, and unverified dependencies explicitly.**

## 20. Impact analysis by timeline and evidence

### 20.1. Attacker capabilities matrix

One assessment method separates **independent capabilities**:

| Capability | Question | Consequence |
| --- | --- | --- |
| **C — Ciphertext possession** | From which period does the attacker hold CT/EDK/backups? | Provides inputs for offline decryption attempts |
| **K — Key access** | Raw DEK/KEK/private key or Unwrap API? | Enables recovering keys within scope |
| **W — Write/modify ability** | Can they alter ciphertexts/metadata or roll back? | Threatens authenticity/integrity |
| **L — Live application access** | Can they read plaintext via API or memory? | No need to decrypt manually |
| **R — Recovery path** | Alternate wrappers/backup keys or cached DEKs? | Revoking one path does not eliminate all capabilities |

For example, `C=true` and `K=true` supports decrypting matching ciphertexts; `W=true` adds tampering risk. `L=true` can cause disclosure even when key material is never-exportable.

### 20.2. Three impact classifications

1. **Confirmed exposure:** strong evidence the attacker obtained plaintext or succeeded in unauthorized reads.
2. **Potential exposure:** keys/ciphertexts/capabilities align to allow reading, lacking direct proof.
3. **No supported evidence of exposure:** no plausible read path found within investigation scope; still document confidence and logging gaps.

Never label group 3 as **“proven unexposed”** if logs are incomplete or data copies were not inventoried.

### 20.3. Compromise window determines affected ciphertexts

If KEK-A operated from January to October and evidence shows the attacker held KEK-A from July, you must still evaluate **wrapped DEKs created prior to July** that the attacker could capture: an unwrapping KEK **does not apply only to ciphertexts created after the compromise timestamp**.

Therefore, historical impact cannot be computed as:

```text
count(ciphertexts_created_after_compromise_time)
```

but must consider **all ciphertexts/EDKs protected by that key within the attacker's collection reach**.

### 20.4. Do not infer backward from rotation date

If KEK-v1 rotated to v2 at T6, that reveals nothing about **when v1 was compromised**. Rotation is a **remediation action**, not necessarily the earliest risk boundary.

### 20.5. Key provenance and entropy

If an RNG bug produced predictable DEKs over a period:

- More than one DEK is affected.
- Old ciphertexts under DEKs generated in the same window carry correlated risk.
- Audit key generation logs, DRBGs, VM snapshots/reseeds, and provider documentation.
- Never use “we saw no duplicate DEKs” to claim entropy is safe.
- Fix the RNG source **before** generating replacement keys.

## 21. Backup/DR and preserving recoverability after revocation

### 21.1. When old keys are still required for restoration

A backup may hold ciphertexts and wrapped DEKs under `KEK-v1`. Restoring requires:

```text
old data ciphertext
old nonce/tag/AAD format
old wrapped DEK
old KEK/private unwrapping key material
correct KMS permissions / recipient identity
application support for old crypto format
```

If any piece is missing, the backup can be **unrecoverable** even while storage bytes are intact.

### 21.2. Fast revocation sometimes causes intentional outages

During severe compromise, disabling a key may immediately cut access to historical data. This can be an **approved containment action**, provided you:

- Document affected services/tenants.
- Trigger incident communications.
- Establish an isolated recovery-only path when valid.
- Enforce approvals and dual control per policy.
- Avoid insecure fallbacks or raw key export workarounds.
- Check legal holds/forensics.

### 21.3. Restoring differs from “putting old data straight back into active service”

Restoring old ciphertexts from backups can bring back data **still encrypted under a compromised key**. A safer recovery flow:

1. Restore into an isolated environment with least privilege.
2. Decrypt with the historical key via authorized recovery.
3. Verify business integrity/provenance and current tenant policy.
4. **Re-encrypt** using a fresh approved DEK/KEK.
5. Publish the target envelope via a versioned/CAS workflow.
6. Prevent new writes under the compromised old key.
7. Audit every step and purge temporary plaintexts/copies per policy.

Never restore an old snapshot straight to production and re-open old keys/new-use grants.

### 21.4. Multi-region DR

Identical alias names across two regions do not guarantee identical key material. Verify:

- KMS account/region/key material/version identities.
- Multi-region key replication semantics per provider.
- Wrapping encryption context and algorithms.
- DR workload/service identities.
- Old-key availability per retention.
- Cross-region data replicas and object versions.
- Ability to restore from both pre-rotation and post-rotation points in time.

### 21.5. A restore test must verify actual decryption

A useful test does not merely verify backups load; it decrypts a **representative sample** with the right key/metadata, validates the AEAD tag, and checks business integrity under an approved workflow.

If the test must touch a compromised old key, use an isolated environment, approval, and key-use auditing. Never leave long-lived plaintext copies behind just as “proof.”

### 21.6. Key escrow/recovery increases blast radius

An alternate recovery wrapper may be required for availability, yet introduces **another path to recover DEKs**. Owners must track recipient identities, access controls, quorum/dual control, backups, retention, and exfiltration risks of the recovery path.

## 22. Cryptographic erasure and its limits after key exposure

### 22.1. Destroying keys can make data unrecoverable

If a ciphertext is strongly encrypted and **every key/recovery path truly ceases to exist**, cryptographic erasure can render data undecryptable to parties lacking the key.

However, account for:

- Raw DEKs in application memory, dumps, or logs.
- EDKs under other KEKs/recipient keys.
- Backup keys and replicas.
- Plaintext exports/caches.
- Partner copies.
- Previously compromised keys and attacker-held copies.
- Old object versions/WALs/archives.
- Provider secure destruction assurances.
- Key deletion schedules/retention/legal holds.

### 22.2. If an attacker copied the key, absolute crypto-erasure cannot be claimed

Destroying **your managed copy** cannot reach a raw key copy that left the trust boundary. If the attacker holds both key and ciphertext, historical decryption remains possible.

Therefore distinguish:

- **Operational deletion completed:** key resources deleted under organizational controls.
- **Cryptographic erasure assurance:** evidence that no recovery paths remain within the threat model.
- **Data exposure remediation:** assessing and addressing already/potentially exposed data, not merely running a delete command.

### 22.3. Destroying a KEK has a large blast radius

One KEK can wrap many DEKs. Destroying a KEK prematurely when old EDKs are still needed breaks restoration of many assets.

Before destroying:

1. Scan active/historical EDK references.
2. Scan backups, snapshots, archives, DR.
3. Check recipients/alternate wrappers.
4. Review data retention and legal holds.
5. Run restore tests.
6. Confirm key owner/custodian approvals.
7. Record destruction event/evidence.
8. Include a stop/reversal window if provider supports and policy allows.

### 22.4. Never treat “delete key after 7 days” as a universal best practice

Deletion timelines depend on purpose, data retention, compromise urgency, and provider semantics. Systems holding contractual records needing multi-year restores require **historical read** far longer than a TLS session.

## 23. Multi-tenant, external recipients, and BYOK

### 23.1. Blast radius by key hierarchy design

| Design | When a key leaks | Assets to inspect |
| --- | --- | --- |
| Per-object DEK + tenant KEK | Smaller DEK leak scope; wider tenant KEK leak | Object versions, tenant EDKs, backups |
| One shared KEK across tenants | KEK leak can impact multiple tenants | All EDKs wrapped under KEK and cross-tenant grants |
| Per-tenant KEK | Easier to scope by tenant | Tenant-specific backups, partner/wrap copies |
| Shared DEK across tenants | Raw DEK leak can be very wide | All data versions under the DEK |
| Partner public-key wrapper | Recipient private key leak affects their wrapped DEKs | Partner distributions, historical envelopes |
| BYOK/CMEK external key | Customer controls key/availability | Shared responsibility, revoke/DR/retention |

### 23.2. Per-tenant KEKs do not automatically give full tenant isolation

Even with per-tenant KEKs, an application service role holding **Decrypt permissions on all KEKs** can be compromised to unwrap DEKs system-wide.

Combine key IAM + application object authorization, least privilege, service identities, tenant mappings, and auditing.

### 23.3. Customer revokes a BYOK key

When a customer disables/revokes an external key:

- The service provider may lose unwrap access, causing data unavailability.
- Never use a privileged bypass violating the contract.
- Cached plaintext DEKs may keep decrypting, affecting revocation semantics.
- Honor retention/legal holds and contractual backup handling.
- You may need to inform the customer that revocation does not erase previously distributed plaintext/ciphertext copies.
- Owner/contact and response SLAs belong in the key inventory.

### 23.4. Multiple recipients

An object may be encrypted once with its **DEK wrapped for multiple recipients**. If one recipient already unwrapped the DEK, deleting their wrapper does not revoke plaintext DEKs they copied.

To genuinely cut future access, generate a new DEK, re-encrypt the object, and create wrappers only for still-authorized recipients. Even then, **historical snapshots held by the removed recipient** can still be opened using the old key if they saved it.

### 23.5. Tenant ownership transfer

Transferring an object from tenant A to B may require re-encrypting under a new DEK/KEK and AAD bound to the new tenant. However, if A already read the plaintext, rekeying does not make A forget it. Enforce business ownership policies, retention, partner agreements, and cross-tenant audits.

## 24. Differences among revoked access, revoked certificates, and revoked key material

### 24.1. “Revoke” is an overloaded word

Within one system, “revoke” may refer to:

- Revoking an end-user session/token.
- Revoking an IAM/KMS grant.
- Revoking a certificate via CRL/OCSP.
- Disabling/retiring a cryptographic key.
- Revoking partner recipient access.
- Revoking key-export capability.
- Marking an old DEK compromised.
- Deleting data or performing cryptographic erasure.

Each has **different enforcement paths and consequences**. Never use a single `key_revoked=true` event to infer all historical data is safe.

### 24.2. An API flow has multiple permission layers

```mermaid
sequenceDiagram
    autonumber
    participant U as End user
    participant A as Application
    participant D as Encrypted storage
    participant K as KMS
    U->>A: Request read object
    A->>A: Verify user auth + object/tenant authorization
    A->>D: Load ciphertext + EDK + metadata
    D-->>A: Envelope
    A->>K: Unwrap DEK with approved grant/context
    K-->>A: DEK (or key handle)
    A->>A: AEAD verify/decrypt and apply policy
    A-->>U: Authorized plaintext
```

If a user session is revoked, the app must reject before calling KMS. If the KMS grant is revoked, KMS rejects unwrapping. If raw DEKs are cached, KMS is bypassed; the app must enforce **authorization on every read**, never treating a cached key as permission.

### 24.3. App authorization cannot replace key rotation after disclosure

Blocking unauthorized users at the API is necessary, yet if an attacker holds the raw DEK and old ciphertexts, they can decrypt offline. Then you need **incident impact assessment, key replacement, re-encryption, and recovery policies**—not just HTTP 403.

### 24.4. Certificate revocation and historical trust

Certificate revocation governs how clients evaluate **trustworthiness** of a certificate. It does not alter an unrelated AES ciphertext. For historical signatures, check revocation timing, trusted timestamps, and policy; for a private decryption key leak, assess archived encrypted key blobs.

Never issue the same “all old data invalid” statement for every kind of revocation.

## 25. Monitoring, auditing, and investigative evidence

### 25.1. Purposeful logging

Capture:

```text
eventTime
incidentId / correlationId
workloadPrincipal / requester
keyResource / keyMaterialVersion
operation: GenerateDataKey, Unwrap, Decrypt, Rewrap, Disable
decision / outcome / policyVersion
tenant/dataScopeRef per data classification
KMS account/region
data object count or batch scope
reviewedAt / ownerApprovalRef
```

**Never log raw DEKs/KEKs, private keys, plaintexts, KMS GenerateDataKey plaintext responses, HSM PINs, or full encrypted envelopes** merely for auditing.

### 25.2. Important metrics

| Metric | What it reveals |
| --- | --- |
| `old_key_unwrap_total` | Old keys still used to unwrap EDKs |
| `decrypt_after_revocation_attempt_total` | Actors continuing calls past cutoff |
| `unknown_key_reference_total` | Data not mapping to registry |
| `key_access_denied_total` | IAM/key-state denials |
| `unexpected_grant_change_total` | Grant/policy drift |
| `historical_ciphertext_count` | Active/historical scope still under old keys |
| `backup_dependency_count` | Dependence on old KEKs in backups |
| `migration_verified_total` | New ciphertexts verified |
| `stale_writer_after_cutover_total` | New writes still using old keys |
| `aead_tag_failure_total` | Corruption/tampering/key/AAD mismatch |
| `replay_or_rollback_detected_total` | Historical data replayed against policy |
| `plaintext_key_logging_findings` | Secret leaks via telemetry |

Names are examples only. Avoid **high-cardinality labels** per object or emitting raw IVs/DEKs into metric series.

### 25.3. KMS logs miss local operations

If an app uses a cached DEK to decrypt 1,000 objects, KMS may record only **one Unwrap**. Correlate app logs, cache behavior, storage read patterns, IAM history, and network/endpoint evidence wherever possible.

Never rely on **a single log source** to conclude zero exposure.

### 25.4. Audit logs may have been tampered with

If an attacker held rights to delete/edit logs, absence of evidence is untrustworthy. You may need:

- Centralized/append-only logging under separate IAM.
- Immutable storage per retention.
- Signed event chains/attestations where required.
- Correlation across KMS, app, DB, cloud control plane, and network.
- Evidence chain-of-custody.
- Explicitly documented unknowns and sampling/coverage limits.

### 25.5. Final conclusions must state scope and confidence

A report might state:

```text
Confirmed:
  compromised workload credential, 07:15–08:30 UTC
  124 KMS Unwrap calls from unexpected principal
  18 tenants with EDKs available via that role

Potential:
  archived ciphertext copies may have been exported
  unknown cached DEK lifetime in 2 legacy processes

Remediated:
  credentials revoked; key grants tightened
  new DEKs/KEK wrappers for affected active data
  archive/backup dependencies remain under monitored retention

Not established:
  attacker-held plaintext or all historical copies
```

Numbers, tenant IDs, and timestamps above are **hypothetical examples**, not a real incident. They illustrate separating **confirmed facts, potential impact, mitigations, and unknowns**.

## 26. Case study: revoking a KEK after a key-exposure incident at an invoicing platform

### 26.1. Hypothetical context

A multi-tenant SaaS invoicing platform:

- **BillingAPI:** creates invoices and encrypts sensitive data.
- **InvoiceArchive:** retains ciphertext versions for years.
- **KeyManagementService:** uses KMS/HSM to manage per-tenant KEKs.
- **PostgreSQL:** stores metadata, wrapped DEKs, business revisions.
- **Backup/DR:** periodic snapshots to another region.
- **SecurityOps:** monitors KMS IAM, access logs, and key lifecycles.

Each invoice uses a **unique AES-256 DEK**, wrapped under the tenant's `KEK-v1`. Blobs store:

```text
tenantId
invoiceId
cryptoFormat
nonce + GCM tag
data ciphertext
wrapped DEK
canonical KEK reference / version
business revision
```

A service role requires `Unwrap/Decrypt` to read invoices. That role was accidentally over-granted to a batch support tool.

### 26.2. Incident timeline

| Hypothetical time | Event | Security significance |
| --- | --- | --- |
| **T0** | Tenant A uses KEK-v1, creates 120,000 encrypted invoices | EDKs and ciphertexts exist under old key family |
| **T1** | Backup 1 copies ciphertexts + EDKs | Historical data stored |
| **T2** | Support service role credential leaks | Can call KMS Unwrap with role permissions |
| **T3** | Audits show out-of-pattern Unwrap calls | Evidence of KMS abuse |
| **T4** | SOC revokes role, disables risky grants | Blocks future KMS API usage within controlled scope |
| **T5** | Inventory shows some DEKs may have been returned in plaintext | Must assess data exposure |
| **T6** | Affected active invoices migrate to fresh DEKs | Produces fresh ciphertexts for future |
| **T7** | Backups/v1 archives retained per retention | Old-key dependency and exposure still require handling |

All figures and events are purely **hypothetical for learning**.

### 26.3. Initial mistake

The application team claimed:

> “We revoked the role and pointed the KEK alias to v2, so all v1 invoices are safe.”

This conclusion fails on multiple counts:

1. Revoking the role does not erase **DEKs already returned in the past**.
2. Switching the KEK alias does not automatically rewrap old EDKs.
3. **Even after rewrapping** a DEK, plaintext DEKs the attacker already learned still open old ciphertexts.
4. Backups/archive versions hold old ciphertexts.
5. Unknown whether the attacker copied ciphertexts/EDKs from storage.
6. An API role may have invoked `Unwrap` many times prior to revocation.
7. Read business data or application caches may exist outside KMS logs.

### 26.4. Blast-radius analysis

```mermaid
flowchart TD
    A["Compromised workload role"] --> B["KMS Unwrap grants for tenant A"]
    B --> C["Wrapped DEKs accessible to role"]
    C --> D["Possible plaintext DEKs returned"]
    D --> E["Active invoices CT"]
    D --> F["Backup and archive CT"]
    E --> G["Potential historical plaintext exposure"]
    F --> G
    A --> H["App cache / runtime / exported logs"]
    H --> G
```

Security must not assume every DEK was taken, yet must determine:

- Suspicious KMS Unwrap calls and timestamps.
- Which EDKs that role could actually access.
- Which ciphertexts/backups the attacker had read access to or copied.
- Role of cached DEKs and plaintext app responses.
- Whether cross-tenant grants existed.
- Reliability of logs, network evidence, and storage access history.

### 26.5. Remediation plan

**Step 1 — containment.**

- Revoke credentials/grants and isolate the support tool.
- Scope `Decrypt/Unwrap` by workload, tenant, and purpose.
- Stop new encryptions under affected keys if policy requires.
- Preserve evidence and prevent exporting raw DEKs to logs/traces.

**Step 2 — create target keys.**

- Approved KMS/DEK generation.
- KEK-v2 and fresh per-invoice DEKs per scope.
- Clear key material/format/AAD versions.
- Time-bound IAM for migration workers.

**Step 3 — migrate controlled data.**

- Authorize old decryption per approved plan.
- Verify old ciphertexts/tags and business revisions.
- Encrypt under fresh DEKs + proper nonces.
- Atomically publish ciphertext + new EDK + metadata via CAS.
- Readback, audit, quarantine errors.

**Step 4 — history and backups.**

- Trace object versions, old backups, DR.
- Decide between migrating, keeping historical decrypt-only, or awaiting retention per risk/legal policy.
- Test restores with historical keys.
- Do not destroy KEK-v1 solely because the active DB is 100% on target.
- Never claim attacker-held copies were “erased.”

**Step 5 — closure and lessons learned.**

- Shrink IAM blast radius.
- Fix cache/secret logging controls.
- Monitor unexpected Unwrap calls and alerts.
- Update owners, cryptoperiods, runbooks, and key inventory.
- Complete impact assessment and notifications if obligated.

### 26.6. When keys are also found in APM logs

The team discovers a worker had debug enabled and emitted **plaintext DEKs** into trace exports. This widens the investigation scope:

- Who holds log-viewer permissions?
- Were logs forwarded to external monitoring vendors?
- Are there backups/exports of traces?
- Which DEKs appeared in logs and to which objects/versions do they belong?
- How long are logs retained?
- Is there evidence anyone read/exported traces?
- Must APM credentials be revoked/rotated?

Switching the KEK does not remove raw DEKs from trace history. **Address the leak source itself and evaluate affected ciphertexts.**

### 26.7. What can be claimed vs what cannot be claimed

**Can claim when backed by evidence:**

- Compromised credentials/grants were revoked within controlled scope.
- New writes switched to the approved key profile.
- Active objects within inventory scope were re-encrypted/verified.
- Old key dependencies are retained or handled per retention.
- Historical decrypt/read paths are restricted per policy.

**Cannot be inferred from those steps alone:**

- That no old ciphertexts were taken by the attacker.
- That the attacker knows zero plaintext DEKs.
- That all backups/recipients were wiped or rekeyed.
- That previously exposed plaintexts were “revoked.”
- That prior data has trusted provenance merely because the current AEAD tag passes.

### 26.8. Lesson

**Compromise is not only about provisioning a fresh key.** It is an investigation into the **historical paths of keys and ciphertexts**, coupled with redesigning IAM, KMS/HSM boundaries, application authorization, logging, backups, and key lifecycles.

## 27. Common mistakes

| Mistake | Why it is wrong | Proper approach |
| --- | --- | --- |
| “Disabling the key erased old ciphertext risk” | Attacker may hold raw keys | Assess historical key/ciphertext possession |
| “Changing KEK alias updated all EDKs” | Aliases do not migrate ciphertexts/EDKs | Inventory and rewrap per plan if needed |
| “Rewrap fixes a raw DEK leak” | DEK stays unchanged | Evaluate fresh DEK and re-encrypt |
| “Re-encryption erases past disclosure” | Attacker still holds copied CT/keys/plaintext | Separate incident exposure assessment |
| “No KMS Decrypt log means safe” | Cached keys, gaps, and offline decrypts | Correlate app/storage/KMS evidence |
| “One leaked KEK affects only the latest object” | KEK can wrap huge numbers of DEKs | Dependency graph across key versions |
| “Per-object DEK means strictly one object” | Implementation may reuse keys | Inspect actual key scope/chunks/versions |
| “Certificate revocation voids all old signatures” | Trust depends on signing time/revocation/timestamps | Historical PKI validation |
| “Signing key leak means all AES ciphertexts can be decrypted” | Different key usages | Map key purpose to data flow |
| “TLS signing key leak = all past TLS traffic exposed” | Forward secrecy may protect past sessions | Inspect handshakes/sessions/PSKs and evidence |
| “Valid AES-GCM tag = always trusted app source” | Attacker with key can forge | Trusted audits/provenance and write controls |
| “AAD proves caller has access rights” | AAD does not grant business access | Independent object/tenant authorization |
| “Deleting one wrapper revokes the recipient” | Recipient may hold plaintext DEK | Fresh DEK/re-encrypt and partner controls |
| “Active table has 0 v1 rows => destroy KEK-v1” | Backups/archives/old versions remain | Full inventory and restore tests |
| “No raw key in current app => clean” | Logs/dumps/backups/attacker copies | Secret exposure audit |
| “Compromised KMS role equals raw KEK leak” | Capabilities/timelines/scopes differ | Investigate API calls and key export paths |
| “Lost key can be re-encrypted even if undecryptable” | No plaintext recovery possible | Approved recovery path if one exists |
| “Every compromised key requires re-encrypting the whole DB” | Signing-only/HMAC keys have different impacts | Remediate according to key purpose |
| “Non-exportable KMS key stops all abuse” | Unwrap API can still return DEKs | Least privilege and authorization |
| “Keeping keys forever for backups is safe” | Enlarges exposure/attack surface | Retention, decrypt-only, tested retirement |
| “Destroying keys immediately is always best” | Can break restores/legal holds | Owner approval and dependency gates |
| “Using a new password-derived key is enough” | Weak passwords/entropy remain brute-forceable | CSPRNG/KMS or KDF per profile |
| “Re-encrypting tampered ciphertext makes it trusted” | Target tag may be wrapping forged data | Verify source provenance |
| “Relying only on T_detected is enough” | Compromise may have started much earlier | Impact window and unknowns |
| “Backup encryption at rest covers everything” | App-level EDKs/key grants still carry risk | Analyze all security layers |
| “Omit unknowns from reports” | Creates overconfident conclusions | Disclose scope/evidence gaps |
| “Revoking IAM grants revokes a partner's raw keys” | Parties outside trust boundary are uncontrolled | Contracts, recipient lifecycle, rekeying |
| “Customer BYOK revocation can be bypassed to keep service up” | Violates permissions/contracts | Approved recovery and shared responsibility |

## 28. Checklist for assessing impact on existing ciphertexts

| Item | Question to answer | Expected evidence |
| --- | --- | --- |
| **Key type** | DEK, KEK, private decrypt, signing, or HMAC? | Key inventory and key usage |
| **Actual key material** | Which key ID/version/alias was truly used? | Canonical provider references |
| **Incident state** | Revoke, disable, lost key, or confirmed compromise? | Timeline and incident record |
| **First suspected exposure** | When could exposure have begun? | Logs, provider audits, environment history |
| **Ciphertext possession** | Who holds active/backed-up ciphertexts/EDKs? | Storage/access reviews |
| **Raw key possession** | Raw DEKs/KEKs, cached keys, HSM exports? | Evidence and key custody reviews |
| **KMS API use** | Were Unwrap/Decrypt grants abused? | Cloud/provider logs |
| **Key hierarchy** | Which DEKs does this KEK protect? | Key dependency graph |
| **Data inventory** | Which objects/versions/tenants are affected? | Independent data catalog |
| **Backup/DR** | Do old ciphertexts remain in snapshots/replicas? | Backup catalog + restore tests |
| **Partner recipients** | Were alternate wrappers or raw keys sent? | Distribution records/agreements |
| **Forward secrecy** | Does the session protocol guarantee it? | Actual handshake/key-schedule evidence |
| **Crypto integrity** | Does attacker hold key + storage write access? | AEAD/provenance and DB audits |
| **Anti-rollback** | Can old envelopes be replayed? | Trusted revisions/freshness controls |
| **Authorization** | Are end-user and service permissions separated? | IAM/object-level policies |
| **Cache** | How long did raw DEKs stay in RAM/logs/dumps? | Cache/telemetry inventory |
| **Containment** | Were grant revocations/new-use halts enforced? | Audits and cutover evidence |
| **Rewrap necessity** | What does a new KEK solve? | EDK source/target report |
| **Re-encrypt necessity** | Could raw DEKs have leaked? | Risk decision and migration plan |
| **New key generation** | Do new DEKs have adequate entropy and key scope? | KMS/CSPRNG/protection evidence |
| **Data provenance** | Is source plaintext trustworthy prior to migration? | Integrity/ledger/audit evidence |
| **Historical decrypt** | Until when is the old key needed for restores? | Retention/decrypt-only policy |
| **Cryptographic erasure** | Do key copies/recovery paths remain? | Dependency and destruction review |
| **Legal obligations** | Must parties be notified or evidence preserved? | Counsel/compliance assessment |
| **Unknowns** | Are there blind spots in logs, regions, recipients? | Reported limitations |
| **Final sign-off** | Did owner, SOC, and custodian approve? | Incident closure/retirement record |

## 29. Negative tests and exercises

Exercises must use **synthetic data/test keys in isolated environments**. Never deliberately exfiltrate production keys or trigger real compromises to “test theory.”

| Test | Simulated scenario | Expected outcome |
| --- | --- | --- |
| **KMS grant revoked** | Old principal calls Unwrap | Denied per IAM/state semantics |
| **Cached raw DEK** | App cached key pre-revoke | Identifies cache cutoff need; never claims revoke stops offline use |
| **DEK replaced** | New ciphertext under DEK-v2 | v2 decrypts properly; old CT still opens with DEK-v1 while key exists |
| **KEK rewrapped** | EDK v1 → EDK v2, DEK unchanged | Data CT unchanged; never conclude DEK compromise resolved |
| **Old EDK + compromised KEK** | Encrypted key blob and old KEK held | Identifies blast radius via EDK dependencies |
| **Unknown key reference** | DB row points to unknown key | Rejects; does not try arbitrary keys |
| **Cross-tenant key substitution** | KEK/DEK metadata altered | Trusted authorization rejects |
| **Bad AEAD tag** | Ciphertext/tag bit flipped | Returns no plaintext, quarantined |
| **Wrong AAD** | Tenant/object/format altered | AEAD verification fails |
| **Valid rollback** | Old ciphertext with valid tag replayed | Trusted freshness check catches when required |
| **Compromised key + write** | Valid ciphertext/tag forged under leaked key | Provenance policy does not rely on tag alone |
| **Signing-key revocation** | Signatures before/after suspected leak time | Validation applies timestamp/revocation policy |
| **TLS ephemeral session** | Long-term signing key leaks post-session | Does not infer past traffic decryptable; checks protocol |
| **RSA recipient private leak** | Archived OAEP encrypted DEK | Recognizes static key transport risk |
| **Backup dependency** | Active DB cleared of v1 while backup keeps it | Retirement gate blocks destroying v1 prematurely |
| **DR restore** | Restore old EDK/ciphertext | Authorized historical decrypt or controlled recovery |
| **Snapshot after compromise** | CT_old remains in independent copy | Re-encrypting active data does not alter snapshot |
| **Partner already unwrapped** | Wrapper deleted after partner fetched DEK | Recognizes residual recipient access |
| **KMS log gap** | Local decrypt via cached DEK | App/endpoint audit detects log insufficiency |
| **Migration stale writer** | Service keeps encrypting under retired DEK | New-use policy enforcement/fencing blocks |
| **New key wrong scope** | Per-tenant DEK used cross-tenant | Rejected; checks key inventory |
| **Expired cryptoperiod** | New encrypt uses decrypt-only key | Denied |
| **HSM disabled** | Unwrap needs old key | Fails closed or uses authorized DR, no weak fallback |
| **Secret logging** | Debug prints KMS response | Zero raw keys/credentials in logs |
| **Key deletion with legal hold** | Old key has backups/holds | Destruction blocked |
| **Idempotent key migration** | Job runs twice | Does not corrupt envelopes/concurrency |
| **Concurrent data update** | User writes while migrator re-encrypts | CAS prevents lost updates |
| **Unknown historical ciphertext** | Inventory misses object versions | Coverage report explicitly flags gaps |
| **Attacker holds raw DEK** | Verify revocation semantics with test key | Local decrypt of old CT remains possible |
| **CA/PKI trust review** | Certificate revoked while signed archive has timestamp | Policy-based historical verification, no automatic conclusion |
| **KMS throttling during containment** | Migration/recovery overloaded | Rate limits, backoff, never exports KEK violating policy |

### 29.1. A successful decrypt test does not determine compromise history

Being able to read an old ciphertext with an old key **does not prove an attacker read it**. It only shows **cryptographic decryption capability**. Historical investigation requires logs, access paths, data inventory, key custody, exfiltration indicators, and corroborating evidence.

### 29.2. Exercises must verify two paths

- **Security response:** revoke access, halt new-use, rotate/re-encrypt per scope, zero secret leaks.
- **Recovery response:** backups/old versions remain restorable per policy or an approved decision accepts lost recoverability.

Never test only “key disabled” while ignoring availability and retention.

### 29.3. Testing signed history differs from testing encrypted history

Signature verification needs trust chains, historical timestamps, and revocation evidence; AEAD decryption needs DEK/nonce/AAD/tag. Never apply the same pass/fail criteria to both artifact types.

## 30. Self-check exercises

**Q1.** An AES-GCM DEK leaks today. Do ciphertexts created last year change automatically?

**Hint:** No. If an attacker holds the DEK and old ciphertexts, they can decrypt offline.

**Q2.** Does revoking IAM `Decrypt` remove raw DEKs already exported from KMS?

**Hint:** No; assess cached and attacker-held keys.

**Q3.** Why is switching alias KEK-v1 to KEK-v2 insufficient to resolve a compromise?

**Hint:** Old EDKs/ciphertexts still exist, and previously unwrapped DEKs may be exposed.

**Q4.** Does rewrapping the same DEK under a new KEK change the data ciphertext?

**Hint:** Normally no; DEK and ciphertext stay unchanged.

**Q5.** If a raw DEK leaked, does rewrapping prevent an attacker from opening old ciphertexts?

**Hint:** No. The attacker still holds the old DEK.

**Q6.** Does re-encrypting managed data revoke old ciphertexts an attacker already copied?

**Hint:** No. It protects new/controlled versions.

**Q7.** Which data does a KEK leak affect?

**Hint:** DEKs wrapped under that KEK and corresponding ciphertexts the attacker can reach; requires a key hierarchy/inventory.

**Q8.** If a per-object DEK leaks, is it guaranteed to affect only one object version?

**Hint:** No, if the DEK was reused across versions, chunks, or copies.

**Q9.** Does an HSM keeping a KEK non-exportable prevent abuse by a workload with a broad `Unwrap` grant?

**Hint:** No; the API can return plaintext DEKs.

**Q10.** KMS logs show zero anomalies. Can we guarantee zero unauthorized decryption?

**Hint:** No; local caches, endpoint access, and log gaps exist.

**Q11.** Does a valid AES-GCM tag prove data was written by the legitimate app after a DEK leak?

**Hint:** No; anyone holding the DEK can forge valid ciphertexts/tags.

**Q12.** Does AEAD automatically prevent an attacker from replaying an old valid ciphertext?

**Hint:** No. Requires freshness/revisions from trusted state when needed.

**Q13.** Can AAD containing a tenant ID replace object authorization?

**Hint:** No. AAD is cryptographic binding, not access authorization.

**Q14.** Can a leaked signing private key decrypt AES-GCM ciphertexts protected by an independent DEK?

**Hint:** No; key usages differ. Yet signatures/provenance may be compromised.

**Q15.** Does a certificate revoked today automatically invalidate all signatures from last year?

**Hint:** No universal conclusion; inspect trusted timestamps, compromise/revocation dates, and PKI policy.

**Q16.** In TLS using ephemeral key agreement and proper forward secrecy, does leaking the long-term server signing key afterward necessarily expose past traffic?

**Hint:** Not automatically; check handshakes, PSKs/session secrets, endpoints, and logs.

**Q17.** Does static RSA-OAEP key transport for DEKs inherently give forward secrecy if the private decryption key leaks later?

**Hint:** No; archived encrypted DEKs can be decrypted with the leaked private key.

**Q18.** Backups retain v1 ciphertexts, yet the old KEK was destroyed. What can happen?

**Hint:** Backups may be unrestorable if no authorized key recovery path remains.

**Q19.** Does deleting old EDK rows guarantee cryptographic erasure?

**Hint:** No; other EDK/key copies or plaintext exports may remain.

**Q20.** Why can an attacker holding CT from T1 and the key from T3 still read data after T6 re-encryption?

**Hint:** The attacker holds the old CT and old key, independent of current production.

**Q21.** What does a key inventory need beyond KMS key IDs?

**Hint:** DEK/KEK/EDK dependencies, data assets, tenants, versions, backups, recipients, IAM, and cryptoperiods.

**Q22.** If a KMS role is compromised, should it be treated identically to a raw KEK leak?

**Hint:** Not completely; scope and evidence depend on API grants, calls, and returned key material.

**Q23.** Why is `detectedAt` insufficient to define the impact window?

**Hint:** Compromise may have started earlier; inspect logs and last-known-safe points.

**Q24.** A partner unwrapped a DEK. Does deleting their wrapper make them forget the DEK?

**Hint:** No. May require a fresh DEK/re-encryption and contractual measures.

**Q25.** Can a locked-out user still decrypt an offline file they downloaded earlier alongside the raw key?

**Hint:** Potentially yes. Account revocation does not control external copies.

**Q26.** When a customer revokes a BYOK key, may the provider bypass it to maintain service?

**Hint:** Not unilaterally; follow shared responsibility and authorized recovery/contracts.

**Q27.** Should KEK v1 be destroyed immediately once the active DB is 100% on v2?

**Hint:** Not necessarily; backups, archives, restores, and recipients may still depend on it.

**Q28.** Is re-encrypting a source ciphertext that an attacker could have forged and then declaring the source verified valid?

**Hint:** No. Requires independent provenance/business integrity.

**Q29.** If a DEK leaked via logs, is deleting logs and rotating the key enough to close the incident?

**Hint:** No; assess copied logs, ciphertext scope, historical exposure, and notifications.

**Q30.** What must an incident closure report separate?

**Hint:** Confirmed exposure, potential exposure, mitigations, key/data dependencies, retention, remaining unknowns, and owner sign-off.

## 31. Key takeaways and references

### 31.1. Ten principles to remember

1. **Revocation/disable does not alter old ciphertexts.** It governs subsequent operations within your enforcement boundary.
2. **If an attacker holds a raw DEK and old ciphertexts, they can decrypt offline**, regardless of revoked KMS grants.
3. **KEK leaks can impact many DEKs/objects** via EDKs, including historical backups; investigate the dependency graph.
4. **Rewrap does not change the DEK; re-encrypt creates new ciphertext under a new key/profile.** Never use these terms interchangeably.
5. **Re-encryption does not undo historical disclosure.** Plaintext/ciphertext copies held by attackers sit beyond cryptographic recall.
6. **Both confidentiality and integrity can suffer when an AEAD key leaks.** A valid tag does not prove trusted provenance if an attacker holds the key and write access.
7. **Signing-key/certificate revocation and encryption-key compromise have distinct impacts**; historical signature validity requires timestamps, compromise windows, and PKI policy.
8. **Forward secrecy is a key-establishment protocol property**, not an automatic effect of KMS rotation or long-term public keys.
9. **Backups, object versions, recipients, cached keys, logs, and DR** must sit inside evaluation scope; 100% new active DB does not make old-key retirement safe.
10. **Incident conclusions must rest on evidence, scope, and uncertainty**: never claim all data was read or none was read without sufficient basis.

### 31.2. References

- **NIST SP 800-57 Part 1 — Recommendation for Key Management: General:** key states, compromise, cryptoperiods, key recovery, backups, and destruction.
- **NIST SP 800-57 Part 2 — Best Practices for Key Management Organizations:** governance, key owners/custodians, incidents, and policies.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** CKMS security boundaries, key hierarchies, and auditing.
- **NIST SP 800-133 — Recommendation for Cryptographic Key Generation:** key generation sources and material assurance.
- **NIST SP 800-38D — Galois/Counter Mode (GCM):** authenticated encryption, IVs/nonces, tags, and usage requirements.
- **FIPS 197 — Advanced Encryption Standard (AES):** key lengths and AES primitives.
- **NIST SP 800-90A/800-90B:** DRBGs and entropy sources, especially when multiple keys share RNG risk.
- **RFC 5116 — An Interface and Algorithms for Authenticated Encryption:** AEAD/nonces and authenticated ciphertexts.
- **RFC 3394 and RFC 5649 — AES Key Wrap/Key Wrap with Padding:** key-material wrapping mechanics distinct from data encryption.
- **RFC 8017 — PKCS #1 (RSA Cryptography Specifications):** RSAES-OAEP key transport and limitations.
- **RFC 9180 — Hybrid Public Key Encryption (HPKE):** public-key encryption modes and context/security assumptions.
- **RFC 8446 — TLS 1.3:** handshakes, key schedules, traffic secrets, session resumption, and forward secrecy considerations.
- **RFC 5280 — Internet X.509 PKI Certificate and CRL Profile:** certificate/revocation semantics and validation.
- **RFC 6960 — Online Certificate Status Protocol (OCSP):** certificate status evidence.
- **RFC 3161 — Internet X.509 PKI Time-Stamp Protocol:** trusted timestamps for historical evidence.
- **OWASP Key Management Cheat Sheet:** key compromise, rotation, revocation, key custody, logging, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** DEKs/KEKs, AEAD, data scope, and cryptographic storage.
- **Java Platform SE JCA/JCE Documentation:** `Cipher`, `GCMParameterSpec`, `SecureRandom`, `KeyGenerator`, and provider behavior.
- **Actual KMS/HSM/PKI/DB/object storage provider documentation:** key grants, pending deletion, rewrap/re-encrypt semantics, backup/restore, IAM propagation, cryptographic erasure, and audit coverage.

**Implementation note:** The Java and SQL examples, numbers, timelines, diagrams, and key names in this lesson are educational only. Conclusions regarding compromise, revocation, data exposure, cryptographic erasure, or historical signature validity must rely on your **threat model, concrete evidence, provider policies, data classification, key usage, retention, and legal/contractual obligations**. This completes STEP 4 content; technical QA and integration testing belong to the next phase.
