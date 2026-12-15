# Source code classification: classifying source code and controlling sensitive data in repositories

## Learning objectives

After this lesson, learners will be able to:

1. Explain **source code classification** and distinguish **source code sensitivity** from **sensitive data embedded in code, configs, documentation, or change history**.
2. Identify source code assets across repositories, branches, commits, pull requests, local clones, CI/CD pipelines, artifacts, release packages, and code sent to third parties.
3. Establish source code classification criteria based on **intellectual property, security impact, personal info, authentication secrets, usage purpose, and sharing scope**.
4. Apply labels, set permissions, and enforce policies for source code, generated files, test fixtures, source maps, logs, and copies without relying solely on folder names or file extensions.
5. Combine detecting **secrets**, personal data, sensitive configs, and code exposure risks with **data minimization, masking/redaction, retention, deletion, permission revocation, and export controls**.
6. Design verification, approval, testing, and incident response workflows when source code or accompanying data is discovered shared out of scope.

> **Principle:** Source code is not merely text for compilation. It can contain **system secrets, business logic, security designs, test data, personal data, and intellectual property**. Accurate classification must tie to **content, context, exposure consequences, and actual propagation paths**, not merely file extensions.

This lesson belongs to the **Unstructured Data** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, focusing on inventorying, classifying, labeling, defining purpose and sharing limits, masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle.

## 1. What is source code classification?

**Source code classification** is the activity of determining **data types, sensitivity, and protection requirements for source code and related components**, enabling the organization to decide **who may read, modify, copy, build, release, and share them**.

There are two related yet distinct problems.

### 1.1. Problem A — Classifying the source code itself as an asset

For example:

- An open-source library approved for publication may be **PUBLIC**.
- Internal business service code containing unpublished pricing algorithms may be **CONFIDENTIAL**.
- Key-management logic, access policies, or critical infrastructure definitions may require higher protection depending on impact.
- Code containing trade secrets requires restricting sharing even without a single line of personal data.

Question to answer: **If unauthorized parties read or alter this code, what are the consequences for the organization, users, and systems?**

### 1.2. Problem B — Detecting sensitive data embedded *inside* code assets

For example:

- An API key hardcoded in a configuration file.
- A private key committed to Git.
- Support notes with real addresses copied into a test fixture.
- Debug logs containing JWTs or auth cookies saved as build artifacts.
- Environment files containing private endpoints, accounts, and secrets.
- SQL seed or sample JSON files holding real customer data.

Question to answer: **What types of data do this code, doc, or fixture contain, do they need to be kept there, and how must they be handled?**

**Important:** Labeling a file containing a secret as **HIGHLY_SENSITIVE** **does not make storing secrets in Git acceptable**. Typically the secret must be removed from code, moved to a secrets management solution, revoked or rotated if exposed, and copies handled per workflow.

### 1.3. Why is source code in the Unstructured Data chapter?

Source code has explicit syntax and technical structure, so it is **not completely unstructured in a syntactic sense**. However, from a **data discovery, DLP, and content governance** perspective, repositories contain diverse semi-structured or free-form files: code, comments, READMEs, JSON/YAML, SQL, notebooks, images, docs, and artifacts.

Data inventories cannot rely on a unified database schema to know what every file contains. Thus source code classification requires **combining repository metadata, content analysis, and business context**.

## 2. Assets that must be brought into scope

Not only `.java`, `.py`, or `.js` files are source code assets requiring protection.

| Asset group | Examples | What to examine |
|---|---|---|
| **Application code** | Controllers, services, repositories, frontends | Intellectual property, access control, accidentally embedded sample data |
| **Configuration** | YAML, JSON, properties, sample dotenv | Secrets, infrastructure details, insecure default configs |
| **Infrastructure as Code** | Terraform, manifests, pipeline configs | Network topology, IAM policies, resource locations, secret references |
| **Database/SQL** | Migrations, seeds, dumps used for tests | Sensitive schemas, real data, identifier values |
| **Tests and fixtures** | Unit tests, snapshot tests, CSV, mock JSON | Real user IDs, tokens, private content |
| **Notebooks / scripts** | Analytics notebooks, maintenance scripts | Embedded queries/data and saved outputs inside notebooks |
| **Technical docs** | README, ADR, runbooks, API examples | Internal endpoints, flow diagrams, privileged instructions |
| **Git history** | Commits, tags, branches, pull requests | Secrets deleted at HEAD still persist in history |
| **CI/CD** | Build logs, workspaces, caches, test reports | Build environments, tokens, artifacts holding code and data |
| **Build artifacts** | Source archives, debug symbols, source maps | Can enable reconstructing code and expose build details |
| **Copies** | Local clones, mirrors, forks, backups | Can exist outside the primary repository |
| **Support tools** | Issues, chats, pastes, AI coding assistants | Code snippets and context sent to external services |

An organization can have **hundreds of repositories**. Checking only the default main branch can miss many places already holding sensitive information.

## 3. Distinguishing labels to govern

Separate multiple metadata types rather than collapsing them into one single value.

| Attribute | Question | Illustrative example |
|---|---|---|
| **data_category** | What type of content is it? | SOURCE_CODE, AUTHENTICATION_SECRET, PERSONAL_CONTACT |
| **classification** | What protection tier is required? | INTERNAL, CONFIDENTIAL, HIGHLY_SENSITIVE |
| **asset_owner** | Who decides usage scope? | Payments Engineering Owner |
| **purpose** | What are the code or data used for? | APPLICATION_DEVELOPMENT, BUILD_RELEASE |
| **license / distribution status** | Are publication or redistribution rights granted? | PROPRIETARY, APPROVED_OPEN_SOURCE |
| **security_findings** | Are there secrets, personal data, or risky configs? | SECRET_EXPOSURE, REAL_TEST_DATA |
| **allowed_recipients** | Who may read or receive copies? | Dev team, CI runners, approved partners |
| **retention_policy_id** | Until when are code and copies retained? | RET_DEV_ARTIFACT_V1 |
| **review_state** | Has the decision been verified? | NEEDS_REVIEW, APPROVED |
| **provenance** | Where did content originate and how was it transformed? | Repo, commit, artifact ID |

**Licenses do not replace security classification.** An open-source library with redistribution rights may have an unpublished internal branch containing proprietary data or secrets. Conversely, a repository marked **private** does not guarantee freedom from over-collected data.

