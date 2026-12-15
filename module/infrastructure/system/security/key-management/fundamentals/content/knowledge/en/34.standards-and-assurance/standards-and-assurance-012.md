# Mapping Policy to Tests

A key management policy holds operational value only when an organization can prove its clauses are implemented and working properly. **Mapping policy to tests** is the process of translating each policy clause into control objectives, test scenarios, pass criteria, and verifiable evidence. This mapping builds traceable links from governance mandates down to KMS/HSM configurations, IAM, applications, operational workflows, and assurance results.

In cryptographic key management, a policy may require production keys to have owners, only approved workloads to decrypt, key material not to be exported arbitrarily, keys to rotate per cryptoperiod, backups to be recoverable, and all privileged actions to be audited. Each requirement must translate into one or more executable tests. If a clause lacks corresponding tests, inspections, or evidence, the organization cannot reliably tell whether it is enforced or merely exists on paper.

Mapping is more than slapping a NIST code onto a test. One control may require tests across multiple layers; one test may support multiple clauses; and a passing test alone does not prove full policy compliance. Document scope, environment, assumptions, limitations, and when evidence was collected.

## 1. Objectives of Mapping Policy to Tests

Mapping policy to tests helps:

- Convert qualitative rules into verifiable criteria.
- Identify whether each clause is enforced in applications, IAM, KMS/HSM, workflows, or vendors.
- Spot clauses without tests, tests without owners, or controls without evidence.
- Design positive and negative tests, including denied-access scenarios.
- Establish traceability across policy versions, controls, test runs, findings, and remediations.
- Support audits, risk assessments, change reviews, and third-party assurance.
- Re-run impacted tests whenever policies, providers, algorithms, workloads, or configurations change.

For instance, the clause "only billing workloads may decrypt billing DEKs" must turn into concrete test questions: can the billing workload decrypt the right key; is the reporting workload denied; is billing denied access to another tenant's key; do KMS/HSM audit logs capture both allows and denies; are permissions revoked within SLA after a policy change?

## 2. Layers to Connect in Traceability

A mapping can follow this chain:

```mermaid
flowchart TD
    P[Policy clause] --> O[Control objective]
    O --> I[Implementation / control]
    I --> T[Test case]
    T --> A[Pass criteria]
    A --> E[Evidence]
    E --> R[Assessment result]
    R --> F[Finding / remediation]
    F --> T
```

| Layer | Content | Example |
|---|---|---|
| Policy clause | Mandatory organizational rule | Only billing workloads may decrypt billing keys |
| Control objective | Target security outcome | Prevent out-of-scope principals from decrypting billing data |
| Implementation | Enforcing mechanism | IAM policies, key policies, workload identities, and KMS |
| Test case | Verification action | Invoke decrypt using billing identity and reporting identity |
| Pass criteria | Acceptance condition | Billing succeeds; reporting is denied; no plaintext returned on deny |
| Evidence | Preserved proof | Test report, request ID, policy revision, KMS audit events |
| Assessment result | Scoped conclusion | Pass for tested key version and environment at a specific timestamp |

Never skip the control objective layer. Linking a policy clause straight to a test command makes it hard to evaluate whether the test measures the true security intent or merely an implementation detail.

## 3. Writing Testable Policy Clauses

Policy clauses must be clear enough to drive tests. A statement like "keys must be managed securely" defines no pass criteria. Break it down into concrete requirements:

- Every production key must have a `keyId`, owner, purpose, classification, and state in inventory.
- Workloads may invoke only granted actions on key IDs/versions within their scope.
- Plaintext export is prohibited by default; exceptions require approval and expiration.
- Keys past cryptoperiod must stop creating new data per approved rotation plan.
- Backups must be encrypted/wrapped and recovery tested on schedule.
- Create, export, decrypt, rotate, disable, revoke, and destroy actions must generate audit events.
- When permissions are revoked, all enforcement points must reject stale credentials within the organization's defined propagation bound.

When drafting policy, define:

1. **Subject:** which user or workload must comply?
2. **Resource:** which key ID, key class, environment, or data?
3. **Action:** what is required or prohibited?
4. **Condition:** under what circumstances, timeframes, or approvals?
5. **Outcome:** what mandatory post-action state must hold?
6. **Evidence:** what data proves execution?

