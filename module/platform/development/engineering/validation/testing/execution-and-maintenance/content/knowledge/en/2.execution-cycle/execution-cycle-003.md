# Identifying Software Version and Tested Scope

A test result is meaningful only when you know accurately **which software was tested** and **what was included in the test scope**. The same test suite can produce different results across two builds, two configurations, or two environments. If a team only records "tested version 3.12" without identifying the actual build, artifact, and configuration, others will struggle to reproduce results or determine whether a new bug appeared after a change.

During a test cycle, a baseline must be established comprising the software version, deployed artifact, relevant configuration, environment, and agreed test scope. This baseline enables the team to execute, analyze failures, manage defects, and make regression testing decisions against the exact same target.

## 1. Distinguishing Release Version, Build, and Artifact

Version labels are often used interchangeably in daily communication, yet they describe different pieces of information:

| Concept | Meaning | Example details to record |
|---|---|---|
| Release version | Label representing the release line or level of change visible to users | `3.12.0`, `3.12.0-rc.1` |
| Build ID | Identifier of a single build creation in CI | `build-1842` |
| Source revision | Commit or revision used to produce the build | Git commit SHA, tag, or revision ID |
| Artifact | Produced installer package, binary, image, or deployment package | Package name, repository, image tag |
| Artifact digest | Content checksum of the artifact, distinguishing two artifacts even if they share a tag | SHA-256 digest |
| Runtime configuration | Settings that alter software behavior at runtime | Config profile, feature flags, config variables, database schema |

The release version answers "which release line is this?" Build ID and source revision indicate "which build run and source code created it?" Artifact digest confirms "which exact package is it?" Runtime configuration tells "under which settings is that package running?"

Consequently, recording only a version label such as `3.12.0` is usually insufficient. Two builds can carry that same label while coming from two different commits; an image tag can be re-pushed; or the same artifact can behave differently when a feature flag or schema changes. For projects using Semantic Versioning, versions can be written as `MAJOR.MINOR.PATCH` with pre-release labels like `-rc.1`, while following the project's actual release conventions.

## 2. Precisely Identifying the Target Under Test

Before running tests, the owner needs to identify the build handed over by the development team or release pipeline. Information should come from traceable sources such as pipeline logs, artifact repositories, deployment manifests, or release management systems. Do not infer the running version solely from a branch name or tag name.

Identifying the target under test can follow these steps:

1. **Select the target release candidate or build.** Record release version, Build ID, source revision, and build timestamp. If testing a patch, specify which new build it is and what changes were included.
2. **Identify the artifact.** Record package or image name, location in the artifact repository, and digest if available. For containers, prefer recording the image digest alongside the tag because tags can be updated to point to different content.
3. **Record impactful dependencies.** For multi-service systems, record versions of services or adapters involved in the flows under test. Where appropriate, also store versions of libraries, runtimes, base images, or lockfiles used to build.
4. **Record behavior-altering configuration.** Record config profile, feature flags, key configuration variables, schema version, and applied migrations. Do not put secrets such as passwords, tokens, or private keys into test records; record only configuration names or safe references.
5. **Verify the deployed build.** Cross-check deployment records against the selected artifact. You can inspect a version endpoint, running image info, deployment record, or process metadata. A successful deployment does not automatically prove the environment is running the intended target artifact.
6. **Lock the baseline for the run.** Attach the above details to a Test Run ID or Execution ID. If the artifact or configuration changes, update the baseline and re-assess impact scope before proceeding.

The example below illustrates a minimal manifest. Values are sample data only; teams must use actual project identifiers.

```yaml
test_run:
  run_id: "QA-2026-041"
  target:
    product: "commerce-api"
    release_version: "3.12.0-rc.1"
    build_id: "build-1842"
    source_commit: "7f3c2a1"
    artifact:
      repository: "registry.example.internal/commerce-api"
      digest: "sha256:<artifact-digest>"
  deployment:
    environment: "staging"
    deployed_at: "2026-12-11T08:30:00+07:00"
    config_profile: "staging"
    database_schema: "2026.12.04"
    feature_flags:
      new_coupon_engine: true
  dependencies:
    payment_adapter: "5.4.1"
```

