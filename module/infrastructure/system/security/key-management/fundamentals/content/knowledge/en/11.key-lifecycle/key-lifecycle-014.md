# Destroy key — Secure cryptographic key destruction in the key lifecycle

## 1. What is Destroy key?

**Destroy key** is the activity of terminating the usability of **cryptographic key material** within a defined management boundary. For secret keys, the goal is preventing principals from recovering or using that key material via copies inside the handled scope. Outcomes must be verified and recorded per policy, not merely flipping a status label in an admin UI.

For example, a Java application encrypts records with AES-GCM. Each dataset has a **DEK (Data Encryption Key)**, wrapped by a KMS-protected **KEK (Key Encryption Key)**. When retention expires and data deletion is authorized, the organization may **destroy the DEK** as part of **cryptographic erasure (crypto-shredding)**. If no plaintext DEK copies, unwrappable wrapped DEKs, or other recovery sources remain, dependent ciphertexts can no longer be decrypted with that key.

However, deleting a key record from a database **does not guarantee** all copies were destroyed: keys may persist in backups, snapshots, caches, application memory, HSM standby partitions, or other key management systems. Moreover, if ciphertexts must remain readable for business/legal obligations, premature key destruction can cause **irreversible data loss**.

In the **Key lifecycle** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, destroy key is the controlled phase following **generation, provisioning, storage, usage, rotation, and revocation**. It ties together symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Core principle:** Destroy a key only after confirming **destruction purpose, affected datasets/dependencies, all recoverable copies, approval authority, and result verification capability**. Key destruction can be irreversible.

## 2. Why is key destruction important?

Even a secret key no longer used for new encryption can still expose old data if an attacker holds both the key and matching ciphertexts. Once a key's operational duty ends, keeping it indefinitely widens the exposure window and attack surface.

Proper key destruction helps:

1. **Shrink exposure duration:** stop retaining a secret the system no longer needs.
2. **Reduce blast radius:** future IAM/backup incidents can no longer open data protected by truly destroyed keys.
3. **Support crypto-erasure:** disable ciphertext readability when conditions and threat models allow.
4. **Meet lifecycle policies:** align data retention, key expiration, contract termination, tenant offboarding, and archival rules.
5. **Cut operational overhead:** limit unused keys, versions, permissions, and copies needing protection.

Yet this goal must balance against **availability and recoverability**. Destroying a key before migrating data is a severe data-loss incident, not a security win.

## 3. Distinguishing destroy, delete, disable, revoke, and rotate

These actions can coexist in key management tools yet differ in meaning.

| Term | Primary meaning | Are keys or data still usable? |
| --- | --- | --- |
| **Rotate key** | Create/introduce a new key version, phasing out the old key | Old key may still be needed to decrypt or verify history |
| **Deactivate/retire** | Stop using the key for new operations per policy | May still permit some legacy operations |
| **Disable/suspend** | Temporarily or long-term block API calls against the key | Key material may persist and can be re-enabled |
| **Revoke** | Withdraw rights or trust, e.g., certificates, tokens, grants | Does not erase all copies of key material |
| **Delete key metadata/alias** | Remove pointer objects, labels, or management records | Does not prove key material was destroyed |
| **Destroy key material** | Process key material so it cannot be used/recovered inside the managed scope | May be irreversible; external copies still require assessment |
| **Cryptographic erasure** | Render encrypted data undecryptable through proper key destruction | Achieved only if no key recovery paths or alternate plaintexts remain |

**Example:** changing a KEK alias from version v1 to v2 neither destroys DEKs wrapped under v1 nor re-encrypts data ciphertexts. Likewise, setting a key to **Disabled** does not mean the key was zeroized or all copies vanished.

### 3.1. Key destruction occurs after dependencies end

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Create and verify
    PRE_ACTIVE --> ACTIVE: Activate
    ACTIVE --> DEACTIVATED: Rotate / stop new use
    ACTIVE --> COMPROMISED: Compromise detected
    DEACTIVATED --> PENDING_DESTRUCTION: Purpose ended, approved
    COMPROMISED --> PENDING_DESTRUCTION: Isolated, dependencies handled
    PENDING_DESTRUCTION --> DEACTIVATED: Defer/cancel per permissions and policy
    PENDING_DESTRUCTION --> DESTROYED: Key material destroyed successfully
    DESTROYED --> [*]
~~~

This is a **conceptual model**, not the built-in state set of every KMS/HSM. Many providers use states such as Enabled, Disabled, or Pending deletion. Map accurately between **platform operational states** and **organizational lifecycle/security states**.

