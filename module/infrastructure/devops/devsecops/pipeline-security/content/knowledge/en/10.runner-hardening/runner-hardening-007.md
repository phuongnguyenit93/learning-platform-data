# Never Use Production Machines as Build Environments for Untrusted Code

In the **DEVSECOPS_PIPELINE_SECURITY** module, production machines are where users are served and real data is processed. The build environment is where code is checked out, dependencies are installed, scripts are executed, artifacts are compiled, tests are run, and packages are created. These two environments have distinct purposes and trust levels. Never use production machines, nodes running production workloads, or machines with access to production data as runners to build or test untrusted code.

Code in pull requests, forks, experimental branches, and downloaded dependencies can execute arbitrary commands during a build. If those commands run on a production machine or a runner able to reach production, they can read data, steal credentials, interfere with running services, tamper with artifacts, or disrupt systems. Even code from internal repositories must be checked in a dedicated build environment because accounts can be compromised, dependencies can be poisoned, and scripts can harbor dangerous bugs.

The design principle is **build in an isolated zone, verify artifacts at the release boundary, and then deploy verified artifacts to production**. Production machines receive only outputs identified and approved through the deployment workflow; they must not become places to execute source code, install scripts, or tests introduced by the pipeline.

## Learning Objectives

After this lesson, learners can:

- Explain why production machines and build environments must be kept separate.
- Identify risks when runners operate on hosts, nodes, clusters, or networks with production access.
- Partition runners by code trust level and job privileges.
- Design isolated build environments, preferring single-use runners with reduced network, secret, and filesystem access.
- Transfer artifacts between build and deploy using digests, provenance, and security gates.
- Design deployment workflows where production receives only verified artifacts rather than rebuilding from untrusted source.
- Inspect and respond when runners or production machines are misused.

## 1. Distinguishing Build Environments and Production Environments

A build environment executes many kinds of code with varying origins and trust levels: application code, tests, build scripts, plugins, actions, package lifecycle scripts, compiler extensions, and analysis tools. Some components are downloaded during pipeline execution. When executed, they can read whatever the runner sees and exercise whatever permissions the job receives.

Production machines are responsible for running released software versions and serving live traffic. They often hold access to user data, databases, message brokers, internal services, runtime secrets, control planes, or payment systems. Placing build tools and untrusted code on the same machine increases the components capable of directly affecting the live environment.

| Attribute | Build/test environment | Production environment |
|---|---|---|
| Purpose | Compile, test, scan, package, and generate evidence | Run released software and handle real operations |
| Executed code | May include PR code, tests, scripts, and unapproved dependencies | Runs only artifacts passed through release and deployment workflows |
| Data | Source code, fixtures, and synthetic/anonymized data | Production data, user data, and live service state |
| Credentials | Source-read tokens, registry read, or limited build rights | Runtime secrets and production resource access |
| Network | Only to SCM, dependency proxies, build registries, and needed check services | Only to required runtime services and control planes |
| Lifecycle | Should be short-lived, reproducible, and destroyed after jobs | Continuously managed with monitoring and strict change control |
| Input trust level | Depends on event, ref, review, and dependency provenance | Depends on release gates, signatures, digests, and deploy approvals |

Do not use the notion of "internal code" to assume a change is safe by default. A pull request from a colleague can still run tests or dependencies with arbitrary behavior. Trust levels must be determined by revision, review, workflow, and actual policy.

## 2. Risks of Building on Production Machines

If a pipeline checks out source and runs builds on a host serving production, build code can access host resources or adjacent workloads. Risk is not limited to failing tests; it can lead to compromise, data leakage, and system state alteration.

Common attack paths:

1. **Reading runtime secrets:** build processes inspect environment variables, config files, credential helpers, service account tokens, or secrets mounted for production apps.
2. **Accessing real data:** scripts or tests read files, sockets, databases, or internal APIs accessible to the host.
3. **Interfering with workloads:** build processes exhaust CPU/memory, kill processes, modify files, alter configs, bind ports, or fill disks.
4. **Lateral movement:** malicious code leverages host network rights to reach other nodes, control planes, registries, or internal services.
5. **Persisting malware:** runners, workspaces, caches, Docker layers, or temp directories retain state affecting subsequent runs or services.
6. **Abusing deployment rights:** production-privileged tokens or sockets on the machine are used to alter workloads, secrets, or infrastructure.
7. **Poisoning outputs:** build scripts alter binaries or manifests, and the pipeline subsequently releases tampered outputs as though built normally.

