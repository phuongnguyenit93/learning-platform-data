# Explicitly Declare Permissions, Runners, Environments, and Input Sources

In the `DEVSECOPS_PIPELINE_SECURITY` module, CI/CD pipeline configurations must explicitly declare permissions, runners, environments, and input sources for every unit of work. These declarations govern what code gets executed, what data is ingested, which credentials can be used, and which artifacts can advance to release. If configurations rely on defaults or obscured inherited permissions, a minor change in a workflow can expand access scope unexpectedly.

A controllable pipeline should allow reviewers to see which event triggers each job, which trust-tier runner it uses, which resources it reads, where it is permitted to write, which secrets or identities it receives, and which environments it may affect. This information must be declared close to where it is used and verifiable against CI/CD platform policies.

## 1. Pipeline configuration as a security contract

A pipeline configuration should describe at least six categories of information:

| Declaration group | Contents | Security question |
|---|---|---|
| Events and conditions | Push, pull request, tag, schedule, dispatch, job conditions | Who can cause the job to run and with what data? |
| Permissions and identity | Tokens, scopes, roles, OIDC, permitted secrets | How far can the job read, write, sign, or deploy? |
| Runners | Runner pool, OS, image, isolation, network | On what infrastructure does code run and what resources can it reach? |
| Environments | Development, test, staging, release, production; approval rules | What conditions allow the job to touch the target environment? |
| Input sources | Repository/ref, workflows/actions, dependencies, parameters, secrets, caches | What is the origin and trust level of the inputs? |
| Outputs and handoffs | Artifacts, digests, SBOMs, reports, inter-job outputs | Which results are permitted to advance to the next stage? |

These groups are interconnected. For instance, a job configured with read-only repository access can still pose a risk if it runs on a runner containing pre-existing production credentials. A job running on a shared runner could write to a cache that a release job later reads. A job bound to the production environment may receive that environment's secrets if platform policies permit. Therefore, reviewing configurations requires evaluating both declared permissions and execution context.

## 2. Declare permissions following least privilege

Each workflow and job should receive only the permissions required for its specific task. Determine the actual actions before granting permissions: checking out code typically requires repository read access; running tests does not require repository write access; publishing images requires write access to the specific target registry; deploying requires permission to modify only the target environment or resource.

Start from zero permissions or minimal default permissions if supported by the platform, then expand explicitly at the job level. Do not rely on broad default permissions at the organization, repository, or service account level. When a job requires additional permissions, state the reason and scope down the resources to which those permissions apply.

| Task | Typical permissions needed | Permissions to avoid unless specifically required |
|---|---|---|
| Code checks and unit tests | Read source, read required dependencies | Repository write, publish artifacts, read deployment secrets |
| Build artifacts | Read source and dependencies; write outputs of this build | Modify branches, alter release tags, deploy to production |
| Dependency and image scanning | Read lockfiles, package metadata, and target artifacts | Write to release registry, read unrelated secrets |
| Publish packages/images | Read verified artifacts; write to target repository/namespace | Delete other artifacts, registry administration, environment deployment |
| Signing and provenance generation | Use narrowly scoped signing identity or signing service | Read raw signing keys or administer the entire signing system |
| Deploy staging | Read artifacts by digest; update staging | Production access or global cluster-admin permissions |
| Deploy production | Read approved artifacts; update specified app/resources | Source write access, modify protection policies, or grant roles to others |

Separate permissions by job rather than issuing one broad token for the entire workflow. A publish job should not inherit repository write permissions if it only needs to push an image. A deployment job should not receive artifact signing permissions if it only needs to verify signatures and deploy signed content.

For cloud identities, prefer short-lived credentials issued through workload identity federation such as OIDC. Cloud-side trust policies must validate the issuer, audience, repository, ref, workflow, and appropriate environment. Allowing a job to request an OIDC token does not automatically grant cloud access; actual permissions depend on the token acceptance policy and the assumed role. Enable token request permissions only in jobs that use them.

Secrets must also be declared with narrow scope. Prefer environment-scoped or job-scoped secrets, and do not place secrets at the workflow level when multiple jobs do not need them. Do not pass secrets via outputs, artifacts, caches, command-line arguments, or logs. Masking values in logs does not prevent running code from exfiltrating secrets externally.

## 3. Select runners based on trust level

Runners are where source code, scripts, actions, and dependencies actually execute. Configurations should specify the runner pool, operating system or image, architecture, network reachability, and lifecycle policy of the execution machine.

Classify runners by purpose and trust level:

- **Runners for untrusted code:** used for pull requests from forks or external sources; have no release secrets, no access to sensitive internal networks, and do not share workspaces/caches with privileged jobs.
- **Trusted build runners:** used for controlled revisions; can read dependencies and produce artifacts but can only write to the build's output area.
- **Release runners:** accept jobs only from protected release events and workflows; possess registry write permissions or request signing identities within a specific scope.
- **Deployment runners:** have connectivity and identities to update target environments; restricted to the specific application, namespace, or project under management.