## 4. First question: which key type is being destroyed?

Each key type carries different dependency levels. You cannot use one generic delete command for every scenario.

| Key type | What is it used for? | What to check before destroying |
| --- | --- | --- |
| **Symmetric DEK** | Directly encrypts data, e.g., AES-GCM | Are ciphertexts, backups, historical records, or restore requirements remaining? |
| **KEK** | Wraps/unwraps DEKs or child keys | How many wrapped keys still depend on it? Properly rewrapped? |
| **Root/master key** | Protects key branches in a hierarchy | Which KEKs, DEKs, versions, or tenants depend on it? Permitted to touch root directly? |
| **Asymmetric decryption private key** | Decrypts keys/secrets in asymmetric schemes | Are ciphertexts/envelopes encrypted to the matching public key remaining? |
| **Private signing key** | Creates digital signatures | Stopped Sign, handled certificates, trust, and private key copies? |
| **Public verification key** | Verifies old and new signatures | Are vouchers, historical signatures, verification duties, or timestamps remaining? |
| **MAC/HMAC key** | Creates and checks message tags | Are webhooks, messages, or archives still needing verification? |
| **Pepper** | Supplemental secret for password hashing | Do accounts still hold verifiers depending on the old pepper? |
| **Ephemeral/session key** | Protects connection sessions | Has session ended and cache/worker/memory cleaned per protocol? |

### 4.1. Destroying a DEK differs from destroying a KEK

In **envelope encryption**, the DEK encrypts payloads; the KEK protects DEKs. Destroying the **only usable DEK** to open a ciphertext can render that data permanently unreadable. Destroying only a **KEK** while the app retains plaintext DEKs or copies wrapped under another KEK yields different outcomes.

What matters is **enumerating real dependency paths**, not merely counting key IDs.

~~~mermaid
flowchart TD
    ROOT["Root/trust boundary in KMS/HSM"] --> KEKA["KEK A v1"]
    ROOT --> KEKB["KEK B v2"]
    KEKA --> DEK1["Wrapped DEK record 1"]
    KEKA --> DEK2["Wrapped DEK record 2"]
    KEKB --> DEK3["Wrapped DEK backup"]
    DEK1 --> C1["Ciphertext record 1"]
    DEK2 --> C2["Ciphertext record 2"]
    DEK3 --> C3["Backup ciphertext"]
    P["Request destroy KEK A v1"] --> CHECK{"DEKs needing unwrap<br/>under KEK A v1 remain?"}
    CHECK -->|"Yes"| MIGRATE["Rewrap/migrate, verify readability"]
    CHECK -->|"No"| APPROVE["Evaluate destruction approval criteria"]
    MIGRATE --> APPROVE
~~~

A real KMS may prohibit direct access to internal root keys; the diagram does not imply applications can or should destroy provider root keys.

### 4.2. Destroying signing keys differs from withdrawing signature trust

For a **private signing key**, you can stop new signing and destroy private key material when approved. Yet the **public verification key or certificate** may still need retention to verify old documents.

Destroying a private key **does not erase previously issued signatures**. If a signing key was compromised, certificate/trust revocation and time-evidenced signature assessment are required, not just deleting a private key file.

### 4.3. Destroying a pepper can break account logins

A pepper used in password hashing is a secret that cannot be swapped merely by changing an ID. If account verifiers still depend on pepper v1, destroying v1 can make the system **unable to verify passwords** for those accounts.

Usually you need **migration on valid login** when users supply their passwords, or a **reset workflow**. The system must inventory what share of records still depends on the old pepper before destroying it.

## 5. Mandatory preconditions before destroying a key

Have a **pre-destruction checklist** evaluated independently of the deletion request:

1. **Key identity:** exact key ID, version, algorithm, purpose, owner, tenant, environment, and storage location.
2. **Destruction reason:** data expiration, contract end, rotation completion, algorithm swap, exposure incident, or other purpose.
3. **State:** has the key stopped being used for new operations? Is a dedicated compromised-key workflow active if violated?
4. **Dependencies:** inventoried ciphertexts, wrapped DEKs, certificates, signatures, tokens, messages, password verifiers, and services using the key?
5. **Recoverability:** checked backups/snapshots, DR regions, cross-region replicas, caches, and exports?
6. **Retention/legal hold:** any preservation duty, dispute, or litigation hold? Any conflict needing approval?
7. **Migration:** rewrapped/re-encrypted/updated trust or reset/migrated passwords as required?
8. **Testing:** verified decrypt/verify capability under new keys and tested old records per policy?
9. **Approvals:** are requester and approver separated, enforcing dual control where required?
10. **Reversibility:** is there a pending deletion/cancellation window? At what point is it irreversible?
11. **Contingency plan:** if destruction causes outage or late dependencies emerge, is there a response plan not relying on recovering the destroyed key?
12. **Evidence:** how will logs, KMS/HSM confirmations, test results, and decisions be retained without storing raw keys?

