# Package maintainer

A package maintainer is an individual or group responsible for maintaining source code, managing issues, reviewing changes, releasing versions, and protecting a package distributed through a registry. A package can be an open-source library, internal package, plugin, module, container image, or component used in builds and runtimes. Maintainer privileges typically allow modifying code trusted by many projects; therefore, a maintainer's account, devices, review workflows, and release systems become a critical part of the supply chain attack surface.

A **package maintainer** is a person or team with technical responsibility and/or operational privileges over a package's lifecycle. This role can include managing repositories, approving pull requests, managing contributors, releasing versions, publishing artifacts, signing releases, managing advisories, and responding to incidents. Not every maintainer needs all of these privileges; distinguish source reviewers, code mergers, package publishers, and namespace/registry administrators.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying package maintainers helps identify who can alter a package, who can publish artifacts, which credentials and devices are used, which processes protect releases, and which packages depend on that maintainer's privileges. The goal is to reduce risks of account takeover, publish-permission abuse, malicious code injection via releases, package takeover, social engineering, and maintenance disruption.

## 1. Why is a maintainer a trust boundary?

Package consumers rarely review every line of source code in every release. They rely on package names, namespaces, publishers, versions, signatures, provenance, and project reputation. When a maintainer publishes a new version, consumers may automatically download and execute that package in builds or runtimes.

This forms a chain of trust:

1. Maintainers are granted permissions on a repository or package namespace.
2. Maintainers review, merge, or create releases.
3. CI/CD fetches source and builds artifacts.
4. The registry receives the package or image.
5. Consumer resolvers download versions per manifests, lockfiles, or policies.
6. The package is installed, loaded, or executed in consumer environments.

If one step is compromised, unexpected code can enter numerous applications. Maintainer accounts can be direct targets, while pipelines, devices, tokens, emails, domains, registries, and account recovery workflows can also serve as entry points.

### Package trust flow

~~~~mermaid
flowchart LR
    M["Maintainer identity"] --> R["Source repository"]
    R --> V["Review / protected merge"]
    V --> B["Release CI builder"]
    B --> S["Signing / provenance"]
    S --> G["Package registry"]
    G --> C["Consumer build / runtime"]
    ID["IdP / MFA / recovery"] --> M
    SEC["Secrets / publish credentials"] --> B
    AUD["Audit / monitoring"] --> M
    AUD --> R
    AUD --> B
    AUD --> G
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef process fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef consumer fill:#eaf7ef,stroke:#43845a,color:#17452a
    class M,ID,SEC identity
    class R,V,B,S,G,AUD process
    class C consumer
~~~~

The diagram is a conceptual model. A maintainer might publish directly from a workstation, CI might use a maintainer's token, or a registry might automatically accept artifacts from a repository. The inventory must describe the actual flow and identify every point holding authority to produce consumer-trusted artifacts.

## 2. Distinguishing maintainer roles

Maintainer privileges should not be treated as a monolithic role. Many projects can separate responsibilities across source, review, release, and administration.

| Role | Typical responsibilities | Permissions to examine |
|---|---|---|
| Contributor | Proposes code, docs, or test changes | Creates branches/PRs, does not self-publish |
| Reviewer | Inspects changes and quality | Approves within assigned areas |
| Code maintainer | Merges changes, manages issues and roadmap | Merges to protected branches, manages repository |
| Release maintainer | Cuts versions and coordinates releases | Triggers release workflows, creates tags |
| Package publisher | Publishes artifacts to registries | Publishes to exact namespaces/packages |
| Registry owner | Manages namespaces, teams, and policies | Adds publishers, revokes access, manages packages |
| Security contact | Receives advisories and coordinates fixes | Accesses private reports, coordinates disclosure |
| Backup maintainer | Maintains continuity when primary maintainers are away | Backup permissions bounded by scope and process |

One person may hold multiple roles in small projects, yet effective permissions must be clearly documented. When a single account can merge code, publish packages, and administer namespaces, compromising that account bypasses multiple control layers at once.

## 3. Maintainer discovery and inventory

Do not gather only the list of people labeled as maintainers on a repository page. Publishing rights can live in registry teams, personal tokens, organization roles, CI secrets, cloud roles, or domain administration rights.

### Discovery sources

- Source control organizations, repositories, teams, and branch protections.
- `CODEOWNERS`, required reviewers, and merge rules.
- Package registry namespaces, publisher/team memberships, and access tokens.
- CI/CD projects, release workflows, environments, and secret references.
- Signing services, KMS/HSM policies, and certificates.
- Identity providers, MFA enrollments, SSO assignments, and recovery methods.
- Domain registrars, DNS providers, and email administration.
- Security advisory contacts and disclosure mailboxes.
- Repository webhooks, bots, GitHub/GitLab Apps, or integrations.
- Release history, package metadata, and provenance/attestations.
- Audit logs for logins, permission changes, tags, releases, and publishes.
- Ownership, succession, and continuity documentation.

### Inventory fields to record

