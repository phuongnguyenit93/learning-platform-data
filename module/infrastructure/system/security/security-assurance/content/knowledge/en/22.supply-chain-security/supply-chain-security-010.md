# Software supplier assessment

## Learning objectives

After this lesson, you will be able to:

- Explain what **software supplier assessment** is and how it differs from merely scanning dependencies or verifying whether a vendor holds security certifications.
- Classify suppliers by **product, access privileges, data processed, role in build/release, direct/indirect dependency, and impact if compromised**.
- Design a risk-based assessment lifecycle from **selection → due diligence → contracting → integration → continuous monitoring → replacement/exit**.
- Properly scope evidence such as **SBOM, VEX, software provenance, artifact signatures, attestations, test reports, audits, secure development policies, vulnerability handling history, and incident drills**.
- Distinguish **presence, validity, provenance, scope relevance, and freshness of evidence**; identify when `INSUFFICIENT_EVIDENCE` is required rather than marking PASS.
- Assess **security controls, data protection/privacy, subcontractors, privileged accounts, supply-chain build integrity, vulnerability response, incident notification, availability, recovery, and exit plans**.
- Design a supplier integration case for a **Java/Spring Boot** system handling learner data, APIs/webhooks, secrets, egress, authorization, and verifiable test requirements.
- Build **Claim – Argument – Evidence**, supplier risk registers, review records, and **continuous assurance** metrics to track risk throughout the usage lifecycle.

## 1. Who are software suppliers and why must they be assessed?

A **software supplier** is an individual/organization providing products, libraries, services, updates, development infrastructure, or technical capabilities a system relies upon. A supplier may never read production data directly yet still heavily impact security by **introducing code into builds, holding publishing authority, signing artifacts, or operating trusted services**.

In a learning platform, examples include:

- **Library/SDK suppliers:** PDF renderers, JWT libraries, database drivers, HTTP clients.
- **SaaS/API suppliers:** email, certificate verification, analytics, observability, identity providers.
- **Infrastructure/cloud providers:** managed databases, object storage, container registries, KMS, CI/CD platforms.
- **Outsourced development or operations:** agencies building modules, contractors editing code, support vendors with environment access.
- **Build/release tool providers:** artifact repositories, package registries, build plugins, signing services, scanners, deployment automation.

Key characteristic: **supply lines do not end at direct contractual vendors**. A certificate-issuing service might use cloud hosting, KMS, observability, a PDF SDK, and third-party support. These are **second-order/fourth-party dependencies** requiring risk-appropriate identification.

### 1.1. Goals of assessment

Supplier assessment establishes, with appropriate evidence:

1. **What are we depending on?** Components, data, services, accounts, network paths, updates, and contracts.
2. **Where does risk originate?** Malware in dependencies, hijacked updates, data access, vendor incidents, availability loss, or unreplaceable lock-in.
3. **Which controls does the supplier operate?** Secure SDLC, vulnerability handling, IAM, signing, build isolation, audits, data handling, backup/DR, and notifications.
4. **Which exact products/services do controls cover?** Parent-company evidence does not automatically cover a specific SDK, cloud region, or subprocessor.
5. **What responsibilities remain with the customer?** Configuration, least privilege, secrets, API authorization, integration testing, monitoring, incident handling, and vendor exit.
6. **What decision is justified?** Approve integration, conditional approval, require remediation, reject, replace, or demand more evidence.

In the **SECURITY_SECURITY_ASSURANCE** module, supplier assessment is not a "tick-the-box" questionnaire. Every conclusion requires **asset/risk context, assessment scope, criteria, evidence, confidence, findings, risk owner, and review triggers**.

### 1.2. Product risk vs. supplier risk

| Perspective | Question | Example |
| --- | --- | --- |
| **Product/component risk** | Does this version/component have flaws, bad configs, or risky behaviors? | PDF SDK has a file-parsing flaw or pulls malicious dependencies. |
| **Supplier security capability** | Does the supplier run trustworthy design, build, test, response, and release processes? | Has release policies, vulnerability disclosure, and update controls. |
| **Service/operational risk** | How does the live service protect data/availability and handle incidents? | SaaS enforces API audits, incident playbooks, and restore practices. |
| **Contract/governance risk** | How are rights, duties, data, notifications, exit, and audits bound? | Missing subprocessor notification or data deletion clauses. |
| **Customer implementation risk** | Does our integration introduce new risks? | Sending raw grades to analytics despite strong vendor security reviews. |

Never conclude a supplier is "safe" merely because no CVEs appear on one package. Conversely, a CVE affecting a specific version does not prove the entire vendor org lacks controls; evaluate **actual impact and remediation execution**.

## 2. Supplier assessment lifecycle

Assessment spans the entire lifecycle; signing a contract does not eliminate risk.

```mermaid
flowchart LR
    N["Business need + supplier candidate"]
    C["Classify data, access, build and criticality"]
    D["Due diligence + technical evidence"]
    R{"Risk and evidence decision"}
    F["Finding / mitigation / choose alternative"]
    A["Approved scope + contract conditions"]
    I["Secure onboarding / integration tests"]
    M["Monitor vulnerabilities, incidents, changes"]
    X["Renew, replace, migrate or exit"]
    N --> C --> D --> R
    R -->|"Unacceptable or unclear"| F --> D
    R -->|"Approved / bounded conditions"| A --> I --> M
    M -->|"Material change"| D
    M -->|"Termination or replacement"| X
```

### 2.1. Decision points

| Stage | Activities | Outputs |
| --- | --- | --- |
| **Need initiation** | Identify business owner, purpose, alternatives, assets, and data. | Supplier request, preliminary scope. |
| **Risk classification** | Evaluate access, data sensitivity, build/deploy privileges, availability, fourth parties. | Inherent risk tier, review depth. |
| **Pre-contract/integration due diligence** | Query controls, inspect evidence, check product/version, assess gaps. | Findings, supplier assessment, risk treatment. |
| **Terms and decisions** | Lock obligations, audit rights, notifications, data/subprocessor rules, exit, security addendum. | Contract and approved decision/conditions. |
| **Onboarding/technical integration** | Configure least privilege, endpoints, identities, encryption, logs; run positive/negative tests. | Effective controls, integration evidence, deploy gate. |
| **Operational monitoring** | Track CVEs/advisories, updates, attestations, findings, incidents, subprocessor/access changes. | Continuous reviews, risk register. |
| **Renewal/major change** | Reassess upon product, data flow, scope, contract, provider, or risk shifts. | Revised approval, new conditions, or replacement. |
| **Offboarding/exit** | Revoke tokens, vendor access; export/delete data; migrate services; archive evidence. | Exit verification, residual risk closure. |

**Control point:** due diligence outcome `APPROVED_FOR_EVALUATION` differs from `APPROVED_FOR_PRODUCTION`. A vendor may run in a sandbox without permission to ingest real learner data.

## 3. Classifying suppliers by risk

### 3.1. Assessing inherent risk before factoring controls

**Inherent risk** reflects risk arising from usage characteristics before accounting for mitigating controls. Factors:

- **Data:** public data vs. PII, gradebooks, identity records, tokens, secrets, signing keys?
- **Access:** access to production, control planes, source repos, CI/CD, KMS, databases, or support accounts?
- **Software execution:** code running in-process with high privileges, build plugins, or arbitrary release scripts?
- **Exposure:** public APIs, Internet-facing webhooks, third-party egress, remote support?
- **Impact:** how many learners/tenants, certificate integrity, and learning continuity affected?
- **Dependency criticality:** would losing the vendor halt login, identity verification, certificate signing, or data recovery?
- **Subprocessors:** entities processing/hosting/building data, regions, and supply-chain governance?
- **Change rate:** auto-updates, transitive SDK dependencies, vendor cloud or pipeline migrations?

### 3.2. Illustrative classification table

| Tier | Typical indicators | Suggested due diligence depth |
| --- | --- | --- |
| **Tier 1 – Critical** | Source/build signing/deploy privileges or large-scale sensitive data; IdP/KMS/critical production dependencies. | Deep technical + operational + privacy/legal review, independent challenge, continuity/exit, active evidence, continuous risk monitoring. |
| **Tier 2 – High** | SaaS processing PII, libraries inside critical APIs, support vendors with limited sensitive access. | Control questionnaire, product/SDK evidence, contract/security terms, secure integration tests, trigger-based reviews. |
| **Tier 3 – Moderate** | Dependencies lacking sensitive data access yet supporting moderately impactful features. | SCA, provenance/maintainer reviews, update policies, integration engineering, and owner. |
| **Tier 4 – Low** | Isolated documentation tools, no sensitive data/secrets, no code execution in build or production. | Inventory, basic reputation/integrity/usage controls, re-review on scope changes. |