**If you cannot prove a dependency is resolved, never allow destruction by default.** Depending on urgency, an organization may **isolate or disable** first and investigate, instead of executing an irreversible action immediately.

## 6. How does cryptographic erasure (crypto-shredding) work?

**Crypto-shredding** reduces or eliminates readability of encrypted data by destroying the key required to decrypt it. It can form part of data deletion strategies in distributed storage where immediate physical erasure of every data replica is hard to guarantee.

### 6.1. Example: a tenant leaves the platform

Suppose tenant A's data is encrypted with **DEK-A**, while tenant B uses a separate **DEK-B**. Once retention expires and deletion is permitted:

1. Confirm all of A's data falls within deletion scope with no active legal hold.
2. Stop operations creating new ciphertexts for A using DEK-A.
3. Inventory records, object storage, backups, caches, and all copies of DEK-A.
4. Verify no other tenant, dataset, or valid restore flow still depends on DEK-A.
5. Destroy DEK-A material and its recovery paths via a vetted mechanism.
6. Verify destruction status across management boundaries, confirm decryption paths fail, and record evidence.
7. Execute additional data-deletion steps per applicable legal obligations and policies.

If A and B **shared a DEK**, destroying the DEK to delete A alone can destroy B's data. Therefore, **partitioning keys by deletion domain** is a decision that must be designed upfront.

### 6.2. Why destroying a KEK does not guarantee data is crypto-shredded

A ciphertext can still be readable if:

- a **plaintext DEK** remains in caches, logs, backups, or workstations;
- the DEK is wrapped under a **second KEK** or belongs to a usable recovery path;
- the system retains **key material in HSM backups/replicas** per recovery procedures;
- **plaintext copies** of data exist outside the encryption boundary;
- an attacker copied both the DEK and ciphertext **prior to destruction**.

Thus, **crypto-erasure is only effective within the threat model and controlled copies**. It does not prove every plaintext copy vanished from the world.

### 6.3. Irreversibility cuts both ways

If the sole DEK is genuinely destroyed, anyone lacking the key cannot easily decrypt ciphertexts; yet the organization itself also faces **permanent data loss**. When data still requires access, finish migration before destruction.

**Do not design an uncontrolled "secret backdoor recovery path"** just in case of accidental deletion: an ungoverned key copy breaks crypto-shredding assumptions and becomes a new leak point.

## 7. Destroying key material across different storage locations

No single technical command works across all systems.

| Where the key is stored | Common handling mechanism | Limitations to state explicitly |
| --- | --- | --- |
| **Java heap/process memory** | Minimize lifetime, zero app-controlled byte arrays, terminate sessions/processes when needed | JVM/providers may retain copies; zeroizing all copies cannot be guaranteed with `Arrays.fill` alone |
| **Secret manager** | Delete secret versions or disable per API/policy | Backups, version history, replicas, and caches may remain |
| **Managed KMS** | Schedule deletion/destroy key material or version when supported | Semantics, waiting windows, cancelability, replication, and recovery vary by provider |
| **HSM** | Use device zeroization/destruction operations, lifecycle, and protection policies | Must check backups, clones, clusters, domains, and HSM evidence |
| **Java keystore / encrypted files** | Delete keys and file copies; update keystores/passwords/backups per policy | Normal file deletion is not secure erase on SSDs, snapshots, or backups |
| **Database** | Delete records/wrapped keys, migrate, and purge copies per retention | Database pages, WALs, backups, and replicas may retain data |
| **Containers/CI/CD** | Purge secrets from images/artifacts, env vars, pipeline logs, and caches | Image layers, artifact stores, and older build systems need separate handling |

### 7.1. What is zeroization?

**Zeroization** is clearing or overwriting secret material inside a device/memory boundary to hinder recovery. Implementation, guarantees, and evidence differ by hardware, OS, and library.

In Java, **`Arrays.fill(rawBytes, (byte) 0)`** helps shorten the lifetime of **byte arrays owned by the application**, yet does not guarantee wiping:

- key copies inside **`SecretKey`** objects or providers;
- bytes copied into other buffers or native memory;
- data in heap dumps, swap, crash dumps, or already-taken snapshots;
- key bytes held in another application's caches.

Hence, **JVM zeroization is not complete proof of system-wide key destruction**.

### 7.2. Do not equate file deletion with secure erase

Deleting a file on storage may remove only pointer metadata. On SSDs, wear-leveling, snapshots, or object-storage versioning mean overwriting a file may miss physical copies.

Depending on requirements, use approved data/media sanitization or **crypto-erasure** with sound key management from day one. When environments require certified media disposition, follow storage procedures and standards; never claim compliance merely from one delete command.

### 7.3. Cloud KMS and deletion waiting periods

Some KMS platforms support **scheduled deletion** with a waiting window and cancellation before execution. Other products have **destroy key version** semantics or different recovery rules.

Therefore distinguish:

- **Requested:** destruction request submitted.
- **Pending:** inside waiting window; key may be disabled or retain limited service-specific recovery.
- **Executed:** service confirmed destruction/deletion completed.
- **Verified:** provider evidence and application checks show the key is no longer usable/recoverable via controlled paths.

**Never declare a key destroyed the moment an API returns "scheduled."** Nor assign a fixed waiting period to every KMS without reading the actual API contract.

## 8. Approved and audited key destruction workflow

A safe workflow should separate the **control plane** (propose/approve/manage state) from the **data plane** (encrypt/decrypt using keys).

~~~mermaid
flowchart TD
    REQUEST["Request Destroy(keyId, version, reason)"] --> INVENTORY["Inventory dependencies, copies,<br/>backups, and legal holds"]
    INVENTORY --> READY{"Safe to destroy without losing<br/>data that must be kept?"}
    READY -->|"Not yet"| HOLD["BLOCK/DEFER: migrate, investigate,<br/>or request supplemental decision"]
    HOLD --> INVENTORY
    READY -->|"Yes"| APPROVAL["Independent approval / dual control<br/>if required by policy"]
    APPROVAL --> STOP["Stop new operations,<br/>sync state/caches"]
    STOP --> SCHEDULE["Call KMS/HSM destruction API<br/>per platform spec"]
    SCHEDULE --> WAIT{"Pending or executed?"}
    WAIT -->|"Pending"| TRACK["Monitor deadline, cancel rights,<br/>do not auto-report success"]
    TRACK --> WAIT
    WAIT -->|"Executed"| VERIFY["Verify state, invocation paths,<br/>replicas, and evidence"]
    VERIFY --> AUDIT["Write attestation/record<br/>containing no key material"]
~~~

### Step 1 — Open request and verify principal

The request must include **key ID/version, key type, owner, environment, purpose, destruction reason, ticket/incident ID, and target time**. Reject requests specifying only an alias that can repoint elsewhere.

Verify the requester is authorized to **propose destruction** for that tenant and environment. For production keys or root/KEKs with many dependencies, require approvals from data owners and security owners per policy.

### Step 2 — Map dependencies

Gather **enough metadata to know which data will lose readability**. Never copy raw DEKs/private keys into management systems just for inventorying.

Typical sources include encryption context, key registries, records carrying key ID/version, database schemas, object metadata, backup catalogs, key-using services, related certificates, and authorized copies.

### Step 3 — Finish migration and test recovery

If the old key still protects data allowed to persist:

- For **DEKs**, decrypt and **re-encrypt** with a new DEK per policy.
- For **KEKs**, **rewrap** DEKs under a new KEK; test readability, avoiding confusing rewrap with re-encrypt.
- For **asymmetric decryption private keys**, unwrap/migrate dependent secrets if permitted and required.
- For **private signing keys**, stop Sign and ensure verifiers know the new key; keep public verification material for history if needed.
- For **MAC keys/peppers**, complete recipient updates or verifier migrations per policy.

Test **restore from backup** in a protected environment to verify expected results, while confirming backups do not silently retain prohibited recovery paths.

### Step 4 — Approve and lock new usage paths

Depending on sensitivity, apply the **four-eyes principle / dual control**: proposer cannot be the final approver. Record approval conditions, any exceptions, and accepted impact.

Block creating new ciphertexts or signatures with the key slated for destruction. Check **caches, workloads, running jobs, and IAM/KMS grants**; if new operations persist, stop them or switch versions before proceeding.

### Step 5 — Execute destruction via appropriate API

Call the operation provided by **KMS/HSM/secret manager** with the exact key identifier. For storage devices or files, apply approved erasure methods and handle copies.

