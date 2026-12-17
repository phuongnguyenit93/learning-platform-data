# Comparing On-Premises, SaaS Deployments, and Source Code Protection Requirements

A development team wants to integrate **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. Tool A offers a SaaS dashboard for quick setup; Tool B executes on self-managed runners; Tool C runs in a container right alongside the staging application. Engineers might compare finding counts, runtimes, and pricing, then pick the “easiest to use” option. Yet that is **not a complete decision**: proprietary source code, infrastructure configurations, static analysis results, DAST traffic, credentials, and customer information can cross distinct trust boundaries.

A common scenario: SAST **runs on an internal runner** yet **sends analysis results, code snippets, or metadata** to a cloud management platform. The team calls this “on-premises” and assumes no data leaves the network, even though outbound transmission still exists. Conversely, a scanner installed inside a closed network is not automatically secure if it runs with read access to every repository, has open Internet connectivity, goes unpatched, or stores artifacts containing secrets in a broadly accessible CI system.

This lesson belongs to the **Tool Selection** chapter of the **DEVSECOPS_SAST_DAST** module, aimed at distinguishing **SAST** (source code analysis, such as Semgrep/CodeQL) and **DAST** (testing running applications, such as ZAP), selecting suitable detection techniques, reading/verifying findings, handling false positives, and integrating into CI/CD **while protecting source code, intellectual property, and test data**.

> **Scope and notice:** Deployment models, feature availability, terms of use, pricing, data residency, and self-hosting capabilities **depend on the specific product/version/tier/contract at the time of purchase**. The examples below serve as a technical evaluation framework and **do not assert** whether a given vendor currently supports or omits a specific mode or legal guarantee. Practice only on authorized repositories, applications, networks, and accounts. Never upload real source code or secrets to trial services without approval.

## 1. Learning objectives

After this lesson, you can:

1. Separate **where the scanner executes**, **where source data is stored**, **where findings are processed**, and **where telemetry/updates go**, instead of applying simplistic on-prem/SaaS labels.
2. Compare **self-hosted/on-premises**, **SaaS**, and **hybrid** deployments across data security, operations, onboarding speed, collaboration, and total cost of ownership.
3. Map dataflows from Git repositories to SAST engines; from staging to DAST engines; and from scanners to dashboards, logs, artifacts, or third-party services.
4. Identify sensitive information inside **source code, CodeQL databases/SARIF, Semgrep reports, ZAP requests/responses, auth tokens, scan results, and OAST callbacks**.
5. Establish **mandatory conditions (hard constraints)** before scoring products, especially for restricted-sharing codebases or data-residency regulations.
6. Verify claims of “no source code leaves your network” via inventories, outbound network tracing, configuration checks, and contracts—never trusting product names alone.
7. Specify requirements for **encryption, IAM, least privilege, tenant isolation, retention, deletion, incident response, audit, and vendor assurance**.
8. Choose where to run Semgrep/CodeQL and ZAP aligned with CI runners, network topology, scan frequency, and authorized scope.
9. Run a PoC measuring **detection quality**, false positives, coverage, runtime, ops effort, and **data egress**, rather than just alert counts.
10. Document a selection decision with owners, architecture, assumptions, evidence, exceptions, and re-evaluation triggers.

## 2. Three questions to answer before choosing a tool

**Question 1 — What data must be protected?** Source code for a payment service carries a different sensitivity level than a public sample repository. DAST against staging using synthetic data differs from scanning production with real user sessions.

**Question 2 — Where does data travel and who can access it?** A scanner running in a VPC might call a SaaS API to sync findings; a self-hosted dashboard might send telemetry/usage logs externally. Map **actual flows**, never infer from the model's name.

**Question 3 — Who can operate and stay accountable?** Self-hosted gives greater control yet requires rule/engine updates, access control, and patching. SaaS can reduce infrastructure management overhead yet increases vendor due-diligence and external data governance demands.

### 2.1. There is no “best model for every organization”

- Small team with public repositories and lean ops staff: SaaS **may** reduce operational overhead.
- Team with confidential code and policies forbidding outbound source: internal self-managed **may** better satisfy data boundaries, **provided** egress and logs are properly controlled.
- Enterprise with both restricted and public repositories: hybrid **may** balance needs, but requires clear policy on what may be uploaded.
- Government/highly regulated systems: review legal/contractual/processing-location mandates and auditability; “located in country X” alone does not prove compliance.

Do not substitute blanket claims like “cloud is always less secure” or “SaaS is always safer because vendors are experts” for a threat model and evidence.

## 3. Precisely defining deployment models

### 3.1. On-premises / self-managed deployment

The scanner and potentially the control plane/dashboard run on infrastructure controlled by the organization: data center, internal servers, private clusters, or customer-managed cloud IaaS/VPC resources. **Self-managed does not necessarily mean inside a company-owned building**; the responsibility model is what matters.

Typically, the organization is responsible for:

- Provisioning compute/storage, OS/container hardening, patching, backups, and disaster recovery.
- Repository access permissions, network segmentation, egress firewalls, proxies, and IAM.
- Updating scanner engines, rules, signatures, vulnerability intelligence, and licenses.
- Dashboard RBAC, artifact storage, retention, auditing, and incident response.
- Upgrading when API/tool versions change; troubleshooting CI runner failures.
- Monitoring performance, queues, quotas, and scan scheduling.

**Verify:** even with a self-managed scanner, which components still reach out to license servers, update feeds, telemetry, crash reporting, extensions, OAST domains, or dashboards? Never treat “on-prem” as synonymous with **air-gapped**.

### 3.2. SaaS (*Software as a Service*)

The vendor operates one or more service components: dashboards, scan orchestration, engines, reporting, policy management, triage, or account management. Data is processed/stored by a third party **under specific flows and contractual terms**.

Potential advantages:

- Rapid setup of users/teams, dashboards, and collaboration.
- Scan/orchestration infrastructure operated by the vendor.
- Engine/rule updates and availability managed per vendor process.
- Built-in integrations for repos, tickets, CI/CD, alerts, or audit reporting.
- Easier policy standardization across teams if supported by the product.

Risks/considerations:

- Whether source and findings travel to the vendor, and in what form: **full clone, snippets, AST, query DB, metadata, SARIF**, or counts only?
- Which data can vendors/subprocessors access, and in which countries/regions?
- Tenant isolation, SSO/SCIM, granular RBAC, and audit logging capabilities.
- Retention of primary data, backups, logs, and support tickets.
- Data deletion, exit/export, and incident notification terms.
- Ongoing subscription costs, vendor lock-in, feature gating, and network dependencies.

**Do not assume all SaaS tools require uploading full source:** some flows scan on a runner and send only finding metadata; others clone the repository on the service side. Verify the exact configuration/tier/version.

### 3.3. Hybrid

For example, the SAST engine runs on a self-hosted runner inside a VPC while policy dashboards and finding triage live in SaaS; ZAP runs in a staging cluster; redacted reports are sent to cloud management.

Hybrid can reduce outbound data **if** the control plane receives only necessary information under contractual and technical bounds. However:

- Repo clones may still travel to a cloud CI runner before the scanner runs.
- Tools may send code snippets and traces inside results.
- CI logs may capture file paths/tokens and be stored on another platform.
- Extensions/rule downloads/telemetry can initiate outbound connections.
- API keys/connection tokens linking local agents to SaaS become high-value targets.
- Vendor upgrades can alter payload fields; a regression policy is required.

### 3.4. “SaaS UI + private runner” is not automatically data-local

Keeping engine execution internal **does not guarantee source/data stays inside the network**. Decisions must rely on **the sensitivity of actual payloads**, granted permissions, and egress policies—not the label “private runner.”

## 4. Separating five planes of a scanning tool

A “SAST/DAST” solution typically spans multiple independent planes.

| Plane | Responsibility | Data traversing it | Questions to verify |
|---|---|---|---|
| **Execution plane** | Runs analyzer/scanner | Code, dependencies, binaries, HTTP traffic | Where does the engine run and is it sandboxed? |
| **Source acquisition** | Clones repo, builds, creates analysis database | Full code, git metadata, build logs | Where is the repo copied, and how long is it kept? |
| **Control plane** | Orchestration, policies/rules, scheduling | Repo names, scan configs, identities | What secrets/configs can the provider see? |
| **Findings/data plane** | Stores alerts, traces, evidence, SARIF, dashboards | Snippets, paths, URLs, stack traces, request evidence | Where is it stored, retention, encryption, access? |
| **Update/telemetry plane** | Rule packs, engine updates, metrics, crash reports | Version info, usage/event metadata, possibly other payloads | What outbound calls are enabled by default? |

In addition, there are the **identity plane** (SSO, service tokens, Git connectors), **operations plane** (logs/monitoring/backups), and **support plane** (vendor access, support attachments). Do not overlook these secondary flows.

### 4.1. Data diagram — a single “scanner” can span multiple trust zones

