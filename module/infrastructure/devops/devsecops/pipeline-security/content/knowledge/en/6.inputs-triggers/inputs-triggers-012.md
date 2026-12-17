# Validating trigger conditions to prevent running in the wrong environment or on the wrong ref

In the `DEVSECOPS_PIPELINE_SECURITY` module, trigger conditions decide when a pipeline runs, which source code is processed, which jobs execute, and which environments may receive a release. An overly broad trigger can let an untrusted pull request run inside a secret-bearing job; a missing clause in an `if` expression can let an experimental branch deploy to production; a flawed path filter can skip security gates when workflows or build scripts change.

Trigger conditions must be treated as part of security policy. Configurations must clearly specify event, repository, ref, actor/workflow identity, inputs, dependencies, and target environment. Every change to triggers or run conditions must be reviewed and tested for both allowed cases and cases that must be rejected.

This lesson aims to help design triggers and run conditions so pipelines process only the right source revision, event type, workflow, and environment. YAML conditions support orchestration; actual privileges must still be enforced at repositories, identity providers, registries, clouds, and deployment systems.

## 1. Trigger decision model

A workflow can be triggered by pushes, pull requests, tags, releases, schedules, manual runs, other workflows, or external integrations. After a workflow starts, individual jobs and steps are further governed by `if` conditions, `needs`, gate outcomes, and environment approvals.

Before permitting a job to execute, answer:

1. **Which event?** `push`, `pull_request`, `workflow_dispatch`, `schedule`, `workflow_call`, `workflow_run`, or another event?
2. **Which repository?** Did the event come from the target repository or a fork? Is the caller on the allowlist?
3. **Which ref?** Branch, tag, merge ref, or commit SHA? Is the ref protected and of the expected type?
4. **Which code executes?** Merged commit, pull request head, temporary merge commit, or scripts from reusable workflows?
5. **Which actor or workload initiated it?** Authenticated actor, GitHub App, bot, workflow identity, or integration?
6. **Which permissions does the job hold?** Tokens, secrets, OIDC, runners, networks, and target resources accessible?
7. **Have upstream conditions passed?** Did tests, scans, policy checks, provenance, and approvals succeed?

```mermaid
flowchart TD
    A[Event arrives at pipeline] --> B[Check event and repository]
    B --> C[Check ref, ref type, and source revision]
    C --> D[Check actor, workflow, and inputs]
    D --> E{Allowed to trigger?}
    E -->|No| X[Reject or run read-only checks only]
    E -->|Yes| F[Run job with least privilege]
    F --> G[Tests, scans, and policy gates]
    G --> H{Gates pass?}
    H -->|No| X
    H -->|Yes| I[Verify artifact digest/provenance]
    I --> J[Environment approval and deploy policy]
    J --> K[Deploy to exact environment]
```

The diagram depicts independent decision layers. A valid event does not self-prove a trusted ref; a valid ref does not prove actor authority; passing gates do not prove artifacts were not substituted. Each layer needs independent controls and evidence.

## 2. Distinguishing event, ref, and source revision

In GitHub Actions, contexts like `github.event_name`, `github.ref`, `github.ref_type`, `github.sha`, `github.head_ref`, and `github.base_ref` carry different meanings depending on the event. Never use a single ref variable uniformly across all cases without considering the event.

| Context | Typical value | Meaning during checks |
|---|---|---|
| Branch push | `github.ref` like `refs/heads/main` | Branch receiving commits; check branch protection and commit SHA |
| Tag push | `github.ref` like `refs/tags/v2.4.1` | Tag triggering workflow; verify tag and target commit |
| Pull request | `github.ref` usually `refs/pull/123/merge` | Temporary merge ref; not a branch head |
| Pull request head | `github.head_ref` | Source branch name controlled by contributor |
| Pull request base | `github.base_ref` | Target branch of pull request |
| Executed commit | `github.sha` | Commit SHA per event semantics; verify whether merge commit or head commit |
| Manual workflow | Ref selected at dispatch | Runner can pick refs; verify actual ref and actor rights |
| Schedule | Workflow runs on default branch | Never treat scheduled runs as proof that source was recently reviewed |

