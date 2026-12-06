# Provisioning Properly Scoped Credentials to CI/CD Runners

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a CI/CD runner is the machine or execution environment running jobs such as building, testing, packaging artifacts, security scanning, and deploying applications. Runners need identities and access permissions to perform their work, yet each job should receive only the credentials needed for its specific service, environment, and action.

If runners share a broad administrative account, a compromised build job could read production secrets, modify infrastructure, or publish unauthorized artifacts. If long-lived credentials are stored in environment variables or config files, they can leak through logs, caches, artifacts, process dumps, or untrusted workflows. Provisioning runner credentials is therefore a problem of identity, permission scope, lifetime, issuance source, and trust boundaries.

This lesson explains how to use workload identity and OIDC to issue short-lived credentials, fetch secrets from a secret manager, separate build/test/deploy permissions, protect runners from untrusted pull requests, and revoke access once jobs complete. The goal is for runners to perform assigned work without becoming accounts with system-wide access.

After this lesson, learners will be able to:

- Distinguish runner identity, user identity, secrets, and access tokens.
- Identify trust boundaries of hosted runners, self-hosted runners, and ephemeral runners.
- Use OIDC/workload identity federation to exchange job tokens for short-lived credentials.
- Scope permissions by repository, branch, tag, environment, service, and action.
- Fetch secrets just-in-time from a secret manager and prevent leaks through logs or artifacts.
- Separate build, publish, and deploy identities; control jobs from pull requests/forks.
- Design credential rotation, revocation, auditing, and incident response.

## 1. A runner is a principal that must be governed

A runner is an environment executing code specified by a pipeline. That code can originate from repositories, dependencies, build scripts, actions/plugins, container images, or deployment commands. Because runners execute code, any code allowed to run inside a job can interact with every credential accessible to that job.

Distinguish the following concepts:

| Concept | Meaning | Examples |
|---|---|---|
| Runner | Job execution environment | Hosted runner, self-hosted runner, ephemeral VM |
| Principal/identity | Identity systems use to authenticate requests | Job workload identity or service account |
| Credential | Proof used to verify identity or authorization | OIDC token, access token, certificate |
| Secret | Sensitive value needed by a job | Signing key, API key, database password |
| Permission/policy | Scope of actions an identity may perform | Push images only to a single repository |
| Trust policy | Conditions under which an identity exchanges for permissions | Only jobs from an allowed repo and environment |

Runners should not inherit the personal identity of the workflow author. Use workload identities traceable to the job, repository, revision, and environment. This keeps human user permissions separate from automation permissions.

## 2. Identifying runner trust boundaries

Each runner type carries different risks. Selecting a runner requires considering what code runs on it, what data it accesses, and how runners are reused.

| Runner type | Characteristics | Key controls |
|---|---|---|
| Shared hosted runner | Provider manages infrastructure and typically creates per-job environments | Check isolation, token permissions, and artifact/cache storage |
| Long-lived self-hosted runner | Organization manages machines; may reuse workspaces | Job isolation, workspace cleanup, OS patching, and network protection |
| Ephemeral runner | Created for one job or run, then destroyed | No disk/credential reuse; verify teardown |
| Container runner | Jobs run in containers on a host or cluster | Containers do not provide absolute security boundaries alone; control host and sockets |
| Production-privileged runner | Can deploy or modify live environments | Accept only trusted jobs, dedicated identities, approvals, and audit |

A self-hosted runner must never run untrusted jobs alongside production-privileged jobs. If a prior job leaves files, processes, Docker sockets, credential caches, or accessible workspaces behind, the next job may inherit that state.

Ephemeral runners reduce cross-job residual risk, but they do not replace least privilege. While a job is running, malicious code can still use any credential granted to that job. Therefore, reduce permissions, shorten credential lifetimes, and restrict network access.

## 3. Designing separate identities per job function

Do not use a single identity for the entire pipeline when stages have different purposes and trust levels.

A common separation model:

- **Build identity:** reads source and dependencies, writes artifacts to a staging or build area.
- **Test identity:** accesses fixtures and test services, with no production permissions.
- **Publish identity:** pushes verified artifacts to release registries or signs provenance.
- **Deploy staging identity:** updates staging workloads and reads staging secrets.
- **Deploy production identity:** deploys only approved services/environments.
- **Infrastructure identity:** modifies infrastructure resources within designated modules or accounts.

Each identity should have an owner, purpose, policy, and lifetime. If a job only needs to pull images from a registry, do not grant image deletion or registry administration rights. If a job only updates a single Deployment in a specific namespace, do not grant `cluster-admin`.

