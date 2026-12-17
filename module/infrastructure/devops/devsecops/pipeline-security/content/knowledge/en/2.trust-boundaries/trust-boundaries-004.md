# Trusted Source Code vs. Unvetted Source Code

In a CI/CD pipeline, source code determines which commands execute, which dependencies are downloaded, which artifacts are produced, and sometimes which secrets or permissions are used. Distinguishing vetted source code from unvetted source code is therefore a core trust boundary. If a pipeline runs untrusted code in the same context as credentials or release privileges, a code submitter can turn the build system into an access path to repositories, registries, or production environments.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, trust in source code must be determined by origin, revision, review workflow, trigger event, and the permissions granted to the job. A private repository, a branch named main, or a pull request opened within the organization does not automatically make all contents inside safe. Trust is elevated only when evidence and controls match the action about to be performed.

## 1. What Does Trusted Source Code Mean?

Trusted source code is code that has met the required control conditions to be used in a specific context. Typical conditions include:

- The repository and the author or system identity that created the change are identified.
- An immutable revision, such as a commit SHA, is identified rather than relying only on mutable branch or tag names.
- The change has passed a review and approval process commensurate with its sensitivity.
- Workflows, build scripts, and executable configurations have been inspected.
- Required checks have run and results are bound to the exact commit.
- Permissions for using the code in the next step are constrained by policy.

Unvetted source code is code lacking sufficient evidence to receive corresponding privileges. Examples include pull requests from forks, new unreviewed commits, scripts fetched from URLs, user-supplied inputs, artifacts of unknown origin, or unapproved dependencies.

Do not treat these two groups as permanent static labels attached to a repository. The same commit may be permitted to run in an isolated test job while not yet qualifying to run in a publish job with registry write access. A reviewed change can also lose trustworthiness if dependencies or actions fetched later are uncontrolled.

**Trust is always tied to intended use and granted permissions.** The right question is not merely "is this code trustworthy?", but also "what evidence permits this code to run in which environment, with what permissions, and for how long?".

## 2. Code Sources with Varying Trust Levels

| Input source | Risks to consider | Baseline handling |
|---|---|---|
| Commit on protected release branch | Rule bypass, compromised account, unreviewed workflow changes | Verify branch policy, reviews, commit SHA, and check status |
| Pull request from internal branch | Contributor may introduce malicious scripts or dependencies; internal access does not imply reviewed | Run checks with minimal read permissions, isolated runners, and no release secrets |
| Pull request from external fork | Submitter controls code and can alter workflows, build scripts, or tests | Treat as untrusted; withhold secrets and write tokens; restrict network and runner permissions |
| Third-party workflow or action | Execution code may change, be compromised, or behave unexpectedly | Pin revision, audit code, restrict allowlist, and update under control |
| Scripts or packages fetched at build time | URL, registry, or version may be hijacked or substituted | Use approved sources, lock versions, verify checksums/signatures |
| Artifact built in another pipeline | May be substituted or lack binding to an identifiable commit and builder | Verify digest, signature, provenance, and creating workflow identity |
| User-supplied data | May contain control sequences, paths, expressions, or injection payloads | Treat as data; validate format and never turn directly into commands or executable code |

A change coming from a colleague or internal contributor still requires review. Valid accounts can be compromised, branches can hold experimental code, and workflows can be unintentionally modified. Conversely, code from an external contributor can become accepted input after passing review and checks; however, accepting code does not mean all subsequent jobs automatically receive release privileges.

## 3. Classifying Trust Across Stages

A simple model can divide the pipeline into the following levels:

1. **Unvetted:** data or code newly received from a pull request, fork, upload, URL, or external source. Has no access to secrets or internal systems.
2. **Permitted for testing:** code has an identified revision and runs on an isolated runner with minimal read permissions. The job can execute tests and builds but has no release credentials.
3. **Passed review and security gates:** the change satisfies review, testing, and policy requirements. Results are bound to a specific commit.
4. **Permitted to create a release:** the release workflow is protected, inputs and builder are approved, and artifact write permissions are granted to the exact job.
5. **Permitted to deploy:** the artifact has verified digest, signature, provenance, and policy compliance; the deploy identity is authorized to act on the target environment.

~~~mermaid
flowchart TD
    A["New code / pull request / external data"] --> B["Unvetted"]
    B --> C["Isolated testing<br/>Minimal read permissions"]
    C --> D{"Review and security gates passed?"}
    D -->|No| E["Reject or request changes"]
    D -->|Yes| F["Accepted commit"]
    F --> G["Build in protected workflow"]
    G --> H["Artifact + digest + provenance"]
    H --> I{"Provenance and policy verified?"}
    I -->|No| J["Block release"]
    I -->|Yes| K["Deploy with dedicated identity"]
~~~

These levels are not an absolute certification. They describe the privileges a code source is allowed to exercise at each step. For example, "permitted for testing" does not mean "permitted to access production," and "reviewed" does not replace post-build artifact verification.