## 4. Risk-based source code classification scale

Organizations can define their own taxonomy. The table below is an **educational example**, not a mandatory standard.

| Level | Description | Examples | Typical protection requirements |
|---|---|---|---|
| **PUBLIC** | Approved for public sharing | Reviewed and released open-source code | Verify licenses, secrets, personal data, integrity |
| **INTERNAL** | Internal org use; low-moderate impact if mis-shared | Internal utilities without high-sensitivity content | Auth, group permissions, sharing controls |
| **CONFIDENTIAL** | Mis-sharing could cause significant harm | Unreleased product logic, commercial algorithms | Restricted repos, access reviews, export/partner controls |
| **HIGHLY_SENSITIVE / RESTRICTED** | Disclosure or tampering could cause severe impact | Critical security control code with sensitive config docs | Very narrow permissions, suitable environments, enhanced approvals and audits |

**Note:** A secret string may require handling a file at the highest level **during incident response**, yet the proper long-term decision is **removing the secret from the repository**, not keeping it in an "upgraded classification" repo.

### 4.1. Consequence-based assessment

Practical questions:

1. How severely does the code reveal algorithms, business strategy, or unpublished details?
2. Could an attacker reading the code increase system exploitation capability? Are there sensitive diagrams, endpoints, permissions, or execution details?
3. Are there authentication secrets, signing material, or real user data?
4. Does the code relate to critical systems, safety assets, or essential business functions?
5. If modified without authorization, how would builds or deployed systems be impacted?
6. Does the repository mix components of varying sensitivity?
7. Has a public release decision been approved, or is publication only under consideration?
8. Can impact be contained once copies are released or forked?

Code describing a security mechanism **does not automatically** become HIGHLY_SENSITIVE. Many public security libraries remain safe when properly designed. Assess **operational secrets, attached credentials, exploitability, and impact**, rather than relying on class names.

### 4.2. At what granularity to classify?

| Granularity | Usefulness | Limitations |
|---|---|---|
| **Organization/product group** | Sets default baseline policy | Too coarse for per-file handling |
| **Repository** | Sets permissions, workspace, default sharing | May contain files with higher sensitivity |
| **Path/directory** | Separates business or security modules | Files can be moved, copied, or embedded |
| **File** | Applies labels and policies per asset | Does not always reveal historical content |
| **Snippet/code block** | Identifies secrets and ultra-sensitive blocks | Hard to track across code edits; must tie to files |
| **Commit/PR** | Detects changes and content sent for review | Diffs may hold content already removed at HEAD |
| **Artifact/snapshot** | Controls files actually downloaded/distributed | Loses label metadata if pipelines do not propagate |

**Defensive policies** typically apply at a level suited to **the most sensitive content accessible via that path**, while still handling individual files and secrets separately to avoid turning entire repos into indefinite secret stores.

## 5. Classifying source code vs. classifying data inside code

### 5.1. Proprietary code without personal data

For instance, a custom internal routing algorithm holds commercial value. Even with zero PII, it can still be CONFIDENTIAL and shared only under appropriate licenses/contracts/approvals.

### 5.2. Public code contaminated with secrets

A project slated for open-source has normal code suitable for publication, yet has staging tokens committed in history. Before publishing:

- **Do not release immediately** simply because most code is public-eligible.
- Revoke/rotate tokens if exposure risk exists or per appropriate incident response.
- Strip secrets from the release copy and assess accessible copies/history.
- Audit other secrets, test data, and internal details.
- Release only after classification decisions, legal/license terms, and controls are verified.

### 5.3. Do not use real customer data to illustrate code

For example, a unit test contains real customer records to reproduce a delivery bug. The author may think "it's just test data," yet the repository has become **a new personal data store** cloneable by many developers, copied by CI, and replicated to hard-to-control mirrors.

The preferred solution is **synthetic fixtures** with equivalent properties: field lengths, special characters, edge cases, abnormal states, yet zero real identifiers.

## 6. Detecting sensitive info in repositories

A discovery workflow should combine multiple signals:

- **File types and paths:** configs, env files, SQL, notebooks, fixtures, scripts, docs.
- **Keywords and formats:** secret, token, private key, credential, email, phone, address; do not rely solely on names.
- **Secret scanning:** token patterns, structured strings, entropy checks where appropriate.
- **Syntactic/semantic analysis:** variables passed into loggers, DB connections, endpoints, export functions.
- **Data discovery/DLP:** fields or strings potentially representing personal data.
- **Metadata and context:** owner, public/private repo, branch, service scope, purpose.
- **History and copies:** old commits, tags, PR patches, caches, artifacts, and mirrors.

### 6.1. Recognizing secrets is more than searching for "password"

Example configuration **that must not be committed with real values**:

~~~yaml
# Illustrative anti-pattern - contains no real secret
payment:
  endpoint: "https://payments.example.invalid"
  api-key: "PLACEHOLDER_DO_NOT_USE_AS_CREDENTIAL"
~~~

This example uses a placeholder, not a real secret. The problem in real systems is **valid credentials embedded in source**, allowing anyone reading the repository, build logs, or copies to use them out of purpose.

Design version separating secrets:

~~~yaml
# Sample config keeping no raw secret in source code
payment:
  endpoint: "https://payments.example.invalid"
  credential-ref: "PAYMENT_API_CREDENTIAL_REF"
~~~

Real applications must retrieve secrets from a **controlled secrets management source**, permissioned per workload, restricted from logging, and lifecycle/rotation-managed. **Environment variables** can serve as a config-passing mechanism in some architectures, yet must also avoid leakage via dumps, process environments, CI logs, or debug outputs.

### 6.2. Where does personal data commonly appear?

| Location | Example | Risk |
|---|---|---|
| **Test fixtures** | JSON with real names, addresses, emails | Replicated into every clone and artifact |
| **Comments** | Incident descriptions with real customer info | Hard to spot via schemas |
| **SQL seeds** | Sample data pulled from production | Spreads to developer machines and environments |
| **Notebook outputs** | Data tables saved inside cell outputs | Commits output data even when code holds none |
| **Snapshot tests** | Responses with headers/cookies, PII | Diffs and PRs can publish values |
| **Documentation** | Curl examples with real tokens or payloads | Leaks via doc sites and copies |
| **Screenshots/images** | UI screenshots displaying customer info | Missed by text-only scanners |
| **Commit messages/PRs** | Pasting full error logs | Persists in review and notification systems |
| **CI logs** | Printing env vars or request bodies | Retained in places with different permissions and TTLs |

