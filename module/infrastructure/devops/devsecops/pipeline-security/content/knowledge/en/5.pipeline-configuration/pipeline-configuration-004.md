# Keep Execution Logic Reviewable and Avoid Overly Dynamic Command Generation

CI/CD pipeline configurations determine which code executes, in which environment it runs, what permissions it receives, and where artifacts can be delivered. A configuration that is hard to read or generates commands too dynamically from input data can conceal dangerous behavior, distort review results, and open paths to unintended execution. Therefore, pipeline configurations must make control flow, permissions, and critical commands explicit; values that vary by input must be validated and passed strictly as data.

Keeping logic reviewable does not mean every configuration must be long or repetitive. Shared workflows, templates, and parameterization can be used to reduce duplication, provided reviewers can still determine the actual runtime behavior after shared components are applied. The goal is for every change to be understood, verified, and traced before the pipeline executes.

## 1. Why configuration reviewability is a security control

Pipelines typically run with permissions to access repositories, registries, secret managers, and deployment environments. A small change in conditional expressions, scripts, or parameters can cause a job to run on different events, bypass security gates, or use credentials in unintended contexts. If a configuration contains multiple layers of interpolation, string-concatenated commands, or dynamically generated execution steps, reviewers struggle to determine exactly what will run.

Common issues include:

- A variable controlled by a pull request or commit message is concatenated directly into a shell command.
- A step uses `eval`, `source`, or a similar mechanism to interpret data as executable code.
- A script is downloaded from an unpinned URL and immediately executed on the runner.
- A workflow invokes actions, plugins, or scripts using mutable version tags without thorough review.
- Job execution conditions are constructed from complex strings, making it hard to determine which cases are permitted to release.
- A shared template hides permissions, secrets, or deployment steps behind input parameters.
- A matrix configuration or step list is generated from untrusted data, causing execution scope to expand unexpectedly.
- Commands are split across multiple layers of indirection so logs and reviews fail to clearly show the final program executed.

Reviewability is part of defense-in-depth. Quality reviews catch changes to permissions, control flow, and data handling before they affect runners. Clear configurations also support post-incident audits by showing which jobs ran, which conditions were satisfied, and which commands were called.

## 2. Principles for designing understandable configurations

A well-designed configuration conveys the pipeline's intent through clearly named steps, defined inputs, and bounded permissions. Reviewers should be able to answer: when does the job run, on which code, on which runner, with what permissions, executing which commands, producing what data, and on what evidence does the next step rely.

Practical principles:

1. **Explicit declarations:** use job and step names that describe concrete actions, such as `run_unit_tests` or `verify_artifact_signature`.
2. **Limit scope:** each job receives only the permissions, secrets, and network connectivity needed for its task.
3. **Keep commands stable:** commands and executables should be defined within the repository or a controlled source, rather than assembled from arbitrary input strings.
4. **Separate data from code:** pass parameters through data mechanisms; never interpolate directly into code snippets or shell commands.
5. **Simple conditions:** expressions governing release decisions should be short, readable, and testable case by case.
6. **Traceable dependencies:** pin actions, plugins, images, and shared workflows to immutable identifiers or verified revisions.
7. **Minimize surprises:** avoid steps with hidden side effects, commands that fetch and run code from unknown origins, or scripts that self-modify the running configuration.
8. **Reproducibility:** record tool versions, inputs, and artifact digests to explain the outcome of a run.

Step names should describe what happens rather than using generic words like `run`, `process`, or `deploy`. If a single step performs multiple tasks with different privilege needs, consider splitting it into separate steps or jobs to clarify permission boundaries and evidence.

## 3. Keep control flow explicit

Pipeline control flow includes triggers, conditions, job dependencies, execution matrices, and termination steps. Configurations should clarify the path from code validation to build, verification, and deployment. Avoid letting a variable or expression of unclear origin single-handedly govern the entire release flow.

Conceptual flow model:

```mermaid
flowchart TD
    A[Commit or pull request] --> B{Allowed event?}
    B -- No --> X[Terminate without release]
    B -- Yes --> C[Validate code and workflow]
    C --> D{Required checks pass?}
    D -- No --> X
    D -- Yes --> E[Build from verified commit]
    E --> F[Verify artifact and provenance]
    F --> G{Meets release policy?}
    G -- No --> X
    G -- Yes --> H[Environment approval]
    H --> I[Deploy exact digest]
```

