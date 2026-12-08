# Rule Versioning

In a system using a Domain-Specific Language (DSL) to describe rules and decisions, rules frequently change with business requirements, policies, contracts, or regulations. An eligibility condition may be adjusted, an approval threshold shifted, a fee calculation updated, or a new rule may replace an old one. **Rule versioning** is how those changes are managed so the system knows exactly which content applies, at what time, within which scope, and by whom.

Simply overwriting current rule content makes it hard to explain which rules produced an older decision. Storing multiple copies without version-selection rules can cause two environments to compute different results. A versioning mechanism must define stable rule identities, immutable revision histories, release statuses, effective intervals, relationships across rules in a ruleset, compatibility policies, and deployment or rollback procedures.

Rule versioning is not just a number appended to a filename. It is part of the decision execution contract. Every critical outcome must be traceable back to the exact rule version, ruleset, input data, and engine that produced it.

## 1. Why Is Rule Versioning Needed?

Business rules have long lifecycles and often evolve independently of application code. For example, a loan approval system might apply different thresholds across policy periods:

- Before January 1, loans above 100 million required two approval tiers.
- Starting January 1, the threshold was raised to 150 million.
- A corporate customer segment receives a dedicated policy.
- An older decision must still be explainable under the policy active when that decision was created.

Storing only the latest rule content makes accurately reproducing historical decisions impossible. Versioning helps:

- Preserve change history and rationale.
- Determine which rules apply at a given point in time.
- Test new rules prior to release.
- Deploy in a controlled manner by environment or user cohort.
- Roll back to a known-good version.
- Reproduce and audit a past decision.
- Manage dependencies among rules and rulesets.
- Support multiple policy versions coexisting concurrently.
- Distinguish bugs in rule content from bugs in data or the engine.

Versioning is especially important in finance, insurance, taxation, pricing, access control, compliance, and systems where decisions must be explained months or years later.

## 2. Distinguishing Rules, Revisions, and Rulesets

Before designing versioning, distinguish three concepts:

- **Rule identity:** the stable identifier of a rule across edits.
- **Rule version/revision:** a specific content snapshot of a rule at a point in history.
- **Ruleset version:** a versioned collection of multiple rules, application order, configurations, and dependencies.

Example:

~~~text
Rule ID: credit.high_value_review

Revision 1:
  amount >= 100_000_000
  -> require_two_approvers

Revision 2:
  amount >= 150_000_000
  -> require_two_approvers

Ruleset: credit-policy
Version: 4.2
  includes:
    credit.high_value_review@2
    credit.customer_segment@3
    credit.risk_score@5
~~~

The Rule ID remains unchanged as the rule's business meaning evolves. New revisions represent updated content. The ruleset version pins the exact combination of rules used by an evaluation.

Versioning only individual rules without versioning the ruleset can make it unclear which combination was deployed together. Conversely, versioning only the ruleset without storing individual rule revisions makes reusing or comparing changes to a specific rule difficult.

## 3. Stable Identifiers for Rules

A rule needs a stable ID independent of line numbers, display names, or file order.

Example:

~~~text
rule "credit.high_value_review" {
    when application.amount >= 150000000
    then require_two_approvers()
}
~~~

IDs can be composed from namespace, module, and logical name:

~~~text
credit.high_value_review
billing.late_fee
access.admin_approval
shipping.remote_area_surcharge
~~~

ID naming principles:

- Never reuse a retired rule's ID for a different meaning.
- Never derive IDs from line numbers or positions in a file.
- Specify case-sensitivity rules.
- Use namespaces to avoid collisions across modules or organizations.
- Renaming a display name need not change the ID.
- If the business meaning changes fundamentally, consider creating a new ID and marking the old rule as superseded.
- Retain aliases or migration mappings when compatibility with old references is needed.

Stable IDs allow decision traces, audit logs, ruleset manifests, and governance tools to link revisions together.

## 4. What Is a Version and Is SemVer Needed?

Versions can be represented by incrementing integers, structured strings, or unique revision IDs.

Common representations:

| Representation | Example | Characteristics |
|---|---|---|
| Revision number | 1, 2, 3 | Simple, easy to compare within one rule ID |
| SemVer | 2.1.0 | Expresses compatibility level of changes |
| Timestamp | 2026-11-15T10:30Z | Easy to recognize creation time; does not automatically imply release order |
| UUID/revision hash | r-8f3a... | Globally unique identifier, hard for humans to read |
| Version label | 2026-policy-a | Easy to tie to business cycles |