**Images, PDFs, or binaries** can also hold sensitive data; text-only scanners will miss them. Exceptions must be managed as control gaps, never marked "clean" because a scanner could not read them.

### 6.3. False positives and false negatives

**False positive:** a dummy string looks like a key yet is actually a placeholder. **False negative:** an unusual secret format, encoded in a way scanners miss, or sitting inside an unscanned artifact.

A workflow is required:

1. Identify and record **finding category**, without exporting raw secrets into tickets/logs.
2. Verify in an appropriately controlled environment and permissions.
3. Distinguish ineffective placeholders/test tokens from live secrets.
4. If exposure risk is real, prioritize **invalidation or rotation** before cleaning history.
5. Tune rules or create time-bound, reviewed exceptions instead of disabling scanners globally.
6. Monitor blind spots in large files, binaries, history, or copy paths.

Never treat a scanner's "no findings" result as absolute proof a repository lacks sensitive information.

## 7. Flows that spread source code outside repositories

Source code can surface in many places after the initial commit.

~~~mermaid
flowchart LR
    DEV["Developer workspace"] -->|"Commit / push"| REPO[("Source Repository")]
    REPO -->|"PR diff, review comments"| PR["Pull Request System"]
    REPO -->|"Checkout"| CI["CI Runner"]
    CI -->|"Test / package"| ART[("Build Artifacts")]
    CI -->|"Build/test log"| LOG[("CI Logs")]
    CI -->|"Cache / workspace"| CACHE[("CI Cache")]
    ART -->|"Release per policy"| RELEASE["Artifact Registry / Release"]
    REPO -->|"Clone, mirror, backup"| COPY[("Clone / Mirror / Backup")]
    REPO -.->|"Only when approved"| EXT["External Partner / Vendor"]
    DEV -.->|"Permitted content only"| AI["Code Assistant / AI Tool"]
~~~

Each edge requires defining **source, destination, data type, purpose, recipient, permissions, retention, and deletion feasibility**. This diagram is an educational template; in practice, verify against actual configurations, technical contracts, and access traces.

### 7.1. Frequently overlooked places

- Forks or mirrors of the repository.
- Experimental branches and old tags.
- Closed pull requests whose patches and comments still exist.
- Source archive bundles attached to releases.
- Frontend source maps capable of reconstructing source code or debug info.
- Builds with **debug symbols**, packaging scripts bundling code, unfiltered config files.
- Dependency caches and runner workspaces holding leftover data.
- Terminal histories, copies on personal machines or shared drives.
- Pastes into issues/chats, customer support docs, or AI systems.
- Notification emails containing sensitive diff snippets.

When a file is deleted from the main branch, these paths **do not automatically vanish**.

## 8. Building an inventory and data map for source code

The map must be detailed enough to trace who can receive code and accompanying data.

### 8.1. Example inventory table

| Asset ID | Asset | Owner | Expected sensitivity | Recipients | To verify |
|---|---|---|---|---|---|
| SRC-PAY-01 | Payment Service repository | Payments Team | CONFIDENTIAL | Dev team and CI | Repo permissions, PRs, branch protection |
| SRC-CFG-02 | Payment config template | Payments Team | INTERNAL/CONFIDENTIAL per content | Dev, CI | Contains no real secrets |
| SRC-IAC-03 | Infrastructure manifests | Platform Team | CONFIDENTIAL or higher per context | Platform, CI | IAM, endpoints, and access metadata |
| SRC-TEST-04 | Order test fixtures | QA Owner | INTERNAL if validly synthetic | Dev, CI | Synthetic data origin; no real PII |
| SRC-NB-05 | Analytics notebook | Data Team | Per outputs and sources | Data Team | Cell outputs, attached files |
| SRC-LOG-06 | CI job logs | DevOps | Per actual content | Pipeline viewers | Masking, TTL, export rights |
| SRC-ART-07 | Build artifact | Release Owner | Per components inside artifact | Release registry | Source maps, configs, debug info |
| SRC-COPY-08 | Backup/mirror | Repo Admin | Inherits source requirements | Authorized recovery team | Encryption, retention, restore |
| SRC-EXT-09 | Vendor source package | Vendor Owner | Per approved content | Contracted partner | Scope, license, duration, reuse bans if needed |

**Do not treat the repository as the single source of truth.** When a secret was once committed, trace propagation paths and specific versions to plan copy remediation.

### 8.2. Accompanying flow table

| Flow ID | Source → destination | Payload | Purpose | Handling conditions |
|---|---|---|---|---|
| CODE-01 | Dev → Repo | Code + diff | DEVELOPMENT | Identity, signed/reviewed workflow per policy |
| CODE-02 | Repo → CI | Source checkout | BUILD_TEST | Least-privilege runner and tokens |
| CODE-03 | CI → Registry | Package | SOFTWARE_RELEASE | Inspect artifacts and release conditions |
| CODE-04 | CI → Logs | Build/test metadata | DIAGNOSTICS | No printing secrets, PII, or unneeded source |
| CODE-05 | Repo → Mirror | Versioned copy | RECOVERY | Backup policy, encryption, permissions |
| CODE-06 | Repo → Vendor | Approved minimal source subset | CONTRACT_DELIVERY | Right recipient, purpose, license, expiry |
| CODE-07 | Workspace → AI tool | Permitted code snippet | ASSISTED_DEVELOPMENT | Assess tool, sent data, retention, and reuse |

Data owner, release approver, and repository administrator may be **three separate roles**. Explicitly record who is accountable for each decision.

## 9. Minimization principles for source code and accompanying data

Minimization in source code classification is not merely "reducing lines of code." It is **reducing sensitive info stored, transmitted, and accessed when the purpose does not require it**.

### 9.1. Keeping secrets out of source

Never embed private keys, tokens, production passwords, or active credentials. Move them into an appropriate secrets management system; CI and apps receive only needed permissions, when needed.

**An exposed secret is not safe simply because the code line was deleted.** Evaluate revocation/rotation, copies, and continued usability.

### 9.2. Synthetic fixtures instead of production

