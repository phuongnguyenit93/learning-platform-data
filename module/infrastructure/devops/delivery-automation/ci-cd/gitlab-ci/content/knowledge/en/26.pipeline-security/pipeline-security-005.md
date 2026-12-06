# Never Run Fork Code on Runners with Production Access

Merge requests from forks can contain source code, build scripts, tests, dependencies, or even `.gitlab-ci.yml` changes controlled by the submitter. When a pipeline runs, GitLab Runner executes those commands. If the runner has access to production, the host Docker socket, kubeconfig, cloud credentials, or shared secrets, untrusted code can steal credentials or affect live systems.

Therefore, pipelines for fork code must stay inside a **separate trust boundary**: use only isolated runners meant for untrusted testing, grant no production secrets, share no writable resources with release pipelines, and give fork jobs no access to deployment infrastructure. Code review and merge decisions must occur before code runs in a high-privilege pipeline.

## 1. Why Is Code from a Fork Untrusted?

A fork is a copy of a repository residing in another project. Contributors can modify contents outside the source project's control, including:

- Source code and test scripts invoked by the pipeline.
- `.gitlab-ci.yml`, locally included files, and scripts in `ci/`.
- Dependency manifests, lockfiles, package lifecycle scripts, and build plugins.
- Dockerfiles, entrypoints, and commands executed in containers.
- Git submodules, generators, or tools downloaded during the build.
- Configuration files used by the pipeline to determine environments, artifacts, or deployment steps.

A change that looks like a documentation fix can still alter the pipeline or indirectly invoked scripts. When a runner executes a merge request pipeline, every command in that pipeline must be assumed to be controllable by the MR author.

### Common Attack Paths

1. A script reads environment variables and sends tokens to an external server.
2. A job uses the Docker socket or a privileged container to break out of container boundaries and impact the host.
3. A Shell executor runs scripts directly on the runner machine, where files, credentials, or processes from previous jobs may remain.
4. A job reads a pre-mounted kubeconfig/cloud credential on the runner and deploys or modifies production resources.
5. A pipeline writes malicious data to a shared cache; a trusted pipeline restores the cache and executes that payload.
6. An artifact produced by a fork is trusted by a release pipeline and used as an official binary/image.
7. A `.gitlab-ci.yml` change adds a new job to harvest secrets or exfiltrate data.

Therefore, never judge trustworthiness based solely on branch names, MR descriptions, or a green pipeline status.

## 2. Where Do Fork Merge Request Pipelines Run?

Normally, when a user creates a merge request from a fork, the pipeline runs in the fork project. That pipeline uses the fork's CI/CD configuration and resources, and does not automatically have access to the target project's protected variables, protected runners, or private resources.

GitLab also allows members of the target project to run a fork merge request pipeline in the target project. This action must be treated as an intentional trust decision: the pipeline is evaluated in the context of the target project and may reach resources absent in the fork, depending on GitLab's configuration and protection conditions. The `.gitlab-ci.yml` code from the source branch may still be controlled by the MR submitter.

| Situation | Risk and handling |
|---|---|
| Fork MR runs pipeline in fork project | Still must use untrusted runners. Never assume code is safe just because the pipeline runs in the fork. |
| Target project member chooses to run fork MR pipeline in parent project | Do so only after reviewing pipeline configuration and code to be executed; still grant no production secrets or privileged runners to the MR job. |
| MR from a branch in the same project | Code can still modify scripts and `.gitlab-ci.yml`; use test runners without production permissions. |
| Pipeline on protected branch/tag after merge or release | Runs only after review and applies protected refs, protected runners, protected variables, and separate deploy permissions. |

The key distinction is between **where the pipeline is created** and **the trust level of the executed code**. Running a pipeline in the parent project does not turn fork code into trusted code.

## 3. Never Grant Production Permissions to Jobs from Forks

Production runners may have access to clusters, registries, databases, cloud accounts, or internal networks. Fork jobs must not run on these runners, even if the script appears to be running only tests.

Never attach to runners meant for untrusted code:

- Production kubeconfigs or service accounts with deploy permissions.
- Cloud access keys, deploy tokens, signing keys, or registry credentials with release write permissions.
- The host Docker socket, container runtime sockets, or sensitive directory mounts.
- Shell executors sharing machines with deployment processes.
- Direct network routes to control planes, production databases, or metadata services.
- Caches, workspaces, or volumes shared for read/write with release runners.

Provide dedicated runners for merge requests, using single-use executors and execution machines or machines reset cleanly after each job. Runners should run on restricted networks without routes to production and without storing long-lived credentials.

