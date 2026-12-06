# Evaluating Scorecards and Software Standards via Selected Plugins or Tools

> **Chapter:** Platform Governance  
> **Module:** DEVOPS_BACKSTAGE  
> **Scope:** building a mechanism to evaluate each Component's compliance with software standards in Backstage; selecting an appropriate plugin or external tool, collecting evidence, scoring, enforcing access control, and feeding results into continuous improvement workflows.

## 1. Objectives and Context

A developer portal is only useful when information in the Software Catalog helps teams make decisions. The Catalog reveals which services exist, who owns them, which System they belong to, and where documentation lives. However, complete metadata alone does not prove a service meets testing, security, observability, backup, or operational standards.

Scorecards turn platform standards into observable checks. Users can inspect which requirements a Component meets, which evidence is missing, how severe the gap is, and what action to take next.

After this lesson, learners will be able to:

1. Distinguish scorecards, software standards, policy gates, and status dashboards.
2. Select Backstage plugins or external tools based on data sources, extensibility, access control, and operating cost.
3. Define measurable criteria, sources of truth, evidence, owners, and update cadences.
4. Design weighted scoring models without allowing averages to mask critical failures.
5. Integrate results from the Catalog, CI/CD, testing, security scanners, TechDocs, and observability.
6. Surface results on the right Components and to authorized users while protecting sensitive data.
7. Manage exceptions with rationale, approvers, expiries, and remediation plans.
8. Use scorecards to prioritize improvements and track trends over time.

### 1.1. What Problem Do Scorecards Solve?

Suppose an organization operates hundreds of services. Teams may use different practices for ownership, testing, vulnerability scanning, dashboards, runbooks, and release workflows. The platform team needs to answer:

- Which services lack clear ownership?
- Which production Components lack operational documentation?
- Which pipelines skip mandatory security checks?
- Which services lack health signals or alerts?
- Which evidence has expired or no longer maps to the current release?
- Which teams need support before a new standard is enforced?

Scorecards aggregate these answers against a unified set of criteria. They surface gaps and improvement actions; they do not replace deep technical reviews, security assessments, or accountable owners' decisions.

### 1.2. Distinguishing Four Concepts

| Concept | Purpose | Example |
|---|---|---|
| Software standard | Describes organizational expectations | Production services must have an owner, runbook, and CI |
| Scorecard | Measures compliance using evidence | 7/9 criteria met; backup evidence missing |
| Policy gate | Decides whether to allow an action | Block release while unresolved Critical vulnerabilities exist |
| Dashboard | Displays status, trends, and distributions | Compliance rate by System or Group |

A Component may achieve a high overall score yet remain blocked from releasing if it violates a hard gate. Scorecard scores provide holistic evaluation; policy gates block specific actions based on risk.

## 2. Defining Evaluation Scope and Targets

Before choosing a plugin, decide precisely which assets the scorecard evaluates and at what points in time.

### 2.1. Selecting Entity Kinds

The Backstage Software Catalog commonly manages entities such as:

- **Component:** services, websites, libraries, or applications.
- **API:** interfaces exposed by Components.
- **System:** groups of Components and APIs serving a capability.
- **Resource:** databases, queues, buckets, or infrastructure resources.
- **Group/User:** accountable teams and identities.

Do not apply the same checklist to every kind. For instance, deployment and on-call criteria fit production services; a shared library may require versioning, release process, and ownership checks without needing a runtime dashboard.

Determine applicability by kind, type, lifecycle, criticality, or standardized organizational metadata. Avoid vague conditions like "important service" unless backed by explicit fields or deterministic rules.

### 2.2. Segmenting Profiles by Risk Level

Example:

| Profile | Target | Requirement set |
|---|---|---|
| Prototype | Experimental, not serving production | Owner, repository, contact channel |
| Standard service | Active development or routine operations | Catalog, CI, tests, docs, observability |
| Production critical | Business-critical services | All standard service checks plus security, SLOs, backup, restore, incident readiness |
| Shared library | Packages consumed by multiple Components | Owner, versioning, releases, dependencies/security, docs |

Profiles are organizational policies, not automatic Backstage attributes. Define who can assign profiles, review procedures, and change history.

### 2.3. Selecting Time Scope

Scorecards can reflect:

- **Current snapshot:** the latest state of a Component.
- **Release-time state:** evidence bound to a commit/image digest.
- **Trends:** scores and criteria changing across days/weeks/months.
- **Portfolio view:** aggregations by Group, System, or profile.

