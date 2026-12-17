# Risk of Secret Theft from Code Executed in a Job

A CI/CD job may need to read source code, install dependencies, run tests, compile, or package software. These operations frequently execute code controlled by the repository, contributors, or external providers. If the job is simultaneously granted secrets, tokens, or internal service access, malicious code can use the job's legitimate permissions to read and exfiltrate secrets.

This is a critical risk in **DEVSECOPS_PIPELINE_SECURITY** because pipelines connect source code to registries, cloud systems, and deployment environments. The threat model must consider how code enters the job, when secrets are supplied, the permissions of the job execution identity, network reachability, and where outputs are stored. The goal is to prevent unvetted code from reaching secrets, reduce blast radius if a job is compromised, and promptly detect anomalous credential usage.

## 1. Identifying assets to protect

Secrets are not just passwords. In a pipeline, sensitive assets typically include:

| Asset | Examples | Impact if compromised |
|---|---|---|
| Source control tokens | Repository read/write tokens, release creation tokens | Reading private code, modifying workflows, creating tags, or publishing unauthorized changes |
| Cloud credentials | Access keys, workload tokens, service authentication credentials | Accessing storage, compute, databases, or cloud resources beyond build scope |
| Signing keys | Package, container image, or artifact signing keys | Creating forged signatures making malicious artifacts appear legitimately released |
| Registry credentials | Package or image publish tokens | Pushing substituted packages to registries and impacting downstream consumers |
| Environment secrets | Database passwords, API keys, certificates | Accessing staging or production systems |
| Internal data | Private source, configurations, logs, artifacts, and deployment metadata | Exposing architecture details, proprietary code, or operational data |
| Job identity and permissions | GITHUB_TOKEN, OIDC identity, service accounts | Using pipeline permissions to perform actions outside the intended purpose |

In addition to secret values, **pipeline availability and integrity** must be protected. Attackers can delete artifacts, alter releases, manipulate check results, or disrupt deployments to conceal credential theft.

## 2. Identifying actors and trust assumptions

Do not assume only outsiders can craft dangerous inputs. Common actors or threat sources include:

- **Contributors from forks:** can control code, tests, branch names, pull request titles, and parts of configuration in their branch.
- **Compromised internal contributors:** attackers can submit pull requests or alter branches using a legitimate account's permissions.
- **Compromised third-party dependencies or actions:** code downloaded during build can execute in the same job as secrets.
- **Users with workflow edit rights:** can change triggers, job permissions, where secrets are injected, or artifact upload steps.
- **Trojanized application or test code:** a malicious change can wait until tests, builds, or post-processing scripts run before attempting to read the environment.
- **Compromised runners or build tools:** other processes in the execution environment can observe workspaces, environment variables, temporary files, or available credentials.

Assumptions that must be explicitly stated in the threat model:

1. Any code running from an unvetted pull request can perform arbitrary actions within the limits of the job's permissions.
2. Dependencies, actions, and externally downloaded scripts are executable inputs unless verification and controls are in place.
3. Secrets injected into a process's environment can be read by that process. Masking values in logs does not prevent reading or exfiltrating secrets through other channels.
4. Shared runners can retain state or data from previous jobs if not properly cleaned and isolated.
5. Token and workload identity permissions can be abused for as long as the credential remains valid.

## 3. Describing data flows and trust boundaries

A typical flow starts at a pull request or push event, passes through the CI system control plane to the runner, and then accesses a secret store or external services. The runner executes code, producing logs and artifacts; these outputs may be uploaded to registries or passed to other jobs.

~~~mermaid
flowchart LR
    A["Contributor / Pull request"] --> B["Repository and workflow"]
    B --> C["CI control plane"]
    C --> D["Runner / Job"]
    E["Dependencies and actions"] --> D
    F["Secret store / Token"] --> D
    D --> G["Logs / Cache / Artifacts"]
    D --> H["External network / APIs"]
    G --> I["Registry / Next job"]
    D --> J["Audit and telemetry"]
~~~

Boundaries requiring evaluation:

| Boundary | Threat question | Primary controls |
|---|---|---|
| Contributor → repository | Who can introduce code or modify workflows? | Reviews, branch protection, CODEOWNERS, and bypass permission controls |
| Event → workflow | Which events run which workflows, with which configuration revision? | Explicit triggers, separating PR and release workflows, condition checks |
| Workflow → runner | What tokens, secrets, OS privileges, and network access does the job receive? | Least privilege, isolated runners, environment protection |
| Dependency/action → job | Can third-party code execute inside the job? | Pin revisions, verify sources, allowlists, and controlled updates |
| Secret store → job | Which jobs can retrieve secrets and for how long? | Narrow secret scope, short-lived credentials, OIDC claim policies |
| Runner → outputs | Can running code write secrets into logs, caches, or artifacts? | Keep secrets out of outputs, upload controls, artifact authorization |
| Runner → network | Which endpoints can the job send data to? | Egress policies, controlled proxies, allowlists where appropriate |

The most critical boundary is usually where untrusted code executes in a job holding secrets. However, simply separating jobs is insufficient if the untrusted job still uses stateful runners, shared caches, or internal networks with broad permissions.

## 4. Typical attack chain

An attack chain can unfold across the following steps:

1. An attacker submits a pull request or acts so that a malicious dependency/action is introduced into the build process.
2. The workflow checks out code and runs tests, build scripts, package install hooks, or third-party actions.
3. The job is issued secrets as environment variables, configuration files, tokens, or credentials retrievable via the job's identity.
4. Malicious code reads secret values or requests tokens using the workload identity's permissions.
5. Malicious code attempts to exfiltrate data via network, logs, artifacts, caches, or a service the job is allowed to write to.
6. The attacker uses the credentials to read data, modify repositories, publish packages, access cloud resources, or alter deployment environments.

~~~mermaid
flowchart TD
    A["Unvetted code enters job"] --> B["Job executes tests / build / dependencies"]
    B --> C{"Does job hold secrets or sensitive permissions?"}
    C -->|No| D["Blast radius is limited"]
    C -->|Yes| E["Malicious code reads secrets or obtains tokens"]
    E --> F["Exfiltrates data via network, logs, cache, or artifacts"]
    F --> G["Abuses credentials in other systems"]
    G --> H["Reads data / modifies code / publishes / deploys"]
~~~

This is a generalized model to identify control points. An actual attack may skip certain steps, use temporary credentials, or exploit runner permissions instead of stealing a static secret.

## 5. Analysis using STRIDE

STRIDE helps teams examine multiple impact types rather than focusing solely on secret reading.

| Category | Pipeline manifestation | Questions to ask |
|---|---|---|
| Spoofing | Workflow or runner impersonates a builder; token or identity used by another process | Does the token-receiving service verify issuer, audience, subject, and repository? |
| Tampering | Altering workflows, caches, artifacts, logs, or packages post-build | Are digests, signatures, and write permissions verified? |
| Repudiation | Unable to determine which job, actor, or revision accessed a secret | Do logs link event, commit, workflow, job, and identity? |
| Information Disclosure | Secrets read and transmitted via logs, network, artifacts, or caches | Which jobs see secrets? How are egress and uploads controlled? |
| Denial of Service | Job consumes runners, deletes artifacts, or breaks pipelines | Are quotas, permission limits, and recovery mechanisms in place? |
| Elevation of Privilege | Read token used to obtain write token or cloud access | Are permissions separated per job and audience/scope restricted? |

For this topic, Information Disclosure and Elevation of Privilege generally carry high priority, yet Tampering can also cause severe consequences if credentials are used to substitute artifacts or workflows.

## 6. Scenario-based risk assessment

A simple matrix can be used to order remediation. The levels below are qualitative examples; teams need to adjust them based on asset value, exploitability, exposure, and detectability in the actual environment.

| Scenario | Likelihood | Impact | Initial priority |
|---|---|---|---|
| Unvetted pull request runs in a job with repository write token | High if workflow grants broad permissions | Altering code, workflows, or releases | Very high |
| Dependency with install hooks runs while secrets are present | Medium to high depending on supply chain | Exposure of tokens, keys, or cloud credentials | Very high |
| Test job writes secrets into logs or artifacts | Medium | Secrets persist long-term in storage systems | High |
| Shared runner exposes files or credentials across jobs | Depends on runner configuration | Stealing data and permissions of subsequent jobs | High |
| OIDC trust policy allows overly broad repositories/branches/workflows | Depends on identity provider configuration | Obtaining out-of-scope cloud credentials | Very high |
| Untrusted job has broad outbound network access | Common if no egress policy exists | Exfiltrating data to external endpoints | High |