Trigger conditions and deployment conditions must be distinguished. A pull request may be allowed to run tests but must not receive release secrets or deploy to production. Deployment jobs must check branch state, event type, environment, and approvals per policy. Do not rely on a flag set by an earlier job such as `deploy=true` as the sole basis for granting deployment privileges.

When conditions branch multiple ways, lay out each case explicitly. For complex logic, extract conditions into a clearly named verification or policy check job that emits typed outputs and records results. Do not pack numerous security decisions into one long expression that prevents reviewers from easily spotting edge cases.

## 4. Avoid generating shell commands from input data

The most common risk of dynamic commands is data being interpreted as part of execution syntax. Values may come from branch names, tag names, commit messages, workflow inputs, manifest files, artifacts, or tool outputs. Even seemingly benign data like package names or paths must be handled in context.

Unsafe example:

```sh
# Unsafe: concatenating data into a command and asking the shell to re-evaluate it
eval "deploy-tool --environment $TARGET_ENV --package $PACKAGE_NAME"
```

In this case, `TARGET_ENV` or `PACKAGE_NAME` could contain characters that alter the command structure. `eval` forces the shell to parse the string an extra time, making quoting and data control difficult.

Pass values as separate arguments and validate against an allowlist:

```sh
#!/bin/sh
set -eu

case "$TARGET_ENV" in
  staging|production) ;;
  *)
    printf '%s\n' 'Environment is not allowed' >&2
    exit 2
    ;;
esac

case "$PACKAGE_NAME" in
  service-api|service-web) ;;
  *)
    printf '%s\n' 'Package is not allowed' >&2
    exit 2
    ;;
esac

deploy-tool --environment "$TARGET_ENV" --package "$PACKAGE_NAME"
```

This example illustrates argument separation and value restriction. In real deployments, allowlists must come from reviewed policies or trusted configurations; never derive the allowlist from the same input being validated. If a tool provides a typed API or parameter interface, prefer that interface over building command strings.

Rules to remember:

- Do not use `eval`, `source`, or execute the contents of a variable as code.
- Do not concatenate untrusted data directly into commands, scripts, template expressions, or executable filenames.
- Use separate arguments, proper quoting, and type/value validation before invoking programs.
- Restrict values to an allowed list when the input domain is known, such as environment names or package names.
- For paths, normalize and verify the path stays within the expected directory; reject traversal and disallowed paths.
- For URLs, restrict schemes and hosts; avoid downloading executable code from user-controlled addresses.
- Log normalized values where necessary without logging secrets or sensitive content.

Proper shell quoting alone does not replace business logic validation. A safely passed value can still represent an environment or package that the job is not permitted to use. Both layers are required: safe data passing and policy-based value validation.

## 5. Use parameterization without losing reviewability

Parameterization supports workflow reuse, but parameters can alter commands, permissions, or deployment targets. Distinguish data parameters from parameters capable of changing security behavior.

| Parameter type | Examples | Control approach |
|---|---|---|
| Data values | Package version, report name, test mode flag | Validate type, length, format, and permitted values |
| Bounded choices | `staging` or `production` environment | Allowlist; separate approval conditions and permissions per environment |
| Permission-affecting parameters | Whether to issue tokens, grant registry write, or deploy | Do not allow callers to toggle freely; fix inside trusted workflows and policies |
| Program-selecting parameters | Script name, action, plugin, or image | Choose from reviewed list, pin revision/digest, and verify source |
| Flow-altering parameters | Dynamically generated lists of jobs, commands, steps, or matrices | Enforce schema, size, value domains, and conditions; review generation logic |

A shared workflow should explicitly declare required inputs, safe defaults, data types, and valid value sets. Never allow callers to pass arbitrary shell strings or arbitrary script paths if the workflow can run them with elevated privileges. When behavioral selection is needed, use enums or fixed named branches.

Pseudocode example for bounded parameters:

```yaml
workflow: deploy_service
inputs:
  environment:
    type: enum
    values: [staging, production]
  service:
    type: enum
    values: [api, web]
  artifact_digest:
    type: string
    required: true

policy:
  production_requires_approval: true
  deploy_command: fixed
  artifact_source: verified_registry
```

This is illustrative, not syntax for a specific platform. The intent is that callers can choose only from predefined options. Production permissions, artifact sources, and deployment commands remain controlled by the trusted workflow and policy.

## 6. Be cautious with matrices and dynamically generated configurations

Build matrices are useful for testing multiple runtime versions, operating systems, or configurations. However, if a matrix is generated from untrusted content, job counts and input values can grow unexpectedly, leading to resource exhaustion, execution on inappropriate runners, or unintended expansion of test/execution scope.

When using matrices:

- Define valid value lists in trusted configurations or reviewed files.
- Cap maximum combination counts and exclude unsupported combinations.
- Never allow pull request data to inject runner labels, permissions, secrets, or deployment environments.
- Separate test matrices from release matrices; release matrices must be much more tightly controlled.
- Document the data source generating the matrix and validate its schema before expanding into jobs.
- Handle empty lists, duplicates, or anomalous values deterministically.

If a contributor-editable configuration file can add jobs, review that file as executable code. Never use matrix output generated by an untrusted job to decide which commands a privileged job runs or which environment it selects.

## 7. Control scripts, actions, plugins, and shared workflows

Every component invoked by a pipeline can execute code within the job's privilege scope. Therefore, know the origin and revision of actions, plugins, container images, externally fetched scripts, and reusable workflows.

Required practices:

- Pin actions or plugins to immutable commits/revisions where supported by the platform; do not rely on mutable tags for sensitive steps.
- Pin images by digest rather than solely using tags that can be overwritten.
- Review the code or release origin of shared scripts; identify owners and update procedures.
- Store shared workflows in protected repositories with mandatory reviews and versioning.
- Avoid downloading scripts from `latest`-style URLs and executing them. When tools must be downloaded, verify signatures or checksums against trusted independent sources and pin versions.
- Limit job permissions when calling external components; never pass production secrets to actions used merely for routine checks.
- Inspect permission or behavior changes when upgrading workflow dependencies.

A shared workflow should not hide sensitive behavior behind an ambiguous input. Input names, default values, and their effects must be documented. When a shared workflow holds deployment permissions, calling repositories must know the exact revision and policy being applied.

## 8. Separate configuration, scripts, and data

A reviewable configuration typically separates three parts: workflow declarations, execution scripts, and input data. Declarations show when steps run and which permissions are granted. Scripts reside in protected repositories so they can be reviewed like source code. Data is passed via parameters or schema-validated files and verified before use.

Simple illustrative structure:

```text
repository/
  .ci/
    workflows/
      verify.yml
      release.yml
    scripts/
      run-tests.sh
      verify-artifact.sh
      deploy-approved-digest.sh
    schemas/
      release-manifest.schema.json
```

Paths are illustrative only. The benefit of this organization is that reviewers can inspect workflows, scripts, and schemas independently. When a script changes, the diff shows execution commands changing. When a schema changes, the diff shows the data contract changing. When a workflow changes, reviewers can focus on triggers, permissions, and conditions.

Avoid generating a new script by concatenating string fragments from workflow variables if the script can be saved as a file and reviewed beforehand. If a configuration file or script must be generated at runtime, generate it only from fixed templates using validated data, restrict file permissions, and never execute generated content if the input source is untrusted.

## 9. Handling CI platform inputs and expressions

CI platforms have their own syntax for expressions, environment variables, and interpolation. A value that is safe in YAML can become dangerous when inserted into a shell, template, or another tool's command. Identify the exact stage where expressions are evaluated and the context into which values are injected.

General principles:

- Read platform documentation on how expressions expand, how outputs are passed, and how special characters are handled.
- Prefer passing values through environment variables or typed inputs, then reading them as data inside scripts; still validate values.
- Never place expressions potentially controlled by users directly into shell bodies.
- Never use commit contents, branch names, or arbitrary inputs as part of privileged conditional expressions without normalization and validation.
- For generated JSON/YAML files, use standard serializers rather than manual string concatenation to avoid escaping and structural flaws.
- Validate rendered templates or generated configurations using appropriate parsers and policy checkers.