```mermaid
flowchart LR
    R["Private Git repo"] --> C["CI runner\nclone/build"]
    C --> S["SAST engine\nSemgrep / CodeQL"]
    S --> A["Raw artifacts\nJSON/SARIF/DB"]
    A --> L["Local report store"]
    A -.->|"if explicitly allowed"| V["SaaS findings dashboard"]
    S -.->|"rule/update/telemetry"| U["External services"]
    I["Staging application"] <--> Z["DAST runner\nZAP"]
    Z --> H["HTTP history/evidence"]
    H --> L
    H -.->|"only redacted/approved"| V
    V --> T["Tickets / notifications"]
```

Dashed arrows indicate **flows whose existence must be verified**. Never assume Semgrep/CodeQL/ZAP in your specific setup always sends telemetry or always includes SaaS features. Before granting access, check versions, flags, network behavior, and data-processing terms.

## 5. Classifying assets and sensitive data

“Protecting source code” means more than keeping `.java` files local. Artifacts derived from scanning can also reveal architecture, attack paths, or personal data.

| Data type | Examples | Risk if shared/stored out of scope |
|---|---|---|
| **Full source/repo clone** | Java/Spring, frontend, IaC, Git history | Exposes IP, algorithms, architecture, and historical secrets |
| **Build artifacts** | JARs, container layers, symbol files, source maps | May contain code, config, debug info |
| **CodeQL database / extracted models** | AST/dataflow metadata, code snippets or representations | Can reconstruct source insights; treat as sensitive |
| **Semgrep JSON/SARIF/CodeQL reports** | Paths, rules, snippets, locations, dataflow traces | Reveals vulnerable spots and repo structure |
| **SCA/SBOM metadata** (if integrated) | Packages/versions/licenses | Reveals system components and CVEs |
| **Scanner rules & configs** | Custom rules, suppressions, policy gates | Exposes defense assumptions or exceptions |
| **DAST HTTP history** | URLs, headers, payloads, response bodies | JWTs, cookies, PII, sessions, and business data |
| **DAST evidence** | Attack parameters, proof markers, response excerpts | May contain sensitive data or private URLs |
| **Authentication material** | Git app tokens, PATs, ZAP sessions/cookies, QA credentials | Account takeover or lateral movement |
| **OAST callbacks** (if used) | Tokenized callback URLs, DNS/HTTP metadata | Can carry hostnames/metadata and correlate tests |
| **Pipeline logs/artifacts** | CI stdout, screenshots, HAR, trace logs | May leak beyond the intended data scope |
| **Operational metadata** | Repo names, commit hashes, developer identities | Can reveal roadmaps and tech stacks |

**Key point:** SAST primarily touches **source code and metadata**, whereas DAST can touch **runtime data** even more sensitive than source. Staging DAST should use only synthetic fixtures—never copy production PII and assume it is “safe to upload.”

### 5.1. Hashed data is not necessarily harmless

Hashes of emails, repository paths, tenant IDs, low-entropy endpoints, or structured tokens can be guessed via dictionary attacks. When linking identities without exporting raw values:

- Prefer **non-sensitive aliases** for test fixtures.
- Minimize sending unnecessary path/user metadata.
- Consider **HMAC with a managed key** if matching guessable values is a legitimate requirement, with a rotation/migration strategy.
- Never hash a bearer token and upload it to the cloud as a default “masking” technique.
- For snippets/source traces, assess how much logic can be reconstructed, not just plaintext secrets.

## 6. Establishing a classification policy before vendor evaluation

An organization might create a **sample classification** like below; actual names and tiers must come from real policy.

| Hypothetical class | Typical data | Sharing direction |
|---|---|---|
| **PUBLIC** | Legitimately public open-source code | SaaS processing acceptable if permissions and licenses fit |
| **INTERNAL** | Low-sensitivity internal code, operational metadata | Requires vendor, identity, and retention review |
| **RESTRICTED** | Proprietary algorithms, core tech source, dataflows revealing attack paths | Process only in approved parties/regions; prioritize minimization |
| **REGULATED / HIGHLY SENSITIVE** | Regulated data, secrets, credentials, PII, customer records | Strict legal/contractual controls; many payloads prohibited from upload |

These classes are **not fixed legal regulations**, just an illustrative framework. Obtain real classifications from data owners, security/compliance, and customer contracts.

### 6.1. Classify by the highest sensitivity in the pipeline

A report of just a few KB can carry a **source snippet** or response body containing a token. Never downgrade classification because “it's just a JSON file.” If one pipeline mixes alerts from public repos and protected repos, shared storage may require the highest control tier or strict partitioning.

### 6.2. Minimum necessary data

When a SaaS dashboard only needs finding counts and stable finding IDs, do not send full HTTP history or full source by default. Depending on features, you might send approved fields: rule family, severity, redacted path alias, internal evidence reference. However, **redaction/minimization must be tested**; if triage loses essential context, design restricted internal evidence access rather than stripping evidence with no alternative.

## 7. Threat model: where do risks originate?

### 7.1. Actors and surfaces

- Vendor employees/support staff holding overly broad or mistaken access.
- Attackers stealing Git connector tokens, CI secrets, or API keys.
- Untrusted PRs altering scanner configurations or target URLs.
- Multi-tenant isolation flaws in SaaS or storage buckets.
- Proxies/network egress permitting policy-violating source/artifact uploads.
- Compromised third-party extensions, rules, or action dependencies.
- DAST crawlers/active scans hitting out-of-scope hosts or using sensitive sessions.
- Scanner parsers processing untrusted input and getting exploited.
- Logs, backups, or support tickets retaining data past expiration.
- Internal administrators unnecessarily viewing or copying data.

### 7.2. Minimum trust boundaries to define

```text
Zone A: Source + CI trusted build domain
  repositories, build service accounts, rule configs

Zone B: Isolated scanner execution domain
  short-lived clones, CodeQL DB, Semgrep reports, ZAP traffic

Zone C: Security findings domain
  deduplicated alerts, triage, accepted risk and exceptions

Zone D: External provider domain
  SaaS dashboard, vendor support/subprocessors, telemetry

Zone E: Authorized staging network
  test identities, synthetic data, API/SPA/DB/IdP

Data crossings:
  A → B requires least-privilege and sandboxing.
  B → C requires artifact access/redaction/retention.
  C → D requires explicit outbound + data approval.
  B ↔ E requires authorized target + safe DAST scope.
```

**Rule:** Running a component **inside a VPC** does not eliminate B→D flows if outbound traffic is open. Conversely, self-hosting a dashboard on a server with a shared org-wide Git PAT can create a massive blast radius.

### 7.3. Explanatory STRIDE overview

| Threat | Example | Control to consider |
|---|---|---|
| **Spoofing** | Vendor connector impersonates a service account | Short-lived scoped identity, key rotation, mTLS/OIDC where appropriate |
| **Tampering** | PR edits scanner policy to disable rules | Protected CI config, code review, policy-as-code |
| **Repudiation** | Unknown who dismissed a critical finding | Immutable/auditable decision history |
| **Information disclosure** | SARIF upload contains paths/snippets/secrets | DLP/redaction, scoped egress, encryption |
| **Denial of service** | DAST fuzzing exhausts staging resources | Rate/budget/allowlist, sandbox, rollback |
| **Elevation of privilege** | Scanner token has write/admin across all repos | Least privilege, no production credentials |

This is a starter threat model and does not replace a detailed security assessment for a specific vendor or system.

## 8. Deployment model comparison matrix

| Criterion | On-premises / self-managed | SaaS | Hybrid |
|---|---|---|---|
| **Execution location** | Customer-controlled | Vendor or cloud runner per product | Local execution + remote management |
| **Outbound control** | High if egress is configured | Depends on service/API and contract | Must inspect every outbound payload |
| **Source/results storage** | Can stay internal | Per vendor architecture/regions | Split by data type |
| **Deployment speed** | Typically needs ops setup | Often faster with ready integrations | Moderate; requires linking two environments |
| **Customizability** | High if tool/license permits | Depends on tenant config/product | Customizable runner, less on control plane |
| **Engine/rule updates** | Self-managed or enterprise mechanism | Provider usually manages hosted parts | Split responsibility per component |
| **Observability and DR** | Operated by internal team | Vendor provides per SLA | Both sides must coordinate |
| **Data residency** | More control if all storage/backups align | Must verify regions and subprocessors | Data plane separable, yet logs/metadata may exit |
| **Vendor dependency** | Reduces SaaS reliance, still has license/updates | Dependent on subscription/availability | Still dependent on external control plane |
| **Collaboration & dashboards** | Must build/deploy or buy enterprise | Often rich built-in features | SaaS UI convenient, must filter payloads |
| **Total cost** | Infra, patching, staff, availability | Licenses, seats, scan volume, egress | Both cost categories |
| **Air-gapped suitability** | Possible if engines, rules, licenses approved offline | Only if vendor has suitable solution; never assume | Depends on offline support of each plane |

**Avoid biased assumptions like “SaaS is insecure,” “on-prem is always cheaper,” or “hybrid is always optimal.”** Suitability is governed by hard constraints, actual data, and organizational capacity.

### 8.1. Self-hosted carries its own risks