Prefer ephemeral runners created exclusively for a job or group of jobs at the same trust level and destroyed upon completion. For long-lived runners, control who can submit jobs, execution accounts, OS patching, residual data, caches, sockets, and network connections. Never use the same self-hosted machine for external pull requests and production jobs holding credentials.

Declaring a runner label does not guarantee an immutable image. For example, an `ubuntu-24.04` label identifies a platform-maintained image family, but pre-installed packages can be updated over time. If strict reproducibility is required, manage custom images by digest or immutable version, record tool versions, and provision runners from controlled images. Do not install unpinned "latest" tools during release runs.

Restrict network access according to task requirements. Test runners may need access to dependency registries, but generally do not need connectivity to production control planes or metadata services. Deployment runners should connect only to required target endpoints. Egress restrictions reduce the likelihood of compromised code fetching additional tooling or exfiltrating data.

## 4. Declare environments and protection gates

Environments should be modeled as targets with distinct boundaries, such as `development`, `test`, `staging`, `release`, and `production`. Each environment may differ in data, secrets, deployment permissions, approvers, and auditing requirements.

| Environment | Purpose | Recommended permissions and conditions |
|---|---|---|
| Development | Early integration, testing changes | Non-sensitive data; limited write permissions; no production credentials |
| Test | Automated testing and functional verification | May create/delete test resources; separate secrets; automatic post-run cleanup |
| Staging | Pre-production release verification | Accept built artifacts only; separate deploy permissions; verify digests and gates |
| Release | Packaging, signing, or publishing artifacts | Protected release workflows only; short-lived registry write identity; full logs |
| Production | Serving live users | Independent approval; branch/tag policies; narrow deploy permissions; auditing and post-deploy checks |

Environment names in YAML are only references. Protections such as required reviewers, branch/tag restrictions, wait timers, environment-scoped secrets, and approver restrictions must typically be configured in the CI/CD platform itself. Inspect both workflow declarations and platform-level protection settings outside the repository.

Do not use an arbitrary input variable to select the production environment. If a workflow allows manual target selection, use a finite list of choices, re-validate the value inside the job, and map it to a defined environment. Users permitted to trigger a workflow must not automatically be permitted to approve deployments. For sensitive changes, approvers should be independent from the proposer or policy modifier.

## 5. Declare and control input sources

Pipelines ingest data from multiple sources, each carrying its own trust level. Configurations should specify the source, version or identifier, verification method, and which actors can modify that source.

| Input source | Declaration and control approach |
|---|---|
| Source code | Identify repository and ref; use a specific revision for the build; protect release branches and tags |
| Workflows and actions/plugins | Review workflow changes; pin external actions to immutable commits; manage reusable workflows by approved versions |
| Dependencies | Use lockfiles, pin direct/transitive versions, verify checksums or signatures, and restrict registries |
| Base images and tools | Select explicit versions; prefer images by digest; record compilers, SDKs, and build tools |
| Event parameters | Define valid types and scopes; treat pull request, issue, and webhook contents as untrusted data |
| Secrets and credentials | Retrieve only in authorized jobs/environments; prefer short-lived credentials and restrict audience/scope |
| Caches | Partition by repository, branch, and trust level; prevent untrusted jobs from writing caches read by trusted release jobs |
| Input artifacts | Use digests; verify signatures, provenance, and policies before use |

For source code, distinguish between pull requests from forks, internal branches, protected branches, and release tags. A pull request can modify workflows, build scripts, or configuration files. Jobs executing that code must not receive secrets or release write permissions. When building releases, record the commit, workflow revision, and dependencies used so artifacts can be traced back.

Do not use mutable tags as sole evidence for dependencies or artifacts. A `latest` tag or version tag can be moved to point to different content. Use digests or immutable commit references when supported by the platform, and verify sources and signatures where available.

### Validating parameters and event data

Values from users or repository events may contain special characters, newlines, or payloads crafted to alter commands. Do not interpolate expressions containing untrusted data directly into shell bodies. Pass values via environment variables, quote properly, and validate against an allowlist.

Unsafe example:

```yaml
- name: Print pull request title
  run: echo "${{ github.event.pull_request.title }}"
```

Safer example in GitHub Actions:

```yaml
- name: Print pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
```

Moving data into environment variables prevents expressions from being spliced directly into shell syntax. However, values must still be validated for type and semantics before being used as paths, resource names, tool options, or deployment parameters.

## 6. Example configuration with explicit permissions, runners, and environments