For organization-specific parameters—such as maximum cryptoperiods, propagation windows, or retention—policy should reference a versioned standard/profile. Never pick arbitrary numbers and label them NIST mandates.

## 4. Distinguishing Policy, Control, Test, and Evidence

| Element | Nature | Do Not Confuse With |
|---|---|---|
| Policy | Organization-approved rules and mandates | One specific cloud provider setting |
| Control | Governance or technical mechanism satisfying policy | A single test case |
| Test | Activity verifying the control performs properly | Proof that all environments pass |
| Evidence | Artifacts proving tests/assessments ran and their outcomes | Unscoped or timeless compliance claims |
| Finding | Gap between mandate and observed reality | A single environment failure left unanalyzed |

Example: policy mandates separating decrypt from export permissions. The control is an IAM/key policy granting `Decrypt` without `ExportKey`. The test invokes both actions under the same workload identity. Evidence comprises policy revision, request IDs, responses, KMS audit logs, and test reports. If export succeeds, the finding records principal, key, environment, blast radius, and remediation.

## 5. How Does NIST Support Mapping and Assessment?

NIST publications serve complementary roles:

| Publication | Role in Mapping |
|---|---|
| **SP 800-57 Part 1 Rev. 5** | Define lifecycle key management topics and expectations: key types, purposes, protection, cryptoperiods, backup, recovery, compromise, and destruction |
| **SP 800-53 Rev. 5** | Select control catalogs covering access control, auditing, configuration, contingency, incident response, and cryptographic key management |
| **SP 800-53A Rev. 5** | Reference control assessment methods and procedures; primary methods are examine, interview, and test |
| **SP 800-130** | Use when mapping design requirements for a Cryptographic Key Management System (CKMS) |
| **SP 800-152** | Reference CKMS profiles within U.S. federal system scopes where appropriate |
| **SP 800-131A Rev. 2** | Map algorithm and key-length transition rules per approval status |

Relevant SP 800-53 control families/IDs may include:

- `AC-2` Account Management and `AC-3` Access Enforcement.
- `AC-6` Least Privilege.
- `IA-5` Authenticator Management.
- `AU-2` Event Logging, `AU-3` Content of Audit Records, and `AU-9` Protection of Audit Information.
- `CM-6` Configuration Settings.
- `CP-9` System Backup and `CP-10` System Recovery.
- `IR-4` Incident Handling.
- `SC-12` Cryptographic Key Establishment and Management and `SC-13` Cryptographic Protection.
- `SA-9` External System Services when using external key management services.

Listing control IDs is only the starting point. Organizations must select controls and enhancements fitting their baseline, tailoring, system boundary, and risk assessment. Not every control applies to every system; mapping alone never grants NIST or FIPS certification.

SP 800-53A describes assessing via **examine**, **interview**, and **test**. For key management, examine policies, inventories, and configs; interview key owners/custodians; directly test KMS/HSM, IAM, backup/restore, and auditing. These three methods complement each other—never rely solely on interviews or self-assertions by the implementing team.

## 6. Building a Traceability Matrix

A mapping matrix is the central artifact. Each row represents one testable requirement or clear sub-requirement.

Recommended columns:

| Field | Required Content |
|---|---|
| `policyId` | Stable clause identifier |
| `policyVersion` | Effective policy version |
| `requirement` | Clause statement and applicability scope |
| `controlObjective` | Target security outcome |
| `nistReference` | Mapped control/reference, if applicable |
| `implementation` | KMS/HSM, IAM, application, procedure, or vendor control |
| `testId` | Test case or suite ID |
| `testType` | Static, unit, integration, end-to-end, operational, or assessment |
| `precondition` | Principal, key state, environment, fixtures, and dependencies |
| `expectedResult` | Explicit pass criteria |
| `evidence` | Artifacts to preserve |
| `owner` | Accountable person/team |
| `frequency` | Run schedule and rerun triggers |
| `status` | Covered, partial, gap, blocked, or not applicable |
| `exception` | ID, approver, expiration, and compensating controls if applicable |

One policy clause may map to multiple `testId`s. One test may support multiple clauses if verifying a shared control objective, provided every link is documented cleanly to preserve traceability.