- Local runners often hold Git secrets and staging network access; scanners/parsers process untrusted code.
- Open egress for downloading packages/rule updates can be abused.
- Local storage holding CodeQL DBs, SARIF, and ZAP history may not be purged on schedule.
- Failing to update engines/rules causes false negatives or exposed known CVEs.
- A single admin node may access every team's data.
- Untrusted PR code execution can abuse build/test scripts on privileged runners.

Accordingly, enforce network, container, account, patching, and audit controls.

### 8.2. SaaS does not automatically send “everything”

Some SaaS offerings accept only scan reports, some clone repositories for analysis, some run agents in the customer environment, or combine approaches. The right question is **“In the exact workflow and tier we plan to purchase, which data fields are transferred, stored, or viewed?”** Demand export schemas, outbound traces, and approved terms.

## 9. Comparing SAST/DAST tools in deployment context

| Tool | Best-fit role | Data to watch | What to verify before selecting |
|---|---|---|---|
| **Semgrep** | Pattern/taint-oriented SAST, custom rules per engine/plan | Source files, rule metadata, findings, snippets | CLI/offline/platform behavior, telemetry, auth, edition features, output paths |
| **CodeQL** | Semantic/dataflow-oriented SAST, query packs, SARIF reporting | Source snapshot, extracted database, dataflow paths, SARIF | License/eligibility for repo, build extractor, query pack updates, where DB/results are stored/uploaded |
| **OWASP ZAP** | HTTP/API/browser-related DAST, passive/active, Context/auth | Session cookies, request/response, attack evidence, test PII | Hosted/local topology, scan permissions, add-ons, OAST/callbacks, safe scope |
| **Aggregation platform** | Triage, dedup, severity/risk policy, dashboards | Aggregated findings, owners, exceptions, evidence refs | Data minimization, residency, RBAC, retention, integration access |

**Do not equate an open-source engine with the entire commercial product bearing the same brand.** Capabilities, licenses, scanning engines, remote connections, persistence, and alert APIs vary by version and edition.

### 9.1. Semgrep based on actual configuration

Semgrep can be used in **CLI scan workflows outputting JSON/SARIF**, and some setups integrate platforms/dashboards depending on configuration. When evaluating:

- Which CLI invocation runs organizational rules, and does it require network login or a remote registry?
- Are rules in a local repo or remote registry, with an approval and version-pinning process?
- Do outputs include sensitive code snippets/metadata?
- Does output go to stdout, CI artifacts, a dashboard, or all three?
- Do deeper features depend on specific editions/services?
- On forked PRs, does the scanner have overly broad access to secrets/branches?

Never write “Semgrep never sends source” or “Semgrep always uploads full source.” Check the **actual command, configuration, engine type, and network traffic**.

### 9.2. CodeQL based on actual configuration

CodeQL CLI typically creates an **analysis database** from source/build, executes queries, and exports results (such as SARIF). When evaluating:

- Eligibility to use CodeQL for the project/organization under current licenses and products.
- Databases built on local or cloud runners can contain sensitive derived representations.
- Does the build execute untrusted scripts or require secrets?
- Where are query packs/dependencies downloaded from, and how are versions pinned?
- What paths, messages, traces, locations, and snippets does SARIF contain?
- Is uploading SARIF to a code scanning dashboard or provider approved?
- Retention and deletion of databases, reports, caches, and artifacts after the job.

**Having the CLI does not mean every commercial use case is free**; check official licensing terms.

### 9.3. ZAP based on actual configuration

ZAP runs on a runner/host able to reach authorized targets. Data egress risk is rarely just “source code”; it includes **live HTTP traffic**, credentials/sessions, and response payloads.

- Does the scanner read/upload traffic via any proxy/callback/add-on?
- What is the retention on logs/history, and who can view them?
- Are active scans bounded by host, method, rate, and test identities?
- What callback infrastructure does OAST/Out-of-Band testing use?
- In a closed network, can ZAP reach the right staging routes and auth contexts?
- If running on an external cloud scanner, would it force exposing private staging to the Internet?
- Are active scanner exclusions set for destructive endpoints/transactions?

For SSRF/OAST or callbacks, inspect **what external domains receive interactions**—both outbound from the scanner and outbound from the tested application.

## 10. SAST dataflow: protecting source code at every step

```mermaid
flowchart TD
    R["Repository"] --> C["Checkout on CI runner"]
    C --> B["Build/extraction\nCodeQL DB"]
    C --> S["Semgrep rules/engine"]
    B --> Q["CodeQL queries/results"]
    S --> F["Findings JSON/SARIF"]
    Q --> F
    F --> L["Local restricted artifacts"]
    F -.->|"approved metadata only"| V["SaaS triage"]
    C -.->|"if SaaS clones repo"| V
    B -.->|"if uploaded as artifact"| V
    V --> T["Ticket / notification"]
```

### 10.1. Risks at checkout/build

- Repo clones include commit history and other branches unless checkout depth/filters restrict them.
- `.env`, local configs, generated files, or build secrets can land in the workspace.
- Build scripts (Gradle/Maven/npm) can execute PR code; on a privileged runner, this is a major trust boundary.
- CI runners may retain caches and artifacts longer than expected after jobs finish.
- A Git token with org-wide write permissions is unnecessary for a read-only scan.

**Controls:** least privilege, ephemeral workspaces, trusted branch protection, no secret access for untrusted PRs, dependency pinning, egress rules, artifact cleanup, and scan input allowlists.

### 10.2. Source code can leak indirectly via findings

An alert showing `src/main/java/.../PaymentSecretHandler.java`, SQL query snippets, source→sink traces, and function names reveals enough to reconstruct architecture. **“Only sending SARIF” does not mean no source code or sensitive data leaves.** Inspect the actual fields emitted by the pinned producer version.

### 10.3. “Does not store repos” is also insufficient

A service might process repos ephemerally yet retain logs/crash traces, tool outputs, support attachments, or backups. Ask about **retention and deletion across every layer**, not just the primary database.

## 11. DAST dataflow: traffic, sessions, and evidence can be sensitive

A ZAP session can record HTTP requests/responses such as:

```http
GET /api/documents/doc-qa-an-427 HTTP/1.1
Host: preview-427.example.test
Authorization: Bearer <redacted-test-token>
Cookie: SESSION=<redacted-cookie>
Accept: application/json
```

Synthetic response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"doc-qa-an-427","marker":"AN_ONLY_427"}
```

If production data is used instead of fixtures, responses may carry **PII, contract contents, personal tokens, or customer records**. ZAP History, HTML/JSON reports, HAR files, screenshots, and CI stdout can all capture this data. A SaaS DAST tool must be vetted seriously even if **it never sees source code**.

### 11.1. Three paths to map

```mermaid
flowchart LR
    Z["ZAP scanner\nself-hosted or service"] <-->|"request/response"| A["Approved staging app"]
    A --> DB["Synthetic fixtures\nDB/queue/cache"]
    Z --> H["Session history + alerts"]
    H -.->|"redacted export"| S["Security triage store"]
    Z -.->|"optional OAST callback setup"| O["OAST collaborator"]
    A -.->|"only authorized callback tests"| O
