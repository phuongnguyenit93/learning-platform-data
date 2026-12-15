# Detecting Ownerless Keys in a Key Inventory

## 1. What Is an Ownerless Key?

An **ownerless (unowned) key** is a cryptographic key existing in a system without an **identifiable, reachable, and authorized accountable owner** governing its purpose, lifecycle, access rights, and incident response.

In practice, keys remain active even after the team that created them disbands, the consuming app is decommissioned, or ownership metadata goes missing. This is a **governance failure**, even when key material stays protected inside a KMS or HSM.

For example, `payments-kek-v2` still unwraps DEKs for historical invoices, while its owner field sits blank because Payment Service moved to another team. If an operator deletes it "because nobody owns it," historical data becomes unreadable. If nobody takes responsibility, the key may linger past expiration, keep broad Unwrap grants, and go unrotated during an incident.

In the **Key inventory** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, detecting unowned keys links **cryptographic asset inventorying** to the **create → provision → store → use → rotate → revoke → destroy** lifecycle, spanning symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

**Lesson objective:** identify keys lacking clear accountability, distinguish types of missing ownership, gather sufficient investigative evidence, and **never automatically delete or disable a key merely for lacking an owner**.

### 1.1. Distinguishing Related Cases

| Term | Meaning | Handling Direction |
| --- | --- | --- |
| **Unowned key** | No valid owner exists in registry/policy | Locate and assign an accountable owner |
| **Unknown owner** | Metadata exists yet true responsibility cannot be verified | Reconcile service catalogs, directories, and usage evidence |
| **Inactive owner** | Assigned owner account/team is defunct | Execute approved ownership transfer |
| **Orphaned key** | No link to a confirmed owner/system, or owning system shut down | Inspect dependencies and historical decrypt/verify needs |
| **Stale ownership** | Owner exists yet attestation is outdated or inaccurate | Require ownership re-attestation |
| **Shared ownership ambiguous** | Multiple teams claim or disclaim accountability | Designate one accountable owner and clarify supporting roles |
| **Retired key with dependencies** | Stopped for new data, still needed for legacy data/signatures | Keep controlled historical access; never auto-delete |

**Unowned does not mean unused**, **unused does not mean safe to delete**, and **a name typed into a tag does not prove valid ownership**.

## 2. What Is a Key Owner Actually Accountable For?

An owner is not merely an email address pasted into metadata—it is a **governed accountability role** over a specific key.

A clear responsibility model includes:

| Role | Primary Responsibilities | Distinctions |
| --- | --- | --- |
| **Accountable key owner** | Final accountability for purpose, lifecycle, permissions, risk, transfer/destruction decisions | Prefer a durable team/unit with a named representative |
| **Technical custodian** | Operates KMS/HSM, configs, backups, monitoring, incident support | Manages hardware/platform without owning the underlying business data |
| **Application/service owner** | Explains which apps use the key, data types, and impact of changes | May not hold key-policy admin privileges |
| **Data owner** | Governs classification, retention, and data processing purposes | Authority over data does not automatically grant private-key access |
| **Security approver** | Approves sensitive changes or risk acceptance | Not necessarily the long-term operational owner |
| **Auditor** | Verifies accountability, changes, and evidence | Must stay independent from altering or deleting keys |

**Recommended design:** assign **one clear accountable owner** per critical key material/version, paired with a **custodian** and stakeholders where needed. When teams own keys, directory entries must link active contacts/on-call rotations and succession mechanisms.

### 2.1. Why Isn't a Service Account Always the Owner?

An IAM principal like `svc-payments-prod` may hold `Decrypt`. That reveals **who invokes the key**, not who holds authority to alter policies, approve rotations, or authorize deletion.

Similarly:

- The key *creator* may have left the company.
- Cloud account admins do not automatically own application data.
- A tag `team=core` may be obsolete.
- A public key or certificate subject identifies the certificate identity, not the person accountable for safeguarding the private key.

Never blindly copy `createdBy` or top IAM caller into the owner field.

### 2.2. At What Level Is Ownership Assigned?

Depending on architecture, track ownership across tiers:

~~~text
Organization / business unit
            |
        Service / tenant
            |
       Logical key ID / alias
            |
       Material version v1
            |
       Material version v2
            |
     Data / signature dependencies
~~~

Ownership on a **logical key** can inherit down to **material versions** under explicit rules. When an old version remains solely for historical decryption, v2's owner might change even after the alias moves to v3.

**Never merge versions carrying distinct states and dependencies into one single row** if doing so obscures auditing or destruction decisions.

## 3. Why Ownerless Keys Are Dangerous

| Risk Category | Manifestation |
| --- | --- |
| **Data confidentiality** | Nobody prunes Decrypt/Unwrap access; HMAC keys outlive lifetimes; old principals retain privileges |
| **Identity spoofing** | Private signing keys miss rotation/revocation; verifiers keep trusting stale public keys/certs |
| **Availability** | Keys get deleted while ciphertexts, encrypted DEKs, or backups still depend on them |
| **Lifecycle governance** | Nobody decides cryptoperiods, rotations, disables, revocations, or destruction |
| **IAM** | Nobody reviews key policies, cross-account grants, service principals, or break-glass paths |
| **Auditing** | Impossible to trace who approved creating, using, or modifying the key |
| **Incident response** | Slows identifying owners, consumers, impacted data, and decision-makers |
| **Compliance / governance** | Missing evidence of accountability, classification, and retention |
| **Cost / complexity** | Idle keys linger, yet careless cleanup risks breaking production |

Balance **two opposing hazards**: leaving an unowned key unprotected, versus accidentally deleting a key still protecting vital data. Detection workflows must prioritize **verifying dependencies and ownership**, never auto-deleting keys to tidy KPIs.

## 4. Inventory Scope: Which Keys Need Owners?

Not every transient byte in RAM warrants its own inventory row, yet **managed, long-lived, versioned, or data/identity-impacting keys** require explicit ownership.

| Asset Type | Where Owner Should Be Tracked | Nuances |
| --- | --- | --- |
| **KEK in KMS/HSM** | Key registry + data/service owner | One KEK can wrap many encrypted DEKs and tenants |
| **Long-lived DEK or archived ciphertexts** | Dataset/service/tenant registry metadata | Must trace encrypted DEKs, objects, and parent KEKs |
| **Private signing key** | Issuing service/entity + key custodian | Must also govern certificates, JWKS, trust stores, revocation |
| **Public verification key / certificate** | Identity management and verifier policies | Non-secret, yet requires trust-source and retention governance |
| **HMAC / PSK secret** | Issuing system owner and consumers | Every party holding the shared secret can forge MACs; govern distribution |
| **Managed RSA / ECDH key** | Consuming services and protocols | Distinguish key usage and retention lifetimes |
| **Secrets in vault / keystore** | Service owner + secret custodian | Confirm the secret is truly a cryptographic key, not generic config |
| **Recovery / backup keys** | Recovery system owner and security team | Often carry broad decryption power; require dual control |
| **TLS ephemeral session keys** | Library/protocol workflows and service owner (not per-session) | Govern RNG, retention, and policy rather than logging every session row |

