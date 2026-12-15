# Repository trust: establishing and verifying source repository trustworthiness

## Learning objectives

After this lesson, learners will be able to:

1. Explain **repository trust** in *software supply chain security* and distinguish **source trustworthiness** from **code content safety**, **build trustworthiness**, and **deployed artifact trustworthiness**.
2. Identify trust boundaries from contributor → repository → branch/commit/tag → CI/CD → artifact registry → production, including **forks, pull requests, third-party workflows, dependencies, and submodules**.
3. Evaluate factors establishing evidence-backed trust: **repository identity, ownership, provenance, change authority, branch/tag controls, reviewer independence, commit integrity, release authorization, and auditability**.
4. Analyze attack scenarios: **repository takeover, compromised maintainer, malicious pull request, workflow injection, force-push/tag replacement, dependency/submodule substitution, credential theft, and forged provenance**.
5. Design risk-based controls for **least privilege, branch protection/rulesets, required reviews, CODEOWNERS, protected release tags, ephemeral credentials, and isolation for untrusted CI jobs**.
6. Understand limitations of **signed commits/tags**, checksums, SBOMs, and build attestations: they prove specific properties, **not that code lacks vulnerabilities or malicious behavior**.
7. Translate threat scenarios into **security requirements, acceptance criteria, negative/integration tests, evidence, and remediation/retest** to make bounded assurance claims.
8. Operate continuous repository trust programs via **inventory, policy drift, access reviews, release traceability, incident response, and change-triggered reassessment**.

In the **SECURITY_SECURITY_ASSURANCE** module, the task is building an **evidence-based** evaluation proving systems satisfy security objectives—from risk analysis and requirements to security controls, testing, audits, and finding remediation. The **Repository trust** topic under **Supply chain security** asks an essential question before any build or deploy: **Which repository did this code and configuration truly come from, who can change it, which revision was approved, and where could the evidence chain from change to release be forged or bypassed?**

> **Core principle:** Never trust a repository merely because it lives in a familiar organization, carries an "official" label, has years of history, or has signed commits. **Repository trust** must be built from **verifiable origin, restricted change permissions, enforceable approval workflows, secure CI/CD boundaries, and evidence accurately linking commit–build–artifact–deployment**.

## 1. What is repository trust?

**Repository trust** is the justified confidence that **data and changes originate from a specific source repository** managed by authorized principals under approved policies, processed across a chain free from unauthorized substitution, tampering, or privilege escalation.

A repository may contain not only application source code, but also:

- Infrastructure as Code (IaC), deployment manifests, and policy-as-code.
- Build scripts, CI/CD workflow definitions, and container build files.
- Test code, test fixtures, dependency manifests, and lockfiles.
- Git submodules, Git LFS pointers, generated code, and references to external artifacts.
- Documentation containing installation commands, bootstrap scripts, and release instructions.
- Configurations affecting signers, package publishing, or production deployment.

Therefore, repository edits can **impact the production control plane** without touching a single line of application logic.

### 1.1. Concepts to keep distinct

| Concept | Question to answer | What it does **not** prove on its own |
|---|---|---|
| **Repository identity** | Is this the exact approved repository/project/owner? | Contents inside are safe |
| **Contributor identity** | Which identity authored and pushed the change? | That person's account wasn't compromised |
| **Change authorization** | Who can merge, edit policies, and push tags? | Code was tested adequately for risk |
| **Commit identity/integrity** | Which commit object is referenced? | Commit was approved or non-malicious |
| **Signed commit/tag** | Which key/identity and trust policy validates the signature? | Key owner is trustworthy or source lacks flaws |
| **Protected branch** | How are changes entering the branch controlled? | Admins/bots cannot bypass rules |
| **Verified build provenance** | Which builder/workflow produced this artifact from which inputs? | Source was properly reviewed or artifact lacks flaws |
| **Artifact integrity/digest** | Do artifact bytes match the verified digest? | Initial digest/distribution source was trusted |
| **SBOM** | Which components/dependencies are declared/detected? | List is exhaustive or components are safe |
| **Security assurance** | Which claims are backed by controls, tests, and evidence in scope? | All unknown risks disappeared |

**Trust** must attach to **a specific claim**. For instance, "The repository enforced protected production branch rules blocking unreviewed merges in release 2.5" is testable; "This repository is unconditionally trustworthy" is not.

### 1.2. A repository URL is not sufficient proof

A displayed URL may look legitimate yet require checking:

- Actual host, repository owner/organization ID, and official repository ID.
- Was the name **renamed, transferred between orgs, deleted and recreated**, or typosquatted?
- Which projects does the URL owner hold authority over?
- Are transport/SSH host keys/certificates verified?
- Are users fetching from a **fork**, mirror, registry source archive, or upstream?
- Is the revision pinned by **commit digest** or referencing a mutable branch/tag?
- Do redirects/submodules/dependencies point elsewhere?

For example, `example-org/payment-core` and `example-0rg/payment-core` differ by one character yet may be unrelated origins. Similar repository names do not prove identity.

### 1.3. Repository trust is time-dependent

A repository meeting review standards yesterday may fail today:

- A new maintainer receives admin rights.
- Branch protection is disabled for 10 minutes.
- A required check is swapped for a different workflow.
- A bot token loses scope restrictions.
- A release tag is deleted and recreated.
- A dependency source changes owner or URL.
- A CI workflow begins executing fork code with production secrets.

Therefore, capture **effective configuration at action time**, not merely stale configuration screenshots.

## 2. Trust boundaries in the repository → release chain

### 2.1. Source code flow diagram

~~~mermaid
flowchart TD
    C["Contributor / developer"] --> PR["Pull request / proposed change"]
    F["External fork / collaborator"] --> PR
    PR --> R["Protected repository / review gate"]
    R --> COMMIT["Approved commit / immutable identifier"]
    COMMIT --> CI["Trusted CI build workflow"]
    CI --> DEP["Dependencies / package registries"]
    CI --> ACT["Actions / plugins / build tools"]
    CI --> A["Artifact + digest"]
    A --> AT["Provenance / attestation"]
    A --> REG["Artifact registry"]
    REG --> D["Deployment admission / release gate"]
    AT --> D
    D --> P["Production runtime"]
    R --> AUD["Change audit / policy evidence"]
    CI --> AUD
    D --> AUD
~~~

Simplified diagram. Each step may span distinct organizations, accounts, or providers. Having repos and CI on the same SaaS platform does not mean **there are no trust boundaries**.

### 2.2. Boundary crossing matrix

| Boundary ID | Crossing | Trust assertion to verify |
|---|---|---|
| **SC-TB-01** | Contributor/fork → Pull request | Who can propose changes? Treated as untrusted code? |
| **SC-TB-02** | Pull request → Protected branch | Who reviews/approves/merges? Bypasses, stale approvals, self-reviews? |
| **SC-TB-03** | Repository → CI runner | Which workflow executes, with what permissions, from which revision? |
| **SC-TB-04** | CI → Third-party action/build tool | Is external code/tooling pinned, reviewed, and permission-restricted? |
| **SC-TB-05** | Build → Dependencies/submodules | Are sources, versions, integrity, and registries/mirrors verified? |
| **SC-TB-06** | Commit/tag → Release artifact | Do build inputs and provenance bind to the exact commit/source? |
| **SC-TB-07** | CI/artifact → Registry | Who can publish/replace artifacts and metadata? |
| **SC-TB-08** | Registry → Production | Are only artifacts with valid digests/provenance deployed? |
| **SC-TB-09** | Maintainer/admin → Repo policy | Who can alter branch rules, secrets, workflows, and releases? |
| **SC-TB-10** | Repo/CI → Audit systems | Who can edit/delete change logs and evidence? |

At each boundary, check **authentication, authorization, integrity, scope, audit, expiration, failure behavior, and possible bypass paths**.

### 2.3. Trust graph instead of an "official" label

A security claim requires a reasoning chain:

1. **Repository authenticated** as the organization-designated origin.
2. **Selected commit** is a concrete revision that passed appropriate change policies.
3. **Policy-trusted builder** runs a reviewed workflow inside a constrained environment.
4. **Dependencies/build inputs** governed and verified per policy.
5. **Artifact bound by digest and provenance** to commit, builder, and inputs.
6. **Deployment gate verifies** artifact/provenance and permitted environment.
7. **Audit evidence** enables reviewers to reconcile all steps above.

A single path permitting **manual unverified image uploads** or a bot able to **merge and deploy without review** can bypass the entire chain of trust.

### 2.4. Control plane and data plane

The repository forms part of the **software delivery control plane**: anyone able to edit builds/workflows can change how production is constructed.

Paths needing dedicated review:

- Source code → application behavior.
- CI workflows → runner privileges reading secrets/publishing artifacts.
- IaC code → cloud IAM/network/data resources.
- Policy-as-code → authorization rules.
- Release automation → production deployment.
- Incident/recovery scripts → emergency access.

Permissions to edit **CI workflows or repository settings** can be riskier than editing documentation, though both count as "repository write access."

## 3. Threat modeling for repository trust

### 3.1. Assets requiring protection

- Source code, review history, default branches, and release tags.
- Repository settings: branch/ruleset policies, integrations, webhooks, and collaborators.
- CI/CD workflows, runner images, environment variables, and secrets.
- Bot/service credentials, signing identities, publisher tokens, and deploy keys.
- Artifact provenance, SBOMs, and release attestations.
- Dependency manifests/lockfiles, submodule references, and external scripts.
- Build outputs, images/packages, deployment configurations.
- Audit logs, approval events, and incident evidence.

### 3.2. Attacker capabilities

Not all attackers hold identical privileges. Distinguish:

| Attacker/error source | What can they do? | What must they not be assumed able to do? |
|---|---|---|
| **External PR author** | Submit patches, test code, docs, or proposed workflow edits | Self-merge into protected branches or read repo secrets |
| **Compromised developer** | Exercise permissions assigned to that developer account | Automatically hold admin rights if policies are sound |
| **Compromised maintainer** | Approve/merge/tag per assigned permissions | Automatically edit all org settings if permissions are separated |
| **Compromised CI dependency** | Run code in CI steps invoking it, under runner permissions | Escape sandboxes or seize ungranted publisher secrets |
| **Registry/package attacker** | Publish malicious packages upon hijacking names/rights | Swap artifacts verified everywhere by digest |
| **Repo administrator insider** | Edit rules/permissions if granted | Necessarily erase independent audit logs |
| **Malicious build script** | Make network calls/read files permitted by runner | Read prod secrets if untrusted runners are segregated |

