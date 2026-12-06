# Reviewing .gitlab-ci.yml Changes as Executable Code

This lesson belongs to the **Pipeline Security** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides learners through designing GitLab CI/CD pipelines with .gitlab-ci.yml, covering jobs, stages, rules, and runners through building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely.

The **.gitlab-ci.yml** file determines which commands are executed, which Runner receives a job, which variables are injected into the environment, which artifacts are stored, and which jobs can deploy. Consequently, a change in CI/CD configuration can grant extra permissions to source code, expose secrets, or bypass release controls. This file must be reviewed as executable application code, by reviewers who understand pipelines, Runner permissions, and the flow of secrets.

It is not only YAML lines that can alter pipeline behavior. A configuration can include other files, invoke scripts in the repository, or use Dockerfiles, Makefiles, package scripts, or externally provided images. A seemingly minor change in includes, rules, or runner tags can also alter the entire scope of work executed.

After this lesson, you can:

- Identify points in CI/CD that can execute code or access sensitive resources.
- Protect .gitlab-ci.yml and related pipeline files using CODEOWNERS, protected branches, and merge request approvals.
- Review includes, components, images, scripts, and runners before approving changes.
- Assess the impact of workflow, rules, needs, when, and allow_failure on security steps.
- Inspect the passing of secrets, artifacts, caches, and deployment permissions.
- Use CI Lint to validate configuration syntax and understand the limits of that check.
- Build a review checklist to prevent pipeline changes from weakening project protections.

## 1. Why Is .gitlab-ci.yml Executable Code?

When a pipeline runs, GitLab parses the configuration and assigns jobs to Runners. The Runner executes scripts inside the job container, shell, or corresponding executor environment. Commands can read source code, CI/CD variables, mounted files, caches, and artifacts; some jobs also have permissions to push images, deploy, or call APIs.

A merge request that modifies the pipeline can:

- Add commands that send CI/CD variables or configuration files to an external server.
- Replace the base image with an untrusted image that can execute code when the job starts.
- Switch a job to a Runner with a Docker socket or privileged mode.
- Change rules to skip tests, scans, or approval gates.
- Cause artifacts containing sensitive data or unverified binaries to be passed to release jobs.
- Add an include from an external repository or URL whose contents change outside the project's review process.
- Change the deployment environment, target branch/tag, or credentials used.

Therefore, reviewing pipeline configuration requires inspecting **executed commands**, **Runner identity and permissions**, **input/output data**, and **job creation conditions**.

~~~mermaid
flowchart TD
    A[Change to .gitlab-ci.yml or related file] --> B[GitLab merges configuration]
    B --> C[workflow and rules select pipeline/jobs]
    C --> D[Runner picks up job and prepares image/services]
    D --> E[script and repository code are executed]
    E --> F[Reads variables, secrets, cache, and artifacts]
    E --> G[Pushes package/image or deploys]
    F --> H[Risk of data exposure or privilege escalation]
    G --> I[Impact on registries and environments]
~~~

A pipeline can start running as soon as a new commit or merge request is created, before the merge request is approved. Therefore, requiring Code Owner approval before merging does not by itself prevent unreviewed code from running on a Runner. You must combine secret protection, isolated Runners, and rules for handling pipelines from forks or untrusted sources.

## 2. Which Files Must Be Included in Review Scope?

Reviewing .gitlab-ci.yml alone can miss code invoked indirectly. Whenever configuration changes, trace every file and component the pipeline uses.

| Component | Impact to inspect |
|---|---|
| .gitlab-ci.yml | Declares workflow, stages, jobs, rules, variables, includes, and deploy permissions. |
| Included YAML files | Can add jobs, alter defaults, alter workflow, or change security settings. |
| Scripts in ci/, scripts/, or other directories | Contain the actual commands executed by the Runner. |
| Dockerfile and image entrypoint | Can execute code during build or when the job container starts. |
| Makefile, package scripts, build.gradle, pom.xml | Can execute commands during build/test steps. |
| Deploy configuration files | Define clusters, namespaces, cloud accounts, environments, and deployment permissions. |
| CODEOWNERS and branch protection settings | Define who must review and who can modify the pipeline. |
| Runner configuration and tags | Define executor, isolation level, host access, and resources. |
| External components or templates | Can change pipeline behavior when the upstream version changes. |