Example illustrating direct interpolation risk:

```yaml
# Unsafe pseudocode: input may be expanded directly inside the shell
steps:
  - run: deploy-tool --ref "${{ untrusted_input }}"
```

A safer pattern passes input into an environment variable, then validates and passes it as a separate argument inside a script:

```yaml
# Pseudocode: verify exact syntax and env handling for your platform
steps:
  - env:
      REQUESTED_REF: ${{ untrusted_input }}
    run: ./ci/verify-and-use-ref.sh
```

The `verify-and-use-ref.sh` script must validate the format and policy of `REQUESTED_REF`, then pass the value as a data argument. Moving a value to an environment variable alone does not eliminate all risks; the value still requires validation and must never be fed into `eval` or code interpolation.

## 10. Validate configurations before execution

Pipelines should include checks on configurations and scripts before allowing changes into protected branches. These checks may include:

- YAML/JSON syntax parsing and schema validation.
- Workflow linting to detect invalid fields, overly broad permissions, or dangerous usage patterns.
- Detecting commands with `eval`, dynamic script download-and-execute patterns, or unpinned action references.
- Checking token permissions, secret mappings, triggers, and environment conditions.
- Verifying script paths, image sources, and tool versions.
- Comparing rendered configurations against approved policies.
- Testing scripts and policy checks with valid inputs, malformed inputs, and edge cases.

Linters and policy checks also have limitations. A single warning does not convey full behavior, and passing a linter does not prove a pipeline is secure. Reviewers still need to understand privileged steps, data flows, and invoked component origins. Automated checks should complement manual review and permission audits.

## 11. Risk-based review of pipeline changes

Workflow changes must be reviewed as code capable of controlling systems. Review rigor should increase when changes can impact secrets, permissions, artifacts, registries, or deployment environments.

Changes requiring special scrutiny:

- Adding or modifying triggers, conditions, and inter-job dependencies.
- Expanding token permissions, adding secrets, or changing OIDC identities.
- Changing runners, images, networks, or workspace/cache sharing.
- Adding actions, plugins, externally fetched scripts, or shared workflows.
- Changing command generation, input handling, matrix generation, or config file generation.
- Bypassing, weakening, or modifying security gates.
- Changing artifact sources, digests, signatures, provenance, or deployment steps.

Assign workflow owners and establish appropriate reviewer rules. Changes to permissions or release paths may require reviewers from security or platform operations teams. Change authors should not self-approve security exceptions for their own changes.

A good pull request explains intent, before/after behavior, new input sources, permission changes, risks, and testing methods. Keep diffs small so reviewers can pinpoint exact changes. When a shared template or workflow changes, identify affected consumers and compatibility testing plans.

## 12. Consolidated example of a reviewable configuration

The example below is pseudocode intended to show naming, permission separation, and stable commands. Actual syntax must be adapted to the CI/CD platform.

```yaml
jobs:
  validate:
    name: Validate source and workflow
    permissions:
      source: read
    runner: ephemeral-untrusted
    secrets: none
    steps:
      - name: Check workflow policy
        run: ./ci/check-workflow-policy.sh
      - name: Run tests
        run: ./ci/run-tests.sh

  build:
    name: Build reviewed commit
    needs: [validate]
    if: protected_source_event
    permissions:
      source: read
      artifact_registry: write_scoped
    runner: ephemeral-build
    steps:
      - name: Resolve locked dependencies
        run: ./ci/resolve-dependencies.sh
      - name: Build package
        run: ./ci/build-package.sh
      - name: Generate provenance
        run: ./ci/generate-provenance.sh

  deploy:
    name: Deploy verified artifact
    needs: [build]
    if: approved_release
    environment: production
    permissions:
      artifact_registry: read_scoped
      production_deploy: environment_scoped
    approval: required
    steps:
      - name: Verify artifact
        run: ./ci/verify-artifact.sh
      - name: Deploy exact digest
        run: ./ci/deploy-approved-digest.sh
```