### 3.3. Common attack scenarios

| Scenario | Entry point | Risk | Controls to review |
|---|---|---|---|
| **Typosquatted repo** | Spoofed URL/upstream pull | Fetch/run code outside expected publisher | Allowlisted org/repo identity, source pinning |
| **Repository takeover** | Compromised maintainer account/token | Inject code and issue fake releases | MFA/phishing-resistant auth where applicable, least privilege, reviews, audits |
| **Untrusted PR workflow injection** | PR code/scripts running with privileged tokens | Exfiltrate secrets or alter releases | Untrusted runners, read-only tokens, protected environments |
| **Branch-rule bypass** | Admin/bot direct merge path | Unreviewed code enters protected branches | Effective rules, restrict bypasses, audits/reviews |
| **Force-push/tag move** | Mutable refs | Release source swapped post-approval | Protected refs, immutable commit/digest binding |
| **Malicious third-party action** | Workflow calls external action/plugin | Untrusted code execution in CI | Pin exact revisions, review, permission isolation |
| **Submodule substitution** | Altered submodule URL/SHA or remote | Pulls code from wrong source | Origin allowlists, SHA pins, submodule policies |
| **Dependency confusion** | Package resolver picks public source/namespace | Replaces internal library with malicious package | Namespace/registry mapping, lock integrity, provenance |
| **Build provenance forgery** | Attestations from untrusted sources | Malicious artifact wears "verified" label | Validate signer/builder identity, issuer, subject/digest |
| **Unsigned manual deployment** | Deployment accepts mutable image tags | Deploys artifact not built by reviewed pipeline | Digest admission and policy gates |
| **Workflow downgrade** | Attacker alters gate/test configs | Checks show green while disabled | Protect workflow/rule edits, independent enforcement |
| **Audit tampering** | Repo modifier also erases evidence | Cannot trace who altered rules | Independent, protected audit collection |

### 3.4. STRIDE applied to repositories

| STRIDE | Example | Reviewer question |
|---|---|---|
| **Spoofing** | Fake repo, fake maintainer, fake builder identity | Which identities are verified, by whom, and how? |
| **Tampering** | Modifying source, tags, workflows, dependencies, or artifacts | Do digests, approvals, and integrity controls exist? |
| **Repudiation** | Missing logs for merges, rule bypasses, or secret access | Are actors, times, changes, approvals, and evidence integrity logged? |
| **Information disclosure** | PR tests reading secrets; runner logs leaking tokens | Which credentials/egress do untrusted jobs possess? |
| **Denial of service** | Runner abuse, malicious tests, repo/registry outages | Quotas, isolation, restore and recovery plans? |
| **Elevation of privilege** | Contributor turns PR job into release deployment | Who can cross from code submission to trusted publishing? |

### 3.5. Sample scenario: contributor → production

Suppose an attacker can only open PRs from a fork. If the build workflow holds registry-publish and deploy tokens while executing PR test scripts, the attacker can edit the script executed by the workflow.

Attack path:

1. Attacker submits a PR adding commands to a test/build script.
2. CI runs PR code on a runner holding privileged credentials.
3. Malicious code accesses tokens/artifact publishers via runner permissions.
4. If successful, the attacker impacts artifacts/releases **without merging the PR**.

The core weakness is **untrusted code crossing into a privileged execution context**, not merely "the PR held bad code."

## 4. Verifying repository identity and origin

### 4.1. Repository identity is a set of attributes

An **approved repository record** should contain:

- Host/provider instance, organization/project namespace, and repository ID.
- Canonical repository URL and permitted alternate origins/mirrors.
- System/service owner, business/data owner, and security contact.
- Visibility, classification, and repositories allowed to fork/mirror.
- Default protected branches and release branch/tag policies.
- Critical integrations, CI workflows, and runner environments.
- Artifact package/image publishing destinations and deployment targets.
- Sources of dependencies/submodules and policy exceptions.
- Inventory date, reviewer, version, and change triggers.

Display names can change; **repository identity must be verified against provider records and organizational policy**, not just matching sender-supplied URL strings.

### 4.2. Cloning and remote trust

In Git workflows, ensure:

- HTTPS/SSH transports properly validate server identity/host keys/certificates.
- Never disable host key/certificate verification to fix clone errors.
- Lock **origin URLs** against approved inventories and detect remote changes.
- Never execute patterns like `curl from main | shell` without origin, digest, and content verification per policy.
- For automation, pin **commit SHAs or digests from trusted sources** instead of mutable branch names where reproducibility/release trust is required.
- Knowing a commit hash alone is insufficient: verify **which source/approval produced that hash**.

A commit SHA identifies a Git object under Git's hashing scheme; **it does not prove the content was approved**. If an attacker controls the source supplying the SHA, a valid SHA still points to malicious code.

### 4.3. Forks and mirrors

Forks/mirrors support development and disaster recovery, yet:

- Forks do not automatically inherit upstream permissions and policies.
- Mirrors can lag, be misconfigured, or contain unapproved branches.
- Repo transfers or namespace renames require updating allowlists, workflows, signing/ownership policies, and artifact provenance checks.
- Webhooks/CI may still point to stale repositories.
- Deleting an old repo and reusing its namespace creates confusion if systems trust URLs alone.

**Trust records must track canonical identities and migrations**, not just names.

### 4.4. Signed commits and signed tags

Git supports signing commits/tags with keys/identities depending on configuration. Signatures help verify:

- Git objects have not changed post-signing per signature verification.
- The signature matches an identity/key trusted under policy.
- Release tags were created/approved by authorized identities if policy mandates signed tags.

**Important limitations:**

- Signatures **do not guarantee code safety**.
- Compromised keys can sign malicious changes.
- Hosting provider "Verified" badges reflect only **the provider's verification rules**, not organizational release approval.
- Tags can be **moved** unless ref protection and immutable release policies are enforced; a valid signature on a tag object does not stop all forms of ref replacement.
- Commit signing can be one governance signal, never replacing code reviews, protected branches, or build provenance.

### 4.5. Minimum provenance checklist

Before using a repository as a production source:

1. Is the repo in the **approved inventory**?
2. Are organization/repository identity and canonical URL verified?
3. Are owners and contacts responsible for access/change approvals defined?
4. Is the selected revision an **exact commit ID** rather than a mutable ref?
5. Did the commit/tag pass required reviews/rules?
6. Could dependencies/submodules/scripts pull from unapproved external origins?
7. Did the pipeline build the **exact approved revision**?
8. Do artifact digests/provenance prove the chain back to that revision?

## 5. Governance: who can alter trusted sources?

### 5.1. Principle of least privilege for repositories

Repository permissions typically span read, propose changes, write, admin, or release control; exact names vary by host/provider. Reviews must inspect **effective privileges**, not just role labels:

| Principal | Minimum permissions to evaluate | Must not hold by default |
|---|---|---|
| Developer | Create branches, PRs, view needed data | Bypass required reviews or edit production secrets |
| Repository maintainer | Review/merge within assigned scope | Delete audits or grant org admin to self |
| Release manager | Approve versions/tags/releases per workflow | Edit any branch rules unlogged |
| CI build identity | Read revisions, fetch dependencies, write build outputs | Hold permanent cloud admin credentials |
| Publisher identity | Publish artifacts to designated registries | Deploy across environments or read source secrets |
| Deployment identity | Deploy only artifacts meeting admission policy | Arbitrarily push source/edit branch protections |
| Security policy owner | Review/approve rules, audit exceptions | Unilaterally alter, self-approve, and delete evidence |
| External contributor | Submit PRs, run sandboxed tests | Read trusted secrets or publish releases |

**Separation of duties (SoD)** must match criticality: proposers should not self-approve sensitive changes within the same workflow when policy mandates independent review.

### 5.2. Protected branches and rulesets

Capabilities to verify where supported by the platform:

- Block direct pushes and force-pushes to release/protected branches.
- Allow merges only via PRs with authorized reviews.
- Enforce required checks emitted by **trusted workflows**.
- Dismiss stale approvals when new commits alter PR contents, per appropriate configuration.
- Restrict **bypass actors** and log any overrides.
- Enforce CODEOWNERS/reviews for security-sensitive paths.
- Block unauthorized deletion of protected branches/tags.
- Control who can edit rules/required checks.

**Configuring branch protection is not enough on its own:** admin/bot bypasses or workflows edited to return fake "success" statuses undermine enforcement. Reviews must verify **effective enforcement, bypass lists, and negative tests**.

### 5.3. CODEOWNERS and security-sensitive paths

File groups typically needing stricter owner review:

- CI/workflow files and build scripts.
- IaC: cloud IAM, networks, Kubernetes, and secret mounts.
- Policy-as-code: AuthZ, WAF, release signing, and admission.
- Dependency manifests and lockfiles.
- Deployment scripts, image build definitions, and artifact publishing.
- Security monitoring, audit routing, retention, and incident automation.
- KMS/key policies and cryptographic configs.

**CODEOWNERS** identifies path reviewers on some platforms. However:

- The CODEOWNERS file is itself **security-sensitive code/config**.
- Pattern matching and owner assignments must be empirically tested.
- Without effective branch rules requiring owner approval, CODEOWNERS may be merely advisory.
- Designated reviewers can be compromised or lack context; combine with threat-based reviews and SoD.
- Directory protection **does not replace behavioral review**; edits to less sensitive files can still impact releases via transitive execution paths.

### 5.4. Review independence

A PR labeled "approved by one person" may still fall short:

1. Did the approver belong to the authorized team/role at that time?
2. Was the approver the author or sharing a compromised privilege set?
3. Did post-approval commits alter the reviewed contents?
4. Could the merger bypass gates?
5. Did required checks run on the **latest commit** in the right environment?
6. Were submodule/lockfile/CI script edits checked too?
7. Did security/data owners approve permission or data-handling changes?

