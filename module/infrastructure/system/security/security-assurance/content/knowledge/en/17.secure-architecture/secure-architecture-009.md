# Architecture Decision

## 1. Why Do Architecture Decisions Need Structure?

An invoice-management SaaS serving hundreds of businesses must decide how to isolate tenant data, authenticate users, connect services, store encryption keys, and process asynchronous events. Multiple designs can work: a shared database with a tenant identifier, separate schemas, per-tenant databases, or separate cloud accounts per tenant.

If the choice rests solely on engineering habit or a single performance benchmark, consequences like **cross-tenant data exposure, overly broad operational privileges, difficult recovery, migration costs, and vendor lock-in** may surface only after real customer data is on board.

An **architecture decision** is a deliberate choice among design options that materially shapes a system’s structure, behavior, qualities, risks, and evolution. A sound decision documents **context, objectives, decision drivers, options considered, rationale, trade-offs, consequences, residual risks, accountable owners, and reassessment conditions**.

In the **SECURITY_SECURITY_ASSURANCE** module, architecture decisions must help prove the system meets security objectives. Thus, a decision cannot stop at “choose technology X”; it must connect:

**Business context → quality/security attributes → constraints and risks → options → decision → controls → verification → evidence → reassessment.**

Decisions can shape for years how data, identities, keys, infrastructure, operations, and costs are managed. Recording decisions helps current teams understand intent, helps reviewers test assumptions, and helps future teams know **when a decision still holds and when it must change**.

> An architecture decision does not only answer “what was chosen”; it explains “why this choice fits the stated context, which consequences are accepted, and how it is verified.”

## 2. What Is—and Is Not—an Architecture Decision?

An architecture decision typically spans far beyond a single line of code or minor config tweak. It can reshape:

- Boundaries across systems, services, modules, or teams.
- How data is stored, transmitted, partitioned, encrypted, shared, and deleted.
- How identities are authenticated, linked, and authorized.
- How workloads, networks, cloud accounts, and environments are isolated.
- How software is built, signed, released, and deployed.
- How systems detect incidents, recover, and meet availability targets.
- Scalability, performance, cost, provider portability, and operational complexity.

| Activity/artifact | Purpose | Relationship to architecture decision |
| --- | --- | --- |
| **Architecture decision** | Select an option and record rationale/consequences. | The core object being governed. |
| **Architecture Decision Record (ADR)** | Capture the decision in a searchable structure. | The artifact recording the decision. |
| **Architecture diagram** | Depict structure, components, and flows. | Provides views supporting the decision. |
| **Threat model** | Identify threats, attack paths, and mitigations. | Supplies security inputs for the decision. |
| **Architecture review** | Evaluate design and evidence against criteria. | Validates the decision and its execution. |
| **Implementation design** | Detail specific realization. | Translates the decision into code/config. |
| **Runbook/standard** | Operational guide or repeatable rule. | Can be a consequence or constraint of the decision. |
| **Change request** | Proposed system change. | May trigger a new decision or revise an old one. |

Not every technical choice needs an ADR. Renaming a variable or tweaking one SQL statement with no broader impact rarely needs one. Changing an authorization model, database isolation, identity provider, key management, event delivery, or cloud account boundary typically warrants a decision record because consequences are wide and hard to reverse.

## 3. When Is a Decision Significant Enough to Record?

A decision merits recording when it carries one or more of these traits:

1. Impacts multiple services, dev teams, or ops teams.
2. Alters a trust boundary, data flow, identity, or privileged access.
3. Touches sensitive data, personal data, keys, or critical assets.
4. Creates long-term dependency on a vendor, protocol, framework, or platform.
5. Involves material trade-offs across security, availability, performance, cost, and maintainability.
6. Is hard to reverse or carries high migration cost/risk.
7. Requires formal approval, risk acceptance, or customer/auditor assurance.
8. Triggered substantive debate across options or rests on monitored assumptions.
9. Could serve as a reusable pattern across multiple systems.

### Illustrative decision significance scale

| Level | Characteristics | Example | Appropriate artifact |
| --- | --- | --- | --- |
| **Local** | Narrow scope, easily reversible, low risk. | Picking a date-formatting library for one module. | Pull request/design note. |
| **Component** | Affects one service or data flow. | Picking a cache strategy for an endpoint. | Short ADR, test/impact notes. |
| **System** | Spans multiple services, security boundaries, or lifecycles. | Selecting a tenant isolation model. | Full ADR, threat analysis, review. |
| **Enterprise/platform** | Impacts multiple products, organizations, or providers. | Company-wide identity federation standard. | Architecture decision package, governance, and assurance. |

This scale is illustrative. Organizations must define thresholds and mandatory ADR criteria based on risk appetite, policy, and system criticality.

## 4. Decision Drivers

Architecture cannot be chosen on a single metric. Every decision must state **what matters most in the specific context**.

| Driver | Question | Example |
| --- | --- | --- |
| **Security** | Which threats must be reduced; which trust boundaries protected? | Prevent cross-tenant reads; narrow admin rights. |
| **Privacy** | What data is processed, who receives it, for what purpose and retention? | Minimize fields sent to analytics. |
| **Availability** | Which failures must be tolerated and how fast must recovery happen? | Multi-zone, queue durability, DR. |
| **Integrity** | What consistency level do transactions and data require? | Idempotency for payment/export jobs. |
| **Performance** | Target latency, throughput, and concurrency? | Caching, partitioning, async processing. |
| **Scalability** | How do rising tenants, data, and traffic affect design? | Shared DB vs. DB per tenant. |
| **Operability** | Who deploys, monitors, fixes, and carries on-call? | Database count, key rotation, runbooks. |
| **Maintainability** | Can it be modified, upgraded, and tested cleanly? | Module boundaries, schema versioning. |
| **Cost** | Infrastructure, licenses, vendors, and migration costs? | Dedicated environments for enterprise customers. |
| **Interoperability** | Compatibility needed with IdPs, APIs, or legacy systems? | OIDC/SAML, event schemas. |
| **Portability** | Can cloud/providers or tech stacks be swapped? | Managed database vs. self-hosted. |
| **Compliance/contract** | Which scoped obligations are mandatory? | Data residency, auditability, retention. |
| **Time to market** | Delivery timeline and dependencies? | Using managed services to cut ops setup. |
| **Reversibility** | If wrong, how hard is it to switch paths? | Vendor-specific data models or key formats. |

### Distinguishing constraints, drivers, and preferences

- **Constraint:** mandatory condition, e.g., must deploy within an organization-approved cloud account.
- **Decision driver:** criterion used to compare options, e.g., blast radius or RTO.
- **Preference:** what the team likes, e.g., familiarity with a framework. Preferences can matter, yet must never masquerade as security requirements.

A strong ADR identifies **which constraints are verified**, which drivers take priority, and which preferences are secondary.

## 5. Architecture Decision Process

A repeatable process for significant decisions:

1. **Define the problem:** what needs deciding, and why now?
2. **Establish context and scope:** systems, actors, data, environments, constraints, and dependencies.
3. **Identify quality attributes:** security, privacy, availability, performance, operability, and cost.
4. **Model risk:** threat scenarios, impact, likelihood, assumptions, and existing controls.
5. **Generate viable options:** at least baseline/current state, real alternatives, and do-nothing if relevant.
6. **Set comparison criteria:** priorities, justified weights if used, mandatory gates, and disqualifiers.
7. **Evaluate trade-offs:** costs, complexity, failure modes, lock-in, migration, and blast radius.
8. **Choose and document decision:** rationale, rejected options, consequences, controls, owner, and status.
9. **Review/approve per authority:** consult security, privacy, operations, product, and risk owners as needed.
10. **Implement and verify:** tests, configuration, runtime evidence, ADR linkage.
11. **Monitor and reassess:** triggers, assumption expiry, incidents, and changes.

~~~mermaid
flowchart TD
    A["Problem / change / decision trigger"] --> B["Context, scope and constraints"]
    B --> C["Quality attributes and security objectives"]
    C --> D["Threat model and risk scenarios"]
    D --> E["Generate viable options"]
    E --> F["Compare trade-offs and consequences"]
    F --> G{"Option satisfies mandatory constraints?"}
    G -- "No" --> E
    G -- "Yes" --> H["Select decision + document rationale"]
    H --> I["Review / approval / risk authority"]
    I --> J["Implement controls and verification"]
    J --> K["Evidence, monitor assumptions and outcomes"]
    K --> L{"Trigger or material drift?"}
    L -- "Yes" --> B
    L -- "No" --> K
~~~

### Do not start with a technology name

If the question is “Should we use Kubernetes?”, clarify the underlying problem first: orchestration, isolation, scaling, portability, or operational standardization? If the question is “Should we adopt a service mesh?”, state requirements for identity-aware traffic, mTLS, telemetry, policies, and operational overhead. Technology is an **option**, not an objective.

## 6. Analyzing Context Before Comparing Options

Context must be detailed enough for someone absent from the meeting to understand the decision later.

### Context checklist

- Business capabilities and relevant user journeys.
- In-scope systems, services, modules, and data assets.
- Data classification, privacy impact, and data lifecycle.
- Actors: users, admins, workloads, vendors, partners.
- Trust boundaries: public/internal, tenant, account, region, organization.
- Existing architecture, legacy dependencies, and constraints.
- Volume, latency, availability, recovery, and growth projections.
- Related threat scenarios, incidents, or audit findings.
- Identified standards, contracts, and legal obligations.
- Unverified assumptions and owners responsible for verifying them.

### Example of insufficient context

“We need a faster database.”

Better context details current invoice query latencies, tenant growth, read/write ratios, consistency needs, data classification, backup/restore, tenant isolation, operational capacity, and migration constraints. Then options may include indexing, read replicas, partitioning, caching, DB upgrades, or workload splitting—instead of blindly swapping databases.

## 7. Defining Security Objectives and Quality Attributes

Write security objectives as **desired outcomes**, then convert them into testable requirements.

| Objective | Architectural question | Illustrative requirement |
| --- | --- | --- |
| **Confidentiality** | Who may read data and via which path? | Users read only objects within granted scope. |
| **Integrity** | Who may create/modify and how are changes detected? | Forged or tampered events are rejected or detected. |
| **Availability** | Which failures are tolerated and recovered from? | Service recovers within approved RTO/RPO. |
| **Authenticity** | How are user/service identities verified? | Only trusted issuers and workload identities accepted. |
| **Accountability** | Can critical actions be attributed? | Export/admin/key events emit audited correlation. |
| **Isolation** | How far does compromising a tenant or service reach? | Worker cannot read data outside assigned task. |
| **Privacy** | Is data used strictly for purpose and minimized? | Analytics receives only approved fields. |
| **Recoverability** | Can data and access be restored post-incident? | Restore drills with key dependencies succeed. |

### Security requirements must be testable

Avoid “the system must be secure.” Specify actor/principal, action, resource/data scope, conditions and trust assumptions, expected allow/deny/failure behavior, test method, and evidence.

Example: “Export Worker processes only jobs created by verified principals; tenant and resource scope come from server-managed job records; jobs with altered tenants or replayed outside the idempotency window must be rejected and audited.”

## 8. Generating Options and Avoiding Strawmen

Options should differ meaningfully enough for comparison without listing every product on the market.

### Balanced option set

1. **Baseline/current state:** retain existing architecture and strengthen controls.
2. **Incremental change:** partial evolution reducing migration risk.
3. **Alternative architecture:** structural or boundary redesign.
4. **Managed solution:** shift selected duties to a provider.
5. **Defer/no change:** when evaluating the impact of waiting.

### Avoid strawmen

Never depict Option A solely with pros and Option B solely with cons. Evaluate every option under the **same drivers, scope, and threat assumptions**.

### Feasibility checks

- Can it ship with real team skills and timelines?
- Are there dependency, license, region, or service quota limits?
- Does it support backups, exports, migrations, and exit?
- Can it be operated, monitored, debugged, and audited?
- Is it compatible with security/privacy obligations?
- Can a prototype or spike validate unknowns before committing?

When data is lacking, note uncertainty explicitly and run a **time-boxed experiment**. Never treat a tiny synthetic benchmark as proof of production capacity if workloads differ.

## 9. Evaluating Trade-Offs and Consequences

Few options optimize every driver. Document **benefits, costs, risks, dependencies, and long-term consequences**.

| Consequence category | Questions |
| --- | --- |
| **Security** | How do attack surface, blast radius, privileges, trust, and detection shift? |
| **Privacy** | How do recipients, purpose, retention, and individual rights fulfillment change? |
| **Availability** | Failure domains, single points of failure, RTO/RPO, and dependencies? |
| **Integrity** | Consistency, ordering, replay, reconciliation, and auditing? |
| **Performance** | Latency, throughput, resource footprint, and scaling? |
| **Operability** | Who runs on-call, upgrades, skills, and runbooks needed? |
| **Cost** | Infrastructure, licensing, network egress, staffing, and migration? |
| **Portability** | Lock-in, provider-specific APIs, data exports, and exit strategy? |
| **Complexity** | Component count, policies, failure modes, and debuggability? |
| **Migration** | Cutover, dual-writes, rollback, data conversion, and downtime? |
| **Governance** | Owners, approvals, auditability, and policy exceptions? |

### Never mask trade-offs behind scores

Scoring tables help structure discussion but never replace rationale. For instance, database-per-tenant shrinks blast radius, yet if the team lacks automation to run thousands of databases, backups and patching can fracture inconsistently. Document **risks of the chosen option itself**, not just of rejected options.

## 10. Security-First Decision Analysis

Evaluate every option against a security checklist:

1. **Threat coverage:** which threats does the option mitigate, and which remain?
2. **Trust boundaries:** does it add new boundaries, bridges, or trusted components?
3. **Identity:** which principals are created, verified, delegated, and revoked?
4. **Authorization:** where are permissions checked; are there bypass or async paths?
5. **Data protection:** how are primary data, copies, keys, and logs protected?
6. **Isolation:** what is the blast radius if one service, account, or tenant is compromised?
7. **Secure failure:** how does the system react when IdP, KMS, DNS, broker, or vendors fail?
8. **Detection:** does telemetry capture abuse and verify controls?
9. **Recovery:** are backups, DR, key recovery, and incident response workable?
10. **Verification:** can requirements be tested pre- and post-release?