Example:

~~~json
{
  "order_id": "DEMO_ORDER_001",
  "customer": {
    "name": "Test User",
    "email": "test-user@example.invalid",
    "shipping_address": "DEMO_ADDRESS"
  },
  "payment_reference": "DEMO_PAYMENT_REF"
}
~~~

These values are **synthetic data**, representing no real person or active transaction details.

Test data needs to preserve **properties required for tests** such as edge cases, Unicode, lengths, structure, and states; it does not need real identities or customer history.

### 9.3. Scoped code subsets before sharing

If a partner needs only an **API contract**, send a reviewed interface specification instead of the whole repository with business logic, test fixtures, and sensitive configs.

If a reviewer needs only one patch, grant workflow-scoped access and export only data needed for the task instead of defaulting to sending full repo bundles or Git history.

If an AI tool is needed to explain a function, **strip secrets, customer payloads, internal configs, and irrelevant context** before sending content.

### 9.4. Reducing persistence outside purpose

- Policy-governed TTLs for test artifacts and pipeline logs.
- Never save real data dumps in workspaces after debugging.
- Do not retain sensitive diff files in issues/chats if only the conclusion is needed.
- Delete or restrict source exports when contracts or engagements end.
- Tie permission revocation workflows to employee/contractor offboarding.
- Distinguish keeping **necessary code history** from keeping **secrets and personal data that never belonged there**.

## 10. Labeling metadata for repositories and code assets

Labels should be explicit, carry review states, and link to enforcement policies.

~~~yaml
asset_id: src.payment-service
asset_type: SOURCE_REPOSITORY
data_category: SOURCE_CODE
classification: CONFIDENTIAL
owner: payment_engineering_owner
purposes:
  - APPLICATION_DEVELOPMENT
  - SECURITY_MAINTENANCE
  - BUILD_AND_RELEASE
distribution:
  status: INTERNAL_ONLY
  external_share_requires_review: true
content_requirements:
  production_secrets_allowed: false
  real_customer_fixtures_allowed: false
  required_scans:
    - SECRET_DISCOVERY
    - PERSONAL_DATA_DISCOVERY
    - DEPENDENCY_AND_LICENSE_REVIEW
access_policy_id: REPO_PAYMENT_ACCESS_V1
artifact_policy_id: PAYMENT_BUILD_ARTIFACT_V1
retention_policy_id: SOURCE_REPOSITORY_LIFECYCLE_V1
review:
  state: NEEDS_REVIEW
  triggers:
    - PUBLIC_RELEASE
    - NEW_EXTERNAL_RECIPIENT
    - SECRET_OR_PII_FINDING
    - NEW_ARTIFACT_TYPE
    - MAJOR_ACCESS_CHANGE
~~~

This is an **illustrative schema**. No single standard YAML exists across all tools. Policy IDs must map to real policies; **NEEDS_REVIEW** means it cannot be assumed APPROVED.

### 10.1. Why are file-level findings needed too?

Suppose a repository holds CONFIDENTIAL code and one fixture file accidentally holds real personal data:

- **repository=CONFIDENTIAL** sets baseline permissions.
- **file content finding=REAL_PERSONAL_DATA** triggers specific remediation.
- **purpose/test fixture** identifies that real data is unnecessary.
- The proper decision may be replacing the file with synthetic data, investigating history, handling copies, and checking if data was shared.

Never use a single sensitivity label to replace **content-violation detection**.

### 10.2. Metadata must track history and approvers

Retain:

- Proposer and owner approving classification.
- Rationale and effective scope.
- Read/write/export rights per group and environment.
- Scan evidence, manual checks, and exceptions.
- Review dates, policy versions, permission or distribution changes.
- Assets/commits/artifacts tied to an incident or deletion decision.

Never place real secret values or customer data into tags, issue titles, or finding reports.

## 11. Access control for repositories, PRs, CI, and artifacts

### 11.1. Repositories and pull requests

Apply according to principle:

- **Read** permissions based on job need, not open to every employee by default if unneeded.
- **Write/merge** permissions separated from read per risk.
- Critical branches carry appropriate review, test, and protection rules.
- Changes to sensitive files require appropriate owners/reviewers.
- When needed, assure commit and release integrity via the organization's chosen mechanisms.
- Admin/repo-owner permissions tightly controlled, audited, and periodically reviewed.
- Staff changing teams or departing have permissions revoked per workflow.

**CODEOWNERS** or equivalents help enforce review requirements, yet **are not a mechanism to block reading source code**. Repo access, branch protection, and data accessibility must be configured independently.

### 11.2. CI/CD

Build environments can read all code and secrets granted to a job. Ensure:

- Separate high-privilege jobs from jobs running on untrusted inputs.
- Runner tokens have minimal scope and appropriate lifetimes.
- Secrets never leak via debug commands, echoes, stack traces, or build logs.
- Grant secrets only to jobs and branches genuinely needing them.
- Review policies for running pull requests from forks or untrusted sources.
- Control artifact and cache download rights post-build.
- Restrict source-archive/source-map artifacts if not needed for release.

Even for private repos, **build artifacts may be distributed more broadly than the repository**. Inspect content and sensitivity of every output type.

### 11.3. Partners and contractors

Before sharing source:

1. Define purpose and exact code scope requiring transfer.
2. Confirm who owns code rights and license/contract terms.
3. Audit secrets, personal data, configs, and internal docs.
4. Select a restricted sharing method with appropriate access control and auditing.
5. Agree on storage, copying, reuse, deletion/return, and subcontractor controls where needed.
6. Compile a list of copies and re-evaluation deadlines.

**Non-disclosure agreements do not replace technical controls** and do not make embedded data necessary for the recipient.

## 12. Source code classification and open-source workflows

A repository planned for public release needs a dedicated **release review**; never flip the whole repo to PUBLIC simply because release is approaching.

### 12.1. Pre-publication verification items

| Item | Question |
|---|---|
| **Ownership and license** | Does the organization have rights to publish all content and dependencies? |
| **Secrets** | Are there live credentials, private keys, tokens, or active access configs? |
| **PII/test data** | Do fixtures, logs, notebooks, or examples hold real data? |
| **Sensitive architecture** | Are there diagrams, endpoints, or operational info unsuitable for release? |
| **Git history** | Do old commits contain secrets or unapproved content? |
| **Accompanying content** | Have images, docs, artifacts, and source maps been reviewed? |
| **Release package** | Does the actual archive contain only the approved file set? |
| **Vulnerability intake** | Is there a mechanism to handle security disclosures once code is public? |

