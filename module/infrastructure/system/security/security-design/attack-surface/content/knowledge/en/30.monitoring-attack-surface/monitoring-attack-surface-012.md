# False positive handling

False positive handling is the process of verifying and resolving monitoring alerts or findings that were mistakenly classified as security risks. In attack surface monitoring, tools may report an insecure subdomain, an open port, an unusual certificate, a new endpoint, a vulnerable package, or a DNS change. Some alerts reflect real issues; others stem from stale data, unsuitable probes, out-of-scope assets, legitimate behavior, or missing context.

Effective false positive handling keeps security teams focused on real risks, reduces repetitive investigation time, and improves detection quality. However, mislabeling can mask real vulnerabilities. An alert showing no impact during one check may still reveal a dangerous configuration, uncontrolled access permissions, or a change exploitable under different conditions.

Every decision must rely on evidence, asset scope, observation timestamp, detection conditions, and potential impact. Close an alert only with verifiable grounds. If a signal lacks sufficient data, keep it pending verification, request additional evidence, or route it to the appropriate owner. Suppressions must be scoped, time-bound, auditable, and re-evaluated when the environment changes.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish true positives, false positives, benign positives, duplicates, stale findings, and false negatives.
- Explain the impact of false positives on monitoring quality and remediation prioritization.
- Verify alerts using evidence, asset inventory, ownership, network context, and change history.
- Build a consistent triage workflow for attack surface findings.
- Distinguish alert closure, risk acceptance, suppression, and time-bound exceptions.
- Tune rules, scanners, and detection thresholds without losing the ability to detect real risks.
- Design deduplication, correlation, feedback loops, and regression tests.
- Measure precision, false positive rate, alert aging, and investigation effectiveness.
- Record decisions, owners, expiries, and alert-reopening conditions.

## 1. False positives in attack surface monitoring

A false positive is a result classified by a tool or process as a security finding that, upon verification, proves the described condition does not exist or fails to meet detection criteria. For example, a scanner reports an open management port on an IP address, yet that IP had already been transferred to another provider prior to the scan and no longer belongs to the organization.

Distinguish a false positive from a valid but low-severity alert. If a port is genuinely open yet permits only one approved source, the technical signal "port open" is accurate; risk evaluation requires additional context. If a service actually uses a self-signed certificate in production with an approved design exception, the configuration still exists. That is a valid finding under risk acceptance, not a false positive.

| Status | Meaning | Handling approach |
|---|---|---|
| True positive | Evidence confirms the detected condition and associated risk. | Investigate, prioritize, and remediate or obtain authorized risk acceptance. |
| False positive | The detected condition does not exist or the check inferred erroneously. | Close with evidence and root cause; fix the rule if needed. |
| Benign positive | Signal exists yet represents legitimate behavior per design or policy. | Record owner, scope, and rationale; monitor if residual risk exists. |
| Duplicate | The same issue is already represented by another finding. | Link records, keep one primary finding, and avoid double counting. |
| Stale finding | Evidence is outdated; the asset or state may have changed. | Rescan or re-verify before deciding. |
| Needs more evidence | Insufficient information to classify. | Keep open or move to investigation; request specific evidence. |
| False negative | Dangerous condition exists but the system failed to detect it. | Improve coverage, rules, and detection testing. |

A benign positive is not synonymous with a false positive. For instance, an actually open management port accessible only over an approved VPN. The technical signal is true, yet risk may be controlled by additional conditions. Closing it as a false positive loses visibility into an existing access surface.

## 2. Why do false positives occur?

False alerts can arise from data, algorithms, scanner configurations, interpretation logic, or environmental changes.

Common causes:

- **Incorrect asset attribution:** IP, domain, or cloud resource changed owners, was reused, or belongs to a provider.
- **Stale inventory data:** asset was decommissioned, yet the scanner retains old records.
- **DNS and CDN:** DNS returns multiple addresses, CDNs share IPs, or results vary by vantage point.
- **Context-poor checks:** scanner sees only banners, headers, or ports without verifying the real service.
- **Mis-fingerprinting:** proxies, honeypots, custom banners, or compatible services mislead product identification.
- **Mis-inferred versions:** vendor backport patches, vendor builds, or packages retain old version strings despite being patched.
- **TLS inspection:** intermediary devices swap certificates or terminate TLS, skewing origin assessment.
- **Incomplete scans:** timeouts, rate limits, packet loss, or failed authentication yield inaccurate results.
- **Changing environments:** deployments, failovers, autoscaling, or maintenance occur mid-scan.
- **Overly broad rules:** patterns or thresholds fail to distinguish legitimate from anomalous configurations.
- **Missing cross-signal correlation:** isolated alerts look risky, yet combined they represent a single approved change.
- **Multi-source duplicates:** multiple scanners flag the same endpoint or CVE on one asset.

Never classify a finding solely by its alert name. Understand what the tool observed, where, when, by which method, and what assumptions produced the conclusion.

## 3. Impact of false positives on security operations

False positives degrade operational effectiveness even without directly introducing vulnerabilities.

| Impact | Consequence |
|---|---|
| Alert fatigue | Analysts ignore or superficially handle new alerts. |
| Delayed handling | Real findings queue behind valueless alerts. |
| Misprioritization | Resources spent on non-existent problems. |
| Loss of trust | Owners lose confidence in scanner outputs. |
| Excessive suppression | Rules disabled or broadly excluded, raising false negatives. |
| Inaccurate reporting | Vulnerability counts and risk trends become inflated. |
| Repeated investigation | The same finding is re-verified repeatedly due to missing history and deduplication. |
| Unclear accountability | Alerts closed without owners, evidence, or rationale. |

The goal is not achieving zero false positives at any cost. An overly conservative detection system misses real risks. Balance precision, coverage, detection latency, and investigation cost.

## 4. Detection quality terminology and metrics

Measuring quality requires a dataset labeled by human or workflow verification.

- **True positive (TP):** alert representing a real issue.
- **False positive (FP):** alert not reflecting the issue described by the rule.
- **True negative (TN):** case with no issue where the system emits no alert.
- **False negative (FN):** real issue that the system fails to alert on.

Key metrics:

\[
Precision = \frac{TP}{TP + FP}
\]

Precision measures what share of issued alerts were confirmed accurate. Low precision can indicate overly broad rules, poor asset data, or missing context.

\[
False\ Positive\ Rate = \frac{FP}{FP + TN}
\]

False positive rate measures the share of negative cases mistakenly alerted. This metric requires an evaluated negative set; in live monitoring, TN is often hard to count completely because not all assets and states are observed.

\[
Recall = \frac{TP}{TP + FN}
\]

Recall measures the share of actual issues detected. Optimizing precision without tracking recall can cause systems to miss substantial risks.

\[
F1 = 2 \times \frac{Precision \times Recall}{Precision + Recall}
\]

F1 is the harmonic mean of precision and recall. Never use a single aggregate number as a substitute for evaluating by asset type, severity, or detection source.

Beyond these metrics, track alert volume, duplicate rate, triage time, evidence wait time, reopen rate, active suppressions, and expired suppressions awaiting review.

## 5. Alert triage workflow

Triage is the initial classification step to decide whether an alert needs investigation, owner routing, closure, or linking to an existing finding.

~~~mermaid
flowchart TD
    A[New alert] --> B[Validate source and evidence]
    B --> C[Resolve asset identity and owner]
    C --> D[Check time, scope and environment]
    D --> E[Correlate inventory, change and other signals]
    E --> F{Evidence sufficient?}
    F -->|No| G[Request evidence or rescan]
    G --> B
    F -->|Yes| H{Condition actually exists?}
    H -->|Yes| I{Approved and controlled?}
    I -->|No| J[True positive: investigate and remediate]
    I -->|Yes| K[Benign positive or accepted risk]
    H -->|No| L[False positive or stale/duplicate]
    J --> M[Record decision and owner]
    K --> M
    L --> M
    M --> N[Update rule, baseline and review date]
~~~

Detailed steps:

1. Verify detection source, timestamp, and alert identifier.
2. Inspect raw evidence, collection method, and reliability.
3. Determine actual asset, owner, environment, and lifecycle state.
4. Cross-check scan scope and testing authorization.
5. Check change records, deployments, maintenance, and approved configurations.
6. Correlate with DNS, certificates, cloud inventory, CMDB, logs, and other scanners.
7. Verify the detected condition using an appropriate independent check.
8. Classify the outcome and document rationale clearly.
9. Route true positives to owners for remediation; close false positives with evidence; record benign positives or accepted risks in proper states.
10. Update rules or suppressions when justified and assess impact on coverage.

Never close an alert simply because an owner says "this is expected." Require evidence of the asset, purpose, scope, expiry, and active controls.

## 6. Verifying asset identity and ownership

Many false positives stem from misattributing findings to assets. IPs may belong to CDNs, NAT gateways, cloud load balancers, providers, or other organizations. Domains may change registrars or point to new services. Cloud resource names may be reused.

When verifying, cross-check:

- Stable asset IDs where available, rather than relying solely on IPs or hostnames.
- Domain ownership, DNS history, and certificate SANs.
- Cloud account, subscription, project, region, and resource ID.
- Owner team, service catalog, and environment.
- Network ranges, NAT, CDN, reverse proxies, and hosting providers.
- When the asset was created, transferred, decommissioned, or reused.
- Permitted scan scope and ownership confirmation sources.

A public IP belonging to a CDN does not prove the origin server is protected. A scanner may observe an edge endpoint while the finding misattributes the technology to the backend. Identify the exact layer inspected and never infer origin state from edge banners.

If asset attribution remains uncertain, hold in a verification-needed status. Do not send remediation requests to an owner solely based on a similar-looking hostname or an IP previously owned by the organization.

## 7. Inspecting evidence and measurement quality

Evidence must suffice for another analyst to reproduce or understand why a decision was reached.

| Component | Content |
|---|---|
| Detection source | Scanner, sensor, rule ID, and version. |
| Observation time | Detection timestamp and collection timestamp. |
| Target | Asset ID, hostname, endpoint, port, or resource. |
| Scope | Environment, network zone, credentials, and test limits. |
| Method | Banner check, handshake, HTTP request, package scan, or API query. |
| Raw evidence | Redacted response, fingerprint, certificate metadata, or package metadata. |
| Inference | Condition the rule inferred from the evidence. |
| Confidence | Reliability and measurement limitations. |
| Reproduction | Safe way to re-verify. |

Do not rely on standalone screenshots when raw responses or timestamps are needed for reproduction. Never treat scanner output as absolute truth; scanners can rely on caches, stale threat intelligence, or heuristic fingerprints.

If verification checks could cause impact, use read-only methods or approved environments. Never perform deep exploitation to prove an alert if scope permits only inventorying or configuration checks.

## 8. Distinguishing false positives, benign positives, and accepted risks

This step is critical to avoid mistakenly closing real issues.

**False positive:** the reported condition does not exist. For example, a scanner misidentifies a version from a reverse proxy's banner while the origin server does not run that version.

**Benign positive:** the condition exists yet is controlled and fit for purpose. For example, a public health endpoint returns minimal status without sensitive data and is owner-approved.

**Accepted risk:** an actual risk exists, accepted by an authorized decision-maker within defined scope, duration, and conditions. For example, a legacy system needing compatible ciphers during migration; this is not a false positive.

**Duplicate:** the same condition already has a primary finding. Link the new alert to the primary finding while retaining distinct evidence and sources so coverage is not lost.

**Stale:** evidence no longer reflects current state. Re-verify rather than closing by default.

| Question | If yes | If no |
|---|---|---|
| Does the technical condition actually exist? | Assess risk level and controls. | Likely false positive; gather evidence. |
| Is the condition in scope and on an organizational asset? | Continue triage. | Verify attribution or mark out-of-scope per workflow. |
| Is there an approved policy/exception? | Check scope and expiry. | Do not assume benign. |
| Is there an equivalent primary finding? | Link as duplicate. | Create or keep a separate finding. |
| Is evidence fresh and reproducible? | Use for decision. | Rescan or mark stale. |

## 9. False positives in network and service monitoring

Network scanners often inspect ports, protocols, banners, TLS, DNS, and service fingerprints. Common misidentification scenarios:

- SYN scan reports a port open, yet the service rejects full connections.
- Firewalls return SYN-ACK or proxies respond on behalf of origins.
- Ports opened temporarily during maintenance or deployment.
- Services use custom banners or proxies mask backend versions.
- DNS round-robin returns multiple nodes with differing configurations.
- IPv4 and IPv6 exhibit different states.
- Health checks or honeypots identified by scanners as real services.
- TLS inspection swaps certificates along the inspection path.
- Load balancers distribute requests across backends running different versions.

Inspect from the right network vantage point, repeat at appropriate times, and identify the real endpoint. If a scanner observes only the edge, state clearly that the finding applies to the edge. Never assume backends share identical configurations.

For open ports, separate port state, actual service, reachable sources, and post-connection authorization. An open port is not automatically a vulnerability; an absent banner does not prove safety either.

## 10. False positives in vulnerability and version detection

Scanners can infer versions from banners, package metadata, file paths, or fingerprints. These sources do not always reflect actual patch state.

Causes:

- Vendors backport patches while keeping older version strings.
- Distributions alter package releases or build suffixes.
- Banners are replaced or hidden by proxies.
- Packages are installed yet unused at runtime.
- Dependencies are bundled in artifacts separately from package manager inventories.
- Scanners use overly broad CPE mappings.
- Advisories apply only to specific configurations or modules not enabled on the system.
- Patches were deployed, yet the scanner uses a stale cache.

Verification workflow:

1. Identify the actual product, package, vendor, and build.
2. Check the original advisory, affected range, fixed version, and applicability conditions.
3. Verify patch levels or vendor security backports.
4. Check whether the package sits on the runtime path or is an inactive artifact.
5. Check whether the affected feature/module is enabled.
6. Reconcile SBOM, package managers, image digests, and runtime evidence.
7. If needed, obtain vendor advisories or patch evidence from the owner.
8. Record the decision along with scanner version, advisory, and verification timestamp.

Do not close a finding simply because a package version looks newer or below a threshold. Cross-check vendor versioning schemes and backports.

## 11. False positives in cloud and configuration monitoring

Cloud posture scanners may flag public storage, permissive IAM, broad security groups, endpoint metadata, or missing encryption. Signals must be checked alongside policies, effective access, and network context.

Examples:

- A bucket has a public policy, yet specific objects cannot be read due to another policy layer; still evaluate effective permissions.
- A security group opens a port, yet route tables or network ACLs block the access path.
- A resource is flagged public due to stale tags or metadata.
- KMS encryption is provided by a platform layer while the scanner looks only for application-level keys.
- An IAM policy has wildcards, yet conditions or permission boundaries constrain effective permissions.
- A resource was deleted, yet inventory or cloud API caches retain the record.
- An out-of-scope region or account was inadvertently included in reports.

Do not rely on a single policy layer to conclude zero risk. Verify effective permissions and actual access paths using read-only APIs or platform-supported policy simulators. If a permissive configuration persists yet is mitigated at another layer, record the residual risk and verify whether that mitigating layer is stable, audited, and tamper-resistant.

## 12. False positives in DNS, certificate, and domain monitoring

Domain monitoring may emit alerts for subdomain takeover, dangling CNAMEs, new certificates, or unfamiliar hostnames.

Verify:

- Current DNS records and change history.
- Whether the CNAME target is genuinely unclaimed or already managed by the provider.
- Whether the provider response is a default page or custom content.
- Whether the domain is in scope and still has an owner.
- Whether the new certificate belongs to a valid CA and issuance workflow.
- Whether SANs contain old hosts due to wildcard or multi-SAN certificates.
- Whether Certificate Transparency logs exhibit delays, duplicates, or parsing errors.
- Whether DNS propagation and resolver caching produce divergent results.

Never attempt to claim a subdomain or create resources at a provider to verify takeover without explicit authorization. Rely on DNS evidence, provider configurations, and owner confirmation.

A record pointing to a valid vendor still needs an owner and a decommission process. Inability to prove takeover does not mean the record can be ignored.

## 13. False positives in application and API monitoring

Web scanners may report injection flaws, exposed admin interfaces, sensitive data, or missing security headers. Verify actual requests, responses, authentication states, and data.

Typical situations:

- Scanner detects stack-trace-like strings inside static help pages.
- Endpoint returns HTTP 200 with a login page body, misleading the scanner into assuming functionality is exposed.
- WAF blocks payloads and responds similarly to a vulnerable application.
- Test inputs are encoded or normalized prior to reaching sinks.
- Security headers are injected at the CDN while the scanner checks a different origin.
- APIs return sample data or placeholders resembling real data.
- Endpoints exist only in test environments, yet DNS mispointed.
- Rate limits alter responses across scan attempts.

Verify via controlled requests/responses, inspect sinks and code paths where authorized, and account for WAF/proxy layers. Never conclude a vulnerability solely from status codes or rule names. Likewise, never close an injection finding solely because a WAF blocked a payload; verify whether the backend application handles input safely.

## 14. Deduplication and correlation

Deduplication merges alerts representing the same issue to avoid duplicate work. Correlation combines multiple signals to reveal relationships among them.

A finding key may combine:

- Stable asset identifier.
- Finding type or rule ID.
- Affected component or endpoint.
- Vulnerable package/CVE or configuration path.
- Environment and scope.
- First seen/last seen.
- Scanner source and evidence fingerprint.

Do not deduplicate solely by title or hostname. Two services on the same host can have different configurations; the same CVE across two independent packages requires separate tracking if remediation differs.

Correlation can combine:

- Asset inventory and ownership.
- Change/deployment records.
- DNS, certificate, and cloud events.
- Vulnerability scanners and EASM.
- Network flows and service telemetry.
- CMDB, service catalogs, and dependency graphs.
- Threat intelligence and incident history.

When merging, preserve all evidence sources, observation timestamps, and scanner states. The primary finding should link to child alerts to maintain source traceability and prevent data loss.

## 15. Controlled suppression, allowlists, and exceptions

Suppression temporarily prevents a rule or finding from generating repeated alerts. It is useful when a signal is verified benign or covered by an approved exception. Suppression can also hide real vulnerabilities if scoped too broadly.

A suppression record needs:

- Specific rule or finding.
- Exact asset ID or resource scope.
- Rationale and evidence.
- Accountable owner.
- Policy-designated approver.
- Start date and expiration date.
- Conditions invalidating the suppression.
- Monitoring plan when assets, rules, or environments change.
- Link to ticket or risk acceptance where applicable.

Illustrative configuration example:

~~~yaml
suppression:
  rule_id: public-health-endpoint
  asset_id: service-prod-042
  scope:
    endpoint: /health/ready
    environment: production
  reason: "Endpoint returns only minimal status per approved design"
  evidence_ref: SEC-REVIEW-1842
  owner: platform-security
  approved_by: service-owner
  expires_at: 2027-02-28
  revalidate_on:
    - endpoint_change
    - ownership_change
    - rule_version_change
    - exposure_change
~~~

This example illustrates information fields, not a direct schema for any specific scanner.

Never apply wildcards across entire domains, subnets, accounts, or rules when evidence applies to a single endpoint. Never create non-expiring suppressions merely to reduce alert volume. Upon expiration, findings must automatically reopen or require re-verification per policy.

### 15.1. Suppression versus closing a finding

- **Close false positive:** verify the condition does not exist and record evidence.
- **Suppress benign alert:** signal exists yet is accepted within a specific scope; still requires owner and review.
- **Risk acceptance:** real risk accepted by an authorized party within an expiry window.
- **Mute notification:** reduces repeated notifications while the finding stays open and tracked.
- **Deduplicate:** links duplicate records without discarding evidence.

Using accurate statuses keeps reporting truthful and prevents exceptions from being misrepresented as zero-risk systems.

## 16. Safely tuning rules and scanners

When false positives recur, address the root cause in data sources or rules rather than repeatedly closing alerts manually.

Tuning steps:

1. Gather a set of verified alerts and a representative set of negative cases.
2. Identify characteristics separating true positives from false positives.
3. Inspect rule logic, regexes, thresholds, fingerprints, and input data.
4. Narrow the condition as tightly as possible.
5. Replay against historical data or test environments.
6. Evaluate before/after precision and recall.
7. Test across asset, environment, and configuration variants.
8. Approve rule changes and record versions.
9. Monitor alerts post-deployment.
10. Maintain a rollback plan if detection coverage drops.