**Pick the right granularity:** ephemeral keys minted millions of times do not need millions of owner records, while **static signing keys, KMS keys, long-lived DEKs/KEKs, HMAC secrets, and backup keys** need explicit lifecycle ownership.

## 5. Data Sources for Discovering Ownership

Reliable discovery **correlates multiple sources** instead of trusting tags from one system.

| Source | Metadata Available | Limitations |
| --- | --- | --- |
| **KMS API / key metadata** | Key ID, algorithm, usage, origin, creation date, enabled state, aliases/tags, policy | Tags may be blank/wrong; state omits external consumers |
| **HSM inventory** | Key handle/label, slot, purpose, non-exportable policy, creator/custodian | Business identities rarely live inside HSMs |
| **Secret manager / vault** | Secret path, metadata version, tags, ACLs, service refs | Not every secret is a key; one entry may bundle multiple values |
| **PKI / certificate manager** | Cert ID, subject, issuer, expiry, key ref, renewal flow | Subject DN does not verify accountable private-key owner |
| **Service catalog / CMDB** | Service ID, owner team, criticality, lifecycle, environment | Can lag updates or lack key links |
| **IAM / directory** | Whether team/principal exists and is active, roles, permissions | Key-usage permission does not mean owner |
| **Audit logs** | Recent Encrypt/Decrypt/Sign/Unwrap callers and workloads | Insufficient proof of ownership; silent logs never prove unused |
| **IaC / deployment metadata** | Which apps declare/reference key resources | Declared config can diverge from long-running deployments |
| **Data catalog / backup inventory** | Datasets, encrypted DEKs, backups, retention dependencies | May omit offline stores or older archives |
| **Incident / change system** | Who approved create/rotate/revoke, rationale, contacts | Old tickets may not reflect current owners |

### 5.1. Asset Discovery and Least-Privilege Access

An inventory scanner should **read only required metadata** with read-only permissions—never needing `Decrypt`, `ExportKey`, or plaintext DEK reads. Separate duties:

- **Inventory collector:** `List/Describe/GetMetadata` and audit metadata reads.
- **Ownership resolver:** cross-references service catalogs, directories, and approval workflows.
- **Security reviewer:** inspects findings, evidence, and risk.
- **Key operator:** executes **approved** policy or state changes.

Where specialized APIs require broader access, tightly scope and independently audit them. **Never dump all private keys or DEKs onto a scanner host just to identify owners.**

### 5.2. Cover All Accounts, Regions, and Environments

An inventory scanning **one cloud account in one region** misses KMS keys, backups, and HSMs elsewhere. Maintain an explicit **scope manifest** covering accounts/projects/subscriptions, regions, tenants, environments, and providers.

Alongside discovered metadata, log **collection timestamp, scope coverage, and errors**: missing permissions in a region must report **`SCAN_INCOMPLETE`**, never "zero keys in that region."

## 6. Minimum Metadata to Evaluate Ownership

A key inventory record should capture at least:

| Group | Suggested Fields | Purpose |
| --- | --- | --- |
| **Identity** | `provider`, `accountId`, `region`, `keyId`, `materialVersion`, `alias` | Unique ID preventing collisions across identically named keys |
| **Classification** | `keyType`, `algorithm`, `keyUsage`, `purpose`, `environment`, `tenantScope` | Assess risk and policy |
| **Ownership** | `accountableTeamId`, `technicalCustodianId`, `serviceId`, `contactRoute` | Pin accountability and outreach channels |
| **Validation** | `ownerVerifiedAt`, `verifiedBy`, `evidenceRef`, `ownershipSource` | Track which evidence verified owner and when |
| **Lifecycle** | `createdAt`, `activatedAt`, `state`, `cryptoperiod`, `rotationDueAt` | Manage expiry, rotation, revocation |
| **Access** | `policyRef`, `allowedPrincipals`, `lastObservedUseAt` | Surface privileges and usage; never infer safety from last-used alone |
| **Dependencies** | `encryptedDekCount`, `datasetRefs`, `certificateRefs`, `backupRefs` | Prevent premature deletion while dependencies exist |
| **Scan** | `discoveredAt`, `lastSeenAt`, `scanScope`, `scanStatus` | Prove freshness and scan completeness |

Illustrative example **storing metadata only, zero key material**:

~~~yaml
# Internal convention example; not a mandatory KMS schema.
provider: managed-kms
accountId: prod-platform-01
region: ap-southeast-1
keyId: payments-kek
materialVersion: v2
algorithm: AES-256-KEY-WRAP
keyUsage: wrap-dek
environment: production
serviceId: payment-service
accountableTeamId: ""
technicalCustodianId: platform-security
state: RETIRED
createdAt: "2025-04-12T09:00:00Z"
ownerVerifiedAt: null
lastObservedUseAt: "2026-11-21T10:35:00Z"
encryptedDekCount: 1842
scanStatus: COMPLETE
~~~

**Conclusion from example:** the blank owner is a clear finding. Yet the key still protects **1,842 dependent encrypted DEKs** and saw recent usage—never conclude it is safe to delete.

### 6.1. Key ID and Version Identify the Key, Not the Owner

Friendly names like `payments-kek` can repoint on rotation, and identically named keys across two accounts remain distinct assets.

Identify keys by **`provider + account/tenant + location + keyId + materialVersion`** or an equivalent composite key. If a provider hides material versions, reflect the platform's true versioning semantics rather than inventing unverified versions.

## 7. Criteria for Detecting Ownerless Keys

Split findings into granular categories rather than one boolean flag:

| Finding Code | Condition | Example |
| --- | --- | --- |
| **MISSING_OWNER** | No valid accountable owner/team ID | Owner field null/blank |
| **UNKNOWN_OWNER** | Owner ID populated yet absent from directory/catalog | Tag `team=legacy-ops` was deleted |
| **INACTIVE_OWNER** | Owner/team inactive or lacks reachable contacts | Team disbanded |
| **OWNER_NOT_CONFIRMED** | No acceptance evidence or confirmation overdue | Newly added owner tag lacks approval |
| **STALE_OWNER_ATTESTATION** | Owner verification past policy window | Last confirmed years ago |
| **SERVICE_DECOMMISSIONED** | Bound service shut down while key persists | App retired, KEK grants still live |
| **AMBIGUOUS_OWNER** | Sources conflict on owner | KMS tag says `team-A`, CMDB says `team-B` |
| **INVENTORY_INCOMPLETE** | Scanner lacked access to confirm sources | HSM/region read permission error |
| **UNRESOLVED_DEPENDENCY** | Unclear what uses/depends on the key | Zero mapped refs despite active audit calls |