SemVer (Semantic Versioning) typically uses `MAJOR.MINOR.PATCH`:

- `MAJOR`: incompatible changes to the published contract.
- `MINOR`: backward-compatible capability additions.
- `PATCH`: bug fixes that do not intentionally alter the contract.

However, rule semantics can change business behavior even when DSL structure stays unchanged. For example, changing a threshold from 100 to 150 alters behavior without altering data types or schemas. Therefore, do not apply SemVer mechanically; clearly define what constitutes a breaking change for rule consumers.

A system may use integer revisions for internal history while using version labels or release versions for published rulesets.

## 5. Contents of a Rule Revision

A revision should store complete content and metadata sufficient to determine provenance, status, and applicability.

Example:

~~~yaml
ruleId: credit.high_value_review
revision: 7
status: APPROVED
dslVersion: "3"
createdAt: "2026-11-15T08:30:00Z"
createdBy: "policy-team"
changeReason: "Adjust threshold for current lending policy"
effectiveFrom: "2027-01-01T00:00:00Z"
effectiveTo: null
scope:
  region: VN
  product: personal-loan
contentHash: "sha256:..."
content: |
  rule "credit.high_value_review" {
      when application.amount >= 150000000
      then require_two_approvers()
  }
~~~

Key metadata:

- Rule ID and revision.
- Lifecycle status.
- Grammar or DSL version.
- Author, reviewer, and approver.
- Creation and release timestamps.
- Reason for change.
- Effective interval.
- Applicability scope such as tenant, region, product, or channel.
- Content hash or signature.
- Parent revision or superseded revision.
- Dependencies and compatibility constraints.
- Validation results and test references.

Do not mutate the content of a published revision. If edits are needed, create a new revision. This ensures decisions referencing old revisions retain stable meaning.

## 6. Immutable Revisions and Change History

An important rule is that published revisions should be immutable. Once released, never edit content in place. Every modification produces a new revision.

Example history:

~~~mermaid
flowchart TD
    A[Revision 1: Draft] --> B[Revision 1: Published]
    B --> C[Revision 2: Draft]
    C --> D[Revision 2: Approved]
    D --> E[Revision 2: Published]
    E --> F[Revision 3: Draft]
~~~

If revision 1's content were overwritten with revision 2's content, audit logs would show an edit occurred but would no longer have the old rule to reproduce past decisions. Immutable revisions can be stored with full content, content-addressed storage, or an artifact repository.

Governance metadata can be updated along the lifecycle, but operational status must be separated from revision content. For instance, a revision can later be marked `deprecated` while its executable content remains intact.

## 7. Lifecycle of a Rule Version

A revision typically progresses through the following states:

- **Draft:** under authoring, not yet used for official decisions.
- **Validated:** passed syntax, type, and static rule checks.
- **Tested:** executed required test suites.
- **In review:** awaiting examination by authorized reviewers.
- **Approved:** formally approved.
- **Scheduled:** scheduled to take effect in the future.
- **Published/Active:** eligible for selection and execution according to policy.
- **Deprecated:** discouraged for new configurations, though still needed for historical replay.
- **Retired:** no longer selected for new decisions.
- **Archived:** retained per retention policy.

An illustrative state diagram:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validated
    Validated --> Tested
    Tested --> InReview
    InReview --> Approved
    InReview --> Draft
    Approved --> Scheduled
    Approved --> Published
    Scheduled --> Published
    Published --> Deprecated
    Deprecated --> Retired
    Retired --> Archived
~~~

Not every organization needs every state. However, specify who can transition states, transition preconditions, and permitted operations in each state.

### 7.1. Do Not Equate Approved with Active

`Approved` means the content has been accepted. `Active` means the version is currently selected by the policy resolver for execution within a scope and time. A revision can be approved yet not have reached its `effectiveFrom` date, or be active only in a pilot tenant.

Separating these two concepts allows approving ahead of time and deploying later.

### 7.2. Do Not Delete Published History

A retired revision may still be needed for audits or replays. Typically, retain content and metadata according to retention policies rather than physically deleting them. If personal data deletion is required, separate sensitive data from rule artifacts and apply appropriate storage policies.

## 8. DSL Version vs. Rule Version

Language version and rule version are two independent axes.