If the action has a **pending period**, monitor until execution completes. If the API errors or times out, **never assume deletion succeeded**; query real state and retry idempotently per API contract.

### Step 6 — Verify and close record

Check key state and usage permissions from the authoritative system; verify apps cannot call forbidden operations. Inspect copies, backups, and relevant management zones within capabilities and policy.

Store **destruction evidence**, approvers, timestamps, key ID/version, evidence type, reconciliation outcomes, and unresolved residuals. **Never place secret material in audit logs.**

## 9. Java: blocking Destroy while dependencies remain

The following example uses Java 17 to illustrate a **preflight policy gate** before orchestrating a destruction command. The code **does not call KMS, does not delete keys itself, and does not assert destruction succeeded**. Its aim is separating:

- Deciding whether a key **is eligible** to start the destruction workflow.
- Approval authority of accountable principals.
- **READY, PENDING, and DESTROYED** states updated only upon evidence from real systems.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class KeyDestructionGate {
    enum State {
        ACTIVE, DEACTIVATED, COMPROMISED,
        PENDING_DESTRUCTION, DESTROYED
    }

    record KeyRef(String id, int version, State state) {}

    record DependencyReport(
            boolean currentWritesStopped,
            boolean hasRequiredCiphertext,
            boolean hasRequiredWrappedKeys,
            boolean hasRequiredHistoricalVerification,
            boolean backupsReviewed,
            boolean replicasReviewed,
            boolean legalHoldActive,
            boolean migrationVerified
    ) {}

    record Approval(
            String requester,
            String approver,
            String incidentOrChangeId,
            boolean authorized
    ) {}

    static List<String> blockers(
            KeyRef key,
            DependencyReport deps,
            Approval approval
    ) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(deps);
        Objects.requireNonNull(approval);

        var failures = new java.util.ArrayList<String>();

        if (key.id() == null || key.id().isBlank() || key.version() < 1) {
            failures.add("Invalid key identity/version");
        }
        if (key.state() != State.DEACTIVATED &&
                key.state() != State.COMPROMISED) {
            failures.add("Key must be retired/contained first");
        }
        if (!deps.currentWritesStopped()) {
            failures.add("New writes/signatures still use this key");
        }
        if (deps.hasRequiredCiphertext() ||
                deps.hasRequiredWrappedKeys() ||
                deps.hasRequiredHistoricalVerification()) {
            failures.add("Unresolved key dependencies");
        }
        if (!deps.backupsReviewed() || !deps.replicasReviewed()) {
            failures.add("Backup/replica inventory is incomplete");
        }
        if (deps.legalHoldActive()) {
            failures.add("Legal hold prohibits destruction");
        }
        if (!deps.migrationVerified()) {
            failures.add("Migration/recovery checks not verified");
        }
        if (!approval.authorized() ||
                approval.incidentOrChangeId() == null ||
                approval.incidentOrChangeId().isBlank()) {
            failures.add("Missing authorized approval/change record");
        }
        if (Objects.equals(approval.requester(), approval.approver())) {
            failures.add("Requester cannot approve own request");
        }
        return List.copyOf(failures);
    }

    public static void main(String[] args) {
        var key = new KeyRef(
                "invoice-dek", 7, State.DEACTIVATED);
        var deps = new DependencyReport(
                true,  // no new writes
                false, // no required ciphertext remains
                false, // no wrapped-key dependencies
                false, // no historical verification requirement
                true,  // backup reviewed
                true,  // replicas reviewed
                false, // no legal hold
                true   // migration verified
        );
        var approval = new Approval(
                "app-owner", "security-reviewer", "CHG-2026-42", true);

        List<String> failures = blockers(key, deps, approval);
        System.out.println("Eligible for destruction request: " +
                failures.isEmpty());

        if (failures.isEmpty()) {
            System.out.println(
                    "Next step: request KMS deletion; do not claim destroyed.");
        } else {
            failures.forEach(System.out::println);
        }
    }
}
~~~

**Expected output:**

~~~text
Eligible for destruction request: true
Next step: request KMS deletion; do not claim destroyed.
~~~

### 9.1. Boundaries of the example