**Marking OPEN_SOURCE** is meaningful only after the organization approves publication scope and corresponding conditions. Never assume using an open-source dependency requires or permits making application code public.

### 12.2. Public code does not mean internal data is public

A code file may be validly released yet contain **real user examples** copied out of scope. Personal data must be handled separately; never use software licenses as justification for exposing that data.

## 13. AI coding assistants and development environments with external tools

AI tools may be granted file-read rights, repository indexing, prompts, or code snippets. From a data governance viewpoint, this can constitute **a new source code outbound flow to a receiving system**.

### 13.1. Questions to verify

- Does the tool operate wholly inside organizational boundaries or send content to external processors?
- What content is actually sent: open files, workspace, snippets, issues, prompts, or the full repo?
- Are secrets, personal data, sensitive configs, or unshareable IP present?
- How does the provider store prompts/source, logs, caches, or reuse data per the exact product tier and configuration used?
- Can users control allowed projects/repos and exclude sensitive paths?
- Who approves integration and reviews access logs?
- If policies cannot be met, are internal tools or manual workflows available as alternatives?

Do not assume **"AI does not train on data"** means the tool does not store, log, or transmit data; inspect **exact terms and actual configuration**. Also do not assume all AI tools ingest and retain identical data.

### 13.2. Minimal-context sending principle

When needing help explaining a pricing function:

- Provide **the relevant function/snippet** if permitted.
- Strip tokens, sensitive endpoints, personal data, and unnecessary configs.
- Create synthetic examples or abstract interfaces instead of overly detailed proprietary logic.
- Never feed full production logs or Git history just because a tool accepts files.
- Check outputs to avoid inadvertently re-exposing restricted data.

Source code classification must feed into **tool selection and sharing policies**, not merely sit as wiki labels.

## 14. CI workflow for classification and sensitive data checks

Pipelines should block changes or releases violating policy within controllable bounds, while routing context-dependent cases to review.

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Identify repo, branch, changed files"]
    B --> C["Load current policy and classification"]
    C --> D["Scan secrets, personal data, risky content"]
    D --> E["Check permissions, release paths, recipients"]
    E --> F{"Prohibited / unapproved finding?"}
    F -- "Yes" --> G["Block or quarantine; raise redacted finding"]
    G --> H["Owner verifies, remediates, checks copies"]
    H --> D
    F -- "No" --> I["Build/test in permitted environment"]
    I --> J["Inspect artifacts, logs, release files"]
    J --> K{"Eligible to publish?"}
    K -- "Not yet" --> G
    K -- "Yes" --> L["Release and store review evidence"]
~~~

### 14.1. Control gates to consider

| Gate | Check | On failure |
|---|---|---|
| **Repository inventory** | Does repo have owner, classification, and purpose? | Require metadata/review |
| **Changed file scan** | Does diff contain credentials or PII? | Block merge and remediate finding |
| **History/initial import review** | Does newly imported code hold secrets in old commits? | Assess before mirroring/sharing |
| **Policy check** | Is a high-tier file or branch going to a wrong destination? | Block export or route for approval |
| **Dependency/license review** | Does release content meet license conditions? | Review compatibility and rights |
| **CI log check** | Were secrets/PII printed? | Restrict log access, remediate, fix source |
| **Artifact inspection** | Are there unintended configs, source maps, dumps? | Do not release artifact |
| **Release approval** | Did owner approve exact file set/version? | Keep unreleased status |

Secret scanners, DLP, CI policies, or equivalents can be used, yet **no tool can decide all business/legal exceptions**. Combine scan evidence with owners and authorized workflows.

### 14.2. Pseudocode for distribution decisions

~~~text
function canDistributeCode(asset, destination, purpose, context):
    classification = classificationRegistry.lookup(asset)
    decision = distributionPolicy.lookup(asset, destination, purpose)

    if classification is missing or classification.state != APPROVED:
        return DENY_AND_REVIEW

    if decision is missing or decision.state != APPROVED:
        return DENY_AND_REVIEW

    if containsUnresolvedActiveSecretFinding(asset):
        return DENY_AND_INCIDENT_REVIEW

    if containsUnapprovedRealPersonalData(asset):
        return DENY_AND_DATA_REVIEW

    if not hasApprovedScopeOfFiles(asset, destination, context):
        return DENY

    if not licenseAndOwnershipReviewPassed(asset, destination):
        return DENY

    return ALLOW_WITH_AUDIT_AND_MINIMAL_EXPORT
~~~

This is pseudocode illustrating policy decisions, **not a complete security library**. In implementation, identity, scope, findings, and approvals must come from trusted sources; never accept client-supplied **PUBLIC** strings to bypass controls.

### 14.3. Handling false positives without disabling protection

A test containing placeholder strings resembling secrets can trigger false positives. Handling steps:

1. Reviewer inspects the finding with scoped permissions and masked UI.
2. Proves the content is genuinely synthetic and non-functional.
3. Applies a narrow exception by file/rule/version and duration if tooling supports it.
4. Records owner, rationale, and review date.
5. Keeps detection active for all other files.

**Never place permanent repo-wide exceptions** because of one sample string in one test.

## 15. Incident management when secrets or customer data were committed

This is a situation where **mitigating real risk** matters more than changing a label.

### 15.1. Distinguishing incident types

| Finding | Threat | Guiding action |
|---|---|---|
| Live production secret | Can be used directly to access systems | Revoke/rotate, investigate exposure scope, fix secret injection |
| Signing private key | Can lead to forgery or trust compromise | Key management response, revoke/replace per applicable system |
| Fixture holding real PII | Spreads personal data | Stop copying, replace with synthetic, assess copies and obligations |
| Sensitive infra config | Exposes architecture/access points | Review permissions, sharing paths, add appropriate safeguards |
| Proprietary algorithm disclosed | Intellectual property exposure | Contain scope, notify owner, handle per contracts/rights |
| Artifact with unintended source maps or dumps | Releases out-of-scope info | Halt release, replace artifact, check who downloaded |

### 15.2. Recommended response sequence