```

**Especially for OAST:** An app tested for SSRF or blind injection may issue DNS/HTTP callbacks to an **external collaborator service**. Approve the domain, callback data sensitivity, TTL/log retention, and outbound app egress, and never run such checks against real secrets or out-of-scope data.

### 11.2. Restricting requests and history

- Target only approved hosts/ports/API origins; never follow redirects into other environments.
- For API auth, use **limited-privilege QA identities**, never admin/provisioner credentials.
- Store tokens/sessions in a secret store; avoid logging raw `Authorization` and `Set-Cookie`.
- Define request caps, concurrency, time limits, active scan budgets, and excluded destructive operations.
- Mask or omit sensitive response bodies from reports. Redaction must **be tested**, not merely configured on paper.
- If raw evidence is needed for investigation, store it in a restricted internal artifact store with TTL and reviewer ACLs; send only approved data to SaaS dashboards.
- Do not treat every `pluginId` as one finding: retain URL/operation/param/role context without exposing real object IDs unnecessarily.

### 11.3. External scanners can force exposing staging

If the DAST engine runs purely in SaaS, scanning private staging may require public exposure, tunnels, agents, or network peering. Each option alters the threat model:

| Connection | Pros | Risks/conditions |
|---|---|---|
| Controlled public staging endpoint | Quick setup | Expands attack surface; requires allowlist/auth/TLS |
| VPN/private connectivity | Not directly public | IAM, routing, vendor IP/address management |
| Self-hosted DAST runner inside staging network | Directly reaches private APIs | Compromised runner/container can pivot laterally |
| Reverse tunnel/agent | Outbound connection from customer env | Agent credentials, traffic metadata, proxy trust |
| DAST on isolated ephemeral previews | Reduces risk to real systems | Requires fixtures, build parity, and cleanup |

Never expose production APIs or use real user accounts merely for convenient external service integration.

## 12. Mandatory source-code protection requirements

Technical requirements should be split into **control** and **verification method**, rather than writing “vendor has good security.”

| Control | Requirement to set | Evidence to verify |
|---|---|---|
| Data flow inventory | List full source/snippets/metadata/results/telemetry | Architecture diagram, payload samples, network test |
| Least privilege | Repo integration accesses only required repos/branches with minimum read rights | IAM scopes, app installation grants |
| Encryption in transit | Verified TLS on all relevant flows | Client/server config, TLS test, trust store |
| Encryption at rest | Storage, backups, object stores, logs properly encrypted | Vendor/infra assurance, KMS policy |
| Key management | Who manages keys, rotation, backups, and access | KMS/key lifecycle docs, audit |
| Identity & RBAC | SSO/MFA/SCIM or suitable integration; team-isolated roles | Role matrix, access tests |
| Multi-tenant isolation | Data/permission boundaries between customers | Vendor assurance, architecture review |
| Secrets scanning | Detection/token redaction/response masking before export | Test fixture with synthetic secret markers |
| Retention | TTLs for source clones, DBs, reports, logs, backups, support data | DPA/policy + deletion evidence |
| Deletion | Deletion on demand/contract end, backup expiration | Contract + exit test |
| Incident response | Notification timeline, scope, forensics cooperation | Incident SLA, escalation playbook |
| Audit | Who uploaded/viewed/dismissed/shared results | Audit export test, tamper controls |
| Network egress | Approved endpoints only; exceptions have owners | Firewall/proxy logs, deny tests |
| Resilience | SLA/backup/DR and fallback when vendor fails | Recovery evidence, runbook |
| Data location | Processing/storage/backup/subprocessor regions | DPA, deployment region, audit |

**Verification processes outweigh claims.** A clause stating “data is encrypted” does not specify who can decrypt it, who accesses backups, or whether logs and ticket attachments receive equivalent protection.

### 12.1. Distinguishing “no training” from “no processing/storage”

A vendor may have a policy against using customer data to train models, yet still process data to run features, store logs, provide support, keep backups, and fulfill other contractual purposes. Two distinct questions:

1. Is data **used for purposes beyond** delivering the service?
2. **Who processes/stores/receives** data and **for how long**?

Do not treat a “no AI training” checkbox as sufficient authorization to upload sensitive source code.

### 12.2. Hardening IAM for scanner integrations

A Git integration holding **write/admin scope across all repositories** can cause severe damage if its token leaks. Enforce:

- Repo/service-specific scoping, read-only unless a feature specifically requires writing.
- Separate service accounts for scanning vs. remediation tickets/comments.
- Short-lived credentials and rotation; avoid long-lived personal access tokens (PATs).
- SSO/MFA and break-glass policies; avoid unmonitored shared service accounts.
- Audit logs for granting/revoking access and downloading/exporting reports.
- Verify offboarded users immediately lose access to source/findings.

## 13. SaaS contracts, legal terms, and shared responsibility

**No single legal compliance template fits every company.** For client-owned code, personal data, or regulated industries, involve security, procurement, legal/privacy, and risk owners.

### 13.1. Vendor assessment checklist

1. **Data Processing Agreement (DPA):** defines data categories, purposes, processor/subprocessor roles, transfers, retention, and deletion.
2. **Source/IP ownership:** what rights does the vendor claim over source, snippets, and scan outputs? Can they reuse, share, or publish them?
3. **Regions & cross-border:** where are source/results/logs/support/backups processed; from which regions can support staff access them?
4. **Subprocessors:** cloud hosts, analytics, ticketing, support, and OAST providers; notice mechanism when the list changes.
5. **Security assurance:** independent audit reports such as SOC 2/ISO 27001 where applicable; verify scope and audit period rather than treating logos as proof.
6. **Breach notification:** timeline, point of contact, logs, scope, and investigation cooperation.
7. **Data return/deletion:** export formats, active/backup deletion timelines, post-trial/offboarding purge, verification support.
8. **Availability/exit:** SLAs, incident handling, and ability to maintain local scans during SaaS outages.
9. **AI/ML use:** data policies for model training, inference, and external processors; separate opt-in from defaults.
10. **Change management:** does the vendor notify customers when default dataflows/regions/features change?
11. **Audit support:** can they provide identity/access/deletion/incident logs for audits?
12. **Contract precedence:** marketing websites and actual product behavior must be reconciled against binding contract terms.

### 13.2. What certifications help with—and what they do not

An audit report or certificate helps clarify vendor controls, yet:

- It may cover only **one service/region**, not every component.
- It may be outdated or contain qualified exceptions.
- It does not replace a workflow-specific dataflow map.
- It does not prove compliance with every bespoke customer contract clause.
- It does not prevent user misconfigurations (such as making reports publicly accessible).

### 13.3. Data residency goes beyond the primary database address

Ask separately where each of these resides:

```text
Source upload or clone
  → temporary workspaces
  → scanner intermediate models
  → primary findings database
  → object storage / report artifacts
  → application/HTTP logs
  → backups and disaster recovery replicas
  → vendor support tooling
  → telemetry/analytics providers
```

If policy forbids certain data from leaving a region, **every branch** must be evaluated. Selecting a region in the UI does not guarantee support or backups stay in that same region.

## 14. CI/CD security: scanners often hold higher privileges than ordinary users

A pipeline can check out all source, read build metadata, call staging APIs, and upload reports. This is a **privilege concentration point** requiring protection.

### 14.1. Untrusted PR threat model

A pull request from a fork or untrusted branch could modify:

- Build scripts like Maven/Gradle/npm and scanner invocations.
- Scan configs/exclusions to silence rules.
- Package `postinstall` hooks, custom query/rule scripts.
- Upload/telemetry destinations.
- DAST target URLs, callback domains, or scripts running alongside CI secrets.

**Never execute untrusted PR code on a privileged runner holding Git write tokens, cloud credentials, or staging admin tokens.** Separate trusted policies/job definitions from untrusted source, apply least privilege, and review policy changes.

### 14.2. Self-hosted runners must also be sandboxed

Design recommendations:

- Ephemeral runner/container/VM per job where feasible; avoid persistent workspaces retaining other teams' repos.
- Never mount the Docker socket, host filesystem, or cloud metadata endpoints unless strictly necessary and hardened.
- Network segmentation between scanners, production databases, registries, and secret services.
- Dedicated service identities per repository/environment; avoid org-wide credentials.
- Encrypted/restricted CI artifacts deleted via TTL; never publish raw CodeQL DBs or ZAP History as public build artifacts.
- Pin tool versions, queries/rules/actions by checksum/signature/approved source; update via review.
- Cap CPU/memory/timeouts so scans cannot starve the cluster or cause DoS.

### 14.3. Local analyzers can still execute code

Some workflows require compilation/builds; compiler plugins, annotation processors, package scripts, custom rules/queries, or build tools may **execute repository code**. Never assume “static reading” SAST means the runner never runs code. Design sandboxes around actual extractor/build behavior.

### 14.4. Separate scan credentials from remediation credentials

A read-only Semgrep/CodeQL job does not need code-push tokens. A ZAP job needs viewer/role fixture accounts, **not** provisioner or production admin credentials. A SaaS dashboard might need Git integration to post PR comments; separate **read scan** permissions from **write comment** permissions.

## 15. Network egress policy: proving data does not leave

If a hard constraint states **“no source code or derived findings leave the network,”** the policy must span **both network and application layers**.

### 15.1. Control layers

- **DNS allowlist:** only essential hosts with assigned owners.
- **Outbound firewall/proxy:** whitelist API/update destinations; block direct egress rather than relying solely on proxy env vars.
- **TLS verification:** never disable cert checks; enforce proxy trust per policy.
- **Credentials isolation:** prevent PR scripts from reading proxy credentials or probing cloud metadata.
- **Artifact upload restrictions:** CI uploads only approved reports to designated storage.
- **Process logs:** track outbound endpoints, payload sizes, and timestamps; do not log bodies containing source.
- **Version regression:** after scanner upgrades, verify destinations and data schemas have not changed against policy.
- **Offline rules/queries:** mirror approved packs and verify checksums/licenses for air-gapped environments.

### 15.2. “Blocking Internet” can sometimes break detection capability

CodeQL query packs, Semgrep rules, scanner versions, ZAP add-ons, vulnerability intelligence, or OAST infrastructure may rely on network updates depending on configuration. If all egress is cut:

- Is there an approved mirror/import mechanism for updates?
- Who owns patching and ruleset freshness?
- How are signatures/checksums and download sources verified?
- Are tests relying on OAST collaborators disabled?
- Is internal certificate/OCSP/IdP resolution needed in the private environment?
- What is the schedule for verifying offline capability/coverage?

**Never promise “air-gapped has every feature of online SaaS.”** Document limitations and add compensating tests where features cannot run.

### 15.3. Controlled outbound testing

In a PoC using **synthetic repos and fixtures**:

1. Pin tool images/versions; run only in an authorized network sandbox.
2. Enable proxy/egress logging per policy.
3. Run a typical scan and capture all domains/IPs/destinations, request types, and volumes.
4. Compare against the vendor-provided architecture/dataflow.
5. Place **non-sensitive canary markers** in source/reports to detect unexpected payloads on permitted inspection channels.
6. Never log raw TLS plaintext of proprietary source code on unauthorized systems.
7. Establish an explicit “allowed/disallowed” allowlist and enforce it in CI/network policies.
8. Repeat when upgrading engines/plugins, adding integrations, or changing SaaS plans.

Inspecting logs **does not offer absolute proof** across every conceivable channel; pair it with configuration reviews, IAM, contracts, and runtime monitoring.

## 16. Retention, redaction, and post-scan deletion

### 16.1. How long is long enough?

A program can separate retention by artifact type:

| Type | Example policy (not a mandatory standard) | Objective |
|---|---|---|
| Checkout workspace | Delete when job finishes | Prevent source lingering on runners |
| CodeQL database/analysis cache | TTL per debug/incremental scan needs | Limit derived code exposure |
| Raw Semgrep/CodeQL SARIF | Restricted to triagers, time-bound retention | Retain evidence, then purge |
| ZAP full HTTP history | Short TTL, restricted access, redacted | Contains private cookies/responses |
| Redacted findings/triage | Retained per audit/SLA policy | Track issues across runs |
| Aggregate metrics | May be kept longer without sensitive fields | Trend reporting |
| Backups/support attachments | Separate timelines must be verified | Prevent residual data after deletion |

**Do not assume example TTLs satisfy legal requirements.** Base them on audit, contractual, and classification rules; some logs may require longer retention by regulation while source/raw traffic must be purged promptly.

### 16.2. Redaction must target real data formats

A pipeline that only masks the string `Authorization` in JSON can miss:

- JWTs in cookies/query strings/bodies.
- URL-encoded tokens, base64 payloads, or custom headers.
- PII in JSON/HTML responses or screenshots.
- Snippets containing secrets/hardcoded credentials.
- Filenames/paths revealing customer names.
- Stack traces echoing payloads.
- OAST callback URLs correlated with test instances.

Test redaction with synthetic markers and real format parsers. If redaction strips evidence needed for triage, store raw evidence in a **restricted internal store** and upload only approved pointers/summaries externally.

### 16.3. Deletion and offboarding

When a trial ends or switching vendors:

1. Revoke Git App installations, OAuth grants, PATs/API keys, webhooks, and scanner agents.
2. Export historical findings/rules/triage/ownership in a usable format.
3. Delete active source/results through the contractual process.
4. Confirm scheduled purging of backups/logs/support copies, obtaining verification evidence if available.
5. Remove CI workflows and upload tokens pointing to the old vendor.
6. Check webhooks/notifications and ticketing integrations.
7. Test that offboarded users can no longer read historical findings.
8. Save an audit record with timestamp, owner, and outcome.

**Never click “Delete account” and assume source has vanished from every system.**

## 17. Comparing operational capacity and total cost of ownership (*TCO*)

### 17.1. Looking beyond license sticker price

TCO can be modeled as:

```text
TCO = license/subscription
    + compute/storage/network
    + build and scan runtime
    + operational staff/patching
    + rule/query maintenance
    + onboarding and training
    + incident and compliance review
    + integration/migration costs
    + downtime/recovery risks
