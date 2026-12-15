# Key encryption key

## 1. A KEK is a key that protects other keys

A key encryption key, abbreviated as KEK, is a key used to protect other key material. In the common model, data encryption keys (DEKs) encrypt business content, while KEKs wrap DEKs so DEKs can be stored or transported in protected form.

```text
DEK protects data
KEK protects DEK
```

NIST uses the term key-encryption key in the context of key protection and key-wrapping mechanisms. The name describes a role rather than mandating a single algorithm or storage location. [NIST: Key-Encryption-Key](https://csrc.nist.gov/glossary/term/key_encryption_key).

In the security requirements module, the goal is not merely "add another layer of encryption." Maintain the boundary: anyone reading a database or backup holding ciphertexts and wrapped DEKs does not automatically gain unwrap permissions. Simultaneously, legitimate applications must be able to use the right DEK after verifying business permissions.

An exposed or overly broadly authorized KEK can impact many underlying DEKs. Therefore, KEKs require clearer purpose, scope, lifecycle, and governance gates than a secret constant placed in application config.

This lesson uses a learning platform scenario encrypting tenant score reports. Profiles, key versions, and APIs in examples illustrate design choices, not configurations or actions executed on real infrastructure.

## 2. Distinguish KEK, DEK, and root key

| Component | Role in scenario | Impact scope to consider |
| --- | --- | --- |
| DEK | Encrypts one report or data group per policy | Content encrypted under that DEK |
| KEK | Wraps/unwraps DEKs within locked-down scope | Wrapped DEKs openable with the KEK |
| Root/master key in a hierarchy | Protects lower-tier keys or sits at provider trust root | Can affect multiple KEKs or an entire boundary |
| Key ID/version | Selects resource/material version in registry | Not key material; needs integrity and accurate mapping |
| Current alias | Selects wrap target for new data per policy | Does not represent every key version old data still needs |

A KEK is not necessarily a root key. One system may have a root protecting tenant KEKs, which protect many DEKs. A simpler system may need only one KMS-managed KEK tier. Additional tiers add value only if permission isolation, recovery, or lifecycle goals justify them.

Never reuse identical key material across report encryption, DEK wrapping, and certificate signing merely because all can be represented as bytes. Distinct roles, primitives, usage rights, and lifecycles must be separated by profile.

### 2.1. An illustrative hierarchy

```text
KMS/HSM boundary
└── Report KEK for tenant A, version 7
    ├── wrapped DEK for report A-101
    ├── wrapped DEK for report A-102
    └── wrapped DEK for report A-103

Report store
└── Each report retains ciphertext alongside required envelope
```

One KEK per tenant is an architectural option, not a universal requirement. It can reduce administrative and compromise blast radius at the cost of more resources, quotas, and operational overhead. Whatever granularity is chosen, prove identities cannot unwrap outside granted scope.

## 3. Which risks do KEKs reduce and what do they not solve?

| Scenario | Desired benefit | Limit to preserve in specifications |
| --- | --- | --- |
| Database/backup read | Ciphertexts and wrapped DEKs alone cannot open data | Unwrap rights and recovery roots must stay separate from storage read rights |
| Need to swap key managing many DEKs | Can rewrap DEKs instead of reprocessing every data byte | Does not mean all compromise types are remediated |
| Multiple workloads share report store | KMS/policy can restrict who unwraps per scope | KMS does not know which reports an app actor may read |
| Application process holding DEKs compromised | Can keep KEKs non-exportable and minimize root material in process | Plaintext DEKs/data used by legitimate processes can still leak |
| Wrapped DEKs swapped across records | Detectable via binding/context and matching data AEAD | Never assume all wrap schemes authenticate tenant/report metadata |

Never describe envelope encryption as complete protection against application compromise. If one service identity holds permission to unwrap all KEKs and the app skips tenant/object checks, the hierarchy merely moves authorization flaws to another cryptographic API.

Analyze both the data path and control plane: who reads wrapped DEKs, who calls unwrap, who changes aliases/policies, who can create extra wraps under another KEK, and who can destroy recovery dependencies.

## 4. How envelope encryption executes

### 4.1. New data write path

A sample flow:

```text
Actor authenticated and authorized to write report
→ select active crypto profile and KEK in registry matching scope
→ generate DEK via approved mechanism
→ encrypt report using data AEAD and report context
→ wrap DEK using selected KEK/profile
→ store ciphertext and envelope consistently
```

Some providers/APIs combine DEK creation with returning wrapped DEKs. Other architectures generate DEKs in applications and wrap inside approved boundaries. Lock down where plaintext DEKs appear; calling KMS does not mean the application never held the DEK.

When any step fails, never fall back to writing plaintext reports or raw DEKs. Data and envelope state must stay consistent; never report update success for ciphertext lacking a valid opening path.

### 4.2. Data read path

```text
Actor authorized to read that exact report
→ load bounded envelope and determine expected scope
→ resolve KEK/version within permitted registry
→ unwrap using matching profile/context
→ authenticate data AEAD and report context
→ return plaintext only after all checks pass
```

Unwrap success does not prove callers may read the report. Nor does it prove report ciphertext went untampered; data AEAD provides separate verification on business data.

### 4.3. What information must envelopes retain?

| Logical field | Meaning |
| --- | --- |
| Format version | Selects parser/reader from supported set |
| Data crypto profile | Approved data algorithm/parameters |
| Wrap profile | Matching DEK representation/protection method |
| Logical KEK/version or reference | Picks exact key inside authoritative scope |
| Wrapped DEK | Protected material, not raw DEK |
| Nonce/tag or matching pieces | Data AEAD parameters per format |
| Ciphertext and required context | Protected content and resource binding |

Metadata sits outside the trust boundary when read from potentially modifiable storage. Readers must never let these fields arbitrarily select key URLs, arbitrary algorithms, or skip checks to find a working decryption.

## 5. Use key wrapping schemes; never roll custom key encryption

Key wrapping must protect confidentiality and integrity of key material per selected scheme. NIST SP 800-38F specifies key wrapping methods including AES Key Wrap (KW) and AES Key Wrap with Padding (KWP). [NIST: SP 800-38F](https://csrc.nist.gov/pubs/sp/800/38/f/final).

Never use XOR with a secret, hand-assembled keyed hashes, or an unspecified default AES mode and call it KEK protection. Pick an approved scheme/library/provider alongside format and input bounds.

### 5.1. KW and KWP are not interchangeable formats

AES-KW has structure and key-data length constraints per RFC 3394. KWP extends to other input lengths with padding per RFC 5649. Both sides must agree on format; never try both to accept arbitrary unknown inputs. [RFC 3394: AES Key Wrap](https://www.rfc-editor.org/rfc/rfc3394.html), [RFC 5649: AES Key Wrap with Padding](https://www.rfc-editor.org/rfc/rfc5649.html).

KW/KWP have dedicated handling, not an AES-GCM API where callers supply nonces. Do not apply data-AEAD nonce rules blindly across all wrapping schemes merely because both use AES underneath.

Profiles must list algorithm, parameters, key sizes, and wrapped-material limits. Large KEK bit counts cannot compensate for DEKs generated from weak entropy or flows exposing raw keys.

### 5.2. Wrapped key integrity does not protect all metadata

A scheme checking material integrity does not prove which tenant or report owns the key. Pure AES-KW lacks an arbitrary AAD interface like data AEAD. Where metadata binding is needed, use a design/protocol explicitly providing it rather than putting a JSON field next to a blob and calling it "authenticated."

Key wrap schemes also do not replace authorization, freshness, or anti-rollback. An old wrapped DEK can remain cryptographically valid under a matching KEK.

## 6. Bind scope at both wrap and data layers

In the report scenario, separate two context layers:

| Layer | Illustrative context | Goal |
| --- | --- | --- |
| DEK protection | App/purpose, tenant scope, profile/version per API support | Prevent opening wrapped keys outside permitted context |
| Data AEAD | Tenant ID, report ID, purpose, and locked-down format/version | Prevent re-using ciphertext as another resource |

Expected context must be constructed or reconciled from authoritative server data. Taking `tenantId` straight from the envelope and comparing it against the envelope itself builds no independent tenant boundary.

AWS KMS exemplifies APIs using encryption context as AAD on symmetric encryption KMS operations; context must match on decryption and is non-secret since it can appear in logs. Never assume this mechanism works for every key type or API lacking provider support. [AWS KMS: encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html).

Never put grades, passwords, tokens, or learner personal data into logged context merely to "bind stronger." Select minimal metadata with stable representation matching published policies. Confidential data stays inside encrypted sections per design.

If applications use a wrap scheme lacking native context, document clearly which layer enforces binding and key selection policies. Never promise one wrap primitive call solves all tenant-swapping risks.

## 7. Java example: wrapping an AES DEK with an AES-256 KEK

The Java 17 example below uses an illustrative AES-KW profile with a 256-bit KEK and 256-bit AES DEK. A 32-byte DEK wraps into 40 bytes per the corresponding format. The name `AESWrap_256` is defined in Java's standard algorithm names; deployed providers must support that profile. [Oracle: Standard Algorithm Names](https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html#cipher-algorithms).

```java
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.Key;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;

public final class Aes256KekExample {
    private static final String WRAP_TRANSFORMATION = "AESWrap_256";
    private static final int WRAPPED_AES_256_BYTES = 40;

    public static byte[] wrap(SecretKey kek, SecretKey dataKey)
            throws GeneralSecurityException {
        Objects.requireNonNull(kek, "KEK required");
        Objects.requireNonNull(dataKey, "DEK required");
        if (!"AES".equalsIgnoreCase(dataKey.getAlgorithm())) {
            throw new InvalidKeyException("Expected an AES data key");
        }

        Cipher wrapper = Cipher.getInstance(WRAP_TRANSFORMATION);
        wrapper.init(Cipher.WRAP_MODE, kek);
        byte[] wrapped = wrapper.wrap(dataKey);
        if (wrapped.length != WRAPPED_AES_256_BYTES) {
            throw new InvalidKeyException("DEK outside example profile");
        }
        return wrapped;
    }

    public static SecretKey unwrap(SecretKey kek, byte[] wrappedDataKey)
            throws GeneralSecurityException {
        Objects.requireNonNull(kek, "KEK required");
        Objects.requireNonNull(wrappedDataKey, "Wrapped DEK required");
        if (wrappedDataKey.length != WRAPPED_AES_256_BYTES) {
            throw new InvalidKeyException("Wrapped DEK outside example profile");
        }
        byte[] exactWrappedKey = wrappedDataKey.clone();

        Cipher wrapper = Cipher.getInstance(WRAP_TRANSFORMATION);
        wrapper.init(Cipher.UNWRAP_MODE, kek);
        Key result = wrapper.unwrap(exactWrappedKey, "AES", Cipher.SECRET_KEY);
        if (!(result instanceof SecretKey secretKey)) {
            throw new InvalidKeyException("Unexpected unwrapped key type");
        }
        return secretKey;
    }

    private Aes256KekExample() {}
}
```

JCE offers `WRAP_MODE`, `UNWRAP_MODE`, and `wrap`/`unwrap` methods for key operations. Never substitute `Cipher.getInstance("AES")` with unspecified modes/paddings. [Oracle Java 17: Cipher](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Cipher.html).

This is a primitive example, not a full envelope encryption protocol. It does not resolve KEKs by tenant, check actor permissions, provide wrap AAD, or manage lifecycles. Those belong in policy/provider layers as discussed elsewhere in this lesson.

For HSM/KMS, use APIs and providers matching approved boundaries. `SecretKey` in code does not make material non-exportable; never pull KEKs onto the heap or force DEK exports out of policy merely to call this helper.

Each invocation creates a `Cipher` instance for that operation. Unwrap/integrity failures or unsupported profiles must fail cleanly—never try plaintext, downgrade algorithms, or return arbitrary keys to proceed decrypting.

## 8. Wrap/unwrap permissions must bind to scope

An illustrative matrix for the learning platform:

| Identity | Required permissions | Permissions not automatically granted |
| --- | --- | --- |
| Report writing workload | Generate/wrap DEKs for reports within granted scope and profile | Unwrap keys across all tenants |
| Report reading workload | Unwrap in scope post application authorization | Swap aliases, edit key policies, or create out-of-scope wraps |
| Rotation worker | Approved source–destination rewrap | Read business plaintext or alter arbitrary key providers |
| Backup operator | Create/reconcile backups per policy | Decrypt reports or export raw KEKs |
| Key administrator | Manage lifecycle per authority | Automatically gain rights to read all reports |

Exact permission details depend on provider APIs. "Has Encrypt permission" is not automatically equivalent to "restricted to wrapping only application-allowed DEKs"; general-purpose APIs require properly designed policies and call paths.

If one identity can both create ciphertexts under a KEK and unwrap arbitrarily, it may act as an unintended cryptographic oracle. Evaluate inputs, contexts, resource scope, quotas, and operation intent—not just IAM action names.

Key references from bodies or untrusted storage must never act as authority to call KMS. Resolve within permitted namespaces, verify purpose/environment/tenant, and reject out-of-set references before passing material into processing.

## 9. Rotating KEKs, rewrapping DEKs, and rotating DEKs are three separate tasks

| Change | Component usually changing | What does not happen automatically |
| --- | --- | --- |
| Rotate material of a KEK resource per provider | Material used for new operations | Does not change all DEKs or data ciphertexts |
| Move wrapped DEKs to another KEK | Wrapped blob/reference and matching metadata | DEK itself may keep identical material |
| Rotate DEK | Key encrypting data and related ciphertexts | Not merely editing key IDs in envelopes |
| Switch active alias | Selection target for new operations per config | Does not migrate old data automatically |

AWS KMS describes rotating material under one logical key resource while decryption continues using matching material. Documentation also notes that rotation neither rotates data keys nor re-encrypts protected data. Distinguish that provider behavior from application-orchestrated batch rewrapping. [AWS KMS: rotate keys](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html).

### 9.1. Rewrap can leave data ciphertext untouched

Where the DEK remains sound and the goal is shifting DEK protection from an old KEK to a new KEK, unwrap and rewrap the DEK inside approved boundaries. Data ciphertexts can stay unchanged since the DEK stays unchanged.

Some providers offer fully server-side ciphertext/key-wrapping transitions. For example, AWS KMS `ReEncrypt` supports compatible KMS ciphertext formats, rather than understanding arbitrary ciphertexts from other SDKs or libraries. [AWS KMS: ReEncrypt](https://docs.aws.amazon.com/kms/latest/APIReference/API_ReEncrypt.html).

Rewrap workers require source and destination permissions within exact scope. Never let them turn any wrapped DEK into one wrapped under a caller-chosen KEK; that can transfer decryption rights outside intended boundaries.

### 9.2. Migrations must update envelopes consistently

A controlled flow may be:

```text
Lock down approved source/destination KEKs and profiles
→ read envelope alongside current revision
→ verify scope/context and rewrap inside right boundary
→ inspect wrapped result/target reference
→ write new envelope conditioned on unchanged revision
→ audit and measure migration coverage
```

Never save a new wrapped DEK and forget to update references, or update references before the new blob finishes writing. Under concurrent updates, use transactions/compare-and-set or suitable consistency controls to avoid overwriting a freshly modified envelope.

Retries must recognize whether records already migrated. Never measure progress by KMS request counts; reconcile actual envelope state, failed records, and snapshots/backups still requiring support.

### 9.3. Compromise must not be handled under a generic rotation label

If an old KEK leaked alongside wrapped DEKs, or an adversary already unwrapped DEKs, rewrapping the identical DEK does not recall exposed secrets. Generate new DEKs and re-encrypt retained data while assessing copied-data scope.

Even after live database rewraps finish, adversaries may hold old backups containing wrapped DEKs under the exposed KEK. Switching aliases neither erases those copies nor makes them safe again.

Incidents must distinguish exposed material, abused KMS permissions, altered context, and tampered metadata. Recovery plans must address realistic adversary capabilities rather than simply seeing the provider report a new key version.

## 10. KEK revocation and DEK caching have different bounds

Disabling unwrap rights stops new DEK retrievals through the provider. Yet if processes hold plaintext DEKs in cache, they can keep using that material without calling KMS again.

Therefore, requirements asking "how fast do decryption rights revoke?" must address:

- Whether caches hold DEKs, key handles, or ciphertexts; each has distinct semantics.
- TTL, usage counts, tenant/purpose scope, and cache capacity bounds.
- Mechanisms receiving permission/state changes and sync-failure behavior.
- Which workloads, background workers, and process replicas retain usable material.
- Timeouts and policy-aligned permission restoration paths.

Never claim "disabling the KEK makes all data instantly unreadable" while architectures keep live plaintext/key caches. Where short revocation windows are needed, design caches and workload lifecycles to satisfy them.

A key ID metadata entry without material is less dangerous than raw keys, yet still requires integrity so scope never resolves wrongly. Never lump all cache types into one generic statement to infer revocation effectiveness.

## 11. Protecting KEKs and bootstrap paths

KEKs carry broad impact scope and require matching boundaries and governance. They may be generated/held in KMS/HSM allowing only permitted wrap/unwrap operations, or use another design cleanly addressing the threat model.

Never place raw KEKs inside the database alongside wrapped DEKs under identical read rights. Likewise, never put a fixed master password in backup scripts opening every KEK to anyone reading build artifacts.

If a KEK is itself protected by a higher-tier key, define the recovery root and avoid cycles lacking independent opening paths. Multi-tier hierarchies must still terminate at a trust boundary; never solve this by encrypting A with B while keeping B solely under A.

Key lifecycle management must cover generation, distribution/usage rights, cryptoperiods, backup, compromise, and appropriately scoped copy destruction. These activities must follow key purpose rather than forcing uniform rules across all keys. [OWASP: Key Management](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

### 11.1. KEK backups must match still-dependent data

If data backups retain wrapped DEKs under KEK `v6`, live systems using `v7` alone does not permit destroying `v6`. Inventory versions, retention, and provider restore mechanisms.

Backups/failover for non-exportable keys must use boundary-approved mechanisms. Never force raw material export to build a "DR" file and claim non-exportability stayed intact.

Post-restore, never auto-re-enable a KEK restricted or compromised after snapshot time. Usage states must reconcile against current authoritative sources and recovery goals.

### 11.2. Destroying a KEK can lose data across many objects

Prior to destruction, verify dependent wrapped DEKs, backups, archives, and consumers. Never treat zero recent requests as proof no readable data remains.

Conversely, if any KEK or DEK copy can still open data, deleting a live resource does not prove cryptographic erasure covered every copy. Keep conclusions accurately scoped.

## 12. Failure behavior, quotas, and audits

### 12.1. Failures must never drop down to raw keys

| Failure | Behavior to preserve |
| --- | --- |
| Wrap service unavailable | Never store plaintext DEKs alongside ciphertexts for later processing outside policy |
| Unwrap/integrity fails | Never accept blobs as raw DEKs or try unprotected modes |
| Unpermitted key reference | Never call arbitrary providers/URLs or switch tenant scope |
| Context mismatch | Reject; never drop context to retry decryption |
| KEK unusable per state | Never use another privileged identity to bypass gates |
| Partial migration failure | Keep explicit state/coverage; never delete ineligible source dependencies |

Availability must be engineered via timeouts, bounded retries, capacity, circuit breakers, and recovery—never hardcoded default KEKs. If systems queue incomplete tasks, queued data must still satisfy protection policies.

Apply quotas/rate limits to unwrap and rewrap to prevent abuse and exhaustion. KEK/DEK granularity or caching choices must rest on goals and risk—never open system-wide decryption permissions merely to cut policy resolution overhead.

### 12.2. Audits focus on decisions without material

A sample event may look like:

```json
{
  "event": "DEK_REWRAP_COMPLETED",
  "operationRef": "approved-migration-operation",
  "scopeRef": "controlled-tenant-scope",
  "sourceKekRef": "report-kek-v6",
  "destinationKekRef": "report-kek-v7",
  "envelopeRevision": 12,
  "profileRevision": "report-wrap-profile-1"
}
```

This is an illustrative observability schema, not an executed operation. Audits need no raw KEKs, plaintext DEKs, or full reports. Context also needs data minimization since providers may log it unencrypted.

Separate outcomes: provider wrap/unwrap succeeded, authorization denied, envelope commit succeeded, and migration coverage achieved. A successful cryptographic call followed by a failed DB update does not mean the record migrated.

## 13. Verifiable security requirements set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-KEK-01 | KEKs have approved purpose, owner, environment, scope, and profile; never share material ad-hoc with DEKs/signing keys | Hierarchy inventory and provisioning paths |
| SR-KEK-02 | KEKs protected outside storage/ciphertext read rights per threat model | Storage/KMS permission matrix and backup-only-cannot-unwrap cases |
| SR-KEK-03 | Wrap/unwrap uses schemes/providers with proper confidentiality and integrity, format/parameters locked | Config, test vectors, and tampered wrapped blob cases |
| SR-KEK-04 | Key selection bounded by registry and expected tenant/purpose; metadata never acts as authority | Unknown key reference, wrong environment, and wrong tenant cases |
| SR-KEK-05 | Metadata/context binding and data AEAD protect exact resources per design | Swapped wrapped DEK/envelope across reports/tenants cases |
| SR-KEK-06 | Wrap, unwrap, rewrap, policy, and destroy rights granted least-privilege per operation | IAM matrix and out-of-scope worker/actor cases |
| SR-KEK-07 | Rotation, rewrap, and DEK rotation have distinct gates/outcomes; never report one as completing another | Change records and actual envelope/data reconciliation |
| SR-KEK-08 | Migrations preserve reference/blob/context consistency and concurrency controls | Partial failure, retry, and CAS/transaction cases |
| SR-KEK-09 | Compromise responses assess raw material, usage rights, and historical copies; never treat rewrap as recalling exposed DEKs | Incident drills and matching re-key decisions |
| SR-KEK-10 | Revocation objectives account for DEK caches, workers, and effective windows | Warm DEK cache cases during KEK permission changes |
| SR-KEK-11 | Backup/restore and KEK destruction gates reconcile surviving data dependencies | Historical restores and still-dependent key checks |
| SR-KEK-12 | Provider/context/profile errors never fall back to raw keys, downgrades, or skipped verification | Controlled fault injection and state readback |
| SR-KEK-13 | Telemetry sufficiently links operations/key versions/minimized context without key material | Log, provider audit, and middleware capture checks |

Requirements must bind to real profiles. When using context-less AES-KW primitives, SR-KEK-05 must state the remaining binding/authorization layers; never let a JSON `context` field pretend AAD exists.

Targets for cryptoperiods, cache TTLs, revocation windows, and migration deadlines must be locked down by risk/operations owners. Words like "rotate regularly" or "delete old keys early" yield unsafe criteria when historical data still depends on them.

## 14. Verification evidence design

This section describes how to verify a product implementation; it does not claim tests below ran in this lesson.

### 14.1. Test case matrix

| Case | Scenario | Expectation |
| --- | --- | --- |
| E1 | Properly authorized actor writes/reads report | Wrap/unwrap and data AEAD succeed; storage holds no raw keys |
| E2 | Identity reading database/backups only | Cannot invoke KEK or open plaintext DEKs |
| E3 | Alter wrapped DEK bytes or supply wrong KEK | Unwrap/integrity fails; zero fallback |
| E4 | Swap tenant A envelope onto tenant B | Blocked by matching policy/context/binding |
| E5 | Replace key reference with out-of-registry resource | Never calls arbitrary resources or expands scope |
| E6 | Drop or alter context when required by API | Cannot unwrap via context-less retry |
| E7 | Rewrap v6→v7 keeping DEK per plan | Data ciphertext still reads cleanly; metadata and wrapped output match target |
| E8 | Provider succeeds yet envelope commit fails | Never marks record migrated; clean retry/reconciliation |
| E9 | Concurrent writes during migration | Never overwrites new envelope using stale-revision result |
| E10 | Disable KEK rights while processes cache DEKs | Matches revocation/cache policy window; never falsely promises instant cutoff |
| E11 | Old backups hold wrapped DEKs under legacy KEK | Dependency preserved until gates pass or retention ends |
| E12 | KMS/provider unavailable or quota denied | Never stores raw DEK/KEK or uses fallback keys |

For the Java example, test wrap/unwrap with valid pairs, malformed lengths, flipped bytes, and mismatched KEKs. Those cases test the helper's primitive/profile rather than replacing service-level authorization/context checks.

### 14.2. Proving permission boundaries, not just round-trips

Wrapping then unwrapping with the same KEK is merely the happy path. Test unauthorized unwrap identities, cross-scope keys, and swapped metadata to verify hierarchy goals.

Where the data layer has AAD, observe the exact cause and gate when swapping reports. Never claim "wrapping bound the tenant" when only data AEAD caught the tamper; the system may satisfy overall goals yet evidence must credit the right layer.

Similarly, if the provider rejects via IAM/context, record that explicitly. Independent layers complement each other, yet one generic failure does not prove all layers are configured accurately.

### 14.3. Reconcile migrations against stored state

Post-batch-rewrap, verify envelope counts still on source versions, at destination, failed, and dependent data snapshots. Never count only API calls or processed messages.

Verify whether data ciphertexts/DEKs changed per plan. For DEK-preserving rewraps, never claim DEK compromise was remediated. For true DEK rotation, prove data re-encrypted and operations/metadata stayed aligned.

### 14.4. Failure tests must check for secret leaks

Use test data/keys in authorized environments to inspect logs, traces, temp queues, and error handling. Never print production keys to files or consoles just for comparison.

If an API returns plaintext DEKs, middleware must redact before tracing. On unwrap failures, external responses must never echo full envelopes or key material details for "easy debugging."

### 14.5. Caches and restores require dedicated drills

Revocation cases must test running workloads, not merely fresh cache-empty instances. Restore cases must reconcile current key states and test historical decrypt-only where that is the goal.

If data schemes rely on rollback-prone nonces/counters, restoring KEKs/DEKs alone does not prove safety for continued writes. New-write gates require uniqueness plans or fresh keys/states per profile.

## 15. Assumptions to discard

**"A KEK is just a bigger DEK."** Roles and usage permissions differ. KEKs protect key material; business data has its own protection layer.

**"Having wrapped DEKs in the database means secrets are access-separated."** Prove database readers lack and cannot obtain unwrap rights or raw KEKs.

**"All key wrapping automatically includes tenant AAD."** Check the exact scheme/API. Metadata placed next to a blob is not automatically authenticated.

**"Switching aliases means old data uses the new key."** Aliases affect key choice for subsequent operations, without migrating existing envelopes.

**"Rewrapping fixes a compromised DEK."** If the same DEK stays, stolen material stays identical. Assess re-keying and related data copies.

**"Disabling a KEK makes every process forget DEKs immediately."** Already-issued raw keys/caches can continue operating within architectural bounds.

**"KMS holds the KEK so report permissions aren't needed."** KMS policies do not substitute for application actor–tenant–object authorization.

**"Zero traffic on an old KEK means we can delete it."** Rarely accessed archives or backups may need that key version for years per data policy.

## 16. Practice exercise

A platform uses one shared KEK across all tenants, stores the `current` alias beside wrapped DEKs, and grants migration workers permission to decrypt/re-encrypt every key. Developers just switched the alias and announced all data keys rotated. Read workloads also cache plaintext DEKs for hours.

Propose a replacement design:

1. Define an appropriate hierarchy, granularity, and blast radius per KEK.
2. Lock down envelopes, logical versions, and expected context; state which source is authoritative on read.
3. Separate wrap, unwrap, and source–destination rewrap permissions without granting workers a global cryptographic oracle.
4. Distinguish alias switches, rewraps, and DEK rotations; write coverage/commit gates for the chosen plan.
5. Specify revocation windows accounting for caches and old backups.
6. Write three acceptance cases proving tenant isolation, zero raw-key fallback, and no destruction of KEKs with active dependencies.

Results must demonstrate which risks the key-protection layer reduces and where controls execute. KEKs deliver value when hierarchies, wrap/unwrap permissions, data bindings, and lifecycles are governed as one unified contract rather than just adding another key to configuration.