For highly sensitive edits, organizations may require two independent reviewers or separate release approvals. **Reviewer count is a risk-based decision**, not one fixed number for all projects.

### 5.5. Governing bot permissions and service integrations

Bot tokens and integration apps can:

- Merge PRs, create branches/tags, edit workflows.
- Read secrets or modify repository settings.
- Publish packages and deploy to production.

Verify:

- Tokens scoped strictly by repository, action, and environment; avoid unnecessary org-wide tokens.
- Prefer **short-lived/ephemeral credentials** or federation where supported.
- Use distinct machine identities for building, publishing, and deploying.
- Store secrets in proper vaults; never hard-code.
- Enforce rotation/revocation and access reviews upon staff/project changes.
- Audit bot API actions and distinguish them from human actions.

A bot authorized to bypass reviewer policies creates a **critical bypass** even while UI branch rules remain enabled.

## 6. Pull requests from untrusted sources

### 6.1. Never conflate PRs with trusted code

Pull requests let contributors propose changes, yet **code inside a PR is unapproved**. If runners execute tests/builds/install scripts from PRs, they are **executing untrusted code**, often with the CI job's privileges.

Files a PR can alter:

- Shell scripts invoked by CI.
- Unit tests with side effects.
- Dependency manifests pulling new packages.
- Build plugins, lint plugins, and code generators.
- Workflow files or templates interpreted by platforms/runners.
- Files supplying strings interpolated into commands, commit messages, or PR metadata.

Thus look beyond "application source paths." **Every input executable or interpretable inside workflows** is untrusted until cleared by proper gates.

### 6.2. Separating trusted and untrusted jobs

A control design can segregate:

| Job class | Input | Suggested permissions | Permitted outputs |
|---|---|---|---|
| **Untrusted PR validation** | Unmerged fork/PR code | Read-only, zero secrets or prod tokens, isolated runners | Test results/feedback |
| **Trusted branch CI** | Rule-cleared commits on protected branches | Minimum build permissions, dependency controls | Verifiable build artifacts |
| **Artifact publishing** | Approved source and trusted build results | Short-lived publish credentials, allowlisted registries | Immutable artifacts/digests |
| **Production deployment** | Signed/attested artifacts per policy | Environment-scoped deploy identities, approvals | Verified-digest deployments |
| **Admin policy changes** | Approved governance edits | Scoped privileged identities, independent reviews | Audited rule/config updates |

One pipeline may span multiple stages, yet **never pass secrets into untrusted code simply because two jobs share a workflow**.

### 6.3. Workflow injection and untrusted data

Risks arise when workflows:

- Interpolate PR titles/branches/authors/comments into shell commands without proper escaping.
- Run PR scripts under privileged identities.
- Fetch code from URLs without pinning revisions.
- Consume artifacts/caches from untrusted jobs as executable inputs in privileged jobs without checking provenance.
- Decide "approved" based on result strings controllable by the PR.

Countermeasures:

1. Classify all PR metadata fields as untrusted.
2. Avoid string interpolation into commands; use APIs/parameterization and proper escaping.
3. Run untrusted code solely on runners/jobs without sensitive secrets.
4. Keep token/workflow permissions at least privilege.
5. Restrict network egress and host filesystems per threat model.
6. Feed privileged steps only **verified immutable inputs** from trusted stages.

### 6.4. Pull-request event semantics depend on the platform

Some CI providers run events under differing **source contexts**: PR code, default-branch workflows, event-granted token permissions, and secret availability. Never apply a single event-name assumption across all tools.

During reviews, verify:

- Which workflow file is interpreted?
- Which commit/revision is checked out and executed?
- Which secrets/token permissions exist per job?
- Do runners persist credentials or caches across trusted/untrusted jobs?
- Do automatic/manual approval triggers alter trust boundaries?
- Can any job **commit, tag, publish, or deploy** after reading artifacts from an unapproved PR?

Reviewers checking only YAML that "looks read-only" without testing **effective token permissions** can miss default or org-inherited privileges.

### 6.5. Cache and artifact poisoning between jobs

An untrusted PR might write:

- Cache keys shared with trusted builds.
- Uploaded generated files subsequently downloaded by trusted jobs.
- Reports or test outputs parsed and executed by privileged processes.
- Container layers/build caches influencing trusted releases.

Required measures:

- Segregate cache namespaces by trust level, branch, dependency hash, and policy.
- Verify artifact integrity/provenance before crossing boundaries.
- Never reuse uncleaned persistent workspaces/runners from untrusted jobs.
- Never trust output files solely because they sit in the CI artifact store.
- Test untrusted → trusted handoff paths as part of supply-chain threat modeling.

## 7. Repository references, dependencies, and external code

### 7.1. Mutable refs vs. immutable sources

| Reference | Characteristics | Risk mitigation |
|---|---|---|
| **Branch name** | Shifts on pushes/merges | Never use as sole release evidence |
| **Git tag** | Movable unless protected | Protected tags + verify source commit/signature |
| **Commit hash** | Specifies exact Git object | Verify approved origin, commit, and policy |
| **Container image tag** | Commonly mutable | Deploy via verified image digests |
| **Package version** | Relies on registry guarantees; does not guarantee immutable bytes | Lockfiles, integrity hashes, registry policies, provenance |
| **Third-party CI action version/tag** | Can point to shifting revisions over time | Pin exact verified revisions and govern updates |

Pinning improves reproducibility/integrity, **not turning malicious code into clean code**. Pinned versions/digests still require reviews, vulnerability assessments, and trusted origins.

### 7.2. Git submodules and Git LFS

Submodules point to separate repositories and commits. LFS holds pointers to objects stored outside main Git history. Review:

- Is the submodule URL on the approved list?
- Was the submodule commit SHA reviewed/approved rather than merely pinned?
- Can submodule URLs or paths change, including nested submodules?
- Are LFS endpoints, object integrity, and retention appropriate?
- Do builds auto-fetch auxiliary sources without checking policies?
- Does artifact provenance record these inputs?

**Trust in a primary repository does not automatically extend to auxiliary repositories.** Identify all code sources and build inputs crossing boundaries.

### 7.3. Package registries and dependency confusion

Dependency manifests/lockfiles connect builds to:

- Public package registries.
- Private organizational registries.
- Git URL dependencies.
- Vendor archives, release downloads.
- Build plugins and transitive dependencies.

Verify:

1. Do package names/namespaces belong to permitted publishers?
2. Do resolvers prioritize private/public per policy or risk **dependency confusion**?
3. Are versions/digests/integrity locked in lockfiles and enforced on install?
4. Are there risks of **typosquatting** or namespace takeovers?
5. Do transitive dependencies or post-install scripts execute code?
6. Do SBOM/provenance/vulnerability data and finding policies exist?
7. Could registry credentials accidentally be sent to unauthorized hosts?
8. Are mirrors/proxies trustworthy with drift detection?

Never confuse **dependency vulnerability scans** with verifying **package provenance and publishing rights**. A package with zero CVEs can still suffer publisher compromise.

### 7.4. Dependency update automation

Bots opening PRs to update packages or workflows are helpful, yet:

- Bot PRs must still pass risk-appropriate reviews and required checks.
- Major releases, maintainer changes, or permission expansions demand deeper review.
- Never grant bots simultaneous power to edit policies, self-approve, and merge where governance forbids it.
- Generated lockfile diffs can be large; apply dependency provenance and integrity checks.
- Keep bot credentials narrowly scoped and rotatable.

A **green test** does not prove an updated dependency lacks malicious behavior or secret exfiltration inside install scripts.

## 8. Builds, artifacts, and provenance: repo trust extends to deploy

### 8.1. Why merging properly is not enough

Suppose commit `abc123` passed review and merged cleanly, yet CI builds:

- Execute on compromised runners.
- Pull actions from modified mutable tags.
- Fetch fresh packages from external registries without lock integrity.
- Pull source archives from altered mirrors.
- Upload images whose tags get overwritten afterward.

Deployed artifacts can **diverge from expectations for the approved commit**. Thus repository trust is part of the **delivery chain**, not finished at merge time.

### 8.2. Distinguishing evidence types

| Evidence/technique | Claims it can support | Does not guarantee on its own |
|---|---|---|
| Commit/review/merge records | Change entered branch per defined workflow | CI runner wasn't compromised |
| Signed tags | Tag object signed by policy-trusted identity/key | Tag ref stayed static or code is benign |
| Source digest / Git object ID | Concrete source input identified | Input was approved |
| SBOM | Component inventory for scoped artifact | Inventory exhaustive and malware-free |
| Build provenance attestation | Builder, source/inputs, commands/configs, subject attested per schema | Builder trustworthy if verifier skips trust anchors |
| Artifact digest | Bytes unchanged relative to expected digest | Expected digest wasn't swapped by attacker |
| Package/image signature | Identity/key signed object/digest per scheme | Signer was authorized for production publish |
| Deployment admission logs | Policy gate evaluated a condition set | No bypass paths or runtime drift exist |

### 8.3. Connecting SLSA, SSDF, and tools

Frameworks/practices like **SLSA** (build provenance and supply-chain integrity), **NIST SSDF** (secure software development), and repository analyzers like **OpenSSF Scorecard** serve as **reference models/control catalogs**, not certifications for a specific repo.

With signing/attestation mechanisms (e.g., the **Sigstore** ecosystem), verifiers must check **identity, issuer/trust root, subject artifact digest, builder/workflow, expected repository, and policy**. Simply fetching a signature or attestation object **is insufficient** if the verifier fails to bind it to organizational policy and the deploying artifact.

### 8.4. Provenance claims: fields to reconcile

A provenance verification policy can require:

- Artifact digest/subject **matches the deploying artifact exactly**.
- Builder/workflow identity belongs to the approved allowlist.
- Source repository identity and commit revision match target objects.
- Workflow definition sits at a permitted/governed revision.
- Build inputs/dependencies carry appropriate integrity and reviews.
- Attestation signature/provenance issuer chain verifies cleanly.
- No unapproved policy exceptions exist.
- Deployment environment/target matches release scope.