**Core point:** these codes are **investigation triggers**, never automated key-destruction commands.

### 7.1. Recommended Inspection Sequence

1. Normalize **key identity** to deduplicate records.
2. Check **scan completeness** and data freshness.
3. Verify **accountable owner** is non-null/non-blank.
4. Cross-check owner ID against the **directory/team registry**.
5. Confirm the owner/team is **active with live contact channels**.
6. Cross-check **service ID and service owner** in the service catalog.
7. Check **ownership attestation evidence** and verification date.
8. Reconcile **IAM usage, audits, IaC, and encrypted DEK/certificate dependencies**.
9. Emit findings with **evidence, confidence, severity, assignee, and SLA**.

A missing owner can receive *candidates* from the service catalog, yet never update the authoritative registry until an **authorized person formally accepts accountability**.

## 8. Automated Detection via Inventory Pipeline

~~~mermaid
flowchart TD
    K["KMS/HSM & secret metadata"] --> N["Normalize key inventory"]
    I["IAM & audit usage"] --> N
    C["Service catalog / team directory"] --> N
    D["Data catalog / encrypted DEK refs"] --> N
    N --> Q["Check coverage & data freshness"]
    Q --> R["Resolver: owner, service, custodian"]
    R --> F["Rule engine: missing/invalid/stale/ambiguous"]
    F --> S["Risk scoring + evidence"]
    S --> T["Finding / ticket / owner confirmation"]
    T --> V["Assign owner & verify dependencies"]
    V --> A["Update registry + audit + re-scan"]
~~~

The pipeline requires two properties:

- **Repeatable:** re-running on identical inputs never spawns duplicate tickets; key ID/version + finding type provides a natural idempotency key.
- **Evidence-based:** outputs cite exact sources, timestamps, missing attributes, conflicting values, and suggested next steps.

### 8.1. Separating Authoritative Sources from Heuristic Signals

For example, the **service catalog** defines service owners; **KMS tags** reflect creator/IaC hints; **audit logs** identify callers; **Git/IaC** identifies config authors.

Rank trust conventionally:

| Evidence | Value | What Never to Infer |
| --- | --- | --- |
| Workflow-attested owner | Confirmed accountability at attestation time | Owner stays active indefinitely if stale |
| Active service catalog entry | Strong owner candidate | Automatically proves app owns that exact key |
| KMS owner/team tag | Helpful lookup hint | Automatically fresh or approved |
| IAM principal with Decrypt/Sign | Shows usage exposure | Usage privilege equals ownership |
| Audit principal calling key recently | Live consumer worth contacting | Top caller is the accountable owner |
| IaC author / creator | Historical audit clue | Creator (or automation bot) still owns it |

When two authoritative sources disagree, emit **`AMBIGUOUS_OWNER`** for human resolution instead of blindly picking the newer timestamp.

## 9. Avoiding False Positives in Detection

Naive scanners flood teams with noisy alerts:

**Case 1: Newly created key.** Right after `GenerateKey`, provisioning metadata might still be landing. Allow a short **onboarding grace period** with a temporary workflow coordinator, while blocking production activation until ownership completes.

**Case 2: Retired key.** Zero new Encrypt/Sign calls are normal, while legacy Decrypt/Verify continues. Never call it "unused" just because last encryption was months ago.

**Case 3: Version inheriting ownership.** An older material version can inherit its logical key's owner provided inheritance rules are explicit, the owner consented, and version-specific fields remain intact.

**Case 4: Quiet recent audits.** Cold archives may be read quarterly, or logs may lack regional coverage. Never treat "zero calls in 30 days" as proof a key is unneeded.

**Case 5: Expired certificate.** Certificate expiry neither destroys the private key nor eliminates historical signature verification needs.

**Case 6: Non-prod test keys.** Still require owners and policies—just prioritized below sensitive production keys.

**Case 7: Shared service accounts.** Map back to the owning app and accountable team; never assign a robot email as owner merely because CI ran `GenerateKey`.

## 10. Risk Scoring to Prioritize Investigations

Not all ownerless keys carry equal urgency. A production key unwrapping thousands of DEKs beats an already-disabled test secret with zero consumers.

Illustrative scoring model (**not a mandatory standard**):

| Factor | Points |
| --- | ---: |
| Production or critical environment | +3 |
| Used for production Decrypt/Unwrap or Sign | +3 |
| Active dependent data, credentials, or consumers | +3 |
| Broad IAM, cross-account, or inappropriate public exposure | +2 |
| Recent usage in trusted audit logs | +2 |
| Nonexistent owner or disbanded team | +2 |
| Retired/disabled key with unverified dependencies | +1 |

Scores can **rank triage queues**—e.g., 10+ high priority, 5–9 medium, under 5 lower—calibrated to your organization. **Never use scores to trigger automatic disable or delete.**

### 10.1. Separate Severity from Evidence Confidence

- **Severity:** if unowned and misused or deleted, how severe is the blast radius?
- **Evidence confidence:** how complete, fresh, and verified is our evidence?

A key appearing to protect 10,000 records while the scanner lacks KMS policy read access has **high potential severity, low confidence**. Gather missing evidence first before taking destructive steps.

## 11. SQL: Finding Missing, Invalid, or Inactive Owners

Assume an inventory database with `key_asset`, `team_directory`, and `service_catalog`. `key_asset` holds metadata only—never plaintext key material.

~~~sql
-- Illustrative schema, PostgreSQL-flavored syntax.
CREATE TABLE team_directory (
    team_id VARCHAR(120) PRIMARY KEY,
    is_active BOOLEAN NOT NULL
);

CREATE TABLE service_catalog (
    service_id VARCHAR(120) PRIMARY KEY,
    owner_team_id VARCHAR(120),
    is_active BOOLEAN NOT NULL
);

CREATE TABLE key_asset (
    provider VARCHAR(50) NOT NULL,
    account_id VARCHAR(120) NOT NULL,
    region VARCHAR(80) NOT NULL,
    key_id VARCHAR(200) NOT NULL,
    material_version VARCHAR(80) NOT NULL,
    service_id VARCHAR(120),
    accountable_team_id VARCHAR(120),
    lifecycle_state VARCHAR(40) NOT NULL,
    environment VARCHAR(40) NOT NULL,
    last_seen_at TIMESTAMP NOT NULL,
    owner_verified_at TIMESTAMP,
    PRIMARY KEY (
        provider, account_id, region, key_id, material_version
    )
);
~~~

Query finding **missing, unknown, or inactive owners**:

~~~sql
SELECT
    k.provider, k.account_id, k.region,
    k.key_id, k.material_version, k.lifecycle_state,
    k.accountable_team_id, k.service_id,
    CASE
        WHEN k.accountable_team_id IS NULL
             OR TRIM(k.accountable_team_id) = ''
            THEN 'MISSING_OWNER'
        WHEN t.team_id IS NULL
            THEN 'UNKNOWN_OWNER'
        WHEN t.is_active = FALSE
            THEN 'INACTIVE_OWNER'
        ELSE 'VALID'
    END AS ownership_finding
FROM key_asset AS k
LEFT JOIN team_directory AS t
    ON t.team_id = k.accountable_team_id
WHERE k.lifecycle_state <> 'DESTROYED'
  AND (
      k.accountable_team_id IS NULL
      OR TRIM(k.accountable_team_id) = ''
      OR t.team_id IS NULL
      OR t.is_active = FALSE
  );
~~~

**Notes:**

- `LEFT JOIN` retains keys lacking matching directory entries.
- Checks both `NULL` and blank strings.
- Never treats a deleted team ID as valid just because a tag kept it.
- Keeps `RETIRED/REVOKED` keys in scope since they may still hold dependencies needing owner governance.
- Excludes `DESTROYED` only when destruction is evidenced; unverified destruction states stay flagged.

This query does not yet evaluate **owner attestation age, decommissioned services, stale scans, or IAM grants**—pair with dedicated checks.

### 11.1. Finding Decommissioned Services

~~~sql
SELECT k.key_id, k.material_version, k.service_id,
       s.owner_team_id AS candidate_team_id
FROM key_asset k
LEFT JOIN service_catalog s ON s.service_id = k.service_id
WHERE k.lifecycle_state <> 'DESTROYED'
  AND (
      k.service_id IS NULL
      OR s.service_id IS NULL
      OR s.is_active = FALSE
  );
~~~

`candidate_team_id` is **not a confirmed owner**. When a service is decommissioned, its former team can assist investigation, yet a new accountable owner or explicit disposition is required.

### 11.2. Never Let the Scanner Decide Deletion

SQL identifies **findings**, not whether deletion is safe. Deletion proposals must check **encrypted DEKs, ciphertexts, backups, certificate usage, retention, legal holds, IAM, and approvals**.

## 12. Java 17: Detecting Ownerless Keys from Inventory Metadata

This example demonstrates **SDK-independent metadata detection**. It never calls KMS, exports keys, or **mutates key states**—emitting findings only for authorized review.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class UnownedKeyDetector {

    enum Issue {
        MISSING_OWNER,
        UNKNOWN_OWNER,
        INACTIVE_OWNER,
        STALE_ATTESTATION,
        UNKNOWN_SERVICE,
        SERVICE_DECOMMISSIONED,
        INCOMPLETE_SCAN
    }

    record Team(String id, boolean active) {}

    record Service(String id, boolean active, String ownerTeamId) {}

    record KeyAsset(
        String keyId,
        String materialVersion,
        String environment,
        String lifecycleState,
        String accountableTeamId,
        String serviceId,
        Instant ownerVerifiedAt,
        boolean scanComplete
    ) {}

    record Finding(
        String keyRef,
        String priority,
        Set<Issue> issues
    ) {}

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    static List<Finding> detect(
        List<KeyAsset> assets,
        Map<String, Team> teams,
        Map<String, Service> services,
        Instant now
    ) {
        List<Finding> findings = new ArrayList<>();
        Instant verificationLimit = now.minus(Duration.ofDays(180));

        for (KeyAsset key : assets) {
            // Truly destroyed keys remain tracked only in audits/retention.
            if ("DESTROYED".equals(key.lifecycleState())) {
                continue;
            }

            EnumSet<Issue> issues = EnumSet.noneOf(Issue.class);

            if (!key.scanComplete()) {
                issues.add(Issue.INCOMPLETE_SCAN);
            }

            if (blank(key.accountableTeamId())) {
                issues.add(Issue.MISSING_OWNER);
            } else {
                Team owner = teams.get(key.accountableTeamId());
                if (owner == null) {
                    issues.add(Issue.UNKNOWN_OWNER);
                } else if (!owner.active()) {
                    issues.add(Issue.INACTIVE_OWNER);
                }
            }

            if (key.ownerVerifiedAt() == null
                    || key.ownerVerifiedAt()
                          .isBefore(verificationLimit)) {
                issues.add(Issue.STALE_ATTESTATION);
            }

            if (blank(key.serviceId())
                    || !services.containsKey(key.serviceId())) {
                issues.add(Issue.UNKNOWN_SERVICE);
            } else if (!services.get(key.serviceId()).active()) {
                issues.add(Issue.SERVICE_DECOMMISSIONED);
            }

            if (!issues.isEmpty()) {
                // Simplified queue prioritization only; true risk requires
                // usage and dependency context.
                boolean critical = "production".equalsIgnoreCase(
                    key.environment()
                ) && (
                    issues.contains(Issue.MISSING_OWNER)
                    || issues.contains(Issue.UNKNOWN_OWNER)
                    || issues.contains(Issue.INACTIVE_OWNER)
                );

                findings.add(new Finding(
                    key.keyId() + "/" + key.materialVersion(),
                    critical ? "HIGH_REVIEW" : "REVIEW",
                    Set.copyOf(issues)
                ));
            }
        }
        return findings;
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T02:00:00Z");

        Map<String, Team> teams = Map.of(
            "platform-security", new Team("platform-security", true),
            "legacy-payments", new Team("legacy-payments", false)
        );

        Map<String, Service> services = Map.of(
            "payment-service",
            new Service("payment-service", true, "platform-security"),
            "legacy-billing",
            new Service("legacy-billing", false, "legacy-payments")
        );

        List<KeyAsset> assets = List.of(
            new KeyAsset(
                "payments-kek", "v2", "production", "RETIRED",
                "", "legacy-billing", null, true
            ),
            new KeyAsset(
                "orders-signing", "v5", "production", "ACTIVE",
                "platform-security", "payment-service",
                now.minus(Duration.ofDays(30)), true
            )
        );

        for (Finding finding :
                detect(assets, teams, services, now)) {
            // Print IDs/metadata only; never print key material.
            System.out.println(finding);
        }
    }
}
~~~

### 12.1. What the Example Achieves

- Flags **blank, nonexistent, and inactive owners**.
- Checks **service lifecycles** to spot decommissioned services.
- Validates **owner attestation freshness** against an illustrative 180-day window.
- Separates **incomplete scans** from verified ownership conclusions.
- Produces **metadata findings** without calling Disable, Delete, or ExportKey.
- Retains **RETIRED** keys in scope because historical reads may still need them.

### 12.2. Example Limitations

- Keys sharing `keyId/version` across different accounts/regions collide in `keyRef`; production needs **fully qualified canonical identities**.
- **180 days** is illustrative; define review windows per risk policy.
- Omits **IAM entitlements, usage logs, dependency graphs, evidence confidence, approval workflows**, and real KMS SDK integration.
- Active services may still map to different owners; the detector flags findings rather than auto-assigning service owners onto keys.
- Never updates DB or KMS, so **it performs no remediation**.
- Assumes scanner and directory inputs are trustworthy; production must authenticate sources and verify freshness.