Never mix evidence from different timestamps without recording timestamps. A security scan on an older commit does not prove the currently running image has been scanned.

## 3. Defining Verifiable Standards and Criteria

Good standards specify the condition, verification method, data source, and remediation action on failure.

### 3.1. Reference Standard Categories

| Category | Example criteria | Evidence source |
|---|---|---|
| Ownership & Catalog | Valid owner, System, lifecycle, and required metadata | Software Catalog |
| Documentation | TechDocs, runbooks, and support guides | TechDocs/repository |
| CI/CD | Standard pipeline exists and latest run passed | CI provider |
| Quality | Unit/integration tests and quality thresholds met | CI/test reports/quality tools |
| Security | Dependency scans, SAST, and critical findings resolved | SAST/SCA/container scanners |
| Supply chain | Artifact provenance, SBOM, and appropriate signing | Build platform/registry |
| Operations | Required dashboards, alerts, logs, and traces | Observability platform |
| Reliability | SLOs, backup/restore evidence, and incident runbooks | SLO/backup/incident tools |
| Release | Promotion workflow, approvals, and rollback procedures | CD/GitOps platform |
| Access | Repository, deployment, and portal permissions follow least privilege | SCM/IAM/audit systems |

Not every Component needs to meet every criterion. Use profiles and applicability rules to avoid evaluating targets unfairly.

### 3.2. Writing Well-Structured Criteria

Each criterion should answer:

1. **What:** what condition must be satisfied?
2. **Why:** which risk or value is governed?
3. **Scope:** which entity types/profiles does it apply to?
4. **Source:** which system is the source of truth?
5. **Evidence:** what data proves compliance?
6. **Freshness:** how long is the evidence valid?
7. **Evaluation:** what is the check logic and threshold?
8. **Severity:** what is the impact if unmet?
9. **Owner:** who resolves failures?
10. **Remediation:** what is the next step?

For example, a "has owner" criterion is insufficient if it only checks that `spec.owner` is non-empty. It must confirm the entity reference resolves to an existing Group/User, has an accountable owner, and does not point to an inactive team.

### 3.3. Avoiding Unmeasurable Criteria

Phrases like "good code," "secure service," or "complete docs" cannot be evaluated automatically without explicit checks.

Translate them into verifiable conditions:

- "Good code" → required test suite passes, and organization-chosen quality thresholds are met.
- "Secure service" → scan of the current release has no unaccepted findings exceeding the severity gate.
- "Has documentation" → entity has a valid TechDocs reference and a published runbook accessible by operations.
- "Has monitoring" → dashboards and alerts are linked and contain data within the recent window.
- "Has backups" → successful backup exists and restore drill evidence is still valid.

Do not hard-code universal coverage percentages or evidence ages. Select thresholds based on risk, SLOs, and internal policies, and document them in the standard's version.

### 3.4. Combining Software Templates to Prevent Errors Upfront

Software Templates/Scaffolder provide a mechanism to generate services using platform skeletons and conventions. Templates can pre-populate catalog descriptors, owner fields, TechDocs structure, pipelines, test workflows, and standard config files. This is a preventive control: helping new Components start compliant when created.

Scorecards are a detective control: they verify actual state after repository creation and throughout the lifecycle. Never mark a check PASS solely because a Component was originally scaffolded from a template. The template may have become outdated or the repository may have drifted since. Evidence should validate current reality—for example, that the owner resolves, the pipeline exists, TechDocs builds cleanly, and policy files remain valid.

You can record template ID/version in metadata or build provenance for traceability. Organization-specific annotations must use a private namespace and be validated; do not treat them as built-in Backstage annotations. For legacy services not created from templates, apply the same outcome criteria and offer a migration path rather than automatically failing them for lacking template provenance.

## 4. Choosing Evaluation Plugins or Tools

Three common approaches exist. They can be combined, provided each fact type has a single authoritative source.

### 4.1. Tech Insights Plugin in the Backstage Ecosystem

Tech Insights is an option in the Backstage community ecosystem for collecting facts and displaying checks/scorecards on entities. Its conceptual model typically consists of:

- **Fact retriever:** collects data from the Catalog or integrated systems.
- **Fact:** collected value with entity context and timestamp.
- **Check:** rule evaluating a fact against conditions.
- **Scorecard/check result:** check outcome tied to an entity.
- **Frontend plugin:** displays status and actionable details for users.