Tiers and examples are **governance suggestions**, not mandatory standards. A "tiny" library running inside builds holding publish tokens can be critical despite having few lines of code. Conversely, large brand-name vendors are not automatically low tier.

### 3.3. Never confuse inherent risk with residual risk

- **Inherent risk:** what can happen given privileges/flows/impact.
- **Control effectiveness:** what evidence proves supplier and customer mitigated risk paths.
- **Residual risk:** risk remaining after controls proven in scope.
- **Risk decision:** authorized owner accepts or requires action per policy.

Never lower risk solely because a vendor submitted a "Yes" questionnaire lacking evidence or with evidence inapplicable to the purchased service.

## 4. Defining exact supply chain scope

### 4.1. Mapping dependency layers

For a Spring Boot API, the chain may span:

```text
Application source and direct dependencies
   ├─ Transitive Maven dependencies
   ├─ Spring/JDK/container base image
   ├─ Build plugins + CI runner + artifact repository
   ├─ Container registry + image/signature/provenance
   ├─ Cloud IAM/KMS/database/observability dependencies
   └─ SaaS APIs + SDKs + their subprocessors
```

"We didn't add any direct library" does not mean the supply chain stood still: a transitive dependency, base image tag, or CI plugin update can still introduce new code or capabilities into the build.

### 4.2. What should a supplier inventory contain?

| Attribute | How to record? |
| --- | --- |
| Supplier identity | Legal entity/vendor name, product/service ID, contacts, owner, contract/reference. |
| Product scope | Product name, package coordinates, version/digest, SaaS plan, region, or tenant. |
| Dependency path | Direct/transitive, runtime/build/test-only, consuming services, call paths, or processed data. |
| Access scope | Repo/CI/admin/service tokens, production roles, support sessions, data endpoints. |
| Data | Classification, fields, purpose, storage, transfers, retention, subprocessors. |
| Criticality | Business function and impact of downtime/tampering. |
| Evidence | SBOMs, attestations, audit reports, review dates, advisories, and scope. |
| Decisions | Inherent/residual risk, findings, conditional approvals, owners, expiries. |
| Review triggers | Updates, new subprocessors, regions, outages, CVEs, acquisitions, privilege changes. |

A common pitfall is **inventories listing only signed contracts**: omitting open-source packages, build plugins, or fourth parties without direct contracts. Reconcile procurement inventories against **SBOMs, repos/build artifacts, service catalogs, cloud logs, egress, and IAM** within authorized visibility.

### 4.3. Build supply chain vs. data supply chain

- **Build chain:** who can inject code/artifacts into pipelines, sign, publish, or push updates.
- **Runtime/service chain:** which APIs systems call and how that dependency affects availability/integrity.
- **Data processing chain:** which vendors and subprocessors receive personal/sensitive data.

Sound assessments evaluate all three by risk. **SBOMs mainly reveal software components**, not data flows, contracts, permissions, or threat models.

## 5. Supplier assessment criteria groups

### 5.1. Security governance and secure development

- Are there clear security owners, accountability, and finding intake/prioritization?
- Do Secure SDLC, security requirements, threat modeling, design reviews, and coding standards fit the product?
- Are code reviews, security testing, merge/release controls, and segregation of duties enforced where needed?
- Are vulnerability disclosure/handling policies, security contacts, response SLAs, and advisory notices in place?
- Are source repositories, artifact registries, build runners, signing keys, and release credentials protected?
- Is developer security training evidenced for high-risk roles, specifically covering the product team?

**A corporate-wide policy does not prove every release complies.** Reviews must seek implementation and operating evidence bound to the **exact product and timeframe**.

### 5.2. Access control and segregation

- How are IAM, RBAC/ABAC, privileged access, MFA/JIT, service identities, and break-glass governed?
- How is customer tenant data isolated across application, storage, and support paths?
- Is vendor support access ticket-approved, session-monitored, and revoked post-session?
- How are credentials, API tokens, signing keys, and secrets provisioned/rotated/revoked?
- Are controls verified to stop staff/vendors from reading data outside contract/purpose?

A vendor enforcing MFA for employees while letting support accounts share broad credentials poses a **distinct risk angle** needing assessment.

### 5.3. Data protection, privacy, and processing

- Which data is collected, for what purpose, where processed/stored, retention, and deletion/export rights?
- Are encryption at rest/in transit, KMS/key lifecycles, backup encryption, and log redaction enforced?
- Is there a subprocessor list, change notification, and onward transfer flow-down?
- How are data breaches, data subject requests, and post-contract exports/deletions handled?
- Are controller/processor roles and obligations defined per applicable law?
- Is data used for model training, analytics, or secondary purposes beyond contract? If so, require explicit decisions.

**Encryption does not fix unlawful purpose or overbroad recipient access.** When learner PII flows to vendors, involve **data owners/Privacy/Legal** for applicable obligations; this lesson is not legal advice.

### 5.4. Secure operations, incidents, and continuity

- Do monitoring/audit logs detect misuse, intrusions, and changes?
- Incident response: escalation, contacts, contractual notification timelines, evidence cooperation, root cause analysis?
- Backups/restores, RTO/RPO, region failover, DR drills, dependency/key restoration?
- Change/release management, vulnerability patching/mitigations, and rollbacks?
- SLAs/SLOs, dependency concentration, rate limits, and capacity planning?
- Plans for **exit, data portability, credential revocation, and deletion confirmation**?

Never accept "daily backups exist" as proof of recovery. Verify whether **restore drills actually executed**, restoring keys/dependencies and meeting approved targets.

### 5.5. Build/release integrity and updatability

- How are source code/commits governed and reviewed?
- Are build runners isolated with scoped CI tokens and clean lifecycles?
- Do artifacts carry build provenance, digests, signatures/attestations, and verification paths?
- Are reproducible/hermetic builds, pipeline hardening, or equivalent controls present **as risk requires**?
- Are versioned SBOMs, dependency governance, and vulnerability disclosure/patch policies maintained?
- Do updates support rollbacks, staged rollouts, breaking-change/security advisories, and incident containment?

**Do not demand a fixed SLSA level from every vendor** absent organizational applicability definitions. Instead of chasing "program badges," evaluate control assertions and supporting verification evidence.

## 6. Assessing evidence reliability

A supplier can send dozens of PDFs, certificates, and marketing brochures. Document volume **is not** assurance quality.

### 6.1. Six attributes of evidence

| Attribute | Verification question | Weak evidence example |
| --- | --- | --- |
| **Authenticity/provenance** | Who created the artifact; are origin, signatures, or references verifiable? | Undated, unattributed screenshots. |
| **Scope relevance** | Covers exact legal entity, product, service, cloud region, version, subprocessors? | Audit report for a sibling system at the same company. |
| **Freshness** | Still valid for current releases, processes, and environments? | Outdated pentest predating major architecture shifts. |
| **Completeness** | Covers components, operations, controls, and evaluated population? | Top-level package list omitting transitive deps. |
| **Testability/independence** | Verifiable in practice? Who assessed it? Conflicts of interest? | Vendor self-answering "Yes" to all questions. |
| **Limitations/qualifications** | Exceptions, exclusions, open findings, or compensating controls disclosed? | Conclusion page only, stripping scope/exceptions. |

**Certifications and audit reports** are valuable evidence when scope, audit period, criteria, and findings align. They **do not prove** a specific SDK lacks vulnerabilities or that a flawed customer integration is safe.

### 6.2. Examining three layers of control effectiveness

- **Design effectiveness:** do vendor programs/policies address the threats/risks?
- **Implementation effectiveness:** how are controls realized across CI, SaaS products, IAM, and builds?
- **Operating effectiveness:** how did controls perform over the observation period—handling incidents, rotating/revoking credentials, and recovering?

A slide stating "we will adopt artifact signing" is **planned design**, not evidence that released artifacts are signed and consumer-verified.

### 6.3. Typical evidence sources

| Source | What it proves when properly checked | Does not prove on its own |
| --- | --- | --- |
| Supplier security questionnaire | Supplier asserts structure, contacts, duties, controls. | Controls operate effectively without proof. |
| Independent audit/assurance report | In-scope controls, period, criteria evaluated by reviewer. | Out-of-scope products, subprocessors, versions comply. |
| Penetration test summary | Attack paths tested on specific targets/dates. | Absence of untested vulnerabilities. |
| SBOM | Components/packages/versions listed within artifact/system scope. | Components are vulnerability-free or builds trusted. |
| VEX | Vendor/issuer asserts vulnerability impact status for product scope. | Assertion is infallible or fits every customer setup. |
| Signed provenance/attestation | Verifiable claim about source, builder, materials/build steps per policy. | Artifact safety or signer trust without validating identity/policy. |
| Vulnerability/incident response records | Supplier actually triaged, notified, mitigated/patched. | Every future issue will meet SLAs. |
| Restore/DR reports | Systems/services drilled and measured under a scenario. | Every outage/compromise scenario covered. |
| Contract/DPA/security addendum | Binding legal obligations within scope. | Technical controls are flawlessly executed. |