## 4. Pull Requests as a Critical Trust Boundary

A pull request proposes changes to a repository. Its contents can include application code, tests, build scripts, Dockerfiles, config files, CI workflows, and dependency manifests. Any part that can be executed or alter pipeline privileges must be examined.

With a pull request from a fork, the submitter controls the entire contents of their branch. If a workflow checks out that code and runs commands such as package installation, make, test scripts, or Docker builds, those steps can execute submitter-controlled code. Malicious code does not need to exploit a runner vulnerability if the job has already been granted secrets, write tokens, or reachable internal network paths.

Accordingly, a pull request check workflow should:

- Grant only necessary permissions, typically contents: read or equivalent read access.
- Pass no release secrets, signing keys, cloud credentials, or write tokens into the job.
- Use ephemeral runners or isolated runners containing no data from prior jobs.
- Restrict OS privileges, network access, and access to internal services.
- Never share a job that tests unvetted code with publish or deploy jobs.
- Bind check results to the tested commit SHA to avoid confusing results across revisions.

Do not rely on submitter name, branch name, or the fact that a pull request was opened within the organization to grant privileges. Permissions must be based on repository policy and event type.

### 4.1. Caution with pull_request_target

In GitHub Actions, pull_request_target runs the workflow in the context of the target repository's default branch. This event can be used for pull request management tasks needing target repository permissions, such as labeling or commenting. However, the workflow can have target repository permissions and secrets.

Risk arises when this privileged workflow checks out or executes code from the pull request head. If unvetted code runs inside a job holding target repository tokens or secrets, the pull request submitter can attempt to extract those secrets or exercise the job's permissions.

Safety rules:

- Do not check out and run scripts, tests, actions, or binaries from the pull request inside a high-privilege pull_request_target workflow.
- If only pull request metadata management is needed, operate on validated event data without executing contributor code.
- If pull request contents need testing, use a pull_request workflow with least privilege and an isolated runner.
- Inspect indirectly invoked actions and scripts called by the workflow; a step that appears to only read data can still execute code.

The event name does not by itself determine safety. What matters is which workflow revision runs, which code is checked out, which permissions are granted, and whether untrusted code can execute in that job.

## 5. Protecting Workflows and Build Control Files

Workflows, build scripts, Dockerfiles, Makefiles, pipeline templates, runner configurations, and deployment manifests can alter pipeline behavior or privileges. They must therefore be protected like privileged infrastructure code.

Controls to apply:

**Branch protection and review.** Require review before merging into release branches. Changes to workflows, build scripts, secret configs, token permissions, and deployment manifests should have reviewers who understand security impact. Restrict who can bypass rules and record reasons when exceptions occur.

**CODEOWNERS or equivalent approval mechanisms.** Designate owners for workflow directories and sensitive configurations. This configuration enforces subject-matter review; it does not replace branch protection or bypass permission checks.

**Inspect privilege changes.** Review changes to permissions, triggers, environments, runner labels, actions, secret references, OIDC subjects, and networking. A small YAML change can grant a job extra privileges or cause it to run on a different event.

**Pin actions and reusable workflows.** Third-party actions should be pinned to reviewed full commit SHAs. Reusable workflows should reference a specific revision with explicit input permissions. Pinning identifies the exact code executed but does not eliminate the need for security updates.

**Protect external configuration sources.** If the pipeline downloads scripts or templates from another repository, verify the revision, owner identity, and modification permissions. Do not treat a main branch URL or movable tag as an immutable identifier.

## 6. Treating Event Data as Untrusted Data

Even when a workflow is protected, event data can still be controlled by the pull request submitter. Examples include pull request titles, branch names, file names, commit messages, issue bodies, and description fields. If these values are interpolated directly into shell commands or evaluated code, they can become injection vectors.

Unsafe example:

~~~yaml
steps:
  - name: Print pull request title
    run: echo "${{ github.event.pull_request.title }}"
~~~

The expression is substituted before the shell runs. If the title contains shell control characters, its contents can alter the executed command.

A safer approach is to place the value in an environment variable and handle it as data while validating format before use:

~~~yaml
steps:
  - name: Validate pull request title
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    run: |
      printf '%s\n' "$PR_TITLE"
      ./ci/validate-title.sh "$PR_TITLE"
~~~

The example above reduces the risk of direct expression injection into shell syntax. The script must still handle input safely: do not use eval, do not concatenate input into a new command string, do not treat strings as safe paths, and do not forward input into tools with their own interpretation rules without validation. For structured data, prefer appropriate parsers and schema validation.

Helpful measures:

- Validate length, type, characters, and allowed value sets.
- Pass arguments as separate parameters, avoiding building a command string from data.
- Use structured APIs or libraries instead of shell whenever possible.
- Do not use contributor-supplied branch names or file names as privileged paths without normalization and validation.
- Avoid printing full payloads or sensitive data to logs.

## 7. Separating Test Jobs from Release Jobs

