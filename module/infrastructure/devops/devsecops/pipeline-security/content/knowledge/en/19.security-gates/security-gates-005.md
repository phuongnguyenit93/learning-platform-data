# Handling False Positives with Evidence and Accountable Owners

A security scanner may report a finding that does not reflect an actual risk in the inspected context. For instance, SAST detects a dangerous call path where inputs cannot reach it; SCA mismatches a package due to a similar name; a secret scanner flags a sample string that is not a credential; or an IaC scanner fails to recognize a control enforced at the platform layer. If teams close findings merely with a comment saying "false positive," real issues can be hidden with no one accountable when code, configuration, or environments change. Conversely, if every finding is kept as a real flaw, pipelines generate excessive noise and developers gradually ignore security gates.

Within **DEVSECOPS_PIPELINE_SECURITY**, false positives must be verified with concrete evidence, narrow scope, and an accountable owner. It is necessary to distinguish truly non-applicable findings from mitigated risks, duplicate findings, erroneous scanner data, and cases with insufficient information. Suppressions should apply only to verified findings within a defined scope; exceptions represent decisions to accept remaining risk and require a risk owner and expiration. Every decision must carry rationale, evidence, an approver, an expiration date or re-evaluation trigger, and an audit trail.

## 1. What Is a False Positive and What Is Not?

A false positive occurs when a tool reports an issue, yet evidence demonstrates the detection condition is incorrect or does not apply to the specific target. For example, a scanner flags a token-like string that is actually an inert placeholder used in sample documentation.

Four cases must be distinguished:

| Case | Meaning | Handling |
|---|---|---|
| Verified false positive | The rule misidentified or the detection condition does not exist | Suppress with scope, evidence, and owner |
| Unreachable/non-applicable finding in current config | Component or code path exists but cannot be impacted under current evidence | Assess risk, record conditions and review date; do not permanently delete the alert by default |
| Real risk already mitigated | Issue still exists, but verified controls mitigate it | Record mitigation/exception; continue monitoring effectiveness |
| Insufficient data or low scanner accuracy | Cannot yet conclude whether the finding is valid or false | Keep in triage/manual review; gather additional evidence |

A finding without a public exploit is not automatically a false positive. A dependency unused at runtime can still run scripts during build. A secret unused in production can still be a valid credential. A network-layer control may reduce exposure without eliminating the application vulnerability. You must identify the exact claim made by the scanner and verify that condition.

## 2. Why Findings Should Not Be Closed with Mere Comments

Comments such as "unused," "test only," "behind WAF," "scanner error," or "not exploitable" are insufficient to alter a security gate decision. They do not show who checked, what data they relied on, within which scope, or when to re-evaluate.

Closing findings without evidence can lead to:

- A real exploit path being overlooked because the reviewer did not verify the full call path or configuration.
- An exposed credential remaining active because a placeholder-looking string was actually valid.
- A suppression applying broadly across all repositories or package versions.
- A finding remaining hidden after dependencies, feature flags, routes, or environments change.
- Other developers misunderstanding why the alert was bypassed and copying flawed workarounds.
- Auditors being unable to reconstruct the decision or identify who accepted the risk.

The goal of the process is not to eliminate as many alerts as possible. The goal is accurate classification, remediating real risks, and reducing noise without sacrificing auditability.

## 3. Finding Triage Workflow

Every finding should follow a repeatable workflow:

1. **Identify the finding:** record scanner, rule ID, scanner version, timestamp, file/line, package or resource, and the relevant artifact/source revision.
2. **Understand the claim:** determine the condition the rule claims is occurring, its input data, and its detection limitations.
3. **Reproduce or verify:** use code, configurations, dependency metadata, runtime inventory, or test environments to verify.
4. **Assess context:** examine reachability, exposure, job privileges, asset criticality, build-time vs. runtime, and blast radius.
5. **Classify:** false positive, duplicate finding, mitigated risk, real finding, or insufficient data.
6. **Select decision:** remediate, suppress with bounds, record an exception, or hold for further investigation.
7. **Assign accountability:** designate a technical owner, reviewer/approver, and deadline.
8. **Record evidence:** store supporting data, scope, policy, rationale, and re-evaluation conditions.
9. **Re-verify after changes:** when code, packages, configurations, or environments change, re-run scanners and re-evaluate related suppressions.

Never jump straight from "new" to "suppressed" without verification. If a finding can affect a signing service, release registry, secret manager, privileged runner, or production deployment, require review by the appropriate security owner.

## 4. Evidence Required by Scanner Type

Appropriate evidence depends on the finding type. Never apply one generic explanation across all tools.