**Safety rule:** An ownerless-key detector should always remain a **read-only detector**, routing metadata/permission/state updates through audited, approved workflows.

## 13. From Finding to Verified Ownership

Spotting an ownerless key is step one. The goal is converting **an alert into evidenced, accountable ownership**, not merely filling a blank column.

### 13.1. Ownership Verification Workflow

~~~mermaid
flowchart TD
    F["Finding: key lacks valid owner"] --> E["Gather evidence & dependencies"]
    E --> C["Contact candidate service/data owners"]
    C --> D{"Owner accepts accountability?"}
    D -->|Yes| A["Review permissions, purpose, cryptoperiod"]
    A --> P["Approve ownership assignment/transfer"]
    P --> R["Update registry + contacts/on-call"]
    R --> V["Re-scan, store attestation and audit"]
    D -->|No| S["Escalate to security/risk owner"]
    S --> T["Temporary risk containment; restrict changes"]
    T --> E
~~~

A remediation ticket should establish:

1. **Which key?** Provider/account/region/key ID/material version, algorithm, environment.
2. **What purpose?** Encrypt, Decrypt, Sign, Unwrap, HMAC, key agreement, recovery.
3. **Which data/identities depend on it?** Encrypted DEKs, ciphertexts, certs, tokens, backups, calling apps.
4. **Who created and who uses it?** KMS audit/IaC/deployment proof—never blindly promoting creator/consumer to owner.
5. **Who accepts accountability?** Active team, named representative/on-call, and privilege scope.
6. **Which approvals?** New owner, security reviewer, and data owner where risk demands.
7. **Next re-attestation date?** Renewal schedule and escalation if unresponsive.

### 13.2. Never Auto-Assign an Inferred Candidate as Final Owner

If KMS tag says `team-A`, service catalog says `team-B`, and audit logs show `team-C` calling Decrypt, record `ownerCandidates` with separate evidence sources. Final assignment is a **verified governance decision**, unless an approved policy explicitly defines deterministic inheritance.

Illustrative event post-verification:

~~~json
{
  "eventType": "KEY_OWNER_ASSIGNED",
  "keyRef": "managed-kms/prod-platform-01/ap-southeast-1/payments-kek/v2",
  "previousOwner": null,
  "newAccountableTeamId": "payments-platform",
  "technicalCustodianId": "platform-security",
  "evidenceRefs": ["catalog-service-284", "change-9021"],
  "approvedBy": "security-review-workflow",
  "attestedAt": "2026-11-28T03:00:00Z",
  "verificationDueAt": "2027-02-28T03:00:00Z"
}
~~~

This is illustrative; real systems also log **actor identity, operation ID, revision, policy version**, and tamper-resistant audit records.

### 13.3. What If No Owner Can Be Found Immediately?

Place the key under **interim governance**:

- Mark `OWNER_UNRESOLVED`, active investigation status, and assign an authorized **risk coordinator**.
- Restrict high-risk changes (**policy edits, new grants, rotation, deletion**) per impact.
- Monitor **Decrypt/Sign/Unwrap** calls and active principals closely.
- Escalate with deadlines to higher asset owners (cloud account owner or business unit head).
- Never let the **temporary risk coordinator** silently become permanent owner on paper.
- Never auto-disable a KEK still protecting backups or retained datasets.

**Unresolved assets must not rot simply because someone watches the ticket.** Close out cleanly via confirmed owner, formal transfer, policy retirement/revocation, or dependency-cleared destruction.

## 14. Dependency Graph: Mandatory Gate Before Handling Orphan Keys

Deciding whether a key can retire or be destroyed requires knowing **what breaks when it disappears**.

~~~mermaid
flowchart TD
    O["Accountable owner / service"] --> K["KEK in KMS"]
    K --> D1["Encrypted DEK - dataset A"]
    K --> D2["Encrypted DEK - dataset B"]
    D1 --> C1["Ciphertext A & backup A"]
    D2 --> C2["Ciphertext B & archive B"]
    O --> S["Signing key in HSM"]
    S --> CERT["Certificate / public key"]
    CERT --> V1["Verifier service"]
    CERT --> V2["External partner"]
    S --> HIST["Historical signatures / documents"]
~~~

Arrows above show **dependencies or accountability**, not that KEKs encrypt dataset plaintext directly. KEKs protect DEKs; DEKs encrypt data via AES-GCM or equivalent schemes.

### 14.1. For KEKs

Determine:

- Which **encrypted DEKs** are wrapped under the KEK across datasets/tenants.
- Whether backups, archives, or DR regions still depend on it.
- Which apps call **Unwrap/Decrypt** and on what schedule.
- Whether a verified **rewrap** path to a new KEK exists.
- Whether restore drills succeed after moving to the new key path.

**KEK rotation** may need only rewrapping DEKs if DEKs stayed uncompromised and supported. **Destroying a KEK before rewrap** can permanently lock data.

### 14.2. For DEKs

Identify ciphertexts and AEAD metadata: **nonce/IV, authentication tag, AAD, key reference, backups**. Replacing a DEK normally requires **re-encrypting** data with a new DEK. Swapping the wrapping KEK never fixes a leaked plaintext DEK.

### 14.3. For Signing Keys

Locate:

- Who still invokes **Sign** on the private key.
- Which **verifiers/trust stores/JWKS** hold its public key/certificate.
- How long historical signatures, tokens, or documents require verification.
- How certificate expiry/revocation and time evidence are handled.
- Whether a new version is published and all verifiers updated.

**Destroying a private signing key does not stop public-key verification**, yet withdrawing trust and handling historical signatures must follow policy. Non-secret public keys still require **owners and trust governance**.

### 14.4. For HMAC/PSKs

HMAC/PSK secrets may be copied across multiple parties, each able to generate valid MACs. Inventory:

- Issuer and every consumer retaining the secret.
- Distribution channels, versions, and synchronized rotation schedules.
- Whether secrets sit inside vaults or hardcoded configs elsewhere.
- How to reject tags from compromised versions.

Never assume a single service seen in audit logs owns every copy of an HMAC key.

## 15. Playbook by Lifecycle State and Risk Tier

Prioritize and route findings based on **lifecycle state, permissions, dependencies, and evidence confidence**.

