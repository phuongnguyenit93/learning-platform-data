# Do Not Use Obsolete Algorithms

## 1. Requirements Do Not Stop at Deleting an Algorithm Name

A system may already use modern algorithms in main features while still generating new data with an old profile in background jobs, accepting weak cipher suites on auxiliary hosts, or falling back when partners are incompatible. Therefore, "do not use obsolete algorithms" must be a requirement on **effective behavior**, not merely source-code search results.

Requirements must answer:

- Which algorithms, configurations, or protocols are no longer allowed for the purpose under consideration?
- Is creating new protection prohibited, or are reading and verifying historical data also prohibited?
- To which applications, TLS endpoints, key managers, admin tools, and backups does this apply?
- Are controlled exceptions allowed, who approves them, and when do they expire?
- When no compliant option remains, how must the system fail?
- How is old data migrated and verified before disabling read capability?

An insufficiently clear requirement:

> Do not use DES, MD5, and SHA-1.

A more actionable phrasing:

> Every operation creating new ciphertext, MACs, signatures, or password verifiers must use a profile approved for that exact purpose. Profiles retired from new creation must not be selected from configuration, input metadata, or fallback paths. Reading historical data, if still required, must pass through an approved migration scope and timeframe.

Algorithm and key length transition guidance is one basis for building policies. For example, [NIST SP 800-131A Rev. 2](https://csrc.nist.gov/pubs/sp/800/131/a/r2/final) covers transitioning to stronger algorithms and keys. In actual application, check revisions, status, and update notices current at decision time rather than treating a list in an old document as immutable policy.

## 2. Classify the Problem Properly Before Changing Anything

### 2.1. Weak Algorithms, Misconfigurations, and Buggy Implementations Differ

| Issue type | Example | Primary remediation |
| --- | --- | --- |
| Algorithm no longer fit for purpose | Hash with collision issues used for new signatures | Switch profiles and manage affected data/signatures |
| Key length insufficient per policy | Asymmetric key below approved threshold | Generate compliant keys and migrate dependencies |
| Unsuitable mode or construction | Encrypting records with ECB or lacking authentication | Fix construction and data format |
| Misused parameters | Repeated nonces under same AEAD key | Fix allocation mechanism, keys, and assess affected data |
| Obsolete protocol or config set | Connections still accept retired TLS versions | Fix protocol policy across all connection paths |
| Unmaintained implementation or version | Provider with vulnerabilities or end-of-support | Upgrade/replace implementation; verify configuration and compatibility |

Do not lump everything into "the algorithm is broken." A standard primitive can be misused; a mathematically unbroken algorithm can still fail system policy, security strength, or protection lifetime requirements.

Conversely, upgrading a library does not automatically convert all old ciphertexts or replace weak keys generated earlier. Identify which layer changed and which assets still depend on old mechanisms.

### 2.2. Newer Names or Larger Bit Counts Guarantee Nothing on Their Own

A larger key cannot compensate for wrong modes, repeated nonces, missing authentication, or hard-coded secrets. Changing `SHA-1` to `SHA-256` also does not turn a single-round hash into a suitable password storage mechanism.

AES is not deemed obsolete simply because an AES-ECB configuration fails record-protection requirements. CBC does not provide AEAD properties on its own; if using a construction with CBC inside an approved protocol, evaluate the full construction rather than inferring from one keyword.

Therefore, the policy unit should be a purpose-specific profile covering algorithm, mode, parameters, keys, implementation, and usage limits. An algorithm-name denylist supports only part of the control.

## 3. Typical Cases and Scope of Conclusions

### 3.1. MD5 and SHA-1 in Collision-Resistance-Dependent Purposes

If a signature or integrity-protection mechanism requires collision resistance, using a hash with practical collisions is a major issue. [RFC 6151](https://www.rfc-editor.org/rfc/rfc6151.html) explains why MD5 is no longer suitable where collision resistance is needed and distinguishes usage contexts, including HMAC-MD5.

Do not equate collision attacks with recovering any original password or message. For password verifiers using fast MD5, offline guessing risks also stem from extremely low computation cost and purpose mismatch, without needing to rely on a collision attack to be problematic.

NIST has also published guidance to transition away from SHA-1 for security protection; see [NIST Retires SHA-1 Cryptographic Algorithm](https://www.nist.gov/news-events/news/2022/12/nist-retires-sha-1-cryptographic-algorithm). Transition records must match current purposes and policies rather than assuming every SHA-1 reference at every layer carries identical risk or semantics.

An organization may prohibit creating any new profiles containing SHA-1 within product scope under its own policy. That decision must be documented accurately as a scoped policy rather than presented as proof that every SHA-1 construction breaks in the same way.

### 3.2. DES and TDEA/3DES

Do not choose DES or TDEA for creating new protection in modern applications merely because old devices still support them. One example clearly distinguishing operations is [NIST's notice on withdrawing SP 800-67 Rev. 2](https://csrc.nist.gov/news/2023/nist-to-withdraw-sp-800-67-rev-2): under the stated roadmap, TDEA must not be used to apply new protection after December 31, 2023, while operations handling previously protected data are distinguished separately.

This is not license to open arbitrary TDEA decryption on every API. Historical needs must have defined data sources, access permissions, timeframes, and controls. Nor should old keys be destroyed immediately before handling data still requiring retention and in-scope backups.

### 3.3. RC4 and Legacy TLS Versions

[RFC 7465](https://www.rfc-editor.org/rfc/rfc7465.html) prohibits negotiating RC4 cipher suites in TLS. [RFC 8996](https://www.rfc-editor.org/rfc/rfc8996.html) formally deprecates TLS 1.0 and TLS 1.1. These are protocol-layer decisions requiring enforcement across relevant clients and servers, not just inside application data-encryption functions.

An HTTPS endpoint with a valid certificate does not prove it accepts only compliant protocol and cipher profiles. Inspect effective configurations and actual connections across exact hosts, ports, listeners, and delivery paths.

The examples above are not an exhaustive list of all obsolete mechanisms. The system's applicable catalog must have an owner, reference sources, versions, and an update process when changes occur.

## 4. Separating New Creation, Historical Reading, and Full Retirement

A single "allowed" status usually falls short. Permissions must be defined by operation type:

| Illustrative profile status | Create new protection | Read/decrypt/verify history | Conditions |
| --- | --- | --- | --- |
| Current | Permitted within exact scope | Permitted within exact scope | Complete keys, parameters, and implementation |
| Legacy read only | No | Bounded | Clear data source, permissions, and transition plan |
| Retirement scheduled | No new usage after finalized milestone | Only until retirement conditions met | Has owner and tracks remaining data volume |
| Retired | No | Not via normal operational paths | Special recovery, if any, follows separate procedure |
| Unknown/unapproved | No | Never auto-try a default | Record failure and handle per policy |

Status names may differ across organizations. Crucially, applications must not equate "still decryptable" with "permitted for new encryption." Retaining a historical read adapter must never expose a legacy encoder inside the same API.

An illustrative requirement:

> After milestone T0, profile `report-envelope-v1` must not create new ciphertexts. This profile may only be read inside authorized migration jobs on eligible datasets. All new writes and migrated data must use `report-aead-v2`. Failures in v2 must never trigger fallback to v1.

Milestone T0 must become a concrete timestamp with timezone in real plans. Never use a client-declared `createdAt` value to decide whether data qualifies for legacy reading; eligibility must rely on trusted metadata and data sources per design.

## 5. Inventorying Where Old Mechanisms Can Still Exist

### 5.1. Scope Is Broader Than the Primary Repository

| Area | Examples to inventory |
| --- | --- |
| Application | Ciphers, signatures, MACs, hashes, password encoders, and token formats |
| Runtime configuration | Providers, transformation aliases, dynamic policies, and environment variables |
| Connection channels | Public TLS, outbound HTTP, databases, brokers, email, and management |
| Background jobs | Batches, exports, imports, retries, replays, and old migration jobs |
| Key infrastructure | KMS/HSM policies, key types, key sizes, purposes, and versions |
| Data | Envelope profiles, password verifiers, certificates, and stored signatures |
| Backup and DR | Snapshots, recovery keys, old images, and restore tools |
| Third parties | Partners supporting only old profiles or transitive libraries |

An auxiliary host or outbound client may retain weaker configs than the main host. An old deployed artifact may also still be running even though the current source branch was fixed.

Inventories should link mechanisms to purpose, service, owner, environment, release, keys, and datasets. Storing raw keys or plaintext is unnecessary to establish that linkage.

### 5.2. String Searches Are a Starting Point, Not a Conclusion

Searching source code for `MD5`, `SHA1`, `DESede`, or `RC4` can surface notable spots. Yet a string could belong to rejection tests, historical read adapters, or non-security uses. Classify by execution path.

Conversely, finding no strings does not prove cleanliness: algorithm names may come from configs, be selected via aliases or provider defaults, sit inside dependencies, or execute in out-of-process infrastructure.

Completion requirements must link source/config evidence to deployed environments and live data. Do not substitute a context-free keyword scan report for scope assessment.

### 5.3. Knowing What Is Unknown

If a ciphertext set's profile is undetermined, log that as a gap and locate metadata sources, owners, or data-creating tools. Never assume it uses a modern mechanism merely because the field is named `encrypted_value`.

Also never brute-try a series of algorithms on production ciphertext to guess formats via errors. Use scoped surveys with proper permissions and resource limits, especially since legacy adapters have differing error-handling paths.

## 6. Blocking New Usage with an Effective Allowlist

### 6.1. Profile-Selecting Inputs Must Be Controlled

An envelope may hold `profileId` and `keyId` to assist reading data. Those fields are not license for senders to pick any transformation or key.

Designs should map IDs against a server-managed registry, checking purpose, operation, and current status. Never pass strings straight from requests into APIs like `Cipher.getInstance()` or `Signature.getInstance()`.

Illustrative policy example:

```yaml
purpose: report_note_storage
newProtectionProfiles:
  - report-aead-v2
historicalReadProfiles:
  - profileId: report-envelope-v1
    accessPath: authorized_migration_worker
    sourceScope: approved_legacy_dataset
    retirementPlanRef: report-crypto-migration-plan-A
onUnknownProfile: reject
onCurrentProfileFailure: fail_without_downgrade
```

This describes policy intent, not an executable module configuration. References to datasets, worker permissions, and retirement must be resolved in real designs.

### 6.2. No Fallback Due to Configuration or Authentication Errors

Paths to prevent:

```text
Current provider missing   -> try an old cipher.
AEAD tag mismatch          -> try reading as legacy format.
Partner lacks TLS support  -> send over HTTP.
Password profile fails     -> try fast unsalted hash.
Cannot fetch new key       -> use hard-coded fallback key.
```

Each path above alters security assumptions in exchange for a seemingly successful result. Requirements should state which errors halt operations, which may retry within the same profile, and which conditions require authorized intervention.

If multiple equivalent profiles are supported for one purpose, the selection set and choice logic must be pre-approved. "No weaker fallback" does not forbid valid redundancy; it forbids silently expanding down to out-of-policy mechanisms.

### 6.3. Separate Legacy Read Permissions from Legacy Write Permissions

A migration service account may need historical decryption without needing permission to create new legacy data. Key managers, adapter APIs, and application policies should reflect that separation when platforms support it.

Do not rely on comments like "for migration only" if code still exposes a legacy encrypt method callable by normal business flows. Access scopes, call graphs, and tests must reflect the restriction.

## 7. Java Example: Do Not Rely on Defaults or Mere Availability

### 7.1. Implementation Presence Does Not Mean Permission to Use

A JDK or provider may support legacy mechanisms for compatibility. `getInstance()` succeeding indicates only that an implementation exists, not product approval.

Additionally, a call naming only the algorithm may rely on provider default mode/padding. This contract is described in [Java SE 21 Cipher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html).

Avoid:

```java
// Does not adequately express the approved record-encryption profile.
Cipher cipher = Cipher.getInstance("AES");
```

An excerpt showing explicit selection of the current profile:

```java
import java.security.GeneralSecurityException;
import java.security.Provider;
import java.util.Objects;
import javax.crypto.Cipher;

public final class CurrentEncryptionFactory {
    private static final String CURRENT_PROFILE = "report-aead-v2";

    private CurrentEncryptionFactory() {
    }

    public static Cipher create(String profileId, Provider approvedProvider)
            throws GeneralSecurityException {
        Objects.requireNonNull(approvedProvider, "approvedProvider");
        if (!CURRENT_PROFILE.equals(profileId)) {
            throw new GeneralSecurityException(
                    "Profile is not allowed for new encryption");
        }
        return Cipher.getInstance(
                "AES/GCM/NoPadding", approvedProvider);
    }
}
```

This example illustrates only selecting a transformation for one purpose. It does not initialize keys, nonces, or AAD, nor complete an encryption. Provider, key size, key permissions, unique nonces, tags, and usage budgets must be guaranteed by profiles and related infrastructure.

Errors from `getInstance()` propagate down the error path rather than being caught to switch to DES, CBC, or out-of-policy plaintext. Historical read adapters do not belong inside this new-encryption factory.

### 7.2. Security Properties Have Specific Scopes

Java has algorithm-restriction mechanisms for TLS and certificate processing, yet a security property must not be treated as a universal allowlist for all cryptographic calls in an application.

For instance, `jdk.tls.disabledAlgorithms` applies to JSSE's TLS/DTLS negotiation within the documented scope. It does not prove all data storage functions, password encoders, or manual signature calls in the business layer are blocked under the same list. See [Oracle JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html).

Never edit runtime config to re-enable a blocked protocol or cipher just to stop an old integration from erroring, unless under an approved, scoped exception decision. At the same time, never rely on default values remembered from another JDK version; read the effective configuration of the real environment.

## 8. Migrating Encrypted Data: Preserving Data and Integrity

### 8.1. Prepare Before Migrating

For record sets using old profiles, plans must specify eligible sources, read permissions, old keys, target profile, envelope schema, and error handling. Data statistics, appropriate backups, and recoverability are required prior to bulk changes.

A conceptual flow:

```text
Select legacy record belonging to approved dataset
    -> verify version and metadata per legacy read profile
    -> decrypt with authorized adapter
    -> validate data within legacy source's capability
    -> encrypt with new profile, appropriate key and nonce
    -> write new envelope atomically if record version unchanged
    -> record progress; do not log plaintext
```

Never update `profileId` alone to v2 while leaving v1 ciphertext. Metadata and data must match in the same conversion step.

### 8.2. Unauthenticated Legacy Data Cannot Have Trust "Retroactively Upgraded"

If the old mechanism did not authenticate ciphertext, successful decryption does not prove data was never altered. Re-encrypting with AEAD protects the ingested copy from migration onward, without proving prior history.

Evaluate additional trusted sources, backups, signatures, or appropriate business checks. Suspicious data may need quarantine for handling rather than automatically entering the new profile and getting labeled fully pre-authenticated.

### 8.3. Prevent Overwrites and Support Resumption After Failure

Migration jobs should use version conditions or equivalent mechanisms so they do not overwrite newer user edits. If a record changed, reread or handle per policy; never force old copies onto newer ones.

Progress tracking must show which records converted and which need retries, without holding plaintext or raw keys. Reruns must never corrupt migrated envelopes or recreate legacy protection.

Migration rate limits and concurrency must account for KMS, databases, and key usage budgets. Millions of new encryptions still must obey nonce and usage budget rules; no exemption because it is an internal job.

### 8.4. Key Rewrapping Differs from Data Re-Encryption

In envelope encryption, changing a KEK and rewrapping DEKs changes the key-protection layer without changing the algorithm/mode encrypting payloads. If the goal is eliminating an obsolete payload profile, rewrapping keys alone may not suffice.

Conversely, re-encrypting payloads does not fix all KMS access permission or compromised-key issues. Records must show which layer needed replacement and what evidence proves that layer transitioned.

## 9. Password Verifiers and Signatures Require Dedicated Strategies

### 9.1. Do Not "Change Algorithm" on Password Hashes via Metadata Alone

For legacy verifiers, one cannot take an old hash, swap the algorithm label or add salt, and treat it as a fresh verifier computed directly from the password. When a user supplies a password and verifies accurately under an allowed legacy flow, the system can create a new verifier using the current password hashing profile with a new salt.

Dormant accounts need appropriate expiration or reset policies if old verification paths must retire. Never keep weak verifiers indefinitely merely so migration metrics show zero disrupted accounts.

Verifier upgrade strategies are presented in [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#upgrading-legacy-hashes). Conversions must preserve exact algorithms, salts, costs, and credential versions while preventing races with password changes/resets.

### 9.2. Old Signatures Do Not Become New Signatures by Changing OIDs or Hash Names

Signatures bind to the message bytes, algorithm, and key used. One cannot change a SHA-1 label to SHA-256 and expect historical signatures to hold meaning like newly generated profile-compliant signatures.

Needs to verify historical documents must evaluate timestamps, trust anchors, certificates, and related archive evidence per policy. Mathematical verification matching does not resolve all risks from algorithms or keys no longer trusted.

If regenerating a current signature or new attestation over old data, record it explicitly as a new event with corresponding principal and provenance. Never lose the original or present it as proof that the old signature remains secure.

## 10. Removing Old Mechanisms from Live Connections

### 10.1. Check Both Inbound and Outbound

A platform may block legacy TLS at its public gateway while still using weak connections to databases, brokers, or partners. Inventory hops and TLS termination points to avoid mistaking a perimeter measurement for an end-to-end guarantee.

Profiles must specify protocol versions, ciphers, key-exchange groups, signature algorithms, or relevant components per protocol used. Do not check only protocol names while ignoring other configuration constraints.

When a partner is incompatible, resolve via upgrades, integration architecture changes, or scoped exceptions. Never reopen weak profiles across all platform hosts and clients for one case.

### 10.2. Verify Negotiation, Not Just Config Files

A config line can be overridden, inapplicable to the target listener, or un-reloaded. Evidence must include live connections with allowed selections and attempts rejecting banned mechanisms.

A single failed handshake is insufficient to prove weak profiles are blocked: DNS, trust, firewalls, or downed servers can also cause failures. Valid positive cases, endpoint info, and observed reasons are needed for accurate assessment.

Never test systems outside authorized scope. Tests must be designed not to open data paths or alter configurations merely to accommodate measurement tools.

## 11. Milestone-Based Transition and Completion Criteria

An illustrative plan may include:

| Milestone | Outcome to achieve |
| --- | --- |
| T0: finalize policy | Owner, replacement profile, and scope approved |
| T1: halt new creation | All new write/sign paths stop using old profile; telemetry detects violations |
| T2: migrate data | Datasets migrated, errors handled, and new data verified |
| T3: verify recovery | Restores and recovery tools do not recreate out-of-policy weak dependencies |
| T4: retire routine reads | Old adapters, key permissions, and integration paths retired per finalized criteria |

This is an illustrative order, not a universal standard timeline. Under urgent risk, some flows may need immediate shutdown; when data requires long retention, historical read paths may need an approved isolated environment for a set duration.

### 11.1. Rollbacks Must Never Silently Recreate Weak Data

Old rolled-back code might not understand new envelopes or might resume writing v1. Plans must specify minimum application versions, capability checks, and read-only or write-block conditions if runtimes fail policy.

Do not call migration complete if only the new runtime complies while DR tools still restore old images with permission to write retired profiles. Recovery is a real operational path that must remain in scope.

### 11.2. Old Keys Are Destroyed Only After Meeting Criteria

Before destroying or losing key usability, know which data and backups still depend on them. Cross-check retention policies, recoverability, and finalized historical read permissions.

Never retain key usage permissions broader than needed during wait periods, yet do not treat immediate key deletion as a shortcut for removing algorithms. Making data unreadable is a separate change needing proper goal-oriented management.

## 12. Verifiable Security Requirements Set

| Code | Illustrative requirement | Expected acceptance evidence |
| --- | --- | --- |
| OLD-CRYPTO-01 | Every cryptographic use case has purpose, profile, owner, and status per policy | Inventory linking source, config, infrastructure, and data |
| OLD-CRYPTO-02 | After new-creation halt milestone, old profiles never create new ciphertexts/MACs/signatures/verifiers | New write cases via APIs, batches, retries, and internal tools |
| OLD-CRYPTO-03 | Unknown or disallowed input profiles must be rejected | Envelopes/requests choosing out-of-catalog mechanisms |
| OLD-CRYPTO-04 | Current profile failures must never cause out-of-policy downgrades | Missing providers, key errors, tag errors, and compatibility errors |
| OLD-CRYPTO-05 | Historical reads occur only within exact scope, permissions, and timeframes | Regular users, migration workers, and out-of-scope datasets |
| OLD-CRYPTO-06 | Migrations keep metadata/body consistent and never overwrite newer versions | Mid-way failures, reruns, and update concurrency |
| OLD-CRYPTO-07 | In-scope connections never negotiate banned profiles | Positive and rejection cases at live endpoints |
| OLD-CRYPTO-08 | Backups/restores do not reopen write permissions with old mechanisms | Restore drills and recovery runtime checks |
| OLD-CRYPTO-09 | Key/adapter retirement has matching data and recovery evidence | Dataset, backup reconciliation, and retirement approvals |
| OLD-CRYPTO-10 | Exceptions have owners, scopes, expirations, and compensating controls | Effective config checks and expiration states |

An overarching requirement could be:

> Services create new protection solely using current profiles for the exact purpose. Obsolete profiles must never be selected via requests, arbitrary configuration, or fallbacks. Historical data read capability must have separated permissions, bounded sources, and attached retirement plans; all transitions preserve data and are verified along recovery paths.

## 13. Acceptance Plan and Evidence to Observe

The cases below form a verification plan for a hypothetical system, not a report already executed on a specific project.

| Case | Condition | Observed outcome required |
| --- | --- | --- |
| Valid new write | Current profile, right keys and parameters | Creates data with right profile and consistent envelope |
| Request write with old profile | Client/config selects historical-read-only profile | Rejected; no new legacy data created |
| Unknown profile | Metadata chooses an arbitrary name | Does not use defaults or try algorithms sequentially |
| Missing provider | Approved implementation absent | Controlled error, no fallback |
| Ciphertext authentication failure | Tag or context tampered | Does not retry as legacy and does not release plaintext |
| Legacy read in scope | Authorized worker, eligible record | Reads per policy and migrates to new profile |
| Legacy read out of scope | Regular user or ineligible dataset | Does not turn adapter into an arbitrary decryption service |
| Interrupted migration | Error before or during record update | No half-old, half-new envelopes |
| Rerun migration | Records already migrated or previously failed | Does not corrupt data; reliable progress tracking |
| Concurrent write | User edits record during migration | Does not overwrite newer version with old copy |
| Key rewrap only | KEK changed yet payload keeps old profile | Caught as failing payload-profile replacement goal |
| Weak TLS | Client offers only banned mechanisms | No negotiation; reason evidence and positive control case |
| Auxiliary hosts/paths | Beta, internal, or outbound in-scope endpoints | Policy consistent across approved scope |
| Restore | Restore backups and images per runbook | Retained data readable; no writes under retired profile |
| Expired exception | Reaches deadline or lacks valid approval | Never continues permitting indefinitely |
| Destroy key/adapter | Finalized retirement criteria | Does not lose still-required recoverability |

### 13.1. Do Not Check Only Error Codes

A request returning an error after already writing data with an old profile still violates the requirement. Inspect storage, envelopes, queues, and related side effects to prove banned operations did not happen.

Similarly, a migration job reporting success needs counts by profile, data reconciliation, and error status—not just a `"done"` log. Scan results cannot serve as proof data migrated if they check only profile labels.

### 13.2. Round-Trips Do Not Prove Security

A weak algorithm or wrong mode can still pass `decrypt(encrypt(P)) == P`. Test rejection of out-of-policy mechanisms, integrity, context binding, and key/nonce conditions of the target profile.

For legacy data, readability does not prove content carries trusted provenance. Migration evidence must clearly state trust limits of old sources and additional checks performed.

### 13.3. Accept by Environment and Release

A test on a developer laptop does not prove production providers, policy files, images, and listeners match. Records must bind results to releases, environments, endpoints, and data scope.

If module validation is required, verify the exact module/version and operating mode; a modern algorithm does not automatically make a runtime compliant. If no such requirement exists, never attach certification labels based on functional test results either.

## 14. Post-Transition Observability Without Exposing Data

Telemetry can record profile ID, purpose, operation type, allow/deny decision, and release. Do not log plaintext, raw keys, passwords, or verifiers merely to learn whether a legacy path is still called.

Useful metrics:

- New-creation operations using retired profiles, expected zero in scope.
- Record counts by profile and records of undetermined format.
- Legacy reads by worker or authorized path.
- Blocked fallback instances and configuration reasons.
- Connections rejected for out-of-policy profiles.
- Unexpired, overdue, or ownerless exceptions.

Denominators and coverage must be clear. "Saw no v1 in one day" does not prove no monthly jobs, backups, or auxiliary hosts still use it. Link telemetry to inventories and observation windows.

Do not put key IDs, arbitrary tenants, or ciphertexts into unbounded metric labels, as doing so inflates cardinality and exposes unnecessary metadata. Keep detailed evidence in locations with appropriate access controls.

## 15. Exceptions Must Have an Exit Path

An integration unable to upgrade immediately may require an authorized exception decision. Minimal records should contain:

| Component | Content to lock down |
| --- | --- |
| Reason | Which dependency is blocking the change? |
| Scope | Which services, endpoints, partners, datasets, and operations? |
| Risk | Which assets are affected and which protection assumptions degrade? |
| Compensating controls | Network isolation, data/permission limits, or dedicated transition environment |
| Owner | Who is accountable and who accepts the risk? |
| Expiration | Review milestone, expiration, and behavior upon expiration |
| Exit plan | Upgrade, replacement, or integration decommissioning steps |

Exceptions must never turn into globally re-enabling old mechanisms. A translation gateway can bound compatibility scope without making the legacy hop strong; honestly evaluate and protect that remaining weak boundary.

When signs of exploitation or key loss appear, prioritize responding by asset and impact scope. Swapping algorithms does not restore confidentiality to data that may already have been read, and swapping keys does not fix modes or nonces if root causes persist.

## 16. A Concise Requirements Record for Cryptographic Retirement

```text
Assets: protected data, credentials, and in-scope connections.
Threats: continued use of unsuitable profiles; downgrades;
         retaining unmanaged legacy dependencies; or losing data during migration.

Policy:
  - Every purpose uses an approved current profile.
  - New-creation and historical-read states are clearly separated.
  - Metadata never lets clients choose algorithms/keys arbitrarily.
  - No out-of-policy downgrade on error or incompatibility.

Transition:
  - Inventory exists across source/config/runtime/data/backups.
  - Migrations carry defined permissions, data sources, versions, and resource limits.
  - Never merely change labels or rewrap keys when payloads need re-encryption.
  - Restores and rollbacks never recreate out-of-policy weak writes.

Completion:
  - No new protection created using retired profiles within scope.
  - Data and recoverability verified per policy.
  - Old adapters/keys/exceptions handled per retirement criteria.
  - Runtime evidence and catalog-maintaining owner exist.
```

Not using obsolete algorithms is a process controlling how new protection is created, history is handled, and old dependencies are retired with evidence. When requirements tie to purpose, usage state, and recovery criteria, systems can elevate protection without merely masking a keyword or accidentally losing data that must be retained.