## 4. Designing Two Runner Pools by Trust Level

A practical model divides runners into two groups:

| Attribute | Untrusted code runner | Trusted release runner |
|---|---|---|
| Job source | Fork MRs and untrusted verification pipelines. | Protected branches/tags after review and release pipelines. |
| Scope | Build/test/lint with non-sensitive data only. | Release builds, artifact signing, and deployments per granted permissions. |
| Executor | Isolated, ephemeral VM/container; preferably no host privileges. | Dedicated runner, hardened with strict access control. |
| Credentials | No production secrets; minimal tokens for public tasks only if needed. | Protected variables or narrowly scoped workload identity. |
| Network | Access only to dependency mirrors, read registries, and required test services. | Open only required deploy/registry endpoints. |
| Docker | Non-privileged, no host Docker socket mount. | Enable only necessary permissions on protected, controlled runners. |
| Workspace/cache | Not shared with release pipelines; cleaned after job. | Partitioned by project and trust level. |
| System permissions | No production permissions. | RBAC/roles limited to assigned release operations. |

```mermaid
flowchart TD
    A["Fork merge request"] --> B["MR pipeline"]
    B --> C["Untrusted runner pool"]
    C --> D["Lint / unit tests / static checks"]
    D --> E["Check results, no production secrets"]
    E --> F["Review and merge"]
    F --> G["Protected branch/tag pipeline"]
    G --> H["Trusted release runner"]
    H --> I["Build / sign / publish artifact"]
    I --> J["Protected environment and deploy approval"]
    J --> K["Production"]
    C -. "No route or credentials" .-> K
```

This boundary must be enforced in runner configuration, project permissions, networking, and credentials. Merely specifying two different runner tags in YAML is not enough.

## 5. Runner Tags Are Not a Security Boundary

Jobs can request runners using `tags`:

```yaml
mr_checks:
  stage: test
  tags:
    - untrusted-linux
  script:
    - ./ci/test.sh
```

Tags help GitLab pick a runner with matching tags. Tags do not authenticate the trustworthiness of source code and do not stop another job from requesting that tag. If a production runner carries the tag `production`, anyone able to edit `.gitlab-ci.yml` can add this tag to a job.

To protect release runners:

1. Enable the **Protected** flag on the runner in GitLab settings.
2. Allow protected runners to run pipelines only from protected branches/tags under conditions supported by GitLab.
3. Do not allow protected runners to accept jobs from merge requests that do not satisfy GitLab's protected-ref conditions.
4. Restrict who can change runners, tags, project/group assignments, and runner configurations.
5. Do not register production runners as widely shared if they hold privileged credentials or networks.
6. Audit runner scope and usage permissions at the project/group level before enabling.

A protected runner is one layer of defense; you still need protected refs, protected variables, protected environments, and reviews. Under GitLab rules, using protected variables/runners in MR pipelines has strict conditions, including source and target branches both being protected within the same project, plus triggering user permissions. Fork MRs do not meet the same-project condition, so you must never rely on protected runners to run privileged fork code.

## 6. Pipeline Configuration: Testing MRs and Deploying from Protected Refs

The example below separates MR verification jobs from production deployment jobs. Runner tag `untrusted-linux` must point to a hardened runner without production credentials. Runner `protected-production` must be a protected runner assigned only to trusted projects/refs.

```yaml
stages:
  - test
  - package
  - deploy

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_COMMIT_TAG'
    - when: never

mr_checks:
  stage: test
  image: alpine:3.20
  tags:
    - untrusted-linux
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  variables:
    GIT_STRATEGY: fetch
  script:
    - ./ci/lint.sh
    - ./ci/unit-test.sh
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
    expire_in: 7 days

build_release:
  stage: package
  image: registry.example.com/ci/release-builder:1.0
  tags:
    - protected-release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - ./ci/build-release.sh
    - ./ci/verify-artifact.sh dist/
  artifacts:
    paths:
      - dist/
    expire_in: 14 days

deploy_production:
  stage: deploy
  image: registry.example.com/ci/deployer:1.0
  tags:
    - protected-production
  needs:
    - job: build_release
      artifacts: true
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - ./ci/deploy.sh dist/
```

This is a structural example; adjust tool images, scripts, and stages to your project. Security properties to maintain:

- `mr_checks` runs only on untrusted runners and receives no production variables.
- `build_release` runs only on protected branches/tags; the runner must be marked protected in GitLab.
- `deploy_production` appears only on protected tags and is a manual blocking job.
- `production` must be configured as a protected environment with authorized deploy groups.
- Never set production credentials at the project/group level in a way that MR pipelines can read them.