| Field | Content to record |
|---|---|
| Package ID | Name, ecosystem, namespace, and registry |
| Repository | Source URL, project ID, and default branch |
| Maintainer | Individual or group identity |
| Role | Contributor, reviewer, code maintainer, publisher, registry owner |
| Scope | Package, repository, namespace, organization, or registry |
| Identity | SSO, account ID, MFA, and recovery path |
| Device | Managed device, security key, and endpoint posture |
| Permissions | Read, write, merge, tag, publish, delete, admin |
| Credential | Tokens, SSH keys, signing keys, and service identities |
| Release path | Manual publish, CI workflow, registry integration |
| Approval | Required reviewers, release approvals, and separation of duties |
| Provenance | Builder identity, attestation, and signature policy |
| Audit | Log source, retention, alerts, and owner |
| Continuity | Backup maintainer, succession, and emergency contact |
| Review | Owner, last access review, exceptions, and expiry |

Reconcile declared permissions against effective permissions across repositories, registries, IdPs, and CI. A maintainer may have left the project while tokens or registry privileges remain active.

## 4. Account takeover and protecting maintainer identities

Maintainer accounts are high-value targets because they can modify code or publish packages. Attackers may target passwords, sessions, emails, devices, tokens, recovery methods, or account support workflows.

### Common account takeover vectors

- Phishing source control or registry login pages.
- OAuth consent phishing to grant access to malicious apps.
- Credential stuffing or password reuse.
- Compromising email accounts used for password resets.
- Stealing session cookies or refresh tokens.
- Malware or malicious extensions on workstations.
- Abusing leaked personal access tokens or SSH keys.
- Social engineering helpdesks or registry support.
- SIM swapping or weak recovery when SMS is used.
- Compromising shared devices or unmanaged machines.

### Mitigations

- Enable MFA on every account holding package maintenance or publishing rights.
- Prefer phishing-resistant passkeys or security keys.
- Use SSO/IdP and conditional access where supported by the platform.
- Use password managers and unique passwords per service.
- Protect recovery emails and domains with strong MFA.
- Revoke sessions and tokens when devices are lost or signs of compromise appear.
- Restrict OAuth apps and periodically review consents.
- Harden endpoints with disk encryption, EDR, and security patches.
- Restrict maintainer logins on unmanaged personal devices.
- Enable alerts for new logins, MFA changes, and recovery method changes.

MFA reduces credential theft risk but does not stop all forms of session hijacking, token theft, or social engineering. Publishing and release rights still require independent controls.

## 5. MFA, passkeys, and recovery workflows

Maintainers need a way to recover accounts upon losing devices without creating an easily abused bypass path.

Check:

- Which MFA methods are supported and which are enrolled?
- Is MFA mandatory for publishing, token creation, and admin rights?
- Can MFA be disabled via email or support tickets?
- Where are recovery codes stored and who can access them?
- Can a new security key be added without additional verification?
- Are notifications sent when recovery methods or MFA devices change?
- Do old sessions/tokens remain valid after resets?

### Recovery principles

- Prefer passkeys/security keys and protected recovery codes.
- Separate recovery identities from everyday email accounts where possible.
- Require supplemental verification for publisher MFA resets.
- Send out-of-band alerts when recovery settings change.
- Revoke old sessions and tokens post-recovery per policy.
- Log full audits for helpdesk-assisted recovery.
- Maintain a process to verify maintainer identity prior to altering registry permissions.

A weak recovery process can nullify strong MFA. Evaluate the account, email, domain, IdP, and vendor support processes together.

## 6. Least privilege and repository permissions

Maintainers should hold only permissions required for their duties. Repository rights and registry rights should be separated, as merging code need not equate to publishing packages.

### Permissions to distinguish

- Reading source and issues.
- Creating branches or pull requests.
- Approving changes.
- Merging into protected branches.
- Creating or deleting tags/releases.
- Modifying workflows and CI configurations.
- Managing webhooks or app integrations.
- Reading or modifying repository secrets.
- Publishing/deleting packages.
- Managing namespaces/teams and granting publisher rights.

### Controls

- Use role-based teams/groups rather than ad-hoc individual permissions.
- Separate review, merge, publish, and registry admin permissions where feasible.
- Restrict admin and owner roles.
- Enforce branch protection and required reviews.
- Allow only appropriate maintainers to modify release workflows and signing policies.
- Conduct periodic access reviews and reviews upon role changes.
- Revoke privileges immediately when maintainers depart the project.
- Use temporary elevated privileges for rare administrative actions.

Never use organization owner privileges for routine release tasks. Organization-level rights span far more repositories and packages than required.

## 7. Separating review, merge, and publish privileges

A strong release workflow reduces the likelihood that a single account can create, approve, and publish changes without independent oversight.

### Separation of duties model

| Stage | Actor/identity | Control |
|---|---|---|
| Propose code | Contributor | PR, issue, or change record |
| Review | Reviewer other than author | Required review, `CODEOWNERS` |
| Merge | Authorized maintainer | Protected branch and status checks |
| Build | CI builder identity | Protected workflow, isolated runner |
| Sign | Signing service | Policy bound to source, workflow, and artifact |
| Publish | Publisher identity | Specific namespace and package scope |
| Promote/release | Release approver | Approval and provenance verification |

In small projects, one individual may handle multiple stages. When human separation is impossible, strengthen technical controls: protected workflows, immutable artifacts, signing services, auditing, and independent approvals for sensitive actions.