1. **Verify and triage incident**, never copying real secret values into tickets/chats.
2. **Stop further spread**: pause related exports/builds/releases if needed.
3. **Invalidate/rotate at-risk secrets**; check active consumers to prevent uncontrolled outages.
4. **Assess exposure scope**: repos, branches, commits, PRs, forks, mirrors, logs, caches, artifacts, local machines, partners.
5. **Replace real data with synthetic data** or change retrieval mechanisms so secrets stay out of code.
6. **Handle history and copies** per approved workflow, documenting practical limits.
7. **Evaluate legal and notification duties** if personal data or regulated situations are involved.
8. **Test and prevent recurrence** via secret scanners, fixture reviews, permissions, and policy gates.

### 15.3. Why deleting a commit is insufficient

Git can store content in old commits, branches, tags, and clones. Rewriting main repository history may **not remove**:

- Forks/clones already pulled by others.
- Previously built artifacts.
- Patches, attachments, or notifications holding code snippets.
- Mirrors, backups, CI logs, and caches.
- Secrets already used or recorded by others.

Therefore, for **exposed credentials**, prioritize **invalidation/rotation** rather than treating "removed from HEAD" as complete. For personal data, coordinate copy handling, access restriction, and applicable obligations; never promise instant removal of every copy outside organizational control.

### 15.4. Never rewrite shared history without coordination

History rewrites impact all clones, releases, and developer workflows. When required, establish a plan, owner, and notices to relevant custodians. The goal is **preventing out-of-scope access/use and reducing residual risk**, not merely making a search on the current branch return zero hits.

## 16. Retention, deletion, and source code copies

Source code is an asset that may require long-term history for maintenance and audits. Yet **that does not mean secrets, real test data, credential-bearing logs, or failed artifacts** must be kept indefinitely.

### 16.1. Distinguishing lifecycles by type

| Asset | Purpose | Retention/deletion questions |
|---|---|---|
| Approved source code | Development/maintenance, change history | Which repos/branches/tags are still needed per policy? |
| Build artifacts | Release, rollback, reconciliation | Which versions to keep, for how long, download rights? |
| CI logs | Build diagnostics and audit | Keep only needed info and TTL? |
| Secrets in repo | Should not be stored as app data | How to revoke/rotate, handle history/copies? |
| Production-derived fixtures | Exceptional approved testing | Justified reason, permissions, expiry, post-test deletion? |
| Source exports to partners | Fulfilling tasks/contracts | Upon expiry, how do recipients return/delete or restrict? |
| Repo backups/mirrors | Recovery | Cycles, restore permissions, retention, and risk reviews? |
| AI tool prompts/caches | Assisted development if permitted | What does tool receive, how long retained, deletion triggers? |

**Do not assign one uniform day count** to every copy. Specific durations must reflect purpose, obligations, data types, and approved policies.

### 16.2. Access and data termination workflow

When a project or contract ends:

- Revoke repository, artifact registry, and CI permissions.
- Audit clones, mirrors, exports, workspaces, and partner systems within controllable bounds.
- Identify which code history must be retained under valid obligations.
- Handle unused secrets/credentials or those issued to recipients.
- Handle personal data or fixtures no longer needing retention.
- Record evidence of what was deleted/restricted and what remains under backup/exception policies.

Never equate disabling a Git account with deleting clones on devices that once had access.

## 17. Source code and derived artifacts

### 17.1. Compiling does not automatically remove sensitivity

A compiled file lacks original source text yet may carry:

- Embedded config strings, endpoints, or tokens.
- Debug symbols, stack traces, or internal paths.
- Build metadata or test resources.
- Source maps enabling partial recovery of transformed code.
- Unintended bundled files.

Thus artifacts must be inspected as **distinct assets**, with owners, classifications, and distribution policies; never assume "binary = safe to publish."

### 17.2. Frontends and source maps

Frontend code running in browsers is distributed to end users, so security designs must never assume client code is an absolute secret. Source maps, debug bundles, and config files can expose extra internal info if released unintentionally.

- Never embed active secrets in client bundles.
- Never place authorization decisions in clients without server enforcement.
- Inspect published production bundles and source maps.
- Keep debug/test data out of release artifacts.

### 17.3. Dependencies and third-party components

Dependency code, contractor-supplied code, and internally written code can carry **different ownership, licenses, sharing terms, and risks**. Separate provenance and redistribution rights metadata from content sensitivity.

Using open-source libraries does not automatically make an application repo PUBLIC; conversely, a CONFIDENTIAL label does not permit ignoring license obligations of included components.

## 18. End-to-end example: Spring Boot repository containing out-of-scope data

**Hypothetical scenario:** an engineering team builds an order-processing Spring Boot service in repository **order-platform-service**. During a pull request review, the team discovers:

1. A configuration file embeds a credential directly.
2. Test fixtures contain real customers' delivery addresses and emails.
3. Debug middleware prints request bodies on errors.
4. A CI job uploads the entire working directory as an artifact.
5. Support wants to send the whole repository to a partner so they understand the API.

These findings carry **different purposes and risk levels**.

### 18.1. Initial classification matrix

| Asset | Category | Sensitivity to assess | Action |
|---|---|---|---|
| Order Service code | SOURCE_CODE | CONFIDENTIAL per business assumption | Restrict read/merge/export by group |
| Credential in config | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE per access risk | Revoke/rotate and remove from source |
| Fixture with real emails, addresses | PERSONAL_CONTACT / PERSONAL_LOCATION | Per risk and policy | Replace with synthetic; audit history/copies |
| Request body logs | APPLICATION_LOG_WITH_PERSONAL_DATA | Inherits requirements from actual content | Redact/stop logging bodies; handle old logs |
| Artifact holding workspace | SOURCE_AND_BUILD_ARTIFACT | Per packaged contents | Package only files needed for release |
| API contract shared with partner | DOCUMENTATION / INTERFACE_SPEC | Separate evaluation | Export only approved contract |

A decision of **"repository level = CONFIDENTIAL"** does not resolve credentials or PII. **Root causes of excess data** must be fixed.

### 18.2. Improved design

**Configuration:** replace embedded credentials with references to secrets injected at runtime/CI with least privilege; never log or bundle into artifacts.

**Test fixtures:** build synthetic datasets covering needed edge cases; never reuse real addresses/emails. For legacy source containing real data, investigate versions and copy locations.