### Threat modeling per option

Do not threat-model only the existing architecture. A new choice introduces new attack paths. Switching from synchronous APIs to event-driven design may cut latency and coupling, while adding queue permissions, replays, DLQ data exposure, consumer inventory, and retry semantics.

### Separate real mitigations from assumptions

“The worker runs in a private subnet” is a network trait. It does not prove the worker holds the right identity, tenant scope, or protection from sibling workloads. A mitigation counts as effective only once **enforcement conditions and evidence** are established.

## 11. Decision Matrices: Proper Use

Matrices aid structured comparison. Before scoring, define mandatory gates vs. trade-off criteria, explicit scale definitions, justified weights, evidence/estimate sources, disqualifying thresholds, and approvers.

### Example tenant isolation matrix

Suppose a system compares four options: shared schema, separate schemas, database per tenant, and account/project per tenant. This table is a **qualitative illustration**, not a universal verdict for all SaaS platforms.

| Criterion | Shared schema | Separate schema | DB per tenant | Account/project per tenant |
| --- | --- | --- | --- | --- |
| Isolation potential | Lower; relies on queries/policies. | Moderate; relies on grants/routing. | Higher at database tier. | Potentially higher at control plane. |
| Operational complexity | Lower initially. | Moderate. | High as tenant count grows. | Very high if managed manually. |
| Cost | Typically low. | Typically low–moderate. | Grows with tenant/resource count. | Can be substantially higher. |
| Backup/restore granularity | Needs tenant-aware logic. | Schema-level possible, yet complex. | Per-database possible. | Separate accounts/regions possible. |
| Cross-tenant blast radius | Wide if a query misses scope. | Reduces some bugs; shared DB remains. | Narrower at DB layer. | Narrower, yet shared control plane remains. |
| Migration effort | Low early; hard to split later if tightly coupled. | Moderate. | High coming from shared schema. | Highest if platform restructuring needed. |
| Assurance burden | Test scoping across all paths. | Test schema grants/routing. | Test provisioning, keys, backups, isolation. | Test org/account IAM, networking, central ops. |

Never sum “higher” ratings into a total score without a defined rubric. A mandatory requirement like data isolation can **disqualify an option** outright even if it is cheap and fast.

## 12. Reversibility and Decision Commitment

| Type | Characteristics | Governance |
| --- | --- | --- |
| **Reversible** | Fast to swap; minimal data/client coupling. | Prototypes, feature flags, metrics, and rollbacks. |
| **Costly to reverse** | Involves migrations, compatibility, or ops complexity. | Full ADR, staged rollouts, export/rollback plans. |
| **Hard to reverse** | Creates lock-in, changes data models, trust boundaries, or long-lived key formats. | Senior review, PoCs, exit strategies, risk approvals. |
| **Irreversible/destructive** | Risks data loss or permanent decryption failure. | Special approvals, backup/restore proofs, safety gates, and evidence. |

When uncertain, prefer **keeping change paths open**: clean abstractions, data exports, schema versioning, provider adapters, key envelope versioning, and contract tests. Still, excessive abstraction adds complexity and can blur security boundaries.

If delaying causes sensitive data to land in hard-to-migrate stores or weak trust boundaries, decide early despite uncertainty. Pair early choices with **time-boxed validation, guardrails, and explicit assumptions** rather than waiting for perfect information.

## 13. Decision Lifecycle and Statuses

| Status | Meaning | Transition condition |
| --- | --- | --- |
| **Proposed** | Suggested, undecided. | Context, options, and owner ready for review. |
| **Under review** | Stakeholders weighing trade-offs/risks. | Collecting comments, evidence, and approvals. |
| **Accepted** | Selected by authorized body. | Rationale, consequences, conditions, and owner clear. |
| **Accepted with conditions** | Selected subject to mandatory conditions or controls. | Conditions, deadlines, evidence, and risk authority recorded. |
| **Rejected** | Option not selected. | Rationale and rejection reasons recorded. |
| **Superseded** | Replaced by a newer decision. | Linked to new ADR and migration/transition plan. |
| **Deprecated** | Retired while retained for history. | Retirement scope and dependencies addressed. |
| **Withdrawn** | Proposal pulled prior to decision. | Reason and follow-ups recorded. |

Never silently rewrite an old ADR to match what ended up built just for neat records. When decisions change, create a **new decision linked to the old one**, preserving history so teams know how the system reached its current state.

## 14. Architecture Decision Record (ADR): Standard Structure

An ADR should be concise enough to read and detailed enough to audit. Common sections:

1. **ID and title:** unique identifier, clear decision name.
2. **Status/date/owners:** status, date, proposer/deciders.
3. **Context:** problem, business drivers, scope, and constraints.
4. **Decision drivers:** criteria and priority ordering.
5. **Options considered:** alternatives, pros/cons, and rejection reasons.
6. **Decision:** chosen option and scope of applicability.
7. **Rationale:** how the choice satisfies drivers.
8. **Consequences:** positive, negative, trade-offs, and dependencies.
9. **Security/privacy impact:** threats, controls, data flows, and residual risk.
10. **Implementation/verification:** tasks, tests, evidence, and owner.
11. **Assumptions/open questions:** unverified items.
12. **Review triggers:** events requiring reassessment.
13. **References:** diagrams, threat models, requirements, and related decisions.

### Short ADR example

**ADR-024 — Select tenant data storage isolation model**

- **Status:** Accepted with conditions.
- **Context:** Invoice SaaS needs fast onboarding for many businesses; data classification is Confidential.
- **Drivers:** tenant isolation, operability, cost, backup/restore, migration.
- **Options:** shared schema; separate schemas; DB per tenant; account/project per tenant.
- **Decision:** use shared schema for standard tenants with tenant-scoped queries and database policies; customers with special isolation/contract needs evaluate under a separate tier.
- **Rationale:** fits current scale and operational capacity provided controls are verified.
- **Consequences:** queries/caches/jobs/exports must preserve tenant context; shared DB blast radius remains.
- **Conditions:** negative tests across API/worker/export; policy reviews; restore and audit coverage.
- **Residual risk:** shared-service flaws can affect multiple tenants; monitored by risk owner.
- **Reassessment:** changes in data classification, customer contracts, tenant volume, or any cross-tenant incident.

This is a **hypothetical teaching decision**, not a default recommendation for every platform. Real projects must verify contracts, laws, architecture, and operational capacity.

## 15. Documenting Options and Rejected Alternatives

Recording rejected options is crucial in decision records. It prevents rehashing settled debates and captures **which assumptions made an alternative unsuitable**.

Each option should document behavior and scope, security/privacy posture, availability/performance/cost, complexity and skill demands, migration/rollback, vendor lock-in and exit, risks/assumptions, and supporting evidence (prototypes, benchmarks, tests, provider docs, or expert reviews).

An option rejected today may fit when conditions shift. For example, DB-per-tenant rejected for cost at 100 tenants may fit later when enterprise customers demand dedicated isolation. Recording **rejection reasons and review triggers** keeps decisions pragmatic rather than dogmatic.