The manifest does not need to contain every system setting. It needs enough information for another person to re-identify the artifact, environment, and configurations that could alter results. Sensitive values should be replaced with reference names pointing to a secret store or authorized configuration management system.

## 3. Determining Test Scope from Changes and Risks

Test scope describes which parts of the product will be verified in the current cycle, to what depth, and with which test types. Scope must be derived from release goals, change requests, impact analysis, and risk. Testing only the modified screens or modules can miss bugs cascading into dependent flows; conversely, testing the entire system at the same depth on every release can consume excessive time without proportionally improving assurance.

Scope can be determined in the following sequence:

### 3.1. Gather Inputs

Collect information related to the target build: new requirements, bug fixes, pull requests or change requests, list of modified modules, release notes, API changes, data migrations, dependency updates, and configuration changes. For changes lacking complete documentation, clarify with the owner before finalizing scope.

### 3.2. Impact Analysis

Trace relationships between changed components and the flows that use them. Consider at least:

- Directly modified features or components.
- Input data, stored data, and outputs that could be affected.
- APIs, services, queues, background jobs, or external systems interacting with the component.
- Dependent business flows, access permissions, and related user roles.
- Platforms, browsers, devices, or deployment configurations that could alter behavior.
- Areas with past critical defects or high impact if a bug occurs.

Impact analysis must state the rationale for every area brought into scope. If there is insufficient information to rule out a dependent component, record an assumption and request verification rather than assuming that component is unaffected.

### 3.3. Select Content and Test Levels

For each affected area, decide the appropriate test types. For example: smoke tests to confirm the deployment is usable; functional tests to verify requirements; integration tests for service boundaries; regression tests for existing flows; or performance, security, and compatibility tests when changes introduce corresponding risks. Not every release needs all test types, but a decision to skip an important test type requires justification and a risk acceptor.

### 3.4. Explicitly State Out-of-Scope Content

Record untested areas, reasons for exclusion, related assumptions, and remaining risks. "Unchanged" does not automatically mean "unaffected." Exclude an area from scope only when impact analysis indicates sufficiently low coupling or when an authorized person accepts that risk.

## 4. Representing Scope with a Matrix

A scope matrix helps test authors, executors, and approvers share the same understanding of what needs to be checked. A practical matrix may include area, scope decision, rationale, test types, and expected evidence.

Example: a release alters coupon calculation in an e-commerce system.

| Area | Scope | Rationale and verification content |
|---|---|---|
| Coupon application | In scope | Directly changed component; check validity rules, usage limits, expiration, and discount value |
| Cart and order totals | In scope | Depends on discount calculation result; check amounts, taxes, fees, and rounding |
| Checkout handoff | In scope | Must confirm amount sent to payment gateway matches order total after discount |
| Refunds or order cancellations | Targeted in-scope | Check refund amount calculation when order used a coupon |
| Unrelated admin reports | Conditionally out of scope | Exclude only if impact analysis confirms no shared pricing logic or modified data; document remaining risk |

Scope can be broken down by requirement, module, business flow, platform, or test type. Each in-scope item should link to requirements, tickets, test cases, and execution results. That way, when a requirement changes or a test fails, the team can quickly identify which part of the scope needs re-evaluation.

## 5. Defining Entry and Exit Conditions

Before executing, the team should agree on entry conditions to avoid running tests against an unclear target. Common conditions include:

- Build and artifact are identified; deployment in the test environment is verified.
- In-scope and out-of-scope items are documented, with accountable owners confirming significant exclusions.
- Necessary environment, configuration, feature flags, and schema versions are ready.
- Required test data and accounts are prepared, safe to use, and reproducible.
- Test cases and acceptance criteria are linked to in-scope requirements.

Exit conditions must reflect the cycle's objectives: mandatory tests have results; critical bugs are triaged and handled per workflow; blocked or unexecuted tests are recorded; exceptions and remaining risks have acceptors. Do not conclude pass solely based on test pass rate if high-risk flows were not executed or tests were skipped without explanation.