| Finding type | Evidence capable of supporting false-positive / non-applicable conclusions |
|---|---|
| SAST | Call graph, data flow, source/sink, actual validation, route, and feature configuration |
| SCA/dependency | Exact package coordinates, lockfile, package metadata, dependency tree, and artifact inventory |
| Secret scanning | Credential type, status at issuer, scope, revocation/disable results, or confirmation of inert sample string |
| IaC scanning | Rendered effective configuration, policy inheritance, network/security groups, and control-plane evidence |
| Container scanning | Image digest, layer/package inventory, base image, removed packages, and runtime deployment |
| License scanning | License files/metadata, package origin, distribution model, and applied legal policy |
| Provenance/signature | Subject digest, signer identity, certificate/trust policy, CI event, and registry record |
| DAST/API scanning | Reproducible request/response, authentication context, route, environment, and test configuration |

Evidence must bind to the exact version or digest. Source analysis from an older commit does not prove newer code is safe. Staging configuration does not prove production shares the same network policy. A screenshot does not replace machine-verifiable data when decisions depend on credential or resource state.

## 5. Examples of Handling False Positives by Finding Type

### 5.1. SAST: unreachable code path

A scanner flags a function constructing a dangerous SQL statement. Reviewers must not suppress simply because "the app doesn't call this function." Check:

- Is the function called directly or indirectly via interfaces, reflection, plugins, or dependency injection?
- Can inputs arrive from requests, queues, files, environment variables, or user-controlled data?
- Is the route/feature enabled in production?
- Are there runtime configurations or other entry points calling the same function?
- Does the call-graph evidence cover the actual build target and modules?

If the function is not packaged or all call paths are stripped by a verified build configuration, record that scope and condition. If the function still exists but is currently uninvoked, track it as non-reachable under the current config and automatically re-evaluate when routes/modules change.

### 5.2. SCA: misidentified package

A scanner may mismatch a package name, version, or ecosystem. Inspect full package coordinates: ecosystem, namespace, name, version, source registry, and digest. Cross-check lockfiles, package manager resolution logs, SBOMs, and artifact contents. Never conclude false positive based solely on similar display names.

If the package truly is absent from the final artifact yet exists in the build toolchain, still assess build-time risk: does the package have lifecycle scripts, plugins, or privileges during install/build? "Not shipped" does not equate to "cannot compromise the pipeline."

### 5.3. Secret scanner: credential-like string

Verify whether the string is a placeholder, fixture, or documentation example. If it might be a real credential, check with the issuer or secret management system:

- Does the credential exist and remain active?
- Can it be revoked/disabled or status-checked by ID without exposing its value?
- What are the credential's scope and permissions?
- Has the string appeared in commits, logs, caches, artifacts, or forks?

If the credential may be valid, treat it as an exposed secret: revoke/rotate and inspect audit logs. Never ask users to paste tokens into tickets as proof. If it is an inert placeholder, record its origin, format, and supporting evidence; never store sensitive values in suppression records.

### 5.4. IaC: control enforced at another layer

A scanner reports storage lacks encryption because the current module omits that attribute. The policy may be enforced at the account/project/organization level. The reviewer must pull the rendered configuration and control-plane state to prove encryption is actually enabled on the target resource. If policy inheritance does not apply to that resource or a bypass path exists, the finding remains a real risk.

### 5.5. Container: package absent from final image

If a scanner analyzes a Dockerfile or build context and flags a package installed in an intermediate stage, inspect the final image digest, layers, and package inventory. If the package is absent from the final image, it can be classified separately from runtime vulnerabilities. However, if install scripts ran during the build stage on a runner holding secrets, assess build-time risk separately.

## 6. Distinguishing Suppression from Exception

These two mechanisms serve different purposes:

- **Suppression:** excludes a verified false positive or non-applicable finding from a specific alert decision within a defined scope. Suppression does not state that a real risk has been accepted.
- **Exception/risk acceptance:** allows temporarily proceeding despite a real or currently unfixable finding, based on a risk owner's decision and compensating mitigations.

Do not use suppression to hide a real vulnerability merely for lack of time to fix it. Do not use exception to turn a false alarm into an accepted issue. Accurate classification clarifies status and accountability.

| Attribute | Suppression | Exception |
|---|---|---|
| Basis | Evidence the finding does not apply / is false positive | Residual real risk temporarily accepted |
| Decision maker | Technical owner and reviewer/security per policy | Authorized risk owner alongside security approver |
| Scope | Specific finding/rule/object | Specific risk, asset, environment, and action |
| Timeframe | Review date or invalidation condition | Mandatory expiration date |
| Mitigation | Explanation of why the rule does not apply | Compensating controls and remediation plan |
| When context changes | Re-evaluate suppression | Re-evaluate risk acceptance and approval |

