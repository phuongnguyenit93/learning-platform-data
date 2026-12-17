# Open Design and Threat Intelligence

> **Chapter:** Open design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Design security mechanisms that stay trustworthy when principles, protocols, and general implementation patterns are known; use *threat intelligence* to stress-test assumptions, trust boundaries, and architectural choices before deployment. Pair least privilege, secure defaults, defense in depth, attack surface reduction, and fail-secure error handling.

## 1. Where Open Design Meets Threat Intelligence

Suppose a SaaS application exposes a financial report export API. The development team protects it by placing the endpoint at an obscure path, omitting it from public UI docs, and sharing the request format with only a few internal clients. Later, threat intelligence reports an active campaign scanning APIs, abusing exposed admin actions, and exploiting stolen credentials.

If API security **rests primarily on attackers not knowing the endpoint**, leaked docs, traffic inspection, client-code analysis, or stolen credentials collapse the defense. Conversely, if the API enforces authentication, per-report authorization, minimal service rights, and refuses unauthorized downloads, knowing the endpoint name **grants zero access**.

Here the two ideas reinforce each other:

- **Open design:** security must not depend on keeping the general design or algorithms secret. A system should allow explaining, inspecting, and scrutinizing its protection mechanisms while keeping **true secrets** such as cryptographic keys strictly guarded.
- **Threat intelligence:** collected, evaluated, and contextualized information about threat actors, targets, techniques, campaigns, vulnerabilities, or indicators. It guides selecting **which assumptions and scenarios to test** when designing or updating an architecture.

**Key point:** Open design does not mean publishing all internal configs; threat intelligence is not an IP blocklist applied blindly. Sound designs **withstand adversaries understanding how they work**, while threat intelligence tests designs against real-world attack methods.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain open design and distinguish it from mandating public source code, configurations, or secret keys.
2. Classify threat information by attack technique, indicator, confidence, freshness, and system relevance.
3. Convert threat intelligence into scenarios testing trust boundaries and security invariants.
4. Assess how threat data affects access controls, secure defaults, defense in depth, dependencies, and failure recovery.
5. Document architectural decisions and test evidence without making intelligence feeds or hidden details a single point of failure.

## 2. Open Design: What May Be Known vs. What Must Stay Secret?

Open design is a classic protection principle: **never place a mechanism's security in the secrecy of the design itself**. This parallels modern cryptography: algorithms can be published and analyzed; protection rests on key secrecy and mechanism correctness, not hiding how the algorithm runs.

Comparing two ways to protect an API:

| Approach | Underlying Assumption | Assessment |
|---|---|---|
| Place API at `/internal-7f93/export` with no authorization | Attackers don't know the path | **Not a reliable security boundary**; URLs leak via logs, clients, browsers, docs, or discovery. |
| Use evaluated protocols/auth and check per-resource rights | Adversaries may know the endpoint yet lack permit proof | Stronger: knowing the path confers no access. |
| Invent custom encryption and hide the code | Nobody knows the cipher so it can't break | Hard to verify and may harbor unreviewed flaws. |
| Use vetted crypto algorithms/libraries with lifecycle key management | Keys protected, protocol implemented properly | Enables independent verification and patching over time. |
| Hide admin port while using broad shared accounts | Hard-to-find port suffices | Cuts opportunistic scans, **insufficient once discovered**. |
| Protect admin paths via identity, appropriate MFA, scoped rights, network controls, audits | Only authorized subjects can act | Substantial protection even when admin addresses are known. |

Open design **does not require** publishing detailed production network maps, trade secrets, account numbers, signing keys, passwords, tokens, sensitive internal configs, customer data, or unpatched vulnerability lists to everyone. Sharing decisions must align with purpose, audience, risk, and responsible disclosure policies.

### 2.1. Separating Publicly Reviewable Mechanisms from Legitimate Secrets