This fits well when an organization wants evaluation integrated directly in the portal and can write retrievers/checks for its own data sources.

Before adopting, verify package versions, backend/frontend APIs, retriever registration, result persistence, and compatibility with your deployed Backstage version. Community plugins can change APIs between releases; never copy configuration from a different version without verification.

### 4.2. Building a Custom Plugin or Scorecard Service

Choose a custom approach when:

- Business standards are highly specialized.
- Custom exception or approval workflows are required.
- Multiple data sources are unsupported by existing plugins.
- Complex evaluation logic across Systems, tenants, or profiles is needed.
- Strict control over evidence storage, auditing, and access control is required.

Separate data collection, fact normalization, policy evaluation, and UI rendering in the architecture. Avoid embedding evaluation logic inside React components or calling external systems directly from the browser.

### 4.3. Using Specialized External Tools

Certain criteria are better evaluated by dedicated tools:

| Need | Tool categories |
|---|---|
| Code quality and coverage | SonarQube or equivalent quality platforms |
| SAST/SCA and vulnerabilities | Snyk, GitHub/GitLab security, or organization-chosen scanners |
| Supply-chain posture | SBOM, provenance, signing, and OpenSSF Scorecard for applicable repos |
| CI/CD | GitHub Actions, GitLab CI, Jenkins, or internal build platforms |
| Kubernetes/IaC policies | OPA/Conftest, policy engines, or admission controllers |
| Observability/SLOs | Prometheus/Grafana or existing observability platforms |
| Backup/restore | Backup systems, database platforms, and restore drill records |

Backstage can surface statuses or link out to authoritative tools. Do not re-implement scanner domain logic inside a plugin when the source tool already produces reliable results with a suitable API.

### 4.4. Selection Matrix

| Selection criterion | Tech Insights/plugin | Custom plugin/service | External tool |
|---|---|---|---|
| Native Catalog experience | Strong when compatible | Tailored to needs | Requires UI/link/API integration |
| Custom standards | Via suitable retrievers/checks | High flexibility | Depends on API/export |
| Specialized data sources | Needs adapters | Needs adapters | Often built-in |
| Operations | Follows plugin lifecycle | Owned by platform team | Per vendor/tool |
| Exception workflows | Depends on plugin support | Fully customizable | May be built-in |
| Audit/permissions | Must verify implementation | Proactive design | Depends on tool and integration |
| Cost | Integration/ops effort | Development and maintenance cost | Licensing, infra, and integration |

### 4.5. Questions Before Deciding

- Can facts be retrieved against stable entity references?
- Do APIs support read-only service accounts?
- Does the data include timestamps, commits, image digests, or release IDs?
- Can FAIL be distinguished from UNKNOWN and collection errors?
- Are permissions enforced by user/group/resource?
- Can API call frequency and rate limits be controlled?
- Can audit trails and policy change histories be preserved?
- Can standardized data be exported or migrated if tools change?
- Who maintains adapters when external APIs change?

## 5. Designing Scorecard Data Architecture

Use a unified data flow so results remain comparable across sources.

~~~text
Backstage Software Catalog
          |
          | entityRef, kind, owner, profile
          v
   Scorecard Orchestrator
          |
          +------ Catalog facts
          +------ CI/CD adapter
          +------ Security adapter
          +------ TechDocs adapter
          +------ Observability adapter
          +------ Backup / SLO adapter
          |
          v
   Normalized Fact Store
          |
          v
   Policy / Check Evaluator
          |
          +------ PASS / FAIL
          +------ UNKNOWN / NOT_APPLICABLE
          +------ EXEMPT with approval
          |
          v
   Scorecard Result + Evidence
          |
          +------ Backstage entity page
          +------ Portfolio dashboard
          +------ CI/CD policy gate (if configured)
          +------ Remediation workflow
~~~

### 5.1. Using Entity References as the Join Key

Every fact must bind to a stable Catalog identifier, typically an entity reference comprising kind, namespace, and name. Never join solely on display names, as they can collide or change.

If external systems use repository slugs, project IDs, or cloud resource IDs, maintain a governed mapping to `entityRef`. Catalog annotations can support mapping, provided annotations are standardized and validated.

Example Component metadata:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API for processing orders
  annotations:
    github.com/project-slug: acme-platform/orders-api
    backstage.io/techdocs-ref: dir:.
    acme.io/scorecard-profile: production-service
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  system: commerce
~~~