Even if builds run inside containers on a production machine, boundaries can remain weak if containers share the kernel, mount host paths, access the Docker socket, share network namespaces, or carry broad service accounts. Containers package code and constrain some resources, but do not automatically turn a production host into a safe place for untrusted code.

## 3. Runner Deployment Patterns to Distinguish

Runners can operate across many infrastructure models. Evaluate execution location, host privileges, and isolation capabilities rather than looking only at runner names or CI config labels.

| Model | Characteristics | Assessment when handling untrusted code |
|---|---|---|
| Long-lived shared runner | One machine serves multiple jobs and may retain workspaces/caches | High risk if jobs of varying trust share it; avoid for PRs/forks. |
| Self-hosted runner on a production machine | CI agent runs directly on a host serving live workloads | Never use as a build/test environment for untrusted code. |
| Container runner on a production host | Jobs run in containers but share kernel or mount host resources | Insufficient isolation if the host holds production data/credentials or containers hold special privileges. |
| Runner on dedicated VMs | Separate VMs per job or job group, recreatable and destroyable | More suitable when images, networks, identities, and lifecycles are controlled. |
| Ephemeral runner | Each job or run receives a fresh environment, destroyed upon completion | Reduces residual risks; still requires limiting privileges and isolating from production. |
| Runner in a dedicated node pool | Pool separated from production nodes with its own policies | Can fit if Kubernetes RBAC, networking, storage, and node isolation are configured properly. |
| Dedicated deployment agent/gateway | Accepts requests to deploy verified artifacts and calls target systems | May hold limited production access; must never accept and execute arbitrary source/tests. |

Labels like `self-hosted`, `linux`, `production`, or `trusted` only handle platform routing. They do not prove the runner is isolated. Check where the agent runs, who administers the machine, filesystem mounts, network routes, cloud identities, runner groups, and post-job cleanup.

## 4. Partitioning Runners by Trust Level

Not every job in a pipeline carries the same trust level. A runner executing a pull request from a fork must be treated as a zone capable of running externally controlled code. A runner building releases from accepted commits may get different privileges, yet still needs defense against compromised dependencies and toolchains. A production deploy runner may need paths to the target environment, yet should never run build/test scripts from source.

Reference partitioning model:

| Runner zone | Work type | Appropriate permissions | Prohibited by default |
|---|---|---|---|
| Untrusted validation | PRs/forks, tests, and linting unreviewed code | Read source of relevant repo; reach dependency proxy; write temp reports | Production secrets, source write rights, publishing, deploying, production internal network. |
| Trusted build | Builds from revisions passing acceptance criteria | Read source/dependencies; write artifacts to scoped build store | Production admin rights, runtime secrets, direct deployment. |
| Release/publish | Verify, sign, or publish artifacts | Read artifacts/provenance; scoped signing or package publish rights | Arbitrary PR code builds, unneeded source write rights, environment-wide deploys. |
| Deployment | Deploy verified digests | Deploy rights for exact service/environment; short-lived credentials | Checking out PRs, installing dependencies, running source-provided test/build scripts. |
| Production runtime | Run deployed applications | Secrets and networks required for runtime | CI runners executing source code, build tools, or untrusted validation jobs. |

Separating runner pools must go hand in hand with separating identities and credentials. If two pools share tokens, secret store permissions, or broad network routes, physical boundaries alone are insufficient to contain impact.

### Never Reuse Runners Between Untrusted and Privileged Jobs

A PR job can write files, alter tool configs, spawn background processes, or taint caches. If a publish/deploy job later runs on the same runner, it can inherit malicious state. Therefore:

- Use single-use runners for untrusted workloads and privileged jobs.
- Never run jobs from forks on runner pools permitted to reach production.
- Never share workspaces, home directories, Docker daemons, or writable caches across trust tiers.
- If a persistent pool is unavoidable, recreate images, perform verified cleanup, and validate state before accepting the next job.
- Prefer separating host/node pools as well for different trust tiers.

