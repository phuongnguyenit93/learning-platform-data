# Prioritizing Mitigations by Impact, Likelihood, and Exposure

CI/CD pipelines have many points requiring protection: repositories, workflows, runners, dependencies, secrets, artifacts, registries, and deployment environments. Team resources are always finite, so it is impossible to address every risk simultaneously or apply every control at the same level. A transparent prioritization approach is needed to decide which mitigations must be executed first, which can be scheduled, and which risks should be monitored or conditionally accepted.

Prioritization in pipeline security must weigh at least three factors: **impact** if the threat succeeds, **likelihood** under real conditions, and **exposure** of the asset or attack path. Impact indicates how severe the consequences are; likelihood indicates how realistic and feasible the attack path is; exposure indicates how many components, repositories, environments, or services could be affected.

These three factors help teams choose remediation order, yet scores are only decision-support tools. Every assessment must rely on actual configurations, effective permissions, operational evidence, and system context. A neat score cannot replace verifying that a job processing untrusted code truly receives no secrets or that deployed artifacts truly have verified provenance.

## 1. Purpose of prioritizing mitigations

Mitigation prioritization turns threat scenarios into ordered work items with owners and completion criteria. Outcomes should help the team answer:

- Which risks can cause the greatest damage to source code, credentials, artifacts, or production?
- Which attack paths are easily reachable, have few prerequisites, or are actively being exploited?
- Does a weakness affect a single job or can it propagate across multiple repositories and environments?
- Which controls reduce the most risk within reasonable time and cost?
- What evidence is required to confirm a mitigation works?
- What residual risk remains after applying mitigations, who owns it, and when must it be re-evaluated?

Do not prioritize solely by raw finding counts from scanning tools. A high-severity alert that is unreachable in the current architecture may warrant different handling than a minor permission misconfiguration allowing pull request code to grab a registry write token. Nor should prioritization rely solely on ease of fix; quickly fixing low-impact issues can create a sense of progress while leaving high-impact unauthorized release paths open.

The goal is reducing real risk to the software supply chain and keeping the release process verifiable, operable, and recoverable.

## 2. Three factors used for assessment

### 2.1 Impact

Impact describes the consequences if a scenario occurs and existing controls fail to stop it. For CI/CD pipelines, consider multiple dimensions:

- **Confidentiality:** source code, secrets, signing keys, customer data, or configuration info could be exposed.
- **Integrity:** workflows, dependencies, artifacts, or deployment configs could be modified without authorization.
- **Availability:** runners, registries, or the CI/CD platform could go down, delaying releases and recovery.
- **Business operations:** insecure software could reach users, production services could be disrupted, or releases might require recall.
- **Compliance and accountability:** the organization might be unable to prove build provenance, approval authority, or deployment actions.

Assess both direct consequences and cascading consequences. For example, leaking a repository read-only token may expose source code; leaking a token with publish rights to a shared registry can lead to substituting artifacts consumed by many services. The same incident type yields different impact depending on permissions and scope.

### 2.2 Likelihood

Likelihood reflects how realistic it is for a scenario to succeed. Consider:

- Is the entry point reachable from the Internet, forks, internal users, or only a controlled system?
- What permissions or prerequisites does the adversary need?
- Can code execute automatically in a job or does it require a separate approval step?
- Are credentials present in the execution environment, and what are the token's lifetime and permission scope?
- Are exploits or abuse patterns documented for that type of component?
- Are existing controls reliable, tested, and monitored?

Do not equate likelihood with vulnerability severity in a database. A vulnerability with a high CVSS score still requires evaluating reachability, actual version, configuration, exploitability, and the component's role in the pipeline. Conversely, a misconfiguration may have no CVE yet create a direct attack path.

### 2.3 Exposure

Exposure indicates how broadly an asset or attack path can be reached and how far an incident can spread. Common factors include:

- **Reachability:** public, from internal network, only via runners, or only by granted identities.
- **Resource scope:** a single job, a single repository, multiple repositories, shared registry, cloud account, or multiple environments.
- **Usable permissions:** read, write, publish, sign, approve, or deploy.
- **Propagation potential:** a shared dependency or workflow can affect numerous projects.
- **Exposure duration:** how long credentials live, how many jobs reuse a runner, how long a bad artifact can be pulled.
- **Detectability and containment:** whether behavior can be recognized, revoked, or isolated rapidly.