- **DSL language version:** grammar, type system, and semantics of the language.
- **Rule revision:** content of an individual business rule.
- **Ruleset version:** collection of rules released together.
- **Rule schema version:** metadata structure or input/output contract.
- **Decision engine version:** runtime version evaluating rules.

For example, revision 7 of a rule may be written in DSL version 3, included in ruleset 4.2, and executed on engine 5.1.

A grammar change does not necessarily mean rule content changed. Conversely, a business threshold can change without bumping the DSL language version.

Manifests should record these independent versions so compatible parsers and runtimes can be selected.

## 9. Effective Time vs. Transaction Time

In rule management, distinguish when a revision was recorded in the system from when it becomes effective in business operations.

Two concepts:

- **Transaction time:** when the system recorded the revision or change.
- **Valid time:** the time interval during which the rule is considered effective in business terms.

For example, a new policy is approved on November 15 but takes effect on January 1 of the next year. Transaction time is November; valid time begins in January.

This enables answering two distinct questions:

1. When did the system know about the new policy?
2. From when does the new policy apply to business transactions?

For systems requiring deep historical auditing, a bitemporal model can store both time dimensions.

## 10. Effective Dates and Validity Intervals

A revision can declare:

~~~text
rule "billing.late_fee" version 3 {
    effective from 2027-01-01
    effective until 2027-06-30

    when invoice.days_overdue > 10
    then fee = invoice.balance * 0.02
}
~~~

Clearly specify:

- Whether `effectiveFrom` is inclusive of the start instant.
- Whether `effectiveTo` is inclusive of the end instant.
- Which timezone applies.
- How date-only values are interpreted in that timezone.
- Whether validity intervals may overlap.
- Whether gaps with no active revision are allowed.
- How holidays or business calendars are handled.

Using half-open intervals `[from, to)` avoids two versions being effective simultaneously at a boundary instant. For example, revision A ends before (excluding) Jan 1; revision B starts at (including) Jan 1.

Do not compare timestamps using the local timezone of the host running the engine. Use a configured business timezone and represent instants consistently.

## 11. Selecting Revisions at Runtime

When evaluating a decision, the system must select an appropriate revision. The policy resolver may use:

- Rule ID.
- Ruleset or policy name.
- Applicable business timestamp.
- Tenant, region, product, channel, or customer segment.
- Explicitly pinned revision.
- Compatibility with input schema and engine.
- Approved/published status.
- Priority or scope specificity.

Example logic:

~~~text
resolve(
    ruleId = "credit.high_value_review",
    ruleset = "credit-policy",
    tenant = "vn-retail",
    effectiveAt = application.submittedAt
)
~~~

The result should be a concrete revision, not an ambiguous pointer like `latest` if the decision must be reproducible later.

### 11.1. Latest Is Not Always Right

Picking the newest revision may suit development environments, but is not always right for production. A decision evaluated for a historical business date may need the version effective on that date, even if a newer version now exists.

### 11.2. Version Pinning

A workflow or product can pin a specific ruleset version to avoid unexpected outcome shifts between runs. Pinning is useful for batch processing, replays, tests, and processes requiring reproducibility.

### 11.3. Resolution Must Have a Clear Outcome

If no active revision is found, multiple revisions match ambiguously, or dependencies are incompatible, the resolver should return an error or undetermined status. Never silently pick the first revision in a list.

## 12. Per-Rule Versioning and Ruleset Versioning

A business decision typically depends on multiple rules. Versioning each rule individually is insufficient if exact co-executed rule sets must be reproduced.

A ruleset version can contain a fixed manifest:

~~~yaml
rulesetId: credit-policy
version: 4.2.0
engineConstraint: ">=5.1 <6"
dslVersion: "3"
rules:
  - id: credit.base_eligibility
    revision: 4
  - id: credit.high_value_review
    revision: 7
  - id: credit.customer_segment
    revision: 3
  - id: credit.risk_score
    revision: 5
~~~

This manifest acts as a snapshot. If an individual rule gets a new revision, ruleset 4.2 retains the older revisions until a new ruleset version is released.

Benefits:

- Decisions can be reproduced with the exact combination of rules.
- Tests can run against a fixed snapshot.
- Staging and production deployments can use identical manifests.
- Rollbacks can point to a previous ruleset version.
- Modifying one rule does not automatically alter every consumer.

## 13. Dependencies Between Rules

