# Binding Approvals to the Current Content Rather Than Modified Revisions

In `DEVSECOPS_PIPELINE_SECURITY`, an approval is only meaningful for the content the reviewer actually inspected. If a pull request changes after being approved, the old approval may no longer represent the content about to be merged. A new commit could add a script, expand runner permissions, alter security gate conditions, or swap an input artifact that the reviewer never examined. If the pipeline still accepts the prior approval, new modifications can cross the protection boundary using an outdated decision.

Therefore, approvals must be bound to an **immutable content revision**, verified check conditions, and a specific change scope. Whenever content or security context changes, the system must re-evaluate and require fresh approvals per policy. The goal is to ensure the commit or merge candidate entering a protected branch is the exact content that was reviewed, tested, and authorized.

## 1. Why prior approvals can become invalid

A pull request is a mutable object over time. Authors can push new commits, rebase onto a new base branch, edit files after reviewer feedback, or update dependencies. The content displayed at review time can therefore differ from the content at merge time.

Common scenarios include:

- A reviewer approves commit A; the author then pushes commit B introducing sensitive changes.
- A reviewer views a diff against an older base branch; the base branch advances, altering the diff or final merge result.
- A new commit modifies only workflows, build scripts, permissions, or deploy configs after application code was already approved.
- Required checks passed on an earlier commit but failed to re-run on the new commit.
- A pull request is rebased, squashed, or placed in a merge queue, producing a candidate different from the commit the reviewer examined.
- An approval is retained even though the reviewer withdrew it, their account was disabled, or review policy requirements changed.
- Content outside the direct diff—such as submodules, dependency references, reusable workflows, or image tags—changes and alters build behavior.

The core risk is a mismatch between the **approved object** and the **executed object**. Storing only `approved=true` at the pull request level is insufficient to prove those two objects are identical.

## 2. Distinguishing versions that must be bound

A review workflow can involve multiple identifiers. Understanding each avoids tying approvals to mutable labels.

| Identifier | Meaning | Role in decision |
|---|---|---|
| Pull request ID | Identifier for the merge request object | Aids review workflow tracking; does not uniquely identify content because a pull request updates over time. |
| Head commit SHA | Latest commit on the source branch at a given point | Binds approval to the proposed source revision. |
| Base commit SHA | Target branch commit used for comparison or candidate creation | Indicates the context evaluated by reviewers and checks. |
| Merge base / diff | Common ancestor and set of changes presented to the reviewer | Identifies which changes between source and target the reviewer saw. |
| Merge candidate SHA/tree | Expected resulting content after merging | Critical when merging creates a commit or tree differing from the original head commit. |
| Artifact digest | Hash identifying built artifact contents | Links build/release outputs to the exact tested content. |
| Policy version | Version of review rules, security gates, and merge conditions | Shows under which policy the decision was made. |

A commit SHA is generally an immutable identifier for a Git object, but storing only the head SHA may be insufficient if the merge outcome depends on the base branch. For systems using merge queues, rebases, or merge-commit strategies, pinpoint the exact candidate tested and the exact candidate to be merged. If the platform does not expose a separate merge tree digest, record the necessary SHAs and verify the candidate immediately before merging.

## 3. Approvals must bind to content and context

An approval record can be treated as a structured decision. At minimum, the record should specify:

- Repository and pull request under review.
- Head commit SHA and base commit SHA at review time.
- Merge base, diff, or merge candidate presented to the reviewer.
- Reviewer identity, role/owner status, and approval timestamp.
- Review scope: application changes, workflows, scripts, permissions, security gates, or deployments.
- Required check and security gate results tied to the exact candidate.
- Applicable policy/branch protection version.
- Approval status: valid, withdrawn, invalidated, or requiring re-review.

For privileged pipeline changes, also record attributes related to runners, identities, secret mappings, environments, and artifacts if they influence the decision. The record need not duplicate full source contents, but must enable reconstructing the exact approved content and verifying it has not changed.

A reviewer's approval is a decision regarding the content and scope they inspected. It does not automatically substitute for production environment approvals, provenance verification, or security gates. Each decision type must bind to its proper object: review binds to source/merge candidate; security gates bind to check results; deployment approval binds to artifact digest and target environment.

## 4. When re-approval must be required

Approvals must be invalidated or marked stale when changes occur that could alter reviewed content or risk levels. Policies should explicitly govern these events:

| Event | Handling of approvals and checks |
|---|---|
| Head commit changes | Invalidate prior approvals for the new head; require re-review based on sensitivity level. |
| Base branch changes | Regenerate diff/merge candidate and re-run required checks; require re-review if merged content or conflicts shift meaningfully. |
| Merge candidate regenerated | Verify candidate SHA/tree; checks must run on the final candidate before merging. |
| Workflow, script, or permission changes | Require pipeline/security owner re-review; do not retain approvals based solely on earlier application code reviews. |
| Security gate, threshold, or exception changes | Re-evaluate under the new policy; do not reuse gate results from incompatible prior policies. |
| Action, image, submodule, or dependency reference changes | Verify new version/digest, source, and impact; re-run build/scan as required. |
| Reviewer withdraws approval or loses role | Exclude that decision from valid approvals and require an authorized replacement reviewer. |
| Branch protection or policy changes | Re-evaluate approval requirements and required checks; record policy version at decision time. |

Not every metadata edit needs to invalidate approvals. For instance, fixing a typo in a pull request description may not alter code content. However, classification must be governed by explicit system or policy rules—never rely on ad-hoc assumptions that a new commit is "probably minor." For changes capable of affecting pipeline behavior, defaulting to re-review is the safer choice.

## 5. Control flow from review to merge

The workflow must bind approvals, checks, and merging to the exact same candidate revision.

```mermaid
flowchart TD
    PR[Pull request created or updated] --> Snapshot[Lock head SHA, base SHA, and diff]
    Snapshot --> Review[Owner reviews snapshot content]
    Snapshot --> Checks[Required checks run on candidate]
    Review --> Valid{Approval still matches candidate?}
    Checks --> Pass{Checks pass on candidate?}
    Valid -->|No| ReReview[Require re-review]
    Pass -->|No| Fix[Fix issues and create new candidate]
    ReReview --> Snapshot
    Fix --> Snapshot
    Valid -->|Yes| Pass
    Pass -->|Yes| Merge[Merge exact verified candidate]
    Merge --> Audit[Record approval, policy, checks, and merge SHA]
```

At merge time, the system must re-verify head/base/candidate SHAs, approval states, required checks, and policies. If the candidate changed between check time and merge time, the merge must be blocked or the candidate re-verified. This mitigates **time-of-check to time-of-use (TOCTOU)** risks: content checked at one moment differing from content used later.

With merge queues, each queued candidate must have checks tied to the exact base state it will merge onto. If another change merges ahead of it and the candidate must be rebuilt, re-run checks dependent on merged contents. Head-commit approvals may still hold value for source changes, but do not by themselves prove the new merge candidate was tested.

## 6. Protecting required checks and review results

Required checks must also bind to commits/candidates. If a check passed on an older SHA yet the system allows reusing that status for a new SHA, the same stale-approval flaw occurs for automated checks.

Key requirements:

- Accept check results only from the exact repository, workflow, and commit/candidate under evaluation.
- Clearly distinguish `success`, `failure`, `error`, `cancelled`, and `not run`; missing or indeterminate states must not count as passing.
- Verify the status/check issuer to prevent unauthorized jobs or apps from spoofing mandatory results.
- Whenever head/base/candidate changes, re-run checks dependent on the new content or context.
- Protect permissions to edit required checks, branch protections, and status-writing integrations.
- Do not let a pull request workflow self-declare that its own security gate passed without independent verification.

For sensitive changes, policies may require both code owner approval and independent security checks. These satisfy two distinct questions: did an accountable human inspect the content, and did automated checks confirm the candidate meets requirements?

## 7. Binding approvals to artifacts and deployments

Approving source code does not mean every artifact built from that source is automatically authorized for release. Builds can vary due to dependencies, toolchains, builders, parameters, or environments. Therefore, establish an evidence chain linking approved source to final artifacts.

The linkage chain should include:

1. Reviewed head/base or merge candidate SHA.
2. Specific workflow identity, builder identity, and build run.
3. Required checks/security gates passed on the candidate.
4. Artifact digest produced by that run.
5. Provenance/attestation proving artifact origin and build process.
6. Publish/deploy decision referencing the exact digest and environment.

Publish/deploy jobs must re-verify these attributes before using privileged credentials. If an artifact is rebuilt or its digest changes, new evidence must be generated and re-evaluated against policy. Production environment approvals should bind to the specific digest, application, environment, and change scope—never merely to a release name or branch.

## 8. Example approval verification logic

The pseudocode below illustrates how an orchestrator can determine whether an approval remains valid. This is conceptual logic, not a specific vendor's API.