- **Mechanisms open to explanation and scrutiny:** authorization models, signing/verification protocols, protected data classes, enforcement points, security invariants, error-handling rules.
- **Secrets requiring management:** private keys, credentials, seeds, auth secrets, unpredictable random values, sensitive business data.
- **Details needing controlled sharing:** deployment topology, internal IPs, exact firewall rules, active threat detections, forensic data, unpatched vulnerabilities.

Security should hold **when an adversary knows the mechanism** yet lacks true secrets and valid permissions. Still, keeping a secret key safe **does not replace** per-user and per-resource authorization: a system key must never unlock arbitrary data through a logic flaw.

### 2.2. Avoid Equating "Open Design" with "Open Source"

A closed-source product can follow open design through evaluated protocols, explicit policies, reviewable threat models, and independent testing. An open-source product is **not automatically secure**; code can hold bugs, deployment configs can fail, and nobody may have audited it. Value lies in **verifiability and fixability**, not open/closed labels.

## 3. What Threat Intelligence Is—and What It Is Not

**Threat intelligence** is threat data analyzed to support a **decision**. Raw data lacking provenance, timestamps, and context may only be an early signal or observation, insufficient to justify architectural changes.

| Intelligence Type | Examples | Value for Secure Design | Limitations |
|---|---|---|---|
| **Strategic** | Industry attack trends, frequently targeted assets | Prioritize assets, protective capabilities, long-term investment | High-level; does not prescribe specific technical controls |
| **Tactical / TTPs** | Credential theft, API exploitation, token abuse, lateral movement | Build attack scenarios and test trust-boundary assumptions | Techniques vary widely across conditions |
| **Operational / campaigns** | Actors targeting specific products or integration patterns | Tune defense priorities and response over time | Confidence, validity window, and relevance shift |
| **Technical indicators (IoCs)** | IPs, domains, file hashes, request signatures | Aid detection, triage, short-term blocking where suitable | Change rapidly, spoofable/misattributed; bad blocks hurt users |
| **Vulnerability advisories** | Confirmed flaws affecting specific versions/components | Inventory dependencies, choose patches or isolation | Knowing a CVE exists **does not prove** your setup is exploitable |
| **Post-incident technical reviews** | Past authorization-bypass path | Find root causes and control patterns to update | Old incident environments may differ from current designs |

An IoC like an IP address is not the essence of a threat. Actors rotate IPs quickly; what matters architecturally is **how they cross trust boundaries**, exploit broad rights, leaked tokens, admin endpoints, or context-free access checks.

### 3.1. Separating Observations from Inferences

When reviewing a threat report, separate:

1. **Observation:** What was recorded or reproduced? What evidence exists?
2. **Assessment:** Which technique/actor/campaign does the source link it to? How reliable is it?
3. **Context:** Which components, versions, configs, assets, and connectivity make it relevant to us?
4. **Action:** Do we need inventorying, patching, tighter controls, monitoring, or only watching?
5. **Unknowns:** What is missing, outdated, conflicting, or unverified in the report?

Threat intelligence can be wrong or stale. Designs should not auto-expand privileges, shut down critical services, or block customers on unvetted inputs.

## 4. Using Threat Data to Stress-Test Architectural Assumptions

The highest-value intersection of open design and threat intelligence is **turning attack-technique descriptions into testable design questions**.