Strong provenance still **cannot fix flawed source reviews**. A malicious commit merged legitimately via a compromised maintainer produces an artifact with valid provenance. Therefore **reviews, repository governance, and build attestations** must work together.

### 8.5. Precise linkage from commit to production

~~~mermaid
flowchart LR
  R["Approved repository ID"] --> C["Reviewed commit ID"]
  C --> B["Trusted builder + workflow"]
  D["Pinned dependencies + tools"] --> B
  B --> A["Artifact digest"]
  B --> P["Provenance attestation"]
  P --> V["Verifier / policy gate"]
  A --> V
  V --> REG["Registry / approved release"]
  REG --> DEP["Deploy exact digest"]
  DEP --> AUD["Runtime/effective deployment evidence"]
~~~

If deployment uses a **mutable image tag** without digest verification, the chain breaks at the final link.

## 9. Security requirements for repository trust

### 9.1. From risks to testable requirements

A generic statement like **"Repositories must be trustworthy"** fails to specify what to test. Break it down by trust properties:

| Requirement ID | Illustrative requirement statement | Verification focus |
|---|---|---|
|---|---|---|
| **REPO-ID-01** | Production sources must originate from repository IDs/owners in the approved inventory | Canonical repo identity, origin substitution tests |
| **REPO-CHG-02** | Protected branch changes require approved reviews/checks unless under authorized emergency exception | Direct-push/bypass/stale-approval negative tests |
| **REPO-PR-03** | Untrusted PR code must never run with publishing/deployment secrets | CI event/runner permission tests |
| **REPO-IAM-04** | Human/bot credentials hold least privilege per role and scope | Effective permissions/credential reviews |
| **REPO-SIGN-05** | Release revisions verified per identity/signature policy if mandated | Invalid/unknown signer tests |
| **REPO-REF-06** | Builds/releases use immutable, approved source revisions; mutable refs insufficient | Tag/ref replacement scenarios |
| **REPO-DEPS-07** | External actions/dependencies/submodules obey approved source/integrity policies | Malicious source substitution tests |
| **REPO-BUILD-08** | Artifacts bind builder, workflow, source revision, and digest via valid provenance | Wrong source/builder/digest negative tests |
| **REPO-DEPLOY-09** | Production accepts only artifacts passing release/admission policies; no unapproved manual bypasses | Unauthorized manual deployment tests |
| **REPO-AUDIT-10** | Permission/rule edits, merges, publishes, and emergency overrides emit protected audit evidence | Event completeness/SoD tests |
| **REPO-RECOVER-11** | Repo/CI/token compromises trigger containment, key revocation, and clean rebuild/redeploy from trusted sources | Incident rehearsals/recovery drills |
| **REPO-DRIFT-12** | Effective repository/CI controls reconciled against approved baselines per triggers/cadence | Drift detection and exception handling |

**Numbers and thresholds**—reviewer counts, session TTLs, rotation windows, attestation formats, remediation SLAs—must derive from risk appetite, standards, and internal policies. Never invent arbitrary numbers just to look "SMART" if misaligned with architecture.

### 9.2. Sample requirement structure

> **[REPO-PR-03]** For workflows receiving code or metadata from unmerged/unapproved pull requests, runners must execute in contexts devoid of production secrets, publisher credentials, or deployment permissions, and must not pass executable artifacts to trusted release jobs without clearing verification gates. Prohibited actions must be blocked prior to sensitive execution and emit evidence per CI policy.

**Acceptance criteria:**

1. Untrusted PR tests still run permitted checks.
2. PR code cannot read privileged environment secrets via standard job contexts.
3. PR events cannot publish packages or deploy to production.
4. Modifying workflows/requested permissions inside a PR never self-grants release privileges.
5. Passing artifacts/caches from untrusted jobs into release jobs fails without passing integrity/provenance gates.
6. Audits capture workflow/revision/actor/job/permissions/outcome without exposing secrets.

**Verification methods:** Effective CI config reviews, permission matrices, authorized sandbox negative tests, artifact lineage, and production release policy reviews. Screenshots showing `permissions: read` are insufficient if **environment inheritance, manual approvals, or runner reuse** exist.

### 9.3. Requirements apply beyond application source code

A repository with clean app code can still harbor workflows that:

- Deploy from unreviewed branches.
- Pass cloud admin secrets into PR test scripts.
- Pull external actions from mutable tags.
- Skip verifying digests post-publish.
- Let admins edit branch rules without independent audits.

Write security requirements covering **repository settings, access management, build workflows, artifact generation, and deployment gates**, not coding standards alone.

## 10. Sample repository trust policy

### 10.1. Illustrative YAML of control requirements

This is an **educational template**, not a schema directly runnable on GitHub, GitLab, Bitbucket, or a specific policy engine. In practice, map to provider capabilities, effective settings, enterprise policies, and tests.

~~~yaml
repositoryTrustPolicy:
  id: REPO-TRUST-PAYMENTS-01
  version: "1.0"
  status: illustrative
  system: payments-platform
  environment: production

  ownerRoles:
    repository: Source Governance Owner
    security: Supply Chain Security Owner
    release: Release Authority
    risk: Payments Risk Owner
    verification: Security Assurance Team

  trustedRepository:
    providerReference: APPROVED-SCM-PROVIDER
    organizationIdReference: APPROVED-PAYMENTS-ORG-ID
    repositoryIdReference: APPROVED-PAYMENTS-REPO-ID
    canonicalOriginReference: APPROVED-ORIGIN-URL
    allowedMirrors: []
    approvedDefaultBranch: main

  sourceChanges:
    protectedRefs:
      - main
      - release-branches
      - release-tags
    approvalPolicyReference: REPO-CRITICAL-CHANGE-REVIEW
    requiredChecksReference: TRUSTED-CI-CHECK-CATALOG
    sensitivePaths:
      - ci-workflows
      - deployment-config
      - iam-policies
      - dependency-manifests
    policyOwnerReviewReference: SECURITY-OWNERSHIP-MATRIX
    bypassActorsReference: APPROVED-EMERGENCY-BYPASS-LIST
    forcePushPolicy: prohibited-on-protected-refs

  contributors:
    externalPullRequests: allowed-for-proposal-only
    untrustedCiPolicy:
      secretAccess: denied
      publishingPermission: denied
      deploymentPermission: denied
      runnerIsolationReference: UNTRUSTED-PR-ISOLATION
      cacheIsolationReference: CACHE-TRUST-BOUNDARIES

  buildInputs:
    sourceRevision: approved-immutable-commit-reference
    thirdPartyActions: approved-and-pinned
    dependencyRegistryPolicyReference: PACKAGE-SOURCE-POLICY
    submodulePolicyReference: SOURCE-ORIGIN-ALLOWLIST
    integrityVerification: required-by-input-type

  provenance:
    expectedBuilderIdentityReference: APPROVED-BUILDER-ID
    expectedWorkflowReference: TRUSTED-RELEASE-WORKFLOW
    subjectBinding: exact-artifact-digest
    sourceBinding: exact-approved-repository-and-commit
    verificationTrustRootReference: APPROVED-ATTESTATION-TRUST

  deployment:
    approvedRegistriesReference: PAYMENTS-REGISTRY-ALLOWLIST
    artifactSelection: verified-digest-only
    requireProvenanceCheck: true
    emergencyExceptionReference: SECURE-RELEASE-EXCEPTION-PROCESS

  audit:
    monitoredEvents:
      - repository-permission-change
      - branch-or-tag-policy-change
      - review-bypass
      - protected-branch-merge
      - release-tag-publish
      - workflow-secret-use
      - artifact-publish
      - deployment-admission-decision
    protectedEvidenceReference: SUPPLY-CHAIN-AUDIT-STORE

  assurance:
    acceptanceTestIds:
      - TEST-UNAUTHORIZED-DIRECT-PUSH
      - TEST-CODEOWNERS-REVIEW-REQUIRED
      - TEST-UNTRUSTED-PR-NO-PUBLISH
      - TEST-REF-REPLACEMENT-REJECTED
      - TEST-WRONG-BUILDER-PROVENANCE-REJECTED
      - TEST-WRONG-DIGEST-DEPLOY-REJECTED
      - TEST-POLICY-DRIFT-DETECTED
    evidenceReferences:
      - EV-EFFECTIVE-REPO-RULES
      - EV-PR-ISOLATION-TESTS
      - EV-PROVENANCE-ADMISSION-TESTS
    assessmentStatus: NOT_ASSESSED
    knownGaps:
      - legacy-manual-release-path-needs-review
~~~

**How to read properly:** `requiredChecksReference` or `subjectBinding` expresses intent/requirements. Concluding compliance requires **effective provider settings, workflow run records, signature/provenance verification, and negative tests**. `assessmentStatus: NOT_ASSESSED` is intentional because sample YAML **is not evidence**.

### 10.2. Minimum fields of an approved source record

~~~yaml
approvedSource:
  sourceId: SRC-PAYMENTS-CORE-01
  canonicalRepositoryId: SCM-ORG-001/REPO-042
  canonicalOriginReference: APPROVED-SCM-ORIGIN
  businessService: payments-platform
  classification: production-critical
  trustedReleaseRefs:
    - main
    - protected-release-tags
  maintainerApprovalGroup: PAYMENTS-MAINTAINERS
  securityApprovalGroup: SUPPLY-CHAIN-SECURITY
  builderIdentityReference: BUILD-PAYMENTS-APPROVED
  artifactRegistryReference: REG-PAYMENTS-PROD
  deploymentPolicyReference: POLICY-PROD-ADMISSION
  lastReviewEvidenceReference: EV-REPO-ACCESS-REVIEW-042
  currentAssessment: NEEDS_RUNTIME_VERIFICATION
~~~

Never rely on a static record stored in Git under the same edit permissions as source as the **sole trust anchor**. Use proper policy/approval governance and verify effective drift.

## 11. Designing a repository trust test suite

### 11.1. Verification layers