For example, a change that only adds the following lines still requires review:

~~~yaml
include:
  - project: platform/ci-templates
    ref: main
    file: /templates/deploy.yml
~~~

The actual deploy logic resides in another repository. If the main branch changes, the current project's pipeline behavior can change even if the merge request did not touch this YAML file. For critical templates, reference an immutable version or reviewed commit.

## 3. Protecting Pipeline Files with CODEOWNERS

CODEOWNERS specifies groups or individuals responsible for reviewing particular paths. Example in a root CODEOWNERS file:

~~~text
[Pipeline configuration]
/.gitlab-ci.yml @platform-security
/.gitlab/ @platform-security
/ci/ @platform-security
/scripts/deploy/ @release-engineering
~~~

In this example:

- Changes to the main pipeline file require review by members of platform-security.
- YAML files in .gitlab/ and scripts in ci/ also require security review.
- Deployment scripts are the responsibility of release-engineering.

For Code Owners to become an approval requirement, you must enable Code Owner approval in the project's protected branch/merge request settings. Merely adding CODEOWNERS does not guarantee a merge request is blocked if Code Owners have not approved it.

### Protecting the CODEOWNERS File Itself

If an editor is allowed to delete or alter CODEOWNERS rules in the same merge request, they can remove the security team from the review flow. Therefore, the CODEOWNERS file itself must also be protected with appropriate ownership rules, and changes to review permissions should be inspected by administrators or responsible groups.

Items to verify:

1. CODEOWNERS is placed in a location recognized by GitLab within the repository.
2. Patterns cover .gitlab-ci.yml, include directories, and scripts that the pipeline may invoke.
3. Owner groups exist and members are able to receive reviews.
4. Protected branches require Code Owner approval.
5. Rules do not allow unauthorized users to bypass approval.
6. Changes to CODEOWNERS also go through security review.

## 4. Branch Protection and Merge Request Workflow

Pipelines must be protected through a controlled change workflow:

- Protect the default branch and release branches.
- Restrict direct pushes and force pushes; require changes via merge requests.
- Enable merge request approvals according to team policy.
- Require Code Owner approval for sensitive configuration files and scripts.
- Allow merges only when required pipelines succeed.
- Define who is permitted to modify approval rules and branch protections.
- Require re-approval when new commits alter previously approved changes.

Reviews must occur before merging into a protected branch. However, a merge request pipeline can still run prior to merge. For code from forks or untrusted contributors, configure Runners and secrets under an untrusted model; do not grant production credentials merely because a merge request has reviewers.

### Distinguishing Code Approval from Deployment Approval

Code Owner approval for .gitlab-ci.yml changes confirms the configuration has been reviewed. Protected environments and deployment approvals control who can deploy to sensitive environments. These are two distinct layers:

| Control layer | Question answered |
|---|---|
| CODEOWNERS and MR approval | Who must review pipeline changes before merging? |
| Protected branch/tag | Who is allowed to update refs used for releases? |
| Protected environment | Who is allowed to deploy to a specific environment? |
| Deployment approval | Who must approve an individual deployment? |
| Runner protection | Jobs from which refs are allowed to use a protected Runner? |

Do not substitute one layer for another. For example, merge request approval does not automatically grant production deploy permission, and a protected environment does not stop malicious code from running in a test job that lacks deploy permission.

## 5. Reviewing Includes, Components, and External Templates

Includes allow splitting pipelines across multiple files or reusing templates. They also expand the review scope because the effective configuration is built from multiple sources.

### Checking Include Sources

For each include, determine:

- Whether the file comes from the local repository, another project, a remote URL, or a component.
- Who owns the source repository or URL.
- Who has permission to modify the included content.
- Whether the selected version/ref is mutable.
- Whether equivalent review and verification processes exist at the source.
- Whether changes at the source can add jobs, alter rules, swap images, or access secrets.

Example of including from another project:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 4f3c2a1b9d8e7f6a5b4c3d2e1f0a987654321abc
    file: /templates/security-scan.yml
~~~

Referencing a commit SHA pins the template content for the run. If using a tag, ensure the tag cannot be moved by unauthorized users. Avoid using a continuously changing branch for sensitive templates when the project requires reproducibility and clear reviewability.

### Inspecting How Configurations Are Merged

GitLab merges included files with the main configuration to produce the final pipeline configuration. A job may be defined across multiple sources; values are merged according to GitLab configuration rules, and some list-type fields may be replaced rather than appended as a reviewer might expect.

When reviewing:

1. Open the merged YAML view or use CI Lint to inspect the configuration after includes.
2. Check duplicate job names, defaults, variables, stages, and workflow.
3. Check whether local config overrides or strips security attributes from templates.
4. Check whether new templates add permissions, services, or scripts.
5. Record the reviewed include version.

CI Lint helps validate syntax and merged configuration, but it does not prove an include source is trustworthy or that scripts are safe.

## 6. Reviewing Workflow, Rules, and Security Jobs

A change in execution conditions can disable security controls without deleting the job. A review must not merely look for a job named security; it must verify whether the job is actually created in the right pipelines and whether it blocks release when issues are found.

### Checking workflow:rules

workflow:rules determines whether a pipeline is created at all. A new rule can accidentally exclude merge request pipelines, schedules, or pipelines from sources that require checks.

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
~~~

This example allows only MR pipelines and default branch pipelines. If the project needs tag, schedule, or trigger pipelines, those sources must be added intentionally. Do not copy rules without understanding the project's actual pipeline sources.

### Checking Individual Job Rules

~~~yaml
dependency_scan:
  stage: test
  script:
    - ./ci/dependency-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

When reviewing a scan job, check:

- Is the job created for every pipeline source that needs protection?
- Does any rule cause the job to be skipped on the default branch or release tags?
- Does any change turn the job into manual or optional unintentionally?
- Can the job be skipped due to dependencies in needs or earlier stages?
- Does the job actually fail the pipeline when critical issues are detected?

### Paying Attention to when and allow_failure

These fields can alter the meaning of a control:

| Configuration | Impact to review |
|---|---|
| when: manual | Job requires manual action; verify whether it must run before merge/deploy. |
| allow_failure: true | A failed job may not fail the pipeline; unsuitable for mandatory gates without a clear justification. |
| when: always | Job can run even if prior jobs failed; verify whether it could cause unintended side effects or deploys. |
| rules:when | Can set manual/always/on_success behavior per condition. |
| needs:optional | A dependent job may not exist while the pipeline still continues; check whether a gate can be bypassed. |

If a scan job changes from mandatory to optional, determine who approved the change and what compensating controls exist. Do not treat a job's presence in YAML as proof that it actually protects the pipeline.

## 7. Reviewing Images, Scripts, and Services

A job can execute code as soon as an image is pulled and started, before the main script begins. Therefore, review images, services, and invoked commands.

~~~yaml
test_application:
  image: node:22.11.0
  services:
    - name: postgres:16.6
      alias: database
  script:
    - npm ci
    - npm test
~~~

Review questions:

- Does the image come from a trusted source and is its version pinned?
- Are mutable tags like latest used for sensitive jobs?
- Does the image run an uncontrolled entrypoint or embedded code?
- Are services necessary and do they expose ports or access permissions?
- Were invoked scripts modified in the same merge request?
- Can the package manager run lifecycle scripts when installing dependencies?
- Are scripts downloaded directly from the internet and executed?

Prefer images from controlled registries with specific versions or digests when reproducibility is required. If using remotely downloaded scripts, verify their source and integrity before execution; do not download and pipe directly into a shell without verification.