Separate identities also enable precise revocation. When a build job is compromised, the organization can revoke the build identity without rotating all production deployment access.

## 4. Preferring workload identity and OIDC federation

Workload identity enables a job to prove the identity of the running workload itself. With OIDC federation, the CI platform issues a token containing claims describing the job or workflow; the cloud provider or target service validates that token against a trust policy and issues short-lived credentials.

General flow:

~~~mermaid
sequenceDiagram
    participant J as CI/CD Job
    participant I as CI OIDC Issuer
    participant C as Cloud/Secret Provider
    participant R as Resource
    J->>I: Request OIDC token
    I-->>J: Token with issuer, audience, subject, and claims
    J->>C: Exchange token under trust policy
    C->>C: Verify signature, issuer, audience, and subject
    C-->>J: Short-lived credentials with scoped role
    J->>R: Call API within permission scope
    R-->>J: Result per policy
~~~

A CI OIDC token does not automatically confer cloud access. It is identity evidence for the target service to decide whether to trust that job. Trust policies should validate critical claims such as:

- **Issuer:** token was issued by a trusted CI provider.
- **Audience:** token was minted for the intended receiving service, preventing cross-service misuse.
- **Subject:** identifies repository, branch, tag, environment, or workflow per provider capabilities.
- **Repository/organization:** restricts which code sources may request the identity.
- **Environment:** production deployments exchange tokens only when running inside a protected environment.
- **Workflow/ref:** only approved workflows or revisions receive permissions.

Claim names and subject syntax vary by provider. Inspect actual token claims and trust provider documentation before authoring policies. Avoid broad organization-wide wildcards when only a single repository needs access.

## 5. Using short-lived credentials instead of long-lived keys

Short-lived credentials have bounded lifetimes and are typically scoped to a job session. Upon expiration, credentials stop working; the job must obtain a new session under policy if still permitted.

Benefits:

- Reduces the window of abuse if credentials leak.
- Eliminates storing static access keys in CI secret stores.
- Binds sessions to specific jobs, roles, environments, and timestamps.
- Supports revocation or blocking re-issuance at the trust policy layer.
- Improves auditing by showing exactly which job received credentials.

Short-lived credentials can still be stolen and used while valid. Set TTLs just long enough for the task, restrict scope, and avoid printing tokens to logs. Do not grant multi-hour TTLs for short jobs simply to avoid refresh logic.

If a platform lacks federation support, static credentials may serve as a transitional measure. Store them in a secret manager, restrict permissions, schedule rotation, monitor usage, and plan their removal. Never store access keys in repositories, Docker images, scripts, or artifact files.

## 6. Scoping permissions by resource, action, and environment

Least privilege means an identity holds only the minimum permissions necessary to perform its task. Permissions should be constrained across three dimensions:

1. **Resource:** specific service, repository, namespace, cluster, account, bucket, or secret.
2. **Action:** read, write, deploy, restart, publish, sign, delete, or administer.
3. **Environment:** development, test, staging, or production.

For example:

| Job | Resource | Appropriate permissions |
|---|---|---|
| Build | Source repository and dependency registry | Read source/dependencies |
| Publish image | Specific image repository | Push tags/digests; no repository deletion |
| Deploy staging | Staging namespace of one service | Update workloads and read staging secrets |
| Deploy production | Production namespace of designated service | Update workloads after approval |
| Cleanup preview | PR-scoped preview resources | Delete resources matching label/owner |

Avoid wildcard permissions such as account-wide, cluster-wide, or registry-wide administration when unnecessary. Separate delete permissions from routine update permissions. Permissions to create or modify IAM policies belong to a dedicated workflow, never attached by default to a deploy identity.

When platforms support tag-based, session-attribute, or namespace conditions, use them to bind resources to services and environments. Policies should be tested against both allowed and denied cases.

## 7. Separating build, test, publish, and deploy permissions

CI/CD stages operate at different trust levels. Build jobs typically execute many scripts and third-party dependencies; deploy jobs directly mutate environments. If all share a single token, a compromise during build becomes production-altering access.

A permission chain can be designed as follows:

~~~mermaid
flowchart LR
    A["Build identity<br/>Read source"] --> B["Artifact + digest"]
    B --> C["Test/scan identity<br/>Read artifact"]
    C --> D{"Quality gates pass?"}
    D -->|No| X["Stop pipeline"]
    D -->|Yes| E["Publish/sign identity"]
    E --> F["Immutable release artifact"]
    F --> G["Approval environment"]
    G --> H["Deploy identity<br/>Target environment only"]
    H --> I["Verify deployment"]
~~~

Core principles:

- Build jobs do not need production deployment permissions.
- Test jobs do not need production secrets.
- Publish identities write only to designated artifact repositories.
- Deploy identities access only their target environment.
- The same artifact digest is promoted across environments.
- Approvals bind to release ID, digest, and environment.
- Artifact signing permissions should be separated from source modification or deployment permissions when assurance requirements demand it.

Do not rebuild artifacts in the production stage if the goal is releasing the exact verified package. Pass the immutable artifact with digest and provenance so the deploy identity only needs read access to that artifact.

## 8. Fetching secrets from a secret manager just-in-time

A secret manager stores and governs access to sensitive values. Runners should authenticate to the secret manager using workload identity and retrieve only the needed secrets right before execution.

An appropriate workflow:

1. Job authenticates its workload identity.
2. Secret manager checks issuer, subject, audience, and policy.
3. Job requests secrets by specific name or path.
4. Secret manager verifies read authorization for that identity.
5. Secrets are issued short-lived or delivered via controlled mount/injection.
6. Job uses secrets without printing values to logs.
7. Upon job completion, temporary credentials and files are wiped or expire.

Organize secret paths by service and environment, for example:

~~~text
/ci/checkout-api/staging/registry-publish
/ci/checkout-api/staging/deploy
/ci/checkout-api/production/deploy
~~~

These paths illustrate organization. Each identity should read only its required path. Never hand out a single secret bundle containing all organizational credentials to every runner.

If secrets are injected as environment variables, any child process inside the job may read them. For highly sensitive secrets, consider permission-restricted file mounts, helper processes, or direct secret manager API calls. Regardless of method, ensure secrets are never copied into artifacts, caches, test reports, or crash dumps.

## 9. Protecting secrets from logs, artifacts, and caches

Secrets can leak even without being committed to source. Common leak vectors include:

- Debug commands dumping the full environment.
- Shell tracing printing variable values.
- Error messages containing URLs with embedded tokens or Authorization headers.
- Test failures attaching sensitive request/response payloads.
- Artifacts or caches storing rendered configuration files containing secrets.
- Process dumps or leftover workspace files.
- Untrusted build scripts reading environment variables.
- Secrets passed via command-line arguments appearing in process listings.

Mitigations:

- Disable shell tracing in steps handling secrets.
- Never run commands that dump the entire environment.
- Redact headers, tokens, and secrets in logs.
- Avoid passing secrets as command-line arguments when safer delivery exists.
- Never embed secrets into build artifacts or Docker layers.
- Never cache directories holding credentials or rendered config files.
- Remove temporary files via cleanup handlers and use isolated workspaces.
- Inspect test reports, crash dumps, and artifacts before persisting them.
- Apply secret scanning to repositories and artifacts where appropriate.

CI log masking is a supplementary layer, not an absolute guarantee. If a secret is transformed, encoded, split, or appears in another format, masking may fail to detect it. The safest control is preventing unnecessary jobs from accessing secrets altogether.

## 10. Pull requests from forks and untrusted code

Pull requests from forks or external contributors may contain workflows, build scripts, or dependencies controlled by the submitter. If such a job receives secrets or runs on a self-hosted runner with production access, untrusted code can steal credentials or compromise infrastructure.

Establish clear trust boundaries:

- Jobs validating untrusted pull requests do not receive production secrets.
- Do not issue OIDC subjects for arbitrary branches/refs when trust policies should trust only protected branches.
- Separate runner pools for untrusted code versus trusted release workflows.
- Never run untrusted jobs on self-hosted runners with access to sensitive internal networks.
- Never share workspaces, credential-bearing caches, or persistent disks between untrusted and trusted jobs.
- Require merging into protected branches and approvals before running deploy jobs.
- Restrict default workflow token permissions.
- Verify provenance and pin versions of actions/plugins/dependencies used.

A pipeline can run linting/tests on forks with read-only permissions, then run publish or deploy jobs with workload identities only once merged into a protected branch. Avoid triggers running in a high-trust context that check out and execute untrusted PR scripts while exposing secrets.

## 11. Self-hosted runners and execution environment isolation

Self-hosted runners allow access to internal networks, hardware, or tools unavailable on hosted runners. However, long-lived runners can retain state between jobs.

Required controls:

- Use separate runner groups by trust level and environment.
- Provision ephemeral runners for privileged jobs if supported by the platform.
- Never run untrusted jobs on production runners.
- Run jobs under unprivileged users; do not grant host administrative rights by default.
- Do not mount the Docker socket or broad host filesystems unless strictly required.
- Regularly patch the OS, runner agent, and dependencies.
- Wipe workspaces, temp files, and credential caches after every job.
- Restrict outbound network connectivity to what is required.
- Monitor runner registration tokens and revoke stale tokens.
- Destroy compromised runners rather than merely cleaning workspaces.