| Threat Observation | Fragile Assumption | Architecture Review Question |
|---|---|---|
| Actors harvest API endpoints from client code and docs | "Hidden API paths keep it safe" | If endpoints, parameters, and protocols are known, does authorization still block unauthorized reads? |
| Workload credentials leaked from build/logs | "Secrets only exist in internal environments" | Do tokens have minimal scope, audience, lifetime, revocation, and storage? |
| Attacker uses a valid account to enumerate other object IDs | "Logged in means authorized" | Are action–object–tenant checks enforced at real read/write points? |
| SSRF or compromised internal service calls other endpoints | "Internal network traffic is trusted" | How are service-to-service auth, egress, and internal endpoint authz enforced? |
| Auth dependency fails and app falls back to permit | "Uptime outweighs permission checks" | Can `UNKNOWN/ERROR` become `ALLOW`? Is there a safe recovery path? |
| Library flaw gives code execution in worker | "Workers run background tasks so risk is low" | Which OS/DB/KMS rights and network paths can a compromised worker reach? |
| File-download API abused via long-lived URLs | "If you don't know the URL you can't download" | Do download paths enforce permissions, lifetimes, and policy-compliant revocation? |

These questions remain valuable without naming specific threat groups. Conversely, listing threat-actor names without linking **assets and exploit prerequisites** cannot drive sound architecture decisions.

## 5. Workflow: Turning Threat Intelligence into Design Requirements

A practical pipeline is **ingest → vet → map → decide → verify → monitor**, linking external signals to required security invariants.

```mermaid
flowchart TD
    I["Threat intelligence: technique, conditions, source, time"] --> Q{"Relevant and well-founded?"}
    Q -->|"Insufficient"| WATCH["Monitor / verify source"]
    Q -->|"Yes"| A["Map to assets, dependencies, and trust boundaries"]
    A --> H["State failing assumptions and attack scenarios"]
    H --> C["Select controls and security invariants"]
    C --> T["Test valid paths, invalid paths, and failure cases"]
    T --> R{"Evidence satisfies criteria?"}
    R -->|"No"| REWORK["Revise design or record unmitigated risk"]
    REWORK --> C
    R -->|"Yes"| ADR["Record decision, owner, monitoring, and re-review trigger"]
```

### 5.1. Sample Mapping Table

| Field | Illustrative Content |
|---|---|
| **Source / observation** | Analysis describing valid-credential abuse across API object scopes |
| **Confidence & freshness** | Verifiable technical reproduction; cross-check publication date, version, and environment |
| **Related asset** | Per-tenant financial reports |
| **Boundaries** | Client → API; API → result store; user download link → storage |
| **Challenged assumption** | "Valid token holders may download any report whose ID they know" |
| **Invariant** | Tenant A users cannot read tenant B reports; download authority must hold at download time |
| **Controls** | Object-level authorization, private storage, least privilege, short-lived URLs where appropriate |
| **Tests** | Valid tenant A token probing report B; expired token; leaked link; direct storage access |
| **Decision** | Enforce controls on both API workflow and download path rather than URL secrecy |

"Mapping" is vital: a widely publicized technique may not apply if your system lacks the prerequisite component or exposure. Never bolt costly controls onto an architecture solely because a report went viral.

### 5.2. Three Questions Before Changing a Design

- **Do prerequisites exist?** Do we run the versions, protocols, endpoints, permission models, or data targeted by this technique?
- **What is the impact?** If successful, what could attackers read, alter, disrupt, or escalate across our assets?
- **How do we prove risk reduction?** Identify test cases, inspectable configs, fail-secure conditions, and accountable owners—not merely adding a security product's name.

## 6. End-to-End Scenario: Report Export API and Threat Intelligence

A SaaS platform lets customers download organization revenue reports. Initial design:

```text
Browser -> Gateway -> Report API -> Report Worker -> Object storage

Gateway: requires only a valid token.
Report API: accepts report_id and tenant_id directly from client.
Worker: uses credentials able to read multi-tenant data.
Storage: outputs sit at long, hard-to-guess URLs with no downloader check.
PDP failure handling: on timeout, reuses stale ALLOW indefinitely.
```

The product team assumes hard-to-guess URLs and unadvertised APIs lower risk. A credible threat intelligence brief highlights three **behavioral patterns** seen in similar systems: valid users guessing other resource IDs; leaked worker credentials; and download URLs harvested from logs and replayed.

### 6.1. Open Design Analysis