## 8. Branch protection and review integrity

Branch protection helps block direct pushes or unreviewed merges into release branches. However, rules are effective only if maintainers cannot arbitrarily bypass or alter them without auditing.

Points to check:

- Are force pushes and branch deletions restricted?
- Do required reviews mandate a reviewer other than the author?
- Does `CODEOWNERS` cover release workflows, scripts, and signing configs?
- Can required status checks be skipped or spoofed?
- Can admins bypass rules, and are bypasses audited?
- Are approvals dismissed when new commits are pushed?
- Are tags/releases protected?
- Does the workflow run on the reviewed commit or fetch newer source post-review?

### Mitigations

- Protect release branches and release tags.
- Mandate reviews for code, dependency manifests, lockfiles, and CI workflows.
- Require appropriate `CODEOWNERS` on sensitive files.
- Restrict bypasses and audit every bypass event.
- Use signed commits/tags where aligned with the trust model.
- Verify commit digests inside release workflows.
- Separate branch rule administration rights from regular contributors.

Reviews must also inspect indirect changes such as install scripts, workflows, package manifests, release actions, and registry configs.

## 9. Pull request reviews and contributor trust

Maintainers receive code from external contributors, bots, forks, and automation. PRs can alter code, tests, build scripts, dependencies, workflows, or installation docs.

Risks:

- Malicious code concealed inside large diffs.
- Reviewers social-engineered into rushing emergency merges.
- Compromised bots or accounts submitting malicious updates.
- Test fixtures or snapshots containing dangerous data/commands.
- Workflow edits exposing secrets to untrusted code.
- Dependency updates adding new packages or altering registries.

### Review workflow

- Keep PRs small, purposeful, and clearly described.
- Review sensitive files and dependency changes separately.
- Inspect workflows, scripts, build configs, and release automation.
- Verify authors and bot identities when anomalies appear.
- Run tests on secret-free runners for untrusted PRs.
- Never run arbitrary scripts from PRs on maintainer workstations.
- Require extra review for changes capable of altering releases.
- Document justifications and evidence for emergency merges.

Never evaluate contributors solely by reputation or contribution history. Long-standing accounts can still be hijacked.

## 10. Personal access tokens, API tokens, and SSH keys

Tokens and SSH keys can allow repository edits, release creation, or package publishing without interactive logins. Stale credentials are often forgotten when maintainers swap devices or leave projects.

### Risks

- Personal access tokens with organization-wide scopes.
- Non-expiring or unrotated tokens.
- Tokens left in scripts, dotfiles, CI variables, or shell histories.
- SSH private keys lacking passphrases or reused across multiple services.
- Publish tokens shared among multiple maintainers.
- Tokens holding unnecessary package delete/overwrite rights.
- Credentials left unrevoked after account compromise.

### Mitigations

- Prefer short-lived tokens with fine-grained scopes.
- Use OIDC/workload identity for CI instead of personal tokens where possible.
- Create dedicated credentials per purpose and publisher.
- Restrict repositories, packages, operations, and environments.
- Store credentials in vaults or secret managers.
- Never commit tokens or private keys to source.
- Track last-used timestamps, owners, and expiries.
- Rotate/revoke credentials upon role changes, lost devices, or incidents.
- Avoid direct publishing credentials on workstations when safer CI release flows exist.

Even credentials labeled "fine-grained" require reviewing effective permissions and resource scopes. A token can inherit broad access via team or organization policies.

## 11. Registry accounts and package namespaces

Source repository permissions and package registry permissions may be managed by two separate systems. A maintainer may lose repository access yet retain registry publish rights, or vice versa.

Check:

- Who owns the package namespace?
- Are publishers assigned directly or via teams?
- Is there an organization-specific package scope?
- Who can transfer, rename, or delete packages?
- Can the same version be overwritten?
- Are there inactive package owners?
- Are there legacy tokens or robot accounts?
- Are there package names colliding with public namespaces?
- Does the registry provide auditing and alerts for publisher changes?

### Mitigations

- Use organization/team namespaces.
- Separate package publishers from registry administrators.
- Restrict publishing by package name or namespace.
- Enable MFA and strong policies on registry accounts.
- Restrict transfers/deletions/overwrites.
- Use immutable versions where supported by the platform.
- Conduct periodic publisher membership reviews.
- Monitor ownership transfers and package renames.
- Protect procedures for reclaiming abandoned packages.

A package namespace is a high-value asset. Hijacking a popular package name can impact far more consumers than compromising a single isolated repository.

## 12. Release workflows and build provenance

Release workflows convert source into artifacts downloaded by consumers. If a maintainer can alter a workflow or trigger a build from unreviewed source, an attacker can publish packages inconsistent with the source repository.

### Points to check

- Are releases built from protected branches or signed tags?
- Are workflows pinned by version/commit?
- Are runners ephemeral and isolated from untrusted jobs?
- Does the job hold publish rights strictly during the release step?
- Do builds pull dependencies from approved registries?
- Are artifact digests recorded?
- Does provenance/attestation link source commits and builder identities?
- Can releases be rebuilt from the exact same source for comparison?
- Can releases be created manually outside CI?