For pull requests, platforms may run checks on a merge ref simulating post-merge state. When comparing source head and base, use the corresponding pull request fields and verify which exact commit SHA will be built. Never assume `github.ref == 'refs/heads/main'` holds true inside a `pull_request` workflow targeting `main`.

### Comparing full refs

When a job should run solely on branch `main`, check both full ref and event:

```yaml
if: github.event_name == 'push' && github.ref == 'refs/heads/main'
```

This condition restricts the job to pushes on the `main` ref. It must still be paired with branch protection, minimal permissions, repository/workflow checks, and target system policies. Never use substrings like `contains(github.ref, 'main')` or broad prefixes to grant production access.

### Distinguishing branches and tags

Branch `release/v2` and tag `release/v2` are two distinct ref types. If a workflow allows only release tags, check event `push`, `github.ref_type == 'tag'`, and the appropriate full ref. Do not rely solely on `github.ref_name`, because it strips the distinction between `refs/heads/` and `refs/tags/`.

## 3. Designing triggers by event type

Each event carries a distinct data source and permission context. Enable only events the pipeline genuinely needs and specify clearly which jobs run from each event.

| Event | Appropriate purpose | Risks to control |
|---|---|---|
| `push` | Verify new commits on branches/tags | Branches/tags vary in trust; tags need protection |
| `pull_request` | Test changes prior to merge | Fork code may be untrusted; withhold secrets/write rights |
| `pull_request_target` | Respond to PRs in target repo context | May hold high rights/secrets; never check out and run PR code |
| `workflow_dispatch` | Manual or controlled ops runs | Users choose refs/inputs; verify actor, ref, and target |
| `schedule` | Periodic checks, maintenance | Runs on default branch; schedules may lag or be skipped under load |
| `workflow_call` | Reuse standardized workflows | Caller, inputs, secrets, and rights must be bounded |
| `workflow_run` | Trigger steps after another workflow ends | Artifacts and source from prior workflow may be untrusted |
| `repository_dispatch` | Receive events from external integrations | Payload is not authentication; verify sender source |
| `merge_group` | Validate merge queues | Configure required checks to match queue refs and semantics |
| `release` | React to release lifecycle | Distinguish draft, prerelease, published, and exact action |

### Pull requests from forks

Pull request check jobs must be designed as environments running untrusted code:

- Grant only source read access and minimal reporting rights.
- Never inject production secrets, publish tokens, or internal network credentials.
- Run on ephemeral, isolated runners without sharing sensitive workspaces/caches with release jobs.
- Never let PR code alter run conditions, privileged scripts, or security gates inside high-privilege contexts.
- If commenting or status updates are needed, separate write-privileged actions into a dedicated job handling validated data without running PR code.

Internal pull requests are also not implicitly trusted. Unmerged source can contain malicious code or contributor accounts may be compromised. Restrict rights per job rather than relying solely on org membership.

### Caution with `pull_request_target`

`pull_request_target` executes in the target repository context and can carry higher token permissions or secrets than `pull_request`. It suits metadata-driven PR management, yet must never check out and execute scripts, actions, or dependencies from untrusted head branches inside privileged jobs. Metadata like titles, bodies, branches, and labels remain contributor-controlled data; pass them safely via environment variables and validate for intended use.

## 4. Controlling branch and tag filters

`branches`, `branches-ignore`, `tags`, and `tags-ignore` constrain which refs can trigger a workflow. They are orchestration filters, not replacements for branch protection or target system permissions.

Example workflow accepting pushes only to the default branch and release tags matching conventions:

```yaml
on:
  push:
    branches:
      - main
    tags:
      - 'v*'
```

This example allows branch `main` and tags starting with `v`. If a release workflow should run solely on tags, separate workflows or separate jobs with explicit event/ref conditions. Never let a deploy job run on both branch pushes and tags merely because both filters are declared together.

Notes:

- Branch/tag patterns in trigger configs match per platform rules; do not prepend `refs/heads/` to filter values unless required by schema.
- When both `branches` and `paths` are declared, both branch and path conditions must match for the workflow to run.
- For tag pushes, path filters do not apply the same way as branch pushes; never rely on `paths` to protect release tags.
- `branches` and `branches-ignore` cannot be combined for the same event/ref filter under some schemas; use negated patterns or separate ignore settings per platform docs.
- Pattern `v*` checks only naming shape; it does not verify tag creator, signature, target commit, or immutability.
- Protect branches/tags in source control, limit tag creation/deletion rights, and audit ruleset changes.