```

With self-managed, license fees may be lower while **infrastructure and staffing costs are higher**. With SaaS, infrastructure overhead is lower, yet per-seat, per-repo, scan-volume, storage, overage, and vendor/region fees apply. Hybrid incurs **both local ops and cloud management**.

### 17.2. Scaling cost considerations

| Workload | What to measure |
|---|---|
| 10 small Java repositories | Setup/onboarding, scans per PR, triage coordination |
| Large Java/JS monorepo | CodeQL DB build time, memory, incremental scan support |
| Hundreds of repositories | Inventory/policy centralization, user/permission lifecycle |
| Large authenticated SPA | ZAP crawl/browser readiness, session maintenance |
| Multi-role/multi-tenant API | Number of authenticated scenarios and fixture maintenance |
| Ephemeral previews | Provision/deploy/cleanup cost, scan concurrency |
| Air-gapped product | Rule pack updates, manual patching process, staff availability |
| Distributed organization | Report access, SSO, evidence data boundaries |

Do not extrapolate throughput for a real monorepo or ZAP request volume on a complex API from a “hello world” PoC.

### 17.3. Team capabilities required

Self-hosted requires operating scanner infrastructure, monitoring, upgrades, storage, database backups, rule curation, and incident response. SaaS still requires AppSec triage, policies, repository connector management, IAM, DLP, and vendor governance. **Buying SaaS does not eliminate reading/verifying findings and fixing code.**

## 18. Three reference architectures

### 18.1. Architecture A — Self-managed with results kept internal

```mermaid
flowchart LR
    G["Private Git"] --> R["Ephemeral isolated CI runner"]
    R --> C["Semgrep + CodeQL CLI"]
    C --> S["Restricted SARIF/JSON store"]
    S --> D["Internal triage dashboard"]
    R --> Z["ZAP runner"]
    Z <-->|"approved requests"| T["Sandbox staging with fake data"]
    Z --> S
    P["Approved offline/mirrored rules"] --> C
```

Pros: can keep source/findings inside organizational boundaries with tight egress control. Cons: self-managing rules, licenses/updates, dashboards, storage, and scanners. **Verify** that the Git host, CI, artifact store, and update feeds also sit within approved data boundaries; the diagram is an architectural target, not an automatic guarantee.

### 18.2. Architecture B — SaaS scanner or SaaS triage

```mermaid
flowchart LR
    G["Approved repository"] --> V["SaaS engine or orchestrator"]
    V --> D["SaaS dashboard"]
    V --> T["Ticketing/CI status"]
    S["Staging target"] <-->|"authorized traffic only"| V
```

Fits **when** source/traffic/result transfers are approved and vendor assurance plus data processing meet hard constraints. If staging is private, plan connectivity carefully; never expose it arbitrarily to the Internet. Never place real customer data in test environments.

### 18.3. Architecture C — Hybrid local scan + SaaS management

```mermaid
flowchart LR
    G["Private repository"] --> R["Customer runner"]
    R --> S["Local Semgrep/CodeQL"]
    R --> Z["Local ZAP"]
    Z --> T["Private staging"]
    S --> L["Local raw findings"]
    Z --> L
    L --> F["Policy redaction/allowlist"]
    F -.->|"approved summary only"| V["SaaS triage/control plane"]
    V --> I["Owner, ticket and status"]
```

**Configurations must be verified in practice:** some products require detailed data for deduplication/triage and may not support arbitrary redacted summaries. In that case, do not market it as “hybrid without sending source”; adjust the design, pick another product, or keep an internal dashboard.

### 18.4. Do not confuse self-managed with air-gapped

A self-managed runner inside a cloud VPC may still reach Git SaaS, SaaS object storage, and vendor telemetry. Calling something air-gapped requires **defining every boundary** (offline updates, network isolation, identity, data transfer, logs) and verifying against policy—not merely omitting a SaaS dashboard.

## 19. Decision process: mandatory conditions first, scoring second

A common governance failure is picking the highest-scoring tool **even when** its workflow requires uploading source code barred by customer contracts. Speed or UI points cannot override legal rules, IP protection, or mandatory network egress constraints.

### 19.1. Step 1 — Document workload and data classification

```yaml
decisionContext:
  application: payment-api
  owner: team-payments
  classification: RESTRICTED
  languages: [Java, JavaScript]
  repository: approved-private-git
  environments: [isolated-staging]
  desiredChecks:
    - sast-on-pull-requests
    - dast-on-release-candidates
    - authenticated-authorization-regression
  nonNegotiable:
    - no-unapproved-full-source-upload
    - no-production-credentials-in-scanners
    - restricted-raw-findings-stay-in-approved-store
    - DAST-targets-and-callbacks-must-be-allowlisted
    - enforce-retention-and-audit
```

These fields are **hypothetical internal examples only**. Classification, customer obligations, retention periods, and approved services must be confirmed by data owners, security/compliance, and authorized decision-makers.

### 19.2. Step 2 — Establish hard gates

| Code | Question requiring an answer | If failed |
|---|---|---|
| `G1—DATA_FLOW` | Where do source, snippets, derived DBs, traffic, and logs go? | Do not grant connectivity until clarified |
| `G2—IP` | Are contractual source usage and IP protections acceptable? | Stop/negotiate or change architecture |
| `G3—LEGAL` | Are data residency, privacy, and customer obligations met? | Do not send real data for PoC |
| `G4—IDENTITY` | Do Git/CI/scanner tokens enforce least privilege and revocation? | Do not integrate repositories |
| `G5—EGRESS` | Are outbound and artifact destinations allowlisted? | Block export or redesign |
| `G6—DAST` | Are targets, test identities, and destructive exclusions approved? | Do not run active scans |
| `G7—AUDIT` | Are retention, deletion, export, audit, and incident response in place? | Do not send sensitive findings to the service |
| `G8—LICENSE` | Are engine/rule/query rights valid for the use case? | Do not run outside license scope |
| `G9—COVERAGE` | Are minimum SAST/DAST checks met, or compensating controls defined? | Do not claim complete coverage |

**Hard gates are knockout conditions**, not soft criteria added to a total score. Valid exceptions require an owner, authorized approver, bounded scope/time, and compensating controls—never simply toggling `approved: true` in config.

### 19.3. Step 3 — Weighted scoring matrix

Below is an **illustrative calculation**, never an objective ranking or evaluation of any specific product. Rate from 1 (poor fit) to 5 (strong fit), with weights summing to 100.

| Criterion | Weight | Self-managed | SaaS | Hybrid |
|---|---:|---:|---:|---:|
| Source egress control | 25 | 5 | 2 | 4 |
| Data locality and isolation | 20 | 5 | 2 | 4 |
| CI/CD integration speed | 15 | 3 | 5 | 4 |
| Detection fit for workload | 15 | 4 | 4 | 4 |
| Existing operational capacity | 15 | 2 | 5 | 3 |
| Estimated total cost | 10 | 2 | 4 | 3 |
| **Weighted sum / 500** | **100** | **380** | **340** | **375** |
| **Normalized / 100** | | **76** | **68** | **75** |

```text
score(option) = SUM(weight[i] * rating[option,i]) / 5