| Situation | First Action | What to Avoid |
| --- | --- | --- |
| **ACTIVE + unowned + heavy Decrypt/Sign** | Incident/risk review; trace consumers, IAM, and accountable owner | Sudden disable or deletion causing outages |
| **ACTIVE + inactive owner** | Execute ownership transfer via service catalog and approvals | Auto-assigning a robot account as owner |
| **RETIRED + remaining encrypted DEKs** | Confirm dependencies, assign new owner, plan rewrap/retention | Destroying before restore verification |
| **RETIRED + historical signatures** | Preserve public key/evidence; confirm historical verification policy | Immediately deleting certs/public keys |
| **REVOKED + owner gone** | Assign incident coordinator; verify KMS/trust blocks and copies | Assuming `REVOKED` guarantees safety everywhere |
| **PENDING_DELETION + unclear owner** | Pause deletion if provider allows and policy demands review | Marking `DESTROYED` before verification |
| **SUSPENDED + missing owner** | Investigate and preserve protective blocks | Resuming just to clear findings |
| **Evidenced DESTROYED key** | Retain audits/records per retention policy | False restoration or marking `ACTIVE` |
| **No usage seen yet scan lacked rights** | Fix scan permissions and collect evidence | Concluding unused and deleting |

### 15.1. Separate Reversible from Irreversible Actions

**Assigning owners, opening tickets, and tightening policies** are workflow-reversible. **Deleting/destroying** a private key or KEK is often irreversible. The harder it is to undo, the stricter the approvals, dependency evidence, and restore drills must be.

### 15.2. If Compromise Is Suspected

An ownerless finding can coincide with an active breach:

1. Isolate suspected compromised principals or block dangerous operations **in KMS/IAM**.
2. Determine material boundary: **exported/copied bytes** or **API abuse only**?
3. Generate secure replacement keys via approved CSPRNG/KMS/HSM.
4. Cut over data, verifiers, or consumers to the new key.
5. Propagate **revocation/trust updates** across dependent systems.
6. Investigate exposed historical data, signatures, and tokens.
7. Destroy key material per policy and evidence only after clearing dependencies.

**A copied private key cannot be "remotely wiped" on an attacker's machine** via KMS `DisableKey`. Revoke **trust** or rotate shared secrets across all relying systems.

## 16. Owners Across the Key Lifecycle: Govern from Day One

Waiting years to hunt for owners accumulates unowned debt. Embed ownership into **every lifecycle phase**:

~~~mermaid
flowchart LR
    G["Generate / Import"] --> P["Register owner + purpose"]
    P --> A["Activate after owner attestation"]
    A --> U["Use & monitor owner changes"]
    U --> R["Rotate; carry owner/version cleanly"]
    R --> T["Retire; keep owner for legacy dependencies"]
    T --> V["Revoke / incident response"]
    V --> D["Destroy with approval and evidence"]
    C["Service/team decommissioned"] --> X["Reconcile owner and dependencies"]
    X --> U
~~~

| Stage | Mandatory Ownership Control by Design |
| --- | --- |
| **Generation** | Who requested creation, purpose, service/tenant, and accountable team? |
| **Provisioning** | Who receives grants; is owner metadata registered/attested? |
| **Activation** | Is owner active, contact route valid, policy and key usage approved? |
| **Usage** | Do owners get visibility into IAM/principal and consumer changes? |
| **Rotation** | Does the owner govern both the new version and surviving legacy versions? |
| **Suspension/Revocation** | Who receives alerts and holds emergency decision authority? |
| **Retirement** | Who oversees historical decrypt/verify, backups, and retention periods? |
| **Destruction** | Who reconciles dependencies, approves deletion, and verifies provider evidence? |

### 16.1. People and Service Offboarding

When staff leave, teams reorganize, or services shut down, workflows should **automatically flag keys tied to that ownership**.

Updating IAM or deleting personal accounts is never enough:

- Transfer **accountable team** to the receiving org unit.
- Update **technical custodian** and contact routes as needed.
- Audit lingering privileges on old principals, grants, and API credentials.
- Check remaining backup and encrypted-DEK dependencies.
- Emit an **owner change event** requiring acceptance.
- For signing keys, check certificate ownership, renewal, and trust distribution.

**Never create permanent dummy owners like `"unknown"` or `"nobody"` just to satisfy non-null constraints.** Represent unresolved states transparently under active remediation ownership.

## 17. IAM and Auditing for Owner Discovery

### 17.1. Separate Discovery Rights from Remediation Rights

| Role | Permissions Needed | Should Not Hold by Default |
| --- | --- | --- |
| **Inventory scanner** | Read metadata, list keys, fetch states and permitted audits | `ExportKey`, `Decrypt`, `DeleteKey` |
| **Ownership analyst** | Read inventory/catalog, emit findings, propose owners | `Sign`, `Unwrap`, `ChangePolicy` |
| **Accountable owner** | Accept responsibility, review usage/rotation, request changes | Plaintext key read access |
| **Key operator** | Execute approved KMS/HSM changes | Bypass IAM or self-approve changes |
| **Security approver** | Govern risky changes, revocations, destruction | Blanket decryption across all data |
| **Auditor** | Inspect decision trails and evidence | Alter ownership or key states |

**The owner need not be a principal holding Encrypt/Decrypt/Sign.** Separating ownership governance from cryptographic usage stops one actor from both approving and abusing keys unchecked.

### 17.2. Minimum Audit Trail for Findings

~~~json
{
  "findingId": "orphan-key-20261128-014",
  "findingType": "MISSING_OWNER",
  "keyRef": "managed-kms/prod-platform-01/ap-southeast-1/payments-kek/v2",
  "scanId": "inventory-scan-20261128",
  "scopeCoverage": "COMPLETE",
  "observedAt": "2026-11-28T02:30:00Z",
  "evidenceRefs": [
    "kms-key-metadata-001",
    "service-catalog-284",
    "audit-usage-201"
  ],
  "priority": "HIGH_REVIEW",
  "assignee": "security-key-governance",
  "workflowState": "OWNER_REVIEW",
  "decision": null
}
~~~

In production, capture **who modified metadata, old/new owners, approvers, revisions, timestamps, KMS/trust update outcomes**, and incident/change tickets—never storing secrets or plaintext payloads in evidence.

### 17.3. Never Let Scanners Become a Secret Leak

Inventories need **identifiers and metadata**, never **private keys, plaintext DEKs, HMAC secrets, passwords, CSPRNG states, or bearer tokens** aggregated centrally.

Even key references and tenant IDs reveal organizational structure; protect reads, apply retention, and keep them off unprotected dashboards and emails.

## 18. Metrics and Feedback Loops

Counting missing tags is insufficient. Key governance needs visibility into **scan scope, owner validity, remediation speed, and open risk**.

| Metric | Formula / Measurement | Meaning |
| --- | --- | --- |
| **Inventory coverage** | Successfully scanned scopes / required scopes | Low coverage skews unowned-key rates |
| **Owner completeness** | In-scope keys with owner ID / total in-scope keys | Surface metadata check; does not prove validity |
| **Verified ownership rate** | Keys with active owner and fresh attestation / in-scope keys | Stronger indicator than raw completeness |
| **Open unowned findings** | Unresolved MISSING/UNKNOWN/INACTIVE findings | Open remediation backlog |
| **High-risk unowned keys** | High-risk keys lacking valid owners | Triage priority |
| **Time to assign owner** | Elapsed time from detection to valid attestation | Remediation effectiveness |
| **Stale attestation rate** | Keys needing re-verification / in-scope keys | Drift control over time |
| **False-positive rate** | Reviewer-invalidated findings / total reviewed findings | Detector signal quality |