Do not modify a rule to eliminate a single finding without understanding the root cause. Never disable an entire plugin or scanner solely because one alert category has high false positives.

If a scanner provides confidence scores, never rely on the score alone for decisions. Combine evidence, asset criticality, exposure, and exploitability.

## 17. Feedback loops from analysts and asset owners

Feedback must be standardized to improve rules and data. If each analyst logs reasons free-form, trend analysis becomes difficult.

A closure or adjustment reason taxonomy may include:

- Incorrect asset attribution.
- Out-of-scope asset.
- Stale inventory.
- Scanner fingerprint error.
- Vendor backport or version mapping.
- Expected and approved exposure.
- Duplicate finding.
- Temporary change window.
- Insufficient evidence.
- Rule logic defect.
- Detection coverage gap.
- Other with required explanation.

Feedback records should include finding ID, rule version, asset, reason code, evidence reference, analyst, owner, decision date, and review date. Never record only a free-text note like "not an issue."

Owners can supply configuration evidence and business context, but false-positive determinations require independent evaluation per workflow. For critical findings, require a second reviewer or security team confirmation.

## 18. Managing the finding lifecycle

Findings require clearly defined states and transitions.

~~~mermaid
flowchart TD
    A[New] --> B[Triage]
    B --> C[Investigating]
    C --> D[Confirmed]
    C --> E[False positive]
    C --> F[Benign positive]
    C --> G[Needs evidence]
    G --> C
    D --> H[Remediating]
    H --> I[Retest]
    I --> J[Closed]
    I --> K[Reopened]
    F --> L[Review due]
    L --> B
    E --> K
    K --> B
~~~

Disallow transitioning from New to Closed without rationale and evidence. Never delete false-positive findings from history; retain statuses to evaluate rule quality. If conditions change or scanners surface new evidence, findings can reopen.

Distinguish technical states from workflow states. For example, False positive is a detection conclusion; Suppressed is a notification state; Accepted risk is a risk-governance decision.

## 19. Regression testing and coverage assessment

Every rule adjustment risks eroding detection capability. Maintain a test suite covering:

- Representative true-positive samples.
- Verified false-positive samples.
- Boundary cases near thresholds.
- Different product versions and vendor builds.
- Assets behind CDNs, proxies, NAT, and load balancers.
- IPv4/IPv6, multi-region, and autoscaling setups.
- Varying DNS and certificate states.
- Changes after deployments and decommissions.
- Stale inventory and duplicate scenarios.
- Negative cases for out-of-scope assets.

Tests must confirm rules do not false-alert on negative samples while still catching true-positive samples. Retain redacted test fixtures, scanner versions, rule versions, and results.

If no ground-truth dataset exists, explicitly note limitations when reporting precision or false positive rates. Do not cite exact figures derived from unverified closed alerts.

## 20. Prioritizing triage by risk

Do not process all false positives strictly chronologically when you can triage by impact and missed-risk hazard.

Factors to consider:

- Internet exposure and reachability from untrusted sources.
- Asset criticality and processed data.
- Privilege level of the service or identity.
- Exploitability and evidence reliability.
- Prevalence of the finding across assets.
- Lateral movement or multi-tenant blast radius.
- Lifespan and change history.
- Consequences of mistakenly suppressing.
- Presence of public exploits or related attack activity.

A low-confidence alert tied to administrative identities or a public control plane may still warrant early verification. A recurring alert on a verified health endpoint can be handled via controlled tuning.

Risk scores must be explainable, auditable, and never obscure the severity of real findings. Do not lower priority solely because an alert fires frequently.

## 21. SLAs and operational metrics

Define SLAs by risk level and alert type rather than scanner source alone. Example operational framework:

| Tier | Example | Reference triage target |
|---|---|---|
| Critical | Indicators of public exposure on control planes or credentials | Immediately per incident procedure |
| High | Exposed administrative service or high-exploitability finding | Within current shift |
| Medium | Endpoint or configuration with risk needing verification | Per team SLA |
| Low | Metadata or low-impact signal requiring scheduled verification | Per owner backlog |