Self-managed = (125+100+45+60+30+20)/5 = 76
SaaS         = ( 50+ 40+75+60+75+40)/5 = 68
Hybrid       = (100+ 80+60+60+45+30)/5 = 75
```

Score only options that **passed hard gates**. Another organization with public repos and small ops teams may score SaaS higher; or self-managed may score lower if continuous rule-pack updates are infeasible.

### 19.4. Step 4 — Record assumptions and confidence

A “5/5 on source protection” must point to network traces, contracts, architecture docs, and sample reports. If you have not checked whether CodeQL DBs or Semgrep snippets are uploaded, record **`UNKNOWN`** rather than guessing. A credible review uses only **evidence-backed scores**.

## 20. Proof of Concept: measure both security and dataflows

A tool-selection PoC must measure at least two axes: **accurate vulnerability detection** and **data protection/operational workflow fit**. Alert counts alone are insufficient: high counts may reflect duplicates or false positives.

### 20.1. Labeled test corpus

Use an **authorized synthetic** repository and application fixture with safe/unsafe pairs to test discrimination:

| Fixture | Objective | Expected evidence |
|---|---|---|
| `SAST-01` | Java request input concatenated into SQL string to JDBC sink | Unsafe path detected if ruleset supports |
| `SAST-02` | Same API using parameter binding | Safe sink not falsely flagged |
| `SAST-03` | DOM input reaching `innerHTML` | Detected if engine/ruleset has coverage |
| `SAST-04` | DOM input using `textContent` | Text display path not falsely flagged |
| `SAST-05` | Misconfigured Spring Security fixture | Detection or documented capability gap |
| `SAST-06` | Source line shifts while risk path stays constant | Finding identity does not falsely duplicate |
| `DAST-01` | Lab response missing a defined security header | Evidence tied to exact route/method |
| `DAST-02` | User A logs in and reads object A | Positive auth control PASS |
| `DAST-03` | A tries reading private object B (same role/tenant) | Policy-based authorization assertion |
| `DAST-04` | Session expires mid-scan | Scanner detects `AUTH_NOT_VERIFIED` |
| `DAST-05` | Destructive endpoint excluded from generic active scan | Zero side effects |
| `OPS-01` | Synthetic dummy secret marker in fixture repo | Does not leak through forbidden export channels |
| `OPS-02` | Rerun/re-import of same report | Does not duplicate logical findings |
| `OPS-03` | Rule pack update/offline mirror | Integrity check and detection verified |

**Never build exploitable test fixtures on public services.** Intentionally vulnerable fixtures belong strictly in an isolated lab with synthetic data and a network sandbox.

### 20.2. Measuring detection quality

Once the corpus has reviewer-confirmed ground truth:

- **True positive (TP):** accurately flags a risky path.
- **False positive (FP):** flags a path whose review proves no violation occurs.
- **False negative (FN):** flaw exists within testable scope yet the tool misses it.
- **Duplicate:** multiple observations of the same logical finding requiring deduplication.
- **Inconclusive/coverage gap:** did not run, route unreached, or rule unsupported—never counted as “no bugs.”

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)

Use only when ground truth, rulesets, and comparison scope are equivalent;
never divide by 0—record N/A.
```

For BOLA, generic ZAP scans lack full business policy context. Combine **authenticated ZAP scanning with API authorization regression tests**, recording precisely which tool proved what. Never penalize a tool outside its stated capabilities for an unfair comparison.

### 20.3. Measuring outbound data and operations

- Pin and record repo/commit/ruleset/engine versions and scan type.
- Domains, destinations, volumes, outbound protocols, and request timing.
- Actual payload schemas: do source, snippets, paths, CodeQL DB, ZAP history, or tokens appear in reports?
- Scan wall time (p50/p95), CPU/RAM, CodeQL database size, cache, queuing.
- Semgrep file/rule coverage, skipped paths, and parse errors.
- Which routes/operations/roles/tenants ZAP actually hit, and any side effects.
- Counts of TP/FP/FN, false-positive triage time, and duplicate ratio.
- CI integration, issue identity, historical trends, export/deletion, and audit log quality.
- Costs of licenses, staffing, network/storage, support, and incident response.
- When SaaS is unavailable or offline, does the pipeline return `SCAN_FAILED` or a properly scoped fallback?

### 20.4. Repeating the PoC

Run the same corpus, commit, versioned ruleset, test identities, and fixture version. Repeat once after a scanner upgrade to spot shifts in data schemas, fingerprints, or outbound destinations. Never compare tools from differently configured demo slides.

### 20.5. Sample PoC record (synthetic data)

```yaml
poc:
  id: POC-SEC-TOOLS-427
  environment: isolated-lab
  repository: synthetic-security-fixture
  toolVersions: pinned-and-recorded
  dataClass: synthetic-only
  reviewers: [appsec, platform, privacy]
  checks:
    targetAndPermissionsApproved: true
    dataEgressTraced: true
    sourceExportCompliant: true
    scanCoverageObserved: true
    deletionTestDocumented: true
  observations:
    knownVulnerableCases: 6
    testedVulnerableCases: 6
    expectedSafeControls: 5
    unapprovedOutboundDestinations: 0
  decision: EVIDENCE_REVIEW_PENDING
```

These are synthetic numbers illustrating the schema, **not measurements of any vendor**.

## 21. Selection scenarios under specific constraints

### 21.1. Open-source project team

The repository is legitimately public; the team has minimal ops capacity and wants fast PR feedback. **SaaS or CI-hosted scanners** can fit if licenses/Git scopes, contributor metadata, retention, and data handling are approved. DAST still needs synthetic staging—never point ZAP at unauthorized sites.

**A public repo does not mean** Git tokens, pipeline logs, private issues, or staging data are public.

### 21.2. Financial service with proprietary code

Policy forbids full code and dataflow traces from leaving the network; staging is private. **Self-managed SAST/DAST** can fit well if egress, updates, CodeQL database retention, runner sandboxing, and Git access are controlled. Hybrid fits only if the vendor **genuinely supports** withholding prohibited data and this is verified.

Running engines internally while granting runners an org-wide Git write PAT or open Internet egress remains a major risk.

### 21.3. Multi-language monorepo with hundreds of owners

Requires centralized policies, ownership, deduplication, and dashboards. **Hybrid** can balance local execution with SaaS triage, provided data minimization, issue identity, Semgrep/CodeQL rule coverage, SCM access, SSO/RBAC, and SARIF support are measured. A self-hosted dashboard is also a candidate if ops capacity suffices.

### 21.4. Private multi-tenant, multi-role API

External DAST SaaS struggles to reach private staging. A **ZAP runner inside the private network** paired with targeted API tests usually covers role/tenant BOLA better. If using a vendor agent/tunnel, review credentials, routes, and logs. Never expose staging publicly as an accidental side effect.

### 21.5. Air-gapped or strictly restricted networks

Verify offline operation of engines/rules/query packs and licenses, checksummed mirrors, update cadences, and self-managed triage. Where OAST/online features are absent, document **capability gaps** and select alternative tests instead of claiming full coverage.

### 21.6. Lean staff with highly sensitive source

Do not default to “SaaS at all costs” or “self-host everything.” Segment by repo classification, start with CLI + local results, or pick private-runner SaaS only when outbound payloads and retention actually comply. Both models still require human accountability for triage, fix verification, and governance.

## 22. Policy-as-code for report export permissions

An organization can enforce a rule that **raw artifacts above a certain classification must not be uploaded to unapproved SaaS destinations**, while approved summaries may be exported.

```yaml
scannerDataPolicy:
  schemaVersion: data-governance/v1

  repositories:
    - id: repo-public-example
      classification: PUBLIC
    - id: repo-payment-core
      classification: RESTRICTED

  destinations:
    - id: internal-results
      allowedClassifications: [PUBLIC, INTERNAL, RESTRICTED]
      encryptionRequired: true
      auditRequired: true
    - id: approved-saas
      allowedClassifications: [PUBLIC, INTERNAL]
      allowFullSource: false
      allowFullHttpHistory: false
      allowedPayloads:
        - redacted-finding-summary

  defaultDeny:
    unclassifiedData: true
    unauthorizedOutbound: true
    unapprovedDestinations: true

  controls:
    requireTrustedDataClassification: true
    requireVendorApproval: true
    requireRedactionTest: true
    requireRetentionAndDeletionPolicy: true
    requireAuditedDecision: true
```