For example, across 1,000 in-scope keys, if 980 carry owner tags yet only 850 have verified active owners, **owner completeness = 98%** while **verified ownership rate = 85%**. Both metrics answer **different questions**.

### 18.1. SLAs and Escalation

Remediation SLAs should reflect **risk, environment, usage, and privileges**—tighter for keys with production `Sign` or massive `Unwrap` blast radius. Organizations set explicit SLAs rather than adopting arbitrary example numbers.

Every finding needs an **assignee, due date, escalation path, status, remediation evidence**, and automatic reopening if state drifts again.

### 18.2. Time-Bound Exceptions

Keys temporarily unable to confirm an owner may receive a time-bound **risk exception**:

- Authorized risk acceptor.
- Specific key scope and justification.
- Compensating controls: tightened permissions, heightened auditing, freeze on new grants...
- Expiration date, monitor, and re-evaluation terms.

**A risk exception does not resolve ownership.** Dashboards must keep showing the key lacks a valid owner while distinguishing approved exceptions from neglected findings.

## 19. Practical Scenario: Ownerless KEK in a Payment Platform

A multi-tenant payment platform holds **KEK `payments-v2`** in KMS:

| Attribute | Value |
| --- | --- |
| Key type | AES-256 KEK |
| Environment | Production |
| State | RETIRED |
| KMS owner tag | Blank |
| `serviceId` | `legacy-payment-gateway` |
| Service catalog | Service decommissioned |
| `lastObservedUseAt` | Recent Unwrap calls from reconciliation batch |
| Encrypted DEK references | 1,842 |
| Backups | Quarterly archives exist |
| IAM principals | One legacy service still holds Unwrap |

### 19.1. Detection

The scanner flags:

- **MISSING_OWNER:** no valid accountable team.
- **SERVICE_DECOMMISSIONED:** bound service shut down.
- **UNRESOLVED_DEPENDENCY:** must inspect reconciliation batch and archives.
- **POTENTIAL_STALE_PERMISSION:** legacy IAM grant lingers, needing verification.

**Do not** emit `SAFE_TO_DELETE` just because the key is `RETIRED`.

### 19.2. Investigation

1. Trace encrypted DEKs and datasets to identify who owns the invoice data.
2. Contact the current **Ledger/Reconciliation** owner and security custodian.
3. Verify Unwrap calls come from legitimate reconciliation batches rather than rogue workloads; check identities, permissions, and timestamps.
4. Confirm whether quarterly archives still require KEK v2.
5. Assess rewrapping DEKs onto a new KEK and drill data restores.
6. Determine per-tenant data scope and retention duties.
7. Record approved owner, contacts/on-call, metadata, and audits.

### 19.3. Remediation Plan

- Assign **accountable owner** to the team inheriting responsibility from the retired service.
- Narrow Unwrap privileges strictly to required principals without mutating data improperly.
- Ensure new DEKs wrap under the `ACTIVE` KEK, blocking v2 for new writes.
- Where feasible, **rewrap the 1,842 encrypted DEKs** and test reads/restores.
- Keep v2 `RETIRED` while unconverted backups persist.
- Schedule destruction only after **verifying all dependencies, backups, retention, and approvals**.
- Re-scan owner metadata and retain full audit logs.

**Lesson:** ownerless-key detection is valuable not just for catching blank tags, but for uncovering **unmanaged dependency chains** from data owners down through IAM and KEK/DEK hierarchies.

## 20. Ownerless Signing Keys and Certificates

An organization holds a **private signing key** in an HSM signing JWTs and approval vouchers. The original owning team disbanded, the certificate nears expiration, and verifiers still fetch the public key from JWKS.

Multiple questions demand simultaneous answers:

1. **Who owns the private signing key?** The token/voucher issuing business unit, not merely HSM operators.
2. **Who manages verifiers?** Systems trusting the public key and enforcing issuer/audience policies.
3. **Who owns renewal/rotation?** The team updating key versions and JWKS.
4. **Who handles incidents?** Who coordinates disabling Sign and revoking trust.
5. **Who preserves historical evidence?** Signed documents may require retaining public keys/certs and trusted timestamps.

**A mathematically valid signature does not prove the signer remains currently trusted.** Public keys must bind to verified identities, purposes, and policy lifetimes. If the private key leaked, editing the owner tag does not fix spoofing risks.

In JWT/JWS, **`kid`** is merely a lookup hint—never trust evidence; verify JWKS/issuer origin, algorithms, claims, expiry, and permissions.

## 21. Detector and Remediation Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Owner field null or blank | `MISSING_OWNER` |
| Owner ID populated yet absent from directory | `UNKNOWN_OWNER` |
| Owner team inactive | `INACTIVE_OWNER` |
| Owner attestation overdue | `STALE_ATTESTATION` |
| Bound service decommissioned | `SERVICE_DECOMMISSIONED` |
| Scanner lacks read rights on one region | `INVENTORY_INCOMPLETE`; never report zero keys |
| Identical alias across two accounts | Never merge assets erroneously |
| Key has multiple material versions | Track per-version states and dependencies |
| Creator differs from service owner | Never auto-promote creator to owner |
| IAM principal calls Decrypt | Record consumer evidence; do not change accountable owner |
| RETIRED key with dependent encrypted DEKs | Emit ownership finding; never auto-destroy |
| Private signing key missing owner | Surface cert, trust, and verifier responsibilities too |
| Owner tag updated without team attestation | Finding stays open |
| Valid owner attestation, active team | No missing/unknown/inactive findings |
| Conflicting owner across two sources | `AMBIGUOUS_OWNER`, route for review |
| Audit logs empty recently | Never assume key unused |
| Unauthorized principal triggers remediation | Denied by IAM/workflow |
| Attempt to auto-delete unowned key | Blocked by read-only detector design |
| Re-running ticket creation for same key/version/finding | Idempotent; no duplicate tickets |
| Rewrapping DEKs ahead of old KEK deletion | Restore, backup, and retention verified first |
| KMS/API failure mid-workflow | Hold incomplete state; safe retry/reconcile |
| Finding audit logs | Capture actor, evidence, reason, version, timestamps; zero secrets |