| Layer | Must prove | Example evidence |
|---|---|---|
| **Design effectiveness** | Trust boundaries and controls are comprehensive and aligned with threat model | Source inventory, threat model, approved policies, architecture review |
| **Implementation** | Repository/CI/registry settings enforce policy within scope | Effective rules, permissions, workflow configs, admission policies |
| **Operational effectiveness** | Actual changes, merges, builds, and deploys across period obeyed gates | Audit logs, PR records, provenance, build and deploy traces |
| **Failure-path assurance** | When signers, registries, policy engines, or CI fail, insecure fallbacks do not trigger | Fault injection/negative tests, runbooks, remediations |
| **Evidence integrity** | Attestations and logs retain provenance, access controls, and retention | Verification logs, independent audits, immutable references |

A security review can confirm **sound design** without proving operational adherence. Never infer "protected branch configured" means "every production change was reviewed."

### 11.2. Critical negative tests

- Read-only account attempts **direct push** to protected branch → blocked.
- Contributor with write access (no bypass) attempts **force-push or deleting protected ref** → blocked.
- PR alters a security-sensitive file post-approval → approval validity follows policy.
- Account outside CODEOWNERS tries merging sensitive workflow edits → gate blocks per rule.
- Untrusted PR runs tests trying to exercise **publishing permissions** in sandbox → privileges withheld.
- PR artifact/cache fed into trusted publishing stage → provenance/integrity gate rejects if invalid.
- Build attempts referencing unpinned third-party action → policy check blocks.
- Source from uninventoried fork/mirror → release gate rejects.
- Release tag moved post-approval → digest/source revision mismatch detected.
- Artifact sharing name/tag yet different digest → production admission rejects.
- Validly signed attestation with wrong **builder identity/repository ID** → rejected.
- Manual deployment lacking provenance approval → rejected/requires approved exception.
- Admin edits branch rules unapproved → alert/finding and audit event raised.

Tests altering rules/refs or touching production secrets require **authorized sandbox environments**, rollbacks, and stop conditions. Never test real systems using unauthorized accounts.

### 11.3. Positive tests

Testing only DENY paths could miss a broken system that rejects all releases. Verify:

1. Valid PR passes proper reviewers and trusted checks.
2. Approved commit builds on a policy-trusted builder.
3. Artifact carries valid provenance bound to exact source/digest.
4. Verified artifact publishes to an allowed registry.
5. Production admission accepts the **exact approved artifact**.
6. Emergency workflow executes only with true authorization, time-bound access, and audit.

### 11.4. Illustrative Gherkin

~~~gherkin
Feature: Repository trust and software release assurance

  Scenario: A protected branch cannot be updated without approved review
    Given the production repository has an approved protected branch policy
    And developer D has no bypass authority
    When D attempts a direct protected-branch push
    Then the update must be rejected
    And an auditable enforcement result must be available

  Scenario: Security-sensitive workflow changes require the proper owners
    Given a PR modifies a protected release workflow file
    And the PR lacks the required authorized owner approval
    When a merge is requested
    Then the merge must be blocked according to the approved rules
    And no production release must originate from that unapproved change

  Scenario: New unreviewed changes invalidate approval when policy requires it
    Given a PR was approved at commit C1
    And the approved repository rule requires reapproval after new commits
    When a new commit C2 modifies the PR
    Then C1 approval must not authorize C2 automatically
    And the required review must be obtained before merging

  Scenario: An untrusted pull request cannot publish a production artifact
    Given contributor X submitted code from an external fork
    And the PR validation job runs in the approved untrusted context
    When the job attempts to use production publishing permissions
    Then privileged permissions must not be available
    And no production artifact must be published from that job

  Scenario: An unapproved source repository cannot become a release input
    Given the release policy has an approved repository identity
    And source revision C2 comes from a different unapproved repository
    When a build is submitted for trusted production release
    Then the source identity check must reject the request
    And the rejection must be recorded

  Scenario: Replacing a release tag cannot silently change the selected commit
    Given a release was approved for source commit C1
    And the release reference is later made to point to C2
    When the release gate validates the source revision
    Then it must not treat C2 as the approved commit
    And it must require a new approved decision or reject the release

  Scenario: Incorrect builder provenance prevents deployment
    Given an artifact digest matches the expected artifact identifier
    And its provenance identifies an unapproved builder identity
    When the production admission verifier checks the artifact
    Then the artifact must be rejected according to policy
    And the builder mismatch must be auditable

  Scenario: Artifact names cannot override content digest policy
    Given an image tag has previously been approved
    And the registry now resolves the tag to a different digest
    When production deployment requests the image
    Then the deployment gate must verify the exact approved digest
    And an unapproved digest must not be deployed

  Scenario: Approved revision and provenance can pass the release gate
    Given a change passed required reviews and trusted checks
    And an approved builder produced an artifact with verified provenance
    And the artifact digest matches the approved release decision
    When production admission evaluates the artifact
    Then it may be accepted according to release policy
    And the commit-to-artifact-to-deployment evidence must be traceable

  Scenario: Repository settings drift is detected
    Given production branch and repository permissions have an approved baseline
    And a controlled test changes a sensitive effective setting
    When the repository trust drift monitor evaluates the settings
    Then the unauthorized deviation must be detected
    And a finding or alert must be routed to the control owner

  Scenario: An emergency bypass is not an unlogged allow-all
    Given the approved emergency process requires scoped approval and audit
    When a privileged operator invokes an emergency repository override
    Then the operation must remain within the approved scope and duration
    And an independent audit record must be produced
~~~

**Note:** This Gherkin is **not an executed test**. Written test descriptions do not prove effective gates; capture expected/actual results, test environments, actor permissions, active rules, workflow revisions, and artifact/run identifiers.

### 11.5. Evidence to verify per test

A negative push test claiming "properly blocked" needs:

1. Test principal identity, effective permissions, and repository ID.
2. Baseline policy, version, and effective rules at test time.
3. Tested branch/ref and attempted operation.
4. Backend/server enforcement response, not merely a UI alert.
5. Proof the protected ref stayed unaltered.
6. Audit event, timestamp, and test run reference.
7. Other bypass actors still active or untested.

Similarly, a passing provenance test must verify **signature/trust root, builder, repository identity, commit, artifact digest, and actual deployed digest**—not just parsing JSON for `verified: true`.

## 12. Reviewing every permission and bypass path

### 12.1. Effective access matrix

Build a matrix with columns:

| Actor | Create PR | Merge protected | Edit rules/secrets | Publish artifact | Deploy production |
|---|---|---|---|---|---|
| External contributor | Allowed proposal | No | No | No | No |
| Developer | Within project | Only via gate | No, unless approved scope | Usually no | Usually no |
| Maintainer | Yes | Via protected rules | Limited/approved | According to role | Separate gate |
| Build CI identity | Not required | No | No | Build output only | No |
| Publisher identity | No | No | No | Scoped registry | No |
| Deployment identity | No | No | No | No | Verified digest only |
| Repository admin | Administrative scope | Overrides only via governed process | Sensitive, logged | Not implicitly | Not implicitly |

This is an **illustrative permission model**; replace with actual provider roles, group inheritance, bot integrations, environment protections, and emergency permissions.

### 12.2. Hunting bypasses on the merge path

- Can someone push directly to the default branch via SSH token?
- Is a service account allowlisted to bypass?
- Can an integration app push without required reviews?
- Can required check names be altered to match a dummy workflow?
- Can someone toggle branch rules off, push, and re-enable them?
- Do merge queues or automerge skip checking the "latest commit"?
- Can someone edit CODEOWNERS to self-assign as reviewer?
- Can a release be built from an unprotected branch?

### 12.3. Hunting bypasses from build to production

- Can someone push packages manually via registry CLI?
- Are there alternate deployment channels: hotfix, maintenance, emergency, rollback?
- Can deployments resolve by tag without matching digests?
- Can someone upload an artifact with fake unsigned provenance JSON?
- Can someone edit KMS/signing trust policies or builder allowlists?
- Can production ever receive an artifact built from a fork/PR?
- Could secrets in runners or external actions be abused?
- Can artifacts promote across environments without verifying identity and scope?

**Rarely used special paths still demand review** if they can modify production. Assurance aims at *complete mediation* along the release path.

## 13. Auditing and telemetry for repository trust

### 13.1. Critical events

An audit trail may include:

- Repository creation/rename/transfer/archive/deletion.
- Branch/tag rule changes and bypass events.
- Collaborator/team permission grants, revocations, and admin privilege edits.
- PR creation, review, approval, dismissal, and merge.
- Sensitive file edits (workflows, IaC, policies, lockfiles, CODEOWNERS).
- CI workflow runs, actors/events, source revisions, runner contexts, and permissions.
- Secret accesses/grants, OIDC identity issuance, and privileged credential use where supported.
- Artifact publications, digests, and builder/provenance references.
- Deployment approvals/admissions, effective artifact digests, and target environments.
- Emergency actions, key/token revocations, and incident responses.

Not every platform provides identical fields. Maintain a **gap register or compensating telemetry** if audit sources are incomplete rather than claiming full collection.

### 13.2. Protecting logs and secrets

- Audit stores should separate write/delete access from principals able to edit repositories/releases.
- Logs need timestamps, actor references, scopes, actions, outcomes, and correlation IDs.
- Never log tokens, private signing keys, raw secrets, or unnecessary sensitive source contents.
- Logging pipeline outages require monitoring and behavior per approved policies.
- Retention/availability must meet approved compliance and incident-investigation needs.
- Evidence access requires role/need-to-know permissions and integrity controls.

A UI screenshot showing "branch protection enabled" does not prove **continuous enforcement throughout the period** without history/change audits and runtime checks.

### 13.3. Correlating source, build, and deploy

An illustrative audit chain:

~~~text
Source repository: SRC-PAYMENTS-CORE-01
PR record: PR-2471 (reviewed + required checks at approved revision)
Merged commit: COMMIT-ID-C2471
Trusted workflow run: RUN-9017
Builder identity: BUILD-PAYMENTS-APPROVED
Artifact subject digest: SHA256-DIGEST-ART-9017
Provenance verification: VERIFY-ART-9017 (policy version PV-3)
Release decision: REL-PAYMENTS-2026-11
Deployment admission: DEP-ADMIT-501 (accepted exact digest)
Production runtime inventory: running SHA256-DIGEST-ART-9017
Independent audit reference: AUDIT-SUPPLYCHAIN-501
~~~