### 6.4. When to conclude insufficient evidence

If a vendor withholds suitable artifacts or denies detailed reviews citing trade secrets, do not blindly mark FAIL or PASS. Document:

- **Which claims remain unverified**, and which assets/risks they affect.
- Which evidence was restricted, and whether alternatives like independent reports/controlled reviews exist.
- What may proceed in sandbox vs. what **blocks production/onboarding** per policy.
- Owner and deadline for obtaining evidence or making another risk decision.

`INSUFFICIENT_EVIDENCE` prevents **turning silence or marketing into security assurance**.

## 7. SBOM, VEX, and software provenance in supplier assessments

### 7.1. Software Bill of Materials (SBOM)

An **SBOM** describes software composition within a defined scope, listing packages/components, versions, dependency relationships, identifiers, and metadata. Common formats like **CycloneDX** or **SPDX** apply depending on ecosystem.

When requesting an SBOM:

1. Identify the exact **artifact/product/version/build**.
2. Inspect **top-level and transitive dependencies**, plus static/dynamic, native, or container layers affecting scope.
3. Reconcile package coordinates and versions against customer resolvers, lockfiles/artifacts, or scanners where feasible.
4. Check freshness across vendor releases, base images, or plugin updates.
5. Use SBOMs to support vulnerability impact and asset inventories, **never equating component lists with security attestations**.

An SBOM "complete" for one package may still **exclude SaaS backends, build-time scripts, proprietary modules, or runtime-loaded plugins**. State SBOM type and limits.

### 7.2. Vulnerability Exploitability eXchange (VEX)

**VEX** communicates vulnerability impact status for a product/version—such as **affected/not affected/fixed/under investigation** depending on format. It helps prioritize when a package carries a CVE yet the vulnerable code path is unused in deployment.

Inspect VEX:

- Do product/version/component/CVE match the real artifact?
- Are issuer and provenance trustworthy?
- What is the "not affected" rationale? Is it configuration/dependency-specific?
- Does the claim hold after version/config changes?
- Do tests, code analysis, or compensating evidence back it?

**VEX is not a vulnerability inspection waiver.** An unsourced or mis-scoped `not_affected` claim cannot close a finding. When uncertainty is high, hold `UNDER_INVESTIGATION` and enforce mitigations.

### 7.3. Provenance, digests, and signatures

Digests verify byte integrity against a **trusted digest source**; checksums fetched from an attacker-compromised site do not prove authenticity. Artifact signatures or signed attestations verify issuers when **trust roots, signer identities, validity, and artifact bindings** are verified.

```text
Trusted source / release policy
   → Expected publisher and builder identity
   → Attestation or artifact signature
   → Digest matches downloaded artifact
   → Provenance subject/material/build claims verified
   → Only then decide whether release meets admission policy
```

When verifying software provenance, ask more than "is it signed?":

- Who may publish and sign? Bound to the exact vendor, repository, and release?
- Which pipeline built it, from which commits/materials?
- Does the attestation bind the digest of the **actually deployed artifact**?
- Do consumers actively **verify and enforce** policy, or merely archive signatures?
- How are key/signing-identity compromises handled? Rotation/revocation?

**Signed artifacts are not automatically malware-free**, nor do reproducible builds replace threat modeling or behavioral reviews. They strengthen confidence in **the origin and integrity of artifact creation**, bounded by evidence.

### 7.4. SLSA and secure development frameworks

- **SLSA** structures practices and assurance levels for build/source provenance; apply by **exact version and verified capabilities**, not badges.
- **NIST SSDF** helps organizations align on secure development practices, protecting build environments, producing secure releases, and responding to flaws.
- **OWASP/OpenSSF resources** inform threat/test/maintainer hygiene; never turn scores/tools into automatic approvals.

Ask **which controls the product's risk demands** and **what evidence proves them**, never substituting framework names for conclusions.

## 8. Vulnerabilities, dependencies, and update policies

### 8.1. Assessing beyond CVSS scores

For component vulnerabilities, examine:

- Actual version in use, **runtime/build/test** scope, and dependency path.
- Are affected code paths/configurations active in deployment?
- Assets, privileges, attack surfaces, and exploit preconditions?
- Credible exploit activity/advisories, workarounds, or patches?
- Effective mitigations in practice, and have they been tested?
- Vendor response/patch plans, security advisories, release deadlines, and contacts?
- Upgrade paths/alternatives and regression risks?

A high CVSS may be unreachable under specific configs, while a lower-severity flaw can severely compromise a privileged build runner. **Prioritize by exposure, exploitability, and impact**, not simple score sorting.

### 8.2. Common software supply-chain threats

| Threat | Scenario | Controls/assurance to verify |
| --- | --- | --- |
| **Compromised maintainer account** | Attacker publishes updates via real publisher account. | MFA, publisher controls, signed provenance, release reviews, incident response. |
| **Dependency confusion / typosquatting** | Build fetches packages from unintended registries. | Namespace/registry policies, allowlists, deterministic resolution, repo controls. |
| **Malicious transitive dependency** | Direct package updates, pulling malicious subcomponent. | Full dependency inventory, SCA, SBOM diffs, update reviews. |
| **Compromised build runner** | Attacker alters artifacts or steals signing/deploy secrets. | CI isolation, least privilege, secret controls, provenance verification. |
| **Compromised signing identity** | Malicious artifact signed validly using leaked credentials. | Key security, identity revocation, anomaly monitoring, trusted builder policies. |
| **Unpatched vulnerable component** | Flaws linger due to poor vendor responsiveness. | Advisory monitoring, SLAs, patch/mitigation tests, replacement plans. |
| **Unsafe auto-updates** | New release shifts behavior or API auth paths. | Staging, version pinning per policy, rollouts/rollbacks, attestations. |
| **SaaS subprocessor change** | Data routed to unassessed fourth parties/regions. | Contracts/notifications, data-flow reviews, reassessment triggers. |
| **Malicious webhook/integration** | Spoofed or replayed callbacks alter system state. | Auth/signatures, raw payload verification, replay defense, idempotency. |
| **Vendor support compromise** | Support accounts access out-of-scope data/production. | JIT access, MFA, approvals, session audits, revocation. |

### 8.3. Responses by vulnerability status

| Status | Action |
| --- | --- |
| **Suspected affected** | Check packages/versions, data paths, privileges, vendor advisories, and environments. |
| **Confirmed affected** | Assess impact, shrink exposure, patch/mitigate, coordinate incidents if needed. |
| **Not affected (verified scope)** | Record technical rationale and evidence/issuer; monitor changes. |
| **Unknown / insufficient evidence** | Request more facts; optionally restrict deployments per risk. |
| **Mitigated temporarily** | Record compensating controls, owner, expiry, retests, and update plans. |
| **Fixed and verified** | Verify artifact/build/deployed versions, regressions, impacts, and closure. |

A finding does not become `CLOSED_VERIFIED` merely because the vendor emailed "fix released" while the customer has yet to deploy and verify the new version.

## 9. Contractual terms and shared responsibilities

Legal, security, and operational terms must reflect **actual applicable obligations**, involving appropriate specialists. No single contract template fits all suppliers/jurisdictions/data types.

### 9.1. Clauses to evaluate

| Clause group | Contents to define |
| --- | --- |
| **Service/data scope** | Which services, data categories, purposes, owners, regions, and intended recipients. |
| **Security requirements** | Secure development, access, logging, encryption, vulnerability handling, security updates, evidence. |
| **Privacy/Data Processing** | Party roles, data usage, retention, deletion, data subject workflows, subprocessors, transfer rules. |
| **Incident response** | Contacts, notification/escalation, incident detail scope, cooperation, evidence preservation. |
| **Availability/recovery** | Service objectives, DR/backup expectations, failure handling, dependencies. |
| **Right to assess/audit** | Access to reports, evidence, major-change reassessment, protecting vendor artifacts. |
| **Change control** | Subprocessor, region, architecture, ownership, release/SDK, privileged access shifts. |
| **Liability/responsibility** | Who remediates, who owns configs and controls per contract/law. |
| **Exit/termination** | Data export/return, deletion confirmation, token/identity revocation, transition support. |