`rules` in YAML controls job creation, but it does not replace Protected settings on runners/environments. If users can edit pipeline configuration in the main project, they can edit `rules`; GitLab permission layers must still stop untrusted jobs from acquiring privileged runners or secrets.

## 7. Conditions for Protected Variables and Protected Environments

Protected CI/CD variables are supplied only to pipelines meeting protected ref conditions and GitLab policies. Do not mark a variable as protected and assume every MR pipeline is blocked in every scenario; verify your GitLab version, pipeline type, source/target project, and settings allowing MR pipelines to access protected resources.

Specifically:

- Fork MRs must never be granted production secrets.
- Do not enable options allowing MR pipelines to access protected variables/runners just to make fork tests convenient.
- Masking only redacts matching values in logs; malicious scripts can encode, split, or transmit secrets over the network. Masking does not prevent exfiltration.
- Protected environments restrict who can deploy, but do not by themselves make a runner with production credentials safe if that runner still accepts untrusted jobs.
- Never store secrets in artifacts, dotenv reports, caches, or workspace files.
- If a job only needs to read a registry, use read-only credentials scoped to the appropriate repository.

For cloud providers supporting OIDC, consider short-lived job identities/tokens with trust policies restricting project, ref, environment, and audience. Short-lived tokens reduce long-term secret storage risks, yet trust policies must still reject fork MRs and unprotected refs.

## 8. Preventing Fork Pipeline Config from Controlling Privileged Runners

GitLab CI reads pipeline configuration from the repository/ref being run. A fork MR can edit `.gitlab-ci.yml` to:

- Add jobs that run arbitrary commands.
- Switch the image to an untrusted image.
- Add `services`, privileged mode if the runner permits, or unsafe mounts.
- Swap scripts invoked by a familiarly named job.
- Change `rules`, `tags`, `needs`, `include`, or artifact paths.
- Send requests to external endpoints to retrieve data.

Therefore, never treat job names, runner tags, or MR comment text as proof that a pipeline is safe. Review diffs of `.gitlab-ci.yml`, included files, and build/test scripts as executable code.

If you need a verification pipeline managed by the target project, you can use a controlled pipeline configuration to run steps reading the MR source on isolated runners. The implementation must avoid executing fork config with target project permissions. Never create a privileged job in a parent pipeline that checks out and runs arbitrary scripts from a fork.

### Controlling `include`

- Pin external CI templates to specific versions or commit SHAs, avoiding mutable branches.
- Review template changes as executable code changes.
- Restrict permissions to edit templates and template-hosting projects.
- Do not let forks alter `include` to load templates capable of accessing production credentials.
- Monitor `include:remote`, components, and project includes used in pipelines.

## 9. Isolating Docker and Executors

Docker does not automatically create a complete security boundary. Containers still share the host kernel; privileged configurations or socket mounts can grant near-host privileges.

For runners executing fork code:

- Avoid shell executors on machines containing sensitive files or credentials.
- Never mount `/var/run/docker.sock` or container runtime sockets.
- Never use privileged Docker-in-Docker unless an evaluated need and strong isolation exist.
- If image builds are needed, consider rootless builders or an isolated build service without production permissions.
- Use ephemeral VMs/instances or executors creating a fresh environment per job.
- Reset filesystems, processes, network namespaces, and credentials after every job.
- Limit CPU, memory, disk, and execution time to prevent resource exhaustion.
- Keep runners, kernels, container runtimes, and base images patched.

If an organization must use a privileged runner to build container images, place it in a separate pool with no production credentials or network routes, and run only trusted sources through a dedicated workflow. Never share that pool with deployment runners.

## 10. Preventing Cache Poisoning and Misplaced Trust in Artifacts

Caches accelerate dependencies/builds, but can become a channel to move data from an untrusted pipeline into a trusted pipeline.

Example risk:

1. A fork MR writes a payload into a shared cache key.
2. A protected branch pipeline restores that cache.
3. Build scripts or package managers read and execute the payload.
4. The payload executes inside a job with publish or deploy permissions.

Mitigations:

- Never share writable caches between untrusted runners and trusted release runners.
- Separate caches by project, trust level, ref, or lockfile; use dedicated key prefixes for untrusted groups.
- Keep GitLab's protected/non-protected cache separation enabled; do not enable sharing between the two groups without controls.
- For executable data, prefer fetching dependencies from registries/mirrors with checksum and lockfile verification.
- Never treat a cache as a trusted artifact or proof of build provenance.
- Artifacts produced by MRs are for review/testing only; never promote them straight to production.
- Rebuild or verify artifacts in protected pipelines before signing and publishing releases.
- Sign artifacts/images and store provenance from trusted pipelines if workflow requires supply-chain assurance.

Artifacts and caches serve different purposes. Artifacts are outputs saved per job/pipeline; caches are reusable data for speeding up runs. Both require controls on download permissions, retention, and trust boundaries.

## 11. Restricting Networks and Data Accessible to Untrusted Jobs

Even without secrets in environment variables, a job can still probe for data over the filesystem or network. Untrusted runners should:

- Access only the Internet or dependency mirrors per a required allowlist.
- Have no access to private subnets, production clusters, cloud metadata endpoints, or real databases.
- Not share volumes with other runners.
- Not store cloud credentials in images, home directories, or runner configs.
- Restrict DNS/egress permissions to reduce data exfiltration capability if required by the environment.
- Use dedicated test services with mock data, never production copies containing sensitive data.
- Clean workspaces, containers, and volumes after every job.

If a job needs to access an internal package registry, grant read-only credentials scoped only to the required repository. Never use release registry write credentials for dependency installation steps.

## 12. Managing `CI_JOB_TOKEN` and Automatic Tokens

Every GitLab job has a `CI_JOB_TOKEN` with permissions scoped by endpoint and project policy. Even though the token is short-lived, treat it as a credential that untrusted code can use during the job's execution window.

- Keep the job token allowlist minimal.
- Never allowlist fork projects or public groups to access projects with sensitive packages/repositories.
- Never grant registry or package read/write permissions exceeding what MR jobs need.
- Avoid using a job token from an untrusted pipeline to trigger high-privilege downstream pipelines.
- If a job only needs to clone public source, grant no extra tokens.
- Verify endpoints supported by job tokens and the triggering user's permissions.

Other tokens such as deploy tokens, project access tokens, cloud credentials, or signing keys should not be pre-provisioned on untrusted runners. If authentication is needed for tests, use mock tokens or narrowly scoped read-only credentials that cannot reach production.

## 13. Workflow for Moving Code from Forks to Production

A secure flow can be structured as follows:

1. Fork MR runs linting, unit tests, and static analysis on untrusted runners.
2. The pipeline produces test reports/artifacts for reviewers, containing no secrets.
3. Reviewers inspect source code, `.gitlab-ci.yml`, scripts, Dockerfiles, dependencies, and CI template changes.
4. Run additional checks in an isolated staging environment if needed; do not use production credentials.
5. Merge into a protected branch after passing review policies and checks.
6. The protected branch pipeline rebuilds artifacts from merged source using a trusted release runner.
7. Test artifacts, generate checksums/digests, sign, and publish to a trusted registry.
8. Create a release from a protected tag or an approved release workflow.
9. Deploy to production via a protected environment, dedicated runner, and short-lived/scoped credentials.
10. Record the commit SHA, image digest, pipeline ID, deployer, and result.

```mermaid
sequenceDiagram
    participant C as Contributor fork
    participant M as MR pipeline
    participant U as Untrusted runner
    participant R as Reviewer
    participant P as Protected pipeline
    participant T as Trusted runner
    participant D as Production
    C->>M: Create merge request
    M->>U: Run lint/tests without secrets
    U-->>M: Test reports
    R->>R: Review source and CI config
    R->>P: Merge into protected branch
    P->>T: Rebuild and verify artifact
    T->>T: Sign/publish digest
    T->>D: Deploy via protected environment
```

The trust transition happens after review and merge into a protected ref. Artifacts from forks do not automatically become release artifacts; trusted pipelines should rebuild from merged commits or verify provenance per supply-chain policy.

## 14. Procedure When a Fork Pipeline Must Run in the Parent Project

There may be cases where the parent project's runners or dependencies are needed to validate a fork MR. Before choosing to run the pipeline in the parent project:

1. Review all changes to `.gitlab-ci.yml`, includes, shell scripts, Dockerfiles, and package lifecycle scripts.
2. Confirm the pipeline uses only untrusted runners, with no production variables or protected resources.
3. Check that jobs do not mount the Docker socket, host paths, kubeconfigs, or shared workspaces.
4. Check network egress and endpoints scripts might call.
5. Do not re-run pipelines in the parent project merely because the fork lacks runners.
6. If isolation cannot be guaranteed, ask the contributor to update the fork or use dedicated test runners.