Assume attackers **know all endpoint names and request schemas**, possess one valid customer account, and can observe leaked paths. They **do not** automatically hold signing keys, admin privileges, or another tenant's credentials.

Invariants to preserve:

- User tokens must be verified for origin, validity, and scope.
- Being logged in never grants access to another tenant's reports.
- Workers read only data needed for the task, without full-DB admin rights.
- Result stores never become public solely because object keys or internal URLs are known.
- Without valid permission proof, sensitive data is neither generated nor released.

This converts "don't rely on mechanism secrecy" into **testable security invariants**.

### 6.2. Proposed Design

```mermaid
flowchart LR
    USER["User"] --> G["Gateway: auth, rate limiting"]
    G --> API["Report API: user + tenant + report authz"]
    API -->|"Job ID, verified scope"| Q["Permission-scoped queue"]
    Q --> W["Worker: dedicated workload identity"]
    W --> DB[("DB: required query privileges only")]
    W --> STORE["Private store, not publicly exposed"]
    USER -->|"Download request"| DL["Download API: re-check permissions"]
    DL --> STORE
    API -. "Redacted events" .-> AUD["Audit / detection"]
    DL -. "Download activity" .-> AUD
```

Here:

1. **Gateway** validates client identity evidence, strips spoofed context, and throttles abuse.
2. **Report API** verifies the resource belongs to the user's permitted scope; never treats client-sent `tenant_id` as proof of permission.
3. **Queue** carries job references and verified scope rather than broad user tokens; job integrity is protected.
4. **Worker** verifies the job and runtime permission conditions using its own identity and minimal DB rights.
5. **Storage** stays private by default; creating a file does not open public access.
6. **Download API** checks download permissions before streaming data or issuing a tightly scoped, time-bound link.
7. **Audit** records trails for anomaly detection and forensics without storing tokens or unnecessary report contents.

This model mandates no specific vendor. It illustrates boundaries and invariants that endure even when new attack variations are published.

### 6.3. Mapping Threat Signals to Verification

| Signal / Attack Path | Expected Control | Test Case |
|---|---|---|
| Valid user probes another tenant's report ID | API authorizes by resource, tenant, and subject | Token A attempting read/job/download on report B fails across all paths |
| Worker credential leaked | Task-scoped DB/storage rights, separated from admin | Worker credential cannot alter IAM, read out-of-scope tables, or make buckets public |
| Download link leaked | Private storage, download authz or scoped/expiring signed URLs | Expired, out-of-scope, or revoked links cannot fetch results |
| PDP timeout or stale authz cache | Fail secure; cache freshness bounded by policy | Without fresh `ALLOW`, no unauthorized report is generated or downloaded |
| Spoofed or replayed queue jobs | Verify job source, state conditions, idempotency | Wrong-user/tenant or replayed jobs produce no unauthorized reports |

These tests **depend on neither IPs nor actor names**. When a campaign rotates IoCs, resource and boundary controls remain intact; IoCs serve monitoring and incident response rather than replacing authorization.

## 7. From Vulnerability Advisories to Resilient Architecture

Threat intelligence often covers vulnerabilities in dependencies. Separate **theoretical exposure** from **practical exploitability**:

1. **Component inventory:** does the system actually use the affected library, service, feature, or version?
2. **Reachability check:** can untrusted callers reach that component? Which authentication or permissions are required?
3. **Privilege scope:** if exploited, which files, secrets, databases, networks, or assets can the process reach?
4. **Compensating layers:** do network segmentation, input validation, sandboxing, privilege limits, and egress controls reduce impact?
5. **Action plan:** patch and test when fixes exist; if delayed, apply vetted mitigations, narrow exposure, or temporarily disable risky features safely.
6. **Post-change verification:** verify the identified path is closed and business functionality works properly.

A vulnerability advisory does not automatically mandate blocking all traffic; conversely, "no exploit seen in logs" **never proves the system is unaffected**. Base decisions on technical prerequisites and potential impact.