### Never use filters as authorization

A workflow can be triggered manually on another ref or invoked via a different event. Therefore, sensitive jobs must self-verify event/ref and enforce environment protection, OIDC trust policies, or IAM policies at target systems. Never grant a production role merely because a workflow file specifies `tags: ['v*']`.

## 5. Controlling path filters and configuration changes

Path filters reduce run counts by triggering workflows only when relevant paths change. If the path list is incomplete, edits to workflows, build scripts, or policies can skip security checks.

For secure pipelines, typically consider these path groups:

- Source code and tests.
- CI/CD workflows and reusable workflows.
- Build, test, scan, release, and deploy scripts.
- Dockerfiles, buildpacks, container manifests, and runner image definitions.
- Lockfiles, dependency manifests, package registry configs.
- Policies, security configs, CODEOWNERS, and branch rules managed as code.
- Files generating SBOMs, provenance, signing, and deployment metadata.

Example:

```yaml
on:
  pull_request:
    branches: [main]
    paths:
      - 'src/**'
      - 'tests/**'
      - 'ci/**'
      - '.github/workflows/**'
      - 'policy/**'
      - 'Dockerfile*'
      - '*lock*'
```

This is an illustrative example; add actual project paths. Never rely on path filters as the sole determinant of whether security gates run. Separate path-filtered source check workflows from baseline policy workflows that always run whenever workflows, scripts, dependencies, or permission configs change.

### Diff behavior and limits

Platforms may compute path filters using different diffs between pull requests and pushes. In GitHub Actions, pull requests usually use a three-dot diff between head and base; branch pushes use a two-dot diff between prior and new commits. File renames, deletions, merge bases, and large changed-file counts can affect outcomes. GitHub also imposes limits on the number of files inspected for path filtering; when diffs exceed limits, workflows may trigger unexpectedly. Check platform docs and test edge cases.

If a workflow is skipped due to path filters, required checks may fail to report success and leave pull requests stuck pending. Design required checks so statuses report clearly; never let a filter inadvertently bypass mandatory gates.

## 6. Writing clear and safe `if` expressions

`if` expressions determine whether jobs or steps run after a workflow triggers. Conditions should be concise, explicit, and testable. For jobs holding publish/deploy privileges, check event, full ref, and required preconditions.

Example build job running only on pushes to `main`:

```yaml
if: github.event_name == 'push' && github.ref == 'refs/heads/main'
```

Example release job running only on identified release tags:

```yaml
if: github.event_name == 'push' && github.ref_type == 'tag' && startsWith(github.ref, 'refs/tags/v')
```

The second condition still checks only a tag prefix. Granting release rights requires validating tags against strict conventions, protecting tags, verifying commit SHAs, workflow identities, artifact provenance, and approvals. When permitting only one specific tag, compare the exact full ref.

### Avoid broad negation conditions

Conditions like `github.event_name != 'pull_request'` can inadvertently allow all remaining events, including unexpected ones. For privileged jobs, explicitly allowlist permitted events instead of excluding a single event.

Avoid long, hard-to-read expressions with many `&&`/`||` branches. Use parentheses to clarify precedence, or move complex checks into a low-privilege metadata validation job outputting validated enums/booleans to downstream jobs. Never let titles, bodies, branch names, or free-form payloads become part of shell commands.

### Never treat conditions as the sole permission boundary

Anyone authorized to edit workflows can alter `if` expressions. If a cloud role is granted solely because a job declares `environment: production`, another workflow can attempt to declare the same environment. Trust policies must bind issuer, audience, repository, ref, workflow identity, and environment using claims genuinely verified by the provider.

## 7. Coordinating jobs with `needs` and statuses