## 16. Architecture Decisions for Tenant Isolation

This choice directly shapes confidentiality, blast radius, backups, operations, and scalability.

### Options

1. **Shared database/shared schema:** all tenants share schemas; each row holds a tenant identifier.
2. **Shared database/separate schemas:** logical separation via schemas.
3. **Database per tenant:** each tenant has a dedicated database.
4. **Dedicated account/project/cluster:** separate infrastructure and control planes per cloud model.

### Questions to answer

- Which attackers are in the threat model: users, workers, DBAs, cloud admins, compromised services?
- How many tenants can a single bug in queries, caches, exports, or analytics expose?
- Are RLS or query scoping present; who can bypass them?
- How do connection pools and background jobs bind tenant context?
- Do search indexes, logs, backups, and exports match isolation strength?
- Are dedicated keys, data residency, or contractual isolation required?
- How automated are provisioning, patching, backups, restores, and deletions?
- Who verifies effective access and configuration drift?

### Controls under the shared-schema choice

- Derive tenant context from verified principals.
- Always scope repositories/queries by tenant; never trust client tenant IDs.
- Apply database constraints/policies where suitable for defense in depth.
- Preserve tenant scope across cache keys, search filters, exports, and background jobs.
- Constrain service identities and database grants.
- Run negative cross-tenant tests across all data paths.
- Audit actor/resource/outcome while minimizing sensitive data.
- Monitor for cross-tenant probes, bulk exports, and policy drift.

Even with database-per-tenant, if an analytics warehouse merges all tenants into one shared table, the overall architecture still has a shared boundary. Assess **the entire data lifecycle and all copies**.

## 17. Decisions for Identity Architecture

Systems may pick local identities, enterprise federation, a central identity broker, or a hybrid. This choice governs logins, provisioning, account recovery, role mapping, sessions, availability, and IdP responsibilities.

| Option | Benefits | Trade-offs |
| --- | --- | --- |
| **Local accounts** | Full flow control; fits small cohorts or external users. | App manages passwords/resets/MFA and lifecycle; larger attack surface. |
| **Enterprise federation** | Customers manage employee authentication and lifecycle. | Dependent on external IdPs, mappings, trust configs, and federation incidents. |
| **Central identity broker** | Normalizes multiple IdPs and policies. | Broker becomes a critical dependency needing HA, trust, and key governance. |
| **Hybrid** | Suits diverse user populations. | Multiple auth paths, policy consistency, and account-linking complexity. |

### Drivers and requirements

- Register and govern issuer/client/tenant trust.
- Validate tokens/responses for issuer, audience, signature, state/nonce, or protocol-specific protections.
- Bind identities using stable subjects within issuer context.
- Prevent role mappings from auto-escalating via untrusted group claims.
- Audit JIT/SCIM provisioning and deprovisioning.
- Address session revocation, account recovery, and break-glass.
- Define IdP outage behavior without opening weak fallbacks.
- Manage service-to-service identities separately from human identities.

Adding an IdP, rotating issuers/certificates, changing subject mappings, altering role claims, federation incidents, or new MFA rules can trigger decision reviews.

## 18. Decisions for Synchronous APIs vs. Event-Driven Architecture

| Driver | Synchronous request/response | Event-driven/asynchronous |
| --- | --- | --- |
| Coupling | Caller depends on callee availability/latency. | Reduces temporal coupling, yet introduces broker/consumer dependency. |
| Response | Immediate outcome or error. | Typically returns accepted; final outcome arrives later. |
| Failure | Timeouts/retries can cause duplicates. | Retries, replays, DLQs, and backlogs need design. |
| Security boundary | API authentication/authorization. | Adds producer, broker, consumer, and worker identities. |
| Data exposure | Request/response and API logs. | Payloads persist in topics, retries, DLQs, and multiple consumers. |
| Ordering/consistency | Synchronous within transaction scope. | Event ordering, eventual consistency, and reconciliation. |
| Operations | Call-chain tracing. | Correlation, lag, consumer health, and replay operations. |

When choosing event-driven architecture, the ADR must specify event schemas, owners, versioning, and data minimization; producer/consumer authorization and topic isolation; tenant context and trusted job sources; message integrity, replay/idempotency, ordering, and duplicate handling; retention, DLQs, redaction, backups, and deletion; lag monitoring, poison messages, and consumer failures; who may replay or purge messages; and end-to-end evidence from publish to final side effect.

**Event-driven is not inherently safer or more scalable.** It shifts risks from request chains into message lifecycles and consumer governance.

## 19. Decisions for Databases, Caching, and Data Platforms

Database choices require weighing **consistency, isolation, backups, recovery, data models, access, encryption, and operational skills**.

Common tools include relational databases for transactions and constraints, document stores for flexible schemas, key-value stores for specific access patterns, search engines for queries/indexing, warehouses/lakes for analytics, and caches to cut latency and load.

Never pick a database from a generic benchmark alone. Measure real workloads, consistency needs, transaction boundaries, query patterns, and failure modes.

### Security/privacy implications

- Are database roles separated from application authorization?
- Encryption/key ownership and backup/restore?
- Are row-level/tenant isolation tests in place?
- Do search indexes keep filters and access controls synchronized?
- Do cache keys include tenant/permission context?
- Does analytics receive fields beyond purpose?
- Do retention and deletion propagate to copies?
- Does replication/CDC introduce new recipients or regions?

Caches can hold sensitive data longer than intended or serve wrong tenants if keys omit needed scopes. ADRs should specify TTLs, invalidation, encryption where appropriate, permission-aware cache strategies, stale data handling, and cross-tenant tests.

## 20. Decisions for Cloud Deployment and Account Boundaries

Cloud architecture options typically span single account/project with multiple environments; separate production/non-production accounts/projects; central shared services with delegated administration; dedicated accounts/projects per product/tenant/regulated workload; or hybrid/multi-cloud.

### Drivers

Isolation, blast radius, centralized governance, billing, data residency, IAM complexity, network connectivity, logging, backups, availability, and skills/cost.

ADRs must specify which controls the provider manages, what the customer configures, which evidence the provider supplies, and what must be checked in organizational accounts/runtimes.

**Multi-cloud does not automatically lower risk.** Adding providers can boost resilience or cut lock-in, while multiplying IAM models, network paths, key systems, log formats, policy drift, and ops burden. Justify it clearly with platform-by-platform verification plans.

## 21. Decisions for Cryptography and Key Management

Options include provider-managed encryption at rest, customer-managed KMS keys, application-layer envelope encryption, field-level encryption/tokenization, HSM-backed signing or key operations, and dedicated key scopes per service/tenant.

| Driver | Questions |
| --- | --- |
| Threat model | Protecting against storage theft, cloud operators, app compromise, or insiders? |
| Key control | Who creates, uses, rotates, disables, and destroys keys? |
| Separation | Is key administration separated from data access? |
| Data lifecycle | Which keys do backups, archives, exports, and old ciphertexts depend on? |
| Performance | KMS call latency, throughput, quotas, and caching? |
| Recovery | Can keys and data be recovered during region/account faults? |
| Agility | Can algorithms/providers migrate while reading older data? |
| Evidence | Effective policies, denied-use tests, audits, and restore drills? |