**Logging:** log normalized routes, timestamps, error codes, trace IDs, and statuses needed for diagnostics. Avoid request bodies; audit framework filters, exception handlers, and log collectors.

**CI artifacts:** define an allowlist of permitted outputs instead of uploading the entire workspace. Inspect release contents; apply separate retention and permissions to caches and logs.

**Partners:** if only API integration is needed, provide an API contract and synthetic samples under appropriate sharing terms rather than full Git history or internal logic.

### 18.3. Expected outcomes

- System retains no raw credentials in repositories or builds.
- Unit tests do not depend on real customer data.
- Error paths do not log addresses/emails or tokens.
- CI produces only scoped artifacts with download controls and expirations.
- External recipients receive only necessary, approved content.
- Data map identifies old copy locations needing handling.
- Classification, remediation, and testing decisions have owners, evidence, and versions.

## 19. Testing source code classification policies

### 19.1. Testing secret scanning and permissions

~~~text
GIVEN a proposed commit contains a controlled fake secret marker
WHEN  the scanning pipeline evaluates the commit
THEN  the policy detects the marker based on the relevant test rule
AND   blocks or routes the change to review
AND   does not expose the marker's raw value in public logs

GIVEN a repository is CONFIDENTIAL
AND   an unapproved external account requests read access
WHEN  authorization is evaluated
THEN  access is denied
AND   a safe audit event is recorded
~~~

One dummy marker **does not prove scanners catch every real secret**; use diverse test suites and check false negatives, binaries, and history.

### 19.2. Testing data reduction and artifacts

~~~text
GIVEN a synthetic order fixture is checked in
WHEN  repository data validation runs
THEN  the fixture uses approved fake values
AND   no known production customer reference is present

GIVEN build job creates a release artifact
WHEN  artifact contents are inspected
THEN  only approved files are present
AND   no unapproved source archive, environment file or debug dump exists
~~~

### 19.3. Testing logs and sharing paths

~~~text
GIVEN an application request contains fake sensitive test markers
WHEN  application handles success and failure
THEN  markers do not appear in approved log sinks
AND   no raw request payload is included in the error response

GIVEN a vendor requests the entire source repository
WHEN  sharing policy is evaluated
THEN  the request is denied unless scope, ownership,
      recipients and distribution approval are verified
~~~

### 19.4. Testing history and lifecycle

~~~text
GIVEN a credential was found in an earlier commit
WHEN  remediation status is checked
THEN  closure requires evidence of credential invalidation
AND   historical copies and exposure scope were assessed

GIVEN a vendor contract has ended
WHEN  offboarding workflow runs
THEN  source access is revoked
AND   copies are handled according to the approved retention
      and return/deletion obligations
~~~

Examples are **design requirement tests**. Never test using real production secrets or customer data; use synthetic data and controlled environments.

## 20. Effectiveness evaluation and change governance

### 20.1. Metrics to monitor

| Metric | Meaning |
|---|---|
| Percentage of repos with owner, classification, and review status | Governance coverage |
| Number of public or externally shared repos lacking approval | Out-of-scope code export risk |
| Active secrets detected in code/history | Priority remediation risk |
| Time from detection to revoke/rotate | Exposure risk-reduction capability |
| Number of fixtures containing real personal data | Reduction of production data in tests |
| Percentage of CI jobs with task-appropriate permissions | Code and secret access scope |
| Percentage of artifacts passing pre-release content inspection | Distribution control effectiveness |
| Findings in logs, PRs, or notebook outputs | Data propagation outside primary code |
| Percentage of exceptions with owner, reason, expiry | Prevents permanent alert suppression |
| Copies lacking owner or retention | Data map gaps |
| Unreviewed classification/distribution changes | Change governance quality |

A metric stating "100% of repositories scanned" **does not prove 100% of sensitive data is controlled** if scanners skip binaries, forks, artifacts, PR history, or if policies go unenforced.

### 20.2. When must reclassification run?

Trigger reviews when:

- A private repository is slated to become public.
- Adding contractors, AI tools, or new mirrors.
- Code starts processing new sensitive data categories.
- Adding configs, scripts, test fixtures, or notebooks sourced from production.
- CI/CD changes runners, storage zones, permissions, or artifact exports.
- Adding source maps, debug bundles, or new distribution files.
- Code is adopted in systems with higher operational/security impact than before.
- Secrets, PII, or unauthorized content are found in history.
- Projects end, owners transfer, or retention policies change.

Never change only the label without inspecting **permissions, copies, sharing scope, and real controls**.

### 20.3. Accountability

| Role | Responsibility |
|---|---|
| **Code/Repository Owner** | Governs content, proposes labels, reviews changes and sharing |
| **Data Owner** | Decides scope of personal/sensitive data appearing in code or fixtures |
| **Security** | Advises on classification, secret handling, permissions, risk, and incidents |
| **Privacy/Compliance/Legal** | Reviews data usage/sharing terms, obligations, and applicable licenses/contracts |
| **DevOps/Platform** | CI permissions, artifacts, logs, caches, repo backups, and recovery |
| **Engineering/QA** | Designs synthetic data, prevents debug logging, uses secrets safely |
| **Vendor/Release Owner** | Approves external source scope and ensures offboarding workflows |

Legal roles and responsibilities vary by organization; never infer that merge rights imply permission to open-source or hand source code to arbitrary recipients.