An unverifiable finding should remain in triage or manual review, never suppressed just to turn the pipeline green.

## 7. Minimum Contents of a Suppression Record

An auditable suppression must record:

- Finding ID, scanner, rule ID, and scanner/rule version.
- Relevant repository, project, branch, or ref.
- File/line, package coordinates, resource ID, or artifact digest.
- Inspected source commit or image/package digest.
- Scanner claim and technical justification for concluding false positive / non-applicable.
- Specific evidence, storage location, and re-verification method.
- Suppression scope: single finding, object, or version.
- Technical owner accountable if conditions change.
- Reviewer/approver per policy.
- Creation date, review date, expiration, or auto-invalidation condition.
- Linked ticket/change/incident if applicable.

Never store raw secrets, private keys, or sensitive data in the record. For secret scanners, store only credential type, safe ID, issuer, status, and revocation/placeholder evidence; never store the detected token.

## 8. Assigning Owners and Separation of Duties

A finding should not simply have someone who "closes the ticket." Define roles:

- **Technical owner:** understands code, dependencies, or configs; provides evidence and maintains the condition making the finding non-applicable.
- **Security reviewer:** verifies reasoning, evidence quality, and suppression scope.
- **Risk owner:** accountable if a real risk is accepted via exception.
- **Approver:** party authorized to approve suppressions/exceptions per policy.
- **Platform/tooling owner:** addresses scanner rules, integrations, or faulty platform data.

The person who introduced the finding should not necessarily approve its suppression. For findings on critical assets or release permissions, require independent review. Pipeline operators must not self-accept production risk merely because a finding slows down a release.

Every record needs a contactable individual or named team owner, not just a generic team label. When an owner leaves or responsibilities shift, suppressions must be transferred or re-reviewed.

## 9. Narrow Scope and Meaningful Expiration

The broader a suppression, the more easily it masks new issues. Avoid:

- Suppressing an entire rule across all repositories when only one line of code was verified.
- Suppressing all versions of a package when only one specific version is unaffected.
- Suppressing by generic filename if multiple services use that file with different configurations.
- Permanently suppressing solely because a scanner is often noisy.
- Reusing one suppression across both staging and production when configurations differ.

Prefer the smallest possible scope: finding ID, package version, file/line, resource, or artifact digest. If a scanner does not support narrow suppression, use an external triage workflow or improve rules/configurations rather than disabling rules broadly.

Expiration should reflect why the suppression exists. For example, a suppression based on a feature flag should be reviewed when the flag changes; one based on package version should expire upon upgrade; one based on network controls should be checked when topology changes. A fixed calendar date is insufficient without re-evaluation triggers.

## 10. Auto-Invalidation or Re-Evaluation When Conditions Change

Suppressions are not permanent passes. Re-review can be triggered when:

- Source commits or call graphs change.
- Package versions, lockfiles, or dependency trees change.
- Artifact digests or base images change.
- Feature flags, routes, authentication, or network exposure change.
- Runners receive additional secrets, tokens, or network privileges.
- IaC modules, organization policies, or security groups change.
- Scanner/rule versions update and detection logic changes.
- Mitigations are disabled, expire, or lose supporting telemetry.
- A service moves to production or asset criticality rises.

If the underlying basis for suppression no longer holds, automatically reopen the finding or require review before the gate permits release. Never keep a suppressed status merely because the calendar expiration has not arrived if a technical trigger has fired.

## 11. False Positives in Gates of Varying Criticality

Not every suppression requires the same approval level. Tiers can align with assets and privileges:

| Finding scope | Suggested review |
|---|---|
| Test reports or quality rules not impacting release artifacts | Technical owner and team reviewer |
| SAST/SCA in application code without elevated privileges | Technical owner and security reviewer |
| Dependencies/build scripts on runners capable of reading secrets | Security reviewer and platform/runner owner |
| Secrets, signing identities, release registries, or production deployments | Authorized security/risk owner; strong evidence required |
| Provenance, signature, or digest mismatch | Do not suppress to release; investigate and re-verify |

Some findings are unsuitable for direct suppression—such as digest mismatches on release artifacts, unauthorized signer identities, or credentials proven active and exposed. Fix the root cause and re-verify instead of silencing the gate.

## 12. Example Auditable Record Structure

The YAML example below illustrates metadata to retain for a suppression. Values are hypothetical; the structure must map to your organization's finding/exception system.

~~~yaml
finding:
  id: SAST-12345
  scanner: sast-engine
  rule: SQL-UNTRUSTED-INPUT
  rule_version: "4.2"
  repository: organization/service-api
  commit: FULL_COMMIT_SHA
  location: src/legacy/reporting.py