Per-tenant keys reduce blast radius yet increase key inventories, quotas, provisioning, and rotation overhead. Shared keys fit some models provided strict authorization, context, and isolation controls apply. **There is no universal choice without threat models and requirements.**

## 22. Decisions for API Gateways, Service Meshes, and Network Controls

### API gateways

Well-suited for ingress policies, authentication integration, routing, rate limits, and telemetry. Still, gateways do not replace object authorization inside services and cannot be the sole gate if internal callers or async jobs exist.

### Service meshes

Can supply mTLS, service identity, traffic policies, and telemetry across workloads. Trade-offs include control-plane dependency, certificate lifecycles, policy complexity, debugging, and failure modes. mTLS authenticates workloads under a trust model, yet **does not decide which data a service may act upon**.

### Network segmentation

Curbs lateral movement and narrows ingress/egress. Still, network rules drift easily and never replace application authorization. Test effective routes/policies, DNS, egress, and admin paths.

ADRs must state which threats the gateway/mesh/network rules address; where identity and authorization still execute; TLS termination and hops; bypass paths such as direct service access, admin ports, or alternate ingress; behavior when control planes/CAs fail; and monitoring, rollout, rollback, and evidence.

## 23. Decisions for Modular Monoliths vs. Microservices

| Criterion | Modular monolith | Microservices |
| --- | --- | --- |
| Deployment | One artifact/deployment unit or fewer units. | Many independently deployed services. |
| Network boundary | Mostly in-process interactions. | Many service-to-service network flows. |
| Data ownership | May share database while requiring clear module boundaries. | Separate data ownership possible, yet consistency/integration grow complex. |
| Operational complexity | Usually lower initially. | Higher due to service discovery, observability, deployment, and on-call. |
| Blast radius | Process faults can affect multiple modules. | Can isolate better if boundaries and dependencies are sound. |
| Security | Fewer network surfaces, yet needs module authorization. | More identity/network policies, secrets, and APIs to govern. |
| Scalability | Scales typically by application unit. | Scales per service at higher operational cost. |

Microservices are not automatically safer simply because boxes have boundaries. If every service shares one admin credential, one over-privileged database, and no service identities, boundaries exist only on slides.

Modular monoliths are not automatically insecure. Module boundaries, dependency rules, authorization, data ownership, and deployment controls can all be verified. Match the choice to organizational scale and operational maturity.

## 24. Decisions for Build, Artifacts, and Deployment

Software supply chain is part of secure architecture. Decisions must specify:

- Where builds run and who can alter pipelines.
- Whether CI runners are ephemeral, isolated, and egress-restricted.
- How dependencies are pinned, scanned, and updated.
- Whether artifacts carry provenance, SBOMs, and signatures.
- How signing keys are protected, rotated, and audited.
- Who can deploy to production and whether build/deploy identities are separated.
- Post-deploy rollbacks and verification.
- Review and drift detection for IaC/policy changes.

| Option | Pros | Trade-offs |
| --- | --- | --- |
| Shared CI runners | Simpler management and resource efficiency. | Cross-project contamination, shared secrets, and wide network scope. |
| Ephemeral isolated runners | Reduces persistence and cross-job contamination. | Cost, startup latency, cache management. |
| Central deployment controller | Unified governance and auditing. | Control plane becomes a critical dependency. |
| Per-team deploy credentials | Team autonomy. | Permission drift and harder central auditing. |

A good ADR does not merely name a CI tool; it defines the **trust chain from source to artifact to production** and its verification checks.

## 25. Decisions for Observability, Auditing, and Incident Response

Systems need enough telemetry to detect and investigate without creating unnecessary sensitive data stores.

### Decisions to record

- Which events count as security/audit events?
- Which fields appear in logs/traces/metrics; is PII/secret exposure blocked?
- How are actors, requests, jobs, objects, and services correlated?
- Where do logs ship, and who are the vendors/recipients?
- Who may read, export, delete, and alter retention?
- Is tamper/deletion protection applied where appropriate?
- Does health monitoring catch silent sources and ingestion lag?
- Do incident responses have runbooks, owners, evidence preservation, and escalation?

Too little logging blinds investigations; too much logging inflates privacy risks, costs, and breach impact if log stores leak. Balance with **data minimization, threat-driven event design, and testing**.

## 26. ADRs and Alignment with Security Architecture Reviews

ADRs record choices; **security architecture reviews** evaluate decisions and consequences against requirements. Both artifacts must cross-reference each other.

| ADR contains | Review verifies |
| --- | --- |
| Context, scope, and drivers. | Are assets, actors, flows, and constraints complete? |
| Options and rationale. | Were viable options and balanced trade-offs evaluated? |
| Threats/security implications. | Does the threat model cover boundaries/attack paths? |
| Controls and consequences. | Are controls well-placed with owners and failure behaviors? |
| Assumptions. | Which assumptions lack verification and how will they be tested? |
| Verification plan. | Are tests/evidence adequate for design and operation? |
| Approval/status. | Do approvers hold authority; does residual risk have an owner? |
| Reassessment triggers. | Are mechanisms defined to re-review when conditions shift? |

An ADR stating “risk accepted” does not excuse a missing mandatory control. Risk acceptance requires proper authority and cannot override laws, contracts, or mandatory baselines. Reviews must record **conditions and evidence**, not just signatures.

## 27. Evidence for an Architecture Decision

A decision may sound logical yet remain unsubstantiated without real data. Match evidence to claim type.

| Claim type | Supporting evidence |
| --- | --- |
| Option meets throughput/latency. | Workload models, reproducible benchmarks, near-prod testing. |
| Isolation mitigates threats. | Threat models, IAM/DB policies, negative cross-tenant tests. |
| Managed service has needed controls. | Provider docs/attestations for exact service/region/period plus customer config. |
| Key design is secure. | Key inventories, policies, crypto reviews, denied-use tests, restore drills. |
| Event architecture loses no data. | Controlled failure injection, outbox/reconciliation tests, backlog metrics. |
| Vendor meets requirements. | Contracts, data flows, scoped assurance reports, and customer-side configuration. |
| Migration can roll back. | Prototypes, migration rehearsals, data reconciliation, and rollback tests. |
| Decision reduces risk. | Reasoned risk comparisons, deployed controls, tests, and residual risk assessments. |

### Evidence quality

- **Relevance:** matches the exact claim, option, and requirement.
- **Completeness:** covers target population, flows, versions, and conditions.
- **Accuracy:** trustworthy methods, sources, and observed results.
- **Freshness:** matches current release, provider, config, and period.
- **Provenance:** traceable collector, tool, and origin.
- **Repeatability:** can be rerun or re-verified.
- **Independence:** independence level matched to risk.
- **Limitations:** explicitly states unmeasured areas, assumptions, and samples.

A laptop benchmark does not prove production capacity; a policy screenshot does not prove effective permissions; vendor docs do not prove your account configuration.

## 28. Claim–Argument–Evidence for Architecture Decisions