Anyone authorized to run pipelines in the parent project must understand that doing so can bring untrusted code into the parent project's execution environment. Review before execution is mandatory under internal policy.

## 15. Configurations Insufficient on Their Own

| Configuration | Why it is insufficient | Must combine with |
|---|---|---|
| Job uses tag `untrusted` | Anyone editing YAML can change the tag; tags do not restrict runner privileges. | Dedicated runner pools, runner scoping, protected runners for releases, and project permissions. |
| Variables marked masked | Scripts can encode or transmit secrets over the network. | Never grant secrets to untrusted jobs. |
| `rules` exclude deploy jobs on MRs | Pipeline config from a fork can modify rules. | Protected runners, protected environments, and credentials unavailable to MRs. |
| Dedicated container images | Containers still share the kernel and may have mounts/privileged flags. | Executor isolation, no socket/host mounts, ephemeral environments. |
| Different cache keys | Keys can be misconfigured or shared via fallback keys. | Separate cache storage/trust levels and never use untrusted data in releases. |
| Restricted artifact access | Job tokens/APIs or project permissions can provide alternate download paths. | Project permissions, token allowlists, retention, and keeping secrets out. |
| Green pipeline | Tests can be modified or skipped in an MR. | Code/config review and independent verification on protected pipelines. |

## 16. Common Issues and Remediation

| Symptom | Common cause | Remediation |
|---|---|---|
| Fork MR has no available runner | Production runners are protected or fork project lacks dedicated runners. | Provide untrusted runners for MRs; do not open production runners as a workaround. |
| Fork MR cannot see CI/CD variables | Variables are protected or belong to the target rather than the fork project. | This is expected protection behavior; do not move production secrets to forks. |
| MR job runs on production runner | Runner is not protected, scope/tags are overly broad, or job ran in parent project with wrong runner. | Stop the runner/job, check runner assignments, protected flags, scopes, and audit logs. |
| MR job can access cluster | Runner has kubeconfig, network route, or high-privilege token. | Revoke credentials, isolate the runner, audit cluster logs, and move to untrusted runners. |
| Release job uses MR-created cache | Cache key/fallback key or storage shared across trust levels. | Separate caches, purge affected caches, and rebuild in a protected pipeline. |
| Artifact from fork is deployed | Downstream pipeline trusts artifacts without verifying origin. | Block promotion, rebuild from protected commit, and pin digests/provenance. |
| Masked secret appears encoded | Script transformed value before printing/sending. | Treat jobs with secret access as compromised; revoke/rotate credentials and investigate egress. |
| Parent pipeline modified by MR | `.gitlab-ci.yml` or includes from source branch executed in main project. | Review CI config and do not run parent pipelines with high privileges. |

If credential exposure is suspected, revoke/rotate tokens, inspect registry/cloud/cluster access logs, destroy affected runners/VMs, and identify any caches/artifacts containing impacted data. Do not merely edit YAML and continue deploying.

## 17. Checklist for Protecting Pipelines Against Fork Code

- Fork MRs run only on isolated untrusted runners.
- Untrusted runners have no production secrets, kubeconfigs, or cloud credentials.
- Untrusted runners have no Docker socket, privileged host access, or sensitive shared volumes.
- Network cannot reach production control planes/databases/metadata endpoints.
- Protected runners run only refs meeting GitLab's protection conditions.
- Protected variables and protected environments are not granted to fork MRs.
- Protected resource access is not enabled for MR pipelines merely for build convenience.
- Caches and artifacts do not create a write path from untrusted to trusted pipelines.
- Job token allowlists and registry permissions are restricted.
- `.gitlab-ci.yml`, includes, Dockerfiles, and build scripts are reviewed as executable code.
- Release artifacts are rebuilt/verified from protected commits.
- Production deployments require protected refs, protected environments, and least-privilege credentials.
- Audit logs and credential revocation procedures exist when leaks are detected.

## 18. Key Takeaways

Fork code can control source code, test scripts, dependencies, and `.gitlab-ci.yml`; therefore, all fork MR jobs must be treated as untrusted. Run them on dedicated, ephemeral runners with no production secrets, no Docker socket/host mounts, and no network routes to production. Runner tags, masked variables, or `rules` alone do not form security boundaries. Use protected runners, protected refs, protected variables, and protected environments for release pipelines; separate caches/artifacts by trust level; review pipeline configs; and rebuild artifacts on protected pipelines after merging. Never run fork code on runners with access to production.