## 8. Reviewing Runners and Isolation Levels

Runners are where pipeline code actually executes. Changing tags or executors can shift a job onto a machine with higher privileges or shared resources with other workloads.

~~~yaml
build_image:
  stage: package
  tags:
    - docker-privileged
  script:
    - docker build -t "$IMAGE_TAG" .
~~~

Tags in YAML only select a Runner with matching tags; they do not by themselves prove the Runner is secure. Inspect Runner settings in GitLab and infrastructure:

- Is the Runner protected and accepting jobs only from protected refs?
- Is the Runner locked to the intended projects/groups?
- Is the executor Docker, Kubernetes, shell, or another type?
- Is privileged mode enabled or the Docker socket mounted?
- Can the job access the host filesystem, internal network, or Runner credentials?
- Are workspaces and caches cleaned or isolated between jobs?
- Is a separate Runner used for code from forks or untrusted contributors?

### Risks of Privileged Mode and Docker Socket

Privileged containers have much broader permissions than normal containers. Docker socket binding can allow a job to control the host daemon, create containers with volume mounts, or access resources a normal job cannot reach.

Do not move jobs running code from untrusted merge requests onto privileged Runners just to build images faster. Consider rootless builders, ephemeral Runners, or dedicated Runners with least privilege that accept only protected refs.

### Inspecting Tag Changes

If a merge request changes:

~~~yaml
tags:
  - shared-linux
~~~

to:

~~~yaml
tags:
  - production-deployer
~~~

determine what access permissions the new Runner has, who administers it, and whether the job actually needs to switch environments. Changing tags can cause a job to run on infrastructure with different credentials.

## 9. Reviewing Secrets and Pipeline Variables

A pipeline may receive secrets from project/group CI/CD variables, external secret providers, file-type variables, or credentials provided by the Runner. A script modification can read and exfiltrate secrets.

### Mandatory Checks

- Never hardcode tokens, passwords, private keys, or kubeconfigs in YAML or scripts.
- Provide secrets only to jobs that need to use them.
- Use protected variables for protected refs and masked/hidden settings where appropriate.
- Do not assume masked variables prevent all leaks; scripts can still encode, split, or transmit values over the network.
- Do not print the entire environment, or enable CI_DEBUG_TRACE or shell tracing in jobs that have secrets.
- Do not store secrets in artifacts, caches, dotenv reports, or build images.
- Rotate secrets if a merge request or log has exposed their values.

Masking helps GitLab redact matching values in logs according to masking rules. It does not stop malicious code from using the secret or sending data over another channel. Protected controls restrict which refs are eligible to receive variables; they also do not replace isolating pipelines from forks.

### Preventing External Parameters from Overriding Controls

Pipeline variables passed via the API or UI can have high precedence. If callers are permitted to set variables that control rules, deploys, or security checks, they can alter pipeline behavior.

For structured input parameters, consider pipeline inputs with types, options, and validation. Restrict who can pass pipeline variables and do not allow overriding predefined variables or variable names used as security boundaries.

## 10. Reviewing Artifacts and Caches

Artifacts and caches can transfer data from one job to another. A minor change in paths, expiry, needs, or cache keys can cause untrusted data to be used in a release step.

### Artifacts

~~~yaml
build_package:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

Checks:

- Do artifacts contain configuration files, credentials, sensitive logs, or user data?
- Does the deploy job fetch artifacts from the right job and right pipeline?
- Does any job download artifacts from an untrusted pipeline/ref and release them?
- Is the retention period appropriate for the purpose and data policy?
- Are artifacts inspected, scanned, or signed before deployment?

### Cache

Caches are designed to speed up builds, not to serve as trusted release data sources. An untrusted job can alter a shared cache if pipelines share keys and storage.

- Separate caches by project, branch, or trust level as needed.
- Never store secrets, private keys, or credential files in caches.
- Never use caches as the sole source for deployed binaries.
- Review changes to cache keys, paths, and push/pull policies.
- Builds must still work correctly when the cache is empty or cleared.