### Sample claim

“The tenant isolation model selected for Invoice SaaS meets security and operational requirements within the standard tenant scope under defined controls and verification; higher-isolation needs follow a dedicated decision path.”

### Argument

1. Business context, classification, threat model, and requirements define needed isolation.
2. Options are compared under identical drivers and conditions.
3. The selected option deploys controls across API, worker, database, cache, export, and analytics.
4. Controls have owners, test cases, and evidence.
5. Operational capacity, backup/restore, and migration are evaluated.
6. Assumptions, exceptions, and triggers are governed.

### Evidence

- Versioned ADRs and architecture diagrams.
- Threat models/risk assessments.
- Decision matrices and prototype outcomes.
- Security requirements/control mappings.
- Code/IaC/config reviews and negative tests.
- Production verification, logs, access reviews.
- Migration/restore drills.
- Risk acceptances, findings, retests, and reassessment records.

### What refutes the claim?

- Cross-tenant tests reading out-of-scope data.
- Production config diverging from ADR or holding uncontrolled wildcard grants.
- Benchmarks unrepresentative of real workloads.
- Backups/restores failing due to overlooked key dependencies.
- Out-of-scope vendors/flows receiving sensitive data.

When contradicting evidence emerges, reopen the decision; never treat an ADR as infallible proof the original choice remains right.

## 29. Full ADR Example: Selecting Tenant Isolation for Invoice SaaS

### ADR-024 — Tenant data isolation model

**Status:** Accepted with conditions.

**Context:** Invoice SaaS serves small and medium businesses. Each tenant stores invoices, contacts, and PDF documents. The platform needs rapid onboarding, predictable costs, and support for varying customer isolation requirements.

**Problem:** Choose a data and access partitioning model that curbs cross-tenant exposure, supports backup/restore, scales with growth, and operates cleanly within current team capacity.

**Decision drivers:**

1. Prevent cross-tenant access.
2. Limit blast radius of service or query defects.
3. Verify permissions across API, worker, export, and data platforms.
4. Support tenant-scoped backups, restores, and deletions.
5. Match cost and ops overhead to current scale.
6. Keep an upgrade path to stronger isolation when customers require it.

**Options considered:**

- A: Shared DB/shared schema.
- B: Shared DB/separate schemas.
- C: Database per tenant.
- D: Dedicated account/project/cluster per tenant.

**Decision:** Select A for the standard tier provided tenant context derives from verified principals, all data accesses scope by tenant, background jobs and exports enforce independent checks, cache/search/analytics are covered, and negative tests run in CI. Customers requiring higher isolation or special contractual terms follow a dedicated tier/decision rather than defaulting into A.

**Rationale:** Option A matches operational and cost constraints at current scale if controls are enforced across every data path. Tenant-aware repositories, database policies/constraints, and data contracts mitigate logic errors. Upgrading remains possible later through controlled migrations.

**Consequences:**

- Shared database remains a common failure domain.
- Queries, caches, exports, events, backups, and support tools must retain tenant context.
- Data and platform owners must maintain inventory/lineage.
- Provisioning/backup/restore need tests at both tenant and platform levels.
- Onboarding new customers must provision standardized metadata and policies.

**Security requirements:**

- SAR-TEN-01: Users read/modify only objects within granted tenants.
- SAR-TEN-02: Workers execute only jobs with server-verified tenant/resource scope.
- SAR-TEN-03: File downloads enforce authorization and time limits.
- SAR-TEN-04: Analytics consumers receive only approved fields.
- SAR-TEN-05: Service identities hold zero privileges outside assigned duties.
- SAR-TEN-06: Backups/restores and deletions are reconcilable by scope.

**Verification plan:**

- Cross-tenant API/search/export negative tests.
- Forged tenant/job and replay tests.
- Effective DB/IAM/storage permission reviews.
- Cache key and data lineage tests.
- Restore drills and deletion verification.
- Runtime monitoring for denied cross-tenant accesses.

**Risks/limitations:**

- Shared DB compromise or logic bugs can impact multiple tenants.
- Some analytics/backup copies may have distinct lifecycles.
- Unauthorized-access detection relies on log coverage.

**Owners:** Solution Architect, Invoice Service Owner, Data Platform Owner, Security Control Owner.

**Risk owner:** person authorized by the organization for customer data risk.

**Reassessment triggers:** cross-tenant incident, tenant count exceeding capacity, data classification change, customer request for dedicated isolation, cloud/data platform shift, or critical audit finding.

**Approval conditions:** Consider the decision implemented successfully only once controls, negative tests, and runtime evidence in scope satisfy criteria; until then, status stays Accepted with conditions / Implementation pending.

This is a hypothetical ADR illustrating structured reasoning. In real projects, verify requirements and conclusions using live data, contracts, threat models, and evidence.

## 30. Java/Spring: Architectural Decisions on Module Boundaries and Authorization

A decision may mandate that **the service layer owns business authorization**, repositories provide only tenant/resource-scoped queries, and controllers never decide permissions from client-supplied fields.

~~~java
@Service
public class InvoiceQueryService {
    private final InvoiceRepository repository;

    public InvoiceQueryService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public InvoiceSummary get(
            UUID invoiceId, VerifiedPrincipal principal) {

        String tenantId = principal.tenantId();
        if (tenantId == null || !principal.mayReadInvoices()) {
            throw new AccessDeniedException("Not authorized");
        }

        Invoice invoice = repository
                .findByIdAndTenantId(invoiceId, tenantId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));

        return new InvoiceSummary(
                invoice.getId(),
                invoice.getIssueDate(),
                invoice.getAmount(),
                invoice.getStatus());
    }
}
~~~

### What this decision must specify

- Where is `VerifiedPrincipal` constructed and how is it verified?
- Are service methods invoked through the proper Spring Security proxies/interceptors?
- Do repositories enforce tenant-scoped queries with negative tests?
- Do workers/exports/batches share this policy or require a separate decision?
- Do DTOs strip out-of-purpose fields?
- Do caches and search indexes preserve tenant scope?
- Are denied accesses audited and monitored?

Code snippets illustrate only one implementation detail. An architecture decision cannot be proven by a code snippet alone; require code reviews, integration tests, configuration checks, and runtime evidence.

## 31. YAML ADR Template for Automated Governance

The template below illustrates data structure for a decision record. It is neither module metadata nor a mandatory tool schema:

~~~yaml
adr:
  id: ADR-024
  title: "Tenant data isolation model"
  status: accepted_with_conditions
  date: "2026-11-28"
  owners:
    proposer: "Solution Architecture"
    decision_owner: "Platform Architecture Board"
    implementation_owner: "Invoice Service Team"
    risk_owner: "Customer Data Risk Owner"
  context:
    system: "invoice-saas"
    scope:
      - invoice-api
      - invoice-database
      - export-worker
      - analytics-pipeline
    constraints:
      - "Support standard SaaS tier"
      - "Meet approved tenant isolation requirements"
  drivers:
    - id: D1
      name: "Cross-tenant confidentiality"
      priority: mandatory
    - id: D2
      name: "Operational scalability"
      priority: high
    - id: D3
      name: "Tenant-level recovery"
      priority: high
  options:
    - id: A
      name: "Shared database and schema"
      disposition: selected
    - id: B
      name: "Shared database with separate schemas"
      disposition: rejected
      rationale: "Migration and routing complexity for current scale"
    - id: C
      name: "Database per tenant"
      disposition: deferred_for_dedicated_tier
  decision:
    option: A
    rationale: "Meets current drivers if listed controls are verified"
    conditions:
      - "Tenant context is server-verified"
      - "API, worker, export and analytics have negative tests"
      - "Backup and deletion flows are verified"
  security:
    threat_model_ref: "restricted://architecture/threat-model"
    requirements:
      - SAR-TEN-01
      - SAR-TEN-02
      - SAR-TEN-03
      - SAR-TEN-04
      - SAR-TEN-05
      - SAR-TEN-06
  consequences:
    positive:
      - "Lower initial operational overhead"
    negative:
      - "Shared database remains a common failure domain"
  verification:
    tests:
      - "cross_tenant_api_negative"
      - "forged_job_tenant_negative"
      - "export_download_authorization"
      - "analytics_field_allowlist"
      - "backup_restore_and_deletion"
    evidence_state: pending
  assumptions:
    - "Current tenant count and workload remain within tested capacity"
  reassessment_triggers:
    - "cross_tenant_incident"
    - "new_customer_isolation_requirement"
    - "data_classification_change"
    - "platform_migration"
~~~

Real records add approval trails, decision history, genuine evidence IDs, versions, governed links, deadlines, and status transitions. Never store secrets, private keys, or real personal data in ADRs.

## 32. Governance: Who Proposes, Decides, and Accepts Risk?

| Role | Responsibility |
| --- | --- |
| **Decision proposer** | Frame problem, context, options, and initial evidence. |
| **Solution/system architect** | Coordinate options, dependencies, views, and trade-offs. |
| **Security architect** | Analyze threats, requirements, security controls, and residual risk. |
| **Data/privacy owner** | Review data purpose, classification, flows, retention, and privacy obligations. |
| **Platform/operations owner** | Assess operability, availability, recovery, monitoring, and capacity. |
| **Product/business owner** | Prioritize business drivers and accept business impacts within authority. |
| **Architecture board/reviewer** | Review consistency, standards, cross-system impact, and decision quality. |
| **Independent assurance** | Evaluate evidence, testability, and control effectiveness. |
| **Risk owner** | Decide residual risks/exceptions within authority. |
| **Implementation owner** | Implement decision, update artifacts, and demonstrate results. |

### Illustrative RACI

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed.

| Activity | Proposer/Architect | Security | Data/Privacy | Operations | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define context/options | **A/R** | C | C | C | I |
| Threat/risk analysis | R | **A/R** | C | C | I |
| Privacy/data flow impact | C | C | **A/R** | C | I |
| Operability/DR assessment | C | C | I | **A/R** | I |
| Decision approval per governance | R | C | C | C | **A** |
| Implement and verify | C | C | C | **A/R** | I |
| Residual risk acceptance | C | C | C | C | **A/R** |

Adapt RACI to organizational reality. Proposers present rationale, yet do not automatically hold authority to approve exceptions or accept risk beyond their remit.

## 33. Decision Debt and Managing Aging Decisions

**Decision debt** accumulates when critical decisions go unrecorded, assumptions expire, or implementations drift away from original rationale.

### Warning signs

- Multiple services implement the same concern inconsistently.
- Teams do not know why the current vendor, protocol, or identity model was picked.
- ADRs say one thing while production configs do another.
- Nobody owns keys, certificates, trust boundaries, or exceptions.
- Migration/exit plans are no longer viable.
- Incidents recur because stale assumptions went unchecked.
- Decision records lack links to code, configs, and tests.

### Reducing decision debt

1. Maintain an ADR index by system/domain and status.
2. Link ADRs to architecture diagrams, repos, deployments, and controls.
3. Periodically review high-risk decisions or fast-changing dependencies.
4. Mark old records `Superseded`/`Deprecated` and link replacements.
5. Check implementation drift and active assumptions.
6. Remediate decisions no longer meeting requirements.

ADRs need not become twenty-page essays. **Rationale quality and traceability** matter far more than length.

## 34. Continuous Architecture Decision Assurance

Decisions require reassessment when context, threats, or assumptions shift.

~~~mermaid
flowchart TD
    A["Accepted ADR + requirements + assumptions"] --> B["Implementation and runtime"]
    B --> C["Tests, telemetry, incidents and cost signals"]
    C --> D{"Assumptions and drivers still valid?"}
    D -- "Yes" --> E["Retain decision with fresh evidence"]
    E --> C
    D -- "No" --> F["Open reassessment / new ADR"]
    F --> G["Compare current and new options"]
    G --> H["Supersede, retain or rollback decision"]
    H --> I["Migrate controls and update evidence"]
    I --> A
~~~

### Triggers to watch

- Changes in business scale, workloads, tenant count, or data classification.
- New user groups, identity providers, vendors, regions, or data recipients.
- Threats or vulnerabilities invalidating decision assumptions.
- Incidents, audit findings, or test failures.
- Changes in keys/crypto protocols, network topology, or cloud platforms.
- Providers deprecating services/APIs, altering contracts, or changing regional availability.
- Cost/latency/capacity crossing thresholds used when choosing.
- Changes in RTO/RPO, compliance obligations, or customer contracts.
- An assumption turns false or evidence can no longer be collected.

### Metrics that can trigger reassessment

- Error rates, latency, queue lag, capacity, and recovery time.
- Cross-tenant denial anomalies or privileged accesses.
- Cost per tenant, ops cost, and vendor egress.
- Key/certificate rotation failures.
- Open findings and exception age.
- Data flow/consumer drift.
- Dependency vulnerabilities and supply-chain incidents.

### Fitness functions for decisions

Checks can be automated to forbid unapproved public storage, ban wildcard admin roles on workloads, require owners on data flows, or link production deployments to ADRs. Still, fitness functions cannot replace humans weighing **trade-offs and threat models**.

## 35. Architecture Decisions and Residual Risk

A decision may lower risk while leaving portions that cannot be eliminated completely.

### Track separately

- **Inherent/current risk:** contextual risk before or outside controls per organizational methodology.
- **Current residual risk:** remaining risk with actually operating controls.
- **Target residual risk:** projected level after controls/mitigations are implemented and retested.
- **Accepted risk:** risk accepted by authorized authority within explicit scope and duration.

### An acceptance record needs

1. Decision/requirement and risk scenario.
2. Affected assets, flows, environments, and tenants.
3. Existing controls backed by evidence.
4. Rationale why immediate resolution isn’t feasible and options evaluated.
5. Compensating controls, owner, and verification method.
6. Risk owner, approval, and expiry/review date.
7. Triggers revoking acceptance.
8. Retest criteria and target state.

Risk acceptance **does not erase mandatory requirements**. Legal, contractual, or mandatory baseline obligations require formal governance handling and appropriate counsel.

## 36. Anti-Patterns in Making Architecture Decisions