In this example, `acme.io/scorecard-profile` is an organization-specific annotation, not a default Backstage annotation. SCM annotations must match the active integration. Owner and System must point to valid entities.

### 5.2. Normalizing Facts

A fact should contain at least:

| Field | Meaning |
|---|---|
| entityRef | Evaluated Component/API/System |
| factId | Stable fact name |
| value | Typed value or state |
| source | Source system |
| collectedAt | Collection timestamp |
| validUntil | Expiration timestamp if applicable |
| sourceVersion | Commit, build, scan, or release ID |
| evidenceRef | Link or ID to supporting evidence |
| collectorVersion | Adapter/retriever version |
| error | Normalized collection error, free of secrets |

Do not store booleans alone. For example, a `criticalVulnerabilityCount` fact should retain the count, severity policy, scan ID, and scan timestamp so readers understand why a check failed.

### 5.3. Distinguishing Statuses

Use explicit statuses:

- **PASS:** fresh evidence confirms the check passed.
- **FAIL:** valid evidence shows the condition is unmet.
- **UNKNOWN:** missing data, query failure, expired evidence, or unavailable source.
- **NOT_APPLICABLE:** criterion does not apply to this profile/entity under defined rules.
- **EXEMPT:** an approved, non-expired exception is active.

Never turn an API error into a service FAIL. If the scanner is unreachable, the status is UNKNOWN/collection error; if the scanner runs successfully and reports violations, the status is FAIL.

## 6. Building Criteria and Weights

### 6.1. Example Production Service Profile

The table below is a discussion starter. Weights, thresholds, and hard gates must be tailored to organizational policy.

| ID | Criterion | Weight | Severity | Source |
|---|---|---:|---|---|
| C01 | Owner exists and resolves | 10 | Critical | Catalog |
| C02 | TechDocs/runbook published | 10 | High | TechDocs |
| C03 | Latest standard pipeline succeeded | 10 | High | CI/CD |
| C04 | Required test suite passed | 10 | High | CI/test reports |
| C05 | No unresolved Critical findings | 20 | Critical gate | Security scanner |
| C06 | Artifact has SBOM/provenance per policy | 10 | High | Build/registry |
| C07 | Valid dashboard and alert links | 10 | High | Observability |
| C08 | SLO or health objective declared | 5 | Medium | SLO platform |
| C09 | Valid backup/restore evidence | 10 | Critical for applicable profiles | Backup platform |
| C10 | Release/rollback process documented | 5 | Medium | CI/CD/TechDocs |

The example weights total 100. For libraries or prototypes, profiles may exclude runtime/backup criteria per approved applicability rules.

### 6.2. Scoring Model

A simple model:

\[
Score = 100 \times
\frac{\sum weight_i \text{ of PASS criteria}}
{\sum weight_i \text{ of all applicable criteria}}
\]

- FAIL awards zero points.
- UNKNOWN stays in the denominator and is not counted as PASS; also display the count of criteria missing evidence separately.
- NOT_APPLICABLE is excluded from the denominator only when profile rules allow it.
- EXEMPT is handled strictly per exception policy; display it separately so viewers do not mistake it for PASS.

Example: 8 applicable criteria total weight 80; 6 PASS criteria total weight 60; 1 FAIL of weight 10 and 1 UNKNOWN of weight 10. The score is 75/100, yet the output must display "1 FAIL, 1 UNKNOWN" and must not be treated as fully compliant.

### 6.3. Hard Gates Independent of Score

Certain criteria must not be offset by high scores elsewhere:

- Critical vulnerabilities exceeding policy threshold.
- Unidentified owner for a production service.
- Missing backup/restore evidence for systems classified as critical.
- Production artifacts lacking mandatory provenance/signatures.
- Permission or secret exposures violating security requirements.

Possible overall decisions:

- **Compliant:** meets score threshold and all hard gates.
- **Needs attention:** below score threshold or has non-critical violations.
- **Blocked:** failed one or more hard gates.
- **Incomplete:** contains UNKNOWN results affecting the decision.

Never hide Blocked or Incomplete states behind a single aggregate score.

### 6.4. Checking Evidence Freshness

Each criterion has its own validity window:

| Evidence | Freshness considerations |
|---|---|
| Catalog owner | Checked on entity change and periodic sync |
| CI pipeline | Bound to a specific commit/branch or release |
| SAST/SCA | Bound to commit/image digest and scan time |
| TechDocs | Bound to source revision and publish timestamp |
| Observability | Data present within the recent window |
| Backup/restore | Per backup schedule and restore drill cadence |
| Provenance/SBOM | Bound to artifact digest |

