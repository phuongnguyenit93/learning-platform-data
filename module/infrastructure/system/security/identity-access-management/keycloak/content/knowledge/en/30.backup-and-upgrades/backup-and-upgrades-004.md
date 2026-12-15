# Choosing Target Versions and Reading Upgrade Guides

## Objectives and Scope

Upgrading Keycloak starts with a decision: **which version is the system currently running, which version is it moving to, via which path, and with which mandatory changes?** Swapping an image tag and checking whether the service starts tests only a tiny fraction of that decision.

Keycloak sits between users, applications, and identity sources. Changes to tokens, logout, MFA mechanisms, attribute mappings, or admin permissions can impact many systems even while the process runs and health checks stay green. Choosing a target version is therefore risk management for the identity platform, not merely picking a newer software package.

After this lesson, you will be able to:

- Document the source version profile and a well-grounded set of target candidates.
- Distinguish release notes, migration changes, and per-release configuration docs.
- Review changes across the entire source-to-target span, including undeployed intermediate releases.
- Translate an upgrade note into actions, evidence, and tests.
- Identify prerequisites for the database, topology, providers, themes, and relying parties.
- Lock in a reproducible decision using a specific release, pinned artifacts, and stop criteria.

This content belongs to the **Backup and Upgrades** chapter and applies to Keycloak as a centralized identity platform with OIDC/SAML, users, roles, groups, MFA, federation, and multi-tenancy. Examples are application-language agnostic and do not depend on Java or Spring. This lesson focuses on target selection and reading guides; actual rollout plans must further specify schedules, ownership, and recovery runbooks.

## 1. A Target Version Is a Set of Decisions

### 1.1. A Version Number Alone Does Not Describe the System

Two environments running the same Keycloak release can still differ in enabled/disabled features, proxy settings, database, caches, providers, themes, and deployment infrastructure. Therefore, "tested this version" has value only when you know which component set was tested.

The target profile should include:

```text
Specific Keycloak distribution and release
Selected artifact/image digest
Effective build options and feature flags
Corresponding server configuration
Database and infrastructure dependencies
Custom providers/themes and their versions
Operator/deployment tooling if used
Protocols, clients, and integrations that must keep working
```

This is the deployable and verifiable unit. Some components remain unchanged from the source, yet keeping them unchanged also requires compatibility justification.

### 1.2. "Latest" Is Information for Discovery