### Mitigations

- Use protected, reviewed release pipelines.
- Pin actions/plugins/reusable workflows to immutable references.
- Verify source commits, tags, and triggers.
- Use dedicated builder identities.
- Generate provenance bound to artifact digests.
- Restrict publish permissions strictly to required jobs.
- Separate build, sign, publish, and promote across trust boundaries.
- Audit release events, actors, workflows, and artifacts.

Provenance tells consumers where an artifact came from and which builder produced it. It does not prove source code is benign; combine reviews, tests, policies, and maintainer protections.

## 13. Publish tokens and release credentials

Publish credentials allow pushing artifacts into registries. If leaked, an attacker can publish malicious versions or alter package metadata.

Controls:

- Never store publish tokens in repositories or images.
- Use short-lived credentials or trusted publishing/OIDC where supported by registries.
- Scope publisher identities to specific packages.
- Grant tokens only to protected release workflows.
- Never provide publish tokens to PR or test jobs.
- Separate publish credentials from signing keys.
- Maintain rotation/revocation and incident procedures.
- Enable notifications/audits for publish events.
- Use immutable releases/versions where supported.
- Verify artifact digests before and after uploading.

If a platform requires long-lived tokens, place secrets in vaults, restrict scopes, enforce expiries, and assign accountable owners.

## 14. Signing keys and signature protection

Package signatures help consumers verify an artifact came from a trusted identity and remained unaltered since signing. However, if a maintainer or runner can extract raw private keys, account takeover turns into signing malicious artifacts.

### Mitigations

- Keep signing keys in KMS, HSM, or signing services where appropriate.
- Restrict who can request signing and which artifacts are signed.
- Bind signer policies to repositories, commits, workflows, and release contexts.
- Never place private keys in source code, runner images, or artifacts.
- Separate key administration permissions from publishing permissions.
- Maintain key rotation and revocation plans.
- Audit signing requests, signer identities, and digests.
- Verify signatures prior to promoting or deploying.
- Protect key backups and recovery.

Signatures verify the signing key/identity and that contents match the digest. If a signing identity is compromised or policy allows signing arbitrary content, valid signatures can still attach to malicious packages.

## 15. Provenance, attestations, and trusted publishing

Provenance records artifact origins and creation processes; attestations are structured evidence signed or issued by verifiable identities. Trusted publishing lets registries trust a CI identity via federation instead of long-lived publish tokens.

Claims to examine:

- Source repository and immutable commit digest.
- Release tag and branch protection context.
- Workflow identity and builder environment.
- Build materials/dependency digests.
- Artifact digest.
- Publisher/signer identity.
- Timestamp and policy results.

### Controls

- Verify attestation issuers and trust roots.
- Verify source repositories, workflows, and commits comply with policy.
- Restrict OIDC trust by exact audience and claims.
- Avoid wildcard trust across all repositories unless needed.
- Bind attestations to digests, not solely names/versions.
- Reject or quarantine releases lacking provenance per policy.
- Store evidence alongside package metadata.

Trusted publishing eliminates long-lived tokens but does not secure workflows by itself. If an attacker edits an authorized release workflow, federation can still grant publish rights.

## 16. Project domains, emails, and account recovery

Package maintainers may rely on domains and emails to manage accounts, verify ownership, issue advisories, or recover access. A hijacked domain can disrupt projects or facilitate takeovers.

Check:

- Do domain registrars enforce strong MFA and clear account owners?
- Is DNS protected against unauthorized edits?
- Do email admins have independent recovery paths?
- Are mailing lists and security contacts moderated?
- Are there expiring domains or unowned DNS records?
- Can password reset emails be received via old domain aliases?
- Do websites/documentation link to official registries/repositories?

Mitigations:

- Protect registrars and DNS with strong MFA, role separation, and alerts.
- Enable auto-renew and govern billing.
- Restrict who can edit MX, TXT, and domain delegations.
- Maintain security contact emails and backup contacts.
- Revoke mailboxes/aliases of departed maintainers.
- Document official domains in package metadata and docs.
- Monitor domain expiries, DNS changes, and certificate issuances.

## 17. Maintainer succession and bus factor

Projects reliant on a single maintainer face both availability and security risks. If that individual loses access, departs, or cannot respond to incidents, packages may go unpatched or registry ownership may become unmanageable.

### Risks

- No backup maintainer.
- Only one person holds publish or namespace admin rights.
- Only one person holds recovery codes or signing keys.
- Undocumented release processes.
- Ownership transfers lacking verification procedures.
- Burned-out maintainers vulnerable to social engineering via urgent requests.
- Successors unfamiliar with dependency graphs or incident history.

### Mitigations

- Maintain at least one appropriate backup maintainer.
- Use team/group ownership instead of single-account dependence.
- Document release, signing, registry, and incident workflows.
- Periodically verify backup maintainer access.
- Protect key recovery and emergency access with dual control.
- Maintain handover and legacy access revocation workflows.
- Maintain security contacts and on-call rotations for critical packages.

Do not grant broad admin rights to many individuals merely to reduce bus factor. Design backup access with explicit scopes and auditing.

## 18. Maintainer social engineering and contributor abuse