### 7.1. Independence of Protection Layers

If a token-verification library has a bug, calling **the exact same library with the exact same flawed config across three services** does not create three independent defenses. Examine common-cause failures and layer genuinely distinct controls: object-level authorization, credential scoping, DB/storage rights, network policies, task bounds, and auditing.

Open design lets teams inspect **weaknesses in shared mechanisms** openly rather than hiding them. Threat intelligence points out error patterns worth testing, yet safety is proven only through system-specific testing and assessment.

## 8. Open Design Is Not "Security Through Obscurity"

Hiding details can still help **cut noise and slow broad opportunistic scanning**, yet must never serve as the sole pillar of a security invariant.

| Measure | Possible Value | Must Never Replace |
|---|---|---|
| Hard-to-guess endpoint paths | Cuts accidental hits or shallow scanning in some cases | Authentication, authorization, and rate limiting |
| Keeping internal network maps private | Limits sensitive operational exposure | Network segmentation and service privileges |
| Hiding DB table/object names from clients | Limits API metadata leaks | Parameterized queries, DB roles, and authorization |
| Renaming internal headers/fields | Can avoid protocol collisions | Header origin verification and anti-spoofing |
| URLs with strong random values | Can act as a **bearer capability** when engineered with entropy, scope, and expiry | Lifetime management, revocation, leak prevention, data scoping; never treat as "forever secret" URLs |
| Keeping app source private | Can slow proprietary logic inspection in some contexts | Security review, testing, least privilege, vulnerability management |

**Critical distinction:** a strong random token or signed URL can be **intentionally engineered as proof of authority (capability)** when paired with scope, expiration, and leak/guessing protections. That differs from an obscure URL lacking an authorization model. Do not conclude all secrets are pointless; avoid **substituting mechanism secrecy for access policy**.

## 9. Quality Control on Threat Intelligence

Evaluate intelligence inputs before letting them reshape architecture:

| Attribute | Questions to Answer |
|---|---|
| **Provenance** | Who produced it, based on what observations, and can independent sources corroborate it? |
| **Confidence** | Is it a confirmed observation, reasoned inference, or unverified hypothesis? |
| **Freshness** | When did the activity occur? Have IoCs, domains, IPs, or patch states changed? |
| **Relevance** | Do matching components, versions, assets, exposures, and exploit conditions exist? |
| **Completeness** | Which prerequisites, environments, privileges, or evidence are missing? |
| **Actionability** | Can it translate cleanly into concrete controls, tests, or detections? |
| **Sharing constraints** | Are there recipient limits, disclosure rules, or sensitive details to protect? |

Reputable sources can still draw conclusions misaligned with your specific architecture. Conversely, reliable internal telemetry can be uniquely valuable for spotting organization-specific paths. Record **assessment timestamps and owners**, since conclusions evolve as new facts emerge.

### 9.1. Qualitative Confidence Levels

- **Verified:** backed by evidence or reproducible analysis; ready to drive control requirements and tests.
- **Plausible but unconfirmed independently:** feed into threat-modeling hypotheses and targeted monitoring.
- **Insufficiently substantiated or conflicting:** do not use to grant privileges, disable protections, or apply broad blocks; gather more evidence.

Never convert "high confidence" arbitrarily into a percentage probability when the source supplies no quantitative basis. Prioritization also weighs exposure and consequence, not confidence alone.

## 10. Sharing Information Without Creating New Leaks

Open design encourages **mechanism scrutiny**, yet threat intelligence often holds highly sensitive details: active investigations, targeted systems, victim identities, unpublicized IPs, access artifacts, or unpatched flaws.

When writing reports or sharing across teams:

1. **Separate principles from sensitive evidence:** explain bypass mechanics, root causes, and fix requirements without transmitting keys, tokens, customer data, or full production topologies.
2. **Classify and honor handling rules:** follow provider markings such as Traffic Light Protocol (TLP) where applicable, contracts, and internal policies.
3. **Minimize data:** send only fields needed for analysis, testing, or response.
4. **Control recipients and retention:** use approved channels, least privilege, expiration, and audit trails.
5. **Do not auto-publish indicators or exploit details** simply because they arrived in an ingested feed.
6. **Follow coordinated disclosure:** work with asset owners, evaluate impact, and align timing and detail levels appropriately.

Open design does not mean "post everything on the Internet for inspection." Sensible alternatives include **controlled independent review**, need-to-know threat models, security testing, and publishing technical findings after risk mitigation.

## 11. Intelligence Does Not Replace Security Invariants

A system may incorporate threat intelligence for **dynamic detection or risk scoring** while keeping mandatory baseline controls explicit.

Example API separation:

```text
Core authorization:
  authenticated_identity
  AND permitted_action_on_resource
  AND valid_context

Adaptive risk signals:
  source_reputation
  unusual_request_pattern
  recently_seen_attack_technique

Decision:
  - If core authorization fails or is unknown: do not release resource.
  - If core authorization succeeds but risk is elevated:
      apply an approved step-up check, limitation or investigation policy.
  - If intelligence feed is absent or stale:
      do not interpret that as positive authorization.
```

Intelligence signals can inform detections, anti-abuse limits, step-up authentication, or session bounds per policy. **An IP "not appearing on a blocklist" is never permission to view a document.** Flagged IPs can also belong to shared infrastructure or false positives; high-impact blocking decisions require corroborating evidence and appeals/recovery paths.

### 11.1. When External Intelligence Feeds Fail

| Incident | Insecure Reaction | Design Direction |
|---|---|---|
| IoC feed timeout | Disable authN/authZ checks to preserve latency | Maintain core controls; apply dedicated policy for unavailable risk signals |
| Feed returns missing/malformed JSON | Interpret `null` as "completely safe" | Record `UNKNOWN/ERROR`; never treat as positive trust proof |
| Stale IoC misapplied | Permanently block every user behind a shared IP | Enforce TTLs, context checks, false-positive tracking, and recovery paths |
| Poisoned or spoofed feed | Auto-apply sweeping block or allow policies | Authenticate feeds, bound automated blast radius, gate high-impact changes |
| No intel exists for a novel technique | Conclude "no threat exists" | Uphold baseline invariants and controls; keep threat modeling |

*Fail secure* aligns with each flow's objective: if policy mandates verifying an adaptive risk signal for a high-risk action, feed unavailability may require pausing or switching to an approved secondary check—never auto-allowing merely because an external feed broke.

## 12. Combining Open Design with Defense in Depth

Open design surfaces hidden assumptions; threat intelligence shows how adversaries test those assumptions in practice. **Defense in depth** ensures a single failure does not expose every asset.

| Protection Layer | Publishable / Reviewable Aspect | Threat Scenario | Effect That Must Be Proven |
|---|---|---|---|
| Authentication | Protocol, verification conditions, error states | Forged tokens, wrong audience, leaked credentials | Rejects invalid identities; enforces expiry and revocation |
| Object-level authorization | Subject–action–resource model | Valid user probes another tenant's ID | Returns no out-of-scope data |
| Service privileges | Permission matrix, scoping principles | Compromised worker | Cannot read/write unrelated assets or administer IAM/DB |
| Data isolation | Store policies and boundaries | Exposed object key or link | Direct access blocked without valid permissions/proof |
| Dependency governance | Inputs/outputs, permissions, lifecycle | Library or partner API flaw | Input checks, bounded rights, patching/mitigation plans |
| Audit and response | Event schemas, detection/revocation playbooks | Attacker uses stolen valid credentials | Detects anomalies, isolates, and reconciles impact |