## 21. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| "Private repos need no classification" | Missing protection levels, owners, and sharing limits | Label and attach policies right from inventory |
| "All source code must be HIGHLY_SENSITIVE" | Hard to distinguish risks and enforce properly | Assess by impact, content, and purpose |
| "Source code isn't personal data" | Misses fixtures, comments, notebooks, dumps | Detect sensitive content across all file types |
| "Deleting secret from HEAD finishes it" | History and copies may still hold live secrets | Revoke/rotate and assess exposure scope |
| "Label RESTRICTED to keep secrets in Git" | Fails to fix root duplication of secrets | Remove secrets from source; use dedicated vault |
| "Scanner clean means safe" | Misses binaries, unusual formats, false negatives | Combine manual checks and multiple evidence sources |
| "Disable scanning to merge test fixture" | Creates lasting control gaps | Narrow exception with owner and review expiry |
| "READMEs and comments aren't sensitive" | Leaks configs, endpoints, customer data | Inspect all committed content |
| "Closed PR means data is gone" | Diffs, comments, notifications remain | Include PR history in remediation scope |
| "Binaries have no source" | Artifacts may carry source maps, debug info, configs | Inspect artifact contents and metadata |
| "Having an NDA lets us send whole repo" | Over-sharing and uncontrolled copies | Export needed subset, permissions, and retention |
| "Real data makes tests more accurate" | Raises PII risk in repos and dev environments | Synthetic fixtures and reviewed exceptions |
| "Code sent to AI is never stored" | Fails to verify scope, caches, or reuse terms | Verify tool policies/configurations |
| "Repo encryption allows free sharing" | Decrypt-authorized recipients still get out-of-scope assets | Authorization, purpose, and distribution policy |
| "Deleting repo vanishes all clones" | External copies still exist | Data map, offboarding, revocation, copy handling |
| "Open-source license = public all data" | Confuses software rights with privacy and secrets | Review content, licenses, PII, and publication terms |

## 22. Practice exercise

An ordering-system engineering team has:

- Repository **order-api**, currently unclassified.
- Application config file holding a production credential.
- Test JSON taken from a real customer order to reproduce a Unicode bug.
- CI pipeline uploading the entire workspace and verbose logs.
- Analytics notebook saving outputs containing emails/addresses.
- A payment partner requesting to view "all source code to integrate."
- Engineers planning to use an AI coding assistant to explain a function in the repo.

### 22.1. Requirements

1. Build a **data inventory** with at least six assets spanning code, configs, fixtures, CI, notebooks, and copies.
2. Propose classification levels for the repository and each sensitive asset; state assumptions and missing info.
3. Distinguish **intellectual property** from **secrets** and **personal data**, specifying which must be remediated by removal rather than upgrading labels.
4. Propose how to construct a synthetic fixture still reproducing the Unicode bug.
5. Sketch the Repo → PR → CI → Artifact/Log flow plus flows to the partner or AI.
6. Propose a field/file allowlist so the partner receives only integration-needed docs.
7. Write three tests: secret scanning, logs/artifacts, and sharing authorization.
8. Design a remediation plan for credentials committed in history, plus checking copies.
9. State retention/deletion mechanisms for CI logs, test artifacts, improper fixtures, and partner access.

### 22.2. Suggested solution guide

| Issue | Required decision | Actionable step |
|---|---|---|
| Repo holding product code | Classify by IP value and security impact | Repo owner approves CONFIDENTIAL if appropriate; group permissions |
| Production credential | High-severity finding | Revoke/rotate, move to secrets manager, handle history/copies |
| Real customer fixture | Personal data used out of purpose | Replace with synthetic JSON having equivalent Unicode; check copy sites |
| Whole-workspace CI artifact | Holds source/config beyond release need | Upload only approved outputs; limit permissions and TTL |
| Notebook output | Embedded data beyond code | Purge/edit outputs per policy; use aggregated/synthetic data |
| Partner wants full repo | Over-broad sharing request | Supply API contract and synthetic samples per agreement |
| AI tool | Creates new source-receiving flow | Assess tool, scope context, strip sensitive info |

**Example synthetic fixture reproducing Unicode:**

~~~json
{
  "order_id": "DEMO_UNICODE_001",
  "customer": {
    "display_name": "Test User Ánh",
    "shipping_note": "Floor 2 - left door - test chars đ/Đ, ă/Ă"
  },
  "status": "TEST_ONLY"
}
~~~

These values are created for testing, not taken from real customers. Tests can check normalization, encoding, byte limits, and rendering with matching synthetic data.

**Sample test scenarios:**

~~~text
GIVEN a controlled fake credential marker is committed in test
WHEN  pull request secret check executes
THEN  finding is raised and merge policy is enforced

GIVEN release artifact is built
WHEN  artifact contents are inspected
THEN  no environment secrets, raw customer fixtures or workspace dump exist

GIVEN external_vendor requests repository source
WHEN  distribution authorization runs
THEN  access is denied unless scope, purpose and approval are verified
~~~

Learners must specify **evidence** such as scan results, permission history, CI configs, artifact file lists, review records, and revoke/rotate confirmations (without recording secret values).

## 23. Checklist for source code classification

- [ ] Inventoried repositories, branches, commit history, PRs, CI, artifacts, mirrors, backups, and related copies.
- [ ] Each repository/asset has an owner, classification, purpose, recipients, and review status.
- [ ] Distinguished **code sensitivity** from **secrets, PII, and real data inside code**.
- [ ] Checked code, comments, docs, configs, SQL seeds, notebooks, screenshots, and test fixtures.
- [ ] Assessed impacts of IP exposure, source tampering, and user security/privacy risk.
- [ ] Active secrets kept out of source; managed, revoked/rotated appropriately.
- [ ] Test data prioritizes synthetic; production exceptions have purpose, permissions, and expiry.
- [ ] Secret scanning and data discovery applied across commits, PRs, history/imports, and releases.
- [ ] Scan findings have owners, false-positive/negative handling, and scoped exceptions.
- [ ] Repos, branches, CI runners, secret stores, and registries enforce least privilege.
- [ ] Artifacts, logs, caches, debug bundles, and source maps checked before sharing/release.
- [ ] Open-source reviews verify licenses, ownership, personal data, secrets, and release scope.
- [ ] Sharing decisions for partners or AI tools rely on purpose, minimal fields/files, and actual terms.
- [ ] Appropriate policies exist for retention, deletion, permission revocation, copies, and restores.
- [ ] Secret exposure incidents are not closed merely by fixing HEAD; validity and exposure evidence verified.
- [ ] Tests verify PR, CI, export, log, artifact, fixture, and offboarding controls.
- [ ] Review triggers exist when classification, purpose, recipients, AI tools, CI, permissions, or release forms change.

**Key takeaway:** **Source code classification** is not merely tagging a repository **PUBLIC/INTERNAL/CONFIDENTIAL**. It also governs **data and secrets accidentally traveling alongside source code** across commit history, CI/CD, artifacts, logs, copies, AI tools, and partners. Good policy protects code assets commensurate with impact, **eliminates unnecessary secrets and real data**, bounds access/sharing, enforces retention and copy cleanup, and uses tests and evidence to verify effectiveness.