A rule may call functions, reference decision tables, or depend on outputs from other rules. Dependencies must be versioned or explicitly constrained.

Example:

~~~text
rule "credit.final_decision" {
    let eligibility = evaluate("credit.base_eligibility")
    let risk = evaluate("credit.risk_score")

    when eligibility.allowed and risk.score < 70
    then decision = "APPROVE"
}
~~~

If `credit.final_decision` revision 2 depends on `credit.risk_score` revision 4, yet the resolver automatically picks `risk_score` revision 5, outcomes can change without any change to `final_decision`. This can be addressed by:

- Pinning dependency revisions.
- Pinning the entire ruleset snapshot.
- Declaring compatible version ranges and resolving into a lockfile.
- Using contract tests between rules.
- Recording dependency resolution in decision traces.

For decisions requiring reproducibility, final dependency resolution should be fixed in the ruleset manifest or decision record.

## 14. Compatibility Rules

A new revision may be compatible or incompatible with current consumers.

Check across multiple layers:

- Input schema: required fields, types, and nullability.
- Output contract: decision names, actions, and result types.
- DSL semantics: operators, functions, and null handling.
- Runtime API: built-in functions and extensions.
- Dependencies: called rule IDs and revisions.
- Side effects: new actions or changed ordering.
- Temporal semantics: effective dates and timezones.
- Error behavior: new errors or altered fallback behavior.

For example, an old revision returns:

~~~text
decision: APPROVE | REJECT
~~~

The new revision adds a status:

~~~text
decision: APPROVE | REJECT | MANUAL_REVIEW
~~~

Consumers handling only the two old statuses may fail or mishandle the new case. This is a breaking change in the output contract even though DSL syntax remains valid.

## 15. Backward and Forward Compatibility

- **Backward compatibility:** newer consumers or runtimes can process older artifacts/rule revisions.
- **Forward compatibility:** older consumers can process newer versions within published bounds, such as preserving or ignoring extensions that do not affect semantics.

In rule systems, compatibility covers both structure and behavior. A revision may preserve the schema while changing a threshold, remaining a major behavioral change.

Strategies:

- Add optional output fields instead of altering existing fields.
- Preserve meanings of published enum values.
- Version input/output contracts.
- Use adapters for legacy schemas.
- Provide explicit defaults for new fields.
- Do not change built-in semantics in minor releases if contracts require stability.
- Bump the major version for incompatible changes.
- Run consumer contract tests before release.

## 16. Migrating Rules When the DSL Changes

When DSL grammar or APIs change, older rules may require migration.

Old syntax example:

~~~text
rule "discount" {
    if customer.vip then discount = 0.1
}
~~~

New syntax:

~~~text
rule "discount" {
    when customer.vip
    then discount = 0.1
}
~~~

Migration may involve:

1. Parsing with the old grammar version.
2. Converting the old AST to a canonical model.
3. Converting the canonical model to the new AST.
4. Serializing using the new grammar.
5. Validating semantics and dependencies.
6. Running behavior-comparison tests.
7. Creating a new revision while preserving the original revision.

Do not rely solely on regex string replacement if grammar changes affect nested blocks, comments, string literals, or precedence. Use AST transformations to preserve structure and source mappings.

Migrations should log tool version, input source, output, and diagnostics. If exact conversion is impossible, report unsupported parts and require manual review.

## 17. Structural Changes vs. Behavioral Changes

A tiny text diff can create a huge behavioral change. Example:

~~~diff
- when score > 70
+ when score >= 70
~~~

Only one character changed, yet `score == 70` shifts from non-matching to matching.

Conversely, a huge diff from a formatter may not alter semantics at all. Therefore, rule version reviews should show:

- Text diff.
- AST/semantic diff.
- Input/output contract changes.
- Dependency changes.
- Scope and effective date changes.
- Before/after test results.
- Sample decisions whose outcomes changed.

A semantic diff can state: "score threshold now includes boundary value 70" instead of merely highlighting a single character.

## 18. Approvals and Separation of Duties

In governed environments, rule authors are not necessarily approvers or publishers.

A workflow may require:

- Author creates a draft revision.
- Validator checks syntax, types, and dependencies.
- Test runner executes the test suite.
- Reviewer inspects the semantic diff and business changes.
- Approver grants approval.
- Release manager schedules or publishes.
- Runtime resolver selects the active revision per policy.