Release/deploy jobs must depend on all mandatory checks. Use `needs` to express dependencies and explicitly check upstream job statuses.

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/test.sh

  scan:
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/scan.sh

  verify-provenance:
    needs: [test, scan]
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/verify-provenance.sh

  deploy:
    needs: [test, scan, verify-provenance]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    environment: production
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/deploy.sh
```

This example illustrates ordering; configure actual artifacts/digests, permissions, OIDC, and environment protections. `needs` guarantees ordering and dependency status per platform semantics, yet the deploy script must still verify the exact artifact being deployed.

### Status functions

In GitHub Actions, `success()`, `failure()`, `cancelled()`, and `always()` govern whether jobs/steps run across different dependency outcomes. `if` expressions typically imply a success check unless overridden by an explicit status function.

- Use `success()` for steps requiring all upstream dependencies to succeed.
- Use `failure()` for diagnostics collection or incident alerts; never grant deploy permissions to these jobs.
- Use `cancelled()` for cleanup/logging when workflows cancel, if the platform permits execution.
- Use `always()` cautiously for cleanup or reporting that must run across outcomes; never use it to force deploy jobs regardless of gates.

Never set `continue-on-error: true` on security scans or provenance checks when policy mandates fail-closed behavior. When exceptions are needed, use an approval workflow with owner, reason, expiration, and audit records.

## 8. Manual run conditions and environment selection inputs

`workflow_dispatch` supports manual operations, yet senders can pick refs and inputs. Inputs represent requested data; they do not prove the sender holds deployment rights.

When offering environment choices, use explicit enums and map them to fixed jobs/environments. Never build environment names, runner labels, cloud roles, or namespaces from arbitrary strings.

```yaml
on:
  workflow_dispatch:
    inputs:
      target:
        description: Target environment
        type: choice
        required: true
        options:
          - staging
          - production

permissions:
  contents: read

jobs:
  deploy-staging:
    if: inputs.target == 'staging'
    environment: staging
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/deploy-staging.sh

  deploy-production:
    if: inputs.target == 'production' && github.ref == 'refs/heads/main'
    environment: production
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/deploy-production.sh
```

This is an illustrative skeleton. The production job also requires verifying authorized actors or workload identities, environment approvals, branch protection, and cloud-side OIDC trust policies. `choice` constrains UI input, yet inputs must be treated as data and re-validated prior to use. Never assume someone clicking run holds production rights simply because the workflow displays the option.

If `workflow_dispatch` allows choosing refs, sensitive jobs must check full ref and source revision. Someone permitted to launch a workflow can pick another branch; never rely solely on `github.ref_name` or input values to decide permissions.

## 9. Controlling scheduled and invoked workflows

### Schedule

`schedule` workflows run on cron schedules on the default branch. They fit periodic checks, report refreshes, or dependency audits. Do not rely on schedules for time-exact releases because runs can be delayed or dropped under high platform load. Never assume schedules run on active development branches; verify actual ref and workflow identity.

If scheduled workflows hold cloud rights or secrets, restrict rights to the required job, use dedicated identities, and audit every run. Editing a script on the default branch affects future scheduled runs; protect workflows and scripts with reviews.

### Workflow call

Reusable workflows (`workflow_call`) must declare typed inputs and explicit secret passing. Restrict callers, pin workflows to commit SHAs, and review both callers and source workflows. Never accept free-form inputs to select privileged runners or cloud roles. When central workflows hold sensitive rights, verify source workflow and caller identities using appropriate claims.

### Workflow run

`workflow_run` can trigger downstream steps once another workflow completes. Exercise caution because the triggered workflow can run with higher permissions and secrets than the source workflow. If the source workflow handled untrusted pull requests, its artifacts remain untrusted data.

- Check source workflow name, repository, branch/ref, and conclusion against policy.
- Never check out source or run scripts extracted from untrusted workflow artifacts in high-privilege jobs.
- Verify artifact digest, provenance, source revision, and builder identity before consumption.
- Download only artifacts identified from the exact run ID; inspect paths, symlinks, and contents prior to extraction.
- Separate comment/label writes or deployments from steps processing untrusted data.

### Repository dispatch and external integrations

Payloads from `repository_dispatch` or webhooks can carry branches, versions, environments, or package names. Never trust self-declared identities or rights inside payloads. Authenticate integrations at the webhook/app layer, validate schemas and value allowlists, limit payload size, and grant rights strictly per verified integration identity.

## 10. Protecting environments and deployment steps

Environments like `development`, `staging`, and `production` require distinct policies. Deploy jobs should run only when triggers, refs, gates, and approvals align.

| Control | Development | Staging | Production |
|---|---|---|---|
| Permitted refs | Defined dev branches | Approved release candidate/branch | Protected release branch/tag |
| Credentials | Sandbox, narrow scope | Dedicated staging credential | Dedicated OIDC/workload identity, short sessions |
| Approval | Per team process | Optional release owner | Independent reviewer or change approval |
| Artifact | Experimental build | Test/gate-passed artifact | Exact verified and promoted digest |
| Network | Isolated, no production access | Required staging services only | Strict network policy and audit |
| Rollback | Per team needs | Prior verified artifact | Controlled, recorded rollback procedure |

In GitHub Actions, environment protection rules can require reviewers, restrict allowed branches/tags, and apply additional deployment conditions depending on plan/platform. Environment settings must be verified independently; merely declaring `environment: production` in YAML does not create approvals or enforce cloud restrictions by itself.

### Binding approvals to specific artifacts

Approvals should display commit SHA, artifact digest, release metadata, and security gates. If an artifact can be swapped post-approval, the approval no longer binds to actual contents. Deploy jobs must re-verify digest and provenance immediately before execution.

### Separating deployment identities

Test jobs receive zero production credentials. Deploy jobs use OIDC/workload identities with trust policies binding issuer, audience, repository, ref, event, workflow, and environment per claims supported by the cloud provider. Roles may access only required target resources. Never rely solely on `if` expressions to guard roles.

## 11. Controlling concurrency and run cancellation

Concurrency prevents two simultaneous deployments or mutations of the same resource. However, concurrency keys constructed from refs/inputs can collide or cancel unrelated runs if data is unnormalized.

Example:

```yaml
concurrency:
  group: deploy-${{ github.repository }}-${{ github.ref }}
  cancel-in-progress: false
