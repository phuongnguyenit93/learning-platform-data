# Development boundary: defining the boundaries of the development environment

The **development boundary** defines the people, devices, systems, data, and processes permitted to participate in creating, testing, packaging, and delivering software. This boundary shows which components belong within the development scope, which lie outside, and which points allow source code, data, identities, or permissions to cross from one domain to another.

In attack surface management, the development environment must be treated as part of the system requiring protection. A change in a source repository or pipeline can become code running in production. A compromised developer workstation can expose credentials. An external dependency can be pulled into a build. Therefore, the development boundary does not merely surround an IDE or an engineering team's network; it spans the software supply chain from workstation to runtime environment.

The goal of defining the boundary is to clarify:

- Which assets and activities belong to the development scope.
- Who or which components are permitted to access each part of the scope.
- Which handoff points source code, data, and artifacts cross.
- Which controls must be enforced at each trust boundary.
- Through which paths an incident in one domain can propagate to another.

## What does the development boundary include?

A development boundary typically encompasses multiple domains with differing trust levels and privileges. Exact scope depends on architecture, team structure, and deployment model, but commonly includes the following components:

| Domain | Typical assets and activities | Points to control |
|---|---|---|
| Development devices | Laptops, workstations, coding environments, debuggers, dev containers | Device login, patching, disk encryption, local privileges, locally stored secrets, and remote connections |
| Engineering team identities | Employee accounts, contractors, privileged accounts, SSH keys, access tokens | MFA, SSO, role-based permissions, account lifecycle, access revocation, and credential management |
| Source repositories | Repositories, branches, pull requests, issues, repository settings, and change history | Read/write permissions, branch protection, approvals, contributor verification, and secret protection |
| Build and test systems | CI runners, build agents, test runners, code analysis tools, and test environments | Isolation level, input sources, job permissions, granted secrets, network access, and build reproducibility |
| Dependencies and external tools | Package registries, libraries, base images, plugins, SaaS, and vendor services | Provenance, versions, integrity, licenses, integration permissions, and update workflows |
| Artifacts and registries | Software packages, container images, installers, SBOMs, and build metadata | Publishing permissions, immutability, signatures, build provenance, retention, and pre-use checks |
| Deployment and target environments | Release systems, deployment accounts, staging, pre-production, and production | Environment separation, deployment rights, approvals, per-environment secrets, and rollback capability |

Scope can extend outside the organization. For example, contractors with repository write access, vendor-managed runners, SaaS repository hosting, or public package registries may all sit along the path of code and data. Record those dependencies as part of the map, even when the organization does not directly administer their infrastructure.

## The development boundary is not just a network boundary

An internal network can contain workstations, runners, and deployment systems with vastly different privileges. Conversely, components spanning multiple networks or vendors can still belong to the same development chain. Consequently, subnets, VPNs, or firewalls alone cannot define the development boundary.

Examine four types of boundaries simultaneously:

1. **Organizational boundary:** who are employees, contractors, vendors, or collaborators; who is accountable for approving and operating each component.
2. **Identity and permission boundary:** which identities can read code, push to branches, run workflows, publish artifacts, or deploy to target environments.
3. **Technical boundary:** through which protocols or mechanisms workstations, repositories, runners, registries, cloud accounts, and environments connect.
4. **Data boundary:** where source code, secrets, test data, customer data, and artifacts are created, stored, transmitted, or accessed.

A component may fall within development scope technically while being operated by a vendor operationally. In that case, the map must show the component, the organization's integration permissions, and the vendor's control responsibilities. Never treat a service as trustworthy solely because it is used frequently or connected via a corporate account.

## Trust flows in the development chain

The following diagram depicts a common flow. Every arrow is a handoff point that must be clearly understood in terms of sender, identity, data, and execution privileges.

```mermaid
flowchart LR
    DEV[Developer workstation] -->|Commit / push| SCM[Source repository]
    SCM -->|Pull request / merge| CI[CI runner]
    DEP[Package registry / dependencies] -->|Dependency packages| CI
    CI -->|Build and test| ART[Artifact registry]
    ART -->|Verified artifact| REL[Release system]
    REL -->|Approval and deployment| STG[Staging]
    REL -->|Separate approval| PROD[Production]
    ID[Identity provider] -.-> DEV
    ID -.-> SCM
    ID -.-> CI
    SEC[Secret manager] -.-> CI
    SEC -.-> REL
```

The diagram does not imply every system must use identical tooling. What matters is recognizing trust transition points:

- From device to repository: which users and devices may submit code? How are keys or tokens protected?
- From repository to CI: which changes can trigger workflows? Can code from external pull requests run inside runners holding sensitive secrets or permissions?
- From dependencies to build: from which sources are packages fetched, can they be substituted or spoofed, and are versions explicitly pinned?
- From CI to artifact registry: who or which job holds publish rights? Are artifacts tied to specific commits, build processes, and check results?
- From registry to target environment: does the system deploy the exact verified artifact? Are deployment permissions separated from code editing permissions?

Each handoff point requires a corresponding verification mechanism. For example, account authentication does not replace repository authorization checks; artifact signatures do not prove source code is vulnerability-free; pull request approvals do not ensure runners are isolated. Controls reinforce one another to reduce the chance that compromising one point impacts the entire chain.

## How to scope the development boundary

### 1. Define objectives and assets to protect

Clearly document in-scope products, repositories, pipelines, and deployment environments. Identify critical assets such as source code, secrets, signing keys, artifacts, test data, cloud configurations, and production deployment rights.

For each asset, record consequences if read, modified, deleted, or disrupted. For example, source code disclosure may expose business logic; secret leakage may enable resource access; pipeline tampering may inject unauthorized code into releases.

### 2. List actors and identities

List developers, reviewers, maintainers, repository administrators, CI/CD operators, contractors, service accounts, and vendor identities. For each identity, specify owner, purpose, permissions, authentication method, and revocation procedure.

Do not inventory only human accounts. Runners, dependency update bots, OAuth apps, deploy keys, and service accounts can all perform actions in the development chain. A bot token with write access to a repository or package publishing rights is also an entry point requiring management.

### 3. Map components and connection points

List devices, repositories, identity management systems, CI runners, package registries, artifact registries, secret managers, and target environments. Record connections, protocols, triggers, and data crossing each link.

Pay special attention to less visible paths such as repository webhooks, CI plugins, self-hosted runners, SaaS integrations, dependency caches, and cloud accounts used by pipelines.

### 4. Partition by trust level and privilege

Divide the development chain into zones with matching controls. For instance, code from untrusted branches or pull requests can run checks inside ephemeral runners with restricted privileges; workflows after merging to protected branches can build artifacts; production deployment requires a separate approval step and dedicated identity.

Boundaries should sit where actor, data origin, trust level, or privilege changes. If a single workflow can both accept untrusted code and read production secrets, that signals a need to revisit partitioning.

### 5. Document data and permissions crossing boundaries

For each handoff point, record:

| Attribute | Content to record |
|---|---|
| Source and destination | Which component sends and which receives? |
| Actor | Which user, service account, or job initiates? |
| Data | Source code, dependencies, secrets, artifacts, or test data? |
| Permissions | Read, write, execute, sign, publish, or deploy? |
| Controls | Which MFA, review, policy, sandbox, signature, approval, or network limits apply? |
| Evidence | Which logs, commits, build records, signatures, or tickets prove activity? |

### 6. Verify scope with owners

Reconcile the map with engineering, operations, cloud, security, and relevant vendor teams. Confirm which components are active, who is accountable, which connections remain needed, and which assumptions are unverified. Record out-of-scope parts along with rationale and accountable contacts.

## Example: boundary between pull requests and production

An application team uses a Git repository, CI runners, a container registry, and a cloud account for deployment. Contributors can open pull requests; once reviewed and merged, the pipeline builds an image and publishes to staging. A separate approval step allows deploying to production.

The most critical boundary sits between untrusted code and workflows with access to secrets or sensitive resources. A pull request from a fork may contain workflow modifications or test code controlled by the submitter. If that job receives a token with repository write rights, deployment secrets, or broad cloud permissions, code inside the pull request can misuse those privileges outside testing intent.

A well-controlled design separates the steps:

1. Pull requests run checks in ephemeral runners with no production secrets and only necessary read permissions.
2. Merging into protected branches requires reviews and mandatory status checks.
3. Trusted pipelines build artifacts, recording source commit, dependencies, and build outcomes.
4. Artifacts are stored in a registry with restricted publish rights and cannot be silently altered after release.
5. Staging and production use dedicated deployment identities; production requires policy-defined approvals.
6. Audit logs capture which person or workflow built, approved, and deployed each version.

| Boundary | Risks to evaluate | Appropriate controls |
|---|---|---|
| Contributor → repository | Account compromise or unreviewed changes | MFA, least privilege, branch protection, reviews, and change logs |
| Pull request → CI runner | Untrusted code executing in an environment holding secrets | Ephemeral runners, job isolation, token scoping, no sensitive secrets in untrusted jobs |
| Dependency → build | Substituted packages, dependencies of unclear provenance | Version pinning, source verification, vulnerability scanning, and dependency policies |
| Build → artifact registry | Forged artifacts or untraceable provenance | Restricted publish permissions, build metadata, signatures, and controlled storage |
| Artifact → production | Deploying wrong version or exceeding privileges | Immutable artifacts, approvals, dedicated deploy identities, and audit logs |