Separation of duties can be enforced: authors cannot self-approve high-risk changes. Permissions must bind to roles and scopes (project, ruleset, tenant, environment).

Approvals should bind directly to the revision's content hash. If content changes after approval, the prior approval becomes invalid and requires re-review.

## 19. Deploying Rule Versions

Publishing a revision does not necessarily mean all requests immediately use that revision. Various deployment strategies exist.

### 19.1. Immediate Activation

After publishing, the resolver immediately selects the new revision for new decisions within configured scopes. Ensure caches and runtime instances receive consistent configuration.

### 19.2. Scheduled Activation

The revision is published and scheduled to take effect in the future. The resolver uses effective time to select the right version. Clock synchronization and timezones are required.

### 19.3. Canary Rollout

The new revision applies only to a small percentage or cohort of requests. The goal is observing results before expanding. Record the cohort or routing key so decisions remain reproducible.

### 19.4. Blue-Green or Versioned Deployment

Two ruleset versions coexist simultaneously. An alias or configuration pointer determines which version serves traffic. Switching the pointer simplifies rollback, provided all instances use the same snapshot.

### 19.5. Shadow Evaluation

The system evaluates both old and new revisions, using only the old result for actual decisions. The new result is recorded for comparison. Shadow mode is useful for impact assessment, though side effects must be controlled: the shadow run must never send notifications, create transactions, or execute real actions.

## 20. Rollback and Recovery

Rollback reverts the system to a previous revision or ruleset version. It does not necessarily delete the new revision; usually it just switches the selected version.

A rollback procedure:

1. Identify the previous stable ruleset version.
2. Verify runtime and input schemas remain compatible.
3. Update the active pointer or routing policy.
4. Invalidate versioned caches.
5. Confirm instances have loaded the new snapshot.
6. Monitor decisions and errors post-rollback.
7. Log an audit event and rollback reason.

Rollback is not always safe. If the new revision already produced side effects or wrote data in a new schema, reverting to old rules does not automatically undo past changes. Compensating actions or separate data migrations may be needed.

Rollback must distinguish "reverting to old rule logic" from "undoing all resulting business effects". These two actions have different scopes.

## 21. Decision Replay

A key goal of versioning is being able to replay past decisions. Recording only rule ID and version may be insufficient.

A decision record should store or reference:

- Decision ID.
- Evaluation timestamp.
- Rule ID/revision or ruleset version.
- Resolved dependency revisions list.
- DSL version and engine version.
- Integrity-checked input snapshot or reference.
- Context such as tenant, region, product, and channel.
- Effective time used to select rules.
- Output, explanation, and matched rule trace.
- Injected external facts.
- Configuration affecting outcomes.

Example:

~~~json
{
  "decisionId": "dec-90812",
  "evaluatedAt": "2027-02-10T09:15:00Z",
  "businessTime": "2027-02-10T09:15:00Z",
  "ruleset": {
    "id": "credit-policy",
    "version": "4.2.0"
  },
  "engineVersion": "5.1.3",
  "inputRevision": "sha256:...",
  "result": {
    "decision": "MANUAL_REVIEW"
  }
}
~~~

If inputs contain personal data, store an encrypted copy or an access-controlled reference to the snapshot. Avoid writing full sensitive data into audit logs unnecessarily.

## 22. Determinism and Evaluation Environment

The same input and rule version should yield the same result when deterministic decisions are required. However, some functions may depend on:

- Current time.
- Random numbers.
- External APIs.
- Changing reference data.
- Machine locale or timezone.
- Environment variables.
- Feature flags.
- Cache state.

For reliable replay, inject these values as versioned inputs/contexts or snapshots. For example, rather than calling `now()` directly inside a rule, the engine receives an explicit `evaluationTime`. Rather than calling an exchange-rate API during evaluation, the system passes a rate snapshot alongside its revision.

If rules have side effects, separate pure decision evaluation from action execution. Replay should only recompute decisions; it must never re-send emails, re-charge accounts, or re-create transactions.

## 23. Caching and Version Resolution

Outcomes or compiled rules can be cached to improve performance. Cache keys must include every factor affecting outcomes:

- Rule/revision or ruleset version.
- Engine version if runtime semantics change.
- Input schema version.
- Tenant/scope if rules depend on them.
- Evaluation time bucket if time-effective.
- Context or external facts revision.
- Configuration and feature flags.