| Anti-pattern | Consequence | Better practice |
| --- | --- | --- |
| **HiPPO decision** – deciding by highest-paid person’s opinion. | Ignores evidence and risk. | Record drivers, options, rationale, and evidence-based reviews. |
| **Technology-first** – picking products before understanding the problem. | Tech fails to satisfy true requirements. | Start from context and quality attributes. |
| **One-option ADR** – recording only the chosen option. | Hides trade-offs and alternatives. | Record realistic options and rejection reasons. |
| **Security theater** – naming controls without identifying threats. | False sense of security. | Map threat → requirement → control → test. |
| **Unbounded exception** – accepting risk with no expiry. | Risk lingers indefinitely. | Scope, owner, expiry, review triggers. |
| **Architecture by diagram only** | Diagrams diverge from runtime. | Reconcile code, IaC, config, and telemetry. |
| **Score manipulation** | Weights/scores tweaked to justify pre-picked choice. | Lock rubrics upfront and preserve evidence. |
| **No rejected alternatives** | Endless re-debates and forgotten constraints. | Save rationale and reassessment triggers. |
| **ADR as approval stamp** | Signatures mistaken for deployed controls. | Separate decision acceptance from implementation verification. |
| **Big design up front** | Delays learning and locks in rigid choices. | Prototypes/time-boxed experiments and timely decisions. |
| **No owner** | Nobody maintains controls/assumptions. | Assign decision, implementation, and risk owners. |
| **No superseding record** | History lost, rationale untraceable. | Issue new ADR, link, and retain prior decision. |
| **Ignoring operational capacity** | Pretty design on paper fails in ops. | Review skills, on-call, automation, runbooks, and cost. |
| **Averaging away critical risk** | Severe flaw masked by good scores elsewhere. | Enforce mandatory gates and risk-based decisions. |

## 37. Checklist Before Accepting an Architecture Decision

1. **Problem:** is the problem and why it needs deciding now clear?
2. **Context:** are systems, actors, data, flows, constraints, and dependencies described?
3. **Drivers:** are security, privacy, availability, performance, cost, and operability prioritized?
4. **Threats:** were attacker capabilities, trust boundaries, and abuse cases analyzed?
5. **Requirements:** do goals have testable criteria, owners, and traceability?
6. **Options:** are viable choices, rejected options, and baseline/no-change covered?
7. **Fair comparison:** are options evaluated under identical drivers and evidence?
8. **Trade-offs:** are consequences, blast radius, migration, lock-in, and ops burden clear?
9. **Reversibility:** are rollbacks, exports, exit strategies, and decision timing suitable?
10. **Controls:** does every major risk have controls, owners, and failure behavior?
11. **Verification:** are positive/negative/failure tests and evidence plans defined?
12. **Governance:** do proposer, reviewer, approver, and risk owner hold proper authority?
13. **Assumptions:** do unverified assumptions have owners and deadlines?
14. **Residual risk:** are current, target, and accepted risks separated?
15. **Implementation:** are release links, migration plans, and runtime checks planned?
16. **Lifecycle:** does the ADR specify status, references, superseding links, and reassessment triggers?

## 38. Scenario Exercises and Solution Guidance

### Exercise A — Picking a database from a single benchmark

A team picks Database X because an internal benchmark ran 30% faster, without assessing backups, tenant isolation, data exports, or operational skill.

**Guidance:** Add workload profiles, consistency, data classification, isolation threat modeling, backup/restore, key management, migrations, and operator skills. Benchmarks must be reproducible on near-production workloads; never let one number override multi-driver analysis.

### Exercise B — Picking shared schema to cut costs

A SaaS shares one table with a tenant identifier. No tests exist for workers, caches, or exports.

**Guidance:** Document cost rationale while analyzing blast radius; derive tenant context server-side, scope API/repository/workers, cover caches/search/exports, apply DB policies where helpful, and add negative tests. Without proving isolation requirements, the option lacks basis for acceptance.

### Exercise C — Using a service mesh for all authorization

The team believes mTLS in the mesh means Service A can call Service B and read any data.

**Guidance:** mTLS authenticates workloads/channels under trust configuration; business and tenant/resource authorization remain necessary. The ADR must separate network identity from permissions and check service policies, app authz, and failure modes.

### Exercise D — Picking a vendor with no exit plan

A managed service stores data and keys in a proprietary format. The team picks it for fast launch without checking exports, migrations, or key portability.

**Guidance:** Assess lock-in, data exports, formats/versions, key ownership, recovery, contracts, regions, and termination. Prototype export/restore and exit strategies before loading critical data.

### Exercise E — ADR marked accepted without tests

The architecture board approved an ADR requiring authorization on all downloads, yet the release ships without negative tests.

**Guidance:** Decision accepted does not mean implementation verified. Maintain conditional/pending-evidence status; finish controls, test wrong principal/tenant/expired links, and reconcile runtime before claiming assurance.

### Exercise F — Rejected option never recorded

A year later, another team proposes database-per-tenant unaware it was previously rejected due to backup cost and quotas.

**Guidance:** ADRs must record rejected options, rationale, evidence, and review triggers. Current conditions may have shifted; do not reject an option blindly solely because of an old decision.

### Exercise G — Indefinite risk acceptance

A legacy service uses internal HTTP. A risk owner signs acceptance with no compensating controls, technical owner, or review date.

**Guidance:** Acceptance is incomplete. Identify data/threats/segments, evaluate TLS or substitute controls, set scope and expiry, monitoring, owner, migration plan, and retests. If mandatory obligations forbid exceptions, escalate.

### Exercise H — Scorecard masking a critical failure

An option scores a high average yet fails approved data recovery requirements.

**Guidance:** Mandatory requirements act as gates and cannot be traded off for cost/performance. Disqualify the option or redesign additions; accept exceptions only with proper authority and zero violation of mandatory obligations.

### Exercise I — Context shifted while old ADR stays active

An ADR picked a shared database for 50 tenants. The platform now serves 5,000 tenants and enterprise clients request dedicated regions.

**Guidance:** Decision drivers and assumptions have changed. Trigger reassessment, measure capacity/cost/isolation, examine tiering or migration, write a new ADR, and link the old one.

### Exercise J — Event-driven chosen without a DLQ owner

An ADR describes brokers and workers, yet specifies nobody to replay/purge dead-letter messages containing customer data.

**Guidance:** The decision is incomplete on operability, data lifecycle, and authorization. Assign owner, purpose, ACLs, retention, replay approvals, idempotency, auditing, redaction, and deletion evidence.

## Conclusion

An **architecture decision** is a deliberate choice among architectural options grounded in context, goals, constraints, threats, and trade-offs. A quality decision captures **problem, drivers, options, rationale, consequences, security/privacy impact, owners, controls, verification, residual risk, and reassessment triggers**. ADRs preserve history and reasoning so others can understand, inspect, and replace decisions as conditions evolve. In **SECURITY_SECURITY_ASSURANCE**, a decision’s value lies in tying architectural choices to security requirements, controls, tests, and evidence; an accepted ADR alone does not prove implementation succeeded. **Conclude a decision is assured only when the chosen option is verified within clear scope and period, assumptions are governed, and residual risks have accountable owners**.