Assessments should not rely on scores alone. A secret with package publish or production access rights may need immediate handling even when exploit likelihood is rated low. Document the rating rationale and supporting evidence so operators can review it.

## 7. Designing preventive controls

### 7.1. Do not issue secrets to jobs running unvetted code

Pull request validation workflows should run with minimal read permissions and receive no release secrets. Do not pass signing keys, publish tokens, cloud credentials, or live environment passwords into jobs running code from forks or unreviewed sources.

In GitHub Actions, distinguish events carefully. Pull requests from forks typically have restricted permissions and do not receive repository secrets by default, yet you should not rely on that default as the sole measure. Pull requests from branches in the same repository may have access to secrets depending on configuration; therefore, actively avoid referencing secrets in validation workflows. In particular, do not use `pull_request_target` to check out and run code from a pull request in a privileged context.

### 7.2. Separate jobs by function and identity

Separate at least these roles:

- **Testing:** reads source and runs tests; holds no publish or deploy permissions.
- **Build and packaging:** runs in a controlled builder, writing artifacts to a designated storage location.
- **Publish:** writes packages or releases only when commits and policies satisfy conditions.
- **Deploy:** uses a dedicated identity, affecting only approved environments.

Do not pass credentials through outputs, caches, or regular artifacts. If a later job needs a credential, have that job retrieve it from a secret manager or identity provider under its own identity and conditions.

### 7.3. Prefer short-lived credentials and workload identity

Replace long-lived cloud keys stored in repositories with OIDC federation or workload identity mechanisms where supported by the platform. Jobs receive short-lived identity tokens, and the cloud provider checks claims before granting permissions.

Identity provider trust policies should restrict at least:

- Issuer and audience matching the CI/CD system.
- Exact repository or project.
- Allowed branches or tags.
- Allowed workflows or environments where the platform provides corresponding claims.
- Short token lifetimes and cloud permissions strictly sufficient for the required operation.

OIDC is not automatically secure. If a trust policy allows any repository or any branch in the organization, an untrusted job can still obtain a broadly privileged identity. Inspect actual claims and configure conditions on the token-receiving service side.

### 7.4. Isolate runners and restrict networks

Prefer ephemeral runners created clean for each job. Separate runners processing public pull requests from runners holding secrets or internal network access. Do not allow untrusted jobs access to the Docker socket, administrative accounts, or host credential files without an evaluated need.

Restrict outbound network access for runners as needed: dependency registries, test services, and required CI/CD endpoints. Where complete allowlists are infeasible, focus on DNS/proxy controls, logging anomalous connections, and protecting endpoints that receive sensitive data.

### 7.5. Protect dependencies, actions, and workflows

Pin third-party actions by full commit SHA; lock dependencies with lockfiles; use approved registries; verify checksums or signatures when available. Review changes in workflows, build scripts, Dockerfiles, manifest files, and permission configs via appropriate owners. Pinning versions must be paired with an update process so vulnerable code is not retained indefinitely.

## 8. Example separating test and deploy jobs

The example below illustrates a GitHub Actions structure. Replace action placeholders with reviewed full commit SHAs, configure environment protection, and align the OIDC trust policy with the actual repository. Invoked scripts must be inspected and must not be assumed safe merely because they reside in the repository.

~~~yaml
name: verify-and-deploy

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without release secrets
        run: ./ci/test.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/request-identity.sh
      - name: Verify artifact provenance and deploy
        run: ./ci/verify-and-deploy.sh
~~~

Protective aspects in the example:

- The `test` job declares no secrets and only holds source read permissions. Test code still executes on the runner, so the runner must be isolated.
- The `deploy` job only runs after `test` succeeds and when the event is a push to the `main` branch.
- The `production` environment must be configured with allowed branches and risk-appropriate approvals.
- The `id-token: write` permission is granted only to the `deploy` job. The cloud side must verify token claims before granting access.
- The deploy script must fetch the exact built artifact, verifying digest and provenance before deploying. Do not download a fresh package by mutable tag.
- In real systems, separate build/publish/deploy further if they have distinct owners, runners, or permissions.