Actual timelines must follow organizational policy and on-call capacity. Do not treat this reference table as a formal SLA.

Metrics to track by rule, asset class, owner, and over time:

- Precision and false positive rate on labeled sets.
- Percentage of alerts needing additional evidence.
- Median/percentile time to triage.
- Duplicate and stale finding rates.
- Percentage of suppressions with valid expiries and owners.
- Count of expired suppressions not yet reviewed.
- Finding reopen rate.
- Rate of real findings later found to have been misclosed.
- Percentage of rule tuning backed by regression tests.
- Asset inventory and scanner coverage.
- Percentage of alerts lacking owners.

Do not reward teams merely for lowering alert counts. That incentivizes broad suppression or blunted rule sensitivity.

## 22. Practical scenario: scanner reports a public management console

A scanner detects TCP port 8443 on hostname ops.example.test and labels it as an exposed management console. Asset inventory lists the hostname under the platform team, yet DNS recently changed to point to a vendor-operated monitoring service. The owner states the endpoint is only for health checks.

Verify:

1. Which IP and service did the scanner observe, and when?
2. What did DNS return at scan time and currently?
3. Do certificate SANs, banners, and HTTP responses indicate an edge proxy or origin?
4. Does the port accept connections from the Internet, and what data does the endpoint actually return?
5. Are authentication, source restrictions, or vendor access policies enforced?
6. Which change record explains the DNS update and new service?
7. Does asset inventory include the owner and resource ID of the vendor endpoint?
8. Is the alert a true positive, benign positive, false positive, or stale finding?

A sound conclusion might be: the port is genuinely open on the vendor endpoint so the port exposure signal is accurate; however, the endpoint returns only minimal health state with verified source restrictions. Record this as a benign positive or accepted risk per policy, with owner, scope, and expiry. If the scanner misattributed the asset or misidentified the service, close the finding accordingly as a false positive with DNS, certificate, and endpoint identity evidence.

Never close solely because the owner says "it is a health check." Verify actual responses, access sources, and effective permissions.

## 23. Practical scenario: CVE false positive from vendor backport

A scanner flags a TLS library version below the affected threshold. The owner provides evidence that the distribution backported the security patch while keeping the old version string. Another image sharing the same tag was never rebuilt and carries a different digest.

Actions to take:

1. Retrieve actual image digests and package metadata from workloads.
2. Verify the vendor advisory and exact package release.
3. Cross-check changelogs/security patch identifiers.
4. Identify which images are actively running versus merely stored in the registry.
5. Inspect scanner mappings and package inventory data.
6. Close the finding only for the specific digests/packages with proven patches.
7. Keep the finding open for un-rebuilt or unverified images.
8. Adjust rule mappings if the scanner fails to recognize vendor backports.
9. Add regression fixtures for both patched and vulnerable builds.

Never apply a false-positive conclusion across all images sharing a tag when digests or package releases differ.

## 24. Checklist for handling a false positive

Before closing or suppressing, confirm:

- Finding has an ID, source, rule version, and observation timestamp.
- Asset is accurately identified and still in scope.
- Raw evidence is preserved and reproducible.
- Detected condition has been independently verified.
- Change records and owner context have been cross-checked.
- False positive is distinguished from benign positive, accepted risk, duplicate, and stale.
- Closure rationale includes a reason code and concrete evidence.
- Suppressions have narrow scope, owner, approver, and expiry.
- Rule tuning has regression tests and coverage evaluation.
- Reopen conditions exist when assets, rules, policies, or exposure change.
- Decision has a reviewer appropriate to the risk level.
- Dashboards and reports preserve finding history.

## 25. Quality review process for false positive handling

For a scanner group or monitoring program:

1. Select findings closed within a time period.
2. Sample false positives, benign positives, duplicates, and accepted risks.
3. Inspect evidence, reason codes, owners, and reviewers.
4. Identify rules or asset classes producing recurring false positives.
5. Trace root causes in inventory, scanners, rules, or workflows.
6. Review active suppressions and expirations.
7. Measure precision, recall, and operational metrics on labeled sets.
8. Inspect reopened findings and misclosed cases.
9. Run regression tests before tuning rules.
10. Record action items, owners, due dates, and verification results.