## 5. Isolating the Build Environment

The build environment must be engineered as a bounded sandbox. The objective is that if code or a dependency is compromised, that process cannot affect other hosts, production data, or credentials outside its task.

Isolation layers to consider:

### Virtual Machines and Hosts

- Prefer dedicated VMs or ephemeral execution environments for untrusted code.
- Use minimal base images, patched and rebuilt from managed configurations.
- Never install the runner agent on production hosts or nodes running live workloads.
- Never mount production data directories, admin home directories, or host control sockets into jobs.
- Restrict root/Administrator privileges; run jobs under unprivileged accounts.
- Destroy VMs or rebuild from clean images after low-trust jobs.

### Containers and Sandboxes

- Never run privileged containers without an approved requirement.
- Never mount the Docker socket or container runtime socket into untrusted jobs.
- Never use `hostPath` to access node filesystems; avoid host PID/network namespaces.
- Run as non-root users, restricting capabilities, seccomp/AppArmor/SELinux, or equivalent controls.
- Enforce CPU, memory, process, disk, and runtime limits.
- For high-risk code, prefer VM/microVM boundaries or strong sandboxes; plain containers share the kernel with the host.

### Kubernetes Runners

- Use dedicated namespaces and node pools for runners; never place untrusted runners on production nodes.
- Disable automounting service account tokens when jobs do not need the Kubernetes API.
- If API access is required, use dedicated service accounts, namespace-scoped RBAC, and least privilege.
- Never grant build jobs `cluster-admin`, permissions to create privileged pods, or cluster-wide secret reads.
- Apply NetworkPolicies and admission policies; prevent runner pods from arbitrarily reaching production services.
- Use ephemeral pods/VMs and clean up workspaces, volumes, and image pull secrets after jobs.

No single sandbox configuration fits every platform. Evaluate kernels, hypervisors, runtimes, host privileges, and sandbox escape risks against the workload's threat model.

## 6. Restricting Networks and Production Access

Build runners often need to fetch source and dependencies, yet have no default reason to reach production databases, production Kubernetes APIs, or management networks. Networking is a vital boundary: even without direct secrets, a runner can abuse internal endpoints or metadata services to obtain credentials.

Apply these principles:

- Place build runners in separate subnets or network segments without direct routes to the production data plane.
- Allowlist only needed endpoints such as SCM, dependency proxies, build registries, and check services.
- Use egress proxies or firewall policies to log and restrict outbound connections.
- Block or tightly control cloud metadata service access from untrusted jobs.
- Never let build runners reach production databases, object storage, or secret endpoints.
- Separate staging and production networks; avoid sharing one route across all runners.
- Monitor abnormal connections, new DNS queries, unfamiliar destinations, and traffic spikes.

If a build needs access to an internal service, expose a dedicated endpoint/proxy with minimal data and permissions instead of opening the entire production network. For private dependencies, use a registry proxy with read-only tokens scoped to needed packages.

## 7. Keeping Production Secrets Out of Build Environments

A build job should not receive runtime credentials simply because it prepares software for production. Build code, install scripts, and dependencies can read every secret placed into the process environment.

Segregate credentials by task:

| Task | Appropriate credentials | Credentials to exclude |
|---|---|---|
| PR validation | Source-read token, public dependencies, or limited registry read | Production secrets, deploy keys, signing keys, cloud admin. |
| Release build | Dependency-read token, write rights to a dedicated build artifact namespace if needed | Runtime secrets, production deploy rights. |
| Scan/report | Narrowly scoped scan-reporting token or no token | Publish tokens, private signing keys, database credentials. |
| Signing | Workload identity requesting signing service for a verified digest | Raw private keys in workspaces when remote signing is available. |
| Deploy | Environment-scoped OIDC or short-lived credentials | Source-write PATs, unneeded publish tokens, build secrets. |

Deploy jobs may require production credentials, but only after artifacts are verified and approval criteria pass. Those credentials must never flow backward into build jobs or get saved inside images/artifacts.