All IDs are **illustrative placeholders**, not valid codes in a real system. Supply real digests, signatures, and logs in deployment.

## 14. Evaluating assurance evidence and coverage

### 14.1. Which evidence suffices for which claim?

| Claim | Suggested minimum evidence | Limitations |
|---|---|---|
| **Source repo belongs to approved owner** | Canonical provider/repo ID, approved inventory, owner review | Ownership could transfer post-review |
| **Protected branches enforced** | Effective rules, actor permission matrix, negative push/merge tests | Admin/bot bypasses might remain untested |
| **Sensitive edits reviewed** | CODEOWNERS/rules, sample PRs, approval timing, diffs | Reviews may be rubber-stamped or accounts compromised |
| **Untrusted PRs lack publish rights** | CI event configs, effective token scopes, sandbox negative tests | Other runners/cross-job artifact paths may be uncovered |
| **Release source is approved commit** | PR/merge records, exact commit SHA, ref history, source selection logs | Build inputs may pull external dependencies |
| **Artifact built by trusted builder** | Signed/verified provenance, builder/workflow ID, source revision, artifact subject | Builder could be compromised if trust model lacks depth |
| **Deployed artifact matches approved build** | Admission result, approved digest, runtime deployment digest | Post-deploy runtime mutation/side-loading unassessed |
| **Controls operated across period** | Time-window audit sampling, drift logs, incidents/overrides, test results | Samples do not prove every single point in time |
| **Repository compromise contained** | Incident timeline, revoked credentials, impact scan, clean rebuild, deploy evidence | All consumers/transitive artifacts may remain unverified |

### 14.2. Verified coverage and population completeness

Suppose the inventory lists **24 production-relevant repositories**:

- 15 repositories have access/rule reviews, negative tests, and release lineage in scope.
- 4 repositories have branch rules yet untested for bot/admin bypasses.
- 3 repositories are inventoried only, with unreviewed effective controls.
- 2 repositories carry active, approved exceptions for legacy releases.

Against the denominator of **24 known repos**:

~~~text
Known repository population = 24
Verified coverage in defined scope = 15 / 24 = 62.5%
Configured but unverified = 4
Not assessed = 3
Exception active (not PASS) = 2
~~~

**62.5% does not mean "62.5% of the software supply chain is secure."** It is merely coverage within the known repository set under stated controls. If builds still pull uninventoried external actions, submodules, or packages, *population completeness* is unestablished.

### 14.3. Key metrics

| Metric | Meaning | Caveats |
|---|---|---|
| **Approved-repo coverage** | Repos with owners and trusted source records | Incomplete inventory inflates ratio |
| **Effective branch-rule coverage** | Production refs with actual protective settings | Rules configured yet bypassable |
| **Review enforcement coverage** | PRs to protected branches with proper checks/approvals | Sampling only a subset/period |
| **Privileged identities** | Admins, bots, and deploy tokens by scope | Low count ≠ least privilege |
| **Untrusted CI isolation tests** | PR test environments verified free of privileged secrets | Staging tests may miss some CI events |
| **Pinned external inputs** | Actions, submodules, dependencies with immutable references | Pinning malicious origins stays unsafe |
| **Artifact provenance verification** | Releases with verified attestations and subject digest match | Attestations without trust-root checks are meaningless |
| **Deploy digest consistency** | Runtime running exact verified artifact digests | Manual/recovery bypass paths |
| **Policy drift latency** | Time from unapproved edit to detection/containment | Zero detections may mean blind monitoring |
| **High-risk repo findings** | Gaps in critical pipelines/IAM/policies | Weight by impact, not raw count |
| **Exception exposure** | Bypasses with approvals, scope, expiry, monitoring | Exceptions never count as PASS |
| **Evidence freshness** | Reviews/tests matching current releases/settings | Stale evidence misrepresents current state |

### 14.4. Grounded audit sampling

An operational sampling check over a period may:

1. Lock the **population** of PR merges and release deployments from independent logs.
2. Sample by risk: workflow/IaC/security policies, bot-initiated merges, emergency releases, routine edits.
3. For each sample, reconcile **PR approval, required checks, commit, builder, artifact digest, provenance, deployment**.
4. Inspect outliers: direct pushes, off-hours releases, bypass events, policy drift, unapproved artifacts.
5. Record sample size, period, selection criteria, missing logs, and limitations.

Never sample only "clean" UI-merged PRs and conclude **no other path exists**. Cross-check against **Git ref changes, deployment logs, and registry publish records**.

### 14.5. Claim–Argument–Evidence–Limitations

Example bounded claim:

> **Claim:** Within the scope of Payment Core production release R-42, the source revision built resided on a protected branch and received approvals under rules verified at release time; the deployed artifact digest carries valid provenance from an allowlisted builder/workflow.
>
> **Argument:** Repository identity matched the approved inventory, branch rules and reviews governed merged commits; build trust policies bound source and builder to the artifact digest; deployment gates verified digest/provenance.
>
> **Evidence:** Repo ID, effective rule snapshot/history, PR approvals, commit ID, CI run, signed provenance verification report, registry artifact digest, and production admission log.
>
> **Limitations:** The claim does not prove zero vulnerabilities in code, complete safety of transitive dependencies, or verification of out-of-scope emergency/manual deployment paths.

Claiming **"100% of repositories are trustworthy"** requires explicit definitions of trust, population, assessment period, and sufficient evidence; a single dashboard score rarely supports it.

## 15. Case study: green pipeline, yet released artifact was swapped

### 15.1. Context

A fictional company runs **Payment Core** on an SCM and CI/CD platform. All changes to `main` pass PR reviews. The release pipeline builds an image, publishes it to a registry, and deploys using tag `payment-api:latest`.

Initial design:

1. Repo has protected branches and required CI checks.
2. Maintainers review PRs, yet **workflow files and CODEOWNERS are not marked as sensitive paths**.
3. A CI job runs PR tests and uses a **shared runner workspace/cache**.
4. The release workflow invokes an external CI action by **mutable tag**.
5. The registry allows the publisher bot to **overwrite existing image tags**.
6. Production deployment checks only image tag and repository name, skipping digests and provenance.
7. Logs record only "workflow succeeded" and "deployment succeeded," lacking commit→artifact binding.

### 15.2. Hypothetical threat chains

An attacker holds PR submission rights; concurrently, an upstream owner could alter an external action version referenced by the pipeline. These are **two distinct risk sources** that can coexist without assuming a single attacker controls both.

Threat model test scenarios:

- Path A: Untrusted PR modifies build/test scripts. If runners hold shared privileged credentials or trusted jobs reuse unverified artifacts/caches, scripts can impact the release path.
- Path B: External action using a mutable tag has its content swapped after initial review; the workflow calls the old tag and runs new code.
- Path C: A principal with registry push access replaces the image under `latest`, while production skips digest verification; deployment pulls an unapproved artifact.

Each path requires separate testing; a PR-injection test **does not prove** action pinning or registry digest policies work.

### 15.3. Trust boundary failure map

| Boundary | Flawed assumption | Potential consequence | Required control |
|---|---|---|---|
| **PR → CI** | PR test code is safe because scanners ran | Privileged untrusted execution | Isolated untrusted runners, zero secrets |
| **CI → External action** | Named tag implies immutable source | Third-party code substitution | Pin exact reviewed revisions + update governance |
| **CI cache → Release job** | Internal CI caches are inherently trusted | Artifact/cache poisoning | Trust-level isolation, output verification |
| **Build → Registry** | Publisher bot cannot be abused | Artifact pushes/replacements | Scoped credentials, immutable release policies |
| **Registry → Production** | Image tag identifies approved version | Wrong digest deployed | Exact digest + provenance verification |
| **Repo admin → Policy** | Only PR developers pose threats | Admins alter rules/bypass audits | SoD, monitoring, independent audits |

### 15.4. Redesign

**Control 1 — Trusted source identity:** Approved repo IDs/owners tracked in source inventory; all release builds bind exact commit IDs.

**Control 2 — Effective branch/owner protection:** Branches and release refs protected; workflows, IaC, and CODEOWNERS marked sensitive paths. Bypasses/admin edits governed and audited.

**Control 3 — PR isolation:** Untrusted PRs test only in read-only secret-less contexts; trusted release jobs accept **verified inputs**.

**Control 4 — External input policy:** External actions and build tools require approved sources, pinned revisions, and update reviews; never execute scripts pulled via mutable tags.

**Control 5 — Artifact lineage:** Trusted builders emit attestations evaluated by verifiers against approved trust anchors, binding commit, workflow, builder, and artifact digest.

**Control 6 — Registry/deploy:** Production uses exact digests, restricted publisher permissions, admission policies, and audits.

**Control 7 — Monitoring:** Alert on repo settings drift, bypasses, anomalous registry pushes, mismatched digests, and provenance failures.

### 15.5. Testing and verification

| Test ID | Scenario | Expected |
|---|---|---|
| **T-01** | PR edits sensitive workflow without owner review | Merge/release blocked |
| **T-02** | PR test tries exercising production publisher identity | Privilege absent |
| **T-03** | Build references unpinned external action | Policy gate detects/blocks |
| **T-04** | Spoofed attestation with wrong builder/repo | Verification rejects |
| **T-05** | Tag `latest` points to digest differing from approved release | Admission rejects digest mismatch |
| **T-06** | Registry bot holds overly broad rights | Finding/access review reduces scope |
| **T-07** | Unapproved admin bypasses branch rule | Alert/evidence and escalation |
| **T-08** | Approved commit + trusted builder + valid provenance | Artifact admitted, traceable deployment |

### 15.6. Supportable assurance conclusion

Before remediation:

> **Supported claim:** Routine changes merged into protected branches via standard PR paths passed reviewers and required checks at observation time.
>
> **Evidence:** PR history, rule snapshots, CI checks.
>
> **Limitations:** Insufficient evidence protecting source→runner→external action→artifact→production; risks include privileged PR execution, mutable actions/tags, and missing provenance admission.
>
> **Action:** Open findings, fix permissions and controls, test bypass/failure paths before expanding claims.

Post-remediation, conclude release chain compliance only for verified **sources, builders, artifacts, registries, deployments, and periods**. A "green" pipeline never replaces tests binding artifacts to exact approved commits.

## 16. Responding when a repository or build pipeline is compromised

### 16.1. Indicators requiring investigation

- Unapproved commits/tags/releases or commits from unfamiliar actors.
- Abnormal edits to branch protections, CODEOWNERS, workflow permissions, or registry policies.
- Unexpected outbound traffic, secret accesses, or action executions on CI runners.
- Artifact digests differing from expected builds or failing attestation verification.
- Publisher tokens used outside expected workflows/environments.
- New releases exhibiting behavior mismatching code reviews or business logic.
- Unrecorded changes to repository URLs/mirrors/ownership.

A single alert may be a false positive; triage with **evidence, scope, and impact**.

### 16.2. Containment

Depending on severity and authority, incident commanders may decide to:

1. Halt publishing/deploying from suspect origins.
2. Revoke/rotate compromised human/bot credentials, OIDC trust bindings, or signing identities.
3. Disable untrusted CI workflows/runners.
4. Preserve Git refs, PR/review histories, audit logs, and builder/provenance evidence.
5. Assess published artifacts/packages and potentially impacted consumers.
6. Notify owners of downstream systems/third parties per incident procedures.
7. Restrict audit evidence access to protect chain of custody.

Never casually delete repositories or rewrite Git history before **preserving forensic evidence**, unless authorized under an approved incident plan.

### 16.3. Scoping and impact analysis

Determine:

- Compromise window: when could the account/runner/policy have been seized?
- Which source commits/tags/branches were touched?
- Which repository settings changed?
- Which workflow runs touched secrets/builder identities?
- Which registry artifacts published during the suspect window?
- Which runtime deployments use affected digests?
- Did dependency consumers or mirrors pull affected artifacts?
- Could compromised signers have issued attestations?

**Reverting a commit** is insufficient if attackers already published artifacts, stole credentials, or altered release policies. Audit the entire downstream chain.

### 16.4. Safe recovery

1. Restore source revisions from a **verified clean trust anchor** (never pick a branch merely "looking right").
2. Re-audit contributor permissions, branch rules, workflows, external actions, and dependencies.
3. Revoke/rotate compromised tokens, keys, and publish identities; assess impact on prior signers.
4. Rebuild via trusted builders/clean runners with verified inputs.
5. Publish **new artifact digests** with proper provenance.
6. Redeploy exact verified digests via admission policies.
7. Verify runtime states, audit logging, security controls, and business invariants.
8. Monitor consumers still running affected artifacts and notify/replace per policy.
9. Record timeline, actions, decisions, impact, residual risk, and post-incident review.

Never "recover" by enabling allow-all, disabling signature verification, or re-pushing the same tag without verifying digests.

### 16.5. Recovery drills and evidence

Drills can simulate:

- Revoked admin tokens.
- Untrusted workflows detected.
- Artifacts carrying wrong-builder provenance.
- Image tags swapped to new digests.

Expected: unauthorized paths blocked, incident triage captures evidence, trusted releases still succeed, and production restores exact artifacts. Exercises must be authorized without data loss or out-of-scope outages.

## 17. Governance, RACI, and change control

### 17.1. Roles

| Role | Responsibilities |
|---|---|
| **Repository/system owner** | Maintain repo inventories, ownership, and source-use policies |
| **Security/supply-chain architect** | Threat modeling, trust boundaries, technical requirements |
| **Developer/maintainer** | Code reviews, dependency updates, secure change proposals |
| **SCM organization administrator** | Manage repo/team permissions, branch/rules, and security settings |
| **CI platform owner** | Runners, event permissions, token scopes, workflow isolation |
| **Build/release engineer** | Approved builders, provenance, artifact generation, and publishing |
| **Artifact registry owner** | Publisher identities, retention, immutability/overwrite policies, audits |
| **Deployment/platform owner** | Admission policies, verified digests, environment permissions |
| **Risk owner** | Residual risk, authority to approve exceptions |
| **Security assurance/QA** | Independent verification, test plans/evidence, and findings |
| **Incident commander** | Containment, forensic preservation, and recovery coordination |
| **Internal audit** | Independent assessment within assigned scope |

### 17.2. Sample RACI

RACI: **R** Responsible, **A** Accountable, **C** Consulted, **I** Informed.

| Activity | Repo owner | Security | CI/release | Platform | Assurance |
|---|---|---|---|---|---|
| Repo identity & source inventory | **A/R** | C | C | I | C |
| Branch/CODEOWNERS & role policies | **A/R** | C | C | I | C |
| Untrusted PR & dependency threat modeling | C | **A/R** | R | C | C |
| Runner permissions & separation | C | C | **A/R** | C | C |
| Build/provenance verification | C | C | **A/R** | R | C |
| Deployment admission | I | C | R | **A/R** | C |
| Independent negative/failure tests | C | C | C | C | **A/R** |
| Security incidents/remediation | R | R | R | R | C |

**Risk acceptance** must align with real governance and authority; this RACI is an example and does not authorize someone who can merge PRs to accept risks.

### 17.3. Emergency releases and break-glass

Production incidents may require rapid hotfixes. Yet emergency paths must:

- Use dedicated identities and defined scenario approvals.
- Limit repository, artifact, target environment, actions, and duration.
- Avoid completely dropping artifact integrity/trust-chain checks when safe alternatives exist.
- Trigger independent audits and alerts.
- Undergo retrospective review, temporary privilege cleanup, and post-release testing.
- Document which checks may pause, compensating controls, and authority.

Emergency releases are not a "backdoor" permitting arbitrary unverified artifact deployments.

### 17.4. Triggers requiring repository trust re-review

- Repo owner/org transfers, URL changes, or provider migrations.
- Changes to permissions, teams, maintainers, CODEOWNERS, and admin bots.
- Changes to protected branches/tags, required checks, or merge strategies.
- Changes to events/runners, caches, workflow files, or secret configs.
- Adding third-party actions, submodules, package registries, languages/build tools.
- Changes to artifact registries, publisher identities, signing/attestation trust roots.
- Changes to production admission, emergency procedures, or deployment routes.
- Credential compromises, dependency incidents, anomalous releases, or audit findings.
- Changes to policy versions, compliance scopes, data classifications, or system criticality.

Triggers should map **change → affected trust boundaries/requirements → tests → evidence → decision**, not just emit generic "check supply chain" reminders.

## 18. Common mistakes

| Mistake | Why insufficient or dangerous | Improvement |
|---|---|---|
| "Repo sits in official org so it's trusted." | Owners can be compromised; broad edit rights | Approved identities, permissions, and evidence |
| Trusting repo name/URL over canonical identity | Typosquatting, transfers/renames, mirror confusion | Provider repository IDs + allowlists + migration reviews |
| Treating commit hashes as safety certificates | Hashes identify content, not approval | Verify approved origins/reviews and policies |
| Signed commit = secure code | Signers/keys can be compromised; bugs exist | Trust policies + code reviews + tests + provenance |
| Git tags are immutable | Refs can move unless protected | Protected refs + exact commits/digests |
| Branch protection exists yet bypass actors broad | Admins/bots can push/merge directly | Effective bypass reviews + negative tests |
| CODEOWNERS file = enforcement | Missing required-owner rules or bad patterns | Empirically test ownership enforcement |
| Green required check = safe code | Checks may be edited/bypassed or narrow | Protect workflows/checks; risk-based security tests |
| Running untrusted PRs with privileged tokens | Unreviewed code abuses CI secrets | Isolate PR jobs, least privilege |
| Shared runners/caches across trust levels | Untrusted builds leave artifacts/credentials | Runner/cache isolation and clean environments |
| Third-party actions use mutable version tags | Upstream code changes silently | Pin exact revisions, source reviews, update workflows |
| Scanning only dependency CVEs | Misses publisher compromises or substitutions | Source integrity, namespace controls, provenance |
| SBOM = clean code | SBOMs list components, may miss items, skip behavior | Verify SBOM provenance + vulnerability/behavior analysis |
| Attestation file exists = verified | Attestations may be unsigned or lack identity checks | Verify trust roots, builders, repos, and artifact digests |
| Deploying image tags instead of digests | Tags can swap to different artifacts | Immutable approved digest admission |
| Reviewing merges while ignoring publishers/registries | Builds or registries can swap artifacts | End-to-end commit→build→artifact→runtime evidence |
| Bots hold full org/admin privileges | Compromise spreads across repos | Scoped short-lived credentials + SoD |
| Admins edit rules and delete audits | Hard to prove bypasses or incidents | Independent logging and privileged access reviews |
| Exceptions counted as PASS | Risks remain unmitigated | Track exception status, owner, expiry separately |
| Relying solely on settings screenshots | Fails to prove continuous operation | Effective configs, histories, negative tests |
| Equal controls on every repository | Criticality/impact differ | Risk-tiered requirements and test coverage |
| "Green" CI proves production runs source | Artifacts swapped post-build or misdeployed | Provenance + runtime digest verification |
| Reverting commits suffices post-compromise | Secrets/publishers/artifacts stay impacted | Incident scoping, rotation, and clean rebuilds |
| Reporting 100% coverage with incomplete inventory | External inputs, mirrors, legacy releases omitted | Independent discovery + explicit limitations |

## 19. Practice exercises

### Exercise 1 — Mapping software delivery trust boundaries

A project has 20 developers, a private SCM repo, CI workers, a package registry, external actions, an artifact registry, and production deployment. Developers open PRs; one bot both merges and deploys.

**Task:** Draw a DFD/trust graph showing **repo identity, untrusted PRs, protected branches, build inputs, artifact registry, and deployment gate**. Mark at least eight crossings where authority, identity, or integrity changes.

**Self-check:** Did you mark **bot privileges** and **control-plane settings** as trust boundaries, not just code paths?