1. **`DependencyReport` does not self-prove dependencies are gone.** In production, flags must come from inventories, data-catalog queries, migration checks, and controlled evidence.
2. **`Approval.authorized`** is insufficient to authenticate a real person. Integrate IAM, signed/approved workflows, key-scoped permissions, and versioning.
3. Checking **requester != approver** illustrates dual control; organizations may require multi-tier approvals, hardware quorums, or stronger separation of duties.
4. A policy gate does not replace KMS/HSM APIs. When the API returns **pending**, application state must not flip to **destroyed**.
5. **Race conditions** must be handled: after preflight, a workload might write new ciphertexts with the old key unless blocked. Close usage rights, synchronize state, verify zero new writes, and only then execute deletion.
6. Under **compromised** incidents, policy may mandate emergency containment even before migration finishes. Procedures need an approved exception path rather than default bypassing.

**Never print raw keys or plaintext into logs** to trace destruction workflows. Logs should focus on key ID/version, policy decisions, caller, state transitions, and KMS/HSM evidence.

## 10. Destroying compromised keys: different from routine destruction

A **compromised** key has lost a trust property due to key material exposure or usage-permission abuse. Do not wait for routine destruction prerequisites while letting that key keep operating as usual.

### 10.1. Incident priority order

1. **Contain:** Block new Encrypt/Sign/Unwrap with the affected key or principal at appropriate boundaries.
2. **Investigate:** Preserve evidence; determine whether the raw key leaked or only APIs were abused, timeframe, and dependent data.
3. **Replace:** Generate fresh key material, deploy least-privilege permissions, and switch applications to the new key.
4. **Migrate:** Replace DEKs/re-encrypt when DEK exposure is plausible; rewrap only when aligned with goals, assessing old copies too.
5. **Destroy:** Destroy controllable copies of old key material once recovery duties permit.
6. **Address impact:** Handle already-read data, forged signatures, validly issued tokens, or unauthorized transactions.

**Destroying a key does not recall stolen plaintext.** If an attacker holds **DEK v1 and ciphertext v1**, destroying DEK v1 in KMS post-incident does not erase the attacker's copy.

### 10.2. When to choose disable before destroy?

While uncertain whether data still needs recovery, **disable/revoke grants** can immediately curb abuse without destroying controlled recovery paths. Yet if incident policy mandates urgent destruction because consequences outweigh data loss, record the decision clearly with risk sign-off.

**Never treat "disable" as the final goal** for an exposed key: external key material may still exist and adversaries holding copies can still use it.

## 11. Backups, HSM clusters, and recoverability

### 11.1. Easily overlooked copies

A key may be copied or used in:

- Standby zones, secondary regions, or KMS/HSM replicas.
- HSM backups, key import/export packages, or authorized recovery domains.
- Database backups, object versioning, file snapshots, transaction logs, and archive tapes.
- Container images, CI/CD artifacts, build caches, and repositories.
- Running Java apps, secret caches, heap/core dumps, swap, or crash reports.
- Admin workstations, legacy secret stores, staging, development, and forensic systems.

**Not every copy can be directly reached and erased.** Identify controlling parties, provider guarantees, and residual risks to make transparent decisions.

### 11.2. Restoring backups after destruction

A major risk is **restoring an old backup** and accidentally bringing old keys, policies, or services back to life.

Maintain a **tombstone/destroyed-state record** in the control plane so restores never automatically re-authorize destroyed keys. If raw keys can be recovered from backups, destruction claims must be scoped strictly by boundary and timestamp, never called complete crypto-erasure.

Conversely, if ciphertext backups must be restored for business obligations after the key was destroyed, restores recover only **unreadable ciphertexts**. That may be the intended outcome of data deletion, yet an outage if data had to be retained.

### 11.3. Keys in HSM clusters

For HSMs, check **quorums, domains, key replication, backups, and DR copies**. Deleting one slot or one object on one device does not automatically prove every replica was zeroized.

When destruction evidence is required, use platform-supported **attestation, auditing, or confirmation mechanisms** and evaluate their limitations. Never claim physical erasure of all copies solely from one API success response unless guaranteed by the service contract.

## 12. Auditing and key destruction evidence

Post-destruction, organizations still need **metadata and evidence** to explain decisions, investigate incidents, or prove compliance. **Never retain raw keys** just to have "proof the key once existed."

A destruction record may include:

| Field | Example | Role |
| --- | --- | --- |
| **Destruction request ID** | DEL-2026-104 | Links approvals, API calls, and verification steps |
| **Key ID/version** | tenant-a-dek / v7 | Identifies exact key material, avoiding alias confusion |
| **Owner, tenant, environment** | payments / tenant-a / production | Accountability and impact scope |
| **Reason** | Retention expired / compromised / migration complete | Decision basis |
| **Dependency inventory reference** | INV-429 | Inventory results for records, wrapped keys, and copies |
| **Approval records** | Requester, independent approver, timestamps | Separation of duties |
| **KMS/HSM operation** | Scheduled deletion / destroy version / zeroize | Actual API action |
| **Effective timestamp/status** | Pending then executed | Avoids confusing requested with destroyed |
| **Verification evidence** | API response ID, provider audit, readback test | Technical verification within scope |
| **Residual risk** | Out-of-scope backups, previously exposed old data | Bounds of the conclusion |

### 12.1. Distinct confirmation levels

Separate these statements:

- **"Destruction request submitted"**: system received request; not necessarily executed.
- **"KMS confirmed key material destroyed within service scope"**: KMS evidence exists, yet external copies may not be handled.
- **"Eliminated all key recovery paths and plaintexts within controlled scope"**: requires additional evidence from backups, apps, DR, and inventories.
- **"Data deleted per applicable obligations"**: may require physical data disposal, metadata cleanup, and evidence retention beyond key destruction.

Never report **SUCCESS** at a higher assurance level than actual evidence supports.

### 12.2. Events requiring alerts

- A key destroyed or scheduled for deletion **outside a change ticket**.
- Requester and approver match when policy requires dual control.
- Continued **Encrypt/Sign/Unwrap** using a retired key.
- Ciphertexts still referencing a key version scheduled for deletion.
- Destruction failed, pending period exceeded limits, or KMS reported inconsistent state.
- Backup restore causes destroyed key metadata **to reappear**.
- Key export or IAM/policy edits near destruction outside workflow.

Log enough detail for investigation while excluding raw keys, plaintext DEKs, or unnecessary customer data.

## 13. Real-world scenario: deleting tenant data after retention expiration

A multi-tenant platform has:

- **Tenant A**: 1 million records encrypted with AES-GCM; DEK-A managed via envelope encryption.
- **Tenant B**: 2 million records using a separate DEK-B.
- **KMS**: protects domain-scoped KEKs; database stores key ID, IV/nonce, tag, and wrapped DEK.
- **Backups**: periodic snapshots retained per retention policy.

Tenant A ends its contract. After retention duties expire and approval is granted, ops wants to destroy DEK-A to crypto-shred A's data.

### 13.1. Correct workflow

1. Confirm **DEK-A genuinely encrypts only A's data**. If shared with B, it cannot be destroyed to delete A alone.
2. Identify **affected key versions and ciphertexts**, including object storage, audit archives, backups, and DR zones.
3. Check **legal holds, retention, and recovery requirements**. If active, defer destruction or adjust plan.
4. Stop new data writes for A under DEK-A and close active cache sessions holding the key.
5. Check for **plaintext DEK-A, DEK-A wrapped under other KEKs, and recoverable backup paths**.
6. Obtain approvals; destroy exact DEK/version and copies within protection boundary.
7. Monitor KMS/HSM if a **pending period** applies; confirm destroyed only upon execution evidence.
8. Test that forbidden decryption paths fail while tenant B's data remains readable.
9. Record evidence, residual risks, finish policy-driven data deletion, and protect retained audit metadata.

### 13.2. Test cases to run

| Test | Expected outcome |
| --- | --- |
| Read ciphertext A after full destruction completes | Cannot decrypt via destroyed key path; controlled error response |
| Read ciphertext B | Continues working normally |
| Attempt to create new ciphertext under DEK-A | Rejected immediately at policy/KMS/app |
| Restore old snapshot | Does not revive usage rights for destroyed key; recognizes metadata/tombstone |
| Another wrapped copy of DEK-A under another KEK persists | Preflight must detect and block claiming full crypto-erasure |
| Scheduled deletion not yet past waiting period | State is pending; **do not report destroyed** |
| KMS error or timeout during deletion | Re-query state; never assume destruction succeeded |
| Legal hold triggered before execution | Defer/cancel schedule if supported; decision recorded |
| Plaintext copies exist outside encryption domain | Explicitly record that crypto-shredding does not cover them |

**Lesson:** Designing **separate keys per retention/tenant boundary**, avoiding indiscriminate DEK distribution, and inventorying backups upfront fulfills safe destruction requirements far better than tacking on a DeleteKey API after launch.