Maintainers routinely field support requests, bug reports, patch proposals, sponsorships, collaboration offers, or security notices. Attackers exploit time pressure, reputation, trust, and community norms.

Scenarios:

- Contributors impersonating users or sponsors.
- Requests to merge urgent hotfixes bypassing review.
- Sending malicious files, archives, or binaries for maintainers to test locally.
- Inviting maintainers to install unnecessary IDE extensions or GitHub Apps.
- Sending fake advisories urging downloads of proof-of-concept files.
- Impersonating registry support to demand tokens or MFA resets.
- Hijacking long-standing contributor accounts to submit PRs with subtle changes.

### Mitigations

- Never execute files or scripts from issues/PRs on credentialed workstations.
- Use sandboxes for untrusted reproductions and tests.
- Verify account/recovery requests through official channels.
- Never share tokens, recovery codes, or private keys over chat/email.
- Review app integrations and OAuth permissions before granting.
- Maintain dedicated security reporting channels and backup recipients.
- Require independent review for release workflow or dependency changes.
- Use issue templates and disclosure channels to resist out-of-process urgency pressure.

## 19. Package takeover and ownership transfers

Package takeovers occur when attackers hijack owner accounts, hijack domains/emails, abuse package reclamation workflows, or receive unverified publish transfers. Abandoned packages may also be transferred to new maintainers.

Points to check:

- Who has authority to transfer packages/repositories?
- Are current owners and backup contacts notified?
- Is there a waiting period or independent verification prior to transfer?
- Is there a formal reclamation process for abandoned packages?
- Is the namespace released after package deletion?
- Can a package name be re-registered by someone else?
- Do consumers pin clear sources/namespaces?

Mitigations:

- Restrict package transfer/delete permissions.
- Require multi-channel verification for ownership transfers.
- Retain audit histories of owners and publishers.
- Use governed organization namespaces.
- Never reuse package names with active consumers without a transition plan.
- Notify consumers of owner/publisher changes.
- Verify new post-transfer releases with provenance and independent review.

## 20. Security advisories and coordinated disclosure

Maintainers need a way to receive vulnerability reports without forcing reporters to disclose exploit details publicly before patches are ready.

### Workflow components

- Security policy or `SECURITY.md`.
- Monitored security contact channel.
- Backup contact when the primary maintainer is unavailable.
- Process to validate reports and severity.
- Secure method for sharing reproductions.
- Assignment of patch authors and reviewers.
- Patch release and advisory publication.
- Consumer notification plan.
- CVE/CNA or ecosystem advisory process where applicable.

### Controls

- Never require reporters to submit secrets or production data.
- Restrict access to security issues.
- Do not disclose exploit details publicly prior to appropriate coordination.
- Maintain response timelines and escalation paths.
- Validate patches with regression tests.
- Publish fixes and advisories with clear affected/fixed versions.
- Notify registries and downstream consumers when needed.
- Retain audits and disclosure decisions.

Not every project shares identical resources or disclosure obligations. Publish realistic contact channels and response expectations.

## 21. Package releases and version integrity

Maintainers may create tags, changelogs, package archives, container images, or release metadata. Divergence between source tags and artifacts can prevent consumers from receiving the exact reviewed code.

Check:

- Are tags created from reviewed commits?
- Are tags immutable or protected?
- Are artifacts built from tags or mutable branches?
- Can the same version be republished?
- Do changelogs and package metadata accurately reflect source?
- Are artifact digests stored and published?
- Can releases be deleted/overwritten without auditing?
- Does the registry support immutable versions or provenance?

Mitigations:

- Protect release tags and versions.
- Bind artifacts to commit digests.
- Use immutable versions and prohibit overwrites where possible.
- Store checksums and provenance.
- Separate tag creation permissions from publish permissions.
- Inspect package archives post-upload.
- Monitor publish/delete events.
- Maintain workflows to yank/quarantine compromised versions.

Identical version strings do not guarantee identical package contents if registries permit overwrites. Use digests to identify content.

## 22. Maintainers of internal packages

Internal packages are typically shared across multiple services or teams. Risks can stem from source control rights, private registries, CI secrets, developer workstations, and reliance on small teams.

Points to inspect:

- Who holds permission to publish internal packages?
- Which teams hold read, write, or delete rights on namespaces?
- Are dev, staging, and production packages separated?
- Can private registries fall back to public sources?
- Do packages have owners and support lifecycles?
- Do releases enforce required reviews and provenance?
- Do consumer services pin versions/digests?
- Are departing staff stripped of rights across both source and registries?

Mitigations:

- Track package owners in service catalogs or registry metadata.
- Use team-based permissions and scoped publishers.
- Separate namespaces by domain/environment where needed.
- Use CI identities instead of personal credentials.
- Review package dependencies and release workflows.
- Maintain deprecation and migration policies.
- Track affected consumers and artifacts when internal packages are compromised.

Do not treat private registries as implicitly trustworthy. Access controls, publishing processes, and artifact origins still require governance.

## 23. Maintainers and package ecosystems

Each ecosystem has distinct permission and publishing models. Evaluate according to the actual mechanisms of the registry and source control platform.