```

For production deployments, `cancel-in-progress: false` is usually safer when mid-flight cancellation could leave inconsistent state. Check platform semantics and specific release strategies. For branch tests, canceling superseded runs can save resources.

Checklist items:

- Does the key include repository and ref/trust domain to avoid cross-project collisions?
- Can inputs manipulate the key and cancel another run?
- Do two different workflows unintentionally share the same group?
- When a run is canceled, are cleanup and credential revocation performed?
- Can a deploy job be canceled mid-resource-change; are rollback/health checks in place?

Concurrency is an orchestration control, not an authorization mechanism. Never treat group names as proof a run is authorized to deploy.

## 12. Matrix testing triggers and conditions

Every sensitive workflow must test both valid and invalid cases. Test matrices should cover events, repositories, refs, actors, workflow identities, inputs, dependencies, and environments.

| Scenario | Test job | Build/publish job | Production deploy job |
|---|---|---|---|
| Pull request from fork | Runs read-only on isolated runner | No publish | Does not run |
| Internal pull request | Runs tests/scans per policy | No release credentials | Does not run |
| Feature branch push | Runs tests | Experimental build if needed | Does not run |
| Protected `main` push | Mandatory tests and scans | Build and provenance per policy | Waits for gates and approval |
| Valid release tag | Verifies commit/tag | Builds or verifies release artifact | Deploys only with valid digest/provenance |
| Malformed or unprotected tag | Optional read-only checks | Does not release | Does not run |
| Manual dispatch on disallowed ref | Rejects or runs checks only | No publish | Does not run |
| Schedule | Runs allowed periodic task | Does not release by default | Does not run without dedicated policy |
| Untrusted source workflow finishes | Grants no elevated rights | Inspects data/artifacts as untrusted | Does not run |
| Wrong OIDC audience/repo/ref | No impact on read-only jobs | Identity provider rejects | Target system rejects |
| Security gate failed or skipped | Logs failure | Does not release | Does not run |
| Wrong artifact digest/provenance | Detects mismatch | Blocked | Blocked |

### Edge-case tests

- Branches named similarly to `main`, tags sharing names with branches, and refs from other repositories.
- Pull requests altering workflows, deploy scripts, policies, or lockfiles.
- Path filters encountering renames, deletions, high file counts, or unlisted files.
- Dependency jobs skipped, failed, timed out, or canceled.
- Manual inputs missing, mistyped, outside allowlists, or picking production from unauthorized refs.
- Actors lacking approval rights; different workflows in the same repository requesting OIDC roles.
- Artifacts downloaded from other runs, mismatched digests, or provenance signed by untrusted builders.

Run tests in sandboxes with simulated tokens/credentials. Confirm target systems reject unauthorized requests; inspecting `if` expressions alone does not prove roles or resources are protected.

## 13. Automated configuration and policy validation

Combine syntax, schema, and policy-as-code validators:

- YAML parsers/linters catch syntax, indentation, and structural errors.
- Platform-aware schema validators verify events, filters, expressions, permissions, and job dependencies.
- Security linters check action pinning, token permissions, dangerous events, secret inheritance, and deploy conditions.
- Policy-as-code confirms sensitive jobs have proper event/ref allowlists, environments, gates, and identities.
- Workflow condition tests verify allow/deny behavior across expressions and triggers.
- Audit/drift detection reconciles active configurations against reviewed files.

Tools such as `actionlint` can validate GitHub Actions workflows and expressions alongside specialized security linters. Tools do not replace human reviews and behavioral tests. Policies should not merely search for strings like `production` or job names like `deploy`; analyze actual structure and effective permissions.

### Descriptive policy example

```yaml
workflow_rules:
  production_deploy:
    allowed_events:
      - push
      - workflow_dispatch
    allowed_refs:
      - refs/heads/main
      - refs/tags/v* # Accepted only when verified by tag protection and release policy
    required_jobs:
      - test
      - security_scan
      - verify_provenance
    required_environment: production
    require_approval: true
    require_oidc: true
    require_artifact_digest: true