## 7. Example Mapping for Key Access Permissions

Suppose policy includes:

> KMP-AC-01: Workloads may invoke only granted cryptographic operations on key IDs and environments within their assigned scope. Key usage permissions do not include permission to export key material.

Illustrative mapping:

| Policy ID | Control Objective | NIST Reference | Test ID | Expected Result |
|---|---|---|---|---|
| KMP-AC-01 | Only authorized principals invoke actions | AC-3, AC-6 | T-AC-001 | Authorized principal succeeds on granted action |
| KMP-AC-01 | Prevent cross-key/cross-tenant access | AC-3 | T-AC-002 | Tenant A principal denied on tenant B key |
| KMP-AC-01 | Separate crypto operations from export | AC-6, SC-12 | T-AC-003 | Decrypt allowed; plaintext export denied |
| KMP-AC-01 | Denials must be audited | AU-2, AU-3, AU-9 | T-AU-004 | Deny event logged without key material |
| KMP-AC-01 | Revocations take effect across enforcement points | AC-2, AC-3 | T-AC-005 | Requests with revoked credentials denied within SLA |

Tests must cover both allow and deny cases. If you run only negative tests, a broken system rejecting all requests might falsely "pass" while legitimate workloads fail. Both permitted and prohibited behaviors must be verified.

## 8. Example Mapping for the Key Lifecycle

| Policy ID | Requirement | Suggested Control/Reference | Suggested Test/Evidence |
|---|---|---|---|
| KMP-GEN-01 | Keys are generated using CSPRNGs and approved algorithms | SC-12, SC-13; SP 800-57 | Test provider/KMS config; verify key attributes and generation events |
| KMP-STO-01 | Production key material is stored inside approved boundaries | SC-12, SC-13 | Inspect KMS/HSM configuration, exportability, and storage boundary |
| KMP-AC-01 | Only granted principals/actions may use keys | AC-2, AC-3, AC-6 | Allow/deny tests by principal, action, key ID, tenant, and environment |
| KMP-ROT-01 | Keys rotate per approved cryptoperiod/profile | SC-12, CM-6 | Test new version creation, canary, cutover, old-data decrypt, and retirement |
| KMP-BKR-01 | Key backups are protected and recoverable | CP-9, CP-10, SC-12 | Restore drills; verify key ID/version and decrypt sample data |
| KMP-REV-01 | Revoked keys/credentials are rejected per policy | AC-2, AC-3, SC-12 | Revocation tests, propagation checks, caches/sessions, and KMS deny events |
| KMP-AUD-01 | Key actions are logged and logs protected | AU-2, AU-3, AU-9 | Audit completeness, integrity checks, and retention checks |
| KMP-INC-01 | Compromised keys are contained and replaced | IR-4, SC-12 | Incident tabletops, revoke/rotate drills, evidence, and recovery checks |
| KMP-DEST-01 | Keys are destroyed once no dependencies remain | SC-12, CP-10 | Dependency checks, dual approvals, destruction records, and negative restore tests |

These references are suggested mappings, not claims that a single test satisfies an entire NIST control. Inspect full control descriptions, enhancements, and baselines before relying on them in assurance records.

## 9. Designing Auditable Test Cases

Each test case needs sufficient detail for independent re-execution and interpretation:

1. **ID and objective:** link to policy clause/control objective.
2. **Scope:** system, environment, key ID/class, and policy version.
3. **Preconditions:** principals, roles, key states, test data, providers, and dependencies.
4. **Steps:** concrete actions, requests/APIs, or procedures to execute.
5. **Expected result:** allow/deny outcomes, states, and side effects.
6. **Evidence:** logs, request IDs, policy snapshots, test output, and timestamps.
7. **Cleanup:** revoke test credentials, disable/destroy test key fixtures, and purge data.
8. **Owner/frequency:** who executes, cadence, and rerun triggers.

Expected results must be quantitative or unambiguous. Saying "revocation works fast" is insufficient; reference the organization's approved propagation SLA and measurement method. Never invent arbitrary time numbers inside a test and claim they represent NIST standards.

## 10. Combining Examine, Interview, and Test

Following NIST SP 800-53A assessment methodology, combine three methods:

| Method | Activity | Key Management Examples |
|---|---|---|
| Examine | Inspect artifacts, configs, and records | Read policies, key inventory, IAM policies, KMS key attributes, audit logs, rotation reports |
| Interview | Discuss with accountable personnel | Ask key owners how cryptoperiods are chosen, custodians about recovery, incident responders about emergency revocation |
| Test | Execute actions to verify outcomes | Call KMS with valid/invalid principals, restore backups, verify audit integrity |

For example, when evaluating "production keys must not be exported in plaintext," do not merely ask an administrator. Examine exportability attributes and IAM policies, interview key custodians on exception workflows, and test directly with a principal lacking export rights to confirm KMS/HSM denies the request.

## 11. Selecting Test Types by Implementation Layer

Not every requirement can be verified with the same test type.

| Test Type | Best Suited For Verifying | Examples |
|---|---|---|
| Static/policy-as-code | Policy syntax, wildcards, required metadata, and guardrails | CI blocks production keys lacking owners or defaulting to exportable |
| Unit tests | Application authorization logic, state machines, and error handling | Unauthorized principal never calls KMS client |
| Integration tests | IAM, providers, KMS/HSM, and audit sources | Direct API calls using test principals verify denies |
| End-to-end tests | Business flows spanning multiple services | Encrypt, rotate, read old data, and revoke permissions |
| Operational tests/drills | Operability and recoverability | Backup restores, key compromise exercises, rotation rollbacks |
| Assessment/audit | Broad control design and operation | Examine records, interview owners, and sample-test production controls |

Static checks catch config mistakes yet do not prove runtime enforcement. Unit tests verify local logic yet do not prove KMS policies. Integration tests validate real providers yet do not prove all regions stayed synchronized. Combine layers according to risk and scope.

## 12. Positive, Negative, and Boundary Testing

Every critical policy needs at least three perspectives:

- **Positive tests:** legitimate actions are permitted.
- **Negative tests:** out-of-scope or out-of-policy actions are denied.
- **Boundary tests:** edge conditions such as key versions, tenants, expirations, environments, quotas, or transition states.

Example for decrypt permissions:

| Type | Scenario | Expected Result |
|---|---|---|
| Positive | Billing workload decrypts billing key | Allow and audit success |
| Negative | Reporting workload decrypts billing key | Deny, zero plaintext, audit deny |
| Boundary | Billing workload accesses ungranted version of billing key | Deny per version/resource policy |
| Boundary | Permissions just expired while cache holds stale decision | Rejected within defined propagation bound |
| Boundary | Key transitioned to decrypt-only | Decrypt allowed per policy; encrypt denied |

Running only positive tests misses overly broad permissions. Running only negative tests risks breaking legitimate services. Both must pass.

## 13. Mapping for Generation and Algorithms

Key generation policies usually require approved algorithms and parameters, adequate entropy in key material, and purpose-based separation.

Example mapping:

| Policy Clause | Control Objective | Test | Evidence |
|---|---|---|---|
| KMP-GEN-01: Use only approved algorithm profiles | Prevent keys with out-of-standard algorithms/sizes | Inspect KMS create-key requests, provider configs, and policy-as-code | Config snapshots, key metadata, CI results |
| KMP-GEN-02: Generate key material with suitable CSPRNG/provider | Avoid weak seeds or random sources | Examine provider/module; check generation paths; verify certified configs where applicable | Provider names/versions, module validation evidence, creation events |
| KMP-GEN-03: Separate keys by purpose | Prevent multi-use keys violating policy | Check key usage/algorithm attributes and attempt incompatible actions | Key metadata, deny events, test reports |

You cannot prove entropy quality simply by generating a few keys and checking they differ. Assess RNG/provider and module mechanisms per requirements, while application tests confirm calling the proper APIs without generating key material from weak sources.

## 14. Mapping for Storage, Export, and Access Control

Storage and access policies require both metadata inspection and runtime testing:

- Examine: KMS/HSM types, key attributes, exportability, IAM/key policies, network boundaries, and key inventories.
- Interview: owners/custodians explain permission granting, exceptions, and dual control.
- Test: valid/invalid principals invoke encrypt, decrypt, sign, wrap, and export; verify exact allow/deny responses.
- Evidence: policy revisions, request IDs, KMS/HSM audit events, key IDs/versions, and outcomes.