| Ecosystem | Common maintainer assets | Points to inspect |
|---|---|---|
| npm | npm account, organization, package scope, automation tokens | 2FA, trusted publishing, granular tokens, and package access |
| PyPI | PyPI account, project owner/maintainer, publisher | 2FA, trusted publishers, project roles, and release history |
| RubyGems | RubyGems account, gem owner, and API keys | MFA, key scopes, owner transfers, and gem ownership |
| Maven Central | Namespace, publishing account, and signing material | Namespace verification, release staging, and signing |
| NuGet | Package owner, organization, and API keys | Key scope/expiry, owner permissions, and package reservations |
| crates.io | Crate owner/team and API tokens | Token scopes, owner lists, and publish workflows |
| Go modules | Repository owner and module path | Tag/source integrity, proxy behavior, and module checksums |
| Container registry | Repository/namespace, robot accounts, and registry roles | Push/pull/delete, immutable tags, signing, and retention |

Provider mechanism names and capabilities evolve over time. Verify current registry documentation before designing policies; do not assume all ecosystems share identical MFA, trusted publishing, or immutable version models.

## 24. Monitoring and detecting anomalous maintainer behavior

Monitoring maintainers must cover accounts, repositories, registries, release pipelines, and signing services. Successful logins are not the sole indicator to observe.

### Events to log

- Logins, MFA enrollments/removals, recoveries, and session revocations.
- OAuth app consents and token creations.
- SSH key, deploy key, and personal access token changes.
- Team membership, role, and repository permission changes.
- Branch protection, `CODEOWNERS`, and workflow changes.
- Tag creations/deletions and release publications.
- Package owner, publisher, or namespace transfers.
- Publish, overwrite, yank, delete, and unpublish events.
- Signing requests, key policy changes, and attestation issuances.
- Security advisory accesses and disclosure workflows.

### Alerts

- Maintainer logins from new high-risk devices or locations.
- MFA disabled or recovery methods altered.
- New tokens created with broad scopes or long lifetimes.
- New publishers added outside change processes.
- Releases outside historical patterns or authorized workflows.
- Overwritten package versions or altered artifact digests.
- Relaxed workflow/branch protections.
- Signing keys invoked by unexpected workflows.
- Unusual ownership transfers or package deletions.
- Multiple packages published sequentially from the same identity.

### Metadata to retain

- Actor and effective identity.
- Package/repository/namespace.
- Action and permission scope.
- Source IP/device/session.
- Commit/tag/version and artifact digest.
- Workflow/builder/signer identity.
- Approval/reason/change record.
- Result, timestamp, and correlation ID.

Do not log passwords, tokens, private keys, or recovery codes. Audits must ship to systems whose access is segregated from the maintainers being monitored.

## 25. Maintainer incident response

When a maintainer account, repository, or publish pipeline is suspected compromised, identify both potentially exposed credentials and potentially impacted package artifacts.

### Response workflow

1. Identify affected packages, namespaces, repositories, maintainers, and suspected timeframe.
2. Revoke potentially exposed sessions, tokens, SSH keys, and OAuth grants.
3. Halt publishing or quarantine packages per registry capabilities.
4. Preserve audit logs, release metadata, CI logs, and artifact digests.
5. Inspect changes to source, workflows, branch protections, tags, and publisher memberships.
6. Identify which package versions were published during the affected window.
7. Inspect signing requests, provenance, and builder identities.
8. Revoke signing credentials or update trust policies if needed.
9. Publish clean fixes from verified environments and identities.
10. Notify consumers, registries, and ecosystem security contacts per process.
11. Inspect other packages sharing maintainers, tokens, runners, or namespaces.
12. Restore access with least privilege and add backup maintainers.
13. Conduct post-incident review and update detections.

Merely resetting passwords is insufficient if attackers created new tokens, SSH keys, OAuth apps, publisher identities, or workflows. Audit all persistence paths and released artifacts.

## 26. Package quarantine, yanking, and consumer notification

When a release is suspected compromised, maintainers must coordinate with registries and consumers to stop new downloads and handle already-used artifacts.

Actions may include:

- Marking versions deprecated or yanked as supported by the ecosystem.
- Blocking/quarantining package versions in internal registry proxies.
- Revoking publisher tokens and signer trust.
- Releasing a clean version with fresh source and provenance.
- Updating advisories stating affected versions and fixed versions.
- Notifying consumers and supplying upgrade instructions.
- Monitoring downstream package mirrors/caches and artifact repositories.
- Determining whether the package was vendored or packaged into containers.

Yanking/unpublishing may not erase already downloaded copies, caches, or lockfiles. Incident response must locate affected consumers and require rebuilds/redeploys where necessary.

## 27. Succession, continuity, and emergency releases

Maintainers may be unavailable during severe vulnerabilities or outages. Emergency workflows must permit timely fixes while preserving accountability.

Mitigations:

- Maintain backup maintainers with verified privileges.
- Maintain security contacts and escalation paths.
- Document release processes and signer recovery.
- Maintain emergency approval workflows with recorded justifications.
- Enforce dual control for key recovery or namespace transfers.
- Never share personal accounts to cover absent maintainers.
- Following emergency releases, conduct independent reviews and artifact reconciliation.
- Revoke temporary privileges and credentials created during the incident.