Commands are stored as reviewable scripts, while the workflow states ordering, conditions, and permissions. In real systems, `protected_source_event` and `approved_release` must be conditions defined using platform trust attributes and policies, not free-form strings passed by callers. Scripts must receive validated parameters and never elevate their own privileges.

## 13. Configuration red flags requiring close inspection

During review, the following patterns are signals to investigate:

| Signal | Why inspect closely | Remediation direction |
|---|---|---|
| `eval` or `source` on variables | Data can become executable code | Replace with data arguments or fixed scripts |
| `curl`/`wget` followed by immediate execution | Content can change by source or time | Pin version, verify checksum/signature, review source |
| Commands concatenated from inputs | Risk of injection or unintended target selection | Validate via allowlist, pass separate arguments |
| `latest` tag on images/actions | Component can change without a visible diff | Pin digest or immutable revision |
| Very long conditional expressions | Difficult to verify which cases are allowed to run | Extract into clearly named policy checks |
| Matrix sourced directly from artifacts | Data can expand job scope | Validate schema, cap combination count and source |
| Shared workflows with hidden permissions | Difficult for callers to evaluate effective permissions | Document inputs/permissions and pin revisions |
| Ignore errors or always continue | Gates can become ineffective | Enforce fail-closed behavior for required checks |

A single signal alone does not prove a vulnerability. For example, `curl` might fetch non-executable data; a long expression might still be correct. Reviewers need to verify the data source, usage context, job permissions, and verification evidence before concluding.

## 14. Auditing and maintaining reviewability

Once pipelines are operational, configurations require periodic review because shared workflows, actions, plugins, images, and policies can evolve. Track:

- Who changed workflows, scripts, and policies; who reviewed and approved.
- Revisions of workflows, actions, plugins, images, and tools executed.
- Triggers, conditions, jobs, runners, and effective permissions in each run.
- Inputs and parameters influencing environment or artifact selection.
- Which security gates ran, their outcomes, and which exceptions were approved.
- Artifact digests, provenance, and target environments deployed to.

Logs should capture enough detail for traceability without storing secrets or unnecessary sensitive content. When configurations change, determine whether the change increases permissions, broadens data sources, or alters command behavior. If a shared workflow is updated, re-evaluate calling repositories against the new revision.

Useful metrics for tracking configuration quality include percentage of workflows with pinned dependencies, percentage of permission changes with appropriate reviewers, number of jobs holding broader permissions than their tasks require, number of steps downloading and executing external code, percentage of security gates with recorded results, and time to remediate risky configuration findings. These metrics must be paired with actual inspections; the absence of alerts should never be treated as absolute proof.

## 15. Pre-merge configuration review checklist

Before merging pipeline changes, confirm:

- [ ] Triggers and conditions for every job are explicitly described, explainable, and testable.
- [ ] Jobs follow least privilege; secrets are granted only to required jobs and environments.
- [ ] Execution commands are stable, stored in reviewed sources, and not generated from arbitrary input strings.
- [ ] Data is passed as arguments or schema-validated files; `eval` and `source` are not used to interpret data as code.
- [ ] Environment values, packages, paths, URLs, and artifact names are validated against policy.
- [ ] Matrices and job lists have size limits, clear origins, and receive no privileges from untrusted data.
- [ ] Actions, plugins, images, and shared workflows are pinned to verifiable revisions or digests.
- [ ] Externally downloaded scripts are verified before use and never execute content from unknown sources.
- [ ] Configurations are parsed, linted, and policy-checked; privileged changes receive appropriate reviews.
- [ ] Gate results, artifact digests, provenance, and deployment events are traceable.
- [ ] Error states or missing results from mandatory checks are handled according to explicit policy.

## 16. Guiding principles

Write pipeline configurations so reviewers can trace triggers, conditions, permissions, data, and execution commands without guessing hidden behavior. Use version-controlled workflows and scripts for reuse; restrict parameters to typed, permitted values; pass data strictly as data; validate inputs before use; and retain evidence of versions and execution outcomes.

Whenever a step can construct commands or execution flow from inputs, treat it as a trust boundary. Inspect input sources, constrain choices, avoid interpreting strings as code, and verify that job permissions match potential impact. The clearer the configuration, the easier it is to catch dangerous changes before a pipeline touches release artifacts or production environments.