Exposure is not merely system count. An internally accessible endpoint with write access to a release registry can have broader impact scope than a public service that only reads non-sensitive data. Record both reachability and permission scope to avoid evaluating solely on "public" or "internal" labels.

## 3. Distinguishing impact, likelihood, and exposure

The three factors are related yet answer different questions. Avoid double-counting the same attribute.

| Factor | Core question | Example |
|---|---|---|
| Impact | If successful, how severe is the loss? | Malicious artifact deployed to production |
| Likelihood | How feasible is executing the attack path? | Pull request runs automated scripts in a job holding credentials |
| Exposure | How many assets or environments can be reached or affected? | Token with write access to a registry shared across many projects |

For instance, "a token with write access to the entire registry" mainly increases exposure and can elevate impact because multiple services depend on it. "A token issued to every pull request" increases likelihood because many untrusted inputs have opportunities to reach the token. "A registry hosting images running in production" increases potential impact if images are substituted.

When a single factor affects multiple dimensions, document the rationale explicitly and avoid duplicate scoring. Exposure can describe the breadth of the attack path, while impact describes consequences for critical assets within that scope.

## 4. Qualitative rating scales

A five-level scale gives teams a shared language. The levels below are examples; organizations must calibrate them to their sensitivity levels and operational requirements.

### 4.1 Impact scale

| Level | Description | Pipeline example |
|---|---|---|
| 1 – Very low | Minor, localized, easily recoverable effect | Non-sensitive metadata error in an experimental job |
| 2 – Low | Affects a small team, touches no release rights or sensitive data | A validation job briefly disrupted, easily rerun |
| 3 – Medium | Affects one repository or non-production environment, requires notable remediation effort | Insecure dependency in a staging service |
| 4 – High | Can affect release artifacts, critical credentials, or multiple services | Publish token leaked, artifact recall required |
| 5 – Very high | Can compromise broad production, admin rights, or release chain integrity | Production deploy identity or shared signing process controlled |

### 4.2 Likelihood scale

| Level | Description | Reference indicators |
|---|---|---|
| 1 – Rare | Requires multiple hard-to-meet conditions and existing controls are verified | Restricted entry point, no known feasible execution path |
| 2 – Unlikely | Possible but requires significant additional privileges or prerequisites | Requires compromising a privileged account and bypassing independent controls |
| 3 – Possible | Plausible attack path exists, some controls lower success chance | Job runs external code but has isolation and restricted permissions |
| 4 – Likely | Easily reachable entry point or weak controls, few prerequisites | Every pull request runs on a runner with useful credentials |
| 5 – Very high / imminent | Path observed, actively exploited, or virtually lacking effective controls | Credentials already exposed, active exploit, or config allows direct action |

Likelihood ratings must tie to a timeframe or review cycle, such as the next quarter or before the next release. When quantitative data is lacking, record it as a substantiated estimate rather than presenting it as exact statistical probability.

### 4.3 Exposure scale

| Level | Description | Reference indicators |
|---|---|---|
| 1 – Very narrow | One isolated resource, no significant propagation path | An experimental job with no secrets |
| 2 – Narrow | One repository or one dedicated runner pool | Single project, limited read permissions |
| 3 – Moderate | One project group or one shared environment | Team registry or shared staging |
| 4 – Broad | Multiple repositories, multiple services, or shared publish/deploy rights | Workflow template or token used across many projects |
| 5 – Very broad | Organization-wide, multiple environments, or central release infrastructure | Admin cloud account, shared signer, or CI/CD control plane |

Scope must evaluate both entry paths and potentially affected assets. A dedicated runner might serve only one repository, yet if it holds credentials with rights across a shared cloud account, actual exposure remains broad.

## 5. Calculating priority scores

A simple way to standardize discussion is assigning each factor a score from 1 to 5 and computing:

\[
R = I \times L \times E
\]

Where:

- \(I\): Impact score.
- \(L\): Likelihood score.
- \(E\): Exposure score.
- \(R\): Reference priority score, ranging from 1 to 125.

Illustrative bands can be used:

| Score R | Priority level | Suggested handling direction |
|---|---|---|
| 1–19 | Low | Monitor, document, and handle in normal planning |
| 20–49 | Medium | Place in backlog with owner and deadline |
| 50–79 | High | Schedule early mitigation, track progress regularly |
| 80–125 | Very high | Urgent remediation priority or apply immediate containment |