**Do not count layers by vendor count.** Two filters enforcing the same broken rule fail together; an unadvertised endpoint is not an authorization layer. Ask: "If an adversary understands and bypasses Layer A, what does Layer B still prevent or contain?"

## 13. Prioritizing When Facing Multiple Threat Signals

Design teams often juggle competing work: patching libraries, tightening worker rights, retiring legacy endpoints, adding telemetry, redesigning tokens, or testing authorization. Never prioritize purely by how many news articles cover a technique.

Qualitative triage criteria:

| Criterion | Question |
|---|---|
| **Relevance** | Do the prerequisites and exposure path actually exist in our system? |
| **Consequence** | How severely are confidentiality, control, integrity, or availability affected? |
| **Exposure** | Is the path public, internal, or restricted to a single authorized job? |
| **Evidence** | Is the source credible, timely, and corroborated? |
| **Mitigation durability** | Does the fix address root cause or merely block one transient IoC? |
| **Cost / trade-offs** | What are the impacts on latency, downtime, ops, privacy, change risk, and rollback? |
| **Residual risk** | Afterward, do alternate paths or common-cause failures remain across layers? |

**Example:** closing an unused privileged debug endpoint permanently eliminates an attack path. Blocking thousands of IPs removes only part of observed traffic and risks blocking legitimate users. If a critical debug endpoint sits open, retiring it may be the sounder architectural priority, depending on context and verified urgency.

### 13.1. Do Not Confuse Urgency with Certainty

Sometimes evidence is incomplete yet potential consequences are severe. Teams can apply **reversible, low-impact** exposure reductions while investigating further—no need to wait for a perfect report before making a sensible protective adjustment. Conversely, revoking access or disabling critical services requires impact planning, ownership, observability, and recovery steps.

## 14. Example ADR: From Endpoint Secrecy to Verifiable Architecture

**Context:** Report API relies on hard-to-guess URLs and broad bearer tokens. Threat analysis indicates that valid-account object-enumeration techniques apply to this API pattern. An architectural decision is needed before onboarding new customers.

| ADR Section | Content |
|---|---|
| **Assets** | Per-tenant private revenue reports and worker credentials |
| **Problem** | Knowing a URL or holding one tenant's valid token could be mistaken as sufficient to fetch other data |
| **Open design assumption** | Adversaries know endpoints, request schemas, and general workflows, yet lack valid organizational secrets |
| **Threat intel source** | Object-access abuse and credential misuse techniques; record provenance, date, and applicable conditions |
| **Option A** | Keep hard-to-guess paths and broad tokens; add IP blocklisting |
| **Option B** | Enforce object-level authorization, narrow credentials, private storage, bind download links, test across boundaries |
| **Decision** | Choose B to address root cause instead of relying on path secrecy or short-lived IoC lists |
| **Trade-offs** | Increases testing effort, token/job governance, and download-path controls; minor latency increase on some ops |
| **Invariants** | Zero cross-tenant reads; no data released without valid decision; workers cannot escalate privileges |
| **Acceptance evidence** | User A probing report B; bad/revoked tokens; leaked URLs; replayed jobs; restricted worker rights; PDP outage |
| **Monitoring** | Out-of-scope access errors, token/credential health, download paths, error test outcomes, latency, anomaly alerts |
| **Residual risk** | Policy logic bugs, storage misconfigurations, or common-cause failures; mitigate with monitoring and periodic reviews |

ADRs must record **which assumptions changed due to threat intelligence** and **what evidence shows the new design protects assets**. Saying "we integrated threat intelligence" proves nothing on its own.

## 15. Practice Exercise

**Scenario:** A medical records app uses `/v1/records/{id}`, an export worker, private file storage, and a vendor threat intelligence feed. The team is considering:

- Keeping endpoints unpublished to reduce attack risk.
- Using one service credential able to read all records to simplify integration.
- Skipping per-record permission checks to lower latency whenever the IoC feed says an IP is "clean."
- Allowing access during IoC feed timeouts to avoid disrupting users.
- Logging full request bodies on anomalies for investigation.