Export testing must separate plaintext export from wrapped export. If policy bans plaintext export, test directly using both application principals and ordinary operator principals. If wrapped export requires approvals, test missing approvals, expired approvals, wrong destinations, and valid approvals.

## 15. Mapping for Cryptoperiods and Rotation

Rotation policies must translate into tests verifying both key states and dependent data:

1. Verify key inventory records cryptoperiod/profile and owner.
2. Create a new key version using an approved algorithm profile.
3. Verify workloads receive permissions for the new version within exact scope.
4. Run a canary verifying encrypt/decrypt or sign/verify.
5. Cut over write paths; confirm readers still support data encrypted under old versions.
6. Rewrap DEKs or re-encrypt payloads per migration plan.
7. Reconcile checkpoints, errors, retries, and version metadata.
8. Transition old key to retired/decrypt-only when eligible.
9. Verify no workloads still write with the old key.
10. Destroy only after dependencies, backups, and recovery are verified.

Evidence may include rotation plans, approvals, key version metadata, KMS audits, migration checkpoints, test reports, successful decrypt metrics, and dependency scan outputs. A successful alias swap alone does not prove rotation finished.

## 16. Mapping for Backup and Recovery

Backup clauses require testing both protection and recoverability. An existing backup file does not prove it restores cleanly.

Tests should cover:

- Backups contain only keys within approved scope.
- Backups are wrapped/encrypted and accessible solely to approved recovery principals.
- Integrity/checksums/fingerprints are verified prior to restore.
- Dual control or quorum is enforced if required by policy.
- Restore into an isolated environment and verify key ID/version/usage.
- Invoke cryptographic operations with restored keys on sample data.
- Expired backups, out-of-retention backups, and out-of-scope copies are handled per policy.
- Audits log requester, approver, timestamp, and recovery outcomes.

NIST SP 800-53 includes backup and recovery controls such as CP-9 and CP-10; concrete applicability requires tailoring to your system boundary. For keys, verify both wrapping keys and metadata, because raw backed-up key bytes alone may fail to restore data usability.

## 17. Mapping for Compromise, Revocation, and Destruction

| Policy Clause | Primary Test | Pass Criteria | Evidence |
|---|---|---|---|
| KMP-INC-01: Compromised keys must be contained | Run incident drill and invoke crypto ops with key marked compromised | New operations blocked per policy; clean keys issued to essential workloads | Incident timeline, KMS events, approvals, test outputs |
| KMP-REV-01: Revoked credentials must be rejected | Revoke tokens/permissions and retry across all enforcement points | Old credentials rejected within propagation SLA | Revocation events, node results, latency metrics |
| KMP-DEST-01: Destroy only once dependencies clear | Run dependency checks and attempt approval flow | Destruction blocked if dependencies remain or approvals missing | Dependency reports, approval records, destruction events |
| KMP-DEST-02: Destruction requires evidence | Verify KMS/HSM state and post-action audits | Key state and destruction evidence align with provider semantics | KMS/HSM responses, audit records, inventory updates |

Never use "alias deletion succeeded" to prove key material was destroyed. Understand exact KMS/HSM destruction semantics, backups/replicas, and provider evidence. For crypto-erasure, tests must assess all recoverable copies rather than only active records.

## 18. Mapping for Auditing and Log Integrity

Audit policies must translate into tests for completeness, content, integrity, access, and retention:

- Are critical events logged for allow, deny, export, rotate, disable, revoke, recovery, and destroy?
- Do events record principal, key ID/version, action, decision, outcome, timestamp, and request ID?
- Do logs accidentally leak key material, tokens, passwords, or plaintext?
- Could KMS administrators alter or delete audit evidence undetected?
- Are hash chains, signatures, checkpoints, or immutable storage verified?
- Does the pipeline detect dropped, delayed, duplicated, or out-of-order events?
- Do audit log read, export, and retention rights match policy?

Evidence may include redacted event samples, schema validations, signature verification reports, WORM retention configs, access reviews, and pipeline health metrics. Exclude secrets from test artifacts.