## 6. Handling Version or Scope Changes Mid-Cycle

In practice, teams may receive a new build after testing has started. A new build must be treated as a test target with its own distinct identifier, even if it only fixes a minor bug or retains the same release version.

When a change occurs, perform the following:

1. Record the new Build ID, source revision, artifact digest, and configuration; create a new Test Run ID or a new execution entry per tool convention.
2. Compare changes between the old and new baselines, including source code, dependencies, schema, configuration, and feature flags.
3. Re-evaluate directly affected tests, dependent flows, and required regression level.
4. Clearly mark which results belong to the old build and which belong to the new build. Do not merge them into a single report without retaining source info.
5. Update scope, criteria, and approvers if the change introduces or eliminates risks.

For instance, if the team tested `3.12.0-rc.1` and then received `3.12.0-rc.2` to fix a discount calculation bug, results from `rc.1` still hold historical value for that build. However, tests related to pricing, order totals, and payment must be rerun on `rc.2`; broader regression scope depends on the fix's impact. The final report must state which build the release decision is based on.

If only configuration or a feature flag changes while the artifact stays the same, still record the new configuration and assess impact. A test result with a flag off does not prove the feature works properly when the flag is on. Similarly, if the environment is accidentally redeployed with a different artifact, results from that point onward must be reviewed against the actual baseline.

## 7. Recommended Workflow

```mermaid
flowchart TD
    A[Receive requirements and target build] --> B[Identify source, build, and artifact]
    B --> C[Verify deployed artifact]
    C --> D[Record configuration, environment, and dependencies]
    D --> E[Analyze changes and risks]
    E --> F[Finalize in-scope and out-of-scope items]
    F --> G[Link requirements, test cases, and criteria]
    G --> H[Create baseline and Test Run ID]
    H --> I[Execute and store evidence]
    I --> J{Build or scope changed?}
    J -- No --> K[Analyze results against baseline]
    J -- Yes --> B
```

This workflow creates a clear checkpoint before running tests: the team knows which artifact it is testing, under which conditions, and within which agreed scope. If changes occur, the process loops back to identification and impact analysis so subsequent results remain traceable.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Recording only release version without Build ID or revision | Cannot identify the source code that produced the result | Record version, Build ID, and source revision in the run record |
| Using a tag like `latest` as sole identifier | Tag may later point to a different artifact | Store artifact digest and repository reference |
| Assuming the environment runs the build just handed over | Results may belong to a different artifact | Cross-check deployment record or runtime metadata before testing |
| Testing only the modified part | Misses bugs in dependent flows or related data | Perform impact analysis and select regression tests by risk |
| Not documenting out-of-scope items | Report readers may mistakenly think the whole system was tested | Clearly record exclusions, reasons, and risk acceptors |
| Mixing results from multiple builds | Cannot tell which build actually passed or caused failures | Separate Test Run IDs and link every result to its corresponding baseline |
| Not recording feature flags or schema | Cannot reproduce conditions that produced the result | Record impactful configurations and schema version in manifest |

## 9. Pre-Execution Checklist

- [ ] Release version, Build ID, and source revision are recorded.
- [ ] Artifact and digest or equivalent immutable identifier are determined.
- [ ] Test environment is verified to be running the exact target artifact.
- [ ] Impactful configuration, feature flags, schema, and dependencies are recorded.
- [ ] In-scope requirements, components, and business flows are defined.
- [ ] Out-of-scope items are recorded along with reasons and remaining risks.
- [ ] Test types and test cases are selected based on impact level.
- [ ] Entry/exit criteria and exception approvers are agreed upon.
- [ ] Test Run ID is created and results are linked to the baseline.

When this information is consistently recorded, the team can answer three critical questions for every test result: **which build was tested, what was tested, and under what conditions the result was produced**. This is the foundation for reproducing tests, tracing defects, scoping regression, and making evidence-based release decisions.