A common design is to let pull request workflows only check code with read permissions, while release workflows run after changes are merged into a protected branch. Both flows may use the same testing tools, but they must not share credentials and permissions.

The illustrative example below uses GitHub Actions syntax. Replace the action placeholder with a reviewed full commit SHA and adjust scripts, runners, and environments to the actual repository.

~~~yaml
name: pull-request-checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-untrusted-change:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed revision
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without release credentials
        run: ./ci/test.sh
~~~

This check workflow still runs pull request code, so the runner must be treated as an untrusted code execution environment. Do not supply secrets to the job, do not attach the runner to an internal network with broad access, and do not store caches containing sensitive data shared with release jobs.

The release flow should be triggered per policy after merging into a protected branch. The release job must verify the commit, re-run required checks or verify results bound to that exact commit, and build the artifact and provenance using a trusted builder. Registry write permissions and deployment permissions are granted only to their respective jobs. If two workflows exchange artifacts, the release workflow must verify the artifact's digest and provenance instead of trusting file names or run names.

Do not rely on a simple condition like "pull request was merged" as sole evidence. Target branch, actual revision, check status, required reviews, and the workflow that built the artifact must all be verified.

## 8. Elevating Trust with Evidence

The review process is part of the evidence, but it is insufficient to prove that the deployed artifact is the result of the approved commit. Between source and deploy lie builders, dependencies, actions, scripts, build environments, and artifact stores.

To establish an evidence chain:

1. Identify the accepted repository and commit SHA.
2. Record the executed workflow and action revisions.
3. Identify the builder identity and key build inputs.
4. Compute an artifact digest and bind provenance to that digest.
5. Store test results, security gate outcomes, and approvals by commit or digest.
6. Before deployment, verify signatures, builder identity, source revision, workflow, and policy.

The **Commit SHA** identifies the content of a revision in the source control system. The **Artifact digest** identifies the content of the produced artifact. These two identifiers link source to binary but do not replace each other. Provenance provides information about the transformation from source to artifact; a signature or attestation allows verifying that the evidence was produced by an accepted identity.

If a commit has been reviewed but the artifact was built by a runner of unknown origin, the artifact is still ineligible for deployment. Similarly, an artifact with a valid signature still requires verifying whether the signer is authorized to sign for that repository, branch, workflow, and environment.

## 9. Scenarios That Easily Break Trust Boundaries

**Running tests with secrets so tests call real services.** A test script from a pull request can read secrets and exfiltrate them. Use mocks or test services with short-lived, narrowly scoped credentials; if calling real systems is mandatory, separate the approval flow and do not run unvetted code.

**Sharing self-hosted runners across all branches.** A malicious pull request can leave behind files, processes, or credentials for a later job to use. Segregate runners by trust level and prefer ephemeral runners.

**Checking out a branch by name instead of a specific commit.** A branch can change between review and build time. Record the actual commit SHA, check branch conditions, and bind results to that SHA.

**Fetching scripts from unpinned URLs.** Content at a URL can change without any change in the repository. Pin revision or digest, verify source, and record the version used.

**Trusting an artifact merely because another workflow uploaded it.** An artifact may be substituted or come from an unauthorized workflow. Verify digest, provenance, and creating workflow identity.

**Using a privileged workflow to process pull requests.** A workflow with target repository permissions can be abused if it executes code from the pull request. Keep metadata management tasks separate from checking out and running contributor code.

**Treating cross-job outputs or caches as trusted data.** Outputs, caches, and artifacts can be influenced by code in an earlier job. Define producer, consumer, write permissions, and verification rules; do not pass secrets via caches or ordinary artifacts.

## 10. Pre-Execution Source Code Evaluation Checklist

- [ ] Are the source, repository, and commit SHA of code to be executed identified?
- [ ] Are trigger events and contributor trust levels classified?
- [ ] Are pull requests from forks or external sources treated as unvetted code?
- [ ] Are workflows, build scripts, and privileged configurations protected by appropriate reviews?
- [ ] Do jobs running unvetted code have minimal permissions and receive no release secrets?
- [ ] Are runners isolated without residual data or credentials from other jobs?
- [ ] Are actions, reusable workflows, and externally fetched scripts pinned and source-verified?
- [ ] Is event data handled as data rather than interpolated directly into shell commands or executable expressions?
- [ ] Are test and security gate results bound to the exact commit?
- [ ] Are artifacts linked with digest, builder, and provenance before moving to release steps?
- [ ] Do publish and deploy jobs have distinct identities, permissions, and trigger conditions?
- [ ] Are logs available to trace source code, workflow, approvers, and deployment runs?

## Conclusion

The boundary between trusted source code and unvetted source code determines which code is allowed to run where and with what permissions. A pipeline must clearly identify input origin, revision, trigger event, and review state; isolate testing of untrusted code; protect privileged workflows; handle event data safely; and elevate release privileges only after appropriate verification evidence exists. When commit, builder, artifact digest, and provenance are linked, teams can explain and verify why a change was permitted to move from a pull request to production.