If caches key only on rule ID without revision, when rules change, the engine may return stale results from an older version. If caches key on `latest`, prompt invalidation is required whenever `latest` points to a new version.

Compiled artifacts must also be tagged with compatible DSL versions, engine ABIs, or runtime APIs.

## 24. Rule Conflicts and Priority Order

A ruleset may contain multiple matching rules. Rule versions can alter outcomes not just through conditions, but also via priority, salience, or conflict resolution strategies.

Specify:

- Whether one rule or multiple rules can match.
- Execution order.
- Stop after first match or continue.
- Which rule overrides earlier results.
- How outputs are combined.
- Handling two rules with conflicting actions.
- Whether priorities stay consistent across revisions.

Example:

~~~text
rule "discount.vip" priority 20 {
    when customer.vip
    then discount = 0.15
}

rule "discount.campaign" priority 10 {
    when campaign.active
    then discount = 0.10
}
~~~

If policy selects the highest priority, clarify whether priority 20 wins or discounts combine. Never let file order or hash map iteration order decide outcomes.

A new revision may change priority; semantic diffs and tests must highlight such changes.

## 25. Multiple Coexisting Versions

In large systems, multiple rule versions may operate concurrently:

- Tenant A uses ruleset 4.2.
- Tenant B is piloting ruleset 4.3.
- Legacy batches require replay with ruleset 4.1.
- One product has a different effective date than another product.
- A region has a dedicated policy addendum.

The version resolver needs explicit precedence across scopes. For example, tenant-specific rules may override system-wide rules, but behavior must be defined when a tenant override is absent or incompatible.

Do not rely solely on "global latest version" when multiple independent scopes exist. An explicit mapping such as `(tenant, product, environment, effectiveAt) -> ruleset version` makes selection explainable.

## 26. Feature Flags and Version Experimentation

Feature flags can route a group of requests to a new ruleset version. Distinguish between:

- Feature flag selecting the rule version.
- Effective date determining when a rule is business-effective.
- Approval determining whether a version is permitted for release.
- Canary policy determining which request cohort receives an experimental revision.

These factors may jointly feed the resolver, yet should not be collapsed into a single status field.

In A/B tests, pin cohort assignments so the same customer does not bounce back and forth between two rules if experiment stability is required. Decision records must store experiment ID, variant, and selected ruleset version.

## 27. Storage, Manifests, and Lockfiles

A system may store revisions in a repository, database, or artifact registry. Regardless of storage, long-term retrieval of content and metadata must be guaranteed.

A ruleset manifest acts as a lockfile, pinning all dependencies:

~~~yaml
rulesetId: billing-policy
version: 6.1.0
engineVersion: 5.2.0
dslVersion: "3"
rules:
  - id: billing.base_fee
    revision: 8
    hash: "sha256:..."
  - id: billing.late_fee
    revision: 4
    hash: "sha256:..."
  - id: billing.tax
    revision: 6
    hash: "sha256:..."
~~~

Lockfiles ensure:
- Builds/releases use the exact set of revisions.
- Verification that artifacts have not been altered.
- Decision replay.
- Comparing staging and production.
- Detecting unintended dependency updates.

Signed manifests stored in immutable registries increase trustworthiness in compliance environments.

## 28. Auditing and Traceability

Audit trails should record governance events:

- Revision creation.
- Content changes.
- Validation/test runs.
- Review submissions.
- Approvals or rejections.
- Scheduling.
- Publishing or activation.
- Deprecation, retirement, or archival.
- Rollbacks.
- Resolver configuration changes.

Each event should record actor, timestamp, target, content hash, action, and reason. If a revision is edited after approval, the audit must clearly show which approval was invalidated.

Audit logs require tamper resistance and retention policies. Storing rule content and logs may carry different security requirements; permission to view policies need not imply permission to view decision inputs containing personal data.

## 29. Testing Rule Versions

Every new revision should be verified before activation. Common test types include:

### 29.1. Syntax and Static Validation

- Valid grammar.
- Compatible input/output types.
- Resolved names and dependencies.
- No duplicate rule IDs.
- No dependency cycles if forbidden by policy.
- Valid effective intervals and scopes.

### 29.2. Rule Unit Tests

Test conditions and outcomes on representative cases, including threshold boundaries, nulls, missing data, and out-of-range values.

Example:

~~~text
test "high value loan requires two approvers" {
    given application.amount = 150000000
    expect evaluate("credit.high_value_review") {
        approvers_required == 2
    }
}
~~~