```

This is an illustrative policy structure, not an official GitHub schema. Organizational parsers must define precisely how tag wildcards, dispatch events, approval records, and job states are evaluated. Avoid tag wildcards unless tag protection, commits, and provenance checks are enforced.

## 14. Dangerous configuration patterns

| Pattern | Risk | Mitigation |
|---|---|---|
| Deploy runs on every `push` | Feature branches could deploy | Check event and full ref; protect branches |
| Checking only `ref_name == main` | Confuses ref types or event contexts | Check `event_name` and full ref |
| `if: event != pull_request` | Other events may execute unexpectedly | Explicitly allowlist events |
| Fork PR receives secrets | Untrusted code can steal credentials | Never inject secrets; isolate runners |
| `pull_request_target` checks out head and runs scripts | PR code executes in privileged context | Never execute head code; separate read-only jobs |
| `workflow_run` trusts PR workflow artifacts | Artifacts may hold malicious code or paths | Verify run, digest, provenance, and treat as untrusted |
| Path filters omit workflows/policies | Security changes fail to trigger gates | Include config files and keep always-run policy workflows |
| `always()` on deploy | Deploy may run after gate failure/cancellation | Check dependency status; reserve `always` for cleanup/reporting |
| `continue-on-error` on scans | Gates may fail while pipeline still releases | Fail closed or use approved exceptions |
| Environment read directly from inputs | Users may select out-of-policy targets | Map enums to fixed environments and approvals |
| Schedules used for punctual releases | Schedules may lag or skip | Use verified release triggers and status monitoring |
| Concurrency keys from free-form inputs | Could cancel unrelated workflows | Normalize and namespace keys by repository/ref |
| `if` conditions as sole defense | Anyone editing workflows can remove conditions | Enforce target-side trust policies/IAM and environment protections |

## 15. Rolling out and changing trigger conditions

Trigger edits can cause pipelines to run more often, less often, or under altered privilege contexts. Roll out changes with controls:

1. Describe affected events/refs/jobs and the rationale for change.
2. List token permissions, secrets, runners, networks, and environments jobs may receive.
3. Review related workflows, scripts, policies, and reusable workflows; require appropriate owner approvals.
4. Run lint/schema/security policy checks and allow/deny test matrices.
5. Test in sandbox repositories or non-sensitive environments.
6. Merge via protected branches; observe initial runs and verify ref, source SHA, gates, identity, and audit records.
7. Enable publish/deploy rights only after conditions and approvals behave properly.
8. Maintain a rollback plan; if privileges were exposed, revoke related sessions/tokens and audit runs executed while the change was live.

If a trigger was accidentally broadened, reverting YAML does not automatically revoke issued credentials or published artifacts. Evaluate runs that occurred, revoke credentials, verify artifacts, and inspect related deployments.

## 16. Auditing and monitoring execution decisions

To investigate why a job ran or was skipped, logs must connect events to source, conditions, and effective permissions. Record at minimum:

- Repository ID/name, workflow run ID, attempt, and job ID.
- Event name, actor/integration identity, ref, ref type, and commit SHA.
- Pull request number, base/head repositories, and SHAs where applicable.
- Validated inputs in non-sensitive form; never log secret-bearing payloads.
- Filter/condition outcomes, dependency outcomes, and policy version.
- Runner identity/class, token audience/role (without saving tokens), environment, and approval records.
- Artifact digest, provenance verification outcome, and deployment target.
- Approver, timestamp, and deployment result.

Monitor anomalies such as deployments from non-allowlisted branches, new tags bypassing release processes, manual dispatches from unfamiliar actors, production jobs lacking approvals, OIDC requests from unexpected workflows, or skipped security gates. Alerts should link directly to run IDs and applied policies for investigation.

## 17. Effectiveness metrics

Use these metrics to evaluate trigger condition quality:

- Percentage of sensitive workflows enforcing explicit event and full-ref allowlists.
- Percentage of production jobs depending fully on tests, scans, and provenance gates.
- Percentage of production environments enforcing branch restrictions and approvals.
- Count of workflows with broad triggers or path filters omitting security configs.
- Count of privileged jobs triggered from out-of-policy events/refs.
- Percentage of test matrices covering allow and deny cases across branches, tags, events, and inputs.
- Count of deployments rejected due to invalid identity, artifact digest, or approval.
- Time to detect and remediate trigger drift or wrong-environment runs.

Do not optimize metrics purely for successful workflow runs. A pipeline can stay green simply because triggers are overly broad or security gates are skipped. Measure both legitimate flow allowance and invalid flow rejection.

## 18. Reviewer checklist

- [ ] Events are explicitly enumerated; no unintended triggers exist.
- [ ] Source repositories and callers are identified.
- [ ] Branches/tags are compared by full ref and exact ref type.
- [ ] Pull requests/forks run with least privilege, zero secrets, and isolated runners.
- [ ] No PR code executes inside `pull_request_target` or privileged workflows.
- [ ] Path filters include workflows, scripts, policies, dependencies, and needed build configs.
- [ ] `if` expressions are concise, properly parenthesized, and avoid broad negations.
- [ ] Deployments depend on all mandatory security gates; no `always()`/`continue-on-error` bypasses.
- [ ] Manual inputs enforce schemas/allowlists and do not self-grant environment rights.
- [ ] Reusable/dispatched/triggered workflows verify callers, sources, and artifacts.
- [ ] Production environments enforce branch restrictions, approvals, and dedicated identities.
- [ ] OIDC trust policies bind issuer, audience, repository, ref, workflow, and environment appropriately.
- [ ] Artifact digests/provenance are verified immediately prior to deploy.
- [ ] Concurrency keys prevent free-form inputs from canceling unrelated runs.
- [ ] Allow/deny tests, audit logs, and rollback plans are in place.

## 19. Self-assessment questions

1. Which events can trigger the workflow, and which source revision does each event execute?
2. Can fork pull requests cause any job to receive secrets, write tokens, or internal runners?
3. Could a tag sharing a branch's name enter the same release job?
4. Could path filters skip edits to workflows, deploy scripts, policies, or lockfiles?
5. If tests or scans are skipped, could deploy jobs still run via `always()` or `continue-on-error`?
6. Can manual workflow operators select refs or environments outside allowlists?
7. Can reusable workflows be invoked by untrusted callers with secrets or high privileges?
8. Can `workflow_run` receive artifacts from runs handling untrusted code, and how are artifacts verified?
9. Do cloud trust policies reject tokens with wrong repository, ref, event, workflow, or audience?
10. Can audit logs explain why a deployment was permitted, denied, or skipped?

Well-designed trigger conditions ensure pipelines run the right work on the right source and target environment while rejecting invalid event/ref/identity combinations. When triggers, filters, `if` clauses, dependencies, environments, and trust policies are designed together, pipelines lower the risk of executing wrong refs, bypassing security gates, or exposing production resources to untrusted code.