Expired evidence becomes UNKNOWN or stale per policy. Never keep a criterion PASS indefinitely based on a single historical success.

## 7. Example Tool-Neutral Policy Specification

The YAML sample below is an illustrative structure for describing policies, not an official schema for Tech Insights or any specific plugin. When implementing, translate fields into the API/schema of your chosen tool.

~~~yaml
policy:
  id: production-service-v1
  title: Production Service Standard
  appliesTo:
    kind: Component
    type: service
    profile: production-service
  scoring:
    passWeight: weighted
    unknownCountsAsPass: false
  criteria:
    - id: owner-resolved
      title: Valid owner
      weight: 10
      severity: critical
      source: catalog
      fact: owner.resolved
      operator: equals
      expected: true
      freshness: 24h
      remediation: Add an owner pointing to a valid Group

    - id: pipeline-success
      title: Pipeline passed
      weight: 10
      severity: high
      source: ci
      fact: latestRequiredPipeline.status
      operator: equals
      expected: success
      freshness: 24h
      remediation: Fix pipeline failure and re-run

    - id: no-critical-vulnerability
      title: No unresolved Critical findings
      weight: 20
      severity: critical
      source: security
      fact: openCriticalCount
      operator: equals
      expected: 0
      freshness: 24h
      hardGate: true
      remediation: Remediate or request a policy exception

    - id: techdocs-published
      title: TechDocs published
      weight: 10
      severity: high
      source: techdocs
      fact: published
      operator: equals
      expected: true
      freshness: 7d
      remediation: Fix build/publisher and publish documentation
~~~

`freshness` in this example is an illustrative time bound. Use units, syntax, and operators supported by your actual policy engine. Do not load this file directly into a plugin without converting and validating its schema.

## 8. Integrating Scorecards into Backstage

### 8.1. With Tech Insights or Existing Plugins

General workflow:

1. Verify plugin compatibility with your Backstage version and repository package manager.
2. Install required frontend/backend packages per the exact release documentation.
3. Register plugins/routers/backend modules matching the current app structure.
4. Define fact retrievers for each data source.
5. Register checks and applicable profiles per entity.
6. Configure access control, secret references, timeouts, and retries.
7. Mount UI cards onto entity pages or overview pages.
8. Test with entity fixtures covering PASS, FAIL, and UNKNOWN states.
9. Verify results do not leak data across unauthorized users.
10. Deploy to staging before rolling out to the shared portal.

Package names, import paths, backend registration, and config keys change across plugin versions. Follow documentation matching the locked release in your repository; do not assume one snippet works across all Backstage versions.

### 8.2. With a Custom Plugin or Service

Structure into modules:

- **Catalog resolver:** receives entity refs, reads metadata and profiles.
- **Collectors/adapters:** fetch facts from CI, scanners, TechDocs, observability, and backups.
- **Normalizer:** transforms varied responses into a common fact schema.
- **Evaluator:** applies policy versions, weights, freshness, hard gates, and exceptions.
- **Evidence store:** persists sources, timestamps, versions, results, and links.
- **API layer:** serves entity-level and portfolio-level scorecards.
- **Frontend:** displays scores, statuses, evidence, and remediation.

Keep the evaluator decoupled from the UI so identical logic can run in the portal, CI/CD, and reporting.

### 8.3. With External Tools

Choose among three synchronization patterns:

**Pull:** the Backstage backend calls external tool APIs on a schedule or when a page opens. Simple to start, but requires rate-limit, timeout, cache, and credential management.

**Push:** CI/CD or source tools send signed/authenticated results to the scorecard service after each build/scan. Results stay close to releases and easily attach commits/digests, but require webhook authentication, replay protection, and deduplication.

**Scheduled aggregation:** a periodic job collects from multiple sources, normalizes facts, and updates scorecards. Suited for large portfolios and avoids calling every API on page load, though data lag must be surfaced clearly.

A hybrid model often works best: push for CI/security evidence, pull for Catalog metadata, and scheduled aggregation for observability/backups.

### 8.4. Never Call External Tools Directly from the Browser

Credentials for SCM, scanners, or cloud APIs must reside in the backend or a secret manager. The frontend should only call access-controlled portal APIs. The backend should:

- Use read-only service identities wherever possible.
- Restrict endpoints, projects, and repository scopes.
- Never log secrets or sensitive payloads.
- Apply timeouts, retries with backoff, and rate limiting.
- Normalize source errors into UNKNOWN/collection errors.
- Cache per entity and freshness; never share caches if results depend on user permissions.
- Track request IDs and evidence sources.

## 9. Displaying Scorecards and Remediation Actions

### 9.1. Entity Page

A helpful scorecard should display:

- Active profile and policy version.
- Overall score and evaluation timestamp.
- Counts of PASS, FAIL, UNKNOWN, and EXEMPT criteria.
- Blocking hard gates.
- Evidence source, timestamp, and related release/commit.
- Accountable owner.
- Remediation instructions and links to source systems.

Do not show red/green indicators alone. Users need to know why a criterion failed and which evidence must be updated.

### 9.2. Portfolio Dashboard

Aggregating by Group/System/profile helps the platform team spot trends:

- Percentage of compliant Components by team.
- Most frequently failing criteria.
- Count of stale or UNKNOWN evidence.
- Open hard gates.
- Mean time to remediate.
- Progress by policy version.
- Expiring exceptions.

When comparing teams, use the same profile and policy version or call out differences explicitly. Never rank teams by a single number when service scopes, criticalities, and applicability differ.

### 9.3. Remediation Workflow

Every FAIL should trigger an actionable workflow:

1. State the criterion and impact.
2. Identify the evidence and timestamp.
3. Assign an owner based on the Catalog or organizational workflow.
4. Link to guides, templates, or runbooks.
5. Set a deadline based on severity.
6. Re-evaluate once the source changes.
7. Close remediation only when fresh evidence passes, not merely when a user clicks "resolved."

Scorecards should not become leaderboards to punish teams lacking data. Their goal is to make standards visible, guide teams to the right sources, and drive risk-based improvements.

## 10. Identity, Access Control, and Security Governance

Scorecards can contain sensitive data such as vulnerabilities, internal repositories, backup status, operational weaknesses, and critical systems. Design permissions from the start.

### 10.1. Role- and Resource-Based Access

Example:

| Role | Appropriate permissions |
|---|---|
| Developer | View scorecards for authorized Components and related remediation |
| Component owner | View detailed evidence, update remediation, or request exceptions |
| Platform team | Manage policies/profiles and view portfolio within responsibility scope |
| Security team | View security findings/evidence within authorized scope |
| Approver | Approve exceptions per policy |
| Portal admin | Administer plugins/config; not implicitly authorized to override all policy decisions |

Role names are illustrative. Map them to actual identity resolvers, User/Group entities, and permission policies.

### 10.2. Enforcing Authorization in the Backend

- Authenticate users and resolve identities consistently.
- Check entity read permissions before returning scorecards/evidence.
- Enforce separate permissions for sensitive fields or detailed findings.
- Never rely on hiding cards or fields in the frontend.
- Protect direct APIs, exports, portfolio dashboards, and caches alike.
- Prevent users from guessing entity refs to read scorecards of restricted Components.
- Audit policy changes, exceptions, and administrative actions.

### 10.3. Managing Secrets and Integrations

- Store tokens in a secret manager or environment secret store.
- Use read-only scopes and separate credentials per source.
- Rotate tokens and monitor expirations.
- Never place tokens in Catalog annotations, template parameters, logs, or TechDocs.
- Enforce TLS, endpoint allowlists, and network policies.
- Maintain a revocation plan if an integration credential is suspected compromised.

### 10.4. Preventing Evidence Spoofing

For push integrations/webhooks:

- Verify signatures or sender identities.
- Validate timestamps and protect against replays.
- Bind evidence to repository/project, commit, and artifact digest.
- Process events idempotently to avoid double-counting.
- Never trust scores submitted from the frontend.
- Retain raw references or checksums per audit requirements.
- Distinguish raw scanner outputs from policy-engine interpretations.

## 11. Exceptions, Waivers, and Standard Changes

Not every criterion fits every service. However, skipping a criterion must never be done by deleting checks or manually tweaking scores.

### 11.1. When Is an Exception Needed?

Examples:

- A legacy service cannot immediately migrate to standard pipelines.
- A vendor system does not support a specific telemetry type.
- A criterion does not apply to a library or batch job.
- A finding has a security-approved remediation timeline.
- An external dependency does not yet supply evidence.

### 11.2. Required Exception Fields

An exception should include:

- Entity/profile and criterion ID.
- Business/technical justification.
- Scope and accepted risk.
- Compensating controls.
- Requester and authorized approver.
- Start date and expiration date.
- Remediation ticket/owner.
- Review schedule and revocation conditions.

Expired exceptions must revert to FAIL/UNKNOWN per policy, never auto-renew. Critical gates may only be waived if security policy permits and with proper authority.

### 11.3. Versioning Policies

When changing weights, thresholds, or fact sources:

1. Increment the policy version.
2. Document rationale and effective date.
3. Dry-run on a representative set of Components.
4. Compare before/after results.
5. Assess impact on hard gates and exceptions.
6. Notify owners and approvers.
7. Retain historical results tagged by policy version.

Never compare scores across two policy versions as if the formula remained unchanged. Dashboards must display the active standard version.

## 12. Operations, Observability, and Troubleshooting

### 12.1. Monitoring the Evaluation Pipeline

Recommended signals:

| Metric/log | What to know |
|---|---|
| Collector success/failure | Which sources are failing to collect |
| Collection duration | Whether jobs exceed expected runtime |
| Fact freshness lag | How far behind evidence is from sources |
| UNKNOWN count | Which criteria lack data |
| Evaluation duration | Whether the policy engine is slowing down |
| API latency/errors | Portal user experience |
| External API rate limits | Whether provider limits are being hit |
| Evidence write failures | Whether results persist completely |
| Policy version distribution | Which profiles/versions Components follow |
| Exception expiry | Which waivers are expiring soon |

Separate collector failures from criterion failures. An unresponsive scanner is UNKNOWN; a scanner returning violations above threshold is FAIL.

### 12.2. Runbook When Scorecards Stop Updating

1. Check the policy version and last evaluation timestamp.
2. Verify the entity ref/profile and Catalog metadata.
3. Inspect collector schedules, logs, credentials, and rate limits.
4. Confirm whether the external source has new results.
5. Check fact normalization and source version.
6. Inspect evaluator/check errors and evidence persistence.
7. Check frontend/API caching and refresh logic.
8. Re-run against a single Component fixture before re-running the entire portfolio.
9. Verify PASS/FAIL/UNKNOWN states and hard gates.
10. Document root cause and time to recovery.

Never manually edit scores to hide data failures. For emergency overrides, use audited, time-bound exceptions.

### 12.3. Runbook for Anomalous Score Drops

If many Components drop in score after a release:

- Check whether the policy version changed.
- Inspect collector mappings/normalizers.
- Check whether source APIs changed schemas or permissions.
- Compare raw facts against normalized facts.
- Reproduce using one representative Component.
- Pause new policy promotion if hard gates might be mis-evaluated.
- Fix the adapter/policy and recalculate within a controlled scope.
- Save before/after results to explain the fluctuation.

## 13. Rollout Process from Prototype to Production

### Phase A — Discover

1. Select a representative set of Components.
2. Interview owners, platform, security, and operations.
3. Gather current standards and evidence sources.
4. Classify criteria into hard gates, weighted checks, and informational.
5. Define profiles and applicability.

### Phase B — Design

1. Write criteria with conditions, sources, freshness, severity, and remediation.
2. Select plugins/tools and integration patterns.
3. Design fact schemas, entity mappings, and policy versions.
4. Define access controls and secret handling.
5. Set score thresholds and UNKNOWN/EXEMPT rules.

### Phase C — Prototype

1. Integrate one Catalog source and one CI/security source.
2. Create PASS, FAIL, UNKNOWN, and NOT_APPLICABLE fixtures.
3. Render the scorecard on an entity page.
4. Verify evidence links and remediation.
5. Test permissions across multiple users/Groups.
6. Measure collection and query times.

### Phase D — Pilot

1. Expand to one System or service group.
2. Run scorecards in observe-only mode before enabling release gates.
3. Collect owner feedback.
4. Tune criteria causing false positives or missing evidence.
5. Verify exception workflows and policy versioning.
6. Report coverage, freshness, and remediation times.

### Phase E — Operate

1. Publish standards and accountable owners.
2. Schedule collection tailored to each source.
3. Enable hard gates progressively by roadmap and risk level.
4. Monitor freshness, collector failures, and exception expiries.
5. Review policies periodically.
6. Retire low-value criteria and replace them with stronger evidence checks.

## 14. Lab Exercise: Building a Scorecard for a Production Service

**Scenario:** The Platform team wants to evaluate production services in the `commerce` System. The portal already has Software Catalog, TechDocs, and a pipeline plugin. The organization uses a security scanner and an observability platform.