## 28. Maintainer policies and governance

Maintainer policies should define responsibilities, eligibility for privileges, and handling of sensitive changes. Policies must be clear enough for maintainers to know which actions require review or approval.

Recommended contents:

- Criteria to become a maintainer and identity verification procedures.
- Roles, scopes, and default permissions.
- MFA and endpoint requirements.
- Review/merge/release processes.
- Token, signing key, and secret handling rules.
- Contributor and automation management.
- Security advisories and disclosure.
- Package transfers, succession, and decommissioning.
- Incident response and consumer notification.
- Access reviews, audit retention, and exceptions.

### Periodic reviews

- Verify maintainers remain active and still require permissions.
- Verify backup contacts and succession.
- Review publishers/tokens/SSH keys and last-used timestamps.
- Inspect branch protections and workflow permissions.
- Reconcile package owners across source control and registries.
- Inspect signer policies and provenance verification.
- Close expired exceptions.

## 29. Controlled validation and testing

Testing is performed only on approved repositories, package namespaces, registry accounts, CI workflows, and identities. Use benign test packages and sandbox registries. Never attempt to compromise real maintainer accounts, publish malicious packages to public registries, or disrupt production releases.

Verification steps:

1. Reconcile maintainer lists across repositories, registries, and IdPs.
2. Verify MFA, recovery, and session policies for accounts with publishing rights.
3. Verify role separation among reviewers, mergers, publishers, and registry admins.
4. Verify branch protections, `CODEOWNERS`, and required reviews.
5. Inspect token scopes, expiries, owners, and last-used timestamps.
6. Verify CI publish identities avoid personal credentials where possible.
7. Verify release workflows execute from protected sources and appropriate runners.
8. Verify signing keys reside off runners with constrained signer policies.
9. Verify provenance/attestations bind to artifact digests.
10. Use a test package to verify publishing, immutable versions, and audits.
11. Verify alerts when adding publishers, changing MFA, or transferring ownership.
12. Verify backup maintainers and emergency release workflows.
13. Test token/session revocation and release quarantine workflows.
14. Reconcile consumer notifications and remediation instructions for affected versions.

### Completion criteria

- Every package has an owner and backup contact.
- Maintainer identities are verified and protected by strong MFA.
- Source, review, publish, and registry admin permissions are appropriately separated.
- Tokens and keys have scopes, owners, expiries, and rotation/revocation processes.
- Releases originate solely from protected sources and workflows.
- Artifacts carry digests, signatures/provenance per policy.
- Audits cover accounts, permissions, releases, and package ownership changes.
- Incident response, quarantine, and consumer notification procedures exist.

## 30. Common management mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Single account holds admin across repo, registry, and signer | Account takeover produces malicious releases | Separate permissions and use signer services |
| Maintainers lack strong MFA | Phishing/credential theft | Passkeys/security keys and conditional access |
| Long-lived, broadly scoped publish tokens | Prolonged credential abuse | Short-lived tokens or trusted publishing |
| No backup maintainer | Unable to patch or respond when owner is unavailable | Succession and backup roles |
| Review and publish performed by same identity unchecked | Unreviewed changes lack independent oversight | Separation of duties or supplemental approval |
| Branch protections bypassable without audit | Unauthorized merges to release branches | Restrict bypasses and enforce immutable audits |
| Registry owner mismatches repository owner | Stale publish rights or takeover risk | Reconcile source/registry ownership |
| Manual releases from workstations | Hard to reproduce and exposes credentials | Protected CI releases and provenance |
| Signing keys stored on runners | Runner compromise signs malicious packages | KMS/HSM/external signers |
| Unverified ownership transfers | Package takeover | Multi-channel verification and auditing |
| Failing to monitor compromised package versions | Consumers keep pulling malicious artifacts | Quarantine/yank and notifications |
| Inactive security contact | Vulnerabilities go unhandled | Backup contacts and escalation |

## 31. Risk prioritization

Evaluate based on maintainer privileges, package popularity/criticality, release capabilities, workflow strength, and number of potentially affected consumers.

| Scenario | Potential impact | Priority |
|---|---|---|
| Publisher account for a widely used package is compromised | Malicious code shipped to many consumers | Very high |
| Long-lived publish token with namespace-wide rights | Release hijacking across multiple packages | Very high |
| Maintainer can edit source, workflow, sign, and publish unreviewed | Bypasses multiple trust boundaries | Very high |
| Signing key readable from workstations/runners | Signs malicious artifacts post-compromise | High |
| Package lacks backup maintainer or security contact | Delayed patches and unaddressed incidents | High |
| Unalerted ownership transfer or publisher change | Hard-to-detect takeover | High |
| Maintainer holds only review rights, no publish rights | Lower blast radius yet account still needs protection | Monitor |
| Low-usage package with clear owner and release process | Risk depends on exposure and consumers | Monitor |

Do not rank solely by maintainer count or downloads. Examine effective permissions, package namespaces, signing/publishing capability, and artifacts trusted by consumers.

## 32. Change management and maintainer lifecycles

Maintainer privileges change when new members join, depart, packages transfer, registries switch, or release workflows change. Every change must update the inventory and audit legacy credentials.