## 14. Common mistakes when destroying keys

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Changing a key alias and assuming old key is destroyed | Key material and dependent ciphertexts still exist | Inspect real key ID/version; track key material destruction |
| Disabling and reporting destroyed | Can be re-enabled or raw keys exist externally | Distinguish states and destruction evidence |
| Destroying KEK before rewrapping DEKs | Cannot open DEKs to read data needing retention | Inventory wrapped keys, rewrap, and read-test first |
| Destroying DEK while data requires retention | Irrecoverable data loss | Validate retention/legal holds, approve, test backups |
| Deleting key only in database | Backups, caches, HSM replicas, or other files retain key | Inventory and handle all copies within scope |
| Treating file deletion as physical zeroization of all bytes | SSDs/snapshots/backups may still hold data | Use erasure techniques and procedures matching medium |
| Seeing API return "pending" and logging success | Actual destruction not guaranteed; may be canceled | Monitor until executed and verify |
| Sharing one DEK across multiple tenants | Cannot crypto-shred one tenant independently | Partition DEKs by logical deletion domains |
| Only rewrapping DEK after DEK leaked | Attacker can still read old ciphertexts | Replace DEK, re-encrypt, and assess data incident |
| Destroying private signing key and deleting public verify key too | Historical signatures hard or impossible to verify | Retain public keys/evidence per retention and policy |
| Destroying old pepper while verifiers depend on it | Users cannot log in | Migrate on login/reset and track versions |
| Failing to block new writes during destruction preflight | New dependencies appear after inventory | Close permissions, sync state, prevent race conditions |
| Letting one admin propose and approve production key destruction | Raises risk of error or abuse | Separation of duties, dual control/quorum per policy |
| Skipping audits because "the key was deleted" | Cannot prove actions or handled scope | Retain non-secret metadata/evidence per retention |
| Allowing fallback to old key on KMS destruction error | May revive unauthorized key usage path | Fail closed and handle errors per state machine |

## 15. Key destruction review checklist

Before reporting completion, answer:

1. **Identification:** exact key ID/version/algorithm/tenant/environment, or only an alias?
2. **Purpose:** why destroy, who owns the key, and who is accountable for approval?
3. **Asset:** is it a DEK, KEK, root, signing, MAC, pepper, or session key? Any remaining dependencies?
4. **Data:** any ciphertexts, wrapped DEKs, tokens, certificates, signatures, password verifiers, or messages needing the key?
5. **Retention:** resolved legal holds, retention periods, recovery duties, and historical verification needs?
6. **Migration:** properly rewrapped/re-encrypted/reset/updated trust per key type and tested reading retained data?
7. **Copies:** inventoried DR, backups, replicas, HSM clusters, secret caches, images, logs, and dumps?
8. **Permissions:** blocked new operations with old key and updated IAM/grants/caches across all related services?
9. **Approvals:** dual control or controls proportional to sensitivity?
10. **Execution:** used exact KMS/HSM API or approved erasure method? Monitored pending period?
11. **Verification:** what evidence proves key material is no longer usable/recoverable within the defined scope?
12. **Distributed state:** could backup restores or redeployments accidentally revive old keys/aliases/policies?
13. **Incidents:** if compromised, assessed affected data/sessions/signatures and out-of-control copies?
14. **Auditing:** saved incident/change ID, approvals, timestamps, API results, and residual risks without secrets?
15. **Conclusion:** is the reported state requested, pending, executed, or verified? Are you claiming beyond evidence?

## 16. Key takeaways

- **Destroy key** means terminating the usability/recoverability of key material within a **defined control boundary**, not deleting an alias, a file, or setting a key to Disabled.
- Destruction must follow a **safe order**: inventory dependencies → resolve retention → migration/recovery tests → approve → block new operations → destroy → verify → audit.
- **DEKs, KEKs, and root keys carry different impact scopes.** Destroying a DEK can make ciphertexts unreadable; destroying a KEK can break unwrapping for batches of DEKs.
- **Crypto-shredding** is effective only when no key recovery paths or plaintext copies exist within target scope; data copied earlier by an attacker does not vanish on its own.
- **KMS/HSM, secret managers, and Java heaps** differ in capabilities, states, and deletion limits. Always check APIs and real evidence; never report success while pending.
- **Private signing keys** may need destruction while **public verification keys/certificates** must stay for historical verification. **Peppers** must not be destroyed while verifiers need them.
- **Separation of duties, least privilege, auditing, and recovery plans** matter as much as technical destruction; one wrong step can cause irreversible data loss.

Before choosing **Destroy**, ask: **"What does this key still protect?", "Are there copies defeating destruction or causing required data to be lost?", and "What can we prove was genuinely destroyed?"** Only with clear answers and matching evidence is destruction a safe final step of the key lifecycle.