**Contractual compliance does not equal technical control effectiveness.** A DPA may mandate post-termination deletion; verify feasible technical processes and evidence covering active storage, backups, and subprocessors.

### 9.2. Shared-responsibility matrix

| Control | Supplier | Customer |
| --- | --- | --- |
| SaaS tenant isolation | Designs and enforces platform isolation. | Configures tenant/role/access settings within scope. |
| API authentication | Provides auth scheme, token validation, revocation semantics. | Protects client credentials, scopes, rotation; calls from permitted identities. |
| Data minimization | Supplies schemas/configs and processing commitments. | Sends only required fields; reviews purpose/recipients. |
| Vulnerability management | Issues advisories, fixes/mitigations, incident support. | Checks inventories/versions, patches/mitigates, tests, monitors. |
| Build integrity | Hardens builds/publishers; emits provenance/signatures where applicable. | Verifies artifacts/attestations and enforces admission policies. |
| Logging/incidents | Monitors platform and shares in-scope details. | Logs integration actions, validates transfers, alerts, coordinates response. |
| Backups/exit | Executes commitments for vendor-stored data/services. | Owns dependent recovery/portability and identity revocation. |

Only when both parties **have explicit owners and evidence** does shared responsibility avoid the "assumed the other side handled it" gap.

## 10. Supplier integration: technical control points

### 10.1. Integration principles

- Never send learner data to vendors before confirming **purpose, fields, destinations, retention, and approvals**.
- Issue **per-service and per-environment** service identities/API credentials with narrow scopes and rotation/revocation.
- Enforce **server-controlled destination allowlists**; never derive target URLs from user requests or untrusted messages.
- Enforce TLS and endpoint identity validation per appropriate client/library; never disable certificate checks for debugging.
- Validate inputs/outputs and response statuses; never trust vendor payloads blindly across all fields.
- For webhooks, authenticate callers per vendor scheme and **verify signatures over exact raw bytes** where mandated; enforce timestamps/replay/idempotency.
- Bound queues, retries, timeouts, circuit breakers, failure modes, and backpressure.
- Never log bearer tokens, API keys, raw PII, grades, or certificates on error paths.
- Audit egress/proxy/DNS/metadata paths, service-account IAM, observability, and backups.
- Prepare contingencies for vendor outages or emergency integration cutoffs on risk detection.

### 10.2. Example DFD for a certificate-issuing vendor

Suppose the learning platform uses a SaaS vendor to generate PDF certificates. The goal is sending only minimum approved fields, withholding raw grades when unnecessary.

```mermaid
flowchart TB
    LEARNER["Learner / Teacher"]
    API["Certificate API Spring Boot"]
    AUTH["Trusted course and certificate authorization"]
    JOB[("Job store + audit metadata")]
    OUT["Egress gateway / approved vendor endpoint"]
    SaaS["Certificate SaaS vendor"]
    SUB["Vendor-approved subprocessors"]
    HOOK["Webhook receiver"]
    FILES[("Private certificate storage")]
    AUDIT["Minimal audit / SIEM"]
    LEARNER --> API
    API --> AUTH
    API --> JOB
    JOB --> OUT --> SaaS
    SaaS -.-> SUB
    SaaS -->|"Authenticated callback"| HOOK
    HOOK -->|"Verified correlation and state"| JOB
    HOOK --> FILES
    API -.-> AUDIT
    HOOK -.-> AUDIT
```

Critical flows:

1. **API → vendor:** send only required fields for authorized principals/tenants/purposes through approved endpoints.
2. **Vendor → webhook:** incoming events are untrusted until auth/correlation/replay checks pass.
3. **Vendor → subprocessors:** data flows and controls fall under review/contract scope.
4. **Webhook → job/store:** prevent spoofed callbacks from altering certificates or cross-tenant state.
5. **Monitoring:** capture enough audit trail for investigations without leaking data into logs.
6. **Vendor outage/termination:** maintain fallbacks, requeue/hold paths, reconciliation, and exit routes.

### 10.3. Pre-production checks

| Question | Evidence |
| --- | --- |
| Which data does the vendor receive? | Approved payload schemas, field mappings, synthetic request samples. |
| Are client credentials protected? | Secret manager, runtime identities, rotation policies, least privilege. |
| Can external inputs shift target destinations? | Code/config reviews, egress allowlists, SSRF/redirect tests. |
| Can callbacks be spoofed/replayed? | Signature/auth scheme reviews, positive/negative integration tests, nonce/timestamp/idempotency. |
| Do errors/logs leak data? | Error-path logs and log-to-sink tests, retention/access reviews. |
| What happens during vendor outages? | Timeout/retry/backpressure/queue/DR tests, runbooks. |
| Did subprocessors/regions change? | Contracts, verified inventories, notification/change-review workflows. |
| Can the vendor be replaced? | Portability/export contracts, interface abstractions, exit drills where appropriate. |

These are **customer-side controls**. Even with strong vendor certifications or audit reports, integration flaws—**leaked API keys, over-shared data, unverified webhooks**—remain the customer team's responsibility.

## 11. Java/Spring Boot example: controlling certificate vendor integration

### 11.1. Authorization model before sending data

Suppose only users or workers authorized to issue certificates may initiate vendor requests. Verify **business eligibility from trusted sources before transmitting PII**; vendor APIs never substitute for teacher/learner permissions inside your system.

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class CertificateIssueService {
    private final CertificateDataCatalog catalog;
    private final CertificateJobRepository jobs;

    CertificateIssueService(
            CertificateDataCatalog catalog,
            CertificateJobRepository jobs
    ) {
        this.catalog = catalog;
        this.jobs = jobs;
    }

    @PreAuthorize(
        "@certificatePolicy.canIssue(authentication, #learnerId, #courseId)"
    )
    public CertificateJobId requestIssue(long learnerId, long courseId) {
        ApprovedCertificateData data =
                catalog.readApprovedFields(learnerId, courseId);

        // Only server-determined metadata enters the job store.
        return jobs.createWithTrustedScope(data);
    }
}
```

Types `CertificateDataCatalog`, `ApprovedCertificateData`, `CertificateJobRepository`, and `CertificateJobId` are **hypothetical application components**. `certificatePolicy` must verify identity, tenant, permissions, and business state from trusted sources; never trust client-supplied `tenantId`. Verify Spring Security Method Security is active and calls traverse real proxies; self-invocation/workers/direct DB paths can bypass annotations.

### 11.2. Constraining outbound payloads before calling vendors

Never serialize whole `Learner`, `GradeRecord`, or raw transcript entities if the vendor only needs name, course, and certificate ID. Use a **DTO restricting to approved fields**:

```java
public record CertificateVendorRequest(
        String certificateId,
        String recipientDisplayName,
        String courseTitle,
        String templateCode
) {}

interface CertificateVendorPort {
    VendorRequestRef submit(CertificateVendorRequest approvedRequest);
}

public record VendorRequestRef(String externalId) {}
```

This DTO supports contract testing with a **field allowlist**. It does not guarantee transmission is authorized: callers must verify **purpose, recipient, data classification, retention, identity/authorization, and approvals** prior to constructing the object.

### 11.3. Target addresses must come from trusted config, not client input

```java
@Configuration
class CertificateVendorHttpConfiguration {