| Stage | Required actions |
|---|---|
| Onboarding | Verify identity, MFA, devices, and duties |
| Provisioning | Assign minimal role per package/repository |
| Review | Check merge, publish, signer, and registry permissions |
| Release | Use protected workflows, approvals, and provenance |
| Access review | Audit members, tokens, keys, and last-used timestamps |
| Role change | Narrow or transfer rights, rotate related credentials |
| Offboarding | Revoke sessions, tokens, SSH keys, OAuth grants, and registry roles |
| Transfer | Verify new owner, backup maintainer, and consumer communication |
| Incident | Quarantine releases, revoke credentials, and restore trust |

Do not merely remove users from the repository. Audit registries, organizations, IdPs, CI secrets, signing services, domains/emails, and integrations to revoke all residual permissions.

## 33. Applied example: securing maintainers of a popular package

A team maintains an open-source library used across many applications. Three maintainers hold merge rights; one keeps a long-lived publish token on a workstation. Releases are built manually from a personal laptop, signing keys sit in a home directory, and the registry allows adding publishers without a second approval.

One maintainer receives an email impersonating registry support, logs into a phishing site, and leaks a session. The attacker adds a new publisher, cuts a release modifying an install script, and publishes the package. Several consumers automatically pull the new version.

The team responds:

1. Pause publishing and quarantine suspected versions.
2. Revoke sessions, tokens, SSH keys, and OAuth grants of the compromised account.
3. Audit publisher lists, release history, workflows, and signing events.
4. Identify artifact digests, publish timestamps, and potentially affected consumers.
5. Publish an advisory and notify consumers per process.
6. Cut a clean release from a reviewed commit on an ephemeral runner.
7. Migrate signing to an external signer and publish via a trusted CI identity.
8. Add backup maintainers and required approvals for publisher changes.

The team redesigns controls:

| Component | Before | After hardening |
|---|---|---|
| Maintainer login | Passwords and inconsistent MFA | Phishing-resistant SSO/MFA |
| Publisher | Long-lived personal tokens | Short-lived CI identity, package-scoped |
| Release | Manual from workstations | Protected release workflow |
| Review | Single maintainer can self-merge | Independent required reviews |
| Signing | Private keys on workstations | Policy-enforced external signer |
| Registry owner | Changes without second approval | Dual control and auditing |
| Backup | No backup maintainer | Vetted backup maintainer |
| Incident | Personal email contact | Clear security contact and escalation |

Post-change testing verifies contributors cannot publish, maintainers publish only assigned packages, release workflows run only from protected tags, the signer rejects artifacts lacking valid provenance, and publisher transfers trigger alerts. The team also drills token revocation and release quarantine using a test package.

This example illustrates that maintainers are not merely code authors. They govern a critical segment of the trust chain from source to artifact, meaning identities, release workflows, and continuity must all be protected.

## 34. Monitoring metrics

Useful metrics:

- Count of packages with owners and backup maintainers.
- Percentage of maintainers with phishing-resistant MFA.
- Count of accounts holding owner/admin or broad publish rights.
- Count of long-lived, unowned, or expired publish tokens.
- Percentage of releases shipped via protected CI workflows.
- Percentage of release artifacts carrying valid signatures/provenance.
- Count of publisher/owner/registry permission changes.
- Count of out-of-workflow or anomalous historical releases.
- Count of branch protection bypasses and emergency merges.
- Time to revoke credentials post-offboarding/incident.
- Response time for security reports.
- Count of packages lacking security contacts or succession plans.
- Count of expiring exceptions and credentials.

Define denominators and package scopes. High MFA adoption is insufficient if publish tokens remain long-lived, signing keys reside on runners, or one account can alter every release stage.

## 35. Self-check list

Before considering package maintainers managed, verify:

1. Does every package have a clear owner, maintainer roles, and backup contact?
2. Have permissions across repositories, registries, namespaces, CI, and signing services been identified?
3. Do maintainer accounts enforce phishing-resistant MFA and secure recovery?
4. Are maintainer emails, domains, IdPs, and devices protected?
5. Are review, merge, publish, and registry admin permissions properly separated?
6. Are branch protections, `CODEOWNERS`, and release tags protected?
7. Do tokens, SSH keys, and OAuth grants have owners, scopes, expiries, and revocation processes?
8. Do releases run from reviewed source on trusted builder identities?
9. Are publish credentials short-lived and scoped strictly to release jobs?
10. Are signing keys kept off workstations/runners with constrained signer policies?
11. Do artifacts carry verified digests, provenance/attestations, and signatures?
12. Do ownership transfers, publisher changes, and package deletions enforce dual control/auditing?
13. Do security advisories have contacts, backup contacts, and disclosure workflows?
14. Are succession plans and emergency release processes established?
15. Does monitoring detect account takeovers, token creations, publisher changes, and anomalous releases?
16. Can incident response revoke credentials, quarantine packages, and notify consumers?

If any answer is no, document the package, repository, registry, maintainer, role, credentials, release workflow, signer, and accountable verifier. A useful package-maintainer inventory must show who can alter source, who can publish artifacts, how those rights are protected and audited, and how to sustain the project and restore trust when a maintainer or release pipeline is compromised.