decision:
  type: false_positive_suppression
  rationale: "Call path is excluded from the released build target"
  evidence:
    - "build-manifest:sha256:..."
    - "call-graph-report:..."
  scope:
    artifact_digest: "sha256:..."
    build_target: "production-api"
owner:
  technical: "service-api-maintainers"
  security_reviewer: "application-security"
  approver: "security-owner"
lifecycle:
  created_at: "2026-12-14"
  review_by: "2027-01-14"
  expiry_condition: "Reevaluate when build target or module inclusion changes"
~~~

This record is valid only when evidence is accessible and verified. The rationale field does not replace evidence; scope must match the exact subject the scanner and pipeline process. In systems supporting signatures or immutable audits, record the approver actor and timestamp from the control plane rather than trusting values self-entered by the record creator.

## 13. Re-Verifying After Applying a Suppression

Once a suppression is approved:

1. Re-run the scanner on the exact reviewed commit/package/resource.
2. Confirm only the finding within approved scope is suppressed.
3. Verify other findings are still detected and gates still operate.
4. Confirm the pipeline did not skip the whole scanner or alter global thresholds.
5. Record decision ID, policy version, and gate result.
6. Monitor triggers that invalidate the suppression.

Never edit databases directly or alter scanner output files to erase findings. Suppressions must go through an audited mechanism traceable to the approver.

## 14. Handling Erroneous Suppressions

If subsequent review reveals a finding was suppressed in error:

1. Reopen the finding and restore the gate per policy.
2. Assess artifacts/releases that passed the gate while suppressed.
3. Identify impacted code, packages, resources, and consumers.
4. Remove the overbroad/erroneous suppression without deleting audit records.
5. Remediate the flaw or apply verified mitigations.
6. Audit similar suppressions sharing the same rationale or owner.
7. Review approval workflows and training if caused by weak evidence or conflict of duties.
8. Record discovery timestamp, decisions, owners, and corrective actions.

If an erroneous suppression involved secrets or release permissions, handle it as a credential/pipeline incident: revoke at-risk tokens, inspect audit logs, and determine whether published or deployed artifacts must be replaced.

## 15. Measuring False-Positive Handling Quality

Useful metrics:

- Percentage of suppressions with complete evidence, owner, approver, and expiration.
- Count of overdue or unreviewed suppressions.
- Rate of findings reopened after suppression.
- Triage time and false-positive verification time.
- Count of active real-risk exceptions.
- Rate of broad-scope or non-digest/version-bound suppressions.
- Findings on privileged assets with independent review.
- Rate of suppressions auto-invalidated when code/config/dependencies change.
- Releases blocked due to invalid suppressions or missing evidence.

Never set KPIs focused solely on reducing finding counts or increasing approved suppressions. That incentivizes lowering evidence quality. The goal is controlled noise reduction while retaining security-meaningful alerts.

## 16. False-Positive Handling Checklist

- [ ] Finding is identified by scanner, rule, version, object, and source/artifact revision.
- [ ] Scanner claim is understood and verified against concrete technical conditions.
- [ ] Evidence fits the finding type: code path, package, issuer, IaC state, image digest, or provenance.
- [ ] Reachability, exposure, build-time, and runtime contexts are evaluated.
- [ ] Finding is classified as false positive, non-applicable, mitigated, duplicate, or insufficient data.
- [ ] Suppressions are not used to mask unaddressed real risks.
- [ ] Exceptions have risk owners, mitigations, approvals, and expirations.
- [ ] Suppressions have narrow scope, rationale, and re-verifiable evidence.
- [ ] Technical owner and security reviewer are assigned; critical findings have independent approval.
- [ ] No raw secrets or credentials are stored in records.
- [ ] Expiration or re-evaluation triggers exist when code, packages, configs, or environments change.
- [ ] Scanner re-runs confirm only the approved finding is suppressed.
- [ ] Audit trail captures actor, approver, timestamp, policy, and decision.
- [ ] A process exists to reopen findings and assess artifacts/releases if a suppression was wrong.

## Conclusion

False positives must be handled with re-verifiable evidence and an accountable owner, never via generic comments or disabling rules. Distinguish verified false positives from mitigated risks and real-risk exceptions. Suppressions must carry narrow scope, bind to the exact source/artifact version, include rationale, evidence, owner, reviewer, and a review date or invalidation trigger. When code, dependencies, configurations, exposure, or environments change, findings must be re-evaluated. An audited workflow with separation of duties and reopen capability lets security gates cut noise while still protecting critical pipeline boundaries.