## 19. Mapping for Vendors and External Services

When KMS/HSM is operated by third parties, mappings must include shared responsibility and vendor evidence.

Assessment/test questions:

- Does the service meet key usage, non-exportability, backup, recovery, and audit requirements?
- Do assurance/certification docs match contractual mandates and the exact module in use?
- Who governs IAM, key policies, logging, rotation, and incident response?
- Can audit logs be exported and stored in an organization-controlled independent domain?
- Are outage/compromise notifications and investigation support SLAs defined?
- Can keys be exported wrapped/imported or migrated upon service termination?
- Do regions, data residency, and subcontractors comply with policy?

Never file a vendor certificate and mark every control passing. Verify the certificate covers the exact product, version, module, mode, and configuration deployed—and test customer-side responsibilities.

## 20. Example Traceability YAML

Mappings can be managed in YAML/JSON or GRC/test-management tools. The example below is an illustrative internal schema, not an official NIST schema:

```yaml
policyId: KMP-AC-01
policyVersion: "3.2"
requirement: >-
  Workloads may decrypt only keys belonging to their assigned service and
  environment; decrypt permission does not include exporting key material.
controlObjective: Enforce least-privilege key use and prevent unauthorized export.
nistReferences:
  - AC-3
  - AC-6
  - SC-12
implementation:
  - workload-identity
  - kms-key-policy
  - export-control
tests:
  - testId: KMP-AC-01-POS-001
    type: integration
    scenario: billing workload decrypts billing key
    expected: ALLOW
    evidence:
      - test-report
      - kms-audit-event
  - testId: KMP-AC-01-NEG-002
    type: integration
    scenario: reporting workload attempts billing key decrypt
    expected: DENY
    evidence:
      - test-report
      - kms-deny-event
  - testId: KMP-AC-01-NEG-003
    type: integration
    scenario: billing workload attempts plaintext key export
    expected: DENY
    evidence:
      - test-report
      - kms-deny-event
owner: key-platform-team
frequency:
  - policy-change
  - iam-change
  - quarterly
status: COVERED
```

Version mappings alongside policies and test suites. If policy version 3.3 modifies resource scope, old mappings do not prove the updated version was tested. CI/CD can block merges or releases when new policy clauses lack required mappings or tests.

## 21. Java Example: Linking Test IDs to Policy Clauses