### Tasks

1. Select 3 fixture Components: a compliant service, a service missing docs, and a service with security findings.
2. Identify owner, System, lifecycle, and scorecard profile for each entity.
3. Write at least 8 criteria spanning Catalog, CI, security, TechDocs, and operations.
4. Mark which criteria are hard gates and which contribute to the weighted score.
5. Document source of truth, fact ID, freshness, and remediation for each criterion.
6. Choose between Tech Insights, a custom plugin, or external tools; justify using the matrix in Section 4.
7. Design a fact schema including entity ref, source, `collectedAt`, `sourceVersion`, and `evidenceRef`.
8. Calculate scores for fixtures with PASS/FAIL/UNKNOWN; demonstrate that UNKNOWN is never treated as PASS.
9. Display the scorecard on the entity page and a Group/System dashboard.
10. Test access controls as developer, owner, platform, and security users.
11. Simulate a scanner timeout and confirm the result becomes UNKNOWN.
12. Simulate a hard-gate failure and confirm the status becomes Blocked despite a high total score.
13. Create an exception with approver, rationale, expiry, and remediation ticket.
14. Revoke a test user's access and verify APIs/caches no longer return evidence.
15. Write a release record for the initial policy version.

### Output Template

| Field | Value |
|---|---|
| Entity ref | |
| Profile | |
| Policy version | |
| Evaluation time | |
| Overall score | |
| PASS / FAIL / UNKNOWN | |
| Hard gate status | |
| Evidence freshness | |
| Exception ID/expiry | |
| Owner/remediation | |
| Permission test | PASS / FAIL |
| Decision | Compliant / Needs attention / Blocked / Incomplete |

### Self-Assessment Questions

1. Why can a score of 90/100 still be Blocked?  
   *Because an important hard gate failed; high averages must not offset critical violations.*

2. Should a scanner timeout be recorded as FAIL or UNKNOWN?  
   *UNKNOWN or collection error; there is no evidence proving the service violated the standard.*

3. Why does every fact need `sourceVersion` and `collectedAt`?  
   *To tie evidence to the exact commit/release and determine whether it is still fresh at evaluation time.*

4. Why should scanner APIs never be called directly from the browser?  
   *Credentials could leak, unified authorization is hard to enforce, and rate limits cannot be controlled.*

5. When should you use an existing plugin, custom plugin, or external tool?  
   *Based on compatibility, fact sources, workflows, permissions, auditing, and maintenance cost.*

6. Why must exceptions have expiration dates?  
   *So waivers do not become permanent exemptions and someone remains accountable for remediation.*

## 15. Scorecard Acceptance Checklist

**Standards**

- [ ] Applicable entity kinds/types/profiles are defined.
- [ ] Each criterion specifies condition, source, evidence, freshness, severity, and remediation.
- [ ] Hard gates are separated from overall scores.
- [ ] PASS, FAIL, UNKNOWN, NOT_APPLICABLE, and EXEMPT are distinguished.
- [ ] Policies are versioned with change history.

**Integrations**

- [ ] Plugins/tools are compatible with the Backstage release.
- [ ] Facts join via stable entity references.
- [ ] Adapters handle timeouts, retries, rate limits, and schema errors.
- [ ] Evidence carries timestamps and source versions.
- [ ] Secrets are used only in the backend with least privilege.
- [ ] External services are never called directly from the browser using secret credentials.

**Permissions and Security**

- [ ] Backend verifies read permissions for scorecards and evidence.
- [ ] Users only view resources within their authorized scope.
- [ ] Caches do not leak data across users.
- [ ] Webhooks/push evidence are authenticated and replay-protected.
- [ ] Exceptions have approvers, rationale, expiries, and auditing.
- [ ] Exports/dashboards enforce identical permission rules.

**Operations**

- [ ] Dashboards track collectors, freshness, UNKNOWNs, and evaluation errors.
- [ ] Runbooks exist for stale scorecards and anomalous scores.
- [ ] Remediation workflows and owners are established.
- [ ] Pilot evaluated before enabling hard gates.
- [ ] Policies reviewed and communicated to affected teams.

**Expected outcome:** every Component has an explainable scorecard backed by fresh, traceable evidence. Developers know what to improve; owners know who is accountable; platform and security teams see how standards are applied. Scorecards drive consistent decisions when paired with policy gates, backend authorization, and time-bound exception workflows.