Containers do not guarantee isolation if sharing the host kernel, running in privileged mode, or mounting administrative sockets. For untrusted jobs, evaluate the actual isolation boundaries of the underlying infrastructure.

## 12. Protecting environments and production approvals

Production typically requires stricter policies than staging. Workflows can enforce approval before a job receives its deploy identity or before production secrets are issued.

A sound design:

- Production environments are protected by required reviewers or approval policies.
- Deploy identities are issued only when a job is bound to a valid environment.
- Trust policies constrain repository, protected ref, and environment.
- Change windows and release policies are verified before granting access.
- Approvals bind to the artifact digest and execution plan.
- Every production change logs actor, timestamp, and deployment ID.
- Emergency access has time bounds, rationale, and separate auditing.

Issue production credentials as late as possible: after building, testing, scanning, and approval complete. Jobs that do not need production credentials should have no ability to request or read them.

Approval does not make a malicious workflow safe if approvers cannot inspect the change scope. Approval details must include service, environment, digest, granted permissions, and planned actions.

## 13. Rotation, expiry, and revocation

Credentials require a lifecycle. For short-lived credentials, expiry is typically enforced by the provider; for static secrets, the organization must maintain rotation and revocation plans.

| Activity | When performed | Objective |
|---|---|---|
| Issue | When a job needs resource access | Grant credentials with right scope and TTL |
| Refresh | When a valid job must continue as token nears expiry | Issue new session under the same trust policy |
| Expire | When TTL ends | Credentials are no longer accepted |
| Rotate | Scheduled or after personnel/system changes | Replace static secrets with new values |
| Revoke | Upon suspected leak or retired identity | Invalidate credentials or block new issuance |
| Review | Periodic | Remove excess permissions and unused identities |

When a credential leak is detected:

1. Identify potentially affected identities, resources, and timeframes.
2. Revoke tokens/secrets or disable the associated trust policy.
3. Inspect audit logs for actions taken.
4. Identify jobs, runners, artifacts, caches, or logs that may contain the credential.
5. Isolate runners if host compromise is suspected.
6. Rotate related secrets and inspect dependent credentials.
7. Verify old permissions no longer work.
8. Record the incident and strengthen policies.

Removing a secret from CI settings does not automatically revoke already-issued tokens or copies already exfiltrated. Revoke at the issuing system and verify actual access.

## 14. Auditing and observability of credential issuance

Every credential issuance or usage must be traceable to a job and resource. Audit logs should capture:

- Identity or role used.
- Repository, workflow, ref, and environment.
- Verified issuer, audience, and subject.
- Accessed resources and actions.
- Issuance timestamp, TTL, and expiration timestamp.
- Allow/deny decision and reason.
- Job ID, runner ID, and deployment ID if applicable.
- Related policy changes or secret access events.

Never write token or secret values into audit logs. Log fingerprints or session IDs if supported and safe against credential replay.

Useful metrics:

| Metric | Meaning |
|---|---|
| Credential issuance count | Number of credential sessions issued per job/environment |
| Denied federation requests | Tokens failing trust policies |
| Long-lived secret usage | Frequency of remaining static credential usage |
| Expired token failures | Jobs failing due to TTL or refresh issues |
| Privileged role usage | Frequency of high-privilege identity invocations |
| Secret access by path | Which secret paths were accessed and by which identity |
| Unused identities/permissions | Stale permissions or identities no longer used |

If a job unexpectedly requests production secrets or admin roles, policies should deny it and alert. Monitoring should detect anomalous authorized activity too, not just denied requests.

## 15. Example: Checkout API deployment pipeline with OIDC

A pipeline deploys Checkout API to staging and production. The build job reads only source; the publish job pushes images to the registry; deploy jobs exchange OIDC tokens for permission to update the exact target namespace.

~~~yaml
name: checkout-release

permissions:
  contents: read
  id-token: write