## 8. Building Artifacts Outside Production and Verifying Before Deployment

Builds must produce outputs in a separate environment, then pass artifacts through a controlled registry or store. Production consumes artifacts by immutable digest; never check out source or run build steps directly on serving machines.

A trustworthy release flow typically involves:

1. Identifying the accepted repository, commit SHA, and workflow.
2. Building inside an isolated runner using dependencies/toolchains with clear provenance and controlled versions.
3. Producing the artifact and computing its digest; storing it in a write-restricted build registry/store.
4. Generating SBOMs, signatures, and provenance/attestations bound to the digest.
5. Running security gates on the exact artifact and corresponding evidence.
6. Verifying signatures, builder identity, source commit, workflow, and policies before promotion.
7. Having the deploy job fetch the verified digest using its own credentials and environment approval.
8. Recording audits of artifact, digest, actor, environment, deployment outcome, and rollback capability.

Never use mutable tag names as sole identifiers. A tag like `latest` or `stable` can be repointed after gates pass. Use digests and re-verify at deploy time.

### Why Not Rebuild in Production

Rebuilding in production creates a brand-new output inside an environment holding elevated privileges and sensitive data. The new output can differ from the tested artifact due to dependency drift, differing toolchains, differing environment variables, or tampered code. Building on production machines also injects scripts and dependencies onto high-privilege hosts.

Instead, promote the exact vetted artifact across environments. When environment-specific configs differ, manage deployment configuration separately and verify it against policy; never modify binaries in production.

## 9. Separating Deployment Agents from Build Runners

A deployment agent or gateway may need production access to update workloads. This is a privileged component requiring dedicated protection. It must never become a general-purpose runner that checks out source, runs tests, or installs arbitrary dependencies.

Designing a secure deployment agent:

- Accept structured deployment requests rather than arbitrary shell commands from jobs.
- Accept only allowlisted repositories, services, environments, and artifact digests.
- Independently verify signatures/provenance and security gates before acting.
- Use a dedicated identity, short-lived credentials, and permissions strictly on the target service/environment.
- Execute only managed deployment tools, never scripts extracted from artifacts.
- Separate staging and production permissions; require policy-defined approvals for production.
- Log request ID, actor, approver, digest, target, and outcome.
- Restrict network ingress/egress; do not expose general access to production hosts.
- Update the agent via signed images/packages and reviewed change procedures.

If a system uses an agent installed on production hosts, ensure it accepts only controlled deployment commands and never runs arbitrary build/test jobs. Better yet, use a control plane or deployment controller with a narrow API to orchestrate changes without turning application hosts into runners.

## 10. Example Secure Pipeline Architecture

The diagram below depicts execution zones and artifact flow. Untrusted code is checked on isolated runners; release builds produce artifacts outside production; deployments deliver only verified digests to target environments.

```mermaid
flowchart TD
    SRC["Repository / pull request"] --> UNTRUSTED["Isolated runner for PR/fork"]
    UNTRUSTED --> CHECKS["Test, lint, scan; no production secrets"]
    SRC --> REVIEW["Review and branch protection"]
    REVIEW --> BUILD["Ephemeral build runner, no production access"]
    CHECKS --> REVIEW
    BUILD --> ART["Digest-addressed artifact registry"]
    ART --> PROV["SBOM, signature, provenance, and security gate"]
    PROV --> APPROVAL["Environment approval / policy"]
    APPROVAL --> DEPLOY["Narrowly privileged deployment agent"]
    DEPLOY --> PROD["Production runtime"]
    UNTRUSTED -.-> AUDIT["Independent audit log"]
    BUILD -.-> AUDIT
    PROV -.-> AUDIT
    DEPLOY -.-> AUDIT
```

The core invariant is having no direct path from PR code to production machines. Data crossing boundaries must be checked: commits, artifact digests, signatures, provenance, approvals, and targets. Deploy jobs do not take source scripts to run; they receive a verified artifact identifier.

### Illustrative Configuration Example

The example below shows separating jobs by trust tier in GitHub Actions. Runner labels represent hypothetical pool names; use them only once corresponding runner groups, networks, images, and isolation policies are configured. Actions must be pinned by full SHA.