Test suites should cover **multi-account/multi-region, caching, retries, authorization, stale service catalogs, owner handovers, and backup/archive dependencies**. Every closed finding requires **evidence and re-verifiability**.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating creator as current owner | Assigns accountability to bots or departed staff | Use owner attestation and service catalogs |
| Accepting any arbitrary owner tag | Populated metadata with zero real accountability | Verify active team, contacts, and approvals |
| Scanning only one cloud account/region | Misses keys and skews coverage scores | Scope registries and alert on scan failures |
| Key ID lacking account/region/version | Merges distinct keys or versions | Stable composite identities |
| Conflating owner with custodian | HSM operators blamed for business data decisions | Clear RACI and accountable owners |
| Treating empty last-used as unused | Deletes backup or archival keys | Inspect dependencies, retention, and log coverage |
| Auto-disabling all unowned keys | Production outages and broken restores | Read-only detection, risk-based review |
| Deleting KEK before rewrapping encrypted DEKs | Permanent data decryption loss | Dependency graphs, rewrap, restore drills |
| Deleting public keys alongside private signing keys | Breaks verification of historical records | Retain public keys/evidence per policy |
| Ignoring IAM/cross-account grants | Old principals keep calling the key | Entitlement reviews and least privilege |
| Assigning owner only to logical alias, neglecting v1 | Legacy versions go ungoverned | Inventory per material version |
| Closing findings on unverified free-text owner edits | Easy spoofing or hollow ownership | Authenticated attestation workflows |
| Missing SLAs and escalation | Tickets sit open indefinitely | Priority, reviews, deadlines, escalations |
| Ignoring incomplete scan statuses | False illusion of full asset coverage | Coverage and freshness dashboards |
| Revoking KMS key without updating verifiers | Stale/forged signatures remain accepted | Trust propagation and incident workflows |
| Putting private keys/DEKs into inventory | Centralizes secret breach targets | Store metadata and references only |
| Treating risk exceptions as valid ownership | Masks missing accountability | Track exceptions separately and re-review |

## 23. Self-Check Questions

**Q1. If a key has a non-empty owner tag, is it guaranteed to have a valid owner?**

**Answer:** No. Confirm the team exists, remains active, has live contacts, and formally accepted accountability via workflow.

**Q2. Why doesn't an IAM principal with `Sign` automatically own the signing key?**

**Answer:** The principal shows who can invoke `Sign`; the accountable owner governs purpose, permissions, rotation, revocation, and incidents.

**Q3. Can you delete a key showing zero usage over 90 days?**

**Answer:** No. Logs can be incomplete, and keys may serve quarterly batches, backups, decryption, or historical signatures. Check dependencies and retention first.

**Q4. How does `MISSING_OWNER` differ from `UNKNOWN_OWNER`?**

**Answer:** `MISSING_OWNER` means blank/null owner; `UNKNOWN_OWNER` means an ID exists yet is absent from trusted directories.

**Q5. Why inventory by key version?**

**Answer:** Old versions may be `RETIRED` while still supporting ciphertexts or archival evidence after aliases moved on. Collapsing them hides risk.

**Q6. Does a scanner need `ExportKey` or `Decrypt` permissions?**

**Answer:** Normally no. Read-only `List/Describe` metadata, usage logs, IAM, and dependencies suffice.

**Q7. Can an ownerless KEK be destroyed immediately after assigning a temporary owner?**

**Answer:** No. First reconcile encrypted DEKs, data, backups, retention, approvals, and safe destruction evidence.

**Q8. How does rotating a KEK differ from rotating a DEK?**

**Answer:** KEKs can often rotate via DEK rewrapping where supported; rotating DEKs typically requires re-encrypting dependent data.

**Q9. Why do public keys need owners even though they aren't secret?**

**Answer:** They govern trust, distribution, certificates, historical signature checks, rotation, and revocation.

**Q10. Can automation copy owners from the service catalog and auto-close findings?**

**Answer:** Only when an approved policy designates that inference authoritative and meets attestation rules; otherwise service owners are candidates awaiting confirmation.

**Q11. How does severity differ from evidence confidence?**

**Answer:** Severity measures potential impact; confidence measures completeness and reliability of evidence. High-risk keys with incomplete scans demand urgent investigation, never deletion.

**Q12. If a private signing key leaks, is changing the owner enough?**

**Answer:** No. Block Sign, rotate keys, update verifiers/trust, and investigate affected signatures and tokens.

**Q13. Why must a disbanded team trigger owner reconciliation?**

**Answer:** Because nobody remains clearly responsible for rotation, revocation, incident response, or historical data handling.

**Q14. What should be audited when reassigning an owner?**

**Answer:** Key ID/version, old/new owner, reason, actor, approver, evidence, timestamp, and outcome—without key material.

**Q15. Does an approved risk exception close out the underlying ownership gap?**

**Answer:** No. Exceptions provide time-bound risk acceptance with compensating controls; dashboards must still reflect the unowned status accurately.

## 24. Checklist and Takeaways

Before concluding your system governs ownerless keys properly, verify:

- **Scope:** all providers, accounts, regions, environments, HSMs, vaults, certificates, and backups covered?
- **Identity:** key IDs/material versions normalized without conflating aliases or accounts?
- **Metadata:** accountable owner, custodian, service, purpose, algorithm, key usage, and state present?
- **Validity:** owner team active with on-call/contacts and timely attestation?
- **Evidence:** tags, service catalogs, IAM, audits, and dependencies reconciled with confidence/freshness?
- **Classification:** MISSING, UNKNOWN, INACTIVE, AMBIGUOUS, and INCOMPLETE_SCAN separated?
- **Dependencies:** encrypted DEKs, ciphertexts, backups, certificates, JWKS, tokens, and consumers linked?
- **Risk:** severity accounts for production, Encrypt/Decrypt/Sign/Unwrap, IAM breadth, and data impact?
- **Workflow:** owner acceptance, approvals, SLAs, escalation, interim risk coordinators, and audits active?
- **Safety:** scanners strictly read-only on metadata—never auto-calling ExportKey, Disable, Revoke, or Delete?
- **Lifecycle:** new keys require owners pre-ACTIVE; service/team offboarding triggers owner reconciliation?
- **Rotation/revocation:** rewrap/re-encrypt, public-key trust updates, and historical handling planned for risky keys?
- **Metrics:** coverage, verified ownership rate, high-risk findings, finding age, and active exceptions tracked?
- **Validation:** re-scans post-remediation, false-positive tests, retries, IAM checks, and backup-dependency drills tested?
- **Security:** inventory, findings, and logs contain zero key material or sensitive secrets?

**Takeaway:** **Detecting ownerless keys** is far more than scanning for blank `owner` strings. It is a disciplined cycle of **accurate inventorying, multi-source reconciliation, verified accountability, dependency mapping, risk prioritization, and controlled remediation**. Uniting **key inventory, IAM, KMS/HSM, DEK/KEK, envelope encryption, digital signatures, rotation/revocation/destruction, and auditing** prevents both disasters: dangerous keys left neglected, and essential keys destroyed prematurely.