    @Bean("certificateVendorWebClient")
    WebClient certificateVendorWebClient(
            WebClient.Builder builder,
            CertificateVendorSettings settings
    ) {
        // approvedBaseUrl is configured and reviewed by the system,
        // never taken from query strings, job payloads, or request bodies.
        return builder
                .baseUrl(settings.approvedBaseUrl())
                .build();
    }
}
```

`CertificateVendorSettings` is a hypothetical configuration class. In practice, **validate config values at deployment**, enforce HTTPS/TLS validation per profile, restrict outbound DNS/IP/proxies per threat model, check redirect behaviors, configure timeouts/retries, and protect API credentials via secret managers/workload identities. Never accept client-supplied `baseUrl`, which opens **SSRF/exfiltration**.

### 11.4. Authenticating webhooks beyond endpoint names

Spoofed webhooks can falsely claim "certificate issued" and corrupt state. Design criteria:

1. Identify the **vendor's actual callback authentication scheme** (e.g., signed requests or mTLS per contract/API spec).
2. If using HMAC, verify signatures over **the exact specified raw bytes** using secrets from a trusted store, constant-time comparison, exact algorithm, and protocol canonicalization.
3. Enforce timestamps/nonces/replay windows per vendor scheme; never invent custom formats assuming compatibility.
4. Correlate events against **trusted stored job IDs + vendor request IDs + tenants + expected states**; reject mismatched events.
5. Enforce idempotency for duplicate callbacks, concurrent delivery, and out-of-order events.
6. Never fetch arbitrary download URLs from webhooks without destination/SSRF validation.
7. Audit verification outcomes, processing states, and anomalies without logging raw tokens/PII.

This is a **protocol checklist**, not guidance to roll custom cryptography. Use official reviewed verification SDKs/mechanisms where available; a header named `signature` proves nothing without full verification.

### 11.5. Testing authorization with MockMvc

Suppose fixtures grant Teacher A certificate-issuing rights for Learner 10 / Course 42 in Tenant A; Teacher B shares the same role without assignment, and Course 99 belongs to Tenant B.

```java
@SpringBootTest
@AutoConfigureMockMvc
class CertificateVendorAccessIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherMayRequestCertificate() throws Exception {
        mockMvc.perform(post("/api/learners/10/courses/42/certificates")
                .with(csrf()))
            .andExpect(status().isAccepted());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void sameRoleWithoutAssignmentMustBeDenied() throws Exception {
        mockMvc.perform(post("/api/learners/10/courses/42/certificates")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void crossTenantIssueMustBeDenied() throws Exception {
        mockMvc.perform(post("/api/learners/10/courses/99/certificates")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

This is an **instructional test template** needing controllers, fixtures, Spring Security Test, and imports. Denied tests must also assert **zero jobs created and zero vendor payloads sent**; `403` can come from routing/CSRF/misconfigs, so positive controls are essential to confirm valid paths work.

MockMvc **does not prove** the vendor runs a secure SDLC, production egress works, webhooks verify signatures, or retention/subprocessor controls hold. Those require separate evidence and tests.

### 11.6. Mandatory integration/system tests for vendor flows

| Test ID | Scenario | Expected result and evidence |
| --- | --- | --- |
| `T-VEND-AUTH-01` | Authorized user creates certificate. | Job created in right tenant; only allowlisted fields sent. |
| `T-VEND-AUTH-02` | Same role, wrong course/tenant. | Denied, no job created, zero outbound requests. |
| `T-VEND-DTO-03` | Source entity adds unapproved grade/email/secret fields. | Outbound DTO never expands fields automatically. |
| `T-VEND-DEST-04` | Client/job requests calling URL outside allowlist. | Zero outbound calls to that URL; appropriate security event logged. |
| `T-VEND-WEB-05` | Callback with bad signature, replay, stale/cross-tenant ID. | Denied/no state mutation; proper audit. |
| `T-VEND-JOB-06` | Duplicate or out-of-order callbacks. | Idempotent state transition, no duplicate certificates. |
| `T-VEND-FAIL-07` | Vendor timeout, 429/5xx, partial failure. | Backoff/queue/circuit behavior matches design; no data leaks or corrupted states. |
| `T-VEND-LOG-08` | Exception occurs with data/tokens in request. | Zero raw PII/secrets in logs and off-policy APM sinks. |
| `T-VEND-EXIT-09` | API key revoked or contract terminated. | Connectivity severed; data export/deletion executed per plan with evidence. |

For vendor-interacting tests, use **sandbox/synthetic data** within authorized limits. Production tests must be planned to prevent issuing unintended real certificates or leaking learner data to test endpoints.

## 12. Supplier due diligence questionnaire

A strong questionnaire **links questions to controls, evidence, and follow-ups**, rather than asking "Are you secure?".

| ID | Assessment question | Expected evidence or follow-up |
| --- | --- | --- |
| `SUP-ORG-01` | Who owns product security and vulnerability reporting? | Security contact, disclosure channel, governance evidence. |
| `SUP-DEV-02` | Where do code reviews, threat modeling, and security tests occur in Secure SDLC? | Policy + product-relevant review/test artifacts. |
| `SUP-BLD-03` | Who can edit source/build pipelines and publish releases? | Access model, separation/approvals, CI hardening evidence. |
| `SUP-ART-04` | Do artifacts carry provenance/signatures? Which trust policy verifies them? | Sample signed artifact/attestation, trusted issuer/builder identity. |
| `SUP-SBOM-05` | Are SBOMs supplied per artifact/version covering transitive dependencies? | Machine-readable SBOM with scope/revision and update workflow. |
| `SUP-VULN-06` | How do vulnerability intake/triage, advisories, mitigations, and patches run? | Procedure + recent anonymized response records. |
| `SUP-ACC-07` | Do human/service/support accesses enforce MFA, least privilege, JIT, and audits? | IAM review scope, support access policies, audit samples. |
| `SUP-DATA-08` | Which data is processed, where, for what purpose, retention, deletion? | Data flows, DPA/contract, retention/deletion controls. |
| `SUP-SUB-09` | Which fourth parties/subprocessors have access, with change notifications? | Subprocessor inventory, contractual flow-down, change process. |
| `SUP-LOG-10` | Do logging and telemetry prevent PII/token exposure? | Logging rules, sample event schemas, access/retention reviews. |
| `SUP-INC-11` | What are incident notification, cooperation, evidence, and timelines? | Response plan, contacts, contract terms, exercise records. |
| `SUP-DR-12` | Have RTO/RPO, backups/restores, and region failovers been tested? | DR plan + drill results scoped to the service. |
| `SUP-EXIT-13` | On exit, are data export, token revocation, deletion, and transition supported? | Exit runbook, contracts, evidence requirements. |
| `SUP-CHG-14` | How are major shifts in ownership, regions, or product/security architecture notified? | Notification and reassessment workflows. |
| `SUP-VER-15` | Which claims underwent independent review? Scope, period, exceptions? | Assurance reports/certification scopes and remediation evidence. |

Never demand full source code or all sensitive reports from every vendor. Accept **independent reports, controlled evidence viewings, or appropriate attestations**; if still insufficient for a critical claim, log the limitation and decide by risk rather than auto-PASSing.

### 12.1. Following up on "Yes" answers

For example, a vendor answers: "Yes, all builds are signed."

Reviewers should ask:

1. **Which artifacts** are signed? Backend containers, SDKs, installers, or metadata?
2. Signed by **which identity/key**, and how do consumers verify it?
3. Does signed provenance bind the **artifact digest** to builder/source?
4. How are signing keys/identities protected and rotated/revoked?
5. What evidence exists for the exact release version we deploy?
6. If mis-signed, signer compromised, or build runner hijacked, how does the vendor notify/revoke?

That converts **self-attestation** into evaluable evidence.

## 13. Risk matrix, conclusions, and decisions

### 13.1. Per-control assessment instead of vague aggregate scores

Applicable control statuses:

| Control status | When used | Meaning for decisions |
| --- | --- | --- |
| **`PASS_IN_SCOPE`** | Valid, sufficient, timely evidence backs the defined control claim. | Control verified in scope; continue monitoring. |
| **`FAIL`** | Evidence shows missing or non-compliant control. | Finding and remediation/mitigation; may block onboarding. |
| **`INSUFFICIENT_EVIDENCE`** | Scope unclear, artifacts absent, or claim unverified. | Gather more evidence, never auto-pass; may restrict to sandbox. |
| **`NOT_APPLICABLE`** | Control genuinely inapplicable to scope with justified decision. | Record rationale/approver; revisit on scope shifts. |
| **`EXCEPTION_APPLIED`** | Deviation accepted under authority and policy. | Separate risk record; never converts technical FAIL to PASS. |

Possible supplier decisions:

- **`APPROVED_FOR_SANDBOX`:** synthetic data, test credentials, zero production access.
- **`APPROVED_WITH_CONDITIONS`:** restricted stage, conditions carry owners/due dates/verification; never bypasses production gates.
- **`APPROVED_FOR_PRODUCTION`:** critical controls, contracts, and integration evidence meet scope; owners/monitoring active.
- **`CHANGES_REQUIRED`:** vendor/customer remediation or alternatives needed before deciding.
- **`REJECTED`:** unacceptable risk or unable to meet mandatory requirements.
- **`INSUFFICIENT_EVIDENCE`:** insufficient verification basis to approve.

### 13.2. Never let aggregate scores mask mandatory controls

Suppose an assessment has 40 questions; the vendor passes 38 yet **fails to verify webhook signatures and lacks API token revocation**—risk remains severe. "95% passed" **does not prove** integration readiness. Evaluate **blocking-severity** requirements individually before deciding.

When using scoring models, document weights, risk rationale, missing-evidence handling, and governance thresholds. Never present scores as absolute objective truth; minor exposure changes can radically shift impact.

### 13.3. Risk treatment examples

| Issue | Assessment | Appropriate decision/measure |
| --- | --- | --- |
| PDF SDK has confirmed reachable transitive CVE. | `FAIL` in product scope. | Patch/upgrade/mitigate with tests, or pick alternative; review pre-release. |
| SaaS lacks region/subprocessor evidence. | `INSUFFICIENT_EVIDENCE` on data transfers. | Restrict PII/prod; require Privacy/Legal review and evidence. |
| Build signing exists yet client skips verification. | Customer-side control gap. | CI admission verification per trusted publisher/builder policy. |
| Vendor support account holds broad production access. | Risk/control issue. | Enforce JIT, MFA, session approvals/logs, revoke and retest. |
| Vendor fails contractual retention terms. | Control/contract mismatch. | Negotiate, alter architecture, swap vendor, or reject. |
| Critical vendor suffers frequent outages. | Availability/dependency risk. | Resilience/circuit breakers, backup provider, DR/exit plans, SLA review. |

### 13.4. Risk acceptance is not self-acceptance

Accepting residual risk must:

- Fall under the **risk owner's authority** matching risk appetite/policy.
- Ground in assets/impact/likelihood, active controls, and unmet items.
- Define scope, business rationale, compensating controls, monitoring, expiry, and review triggers.
- Never override mandatory legal/contractual obligations.
- Be communicated to service owners, security assurance, procurement, and release authorities.

**A technical FAIL stays FAIL** even with a risk decision authorizing temporary bounded operation.

## 14. Claim – Argument – Evidence in supplier assessment

### 14.1. Scoped claim

**Claim A – supplier:** "Certificate SaaS vendor V, for service S under defined PII processing conditions at assessment period T, operates controls and risk-response capabilities satisfying selected security requirements within assessment scope."

**Argument A:**

1. Asset/data-flow inventory accurately defines data, privileges, services, regions, and dependencies.
2. Inherent risk tier and supplier control requirements fit impact/threats.
3. Controls across SDLC/build, access, data processing, incidents/DR, vulnerability response, and exit have relevant evidence.
4. Evidence is verified for **scope, provenance, freshness, completeness, and exceptions**.
5. Findings and unknowns carry owners, risk treatments, contract/verification conditions, and reassessment triggers.

**Evidence A:** supplier questionnaire + responses, scoped audit reports, applicable SBOM/VEX/provenance, incident/patch records, data-flow/subprocessor lists, contracts/security addenda, DR exercises, and decision records.

### 14.2. Separate claim on the system's own integration

**Claim B – customer integration:** "In build R and environment X, the learning platform's integration with vendor V meets approved scope requirements for data minimization, identity, webhook integrity, egress, and failure handling."

**Argument B:**

1. App authorization checks principal/course/tenant before creating jobs.
2. Payload DTO restricts transmitted fields; schema tests prevent accidental field leaks.
3. Credentials are scoped and absent from source/logs; endpoint allowlists enforced.
4. Webhooks enforce caller auth/signatures/replay/correlation/idempotency per vendor scheme.
5. Error paths, timeouts/retries, and vendor outages leak no data and prevent unauthorized state changes.
6. Runtime/network/IAM/log evidence confirms the corresponding deployment.

**Evidence B:** DFDs, approved payload schemas, code reviews, CI tests, effective credential/IAM/egress configs, webhook negative tests, logs/audits, deployment versions, and incident runbooks.

**Never infer Claim B from Claim A.** A vendor with clean audit reports can still be misintegrated. **Never infer Claim A from Claim B:** green API integration tests do not prove the vendor secures its build pipeline or subprocessors.

### 14.3. CAE matrix

| Subclaim | Required evidence | Inference limits/risks |
| --- | --- | --- |
| Product release has trusted origin | Artifact identity, digest, signature/provenance verification, trusted builder policy. | Signatures do not prove absence of malware. |
| Dependencies inventoried | SBOM/version reconciliation and dependency scanner results. | Misses uninventoried runtime services or hidden build tools. |
| Vulnerabilities governed | Advisories, scoped VEX, patch records, vulnerability triage evidence. | Unknown flaws may still exist. |
| PII properly processed | Data mappings, contracts/DPAs, region/subprocessor evidence, verified retention. | Contracts alone do not prevent data leaks. |
| Vendor support controlled | IAM/JIT/MFA/session audits and access reviews. | Policies do not prove actual operation during period. |
| Integration hardened | Authz, outbound schemas, webhook checks, runtime egress/IAM tests. | Does not replace supplier-side operations. |
| Incidents/outages manageable | Response/DR tests, contacts, escalation, exit plan evidence. | Scoped drills do not guarantee every failure mode. |

### 14.4. Standard evidence acceptance template

An evidence record can specify:

```text
Evidence ID:
Supplier / product / version / environment:
Control claim / requirement ID:
Source / issuer / reviewer:
Issued / observed at:
Cryptographic or provenance validation (if applicable):
Scope and excluded systems:
Testing method and result:
Exceptions / unresolved gaps:
Retention and access policy:
Next review trigger:
```

Where key foundational details are missing, record `INSUFFICIENT_EVIDENCE` or narrow the claim; never pass a critical control based solely on "vendor says they have it."

## 15. Sample supplier assessment record

**Illustrative YAML**, not a real supplier evaluation. References are placeholders; pending statuses stay intact until real evidence and approvals arrive.

```yaml
assessment_id: "SUP-ASSESS-EXAMPLE-010"
assessment_type: "SOFTWARE_SUPPLIER"
service: "SECURITY_SECURITY_ASSURANCE"
supplier:
  legal_entity_ref: "<verified-supplier-entity>"
  product: "certificate-rendering-saas"
  product_version_or_plan: "<actual-version-or-plan>"
  contract_ref: "<signed-contract>"
  security_contact_ref: "<verified-security-contact>"
scope:
  customer_service: "learning-platform"
  environment: "production-target"
  target_regions: ["<verified-target-region>"]
  data_categories: ["learner-display-name", "course-title", "certificate-id"]
  excluded_data: ["raw-grades", "access-tokens", "identity-proofing-raw-records"]
  trust_boundaries:
    - "certificate-api-to-supplier"
    - "supplier-webhook-to-customer"
  subprocessors_ref: "<verified-subprocessor-list>"
  customer_workload_identities: ["certificate-service"]
risk:
  inherent_tier: "HIGH"
  critical_assets: ["certificate-integrity", "learner-data"]
  threat_scenarios:
    - "callback-spoofing-and-replay"
    - "PII-exfiltration-via-logs-or-unapproved-region"
    - "supplier-outage-or-account-compromise"
  risk_owner_role: "certificate-product-risk-owner"
supplier_evidence:
  security_practices_ref: "<current-supplier-review>"
  third_party_report_ref: "<scope-matched-report-if-available>"
  data_processing_ref: "<verified-DPA-and-data-flow>"
  sbom_ref: "<product-SBOM-if-applicable>"
  vulnerability_response_ref: "<advisory-and-patch-evidence>"
  artifact_provenance_ref: "<signed-evidence-if-applicable>"
  incident_dr_ref: "<incident-and-restore-evidence>"
customer_integration_evidence:
  outbound_schema_test_ref: "<actual-contract-test>"
  authz_test_ref: "<actual-object-tenant-test>"
  webhook_verification_ref: "<actual-positive-negative-test>"
  runtime_iam_egress_ref: "<actual-effective-config>"
  log_to_sink_ref: "<actual-error-path-test>"
results:
  supplier_secure_development: "INSUFFICIENT_EVIDENCE"
  data_processing_and_subprocessors: "INSUFFICIENT_EVIDENCE"
  webhook_integrity: "NOT_VERIFIED"
  vulnerability_response: "NOT_ASSESSED"
  continuity_and_exit: "NOT_ASSESSED"
  overall_assessment: "INSUFFICIENT_EVIDENCE"
findings:
  - id: "SUP-F-001"
    control: "webhook-authentication"
    finding_type: "VERIFICATION_GAP"
    owner_role: "integration-engineering-lead"
    due_before: "PRODUCTION_GO_LIVE"
    closure_evidence_ref: "<pending-test-run>"
conditions:
  - "Do not send learner PII until data-flow and contract review"
  - "Verify webhook identity and replay protection"
  - "Prove effective production egress and credential scope"
decision:
  state: "INSUFFICIENT_EVIDENCE"
  approved_stage: "SANDBOX_WITH_SYNTHETIC_DATA"
  production_approval: false
  decision_authority_role: "authorized-supplier-risk-approver"
  approval_ref: null
  decided_at: null
monitoring:
  owner_role: "supplier-security-owner"
  review_window: "<risk-based-review-cadence>"
  triggers:
    - "Critical vulnerability or incident"
    - "New subprocessor or data region"
    - "Product/build/security-control changes"
    - "Contract renewal, outage or access expansion"
exit:
  token_revoke_plan_ref: "<reviewed-plan>"
  data_export_delete_plan_ref: "<reviewed-plan>"
  exit_drill_ref: "<pending-or-not-applicable>"
```

In real records, separate **vendor evidence** from **customer integration evidence**, preserve decision integrity controls, and **never falsify a PASS status**. Keep raw PII, API keys, and vendor secrets out of assessment records.

## 16. Operating post-onboarding monitoring and reassessment

### 16.1. Risk-based continuous monitoring

A monitoring program can include:

- **Vulnerability/advisory watch** for packages/versions, container images, SaaS security notices, and build tools.
- **SBOM/dependency diffs** on updates; spotting new components, registries, and transitive dependency shifts.
- **Artifact/provenance verification** at build admission, deployment, and update where policy mandates.
- **Service/API monitoring:** auth failures, webhook anomalies, error rates, unexpected egress/destinations, rate limits.
- **Supplier security updates:** incident notices, status pages, process changes, revised audit reports, ownership or operational shifts.
- **Contract and privacy monitoring:** expiries, new subprocessors/regions, retention/deletion compliance, audit rights.
- **Access reviews:** vendor support sessions, service account scopes, shared credentials, stale permissions.
- **Continuity tests:** backup/restore checks, vendor outage tabletops, exit/migration rehearsals per criticality.
- **Findings/conditions:** overdue remediations, exception expirations, evidence freshness, review decisions.

Scheduling one questionnaire per year while ignoring mid-year incidents and vendor changes is not "continuous monitoring."

### 16.2. Off-cycle review triggers

| Trigger | Action |
| --- | --- |
| CVE/advisory or exploit activity affecting product scope. | Impact assessment, patch/mitigation, fresh evidence, risk decision. |
| Vendor discloses incident or potential data exposure. | Trigger incident workflow, preserve evidence, coordinate legally required notifications. |
| Owner change, acquisition, build infra, or CI signer shift. | Re-review publisher trust, access, provenance, operational controls. |
| SDK/SaaS version or major functionality change. | SBOM/diff, behavior/API changes, regression and security tests. |
| New subprocessor, cloud region, or data categories. | Data/Privacy/Legal/contract review, data-flow update. |
| Expanded vendor support/production access. | Least privilege, JIT/MFA, session audits, pre-enable approval. |
| Outages, failed DR tests, or repeated SLA breaches. | Continuity risk, failover, exit options, remediation. |
| Contract nearing expiry or vendor EOL announcement. | Renewal assessment or exit/migration. |
| Owner/policy changes rendering old evidence invalid. | Rebaseline scope/claims and reassess. |

### 16.3. Handling supplier findings

1. Record issue, supplier/product/version, environment, data/assets, and evidence.
2. Determine **affected/not affected/unknown** from real conditions; avoid concluding solely from CVE names.
3. Classify risk severity, customer impact, and critical business paths.
4. Engage vendor security contact requesting remediation/patches/mitigations and target dates.
5. Narrow scope or isolate integrations if needed; trigger incident response on compromise indicators.
6. Update contracts/risk registers/exceptions and owners.
7. Verify artifacts/versions, tests, runtime configs, and downstream effects post-fix.
8. Close `CLOSED_VERIFIED` only once evidence proves the issue is resolved within scope.

A vendor releasing a patch that the customer has not deployed **is not** proof the running system is free of the flaw.

## 17. Continuity assurance and supplier exit plans

### 17.1. Why exit planning is a security control

Suppliers can be acquired, shut down, expand data usage, suffer breaches, fail to patch flaws, or end version support. Lacking an exit plan **locks the organization into risk**.

For a learning platform, losing a certificate vendor disrupts issuing and verifying certificates, while switching vendors risks **losing history, breaking signatures, or invalidating verification of past certificates**.

### 17.2. Questions when building an exit plan

- In what formats can data and metadata be exported? Any limits, fees, or timelines?
- Can business data be cleanly separated from proprietary vendor formats?
- Upon shutdown, who owns URLs, callbacks, API keys, signing identities, and DNS?
- How long does the vendor retain data in active storage, backups, logs, and subprocessors per contract?
- How is deletion/return verified? How are legally mandated retention copies handled?
- Can we transition to an alternate vendor or internal fallback without leaking secrets or corrupting data integrity?
- Who preserves previously issued certificates and public verification keys across system migrations?
- Is there a rollback plan if migration fails?

### 17.3. Exit verification checklist

| Control | Required evidence |
| --- | --- |
| API keys, OAuth clients, support accounts revoked. | Credential revocation logs, effective access tests. |
| Old vendor webhooks and egress paths disabled. | Firewall/proxy/DNS/config audits, negative connectivity tests. |
| Data exported/returned accurately. | Export inventory, integrity verification, reconciliation. |
| Data deletion/retention handled per commitments. | Vendor confirmations, contract-based exceptions, timelines. |
| Monitoring/backup/subprocessor paths closed or migrated. | Updated data-flow inventory, log/backup mappings. |
| New/alternate service preserves security properties. | New supplier assessment, integration tests, operational drills. |
| Remaining findings and residual risks tracked. | Exit decision record and risk owner approval. |

**A document claiming "data deleted" does not guarantee zero copies remain**; verify claim scope, backup schedules, subprocessor handling, and legal retention obligations.

## 18. Supplier assurance program metrics

| KPI/KRI | Governance question | Limitations to disclose |
| --- | --- | --- |
| % of critical suppliers inventoried with owners | Do we know who affects critical systems? | Denominator must include libraries/build plugins and fourth parties by risk. |
| % of critical suppliers with current valid assessments | Does due diligence cover present state? | "Has report" ≠ right scope/current product. |
| % of release artifacts requiring provenance verified | Is admission policy working? | Signed without verifying ≠ compliant. |
| % of products/versions with suitable SBOMs | How visible are dependencies? | SBOMs missing transitive/build/runtime must log gaps. |
| Count of overdue `INSUFFICIENT_EVIDENCE` items | Are assurance gaps ignored? | Never reduce counts by flipping unknowns to PASS. |
| Count of unaddressed high/critical vendor findings | What risks remain open? | Separate confirmed-affected CVEs from unverified items. |
| Time from advisory to mitigation/verified patch | Are vendor and customer responsive? | Patch-available email ≠ deployed verification. |
| % of vendor incidents detected/escalated per policy | Does incident handling work? | Zero incidents may reflect blind spots. |
| Count of unreviewed subprocessor/region shifts | Are data flows/obligations drifting? | Rely on notifications + appropriate independent discovery. |
| % of critical integrations with exit/DR drills | Can we leave if a vendor fails? | Written plans ≠ drill results. |
| Count of expired exceptions or those lacking risk owners | Is residual risk governed? | Exceptions never replace technical remediation. |

### 18.1. Beware "100% vendors approved" metrics

A dashboard might show 100% because the denominator counts only procurement-contracted vendors, omitting:

- Open-source packages and transitive dependencies.
- Build plugins, CI runner images, artifact registries.
- Vendors/subprocessors onboarded via self-service signup.
- Telemetry SaaS receiving uninventoried data from teams.
- Subcontractors holding temporary support credentials.

**Reconcile populations** across procurement, repos/SBOMs, cloud IAM, egress/logs, data processing inventories, and release pipelines. Only with a reliable denominator is coverage meaningful.

### 18.2. Governance reporting

Instead of marking vendors "approved" with one badge, reports should state:

- Critical vendors, consuming services, and involved data/privileges.
- Inherent/residual risk, verified vs. unverified controls.
- Findings/conditions/exceptions, owners, and due dates.
- Supplier changes/incidents and actions affecting production.
- Decisions requiring management/risk owner action.
- Exit readiness and dependency concentration.

Measurement aims to **drive risk-reducing decisions**, not pressure rubber-stamp approvals.

## 19. Common mistakes in supplier assessments

| Misconception | Consequence | Correct practice |
| --- | --- | --- |
| "Famous vendor so no assessment needed." | Misses product-specific and integration risks. | Classify product/data/access; check scoped evidence. |
| "Audit certificate means SDK lacks bugs." | Confuses org controls with product security. | Check audit scope + package/version advisories and tests. |
| "SBOM proves software is clean." | Conflates inventory with vulnerabilities/behavior. | Pair SBOM with SCA, provenance, design/tests, updates. |
| "Signature suffices since artifact is signed." | Ignores signer/builder/digest verification and key compromise. | Verify trusted identities/provenance/artifact bindings. |
| "VEX not_affected waives inspection." | Wrong scope/issuer/config or version drift. | Verify rationale and evidence; monitor changes. |
| "Zero CVEs means safe." | Zero-days, malicious behavior, logic flaws remain. | Risk/threat reviews, update strategies, controls. |
| "Assess only contracted vendors." | Misses transitive packages and fourth parties. | Inventory builds, runtimes, data flows, subprocessors. |
| "SaaS uses TLS so send anything." | Overcollection, wrong purpose/recipient, privacy risk. | Minimize fields, verify purpose, vendor/data owner reviews. |
| "Vendor webhooks are trusted." | Spoofed/replayed callbacks corrupt jobs/certificates. | Auth schemes, signature/replay checks, job correlation. |
| "CI variable tokens are completely safe." | Runners/PRs/deploy jobs can abuse credentials. | Least privilege, secret scoping, runner isolation, rotation. |
| "Scanner enabled means findings handled." | Exploitable CVEs stay live. | Impact, remediation, patch verification, owners/deadlines. |
| "Vendor released fix so we're safe." | Customer still runs old version. | Verify deployed digests/versions and regression tests. |
| "Yes/No questionnaire suffices." | Self-attestation lacks provenance/implementation proof. | Risk-based deep evidence; independent assurance when needed. |
| "Vendor backs up so DR is guaranteed." | Key dependencies, restore paths, RTO/RPO untested. | Inspect drill outputs and customer integration recovery. |
| "Approved once means safe forever." | Risks/data/access/regions shift. | Monitoring, expiries, triggers, reassessment. |
| "Risk acceptance turns FAIL into PASS." | Conceals control gaps and residual risk. | Keep technical status distinct; log separate risk record. |
| "Exit plan is just paperwork." | Unrevoked secrets and lingering data copies persist. | Technical offboarding, data mapping, delete/revoke evidence. |
| "100% vendors assessed means completely safe." | Missing denominators and stale evidence. | Coverage reconciliation and scoped conclusions. |

## 20. Case exercise: selecting a certificate-generation and verification vendor

**Context:** a learning platform using Spring Boot, PostgreSQL, Kubernetes, and cloud object storage is launching digital certificates. Product wants to quickly select a PDF/certificate SaaS vendor. Two candidates:

**Vendor A**

- Holds a recent independent audit report, though whether scope covers the certificate-generation service is unclear.
- Supports signed webhooks, yet the team has not clarified key rotation/replay semantics.
- Uses subprocessors for storage/observability in unclear regions.
- Offers a PDF API accepting arbitrary JSON objects; the client could send full gradebooks.
- Has data export docs yet lacks deletion/exit evidence.
- Marketed SLAs look strong, yet the team has seen no restore drills.

**Vendor B**

- Supplies a Java SDK rendering PDFs directly in the backend; zero PII sent to SaaS.
- SDK pulls numerous transitive dependencies; SBOM lists only top-level packages.
- Maintainer recently migrated build pipelines and registries without issuing release provenance.
- Has an advisory whose reachability in application code paths is unknown.
- Licensing/maintenance policies lack legal/procurement approval.
- No SaaS SLA constraints, yet the application owns operations and dependency patching.

**Current system state:**

1. Certificate API checks only `hasRole('TEACHER')`, lacking teacher–learner–course/tenant authorization.
2. Service account holds permissions over multiple out-of-scope KMS signing keys.
3. Error logs can capture JSON sent to vendors; monitoring uses another SaaS.
4. CI runs an SCA scanner, yet releases can deploy when the scanner fails.
5. Security received only a "Yes/No" questionnaire without traceability to security requirements.
6. Procurement wants to sign immediately; engineering claims both vendors are "safe" because A has an audit and B runs locally.

### 20.1. Tasks

1. Identify **assets, data flows, trust boundaries, and access rights** for each option. Draw a DFD for the SaaS and a diagram for the local SDK.
2. Classify **inherent risk** of A/B by data sensitivity, code execution, release/build control, availability, dependencies, and exit.
3. Build a supplier inventory covering vendors, products/versions, direct/transitive libraries, subprocessors, CI plugins, cloud/observability dependencies.
4. Write **at least eight security requirements/control statements** split across supplier-side, customer-side, and shared responsibility.
5. Draft follow-up questions for Vendor A on audit scope, DPA/retention, regions/subprocessors, webhook authentication, and DR/exit.
6. For Vendor B, specify which evidence is needed to evaluate SBOM/transitive dependencies, provenance, publisher identity, advisory reachability, update strategy, and build permissions.
7. Design **positive/negative integration tests** for Spring Boot: object-level authz, tenant isolation, payload minimization, wrong destinations, forged/replayed webhooks, log leaks, and vendor outages.
8. Separate **evidenced findings**, **unknowns**, and **runtime-only verifications**. Never conflate `FAIL` with `INSUFFICIENT_EVIDENCE`.
9. Propose prudent decisions for A and B: sandbox trials allowed? Basis for production approval? Pre-gate blockers?
10. Write separate **Claim – Argument – Evidence** cases for vendor security capability and customer integration effectiveness.
11. Propose handling Vendor B's advisory/CVE: verifying affected versions/code paths, mitigations, upgrades, and finding closure evidence.
12. Design an **exit plan** if Vendor A leaks data or folds, and an update/rollback plan if Vendor B's SDK release credentials are compromised.
13. Define KPIs/KRIs and reassessment triggers: security incidents, registry/signing shifts, new subprocessors, added data fields, KMS scope changes, or vendor acquisition.
14. Write a conclusion stating scope/rationale/authority, distinguishing **supplier acceptance** from **release approval**.

### 20.2. Self-check guidance

- **Vendor A:** audit reports have value only when scope and period match; verify data flows/subprocessors, webhook authentication, retention/DR, and customer integration tests. Never conclude safe solely from an audit.
- **Vendor B:** local execution curbs SaaS PII flows yet shifts customer responsibility onto **SDK/build/transitive dependencies, resource consumption, patching, and runtime security**. Never conclude safe merely because no data leaves the network.
- A CVE can be `NOT_AFFECTED` by proven code paths given product/version/config evidence; unclear advisories stay `INSUFFICIENT_EVIDENCE`/under investigation, never blindly denied.
- Neither vendor fixes **API BOLA** or overprivileged KMS keys; supplier controls do not cure customer-side authorization flaws.
- Syntactically valid JSON webhooks may still be spoofed; enforce signatures/auth, replay/idempotency, and trusted correlation.
- Green SCA scans do not prove downloaded artifacts have trusted origin if registries/builders were compromised; provenance/signature verification is a separate layer.
- Supplier evaluation and runtime integration evaluation are **two separate claims**; without production evidence, never mark `APPROVED_FOR_PRODUCTION`.
- Missing evidence on audit scopes, subprocessor regions, SBOM completeness, or provenance needs tracking with clear owners/decisions; severity depends on risk context and obligations.
- Conditional decisions must name **allowed stage**, production-blocking conditions, verifiers, and expiration triggers.

### 20.3. Supplier assessment conclusion checklist

Before recommending a supplier, re-check:

- **Exact product, version/plan, environment, data, and purpose?**
- **Build chain, runtime chain, and data processing chain all mapped?**
- **Evidence carries issuer, scope, freshness, provenance, and exceptions?**
- **Supplier-side controls separated from customer integration controls?**
- **CVEs/advisories evaluated on real impact, not raw scores?**
- **Contracts, Privacy/Data, incidents, support access, BCP/DR, and exit addressed by risk?**
- **Decision states never mask `FAIL` or `INSUFFICIENT_EVIDENCE`?**
- **Owners, deadlines, conditions, approvals, and monitoring/review triggers defined?**
- **Supplier approval never substituted for release/integration verification?**

## Summary

**Software supplier assessment** manages supply-chain risks grounded in **actual products and dependencies, data, access privileges, secure build/release capabilities, vulnerabilities, operations, contracts, and exit readiness**. SBOMs, VEX, provenance, artifact signatures, audit reports, and questionnaires are **complementary evidence types**, never absolute guarantees standing alone.

In **security assurance**, connect **business dependency and threats/risks → supplier/product scope → requirements and controls → evidence with provenance and limits → findings/decisions under authority → secure integration tests and runtime verification → continuous monitoring, incident response, and exit**. When controls fail, record `FAIL`; when unverified, record `INSUFFICIENT_EVIDENCE`; when valid risk acceptance exists, log residual risk separately rather than turning it into technical PASS. Only when **both supplier and customer maintain clear responsibilities, evidence, and review cycles** does selecting or retaining a supplier rest on trustworthy security grounds.