```text
evaluate_merge_candidate(candidate):
    current = {
        repository: candidate.repository_id,
        pull_request: candidate.pull_request_id,
        head_sha: candidate.head_sha,
        base_sha: candidate.base_sha,
        merge_tree: candidate.merge_tree_digest,
        policy_version: current_policy_version()
    }

    approvals = load_approvals(candidate.pull_request_id)
    valid_approvals = approvals.filter(approval):
        approval.repository == current.repository
        and approval.head_sha == current.head_sha
        and approval.base_sha == current.base_sha
        and approval.merge_tree == current.merge_tree
        and approval.policy_version == current.policy_version
        and reviewer_is_eligible(approval.reviewer)
        and not approval.revoked

    checks = load_required_checks_for(candidate.digest)

    if not required_owners_approved(valid_approvals):
        return BLOCK("approval missing or stale")
    if not all_required_checks_pass(checks):
        return BLOCK("required check missing or failed")
    if candidate_changed_before_merge(candidate):
        return RECOMPUTE_AND_RECHECK

    return ALLOW_MERGE(candidate.digest)
```

In real systems, do not compare only SHA strings supplied by the pull request. The orchestrator must fetch current state from authoritative sources, verify signatures/issuers on check results where supported, and execute final verification using atomic merge mechanisms or appropriate candidate locking. `merge_tree_digest` is a conceptual field; platforms may provide a merge commit SHA or an equivalent identifier.

## 9. Common design flaws

### Retaining approvals after new commits

A pull request is approved and then updated with a new script or permission. If branch protection does not dismiss stale approvals, new content can be merged without authorized inspection. Configure dismissal/re-approval whenever new commits alter content and verify the platform actually enforces it.

### Binding approvals to pull request ID instead of revision

A pull request ID does not change when the head commit changes. If a system only stores "PR 123 approved," it is impossible to tell which commit the reviewer inspected. Approval records must include SHAs and relevant context; prior decisions must not carry over automatically to subsequent revisions.

### Testing on head when the merge candidate differs

Merge outcomes can differ from the head commit due to base branch advances, conflict resolution, or merge queues. Validate the final candidate and block merging if the candidate no longer matches tested content. If base changes do not alter the final tree, optimization policies may apply, but only with verifiable evidence.

### Required checks passing but not belonging to the current candidate

Stale statuses or statuses posted by untrusted sources can make a gate appear satisfied. Bind checks to repository, workflow identity, commit SHA, and policy version; re-verify when the candidate changes.

### Using source approvals in place of production approvals

Code reviewers may lack authority to authorize production deployments. Separate content reviews, security gates, and environment approvals; bind each decision to its corresponding artifact digest and scope.

## 10. Evidence to retain for auditing

| Evidence | Recommended fields | Purpose |
|---|---|---|
| Review snapshot | Repository ID, PR ID, head SHA, base SHA, diff/merge candidate digest | Identifies exact content the reviewer saw. |
| Approval record | Reviewer identity, role/owner, timestamp, decision, scope, revocation state | Proves who approved and whether the decision remains valid. |
| Candidate/check record | Candidate SHA/tree, workflow identity, check name, status, run ID, policy version | Proves required checks ran on the exact content. |
| Merge record | Pre-merge head/base, merge commit/tree SHA, timestamp, and actor | Proves what content was actually merged. |
| Build/provenance record | Source revision, builder identity, workflow, run ID, artifact digest, attestation | Links approved source to released artifact. |
| Deployment approval | Artifact digest, environment, approver, scope, and deploy result | Proves the exact artifact was authorized for deployment. |
| Exception/bypass record | Reason, approver, scope, expiration, and follow-up review | Tracks exceptions and accountability. |

Store evidence in an audit system with restricted access and tamper protection against controlled jobs. Preserve linkages across records rather than storing approvals, checks, and deployments as disconnected events. Retention must suffice to investigate releases or incidents occurring later.

## 11. Implementation checklist

- [ ] Approvals are stored with repository, pull request, head SHA, and base SHA.
- [ ] Final merge candidates or merge trees are identified and verified.
- [ ] New commits altering reviewed content invalidate prior approvals per policy.
- [ ] Base branch changes regenerate candidates and re-run necessary checks.
- [ ] Reviewers hold eligible roles/ownership; withdrawn approvals or demoted reviewers are excluded.
- [ ] Required checks bind to the exact candidate, workflow identity, and policy version.
- [ ] Missing, errored, cancelled, or unexecuted checks are never treated as passing.
- [ ] The system re-checks candidate and approvals immediately before merging to reduce TOCTOU risk.
- [ ] Merge queues/rebases/squashes are verified against the actual content to be merged.
- [ ] Artifact digests and provenance link back to approved source revisions.
- [ ] Publish/deploy approvals bind to specific artifacts, environments, and scopes.
- [ ] Approvals, checks, merges, bypasses, and deployment evidence are auditable.

Approvals only protect a pipeline when those decisions stay bound to the exact content and context evaluated by the reviewer. Every time content or trust conditions change, the system must create a new candidate, re-run necessary checks, and collect appropriate decisions before permitting merges or releases.