This example demonstrates that the development boundary is a collection of smaller boundaries. Protecting a repository alone is insufficient if runners, registries, or deployment permissions can still be abused to affect production.

## Controls to attach to each domain

The following measures help limit how far an incident in the development environment can spread to the rest of the system:

- **Devices and accounts:** require managed devices, disk encryption, security patching, MFA, and controlled local admin rights. Revoke sessions and credentials when devices or accounts are lost or compromised.
- **Repositories:** restrict write permissions, protect critical branches, require independent reviews for sensitive changes, control OAuth apps, and scan for secrets before code merges.
- **CI/CD:** separate trusted and untrusted workflows, use ephemeral or isolated runners, scope token permissions per job, govern plugins, and limit outbound network access when unnecessary.
- **Secrets:** store in a secret manager, issue per-need and per-environment, avoid writing to code or logs, enforce lifetimes, and rotate upon suspected exposure.
- **Dependencies:** pin versions, verify package sources, inspect anomalous changes, track vulnerabilities, and maintain software bills of materials (SBOMs) where appropriate.
- **Artifacts:** bind artifacts to commits and build records, verify signatures or attestations per policy, restrict registry write access, and promote the same verified artifact across environments.
- **Deployment:** separate development privileges from production privileges, require approvals for high-impact changes, use dedicated deploy identities, and log releases.
- **Test environments:** use synthetic or masked data whenever possible; if real data is required, establish clear purpose, access controls, retention limits, and corresponding protections.

Not every team needs the exact same toolset. What must be ensured is that each boundary has an owner, access rules, verification mechanisms, and sufficient evidence for incident investigations.

## Maintaining boundaries as the system changes

The development boundary shifts when organizations add repositories, migrate CI to a new provider, grant access to contractors, replace runners, add package registries, or introduce new deployment paths. Keep the map updated alongside architectural and process changes.

Re-evaluate boundaries upon events such as:

- Adding or removing users, groups, contractors, or vendors with access.
- Changing repository permissions, OAuth apps, deploy keys, or service accounts.
- Adding workflows, runners, CI plugins, dependency sources, or registries.
- Changing how secrets are stored, artifacts are signed, or software is released.
- Creating new environments, connecting staging to production, or changing cloud permissions.
- Discovering exposed secrets, compromised runners, suspicious dependencies, or unauthorized changes.

A change record should capture requester, approver, affected assets, changed boundaries, newly opened permissions or data, controls, and verification date. When decommissioning a component, revoke related tokens, keys, webhooks, integration rights, and resources; deleting a repository or job from a list may not close every access path.

## Common misconceptions

- **Only developer workstations belong to the development environment.** Repositories, runners, dependencies, registries, and deployment rights can all affect released software.
- **Runners on the internal network are implicitly trusted.** Pull request code or dependencies can be untrusted inputs; runners must be isolated according to trigger source and granted permissions.
- **Every CI job needs the same secrets.** Each job should receive only the credentials required for its specific task; code-linting jobs do not need production deploy permissions.
- **Staging can use production data without evaluation.** Copied data still carries privacy risks and can be accessed via test accounts or tools.
- **A signed artifact is guaranteed safe.** Signatures verify provenance and integrity against a trusted key; they do not prove code lacks vulnerabilities or the build process was never compromised.
- **Boundaries only need to be drawn once.** Permissions, vendors, tools, and pipelines change continuously; stale maps miss new entry paths.

## Self-check

1. Why must the development boundary include CI runners and artifact registries?
2. What risks emerge when pull requests from untrusted sources run in jobs with secret-read permissions?
3. Distinguish repository write permissions, artifact publishing permissions, and production deployment permissions. Why should they be separated?
4. When using an external CI/CD provider, which components and responsibilities must be recorded in the boundary map?
5. Which changes should trigger a re-evaluation of the development boundary?

## Conclusion

The development boundary defines the scope and trust handoff points across the entire software creation and release process. Managing this domain's attack surface requires inventorying people, devices, identities, repositories, runners, dependencies, artifacts, and target environments, then clarifying the data and permissions crossing each boundary. Separating privileges, isolating untrusted inputs, protecting secrets, verifying artifacts, and tracking changes help limit the ability of a development-stage incident to propagate into production.