jobs:
  build:
    runs-on: ephemeral-build-runner
    permissions:
      contents: read
    steps:
      - name: Checkout source
        run: checkout-source
      - name: Build and test
        run: build-and-test
      - name: Export artifact digest
        run: write-release-digest

  publish:
    needs: build
    runs-on: ephemeral-publish-runner
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Exchange OIDC identity
        run: exchange-oidc-for-registry-session
      - name: Publish immutable image
        run: publish-image-by-digest

  deploy-staging:
    needs: publish
    environment: staging
    runs-on: ephemeral-deploy-runner
    permissions:
      id-token: write
    steps:
      - name: Exchange OIDC identity
        run: exchange-oidc-for-staging-session
      - name: Deploy approved digest
        run: deploy-checkout-api-to-staging

  deploy-production:
    needs: deploy-staging
    environment: production
    runs-on: ephemeral-deploy-runner
    permissions:
      id-token: write
    steps:
      - name: Exchange OIDC identity
        run: exchange-oidc-for-production-session
      - name: Deploy approved digest
        run: deploy-checkout-api-to-production
~~~

This workflow is illustrative, not a file runnable directly on a specific CI provider. Runner names and commands represent roles only. Production implementations should use actual provider syntax, version-pinned actions, and trust policies validating specific claims.

The production trust policy should accept only jobs from the designated repository, protected ref, and environment. The production deploy identity holds permission to update Checkout API workloads in the production namespace and read necessary secret paths. It does not need cloud account admin rights, IAM modification access, or direct database access unless required by the deployment process.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using one admin access key for all jobs | One compromised job threatens the entire system | Separate identities by job and environment |
| Storing long-lived credentials in repositories | Secrets leak via commits or forks | OIDC federation and secret managers |
| Trusting OIDC via organization-wide wildcards | Unexpected repositories or branches gain access | Constrain issuer, audience, subject, ref, and environment |
| Granting production secrets to fork PRs | Untrusted code can exfiltrate secrets | Run fork jobs read-only without secrets |
| Reusing self-hosted runners across trust levels | Subsequent jobs may read leftover state | Ephemeral runners and separate runner groups |
| Granting `cluster-admin` to deploy jobs | One pipeline flaw can take over the cluster | Namespace/resource/action scoped RBAC |
| Setting overly long token TTLs | Extends window of credential abuse | Tight TTLs with policy-based refresh |
| Only deleting secrets from CI settings | Already-issued credentials or copies stay valid | Revoke at issuer/provider and audit |
| Passing secrets via command line or artifacts | Leaks via process listings, logs, or stored files | Controlled secret injection and redaction |
| Relying on log masking as sole defense | Transformed secrets can bypass masking | Prevent unnecessary jobs from accessing secrets |
| Failing to audit secret access | Hard to investigate credential abuse | Log identity, resource, action, and job ID |
| Sharing build and deploy identities | Build scripts can hijack production permissions | Separate permissions and promote immutable artifacts |

## 17. Checklist for provisioning CI/CD runner credentials

### Identity and trust

- [ ] Each job has an identity tailored to its purpose.
- [ ] Trust policies validate issuer, audience, and subject.
- [ ] Repository, ref, workflow, and environment are constrained.
- [ ] OIDC tokens are not treated as automatic access grants.
- [ ] Credentials carry short TTLs and are issued on demand.

### Least privilege

- [ ] Permissions are scoped by resource, action, and environment.
- [ ] Build, test, publish, staging deploy, and production deploy are separated.
- [ ] Deploy identities hold no unnecessary broad admin privileges.
- [ ] Delete, IAM, and secret administration permissions are segregated.
- [ ] Artifact digests promote across environments without rebuilding.

### Runners and secrets

- [ ] Untrusted PRs/forks never receive production secrets.
- [ ] Self-hosted runners are partitioned by trust level.
- [ ] Privileged runners use ephemeral environments where appropriate.
- [ ] Secrets are retrieved from a secret manager just-in-time.
- [ ] Secrets never appear in logs, artifacts, caches, or process arguments.
- [ ] Workspaces and credential caches are cleared after jobs.

### Production and operations

- [ ] Production environments require approvals and protected refs.
- [ ] Approvals bind to release ID, digest, and execution plan.
- [ ] Rotation, expiry, and revocation procedures exist.
- [ ] Audit logs trace job, identity, resource, and action.
- [ ] Alerts fire when jobs request anomalous permissions.
- [ ] Credential leak response and runner isolation have been drilled.

## 18. Conclusion

CI/CD runners require identities to access source, registries, secret managers, and deployment environments. Those identities must represent specific workloads, rely on explicit trust policies, and hold only the permissions needed for the active job. OIDC federation and workload identity reduce reliance on long-lived keys; short-lived credentials, secret managers, and separated identities limit blast radius when a job or runner is compromised.

Security depends on more than secret storage alone. Control what code runs on runners, which claims are trusted, which resources and actions are permitted, when production credentials are issued, and how access is revoked and traced. When each job receives only properly scoped, timely credentials, pipelines can automate delivery while maintaining firm security boundaries.