### Exercise 2 — Repository identity and tag replacement

A release was approved based on tag `v2.5` and a displayed repository URL. Post-review, the tag moved to a new commit; the repo had previously transferred orgs.

**Task:** Design a trusted source record, how to resolve canonical repository identity, compare exact approved commits against tags, and verify branch/release policies. Write acceptance criteria for tag replacement and repo transfers.

**Self-check:** Never treat commit signatures or tag names as proof of release approval.

### Exercise 3 — CODEOWNERS and workflow changes

A PR edits only CI workflow files, dependency lockfiles, and CODEOWNERS. A regular reviewer approves because "no app code changed."

**Task:** Analyze why this is a supply-chain-sensitive change. Specify risk-appropriate approvals/roles, negative tests for required owner reviews, stale approvals, and bypass actors. Propose code review evidence.

**Self-check:** Did you highlight that **workflow files control runner/release privileges** and CODEOWNERS can be neutralized if unprotected?

### Exercise 4 — Untrusted PRs in CI

A workflow runs unit tests from external forks on runners holding package-publish tokens and caches reused by trusted release jobs.

**Task:** Build a threat model where attacker capability is solely submitting PRs; propose **runner segregation, token scopes, secrets, cache namespaces, and artifact verification**. Write at least four authorized negative tests.

**Self-check:** Distinguish the PR author's privileges from the privileges of **the job executing PR code**; do not assume the attacker already has repo admin.

### Exercise 5 — Auditing dependency/submodule origins

An app uses private package `payment-internal`, a Git submodule, and a third-party CI action. The team has only a passing CVE scan.

**Task:** Review package namespace/registry resolution, lock integrity, post-install scripts, submodule URL/SHA, external action pinning, and publisher trust. Explain why CVE scans do not prove provenance.

**Self-check:** Did you cover **transitive inputs** and source policies, not just top-level manifests?

### Exercise 6 — Artifact provenance validation

An image carries the right release tag, matching registry digest, and attached provenance JSON; however, the builder identity is outside the allowlist.

**Task:** Describe how verifiers should check identity/trust roots, signed attestations, source repo+commit, workflows, and artifact subjects. Write expected behaviors for wrong builders, wrong digests, or unverified attestations.

**Self-check:** Do not merely read `verified=true`; require **cryptographic verification with strict policies**.

### Exercise 7 — Auditing bot and admin privileges

An integration bot holds admin rights across all repos, issues production deployment tokens, and can disable branch protection. Audit logs reside in the same account.

**Task:** Design an access matrix, SoD, short-lived credentials, independent audits, and break-glass governance. Write findings, risk scenarios, and retest criteria.

**Self-check:** Never treat developer MFA as sufficient protection for **bot credentials**.

### Exercise 8 — Deployment negative tests

Production deploys via a Kubernetes admission controller checking image repo names without verifying digests/provenance. A hotfix script can deploy directly.

**Task:** Write acceptance criteria and tests for **wrong source, wrong digest, wrong builder, unsigned/invalid attestation, and manual bypass**. Propose audit evidence linking deployed images to approved commits.

**Self-check:** Test both **routine and emergency deployment paths**, not just the happy CI path.

### Exercise 9 — Coverage calculation and assurance claims

An inventory lists 24 repositories: 15 verified, 4 configured yet untested, 3 not assessed, and 2 with active exceptions. One mirror and two legacy jobs remain uninventoried.

**Task:** Compute verified coverage across the **24 known repos** and explain why it misrepresents all build inputs. Write **Claim–Argument–Evidence–Limitations** reporting exceptions, gaps, unknowns, and high-risk sources separately.

**Self-check:** Never fold exceptions into PASS or say "x% of the supply chain is secure."

### Exercise 10 — Incident response for compromised maintainer

A maintainer account was compromised; the attacker could merge to protected branches, create release tags, and push packages to the registry for several hours.

**Task:** Write a scoping/containment runbook identifying affected commits/tags/workflows/artifacts/digests/consumers, revoking/rotating credentials, and rebuilding from clean source. Design post-recovery verification evidence.

**Self-check:** Never declare the incident over merely by reverting code; inspect **registry artifacts, downstream deployments, and signing identities**.

### Exercise 11 — Designing quality gates for critical changes

A financial-data software org wants dedicated policies for IaC, CI workflows, and access policies. Currently any single reviewer suffices for all changes.

**Task:** Design risk-tiered controls covering owner reviews, required checks, independent approvals, emergency exceptions, and release provenance. Specify which checks require **human review** vs. automation.

**Self-check:** Avoid hard-coding arbitrary reviewer counts; thresholds require **policy/risk owner** decisions.

### Exercise 12 — Designing continuous assurance

An org has 50 repositories across multiple SCM providers. Several changed owners, two new repos appeared, one action had its upstream tag shifted, and one project lacks build attestations.

**Task:** Define **inventory reconciliation, config drift detection, access reviews, attestation checks, alerts, owners, findings, and revalidation triggers**. Propose risk-based cadences and immediate escalation conditions.

**Self-check:** Every metric needs a clear denominator, never treating inventoried sources as verified.

## 20. Repository trust assessment checklist

### 20.1. Source identity and inventory

- **Source scope:** Are repos, forks, mirrors, submodules, LFS, and external code inputs inventoried?
- **Canonical identity:** Are repo IDs/orgs/hosts verified from authoritative sources?
- **Ownership:** Are system/service owners, maintainers, and security contacts clear?
- **Lifecycle:** Do repo transfers, renames, archives, deletions, and migrations trigger reviews?
- **Criticality:** Do repos holding app code, IaC, workflows, policies, or production secrets get flagged?
- **Revisions:** Do releases use exact approved commits/digests rather than mutable refs?

### 20.2. Contributors and review gates

- **Least privilege:** Are human, bot, and integration permissions limited to need?
- **Identity:** Do MFA/credential controls and offboarding revocations follow approved policies?
- **Protected refs:** Are branch/tag rules active and tested against direct pushes/force-pushes?
- **Required reviews:** Who reviews, who merges, and are SoD and CODEOWNERS enforced?
- **Sensitive files:** Do workflows, IaC, policies, manifests, lockfiles, and CODEOWNERS have owners?
- **Required checks:** Do checks run on exact revisions without arbitrary workflow tampering?
- **Bypasses:** Are admin/bot/emergency actors scoped, approved, and audited?
- **Review freshness:** Are post-approval content edits handled per policy?

### 20.3. CI/CD and external inputs

- **Untrusted PRs:** Is PR/fork code isolated from privileged secrets/publishing?
- **Runner isolation:** Are workspaces, caches, networks, ephemeral credentials, and trust levels enforced?
- **Workflow inputs:** Are PR metadata and file inputs prevented from becoming trusted shell code?
- **External actions:** Do third-party code items have approved origins and pinned revisions?
- **Dependencies:** Are registry priorities, namespaces, lock integrity, and provenance checked?
- **Submodules/LFS:** Are remote URLs/object integrity and transitive source trust verified?
- **Build identities:** Are builder/workflow identities protected and constrained?
- **CI audits:** Do workflow events, source commits, actors, and effective permissions leave evidence?

### 20.4. Artifacts and deployments

- **Artifact lineage:** Do source commits, builders, workflows, and build inputs link to artifacts?
- **Provenance:** Are signatures/trust roots, subject digests, builder/repo IDs, and policies all verified?
- **Registries:** Do publishers have least privilege; are artifact overwrites and mutable tags controlled?
- **Digests:** Does production deploy only exact verified digests per approved policy?
- **Admission:** Are wrong sources/builders/digests and unsigned/invalid provenance rejected?
- **Release paths:** Are manual, emergency, rollback, and alternate deploy routes controlled?
- **Runtime:** Are actual deployed digests reconciled against approved releases?

### 20.5. Evidence and continuous assurance

- **Requirements:** Does every critical risk scenario have testable requirements and acceptance criteria?
- **Verification:** Are positive, negative, bypass, drift, and failure-path tests run?
- **Scope:** Does evidence record release, environment, actor, effective configs, and period?
- **Audits:** Are changes to repos/rules/permissions/merges/publishes/deploys protected?
- **Secrets:** Are logs/evidence free of raw tokens, keys, or unnecessary sensitive data?
- **Coverage:** Are repo/build-input denominators clear, separating configured/verified/unknown/exception?
- **Findings:** Do findings track owners, risk impacts, exception expiries, remediations, and retests?
- **Incidents:** Do playbooks cover compromises, provenance scoping, credential rotation, and clean rebuilds?
- **Change triggers:** Do repo/owner/rule/workflow/dependency/vendor/builder changes trigger reassessment?
- **Claims:** Do conclusions rest strictly on evidence matching exact versions, scopes, and timeframes?

## 21. Summary

When reviewing a repository's trustworthiness, ask in sequence:

1. **Right origin?** With what evidence are repo owner/ID/canonical origin and revision verified?
2. **Who can change it?** Which humans/bots/admins can merge, edit rules, sign releases, or publish artifacts?
3. **Where does untrusted code execute?** Can PRs/forks, third-party actions, dependencies, caches, or runners cross into privileged contexts?
4. **How are merges gated?** Protected refs, review independence, CODEOWNERS, required checks, and bypass actors?
5. **Under what claims is the build trusted?** How are builder identity, workflows, source commits, dependency inputs, and provenance verified?
6. **Does production run the exact artifact?** Digests, admission, registry permissions, and actual runtime evidence?
7. **If one link is compromised,** can it be detected, isolated, revoked, and cleanly rebuilt from trusted sources?
8. **Is evidence sufficient?** Are there negative tests, effective settings, audit histories, and disclosed unverified limits?

**Key takeaway:** **Repository trust** is not blind faith in a Git server or a "verified" badge. It is a set of **verifiable security properties** spanning source identity, change authority, approved contents, CI execution boundaries, build integrity/provenance, and deployment paths. In **supply chain security assurance**, demonstrate a chain **source → authorized change → trusted build → verified artifact → controlled deployment**, probe **bypass paths and failure modes** that could break it, and document **claims, evidence, limitations, owners, and remediation/retesting** to sustain trust over time.