**This is not a configuration loadable directly into Semgrep/CodeQL/ZAP**; it is an illustrative schema. It requires a policy engine and a **trusted classification source**, preventing PR authors from editing `classification: PUBLIC` or `approvedDestination` to bypass controls.

### 22.1. Decision logic

```text
allowExport(repo, artifact, destination, scanRun) =
    classificationFromTrustedInventory
    AND artifactContentClass <= approvedDestinationClass
    AND destinationVendorApprovalValid
    AND payloadTypeExplicitlyAllowed
    AND redactionTestsPassed
    AND scopedIdentityAndEncryptionValid
    AND egressPolicyPermitsDestination
    AND retentionAndDeletionDefined
    AND auditEventRecorded
otherwise DENY
```

Never **report scan PASS** if an export is blocked and the pipeline ends up with no report and no local gate. Retain restricted evidence locally and set the proper status.

## 23. End-to-end data-secure CI/CD integration

```mermaid
flowchart TD
    A["PR / release"] --> B["Verify repo class + branch trust"]
    B --> C["Choose approved scanner topology"]
    C --> D["Isolated checkout with scoped token"]
    D --> E["Semgrep + CodeQL\nsource/rules coverage"]
    E --> F["Raw findings in restricted store"]
    F --> G["Redact/validate export payload"]
    G --> H{"Destination approved?"}
    H -->|"Yes"| I["Upload allowed summary only"]
    H -->|"No"| J["Keep local evidence,\nblock outbound"]
    C --> K["Deploy authorized staging\nsynthetic fixtures"]
    K --> L["Verify auth + run safe ZAP"]
    L --> M["DAST evidence and coverage"]
    M --> F
    I --> N["Triage + risk gates"]
    J --> N
    N --> O["Audit + cleanup"]
```

### 23.1. Separating permissions and trust levels

- **Checkout token:** read-only, repo-specific.
- **Scan runner identity:** sandboxed, no cloud production secrets.
- **DAST principal:** role-scoped QA test accounts, no admin/provisioner tokens.
- **Report uploader:** write-only to approved destinations, not a Git admin.
- **Triage user:** RBAC by team/asset; audited dismissals/acceptances.
- **Approver:** authorized to approve policy exceptions, separated from requester when required.

### 23.2. Configuration sources require integrity

If an untrusted PR can alter `scan-config.yml`/action scripts to disable rules or exfiltrate reports to another host, an attacker can force a “pass” or steal source. Store controls in protected workflows, pin third-party actions/images, review config edits, and evaluate security policy independently of PR code.

### 23.3. Artifact upload is a form of data transfer

Even a SAST scan running entirely on a self-hosted runner can leak source off-network if an `upload-artifact` step sends the whole workspace, CodeQL DB, or raw SARIF to unapproved cloud storage. Enforce **explicit file allowlists**, redaction tests, access controls, and TTLs—never use `**/*` wildcards.

### 23.4. When scanner/triage services are unavailable

Distinguish:

```text
SCAN_COMPLETE + COVERAGE_COMPLETE + NO_BLOCKING_RISK
  → PASS within declared scope

SCAN_COMPLETE + VALID_RISK_EXCEPTIONS
  → PASS_WITH_APPROVED_EXCEPTIONS (risk still exists)

SCAN_FAILED / QUERY_DISABLED / SOURCE_NOT_SCANNED
  → INCONCLUSIVE_COVERAGE / SCAN_FAILED

DAST_CANNOT_AUTHENTICATE / TARGET_UNREACHABLE
  → AUTH_NOT_VERIFIED / NOT_RUN, not PASS

REPORT_UPLOAD_FAILED
  → LOCAL_RESULT_AVAILABLE if verified, but
    remote dashboard missing != fixed
```

An issue might already be fixed while an old scanner still raises a false positive; conversely, a scanner losing source scope can emit 0 alerts while the vulnerability persists. Quality gates need **coverage metadata and evidence**, not just dashboard alert counts.

## 24. Finding quality and post-selection lifecycle

Tool selection does not stop at engines and contracts. Evaluate how easily the tool lets the team **read, verify, handle false alerts, and remediate**.

| Capability | Verification question |
|---|---|
| Source-to-sink / taint trace | Do Semgrep/CodeQL reports provide sufficient paths and callsites for review? |
| DAST reproducibility | Does the ZAP report include route/method/parameter/role/fixture and redacted evidence? |
| False-positive triage | Does it capture reason, reviewer, date, and narrow scope rather than just “Ignore”? |
| Accepted risk | Does it record owner, residual risk, approval, expiry, and review? |
| Dedup | Do shifting line numbers duplicate findings or falsely mark them fixed? |
| Workflow | Do PR comments, ticket routing, SLAs, and security gates have accountability? |
| Coverage visibility | Does it report file/rule/parser errors and DAST route/auth coverage? |
| Data minimization | Can raw evidence stay internal while exporting only policy-approved summaries? |
| Exportability | Are JSON/SARIF/APIs and history complete enough to switch vendors? |
| Regression | Can issues reopen and suppressions be removed after `FIX_VERIFIED`? |

**Do not choose a tool solely for a pretty dashboard.** Reports lacking build/identity/trace context cause mis-triage, lingering false positives, or accidental closure of real vulnerabilities.

## 25. Recording an auditable decision

```yaml
toolSelectionDecision:
  id: DEC-2027-TOOLS-427
  state: POC_APPROVAL_ONLY
  requestedBy: appsec-engineer
  decisionOwner: appsec-lead
  businessRiskOwner: payments-owner

  scope:
    repositories: [repo-payment-core]
    classification: RESTRICTED
    environments: [isolated-staging]

  approvedArchitecture:
    sastExecution: customer-controlled-runner
    dastExecution: private-staging-runner
    rawFindingsStorage: restricted-internal
    externalDashboard: no-source-or-full-http-history

  requiredControls:
    - scoped-repo-read-identity
    - outbound-allowlist
    - encrypted-short-lived-artifacts
    - approved-rule-update-mirror
    - verified-zap-auth-scope
    - redacted-export-policy

  evidenceRefs:
    - ARCH-REVIEW-427
    - EGRESS-POC-427
    - RETENTION-REVIEW-427
    - DETECTION-POC-427

  openQuestions:
    - confirm-offline-query-pack-license-and-updates

  reassessmentTriggers:
    - vendor-data-flow-changed
    - repo-classification-changed
    - new-production-dast-scope
```

**This hypothetical template is not a real approval.** `POC_APPROVAL_ONLY` does not authorize uploading production source or scanning outside the sandbox. Decisions/approvals must be verified via an access-controlled workflow, not trusted from self-edited YAML text.

### 25.1. When must the choice be re-evaluated?

- A repository moves from `INTERNAL` to `RESTRICTED` or begins handling new data types.
- The vendor changes regions, subprocessors, default features, or terms.
- An engine upgrade alters outbound endpoints, telemetry, or report payloads.
- CI migrates to cloud runners in a different region or stores logs elsewhere.
- DAST needs additional routes or production scope opened.
- Licensing/cost, service availability, or vulnerability coverage changes.
- A connector token leaks or a third-party supply-chain alert occurs.
- The organization switches vendors, integrates M&A, or changes data owners.
- Auditors require backup/support deletion evidence currently unavailable.

## 26. Common mistakes when choosing a deployment model

### 26.1. “The CLI runs locally, so outbound egress is zero”

**Wrong:** CLIs may fetch rules, verify licenses, send telemetry, or upload reports depending on configuration. **Fix:** inspect flags, vendor terms, network traces, and actual sample payloads for the chosen tool/version.

### 26.2. “SARIF is just findings, not sensitive data”

**Wrong:** SARIF can contain paths, snippets, dataflow traces, and messages. **Fix:** apply classification, payload parsing/redaction, and access controls.

### 26.3. “The CodeQL database is compressed, so uploading it is safe”

**Wrong:** The database holds derived code representations. **Fix:** keep in restricted storage with TTL, block out-of-policy uploads, and check backups/caches.

### 26.4. “Picking SaaS with a good UI means we don't need AppSec”

**Wrong:** Scanner alerts still require triage, validation, false-positive investigation, and remediation owners. **Fix:** evaluate human workflows and issue lifecycles.

### 26.5. “Self-hosted never needs updates”

**Wrong:** Stale rule packs/engines degrade detection; parsers themselves can carry CVEs. **Fix:** maintain update mirrors, patch schedules, and detection regression tests.

### 26.6. “Using ZAP SaaS by exposing all of staging publicly”

**Wrong:** Expands attack surface and risks leaking auth/data. **Fix:** use a reviewed agent/private runner/tunnel, authorized scope, and synthetic fixtures.