These thresholds are not mandatory standards. Organizations should calibrate them after applying them to several real scenarios and aligning with risk appetite. Scores are neither probabilities nor monetary loss figures; they merely support relative ordering of scenarios rated on the same scale.

Recording rules to apply:

1. Document the rationale for each score alongside configs, logs, tests, or evidence sources.
2. If information is missing, mark low confidence and assign verification tasks; never assign low scores just to finish the table.
3. Never let an average score mask an extreme impact. Minimum priority rules can be set for special cases.
4. Record inherent risk prior to controls separately from residual risk post-controls.
5. Revisit scores when permissions, architecture, threat intelligence, or exposure change.

For example, a scenario with \(I=5\), \(L=4\), \(E=5\) yields \(R=100\), falling in the very high band. A scenario with \(I=5\), \(L=2\), \(E=2\) yields \(R=20\), falling in the medium band by formula. However, if the second scenario involves production signing keys or can break the entire trust chain, the organization can enforce a rule elevating priority. Document exceptions and rationale so decisions remain auditable.

## 6. Applying special priority escalation rules

Certain risks require elevated handling even when the composite score is not yet high:

- The attack path is actively being exploited or credentials have already been exposed.
- Untrusted code can access production secrets, signing keys, or deploy rights.
- A single identity holds administrative rights across multiple repositories, registries, or environments.
- Release artifacts can be substituted without deployment verifying digests or provenance.
- A workflow change can bypass gates and grant itself release permissions without independent review.
- It is impossible to identify which artifact is running or impossible to revoke/roll back after a major incident.
- Signs indicate audit logs or evidence were modified, deleted, or disabled.

These rules are escalation triggers, not conclusions that an incident has occurred. When compromise indicators or exposed credentials appear, trigger appropriate incident response alongside risk scoring.

## 7. Example assessment of CI/CD risks

The table below illustrates applying the rating scale. Numbers are hypothetical for practice; they do not describe a specific live system's configuration.

| Scenario | I | L | E | R | Reference priority |
|---|---:|---:|---:|---:|---|
| Untrusted pull request runs job with publish secret | 5 | 4 | 5 | 100 | Very high |
| Build token has shared registry write permission | 5 | 3 | 4 | 60 | High |
| Third-party action uses mutable tag across many repositories | 4 | 3 | 4 | 48 | Medium, consider escalating |
| Long-lived runner retains workspaces and caches across jobs | 4 | 3 | 3 | 36 | Medium |
| Missing provenance verification at deploy step | 5 | 3 | 5 | 75 | High |
| Audit missing a minor descriptive field on test job | 2 | 2 | 1 | 4 | Low |

### 7.1 Pull request with publish secret

Impact is very high because credentials allow writing release artifacts. Likelihood is high if code from forks executes automatically in a job with secrets. Exposure is broad if the token holds rights over a shared registry. Priority mitigations are removing secrets from untrusted jobs, separating permissions per job, using short-lived credentials, and testing that the job cannot publish.

### 7.2 Build token able to write shared registry

Impact is high because artifacts can be substituted. Likelihood depends on whether the token is present in runners, logs, caches, or build processes. Exposure is broad because the registry is consumed by many services. Priority mitigations are scoping write permissions per repository, separating publish jobs, locking artifacts by digest, and enabling anti-overwrite controls where appropriate.

### 7.3 Third-party action using mutable tag

Impact can be high because the action runs in the pipeline and can access job data. Likelihood depends on provider permissions, exposure, and how the action is updated. Exposure is broad if the action is used across many repositories. Priority mitigations are pinning to inspected commit hashes, maintaining an approved actions allowlist, and establishing an intentional update process.

### 7.4 Shared long-lived runner

Impact depends on job data and credentials, while likelihood depends on how workspaces, caches, and processes are cleaned. Exposure increases if multiple repositories or jobs with different trust tiers share the runner. Priority mitigations are ephemeral runners, isolating pools by trust tier, and verifying environment destruction lifecycles.

### 7.5 No provenance verification before deploy

Impact is very high if unknown-origin artifacts can enter production. Likelihood depends on registry write permissions and how artifacts are selected. Exposure can be broad when the same deployment process is reused across many services. Priority mitigations are enforcing verification of digest, signature, builder identity, workflow, and source conditions before granting deploy permissions.

### 7.6 Missing low-importance audit field

If the missing field does not impair tracing identity, artifact, approval, or environment, impact may be low. However, if that field is the sole link between a workflow run and an artifact, priority must rise. Assessment depends on investigative needs and actual audit requirements.