Automated tests should carry stable IDs so outcomes map back to traceability records. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class KeyPolicyMappingTest {
    @Mock KeyAuthorizer authorizer;
    @Mock KmsClient kms;

    @Test
    @Tag("KMP-AC-01-NEG-002")
    @DisplayName("KMP-AC-01: deny decrypt outside assigned workload scope")
    void deniesDecryptOutsideScope() {
        Principal reporting = new Principal("reporting-job");
        KeyRef billingKey = new KeyRef("billing-key", "v3");

        when(authorizer.isAllowed(reporting, billingKey, KeyAction.DECRYPT))
                .thenReturn(false);

        KeyAccessService service = new KeyAccessService(authorizer, kms);

        assertThrows(KeyAccessDeniedException.class,
                () -> service.decrypt(reporting, billingKey, new byte[] {1, 2, 3}));

        verify(kms, never()).decrypt(eq(billingKey), any(byte[].class));
    }
}
```

Domain types and services shown are examples to map onto real implementations. This unit test verifies the application avoids calling the KMS client when the authorizer denies access; it does not replace integration tests against live KMS/HSM policies. Test reports should emit tags/test IDs so traceability tooling links outcomes to `KMP-AC-01-NEG-002`.

## 22. Pass/Fail Criteria and Handling Findings

Define criteria before running tests:

- **PASS:** observed results satisfy all expected results within test scope and timestamp.
- **FAIL:** evidence shows the control failed requirements, e.g., an unauthorized principal decrypted successfully.
- **BLOCKED:** unable to evaluate due to dependencies, credentials, test environments, or outages; never count as pass.
- **PARTIAL:** only part of the scope was tested or some nodes/regions lack evidence.
- **NOT APPLICABLE:** backed by rationale, owner, and approval explaining why the control does not apply.

When a test fails, findings should log policy ID/version, control objective, test ID, resource/principal, environment, evidence, risk rating, impact scope, owner, remediation, and due date. After remediation, rerun affected tests and store new outcomes without erasing original failure history.

A test blocked by a KMS outage does not prove the control failed, yet neither does it supply passing evidence. Retain blocked status, investigate root cause, and rerun once dependencies recover.

## 23. Rerun Frequency and Triggers

Not every test needs identical cadence. Frequency should match risk, change velocity, and potential impact:

| Trigger | Tests to Rerun |
|---|---|
| Policy or IAM role changes | Access allow/deny, privilege boundaries, export, and auditing |
| New key version or algorithm change | Key attributes, usage, encrypt/decrypt, compatibility, and rotation |
| KMS/HSM/provider change | Integration, access control, key operations, auditing, and recovery |
| Application or key resolver changes | Unit, integration, key version mapping, and negative tests |
| Backup/DR changes | Backup protection, restore, key recovery, and data readability |
| Logging/SIEM changes | Audit completeness, integrity, retention, and alerting |
| Incidents or suspected compromise | Revocation, containment, rotation, recovery, and forensic evidence |
| Periodic reviews | Sample assessments, access reviews, inventory, and exception reviews |

Critical tests can run in CI/CD, on schedules, or after change events. Destructive tests like disable/destroy must run only in isolated environments or approved change windows—never run experiments against live production keys without safe plans.

## 24. Managing Coverage and Gaps

Coverage must not merely count how many policy clauses link to at least one test. Evaluate depth and scope:

- **Requirement coverage:** percentage of clauses linked to controls and tests.
- **Control coverage:** percentage of control objectives with implementation evidence.
- **Scenario coverage:** presence of appropriate positive, negative, boundary, and failure tests.
- **Environment coverage:** extent of production, non-production, regional, and tenant coverage.
- **Evidence freshness:** whether evidence still reflects active policies/configs.
- **Owner coverage:** whether every clause/test/finding has an accountable owner.

A policy clause with a test that never ran or ran in a different environment remains a gap. Dashboards should distinguish `COVERED`, `PARTIAL`, `GAP`, `BLOCKED`, `EXPIRED_EVIDENCE`, and `NOT_APPLICABLE` rather than collapsing everything into one aggregate pass rate.

## 25. Checklist for Mapping Policy to Tests

- Policy clauses have stable IDs, versions, owners, scope, and testable language.
- Every clause translates into concrete control objectives.
- Control objectives map to implementations and relevant NIST references where applicable.
- Every control has test IDs, test types, preconditions, steps, and expected results.
- Positive, negative, and boundary tests align with risk.
- Evidence captures source, request IDs, timestamps, policy revisions, and key IDs/versions.
- Tests span the proper layers: application, IAM, KMS/HSM, provider, operations, and vendor.
- Lifecycle tests cover generation, storage, access, rotation, backup, recovery, revocation, and destruction.
- Auditing, log integrity, retention, and monitoring are verified.
- Tests define owners, frequencies, rerun triggers, and cleanup.
- Failed, blocked, and partial outcomes are separated and tracked to remediation.
- Policy changes cannot merge/release without required mappings or tests.
- Evidence is stored securely without key material, credentials, or plaintext.
- Mappings are versioned alongside policy and reviewed when controls or providers change.
- Coverage dashboards reflect freshness and real scope rather than raw test counts.

Mapping policy to tests builds a traceable bridge from governance rules to real controls and evidence. For key management, coverage must span the entire lifecycle and test both permitted and prohibited behaviors. NIST SP 800-57 identifies key management domains; SP 800-53 assists control selection; SP 800-53A supplies examine, interview, and test methods. When policies, control objectives, test IDs, pass criteria, evidence, and owners are version-linked, organizations can prove enforcement, uncover gaps, and prioritize risk-based remediation.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [NIST SP 800-53A Rev. 5: Assessing Security and Privacy Controls in Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final)
- [NIST SP 800-130: A Framework for Designing Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/130/final)
- [NIST SP 800-152: A Profile for U.S. Federal Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/152/final)
- [NIST SP 800-131A Rev. 2: Transitioning the Use of Cryptographic Algorithms and Key Lengths](https://csrc.nist.gov/pubs/sp/800/131/a/r2/final)