| Item | Question | Evidence |
|---|---|---|
| Classification | Was the finding category accurately distinguished? | Reason code and decision record. |
| Asset attribution | Are asset and owner accurate? | Inventory, DNS, cloud resource ID. |
| Evidence | Can the result be reproduced? | Raw observation, timestamp, and scan config. |
| Context | Were changes and environment checked? | Change record, deployment, and maintenance. |
| Suppression | Are scope, owner, approval, and expiry present? | Suppression record and review log. |
| Tuning | Are rule changes controlled? | Rule version, test set, and approval. |
| Coverage | Did false negatives increase? | Regression tests and recall evidence. |
| Lifecycle | Can findings reopen? | Reopen conditions and audit history. |
| Metrics | Do metrics use labeled datasets? | Measurement method and labeled sample. |
| Governance | Who is accountable for the decision? | Analyst, owner, reviewer, and due date. |

## 26. Common mistakes

**Closing alerts based solely on the owner's word.** Evidence is required to verify asset, condition, and controls.

**Treating all legitimate activity as false positives.** Signals may be true yet represent benign positives or accepted risks. Record the accurate status.

**Suppressing entire domains or subnets.** Broad scope can hide new assets or dangerous configurations. Restrict to specific assets and rules.

**Non-expiring suppressions.** Environments change and old exceptions become outdated. Enforce expiry and reviews.

**Optimizing only for precision.** Overly strict rules inflate false negatives. Track recall and coverage.

**Relying solely on version strings.** Vendor backports and proxies distort fingerprints. Verify package and patch evidence.

**Deduplicating by title.** Different findings can share identical titles. Use stable asset, component, rule, and scope keys.

**Not storing raw evidence.** Prevents reviewing decisions or investigating when findings recur. Retain redacted evidence.

**Disabling scanners after noisy alerts.** Strips coverage across all assets. Tune rules in a controlled way.

**Counting closed alerts as performance.** Closure volume does not reflect triage quality. Measure accuracy and post-review outcomes.

**Not reopening findings when environments change.** Suppressions and false positives can become invalid after deployments or owner transfers. Set revalidation triggers.

## 27. Completion criteria

A false positive handling process demonstrates quality when it can prove:

- Every alert is classified using a consistent taxonomy.
- Findings carry evidence, timestamps, sources, rule versions, and asset identities.
- Asset ownership, scope, and environment are verified.
- False positives are distinguished from benign positives, accepted risks, duplicates, and stale findings.
- Closure decisions have reason codes, rationale, and accountable individuals.
- Suppressions have narrow scope, owners, approvals, expiries, and reopen conditions.
- Rule tuning is tested against true-positive and false-positive samples.
- Precision and false positive rates are calculated on labeled data; recall and coverage are also tracked.
- Findings can reopen when evidence or environments change.
- Analyst feedback drives improvements in inventory, rules, and processes.
- Reporting does not incentivize closing alerts or suppressing merely to lower counts.
- Periodic review workflows and complete audit trails exist.

If evidence is insufficient to conclude, hold the finding in a verification-needed status. An uncertain determination must never be recorded as a false positive merely to clean up a dashboard.

## Key terms to remember

- **False positive:** an alert not reflecting the condition or issue described by the rule.
- **True positive:** an alert confirmed by evidence as a real issue.
- **False negative:** a real issue existing that the system failed to detect.
- **Benign positive:** a real signal representing legitimate activity under design or policy.
- **Accepted risk:** a real risk accepted by an authorized party within defined scope and duration.
- **Precision:** share of accurate alerts out of all alerts raised.
- **Recall:** share of actual issues detected.
- **False positive rate:** share of negative cases mistakenly alerted.
- **Triage:** initial classification and determination of handling steps.
- **Suppression:** temporarily preventing a specific alert from generating repeated notifications within defined scope.
- **Deduplication:** identifying and linking duplicate alerts.
- **Correlation:** combining multiple signals to understand an event or risk.
- **Stale finding:** a finding based on outdated evidence no longer guaranteed to reflect current state.
- **Regression test:** testing to ensure rule changes do not drop valid detections.
- **Asset attribution:** accurately identifying the asset, owner, and scope of a finding.