The following example uses GitHub Actions syntax to illustrate restricting permissions per job, selecting runners, transferring artifacts, and protecting release jobs. Values like `PINNED_COMMIT_SHA` are placeholders; in practice, replace them with verified full commit SHAs for each action. The `release` environment must also be created and configured with protection rules in repository settings.

```yaml
name: pipeline-security-example

on: [push, pull_request]

# Grant no default token permissions for the entire workflow.
permissions: {}

concurrency:
  group: ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  verify:
    # Process only pull requests, main, and release tags following convention.
    if: >-
      github.event_name == 'pull_request' ||
      github.ref == 'refs/heads/main' ||
      startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false

      - name: Build and test
        run: ./ci/build-and-test.sh

      - name: Upload build output
        uses: actions/upload-artifact@PINNED_COMMIT_SHA
        with:
          name: release-candidate
          path: dist/
          if-no-files-found: error
          retention-days: 2

  publish:
    needs: verify
    if: >-
      github.event_name == 'push' &&
      startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-24.04
    environment: release
    timeout-minutes: 15
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - name: Checkout release scripts
        uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false

      - name: Download build output from this workflow run
        uses: actions/download-artifact@PINNED_COMMIT_SHA
        with:
          name: release-candidate
          path: dist/

      - name: Obtain short-lived publishing identity
        run: ./ci/obtain-registry-identity.sh

      - name: Publish artifact
        run: ./ci/publish.sh dist/
```

In this example:

- `permissions: {}` sets workflow default permissions to none; the `verify` job can only read repository contents.
- `verify` receives no release secrets and has no package write permissions. Pull requests run build/test solely on the verification job's runner.
- `persist-credentials: false` prevents checkout from leaving authentication tokens in the workspace's Git config after checkout.
- External actions must be pinned to reviewed full commit SHAs; placeholders in the example are not valid for direct use.
- `publish` runs only on tag pushes matching the `v...` convention, depends on the verification job of the same run, and uses the `release` environment.
- `packages: write` illustrates GitHub package write permissions; if using another registry, substitute the corresponding permission and scope it to the namespace/repository.
- `id-token: write` only permits the job to request an OIDC token. The provider's trust policy must still restrict repository, ref, workflow, audience, and environment before issuing a role.
- Artifacts are passed between jobs within the same workflow run. For actual publishing, verify digests and provenance before writing to the registry; tag write or artifact deletion permissions must be controlled separately.

This is a platform-specific example, not a universal configuration for all CI/CD systems. On other platforms, preserve the same principles: least privilege per job, runners matched to trust levels, environments with protection rules, and inputs with verifiable origins.

## 7. Declaring protected deployment environments

A deployment job must specify the target environment, identity used, input artifact, and execution conditions. Environment configuration should be managed independently of application logic so policy changes do not require altering build scripts.

Conceptual configuration example for environments:

```yaml
environments:
  staging:
    allowed_refs:
      - refs/heads/main
    approval: automatic
    credentials: staging-deploy-role

  production:
    allowed_refs:
      - refs/tags/v*
    approval:
      required_reviewers: release-approvers
      prevent_self_approval: true
    credentials: production-deploy-role
    artifact_policy:
      require_digest: true
      require_valid_provenance: true
      require_security_gates: true
```

This is illustrative YAML, not a standard schema for any specific provider. When implementing, map fields to your platform's protected environments, deployment rules, branch/tag restrictions, reviewer rules, OIDC trust policies, and artifact verification policies.

A production job must receive the exact artifact verified in the previous stage. Avoid rebuilding inside the deploy job because the resulting content may differ from the verified artifact. Use digests to identify artifacts, check signatures and provenance, and deploy that exact digest through staging and production. If environment-specific configuration varies by target, record those changes explicitly and control them as a separate input.

## 8. Controlling outputs, artifacts, and caches between jobs

Outputs between jobs are a data channel. Pass only required values, define schemas/formats, and re-validate at the consumer. Never pass secrets or tokens via outputs. Never assume outputs generated by one job are inherently trustworthy; trust depends on the code executed, runner, input sources, and permissions of the producing job.

Artifacts should be clearly named, retention-bounded, recorded by digest, and tied to the source code/run that created them. Consuming jobs must verify origin and integrity before execution or deployment. Never use mutable artifact names or tags as sole proof of content identity.

Caches reduce build times but can become data-poisoning vectors. Partition caches by repository, branch, or trust level; prevent jobs from forks from writing to caches shared with release jobs. Never store secrets, credentials, or sensitive data in caches. If a cache holds critical tools or dependencies, verify checksums or rebuild from locked sources when high assurance is needed.

## 9. Managing configuration as code and inspecting changes

Workflows and related configuration files can determine production permissions, dependency sources, runners, and release conditions. Accordingly, pipeline configuration changes must be treated as security changes.

Recommended controls:

1. Protect workflow files, build scripts, environment manifests, and deployment policies with appropriate reviews.
2. Require component owners to review changes to runners, token permissions, secret mappings, OIDC trust, or triggers.
3. Use schema validation, linters, and policy-as-code to detect overly broad permissions, unpinned actions, inappropriate runners, or production jobs missing gates.
4. Inspect configuration diffs to identify changes to `permissions`, `runs-on`, `environment`, `uses`, `with`, `env`, `secrets`, `if`, and triggers.
5. Test workflows in non-sensitive repositories or environments before applying to release/production.
6. Record approvers, configuration versions, and runs using those configurations.

Automated checks can verify rule compliance but cannot replace contextual review. For example, a runner label may be syntactically valid yet point to a pool with broad network access; a job may declare `contents: read` while a script running on the runner still reads residual credential files. Combine configuration, platform policies, and operational evidence.

## 10. Common configuration mistakes

| Mistake | Impact | Remediation |
|---|---|---|
| Relying on broad default permissions | New jobs may receive unnecessary privileges | Set minimal default permissions and declare per job |
| Sharing runners across all jobs | Untrusted code may reach sensitive data or environments | Segregate runners by trust level and use ephemeral runners |
| Using generic runner labels | Difficult to know which image and network the job actually runs on | Specify runner pool, image, version, and owner explicitly |
| Defining secrets at workflow level | Jobs that do not need secrets can still access them | Bind secrets strictly to jobs/environments that need them |
| Allowing pull requests to run jobs with credentials | External code may leak or abuse credentials | Separate secretless jobs and grant permissions only to trusted events |
| Selecting production via arbitrary input string | Triggering actor can direct jobs to sensitive environments | Use finite choices and independent protection rules |
| Using actions or dependencies with mutable tags | Executed code can change between runs | Pin commits/digests and verify sources |
| Sharing caches between PRs and releases | Untrusted jobs can poison build data | Partition caches and verify contents |
| Deploying by artifact tag | Tags can be moved to different content | Use digests and verify provenance |
| Splicing event data directly into shell | Risk of command injection | Pass via environment variables and validate with allowlists |
| Declaring environment only in YAML | Actual reviewers or branch restrictions may be missing | Verify protected environments and platform policies |

## 11. Process for reviewing a pipeline configuration

When reviewing a workflow or configuration change, follow this order:

1. **Identify triggers:** which events run the workflow, who can create those events, and which jobs are triggered?
2. **Read job conditions:** which branches, tags, actors, events, and inputs determine whether a job runs?
3. **Check permissions:** are workflow and job permissions scoped appropriately? Are there unnecessary write permissions, secrets, or OIDC permissions?
4. **Check runners:** do runner pools, images, isolation, networking, caches, and lifecycle match input trust levels?
5. **Check environments:** are secrets, reviewers, branch/tag rules, and deploy permissions properly configured on the platform?
6. **Trace input sources:** do source refs, actions, dependencies, images, parameters, and artifacts have immutable identifiers or verification mechanisms?
7. **Inspect data flows:** can outputs, caches, and artifacts between jobs be modified or misused across trust levels?
8. **Verify gates:** are tests, scans, provenance, approvals, and policies mandatory before publishing/deploying?
9. **Check auditing:** can runs be traced to revisions, runners, identities, digests, and approvers?
10. **Record decisions:** document permission justifications, exceptions, owners, and review deadlines.

## 12. Configuration checklist

- [ ] Triggers and execution conditions are explicitly declared by event type, branch, and tag.
- [ ] Workflow default permissions are restricted and per-job permissions are explicitly declared.
- [ ] Testing, publishing, signing, and deployment jobs have separate identities and permissions.
- [ ] Runners are selected by code trust level; runners do not share sensitive data across trust levels.
- [ ] Runner images, tools, and actions are version-managed; external actions are pinned by commit SHA.
- [ ] Staging/production environments have protection rules, ref restrictions, and appropriate approvals.
- [ ] Secrets are granted only to required jobs/environments; OIDC trust policies include specific conditions.
- [ ] Dependencies, base images, source refs, and artifacts have verifiable origins or identifiers.
- [ ] Inputs from pull requests, webhooks, and dispatches undergo type, allowlist, and semantic validation.
- [ ] Caches/outputs/artifacts are partitioned, integrity-checked, and free of secrets.
- [ ] Security gates and provenance verification are mandatory prerequisites before release/deployment.
- [ ] Workflow and policy changes are reviewed, automatically checked, and logged for audit.

When permissions, runners, environments, and input sources are explicitly declared, reviewers can trace a job from its triggering event to its identity, execution host, and affected resources. This enables pipelines to uphold least privilege, protect boundaries between untrusted code and release processes, and generate sufficient evidence to audit artifacts and deployments.