A recent advisory describes actors using logged-in accounts to read out-of-scope objects, abusing service credentials, and replaying leaked share URLs. Answer:

1. Where do those proposals violate open design, least privilege, fail secure, or attack surface reduction?
2. Redesign the flow from user to API, worker, storage, and logs. Which boundaries must verify per-record rights?
3. Classify elements in the advisory: which are architecturally durable techniques versus fast-changing IoCs?
4. If endpoint names, request schemas, and API docs become public, which invariants must still hold?
5. When the threat feed is missing, malformed, or timing out, how should core access controls behave? What extra measures fit elevated-risk states?
6. Propose at least six tests and describe acceptable pre-deployment evidence.

**Suggested solution direction:**

- Hiding endpoints never replaces permission checks; a read-all service token enlarges compromise impact. Access decisions must never rely on `IP clean`.
- Authenticate users and enforce **per-record authorization**, checking subject, action, permission relationship, and record state; scope worker rights and private-storage downloads.
- Threat intelligence on **techniques** informs durable test scenarios; IPs/domains/hashes mainly support detection and expire faster.
- On feed failure, never auto-grant out-of-policy record reads. For actions mandating risk checks, apply approved fallback policies or hold/deny cleanly.
- Never log record contents, tokens, cookies, or sensitive bodies on errors; use structured logs with minimal necessary fields and strict access.
- Evidence includes: user A cannot read record B; wrong-audience tokens fail; worker credentials cannot administer DB; expired download links fail; PDP timeouts leak no records; spoofed/malformed feeds never auto-allow; logs omit sensitive data; internal APIs cannot bypass authorization.

## 16. Pre-Approval Design Checklist

- [ ] Do security controls uphold invariants when adversaries know endpoint names, protocol flows, and general implementation rules?
- [ ] Are legitimate secrets (keys, tokens) separated from hidden algorithms, request structures, or path names?
- [ ] Are mechanisms, protocols, and algorithms independently scrutinizable, avoiding hard-to-audit custom secrecy?
- [ ] Are assets, actions, principals, trust boundaries, and actual access paths identified?
- [ ] Is threat intelligence recorded with provenance, confidence, timestamps, applicability, and limits?
- [ ] Are threat techniques, vulnerabilities, campaigns, indicators, and unverified inferences kept distinct?
- [ ] Are threat intel inputs mapped to failing assumptions, controls, and concrete test cases?
- [ ] Are IoC lists or "clean" IPs never substituted for authentication and per-resource authorization?
- [ ] Are user rights, workload rights, DB/storage privileges, and data release/download conditions checked?
- [ ] Are credentials, tokens, scopes, lifetimes, revocation, and forwarding risks bounded to the task?
- [ ] Does the system fail securely if the PDP, feed, dependency, cache, or intel data fails or goes missing?
- [ ] Do independent defense layers remain if one check or credential is compromised?
- [ ] Have bypass paths via internal, debug, admin endpoints, download links, queues, and third parties been inspected?
- [ ] Are reports/IoCs shared per policy without exposing secrets, customer data, or restricted investigation details?
- [ ] Are mitigations prioritized by relevance, impact, evidence, and trade-offs rather than news hype?
- [ ] Does an ADR capture owners, assumptions, decisions, residual risks, and test evidence prior to launch?

**Key points to remember:** *Open design* requires protection mechanisms **not to depend on design secrecy**; *threat intelligence* reveals how security assumptions get tested in the real world. Assume adversaries understand how the system runs, guard genuine secrets, vet intelligence in context, turn attack techniques into invariants and tests, and uphold least privilege, secure defaults, defense in depth, and fail secure at every critical boundary. What needs proving is not that the system is "hard to find," but that **once found and probed, unauthorized actions still cannot succeed**.