### 29.3. Regression Tests

Retain cases that previously caused bugs. Run identical fixtures against old and new revisions to see which decisions changed.

### 29.4. Golden Decision Tests

Store expected input/output pairs alongside the ruleset version. When rules change, output diffs reveal impact on known examples.

### 29.5. Boundary and Temporal Tests

Test timestamps immediately before, at, and after `effectiveFrom`/`effectiveTo`. Check timezones, daylight saving time, and overlapping intervals.

### 29.6. Differential Testing

Run identical inputs against old and new rulesets, then classify differences:
- Intended changes.
- Unintended changes.
- Changes caused by engine/runtime.
- Changes caused by data or external facts.

### 29.7. Performance and Load Tests

Measure latency, throughput, memory, and external service call counts. A logically correct revision whose evaluation time exceeds SLAs still requires review before release.

## 30. Equivalence Testing and Explaining Changes

A new revision does not have to produce identical outcomes to an old revision. Testing aims to confirm differences match business intent.

A report can be constructed:

| Input case | Revision 6 | Revision 7 | Assessment |
|---|---|---|---|
| Amount 90M | One approver | One approver | Unchanged |
| Amount 120M | Two approvers | One approver | Expected change |
| Amount 150M | Two approvers | Two approvers | Unchanged |
| Missing income | Reject | Manual review | Review required |

A good report ties each difference to rule IDs, matched conditions, and changed outputs. Reviewers can inspect traces rather than looking only at aggregate counts of differing outcomes.

## 31. Deployment and Multi-Instance Synchronization

In production, multiple decision engine instances may run simultaneously. When publishing a new ruleset, avoid an unplanned state where some instances use the new version while others use the old version.

Strategies:

- Publish immutable artifacts to a registry first.
- Verify all dependencies and hashes.
- Update the active pointer atomically.
- Instances load the ruleset snapshot and confirm readiness.
- Routers shift traffic according to rollout policy.
- Monitor the running version of each instance.
- Retire older versions only when no in-flight requests or replays need them.

Multiple versions can stay in memory to serve version-pinned requests. For long-running workflows, clearly specify whether in-flight instances continue using the ruleset from start time or transition to the new ruleset.

## 32. Rule Version Management API

A management API can separate revision creation, validation, approval, publishing, and resolution.

Java example:

~~~java
record RuleRef(String ruleId, int revision) {}

record RulesetRef(String rulesetId, String version) {}

interface RuleVersionService {
    RuleRef createRevision(String ruleId, String source);
    ValidationReport validate(RuleRef revision);
    ApprovalResult approve(RuleRef revision, String approver);
    PublishResult publish(RulesetRef ruleset);
    ResolvedRuleset resolve(DecisionContext context);
}
~~~

This is a conceptual interface. Implementations must control authorization, optimistic concurrency, audit events, transactions, and idempotency. Publishing the same ruleset version twice should not create two distinct releases.

The `resolve` API should return a concrete resolved snapshot or manifest. Consumers need to know which revisions they execute, not merely receive an evaluator object without provenance.

## 33. Java Example: Selecting Versions by Effective Time

A simple model can represent effective intervals:

~~~java
record RuleRevision(
    String ruleId,
    int revision,
    Instant effectiveFrom,
    Instant effectiveTo,
    RuleStatus status
) {
    boolean isEffectiveAt(Instant time) {
        return !time.isBefore(effectiveFrom)
            && (effectiveTo == null || time.isBefore(effectiveTo));
    }
}
~~~

The resolver can filter published and effective revisions:

~~~java
RuleRevision resolve(
        List<RuleRevision> revisions,
        Instant businessTime) {

    List<RuleRevision> matches = revisions.stream()
        .filter(r -> r.status() == RuleStatus.PUBLISHED)
        .filter(r -> r.isEffectiveAt(businessTime))
        .toList();

    if (matches.size() != 1) {
        throw new IllegalStateException(
            "Expected exactly one effective rule revision");
    }

    return matches.getFirst();
}
~~~

This example assumes a rule ID has exactly one active revision at the chosen timestamp. Real-world systems may also need to evaluate scope, tenant, product, and priority. If multiple matches occur, apply published precedence or report ambiguity.

## 34. Rule Change Management Example

Suppose the current late-fee rule is:

~~~text
rule "billing.late_fee" {
    when invoice.days_overdue > 10
    then fee = invoice.balance * 0.01
}
~~~

A new policy raises the fee to 2% and changes the threshold to 15 days:

~~~text
rule "billing.late_fee" {
    when invoice.days_overdue > 15
    then fee = invoice.balance * 0.02
}
~~~

The workflow can be:

1. Create revision 2 from revision 1.
2. Record change reason and effective date.
3. Run syntax/type validation.
4. Run tests with 10, 11, 15, and 16 days overdue.
5. Compare decision outputs between revisions 1 and 2.
6. Review semantic diff and approve.
7. Include revision 2 in a new ruleset version.
8. Publish and schedule activation.
9. Monitor decision counts and fee totals after activation.
10. If issues arise, switch the active pointer back to the previous stable ruleset.

Decisions made before the effective date can still be replayed using revision 1. Decisions after the effective date use revision 2 per business time and resolver policy.

## 35. Common Design Mistakes

- Overwriting the content of a published revision.
- Using `latest` without storing the resolved revision.
- Versioning individual rules without pinning a ruleset snapshot.
- Merging DSL version, rule revision, and engine version into a single number.
- Omitting effective dates or timezones.
- Allowing overlapping effective intervals without precedence rules.
- Changing output contracts without checking consumers.
- Testing only syntax without testing decisions.
- Not recording inputs/external facts needed for replay.
- Caching by rule ID without revision.
- Rolling back rules without addressing already-emitted side effects.
- Publishing a ruleset before dependencies are verified.
- Allowing approvals to remain valid after content changes.
- Deleting old revisions when audits or long-running workflows still need them.
- Not tracking actual versions running on live instances.

These mistakes leave version numbers in place without providing genuine reproducibility or control.

## 36. Workflow for Designing and Releasing Rule Versions

A complete workflow may include:

1. **Define rule identity:** establish stable IDs and namespaces.
2. **Create immutable revisions:** every content edit creates a new revision.
3. **Store metadata:** author, reason, DSL version, hash, scope, and effective interval.
4. **Validate:** syntax, types, dependencies, and policies.
5. **Test:** unit, regression, boundary, temporal, and performance tests.
6. **Generate semantic diff:** describe behavioral and contract changes.
7. **Review/approve:** apply separation of duties when needed.
8. **Package ruleset:** pin exact rule revisions and dependencies.
9. **Publish:** store immutable artifacts and manifests.
10. **Schedule/activate:** choose timing, scope, and rollout strategy.
11. **Observe:** monitor outcomes, errors, and running versions.
12. **Rollback/deprecate:** switch versions in a controlled manner when needed.
13. **Retain/archive:** preserve history for replay and auditing.

## 37. Design Principles

- **Keep rule IDs stable:** IDs represent logical identity; revisions represent concrete content.
- **Never edit published revisions:** edits create new revisions to preserve history.
- **Version rulesets alongside constituent rules:** pin the exact executed combination.
- **Separate DSL, rule, schema, and engine versions:** each axis has its own lifecycle.
- **Distinguish approval from activation:** being approved does not mean already effective.
- **Record valid time and transaction time when needed:** support historical business-time decisions.
- **Define resolvers explicitly:** scope, effective time, priority, and pinning must not be ambiguous.
- **Lock dependencies:** prevent rules from shifting indirectly via differently resolved revisions.
- **Check compatibility:** cover inputs, outputs, runtime, dependencies, and behavior.
- **Use semantic diffs and regression tests:** review business impact, not just text diffs.
- **Bind decisions to provenance:** record ruleset, engine, input revision, and context used.
- **Keep evaluation deterministic when replay is needed:** inject clocks and versioned external facts.
- **Manage caches by revision:** never serve stale results for updated rules.
- **Roll out under control:** scheduled, canary, shadow, or blue-green depending on risk.
- **Roll back with awareness of side effects:** reverting rules does not undo business actions.
- **Audit thoroughly:** record who created, approved, published, and transitioned states.
- **Retain history per policy:** old revisions may be needed for replays, audits, and disputes.

Rule versioning ensures a decision system knows not only what the outcome is, but also which policy produced it. When rule identities are stable, revisions are immutable, rulesets are pinned, effective times and dependencies are resolved explicitly, and testing, approvals, auditing, and controlled rollouts are in place, business changes can be released while preserving explainability, reproducibility, and decision governance throughout the system lifecycle.