If an MR job can write to a cache that a trusted release job reads back, evaluate the risk of cache poisoning. Release outputs should be built or verified in a trusted pipeline/ref.

## 11. Checking Changes That Can Affect Deployment

A pipeline change can expand deploy permissions without directly editing the deploy command. Review these fields:

| Field or component | Impact |
|---|---|
| environment:name | Identifies the recorded environment and can affect environment-scoped variables. |
| environment:url | Changes the target link for reviewers or where users access the deployment. |
| environment:action | Can create a deployment or stop an environment. |
| resource_group | Coordinates jobs that may modify the same resource concurrently. |
| rules | Determines which refs and pipeline sources are allowed to deploy. |
| trigger | Can start a pipeline in another project. |
| id_tokens | Can issue OIDC tokens to authenticate with external services. |
| secrets | Identifies credentials requested by the job from a secret provider. |
| tags | Selects the Runner and execution privilege level. |

For OIDC/id_tokens, inspect the audience, subject/claims, and trust policy on the cloud provider. Do not look only at the token variable name; verify that the cloud role allows only the intended project, ref, environment, and job.

## 12. CI Lint and the Limits of Syntax Checking

CI Lint can detect invalid YAML, GitLab CI/CD configuration errors, and let you inspect the merged configuration after includes. You can use the CI Lint UI in GitLab or the API to validate content.

Example calling the CI Lint API with an appropriately scoped token:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "content=<.gitlab-ci.yml" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/ci/lint"
~~~

CI Lint is useful to:

- Verify that YAML can be parsed.
- Catch syntax and job configuration errors.
- Inspect the merged configuration where supported by the API/version.
- Validate configurations before merging.

CI Lint **does not** prove:

- That scripts contain no malicious code or secret-leaking commands.
- That images and includes come from trusted sources.
- That Runners have appropriate isolation.
- That scan jobs are not skipped in actual pipelines.
- That deployments run only on protected refs.
- That artifacts and caches contain no malicious data.

Therefore, CI Lint is a configuration validation step, not a substitute for security review by knowledgeable reviewers.

## 13. Review Checklist for a Merge Request Changing the Pipeline

Use the checklist below when a merge request changes .gitlab-ci.yml or indirectly invoked pipeline components.

| Area | Review question |
|---|---|
| Scope | Have all related includes, scripts, Dockerfiles, build files, and deploy configs been reviewed? |
| Ownership | Does CODEOWNERS require the right review groups? Is the CODEOWNERS file itself protected? |
| Branch | Do changes go through protected branches and approval rules? |
| Workflow | Are any pipeline sources excluded unintentionally? |
| Security jobs | Do mandatory scans/tests still run and block the pipeline when required? |
| Includes | Are include sources and versions trusted, pinned, and reviewed? |
| Images | Are images/services from trusted sources with pinned versions? |
| Scripts | Do new commands download and run external code, print secrets, or alter permissions? |
| Runner | Do tags/executors move the job to a privileged or higher-permission Runner? |
| Secrets | Which jobs receive secrets? Are protected/masked flags appropriate? Is there leak risk via logs/artifacts/cache? |
| Artifacts | Do outputs come from the right job/ref and are they verified before deploy? |
| Cache | Do cache keys/paths/policies introduce overwrite or poisoning risks? |
| Deploy | Are refs, environments, triggers, OIDC claims, and approvals properly scoped? |
| Validation | Did CI Lint pass? Was merged YAML inspected? Were critical pipeline branches tested? |

### Review Decision Examples

A merge request adds the following job:

~~~yaml
security_scan:
  stage: test
  script:
    - ./ci/security-scan.sh
  allow_failure: true
~~~

The job name suggests a security step, yet allow_failure lets the pipeline continue when the scan fails. The reviewer must ask whether the scan is a mandatory gate or informational only. If it is a release gate, keep failure-blocking behavior or document an exception approval mechanism managed elsewhere.

Another merge request adds:

~~~yaml
before_script:
  - ./ci/prepare.sh
~~~

This is suspicious if prepare.sh reads all environment variables and sends them to an untrusted server. You must read the script contents, determine what data is accessed and transmitted, remove unnecessary behavior, and inspect logs/previously run pipelines to assess potential secret exposure.

## 14. Process for Reviewing and Handling Risky Changes

When receiving a merge request that modifies the pipeline:

1. Identify the purpose of the change and the affected jobs/environments.
2. Open the diff for .gitlab-ci.yml, all included files, and related scripts.
3. Inspect the merged YAML configuration to understand effective jobs after includes.
4. Check CODEOWNERS, protected branches, and approval rules.
5. Trace workflow/rules changes to verify pipeline sources and security gates remain active.
6. Check images, services, Runner tags, privileged mode, Docker socket, and network access.
7. Trace the paths of variables, secrets, artifacts, and caches.
8. Check deployments, triggers, OIDC claims, and protected environments.
9. Run CI Lint and security configuration checks.
10. Request fixes or justification for any change that reduces controls before approving.
11. After merging, monitor the first pipeline and verify security/deploy jobs run properly.

If you discover that a secret has been sent to logs, artifacts, or an untrusted endpoint, treat it as a credential exposure incident: revoke or rotate the secret, restrict access to logs/artifacts per procedure, and inspect related pipelines. Removing the command from the repository does not make an exposed secret safe again.

## 15. Self-Check

**Scenario 1:** A merge request only modifies an included file in another project. Why is a security review still required in the project using the template?

Answer: An included file can add jobs or change workflow/rules, images, variables, or deploy permissions. Its contents become part of the project's effective configuration; you must review the source, version, and merged configuration.

**Scenario 2:** CODEOWNERS assigns the security team to .gitlab-ci.yml, yet a merge request is still merged without that team's approval. What should you check?

Answer: Verify that the protected branch has Code Owner approval required enabled, that the CODEOWNERS pattern matches the file, and that approval rules do not permit bypassing the requirement.

**Scenario 3:** A security scan job is changed to allow_failure: true. What must be determined before accepting?

Answer: Determine whether the scan is a mandatory gate or informational reporting only. If scan results must block merges or releases, allow_failure can defeat the gate; an approved exception is required if truly needed.

**Scenario 4:** A merge request from a fork needs to build an image, so it is moved to a Runner with privileged mode. What is the risk?

Answer: Untrusted code can exploit privileged permissions or the Docker socket to affect the host and other workloads. Use isolated/ephemeral Runners or less-privileged builders, and do not grant production credentials.

**Scenario 5:** CI Lint reports the configuration is valid. Can you conclude that scripts are safe and cannot leak secrets?

Answer: No. CI Lint checks syntax and certain configuration rules; it does not fully analyze script behavior, image trustworthiness, Runner permissions, or secret paths. Security review is still required.

**Scenario 6:** An MR job can write to a cache that a trusted release job reuses. What is the risk and how do you mitigate it?

Answer: An untrusted job can poison the cache to alter input data for the release job. Separate caches by trust level, do not store secrets, and build/verify release outputs in a trusted pipeline/ref.

Reviewing .gitlab-ci.yml as executable code helps detect changes that could leak secrets, expand Runner permissions, or bypass security gates before they impact systems. Combining CODEOWNERS, protected branches, merged configuration reviews, CI Lint, Runner isolation, and data path controls establishes an auditable and clearly accountable pipeline change process.

## References

- [GitLab: Code Owners](https://docs.gitlab.com/user/project/codeowners/)
- [GitLab: Protected branches](https://docs.gitlab.com/user/project/repository/branches/protected/)
- [GitLab: Merge request approvals](https://docs.gitlab.com/user/project/merge_requests/approvals/)
- [GitLab: CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/)
- [GitLab: CI Lint API](https://docs.gitlab.com/api/lint/)
- [GitLab: Secure your CI/CD](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab: Runner security](https://docs.gitlab.com/runner/security/)