Branch conditions in YAML do not replace branch protection. If workflows or scripts can be modified without review, attackers can alter the control conditions as well. Protect workflows with repository-level reviews and policies.

## 9. Detecting secret theft

Prevention must be paired with detection capability. Logs and alerts should help identify which job accessed credentials, where credentials were used, and whether subsequent anomalous behavior occurred.

Signals to monitor:

- Jobs running from forks or unprotected branches requesting write permissions, secrets, or OIDC tokens.
- Unusual changes in workflow triggers, permissions, secret references, environments, or runner labels.
- A validation job making outbound connections to domains or addresses outside normal usage lists.
- Tokens used from IPs, geographic regions, user agents, or times differing from normal pipeline operations.
- Build credentials appearing in unrelated API operations, such as modifying repositories, creating releases, or accessing storage.
- Logs, artifacts, or caches showing signs of containing secret strings or sensitive config files.
- Runners exhibiting processes, executables, network connections, or system changes outside baseline.

Telemetry should link event ID, repository, commit SHA, workflow revision, job ID, runner identity, token identity, timestamp, and target action. Do not write raw secret values into logs for investigation; log identifying metadata and access outcomes using safe platform mechanisms.

Secret scanning can detect some credentials committed or written to artifacts, but does not catch every way malware uses tokens in memory or exfiltrates data over the network. Combine audit logs from the CI/CD system, cloud identity, registry, network, and runners.

## 10. Responding when secret theft is suspected

When there are signs a job has read or exposed secrets, operations teams should:

1. **Contain the job and release flow:** pause affected workflows or runners, prevent new jobs from receiving credentials, and preserve investigative details.
2. **Revoke credentials:** revoke tokens, rotate keys, invalidate sessions or trust bindings at risk of abuse. If using OIDC, review and temporarily tighten trust policies as needed.
3. **Determine scope:** trace accessed jobs, commits, workflows, runners, secret scopes, API calls, artifacts, registries, and environments.
4. **Preserve evidence:** capture audit logs, workflow revisions, runner image metadata, network telemetry, artifact digests, and related approvals. Avoid wiping runners before collecting necessary data.
5. **Assess consequences:** inspect repositories, packages, cloud resources, and deployment environments for unauthorized modifications.
6. **Recover with verification:** regenerate credentials from trusted sources, clean or replace runners, fix workflows and trust policies, and rebuild artifacts from verified commits.
7. **Post-recovery monitoring:** monitor usage of new credentials, verify deployed digests, and close exploited access paths.

Do not simply delete secrets from logs or file history and consider the incident closed. If a credential was ever readable, assume it could have been copied and revoke or rotate it according to its permission scope.

## 11. Job threat model checklist

Before granting secrets or sensitive permissions to a job, answer:

- [ ] What event triggers the job? Who can control the event's data?
- [ ] Which workflow and revision are executed? Who can modify that workflow?
- [ ] Does the job run code from pull requests, dependencies, actions, or external scripts?
- [ ] Does the job truly need the secret? Can it be replaced with mock data or short-lived credentials?
- [ ] Are secrets scoped at the job or environment level? Can scope and lifetime be narrowed?
- [ ] What permissions does the token hold? Can read, artifact write, and deploy permissions be separated?
- [ ] Does the OIDC trust policy verify the exact repository, branch, workflow, and environment?
- [ ] Is the runner clean, isolated, and free of shared state with jobs of different trust tiers?
- [ ] Which networks, logs, caches, artifacts, or services can the job access?
- [ ] Does telemetry exist to detect anomalous credential access and usage?
- [ ] Are procedures in place to revoke, rotate, investigate, and rebuild upon suspected exposure?

## Conclusion

The risk of secret theft arises when executed code can access secrets or identities holding privileges beyond the job's needs. The threat model must connect code sources, events, workflows, runners, secret stores, networks, and output storage locations to reveal credential paths clearly. Effective risk reduction withholds secrets from jobs running unvetted code, separates privileges by function, uses isolated runners, prefers short-lived credentials, restricts networks, and verifies identities on the token-receiving service side. Audit logs and credential revocation procedures support detection, containment, and recovery when preventive layers fall short.