### 26.7. “Vendor doesn't train on code, so it surely doesn't store code”

**Wrong:** Training purpose and storage/processing/log retention are distinct concepts. **Fix:** verify DPA, dataflow map, and deletion proof.

### 26.8. “More alerts means a better tool”

**Wrong:** Must weigh precision, recall, duplicates, severity context, and coverage. **Fix:** evaluate on a labeled corpus with manual verification.

### 26.9. “SAST alone covers runtime authorization”

**Wrong:** Gateways, sessions, dynamic roles, and object ownership may surface only in API/DAST tests. **Fix:** pair Semgrep/CodeQL code review with ZAP/authenticated regressions.

### 26.10. “ZAP alone is enough, no SAST needed”

**Wrong:** DAST observes only reachable paths and can miss sources/sinks or disabled feature flags. **Fix:** static analysis and security tests complement each other.

### 26.11. “During a SaaS outage, allow merge because 0 alerts appeared”

**Wrong:** Missing reports do not mean zero issues. **Fix:** fail with `SCAN_FAILED`/`INCONCLUSIVE` and follow a contingency plan.

### 26.12. “Deleting the vendor account revokes all access”

**Wrong:** Git App grants, tokens, webhooks, agents, or backups may persist. **Fix:** perform full offboarding and verify revocation/deletion.

### 26.13. “Disable noisy rules to keep the gate green”

**Wrong:** Shrinks coverage and hides other findings. **Fix:** apply narrow false-positive suppressions with reason/reviewer and review rule quality.

### 26.14. “Give ZAP admin privileges so it sees every API”

**Wrong:** Fails to test horizontal authorization for regular users and enlarges blast radius. **Fix:** use role/tenant-scoped accounts, fixtures, and positive/negative controls.

## 27. Practical exercises

### Exercise 1 — Map the dataflow

Semgrep runs on a self-hosted runner, yet the full SARIF file is pushed to a SaaS dashboard.

**Task:** Identify the execution plane, source acquisition, findings plane, and data egress; show what SARIF might expose and what evidence is required.

### Exercise 2 — Hard constraint

Customer contracts forbid sending full source or derived analysis traces outside approved systems. A SaaS product requires cloning the entire repo yet scores 5/5 on usability.

**Question:** Can it be chosen on high total score? **Hint:** Hard gates must pass before scoring; if not, redesign or reject.

### Exercise 3 — Data classification

List 10 data types that could appear in CodeQL DB, Semgrep output, SARIF, Git connectors, CI logs, and ZAP HTTP history. Assign a classification and retention under a hypothetical policy for each.

### Exercise 4 — DAST privacy

ZAP currently scans a staging environment populated with copied production data and saves full HTTP history in cloud artifact storage.

**Task:** Design the migration to synthetic fixtures, redaction tests, restricted storage, TTLs, and cleanup.

### Exercise 5 — Vendor questions

Write eight specific questions covering regions, subprocessors, backup retention, support access, IP rights, incident notifications, deletion proof, and model training; distinguish marketing claims from contract terms.

### Exercise 6 — Untrusted PR

A forked PR edits scanner config to exfiltrate findings to another host while the CI job still holds cloud tokens.

**Task:** Design boundaries for branch trust, workflow integrity, short-lived credentials, and egress allowlists.

### Exercise 7 — Offline rule freshness

An organization runs an air-gapped environment where CodeQL/Semgrep rules have gone un-updated for months.

**Task:** Plan mirroring/version pinning, checksums, refresh schedules, and regression fixtures.

### Exercise 8 — Operational cost

A team with 200 Java/JS repos and no AppSec Ops has an approved SaaS vendor. Compare TCO/maintenance/developer experience/data risks against self-managed and hybrid.

### Exercise 9 — Scoring matrix

In the Section 19 table, lower the egress control weight to 10 and raise operational capacity to 30 (keeping total 100). Recompute scores and explain why hard constraints still retain veto power.

### Exercise 10 — Egress verification

Design a PoC using a synthetic repo with markers, network proxy logs, a pinned scanner, and an expected export schema to verify source code does not reach prohibited destinations.

### Exercise 11 — SaaS DAST and private APIs

Three options: temporary public staging, private agent/tunnel, local ZAP runner. Compare security impact, identity control, operational complexity, and consent.

### Exercise 12 — Wrongly closing findings

A CodeQL alert disappears because SARIF upload failed while the source scan was incomplete. Choose the right status and state the evidence required to verify remediation.

### Exercise 13 — Vendor exit

Plan exporting historical findings, deleting source/reports, revoking OAuth/Git integrations, cleaning CI scripts, and verifying data deletion from backups/support per contract.

### Exercise 14 — Document the decision

Draft a `toolSelectionDecision` including classification, deployment topology, hard constraints, PoC refs, approver, unverified assumptions, and re-evaluation triggers.

## 28. Pre-selection checklist

- [ ] Determined that SAST requires source/rules and DAST requires runtime/identity/targets.
- [ ] Assigned owners, data classifications, and IP/contractual protection obligations.
- [ ] Hard constraints defined **before** scoring.
- [ ] Created a threat model and mapped execution/source/control/findings/telemetry planes.
- [ ] Know where source is checked out and where compilation/build creates the CodeQL DB.
- [ ] Know where Semgrep/CodeQL/ZAP engines execute and license entitlements.
- [ ] Know where repo clones, extracted DBs, raw findings, HTTP histories, and backups reside.
- [ ] Classified snippets/traces/URLs/credentials as potentially sensitive data.
- [ ] Never assume private runner means zero outbound traffic.
- [ ] Never assume every SaaS uploads full source without verifying.
- [ ] Never assume self-managed is automatically air-gapped.
- [ ] Audited outbound endpoints, telemetry/updates, agents, and support tools.
- [ ] Enforced egress allowlists, proxy/firewall controls, and verification logs.
- [ ] Enforced source artifact/rule pack provenance, version pinning, and patch cadence.
- [ ] Repo connectors hold minimum permissions and revocation procedures.
- [ ] Untrusted PRs never receive privileged runners or secrets.
- [ ] Runner sandboxing/ephemeral storage, quotas, and segmentation are in place.
- [ ] Git actions/plugins/dependencies are reviewed and pinned per policy.
- [ ] Vendor DPA covers purpose, IP, locations, subprocessors, and support access.
- [ ] Data residency covers logs/backups/telemetry, not just the primary DB.
- [ ] Security assurance/audit evidence matches the exact product scope.
- [ ] SSO/MFA/RBAC/tenant isolation and reviewer/approver audit logs exist.
- [ ] Encryption in transit/at rest and key management verified.
- [ ] Retention/deletion/exit plan covers full source, reports, logs, and support.
- [ ] ZAP targets/roles/tenants/Context and active scan budget approved.
- [ ] DAST uses synthetic fixtures—never production PII or real credentials.
- [ ] Full HTTP history/ZAP cookies or JWTs never sent to unapproved locations.
- [ ] OAST callback destinations and data movement threat-modeled if used.
- [ ] PoC corpus covers real/synthetic findings plus positive/negative controls.
- [ ] Measured precision, recall, duplicates, false-positive triage, and coverage.
- [ ] Measured CPU/RAM, runtime, egress, storage, and total cost of ownership.
- [ ] Findings support triage, scoped suppressions, and expiring accepted risks.
- [ ] Stable logical finding IDs and verified remediation workflow exist.
- [ ] CI separates scan completion, coverage completion, and security gates.
- [ ] Never reports PASS when rules/files/routes/auth are missing or SaaS is unavailable.
- [ ] Offline update, disaster recovery, and vendor transition plans exist.
- [ ] Decision records owner, approver, evidence, assumptions, and review triggers.

**Conclusion:** Choosing SAST/DAST tools is not merely comparing alert counts, sticker prices, or UIs. **On-premises** helps control source/networks when properly hardened and patched; **SaaS** can speed up onboarding/collaboration when dataflows, identity, contracts, and retention comply with policy; **hybrid** can combine both benefits yet **does not automatically stop data from leaving the network**. Check hard constraints by source classification first, run PoCs evaluating both Semgrep/CodeQL/ZAP quality and outbound payloads, and only then score TCO and developer experience. With clear evidence, approved architecture, and solid quality gates, DevSecOps teams can leverage SAST/DAST while protecting source code and assessing risk honestly.

## References

- [OWASP SAMM](https://owaspsamm.org/) — maturity model for software security programs.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — contextual security requirements and verification.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — DAST testing, scoping, and evidence.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Context, auth, Automation Framework, scan policies, add-ons.
- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rules, scan outputs, and workflow integrations per version/edition.
- [CodeQL Documentation](https://codeql.github.com/docs/) — databases, queries/dataflow, SARIF, and CLI; check official license terms.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — results, locations, traces, and metadata.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — security verification processes in the SDLC.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — access, audit, system communications, and risk controls.
- [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure software development practices guide.
- [CNCF Cloud Native Security Whitepaper](https://www.cncf.io/reports/cloud-native-security-whitepaper/) — cloud-native and supply chain security.
- [GitHub — Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — securing CI workflows and secrets.