## 8. Selecting mitigations by risk reduction

Once order is established, select mitigations aligned with the attack path and protection goal. Not every risk requires adding a new tool. Many risks drop sharply by fixing permissions, separating jobs, or altering release flows.

Mitigations can be grouped as follows:

| Mitigation type | Purpose | Examples |
|---|---|---|
| Preventive | Block unauthorized actions before they occur | Workflow reviews, least privilege, isolated runners, dependency pinning |
| Detective | Recognize anomalous behavior or state | Secret scanning, audits, role change alerts, runner monitoring |
| Impact-limiting | Reduce blast radius if one layer is bypassed | Short-lived tokens, per-repo roles, segregated registries, restricted network egress |
| Verification | Accept only policy-compliant outputs | Digests, signatures, provenance, policy gates |
| Recovery | Return system to trusted state post-incident | Credential revocation, rebuilds, rollbacks, runner isolation |

When comparing mitigations, examine:

- Reduction in likelihood or impact.
- Scope of protected assets and number of closed attack paths.
- Implementation time and operational complexity.
- Compatibility with the platform and development workflow.
- Maintenance, update, and monitoring costs.
- Verifiability through independent evidence.
- New risks introduced by the mitigation itself.

Prioritize mitigations that reduce multiple risks at once. For instance, separating build and deploy privileges both lowers credential abuse likelihood and limits blast radius if the build runner is compromised. Ephemeral runners reduce cross-job persistence risks. Enforcing provenance verification at deployment protects every artifact passing through that consumption point.

Never treat purchasing or enabling a tool as the final outcome. A mitigation is considered effective only when properly configured, enforced on the live release path, and backed by evidence demonstrating unauthorized actions are blocked or detected.

## 9. Assessing effectiveness and phasing mitigation rollout

Work can be organized into three cadences:

**Immediate action:** for exposed credentials, untrusted jobs holding release secrets, overly broad deploy permissions, substitutable unverified artifacts, or compromise indicators. Interim measures can include revoking tokens, disabling risky jobs, locking publish rights, or requiring additional approvals. Durable remediation must follow.

**Short-term risk reduction:** addressing weak configurations with notable scope such as shared runners, unpinned dependencies, unreviewed workflow templates, overly broad registry write rights, or missing critical gates. Each item requires an owner, deadline, and verification criteria.

**Planned improvements:** upgrading measurement, automating audits, standardizing provenance, expanding SBOMs, improving recovery tests, and retiring legacy exceptions. These still need deadlines and accountable owners, even if they do not always block releases immediately.

Execution order should account for technical dependencies. For example, enforcing provenance verification prior to deploy requires first having a builder producing trusted provenance, managed signing identities, and deployed verification policies. Rollout can be phased: generate evidence, verify in observe mode, resolve drift, and then switch to enforce mode.

An action plan can include these fields:

| Field | Content |
|---|---|
| Risk ID | Identifier linked to the threat scenario |
| Pre-control score | I, L, E, and rationale |
| Mitigation | Concrete configuration, process, or tool change |
| Owner | Accountable team or role |
| Due date | Target date and interim milestones |
| Dependencies | Prerequisites in permissions, services, platforms, or changes |
| Completion evidence | Logs, configurations, test results, or verification reports |
| Residual risk | Post-mitigation score and rationale |
| Decision | Mitigate further, time-bound acceptance, transfer, or avoid risk |

## 10. Assessing pre-control and post-control risk

Distinguish inherent risk from residual risk.

- **Inherent risk** is the risk level before accounting for the specific controls being evaluated.
- **Residual risk** is the risk level remaining after accounting for deployed controls with operational evidence.

Never subtract points merely because a control is documented or exists as a platform feature. Inspect effective configurations and test. For example, if a workflow declares read permissions while an external token is still injected into the job, effective permissions may exceed expectations. If provenance is generated yet the deploy step does not verify it, that control does not meaningfully reduce the risk of deploying spoofed artifacts.

A post-control assessment approach:

1. Identify the initial attack path and primary weakness.
2. Confirm the mitigation is deployed on the exact target component.
3. Test the prior scenario's success conditions.
4. Record blocking, alerting, or impact-limiting outcomes.
5. Re-score likelihood, impact, and exposure based on outcomes.
6. Explicitly document remaining limitations and assumptions.