```yaml
permissions: {}

jobs:
  validate_pr:
    runs-on: [self-hosted, ephemeral-untrusted]
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./scripts/test.sh

  build_release:
    if: ${{ github.ref == 'refs/heads/main' }}
    runs-on: [self-hosted, ephemeral-release-build]
    permissions:
      contents: read
    steps:
      - name: Build verified revision
        run: ./trusted-tools/build-release
      - name: Create artifact metadata
        run: ./trusted-tools/create-sbom-and-provenance

  deploy_production:
    needs: [build_release, security_gate]
    environment: production
    runs-on: [self-hosted, dedicated-deploy]
    permissions:
      id-token: write
    steps:
      - name: Verify and deploy immutable digest
        run: ./trusted-tools/verify-and-deploy-by-digest
```

This is an illustrative structure, not a ready-to-run workflow: `security_gate`, artifact/digest passing, and trusted tools must be defined per platform. The `github.ref` condition does not replace branch protection, workflow approvals, or commit verification. Runner labels only handle routing; ensure untrusted, release build, and deploy runners genuinely use isolated environments, identities, networks, and storage. The deploy job must pull a verified digest from the registry rather than taking deploy scripts from PR source.

## 11. Configurations to Prohibit or Strictly Control

The following configurations blur the boundary between build and production:

- Attaching a self-hosted runner to a host running production applications.
- Running PR/fork runners on node pools with access to production databases or control planes.
- Using the host Docker socket or privileged containers for untrusted jobs.
- Mounting `/`, home directories, credential directories, Kubernetes service account tokens, or host paths into build containers.
- Letting build runners share the same IAM role as production applications.
- Sharing workspaces, caches, or Docker daemons between PR jobs and deploy jobs.
- Allowing build scripts to choose deployment targets or call production APIs.
- Supplying production secrets to workflows "just in case."
- Checking out source or installing dependencies on production hosts during deployment.
- Rebuilding on production machines instead of deploying verified artifacts.
- Using mutable artifact tags without digest verification at deploy time.

If a legacy system cannot be separated immediately, document an exception with an owner, expiration date, and migration plan. Interim mitigations can include separating runner users, dedicated VMs, deny-by-default networking, withholding production secrets, restricting filesystems, and running only approved code. These are transitional measures; never treat them as justification to keep running untrusted code on production hosts.

## 12. Auditing Runners and Production Hosts

Periodic assessments must verify both configuration and actual runtime state.

### Checking Runners

- Identify which host, VM, container, Kubernetes pod, or node pool hosts each runner.
- Check whether the host runs production workloads or holds mounts/routes to production data.
- Inventory runner identities, tokens, secrets, service accounts, IAM roles, and registry permissions.
- Verify ephemeral runners are genuinely destroyed after jobs rather than merely resetting workspaces.
- Inspect Docker/container sockets, privileged modes, host namespaces, volumes, and capabilities.
- Inspect network egress/ingress, DNS, metadata endpoints, and control plane paths.
- Verify runner images are patched, version-pinned, and rebuilt from controlled sources.
- Check for leftover caches, workspaces, temp files, background processes, and logs after jobs.
- Ensure untrusted runners cannot be selected for privileged publish/deploy jobs.

### Checking Production Hosts and Clusters

- No general-purpose CI runner agents or build workers exist on production hosts if they can accept untrusted code.
- No compilers, package managers, source checkouts, or build scripts invoked directly by pipelines reside on runtime hosts unless explicitly approved for special operational needs.
- No CI credentials exist in production application environments, filesystems, or metadata.
- Only approved deployment controllers/agents with narrow rights exist if the deployment model requires an on-host agent.
- No routes exist from build runners to management interfaces or production data outside approved needs.
- Audit all accesses, image updates, deployments, and administrative operations.

## 13. Monitoring and Detecting Misuse

Monitoring systems should detect when runners or production hosts are used inappropriately.

Signals to monitor:

- Production runners receiving jobs with steps checking out source, installing dependencies, building, or testing.
- Untrusted runners requesting production secrets, OIDC roles, or production network routes.
- Jobs running on runner groups outside repository/workflow policy.
- Runners gaining newly added Docker sockets, privileged containers, or host mounts.
- Unknown processes, anomalous outbound connections, or metadata service accesses from runners.
- Workspaces/caches persisting across jobs of different trust levels.
- Production hosts showing compiler/package manager processes or repository checkouts outside operational workflows.
- Deployment requests lacking valid artifact digests, provenance, or approvals.
- Production agents receiving arbitrary shell commands instead of structured deploy actions.

Logs must link runner ID, host/VM identity, job ID, repository, commit SHA, workflow, actor, network destinations, and credential permissions. Ship audit logs to an independent system so attackers cannot erase tracks by compromising a runner.

## 14. Responding When Builds Are Detected on Production Machines

If untrusted code or build jobs are found running on production machines, treat it as a trust-boundary breach incident.

1. **Halt further jobs:** stop accepting new jobs on the affected runner/host; terminate active jobs if safe to do so.
2. **Isolate:** restrict networking and credentials of the runner; avoid unnecessary disruption to production workloads prior to impact assessment.
3. **Preserve evidence:** capture job/run IDs, processes, logs, images, runner configs, network events, and execution timestamps.
4. **Assess credentials:** identify tokens, secrets, service accounts, and metadata endpoints reachable by the job; revoke or rotate potentially exposed credentials.
5. **Assess the host:** check processes, persistence, modified files, containers, caches, runner agent, and data access activity.
6. **Assess artifacts:** verify digests, provenance, and signatures of artifacts built during the risk window; do not promote if origin cannot be proven.
7. **Recover:** rebuild runners from clean images, move builds to isolated pools, and verify deployments using trusted artifacts.
8. **Review scope:** find other repositories/workflows sharing the same runner, credentials, caches, or network segments.
9. **Prevent recurrence:** fix runner groups, IAM, firewalls, secret scopes, admission policies, and review processes; re-run boundary drills.

Do not simply wipe the workspace and keep using the host. If the runner may have been compromised, system state must be evaluated and rebuilt from trusted sources; if a production host was affected, follow that environment's incident response procedure.

## 15. Build and Production Separation Checklist

- [ ] No build/test runners for untrusted code run on hosts or nodes running production workloads.
- [ ] PRs/forks run on isolated runners without production secrets or routes to production.
- [ ] Runners are partitioned by trust tier: untrusted validation, trusted build, release/publish, and deploy.
- [ ] Runners hold least privilege, managed images, and ephemeral lifecycles or verified cleanup.
- [ ] Containers do not run privileged, mount Docker sockets/host paths, or use host namespaces unnecessarily.
- [ ] Kubernetes runners use dedicated namespaces/node pools, restricted service accounts, and matching NetworkPolicies.
- [ ] Build networks reach only SCM, dependency proxies, registries, and needed services; metadata/production endpoints are protected.
- [ ] Build jobs receive no runtime secrets, deploy credentials, or production admin rights.
- [ ] Artifacts are built outside production with digests, SBOMs, signatures, and provenance.
- [ ] Security gates verify artifacts and evidence before promotion/deployment.
- [ ] Deployment agents accept verified digests and hold permissions strictly for assigned services/environments.
- [ ] Production does not check out source, install dependencies, or run build/test scripts from pipelines.
- [ ] Audits link runners, hosts, jobs, commits, artifact digests, approvals, and deployments.
- [ ] Procedures exist for runner/host misuse along with boundary verification drills.

If an item fails, document the host/runner, job type, involved permissions and network paths, reachable data/credentials, owner, and remediation plan. Prioritize eliminating paths allowing PR code or untrusted dependencies to run on machines with production privileges.

## Conclusion

Production machines must serve released workloads; build environments must execute code in isolated zones with restricted privileges and networking. Never place build runners for untrusted code on production hosts or nodes, never rely on plain containers to protect hosts holding real data, and never grant production credentials to build jobs. Build artifacts on dedicated runners, verify digests, signatures, provenance, and security gates, and use narrowly privileged deployment agents to deliver exact artifacts to target environments. This separation minimizes the chance that a compromised pull request, dependency, or runner turns into control over production systems.