The [Keycloak Downloads](https://www.keycloak.org/downloads) page provides artifact types and links to archived releases. Use official sources to identify candidates, then record an exact release. A `latest` address or mutable tag is not a stable identifier for an upgrade cycle.

If a new patch appears after rehearsal, explicitly decide the revised change scope. Never swap out a rehearsed artifact for another during the deployment window while keeping old verification conclusions.

Similarly, never infer bug-fix support windows from the fact that an old release remains downloadable in the [Downloads archive](https://www.keycloak.org/downloads-archive). Artifact availability and a distribution channel's maintenance commitment are two separate facts to verify independently.

### 1.3. Identify the Right Distribution and Support Source

Before comparing candidates, record whether the system runs upstream Keycloak or a distribution with separate policies. If you have a support contract, cross-check the lifecycle, supported configurations, and upgrade paths of that exact vendor.

Do not apply support statements from one product to every container image containing Keycloak. Nor should you infer an LTS policy solely from release numbering or experience with another ecosystem.

The goal is a concrete answer: who supplies the required fixes, on which branch, and for the timeframe the organization needs to operate?

## 2. Start from the Actual Source Version

### 2.1. Do Not Look Only at Desired Manifests

In a running system, desired manifests may differ from running artifacts. An incomplete rollout, custom build, or un-updated node can leave a cluster heterogeneous.

Establish a baseline from verifiable sources:

| Item | Information to Record | Why It Affects Target Selection |
|---|---|---|
| Server | Actual release running on nodes, distribution | Defines starting point and migration span |
| Artifact | Digest/checksum, origin, and build revision | Distinguishes standard builds from customized ones |
| Configuration | Effective parameters, build/runtime options | Spots deprecated options and relied-upon defaults |
| Features | Feature flags and status per source release | Identifies areas whose behavior may change or be removed |
| Database | Engine, version, size, and operational traits | Assesses compatibility and migration duration |
| Topology | Node count, sites, cache, proxy, and deploy mechanism | Determines which update strategies can be used |
| Customizations | Providers, themes, email assets, dependencies | Checks whether compatible artifacts exist |
| Integrations | OIDC/SAML clients, LDAP, IdPs, SMTP, automation | Identifies owners and mandatory tests |

The inventory table may touch sensitive infrastructure details; record safe references instead of copying passwords, tokens, or private keys into upgrade records.

### 2.2. Record Behaviors Applications Rely On

A client may work thanks to compatibility settings from years ago. Inventorying only client names leaves the upgrade team unaware of whether those behaviors are impacted.

Questions to ask include:

- Does an API expect a specific claim, audience, or role mapping?
- Do applications handle redirects and protocol errors properly?
- Must logout terminate sessions at the app, Keycloak, or also the upstream IdP?
- Does a tenant have a dedicated MFA flow or custom theme?
- Which admin permissions and endpoints does provisioning automation use?
- Is federation write-back or read-only, and does it run scheduled syncs?

Do not answer by guessing. Use configurations, integration docs, and representative tests to establish a pre-upgrade baseline.

## 3. Build a Candidate Set, Then Filter by Mandatory Conditions

### 3.1. Define the Reason for Upgrading

Common reasons include patching vulnerabilities, staying on a supported lifecycle, fixing an incident-causing bug, meeting protocol requirements, or preparing for an infrastructure change. Express goals as testable conditions.

For example, "the target includes the fix for the advisory affecting our configuration" is clearer than "improve security"; "our current database is within the target release's supported scope" is clearer than "database compatible."

Without clear goals and success criteria, teams easily expand an upgrade into enabling batches of untested new features.

### 3.2. Mandatory Conditions Precede Preference Scoring

You can score candidates by effort or downtime, yet a slick UI score cannot compensate for missing a mandatory security fix.

Split evaluation into two passes:

1. **Mandatory conditions:** needed fixes, accepted upgrade path, compatible dependencies, recoverability, operational and support requirements.
2. **Prioritization among qualifying candidates:** degree of change, prep effort, estimated duration, helpful features, and ongoing maintenance cost.

If evidence is lacking for a mandatory condition, mark it "unverified." Never turn it into "pass" simply because no error has appeared yet.

### 3.3. Read Patches Too

Version numbering helps organize exploration, but is insufficient to conclude there are no behavioral changes. A bug fix or security patch can cause previously accepted requests to be rejected.

Therefore, for every candidate, check the notes for the exact version span. Never skip migration checks just because the changed digits sit at the end of the release number.

### 3.4. Enable New Features Only Within Selected Scope

A release may introduce features in experimental, preview, or officially supported states. Check status in that release's own documentation; [Release Notes](https://www.keycloak.org/docs/latest/release_notes/index.html) are the starting point to spot changes and newly introduced features.

Organizations must define appropriate adoption criteria: supportability, acceptable future churn, and required verification rigor. Never assume a feature is production-ready merely because it appears in the UI or can be toggled via a flag.

If the goal is purely applying a fix, simultaneously switching to a new session mechanism or flow increases the number of variables to explain. Combine them only when technical dependencies or explicit objectives state so.

## 4. Read the Right Documentation Type

### 4.1. Three Questions, Three Document Groups

| Document | Primary Question | Output to Extract |
|---|---|---|
| Release notes | What notable items does this release introduce? | List of areas to investigate |
| Upgrading Guide and migration changes | What must change when moving from the old system to this release? | Conversion actions and migration risks |
| Per-release configuration/operations docs | What is the correct configuration after transition? | Values, conditions, and limits for deployment |

Changelogs or issue lists help dig into a specific item, but do not replace reading the upgrade guide. A closed issue does not prove the organization satisfied every condition of the fix.

Official guidance requires reviewing migration changes before upgrading the server. It also emphasizes backing up the installation/database and warns of limitations reverting to older schemas post-upgrade. This is why reading changes must pair with recovery prep rather than treating an upgrade as swapping executables. See [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

### 4.2. Pin Docs to the Release Under Review

Documentation URLs containing `latest` can change over time. When compiling a decision record, record:

```text
Source release and target release
Relevant document name/section
URL and displayed documentation version
Review date
Notes applicable to the system
Additional evidence or issues to reference
```

Prefer versioned documentation matching the exact release when official sources provide it. If using an evolving consolidated page, identify release boundaries clearly instead of treating the entire page as tailored to the locked target.

Never take option syntax from a newer release to fix an older intermediate step without confirming it exists in that step.

### 4.3. Read the Full Span from Source to Target

Suppose the source is S, intermediate releases are I1, I2, I3, and the target is T. You must read applicable changes across that entire span, even if the plan does not deploy I1, I2, or I3.

```mermaid
flowchart LR
    S[Source System S] --> R[Read changes across I1, I2, I3, and T]
    R --> M[Build impact matrix]
    M --> P[Choose suitable transition path]
    P --> T[Verified Target T]
```

**Reading intermediate releases does not mean you must install every release sequentially.** The path depends on official guidance and real compatibility constraints. If an intermediate step is needed to update configs or data in a supported way, document that step explicitly. If jumping directly is supported, you still must address cumulative changes.

Never invent a blanket rule like "always jump straight" or "always go minor by minor" without verifying the specific source–target pair.

## 5. Turn Notes into an Impact Matrix

### 5.1. Every Note Must Lead to a Conclusion

After reviewing an item, conclude one of:

- Applies and requires mandatory action.
- Applies, new behavior already fits, requires confirmation test.
- Does not apply because component/feature is unused, backed by evidence.
- Undetermined, assigned to an owner for investigation.

"Read" is not an impact conclusion. "Not applicable" is also not a way to close an item without knowing whether the system uses that component.

Sample table:

| Change Item | Evidence of System Usage | Expected Impact | Action | Verification Method | Owner |
|---|---|---|---|---|---|
| Option renamed or removed | Effective configuration | Startup/config failure | Migrate to target option | Start up and verify behavior | Platform |
| Stricter protocol check | Clients send related requests | A flow gets rejected | Fix client per new rule | Test valid and invalid cases | App owner |
| Admin permission changed | Automation calls that endpoint | Provisioning fails | Adjust least-privilege permissions | Run allowed and forbidden ops | IAM |
| Component removed | Present in inventory | No immediate equivalent | Pick replacement before upgrade | Test replacement function | Integration owner |
| Session/cache change | Related topology and policy | Disruption or state shift | Choose suitable strategy | Test sessions and failover | Operations |

Rows are illustrative analysis categories, not claims that every release contains these exact changes.

### 5.2. Distinguish Change Types

**Breaking change:** find conditions under which existing configs or integrations become invalid. Determine whether the change impacts startup, data, protocol, API, or UI.

**Changed default:** locate implicit settings. Omitting a config line does not mean you do not rely on old behavior.

**Deprecated:** identify the replacement path and timeline to drop the dependency. Deprecated does not automatically mean gone in the chosen release, nor is it a promise of indefinite survival.

**Removed:** if currently used, you must implement a replacement or adjust scope before deploying the target.

**Notable change or security enhancement:** assess both operational impact and trust boundaries. A softer section heading does not mean your system is unaffected.

### 5.3. Read Qualifying Phrases Carefully

Words like "by default," "only when," "new clients," "migrated clients," "when feature enabled," "Operator," or "multi-site" often govern scope.

Hypothetical example: a rule changing only for new clients may not alter migrated clients. Test both existing clients and clients created post-upgrade. Testing only logins on an old client can miss provisioning failures later.

Similarly, a proxy-related change cannot be dismissed merely because Keycloak does not terminate TLS directly. Evaluate the full request path and which headers the server trusts.

## 6. Check Compatibility Across the Whole Chain

### 6.1. Database and Data Migration

The [Configuring the database](https://www.keycloak.org/server/db) page distinguishes supported databases and versions. Match against the exact release docs; never infer support from "connected successfully."

For a target candidate, answer:

- Is the current engine/version suitable, or is a separate database upgrade needed?
- Does migration require special privileges, duration, disk space, or extra steps?
- Which large datasets in realms/clients/sessions/events affect testing duration?
- If both engine and Keycloak must change, is there a sequence preserving compatibility at each stage?
- Have backup/restore mechanisms been tested with the rollback data point and artifact set?

A quick migration on a few-user database does not represent production with long history and multiple tenants. Rehearsal data must reflect production scale and be protected at production sensitivity levels.

### 6.2. Cluster, Cache, and Update Strategy

Rolling updates require compatibility while old and new nodes coexist. The ability of an orchestrator to replace pods one by one does not prove the application supports running two versions mixed together.

The [Checking if rolling updates are possible](https://www.keycloak.org/server/update-compatibility) documentation describes compatibility checks and distinguishes rolling from recreate. If the release under consideration provides this tool, run it using the exact binaries, configs, and artifacts of both sides, then review related caveats. Results must still be placed alongside release-specific migration notes for the version pair.

Never copy commands verbatim from latest docs to an old release without confirming support. Never turn missing metadata or a check failure into a conclusion that "rolling works."

Document the planned strategy as soon as you pick the target: downtime or not, node count needs, drain timings, session preservation capabilities, and which functions work during mixed-version periods. If a specific note rules out rolling for the planned change, the plan must reflect it.

### 6.3. Themes, Providers, and Deployment Tools

Check whether custom artifacts have compatible target versions or require fixes/rebuilds. For themes, test login, MFA, error pages, password reset, and emails. A screenshot of the main login page does not cover all flows.

For the Operator or deployment management platforms, verify tool versions, configuration resources, strategies, and custom images against their supported scope. Never assume Operator upgrades and server upgrades can be reordered arbitrarily.

The fact that a theme/provider loads cleanly does not prove authentication and authorization semantics are correct. Components on the identity path require functional and negative tests.

### 6.4. Clients and Relying Parties

Analyze protocol impact independently of application language:

| Stakeholder | What to Verify When Selecting Target |
|---|---|
| OIDC clients/APIs | Redirects, PKCE if used, tokens/refresh, issuer, audience, claims, and logout |
| SAML SPs/IdPs | Metadata, signatures, encryption if used, NameID format, and logout |
| MFA | Enrollment, challenge, recovery, and per-tenant flow behavior |
| LDAP/user federation | User lookup, mappings, sync, credentials, and write permissions if any |
| Identity brokering | Account linking, first login, attributes, and upstream IdP sessions |
| SMTP | Verification emails, password resets, and templates in test environment |
| Admin automation | Endpoints, representations, pagination, and least-privilege permissions |
| Observability | Health, metrics, logs, and dependent alerts |

Do not demand every client SDK or library match the server's version number by pure assumption. Check each component's compatibility policy and test real flows. Protocol standards form the interoperability baseline, yet implementations and bug fixes can still alter client assumptions.

## 7. Factor Security Requirements into Version Selection

### 7.1. Cross-Check Advisories Against Actual Config

For a relevant advisory, record affected versions, published fixes, known exploitation prerequisites, and which components the organization uses. Separate official information from guesswork based on CVE titles or scores.

Urgency assessment must combine impact scope with real-world exposure. Lacking complete exploitation details does not prove the system is safe; it marks an item needing investigation or cautious handling in the plan.

The record's goal is not copying the entire advisory, but explaining clearly why the target candidate satisfies the fix requirement and which configuration actions remain necessary.

### 7.2. Never Fix Tests by Disabling Protections

After an upgrade, a malformed redirect or missing mandatory parameter may be rejected more strictly. Fix the integration to follow supported behavior.

If documentation offers a compatibility mode or transitional flag, use it only after understanding its exact effect, risk, scope, and removal plan. Never cite disabling checks as proof that an upgrade has no security impact.

Negative tests must still pass: cross-tenant access denied, missing roles denied, invalid redirects denied, and unprivileged automation blocked from sensitive operations.

### 7.3. Temporary Choices Need Deadlines and Owners

Sometimes a candidate addressing an urgent issue with fewer changes is a sensible interim step while a longer-term target awaits provider or infrastructure fixes. Document both phases and the exit criteria for each.

Never let "temporary" become unowned. Every security-impacting exception needs a review date and closure criteria matching organizational governance.

## 8. Assess Rollback Feasibility Before Locking Target

The upgrade guide warns that post-upgrade schemas are incompatible with older servers and there is no generic database rollback mechanism; rollback plans must rely on restoring backed-up installations and databases. See [Upgrading Guide: Preparing for an upgrade](https://www.keycloak.org/docs/latest/upgrading/index.html#_preparing_for_an_upgrade).

Thus, "keeping the old image" is insufficient to claim rollback readiness. When evaluating candidates, identify when data begins changing, which backup serves restore, matching configs/secrets, and measured recovery time.

Also consider data created after opening traffic: new users, changed passwords, revoked roles, and new sessions. Restoring an old point can lose or unintentionally resurrect state. This affects both cutover window selection and triggers to switch to recovery.

Never test a new server directly against a production database just to see if it boots. Startup itself can mutate data; testing capability must be prepared beforehand in an appropriate environment.

## 9. Decision Example Across Three Candidates

Suppose source system S serves multiple tenants, uses a custom theme, LDAP federation, and client management automation. The team considers three candidates: A, B, and C. These are hypothetical labels, not recommendations for specific releases.

| Criterion | A | B | C |
|---|---|---|---|
| Verified mandatory fix | No | Yes | Yes |
| Current database compatible | Yes | Yes | Requires extra changes |
| Themes/providers ready | Yes | Needs minor update; artifact ready | Unverified |
| Automation compatible | Untested | Permission changes and tests identified | Unverified |
| Update strategy | Unassessed | Verified for source–target pair | Unassessed |
| Recoverability | Baseline exists | Needs drill with new backup set | Undesigned |

Analysis:

1. A is disqualified for missing the mandatory fix, even though effort looks small.
2. B is the preferred candidate for rehearsal; it is not production-ready until open conditions are closed.
3. C may be a future target, but requires addressing database changes and unknowns. There is no basis to pick C merely because it is newer.
4. If B fails mandatory criteria in rehearsal, fix the issue or re-evaluate candidates; never lower success criteria to preserve schedule.

Suppose migration notes for B alter administrative permissions used by automation. Required actions include identifying exact needed operations, configuring least-privilege permissions per target mechanics, and testing both allowed and forbidden actions. Granting full admin rights just to make the job pass defeats authorization design.

## 10. Auditable Target Decision Record

### 10.1. Decision Template

The template below illustrates record structure, not a Keycloak schema or server config file:

```yaml
decisionId: identity-upgrade-example
source:
  distribution: "<distribution-in-use>"
  release: "<verified-source-release>"
  deploymentInventoryRef: "<inventory-reference>"
target:
  release: "<exact-target-release>"
  artifactDigestRef: "<pinned-digest>"
  configurationRevision: "<configuration-revision>"
  customArtifactsRef: "<compatible-themes-providers>"
reason:
  mandatoryFixRef: "<advisory-or-bug-to-address>"
  lifecycleEvidenceRef: "<applicable-policy-source>"
path:
  transitionPlanRef: "<source-to-target-path>"
  updateStrategyEvidenceRef: "<update-strategy-evidence>"
validation:
  migrationImpactMatrixRef: "<changes-and-actions>"
  rehearsalReportRef: "<rehearsal-report>"
  recoveryEvidenceRef: "<recovery-evidence>"
  unresolvedMandatoryItems: []
review:
  ownersRef: "<system-and-integration-owners>"
  reviewedAt: "<review-timestamp>"
  reconsiderWhen: "<conditions-requiring-review>"
```

Leave the unresolved mandatory items list empty only after closing each item with evidence. During preparation, exposing unknowns produces better decisions than a checklist full of "PASS" boxes lacking reports.

### 10.2. Readiness to Move to Deployment Prep

A target decision can advance to the next step when:

- Actual source and exact target are identified.
- Target selection rationale satisfies mandatory requirements.
- Changes across the full source–target span are read and categorized.
- Dependent components have compatibility basis and owners.
- Transition path, update strategy, and session limitations are clear.
- Pinned artifacts exist to reuse the exact rehearsed bundle.
- Verification criteria and a feasible recovery plan exist.
- No mandatory unknowns are masked by assumptions.

This does not yet authorize production rollout: verification, coordination, and operational approvals per active process must still finish. It means the version choice is concrete enough to build and review an execution plan.

### 10.3. When Must the Decision Be Reopened?

Re-evaluate when changing releases/digests, providers, feature flags, databases, topology, or when a new advisory affects the selected scope. If production data grows sharply or a client profile differs from the rehearsed set, check whether existing evidence remains representative.

You do not need to redo every analysis for an unrelated change. Identify which conditions are impacted, update corresponding evidence, and know which parts remain valid.

## 11. Applied Exercise

An operations team proposes upgrading from S to T by changing the image tag. They read T's release notes, tested one account login, and saw green health checks. The plan also includes:

- Migration changes for releases between S and T have not been read.
- The database is not in the table the team cross-checked for T.
- The login theme was copied directly from source without testing password reset/MFA.
- Automation uses a broad admin account to avoid permission errors.
- Kubernetes will roll out pod by pod, so the team concludes there is zero downtime.
- Only the old image was kept; database restore was not rehearsed.
- During the deployment window, the latest available tag will be pulled.

**Task:** Identify what is missing before locking T and convert those gaps into testable actions.

**Analysis Guide:**

1. Verify the source baseline, pin candidate T and exact artifacts; never apply a mutable tag to rehearsed conclusions.
2. Read the entire migration span, classify each change, and determine applicability conditions.
3. Cross-check the database against release docs; resolve mismatches before confirming the target.
4. Prepare compatible theme/provider artifacts and test all relevant flows.
5. Scope automation to least privilege and test forbidden operations.
6. Verify rolling compatibility per version pair, config, and constraints; choose recreate if that is the supported strategy.
7. Prepare a recovery set including data, software/configs, and required dependencies, then measure a drill.
8. Expand tests to tokens, refresh, logout, tenant isolation, federation, and security behaviors tied to the notes.

Deliverables are a justified target selection record, an impact matrix, and remaining open conditions. Some releases become viable targets only after fixing integrations or infrastructure; catching those conditions early is the exact value of version selection and reading upgrade guides.