For example, after removing publish tokens from test jobs, the likelihood of stealing tokens via pull requests drops sharply. However, if the publish job still uses a token with write access across the entire registry, impact and exposure of a publish-job compromise remain high. Residual risk must reflect both facts.

## 11. Risk acceptance decisions

Not all risks can be completely eliminated. Risk acceptance is an authorized, time-bound, and fully informed decision. It is not a way to ignore findings or leave backlog items open indefinitely.

An acceptance record must document:

- Related scenario and assets.
- Residual risk score and level of uncertainty.
- Rationale why additional controls cannot or need not be deployed yet.
- Active compensating controls.
- Authorized risk owner accepting the risk.
- Expiration date or review date.
- Conditions forcing the decision to reopen, such as architectural changes or active exploitation emerging.

Risks involving production secrets, signing keys, administrative rights, or unauthorized artifact release capabilities must be escalated to appropriate authorities. Teams implementing controls should not unilaterally accept risks exceeding their authority.

Options include avoiding risk by removing an unnecessary flow or integration; mitigating via controls; partially transferring via suitable contracts or services; or accepting residual risk per process. Risk transfer does not eliminate the organization's responsibility to assess configurations and permissions.

## 12. Factoring exposure into prioritization decisions

A common mistake is looking only at one component's severity while ignoring how that component is reused. In CI/CD, a shared workflow template, internal action, runner pool, token, or registry can cause one small change to affect many projects.

When assessing exposure, map:

- Which repositories use shared workflows or actions?
- Which jobs share runners, caches, or network segments?
- Which credentials hold rights across multiple repositories or cloud accounts?
- Which registries are consumed by many services?
- Which artifacts are deployed into multiple environments?
- Which identities can sign or approve across multiple artifact types?
- Do audits and alerts cover every release point?

Prioritize privilege concentration points capable of creating cascading impacts. For example, a single OIDC role shared across many workflows can pose greater risk than multiple separate roles holding identical rights scoped per repository and environment. Widely reused actions require stricter review, version pinning, and change monitoring.

Dependency graphs can help spot high-impact components: nodes represent repositories, workflows, runners, credentials, registries, and environments; edges represent data flows, permissions, or dependencies. Nodes with many sensitive edges need priority review, especially when holding write or deployment rights.

## 13. Tracking metrics to verify prioritization effectiveness

Metrics should measure both remediation progress and actual risk reduction. Useful metrics include:

- Count of very-high risks lacking interim containment.
- Time from detecting exposed/at-risk credentials to revocation or permission restriction.
- Percentage of untrusted-code jobs running without secrets and publish/deploy rights.
- Percentage of runners meeting isolation, lifecycle, and update policies.
- Percentage of dependencies/actions pinned or verified per policy.
- Percentage of release artifacts with valid SBOMs, provenance, and signatures.
- Percentage of deployments verifying digests, builders, and provenance before running.
- Count of overdue or ownerless exceptions.
- Percentage of completed mitigations backed by test evidence.
- Reduction in residual risk after each control rollout cycle.

Do not optimize a single metric in isolation. For example, cutting findings by disabling scanners makes reports look cleaner without reducing risk. A high artifact signing rate does not prove trusted origin if signers are uncontrolled. Closed ticket counts do not reveal whether controls actually block attack paths.

Track trends over multiple cycles, analyze recurring risks, and spot-check random artifacts or deployments to confirm evidence matches reality.

## 14. Prioritization workflow from finding to verification

An operational workflow can include:

1. **Record scenario:** describe entry point, adversary, permissions, assets, and consequences.
2. **Gather evidence:** workflow configs, token permissions, runner logs, dependencies, registries, provenance, and audits.
3. **Score three factors:** impact, likelihood, and exposure; record confidence.
4. **Apply escalation rules:** check active exploitation, sensitive credentials, admin rights, and release paths.
5. **Select mitigations:** identify weaknesses to close and preventive, detective, limiting, or recovery measures.
6. **Plan execution:** assign owners, due dates, dependencies, and acceptance criteria.
7. **Implement and test:** inspect effective configs, test scenarios, and record outcomes.
8. **Score residual risk:** update scores and limitations post-control.
9. **Monitor and revisit:** reopen assessments upon changes or new evidence.

This flow can be represented as follows:

~~~mermaid
flowchart TD
    A["Record threat scenario"] --> B["Gather evidence"]
    B --> C["Assess impact, likelihood, exposure"]
    C --> D{"Escalation condition met?"}
    D -->|Yes| E["Contain risk immediately"]
    D -->|No| F["Order by risk level"]
    E --> G["Select mitigation and owner"]
    F --> G
    G --> H["Implement controls"]
    H --> I["Test and verify"]
    I --> J["Assess residual risk"]
    J --> K["Monitor and review"]
~~~

During an active incident, do not wait to complete the entire scorecard before acting. Apply safe containment, preserve evidence, and trigger incident response. Full scoring can continue once the emergency is under control.

## 15. Assessment worksheet and remediation plan template

The following template can be used per scenario:

~~~text
Risk ID:
Scenario name:
Repository / workflow / environment:
Assets:
Entry point and trust boundary:
Adversary and capabilities:
Prerequisites:
Existing evidence:

Impact (I: 1-5):
Rationale:
Likelihood (L: 1-5):
Rationale:
Exposure (E: 1-5):
Rationale:
Score R = I x L x E:
Priority level:
Assessment confidence:

Escalation conditions:
Immediate containment:
Long-term mitigation:
Owner:
Due date:
Dependencies:
Completion evidence:
Test results:

Residual risk:
Handling decision:
Approver:
Review date:
~~~

A summary table can help teams compare scenarios:

| ID | Scenario | I | L | E | R | Owner | Due | Status |
|---|---|---:|---:|---:|---:|---|---|---|
| PIPE-01 | Untrusted job accesses secrets | 5 | 4 | 5 | 100 | Platform Security | Urgent | Needs containment |
| PIPE-02 | Shared publish token overly broad | 5 | 3 | 4 | 60 | CI/CD Platform | Prioritized plan | In progress |
| PIPE-03 | Missing provenance check at deploy | 5 | 3 | 5 | 75 | Release Engineering | Prioritized plan | Needs gate rollout |

IDs and scores in the table are examples only. When used, replace them with data from the real system and link to corresponding evidence, tickets, or risk acceptance records.

## 16. Common mistakes when prioritizing mitigations

- **Using CVSS scores alone:** ignoring permissions, reachability, component role, and pipeline blast radius.
- **Assessing impact without analyzing attack paths:** assuming every vulnerability leads straight to production.
- **Ignoring shared exposure:** failing to recognize workflows, runners, tokens, or registries shared across multiple projects.
- **Double-counting a factor:** adding scope into impact and then adding it again as an independent consequence.
- **Scoring without evidence:** turning unknowns into low risk just to close assessments easily.
- **Choosing mitigations by tool popularity:** buying a new scanner while job permissions or credentials remain overly broad.
- **Closing tickets right after enabling a feature:** failing to verify the control works on the real release path.
- **Conflating inherent and residual risk:** lowering scores before controls are deployed and tested.
- **Open-ended risk acceptance:** lacking accountable owners, expiration dates, or reopening conditions.
- **Failing to update when systems change:** priority scores no longer reflect current permissions, repositories, and environments.

## 17. Completion criteria for a prioritization cycle

A prioritization cycle can serve as a solid basis for coordinating rollout when:

1. Threat scenarios describe entry points, assets, privileges, and consequences.
2. Impact, likelihood, and exposure are assessed separately with rationale.
3. Assumptions and evidence gaps are documented.
4. Escalation rules for critical situations are applied.
5. Chosen mitigations map to attack paths and desired risk reduction.
6. Every work item has an owner, deadline, dependencies, and completion evidence.
7. Residual risk is assessed after controls operate and handled by authorized owners.
8. A schedule or concrete trigger exists for re-evaluation.

If scores fail to reflect severity, document the rationale and decision to escalate priority. The method aims to support consistent decisions, not force every situation into a single number.

## 18. Frameworks and reference materials

The following references can support risk assessment and prioritization:

- **NIST SP 800-30 Rev. 1, Guide for Conducting Risk Assessments:** guidance on conducting information system risk assessments.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** secure software development practices across the lifecycle.
- **OWASP Risk Rating Methodology:** method for assessing risk based on likelihood and impact.
- **OWASP CI/CD Security Cheat Sheet:** risks and controls specific to CI/CD pipelines.
- **SLSA:** framework for strengthening assurance of build processes and artifact provenance.
- **in-toto:** model for describing and verifying steps in the software supply chain.

Reference frameworks provide common methodology and vocabulary. Organizations must calibrate rating scales, priority thresholds, and acceptance rules to their architecture, assets, compliance requirements, and risk appetite. Every final decision must have an owner, rationale, and operational evidence.
