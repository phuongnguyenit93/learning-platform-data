# Threats in Security Risk Management

## 1. What Is a Threat and Why Must It Be Identified?

A **threat** is any circumstance, event, or actor with the **potential to adversely impact** the assets, operations, or security objectives of a system. Threats can originate from intentional actions such as account theft, unintentional errors such as sending data to the wrong recipient, or physical events such as power outages and natural disasters. In information security, consequences can affect:

- **Confidentiality:** data reaches only authorized entities.
- **Integrity:** data and operations are not altered, forged, or corrupted without authorization.
- **Availability:** services and data can be used when needed.
- **Additional objectives:** authenticity, traceability, accountability, privacy, and resilience.

Threats are a central component of **risk management**. Without knowing what could happen and which assets could be affected, an organization struggles to select the right security controls, design tests, or determine what evidence must be collected.

In the **SECURITY_SECURITY_ASSURANCE** module, threat identification is not merely about listing "types of attacks." Results must connect **asset → threat scenario → risk → security requirement → control → test/audit evidence → remediation** to demonstrate how well security objectives are met across development and operations.

> A threat **does not mean** an incident has occurred, a software bug exists, or a risk is confirmed. It is a source or situation with **potential to cause harm**. Risk levels are assessed only after evaluating occurrence conditions, weaknesses, existing controls, likelihood, and consequences in a specific context.

## 2. Distinguishing Threat, Vulnerability, Risk, and Incident

These concepts frequently appear together but serve distinct roles:

| Concept | Meaning | Example with an Order Management API |
| --- | --- | --- |
| **Asset** | Data, system, process, or capability to protect | Customer orders and customer information |
| **Threat source/actor** | Source creating the threat; can be human, environmental event, or system | Curious user, malicious account holder, operational error |
| **Threat event** | Event that could harm an asset | User attempts to access another user's order |
| **Threat scenario** | Contextualized description of source, behavior, conditions, and consequence | A changes order ID in URL and API returns B's data |
| **Vulnerability** | Flaw in design, implementation, configuration, or process that can be exploited | API checks login only and lacks order-level authorization |
| **Exposure / precondition** | Condition making the event feasible or increasing impact | Internet-facing endpoint; predictable IDs |
| **Risk** | Likelihood of adverse consequences when a threat acts on an asset in the current context | Exposure of customer information via cross-order access |
| **Control** | Measure reducing likelihood, reducing impact, or increasing detection | Per-order authorization check, access monitoring |
| **Incident** | Occurred event causing or threatening impact, handled per organizational criteria | Confirmed unauthorized access to order data |

For example, **the attacker** is a *threat actor*, **probing another order's ID** is a *threat event*, **missing object-level authorization** is a *vulnerability*, and **the likelihood of data exposure and its consequences** is a *risk*. When anomalous access appears in logs, the organization must investigate to determine whether it is authorized testing, suspicious activity, or an actual incident.

### 2.1. Do Threats and Vulnerabilities Always Coexist?

A threat can exist **even before a specific vulnerability is found**. For example, the threat of flooding affecting a data center exists before evaluating flood barriers, equipment placement, or backup plans. Likewise, password guessing is a threat even if a service already has MFA and anomalous login detection.

A vulnerability creates significant risk only with an **appropriate exposure context and harm scenario**. For instance, a component with a flaw that is unreachable on any feasible attack path may pose lower risk than a component directly processing sensitive data from the Internet.

Therefore, vulnerability scanning is a useful data source, yet it **cannot replace threat identification grounded in architecture, data, and business operations**.

## 3. Components of a Threat Scenario

A description like "A hacker attacks the system" is too generic to drive decisions. A useful **threat scenario** must answer:

1. **Asset/objective:** what needs protection, and which system or business process does it belong to?
2. **Threat source:** who or what could initiate the event? What capabilities, motives, or conditions apply?
3. **Action/event:** how is the harmful activity expected to unfold?
4. **Access path:** which endpoint, interface, account, dependency, or physical location could be used?
5. **Conditions and weaknesses:** what makes the action feasible? Which assumptions remain unverified?
6. **Existing controls:** which mechanisms prevent, detect, respond to, or mitigate consequences?
7. **Consequences:** how does it affect data, operations, customers, obligations, or reputation?
8. **Evidence:** what sources indicate likelihood, exposure scope, or control effectiveness?
9. **Accountability:** who owns the risk, who owns the control, and who executes actions?

A simple descriptive structure:

> When **[threat source]** performs **[action]** via **[access path]**, under **[weakness/precondition]**, **[asset]** may suffer **[impact]**; current **[controls]** must be verified with **[evidence]**.

Example: "An authenticated user can submit an order ID not belonging to them via the public API. If the business layer fails to check object-level permissions, the system could disclose buyer information. The development team must demonstrate that unauthorized requests are denied on the deployed version."

This phrasing points directly to **what must be tested** and **conditions for drawing conclusions**, rather than merely applying a label like "IDOR" or "High risk."

## 4. Common Categories of Threat Sources and Events

### 4.1. Classification by Source and Intent

| Category | Characteristics | Examples | Assessment Considerations |
| --- | --- | --- | --- |
| **Intentional external actors** | Deliberately seek access, sabotage, financial gain, or disruption | Credential stuffing, API exploitation, denial-of-service attacks | Assess capability, motivation, access level, defensive measures |
| **Intentional internal actors** | Authorized individuals abusing privileges | Excessive data extraction, log tampering to cover tracks | Assess privileges, monitoring, separation of duties, data controls |
| **Unintentional errors** | Human or process mistakes | Publishing public configs, sending files to wrong recipient, accidental deletion | Do not assume every incident involves an attacker |
| **Technical or dependency failures** | Component malfunctions or anomalous behavior | Database outage, expired certificate, vendor failure | Assess dependencies, redundancy, monitoring, recoverability |
| **Environmental/physical** | Events outside the software system | Power outage, fire, flooding, link cut | Assess location, deployment zone configuration, backups, continuity plans |
| **Supply chain** | Risks from third-party software, services, or vendors | Malicious package, compromised build pipeline | Assess dependency sources, CI/CD permissions, artifact verification, contract terms |

A single source can generate multiple threat events, and the same event can stem from multiple sources. For instance, corrupted data can result from an attacker, an employee's data-entry mistake, or an integration bug.

### 4.2. Classification by Affected Objective

A common review approach in application design is **STRIDE**. It serves as a checklist prompting teams to consider multiple threat classes, **not** a severity scale:

| STRIDE Category | Question to Ask | Java/API Application Example |
| --- | --- | --- |
| **S – Spoofing** | Can an actor impersonate another user or service? | Using a stolen token to gain access |
| **T – Tampering** | Can data, messages, or configs be modified without authorization? | Changing item prices in a request where the server trusts client-supplied prices |
| **R – Repudiation** | Can critical actions be performed without traceability evidence? | Refund operation lacking an audit trail |
| **I – Information disclosure** | Can sensitive data reach unauthorized parties? | Cross-account data access via URL IDs |
| **D – Denial of service** | Can a service have its resources exhausted or stop operating? | Reporting API consuming unbounded CPU |
| **E – Elevation of privilege** | Can a user gain higher privileges than granted? | Standard user calling an admin-only endpoint |

STRIDE helps teams ask systematic questions, yet teams must still evaluate **business, architectural, vendor, operational, and physical risks** that this taxonomy does not fully cover.

### 4.3. Threats Across Lifecycle Stages and Attack Surfaces

Threats do not exist solely in production applications. A system has many surfaces to inspect:

- **Design and requirements:** missing data classification, confused trust boundaries, overlooked abuse cases.
- **Source code and dependencies:** coding bugs, libraries containing malicious components, secrets leaked in repositories.
- **CI/CD:** compromised build accounts, tampered artifacts, pipelines lacking permission checks.
- **Deployment:** public cloud configurations, overly broad service permissions, secrets injected via unprotected environment variables.
- **Applications and APIs:** authentication, authorization, input handling, error handling, rate limiting, business workflows.
- **Operations:** missing logs, missing alerts, backup failures, lost connectivity to dependent services.
- **Vendors and third parties:** SLA changes, dependency outages, out-of-scope data transfers.
- **People and processes:** phishing, excessive privilege grants, rubber-stamped change approvals, lost devices.

A threat scenario often spans **multiple surfaces**. For example, an attacker could steal a CI token, alter a build pipeline, and push a malicious artifact to production. Scanning endpoints alone is insufficient to assess the full scenario.

## 5. Identifying Threats in Real Systems

### Step 1. Define Scope and Critical Assets

Inventory components and data requiring protection:

- Applications, services, APIs, databases, message queues, identity systems.
- Customer data, payment details, application secrets, signing keys, and logs.
- Critical business flows: login, transaction approval, refunds, data exports.
- Non-functional objectives: availability, integrity, recovery, and investigability.
- Environment scope: development, testing, production, backups, partner integrations.

**Prioritizing by assets and objectives** prevents overly long threat lists that miss what the system actually needs to protect.

### Step 2. Map Data Flows and Trust Boundaries

Identify who or what sends data to whom, where data is processed/stored, and **where trust changes**:

~~~mermaid
flowchart LR
    U["Untrusted user / client"] --> G["API Gateway"]
    G --> A["Orders API (Spring Boot)"]
    A --> DB[("Orders DB")]
    A --> Q["Message broker"]
    Q --> B["Billing worker"]
    A --> IDP["Identity Provider"]

    U -. "Token and request parameters" .-> A
    A -. "Authorized data query" .-> DB
~~~

The diagram illustrates the system. Checkpoints include client → gateway, gateway → API, API → database, API → message broker, and API → identity provider. At each boundary, ask: who is trusted, what identity is carried, is data validated, and can privileges expand?

### Step 3. Enumerate Events That Could Cause Harm

Combine multiple perspectives:

1. **Business abuse:** who benefits from breaking rules—such as reading others' orders or issuing duplicate refunds?
2. **STRIDE:** check spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege.
3. **Historical record:** incidents and near-misses recorded within the organization's scope.
4. **Test/audit findings:** do discovered weaknesses suggest harmful scenarios?
5. **Relevant threat intelligence:** tactics and techniques actively used against similar asset types, platforms, or industries.
6. **Errors and dependencies:** operator mistakes, misconfigurations, service outages, physical faults, and vendors.

Threat intelligence is an input for forming hypotheses and prioritizing; evaluate its source, reliability, timeliness, and relevance. Do not assume every trending tactic on the Internet poses equal impact to your system.

### Step 4. Describe Each Scenario Specifically Enough to Verify

For each threat, document source, action, preconditions, controls, consequences, and uncertainties. Avoid single-word entries like "SQL injection," "ransomware," or "insider."

Instead:

- "Search input is concatenated directly into a data query; a crafted request can alter query semantics and retrieve out-of-scope data."
- "An operations account exposes its session key and lacks step-up verification for delete actions; an account hijacker can delete critical data."
- "The reporting service runs heavy queries without concurrency limits; repeated requests can exhaust database connections and impact other services."

Clearer descriptions make designing **security claims and test cases** much easier.

### Step 5. Review Assumptions Across Roles

A threat workshop is most effective with representatives from application engineering, architecture, security, operations, and business ownership. For example:

- Developers understand input processing paths and authorization logic.
- Operations knows live configurations, dependencies, and log sources.
- Business owners know which operations cause financial loss or breach commitments.
- Security understands attack techniques, blind spots, and testing methods.
- Risk owners decide which consequences are critical.

If disagreements arise over exploit conditions, record **assumptions and required evidence** rather than promoting speculation into fact.

### Step 6. Update When the System Changes

The threat list must be revisited when adding APIs, changing permission policies, opening integrations, deploying new regions, updating key libraries, changing vendors, experiencing incidents, or receiving evidence of new threats. Threat identification must accompany the **development and operations lifecycle**, rather than occurring once before release day.

## 6. From Threat to Risk Assessment

A threat alone does not create a **risk level**. Assessment must examine the specific scenario across these factors:

- **Likelihood:** can the threat source reach the asset, what skills/resources are required, do preconditions exist, and are preventive/detective controls effective?
- **Impact:** what data can be exposed/altered/deleted; scale of affected users; operational, financial, legal, or reputational damage?
- **Exposure and uncertainty:** how many endpoints, accounts, and environments are involved; what evidence remains unverified?
- **Control effectiveness:** extent to which existing measures reduce likelihood or consequences.

Qualitative estimates such as **Low / Medium / High / Very High** may be used if the organization defines criteria. The example matrix below is strictly an **illustrative model**, not a mandatory assessment standard:

| Likelihood \ Impact | Low | Medium | High |
| --- | --- | --- | --- |
| **Low** | Low | Low | Medium |
| **Medium** | Low | Medium | High |
| **High** | Medium | High | High |

**Critical warning:** a matrix does not automatically turn uncertain data into objective numbers. Teams must document the basis for likelihood and impact levels, assumptions, confidence, and organizational escalation criteria. Severe risks may require deeper modeling, quantitative scenarios, or expert evaluation.

### 6.1. Inherent Risk and Residual Risk

- **Inherent risk** is generally the risk level of a scenario before considering the specific controls under evaluation, per organizational methodology.
- **Residual risk** is the risk level after accounting for actual controls and treatment measures.

For example, an API handling sensitive data may face high data-exposure risk without authorization checks. After applying object-level authorization, regression tests, and monitoring, risk may decrease; however, conclusions must rest strictly on **evidence of the design and operation** of those controls.

Do not subtract an arbitrary number of points from inherent risk to claim low residual risk. In particular, if control evidence is missing or stale, explicitly report the **confidence level of the residual risk conclusion**.

### 6.2. Threat, Risk, and Remediation Priority

A vulnerability with a high technical score does not always pose the greatest business risk; conversely, a business logic flaw unflagged by scanners can still expose vast amounts of data. When prioritizing, combine **contextual exploitability, asset impact, exposure scope, detectability, and active controls**.

Final decisions on **accepting residual risk** belong to the risk owner or authorized governance authority. Control owners and security teams supply evidence, technical evaluations, and options; they do not automatically hold authority to accept every risk.

## 7. End-to-End Example: Cross-Account Access Threat in a Java/Spring Boot API

Suppose an order service exposes an API:

~~~http
GET /api/orders/841
Authorization: Bearer <user-A-token>
~~~

User A holds a valid account, while order 841 belongs to user B.

### 7.1. Threat Scenario

| Component | Illustrative Content |
| --- | --- |
| Asset | Order, recipient name, shipping address, and related business data |
| Threat source | External user with a valid account lacking permission on order 841 |
| Threat event | Modifying the ID in the URL to access someone else's object |
| Preconditions | Endpoint permits lookup by ID; need to verify how the application enforces authorization |
| Potential vulnerability | Checks login only; fails to bind record to subject identity/permissions |
| Impact | Disclosure of order data, affecting confidentiality and data protection obligations |
| Proposed control | Authorization at business/data layer, deny by default if unauthorized |
| Required evidence | Authorization flow review, A/B tests, delegated role tests, release-build results |
| Owners | Orders API control owner; product risk owner accountable for residual risk treatment |

If user A tries the query and the API actually returns B's content, that is a **finding requiring verification and remediation**, not merely a threat hypothesis. If untested, the team must not present the scenario as a confirmed incident.

### 7.2. Corresponding Control Design

One data-layer enforcement approach is querying simultaneously by **order ID and a trusted customer ID obtained from the authentication context**, such as:

~~~java
@Service
public class OrderQueryService {
    private final OrderRepository repository;
    private final CurrentCustomer currentCustomer;

    public OrderQueryService(OrderRepository repository,
                             CurrentCustomer currentCustomer) {
        this.repository = repository;
        this.currentCustomer = currentCustomer;
    }

    @Transactional(readOnly = true)
    public OrderView findOrder(long orderId) {
        long customerId = currentCustomer.customerId();

        return repository.findByIdAndCustomerId(orderId, customerId)
                .map(OrderView::from)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
~~~

This snippet is a **design illustration**, not a standalone runnable program. `OrderRepository`, `CurrentCustomer`, and `OrderView` must be properly defined. Obtaining `customerId` must rely on a verified, trusted authenticated identity rather than a client-supplied ID. Administrative authorization policies or legitimate delegation must be handled separately; returning 403 versus 404 must align with API contracts and non-disclosure requirements.

The control aims to **prevent unauthorized reads**. If the API also has listing endpoints, file exports, batch jobs, or internal flows accessing the same data, those paths must also be reviewed; protecting a single endpoint does not prove the entire system is secure.

### 7.3. Test Matrix Turning Threats into Evidence

| Test | Precondition | Expected Outcome |
| --- | --- | --- |
| User A reads A's order | A authenticated, order owned by A | Returns data per permissions |
| A reads B's order | A authenticated, B owns order | Denied and returns no data from B's order |
| Request without token | Unauthenticated | Denied per authentication mechanism |
| User with revoked privileges | Permissions updated per policy | Denies access outside current privileges |
| Non-existent object | Syntactically valid ID | Discloses no data |
| Authorized delegated role | Explicit access grant policy | Accesses strictly within delegated scope |
| New endpoint using order data | New API added | Consistent authorization check with corresponding tests |

A denied result for "A reads B's order" provides evidence **within the tested scenario**. Do not generalize that all other leakage paths have been eliminated.

### 7.4. Threat Record for Tracking

A **hypothetical** YAML template illustrating how to store a threat scenario and link evidence:

~~~yaml
threat_id: "THR-ORDERS-DEMO-003"
title: "Cross-order access via ID manipulation"
asset: "Orders and customer information"
threat_source: "Authenticated but unauthorized user"
threat_event: "Requesting access to another user's ID"
entry_point: "GET /api/orders/{orderId}"
preconditions:
  - "Endpoint allows lookup by ID"
  - "Object-level authorization must be verified"
potential_impact:
  - "Order information disclosure"
  - "Impact on data confidentiality"
control_id: "AUTHZ-ORDER-DEMO"
security_claim: "Only return order when subject has permission"
required_evidence:
  - "Object-level authorization review"
  - "User A and User B integration tests"
  - "Results on released version"
evidence_status: "UNVERIFIED"
risk_owner: "Orders Product Owner"
control_owner: "Orders API Access Control Lead"
next_action: "Run tests and assess residual risk"
~~~

The **UNVERIFIED** status intentionally serves as a reminder that this is not yet an assurance conclusion. Real records require timestamps, environments, versions, execution result links, reviewers, and treatment decisions within authority.

## 8. Turning Threats into Requirements, Controls, and Evidence

A useful threat must lead to verifiable activities. Typical traceability chain:

~~~mermaid
flowchart TD
    A["Assets and security objectives"] --> B["Threat source + event + precondition"]
    B --> C["Risk scenario and consequences"]
    C --> D["Verifiable security requirement"]
    D --> E["Security control design and implementation"]
    E --> F["Evidence: reviews, tests, audits, monitoring"]
    F --> G{"Does control meet claim?"}
    G -- "Insufficient evidence" --> H["Supplement assessment"]
    H --> F
    G -- "Does not meet" --> I["Finding, remediation, retest"]
    I --> E
    G -- "Meets within scope" --> J["Assurance conclusion and residual risk assessment"]
    J --> K["Monitor changes, new threats, operations"]
    K --> B
~~~

A practical mapping table:

| Threat | Security Requirement | Control | Assurance Evidence |
| --- | --- | --- | --- |
| Accessing another user's order | Every object read must verify actual permissions | Object-level authorization | A/B negative tests, design and data-query reviews |
| Exposing access secrets in source code | Secrets must not appear in public repos/artifacts | Secrets manager, issuance/revocation process | Secret scanning, config review, secret permission checks |
| Tampering with CI build artifacts | Only authorized builds and verified artifacts deploy | Pipeline permissions, branch protection, artifact verification | Pipeline logs, build provenance, deploy permission checks |
| Reporting API exploited for resource exhaustion | Enforce resource limits and fault tolerance per service SLA | Rate limiting, queues, timeouts, quotas | Abuse-scenario load tests, telemetry, and alerts |
| Deployment region failure | Service meets approved recovery objectives | Backups, redundancy, recovery runbooks | Restore/failover drill results in real scope |

**Assurance does not stop at verifying a control exists.** Evidence must support both **design effectiveness** (design fits the threat) and **operating effectiveness** (control actually operates as expected). Audits or certifications provide confidence only within the evaluated scope and timeframe.

## 9. Stakeholders Responsible for Threats

| Role | Responsibilities |
| --- | --- |
| **Business/system owner** | Describes assets, critical business flows, potential consequences |
| **Risk owner** | Accountable for treatment plans and residual risk decisions within authority |
| **Security analyst / architect** | Supports threat identification, attack path evaluation, requirements and control design |
| **Control owner** | Ensures controls are designed, implemented, operated, evidenced, and remediated upon drift |
| **Developer / SRE / operations** | Implements and operates measures, produces logs and test results |
| **Test / assurance / audit** | Verifies security claims with appropriate evidence, reports limitations and findings |
| **Security council or executives** | Coordinates priorities, resources, exceptions, or escalations crossing team boundaries |

Roles may overlap, but **decision-makers, implementers, and verifiers** must be distinct. Specifically, control implementers should not independently certify high-risk controls without appropriate review mechanisms.

## 10. What Roles Do Threat Intelligence and Monitoring Play?

**Threat intelligence** is analyzed information regarding relevant threat sources, methods, techniques, and context. It helps:

- Prioritize threat scenarios showing signs of appearing in relevant environments.
- Uncover attack techniques or paths omitted during design.
- Update test cases, alerts, and likelihood assumptions.
- Combine signals from internal incidents, vendors, operational activity, and reliable advisories.

However, **IOCs, threat group names, or a single advisory** do not prove a system is being exploited. Validate applicability, freshness, reliability, and relevance to actual assets.

**Monitoring** helps observe whether threats manifest as suspicious behavior—such as spikes in denied requests, repeated auth failures, or anomalous config changes. Monitoring also supplies operational evidence for security assurance, yet a **period without alerts does not prove all threats are eliminated**: alert rules, coverage, and log quality must also be evaluated.

### 10.1. Tracking and Updating the Threat Register

For each threat scenario, an organization should record:

- ID, description, assets, and accountable owner.
- Identification source and timestamp.
- Scenario, conditions, threat event, expected consequences.
- Risk ID, assumptions, and assessment confidence.
- Associated controls, owners, and valid evidence.
- Open findings or exceptions.
- Reassessment triggers: architecture changes, control changes, incidents, data shifts, or credible threat intelligence.
- Latest conclusion and approver of the risk treatment decision.

If a threat is deemed "not applicable," document the **reason and basis** (e.g., component absent in verified architecture) rather than simply deleting it from the list.

## 11. Common Mistakes When Managing Threats

### 11.1. Listing Only Attack Technique Names

A list of "XSS, SQL injection, brute force" fails to identify affected assets, exposure points, exploit conditions, or consequences. **Fix:** write contextual threat scenarios tied to verification requirements.

### 11.2. Treating Threats as Actual Incidents

A potential attack does not mean an attack occurred. **Fix:** distinguish hypotheses, confirmed findings, observed events, and classified incidents.

### 11.3. Confusing Vulnerability Severity with System Risk

A vulnerability's technical score is an input, not a substitute for exposure, consequences, and control effectiveness. **Fix:** evaluate in product context and document prioritization rationale.

### 11.4. Considering Only Intentional Attackers

Misconfigurations, operational errors, dependencies, and natural disasters can also compromise confidentiality, integrity, or availability. **Fix:** review multiple threat source categories and failure modes.

### 11.5. Relying Solely on External Threat Intelligence

Prominent Internet threat lists may not reflect product specifics, and business abuse scenarios may go unmentioned. **Fix:** combine data flows, product knowledge, internal insights, testing, and external sources.

### 11.6. Listing Controls Without Checking Evidence

Having MFA, a WAF, or a security framework does not automatically prove a threat is adequately controlled. **Fix:** verify controls against specific security claims, relevant scope, and current versions.

### 11.7. Failing to Reassess When the System Changes

A new API, role, library, or cloud permission can alter access paths and risk levels. **Fix:** define threat scenario update triggers across change management and operations.

## 12. Threat Identification Checklist for a Service

Before concluding a threat review cycle, check:

- [ ] Assets, data, functions, and security objectives are identified.
- [ ] Data flows and key trust boundaries are documented.
- [ ] External actors, insiders, unintentional errors, dependencies, and environmental threats are considered.
- [ ] Threat scenarios clearly specify source, action, conditions, and consequences.
- [ ] Unverified assumptions or weaknesses are documented separately.
- [ ] Threat scenarios are linked to risks and accountable owners.
- [ ] Security requirements and related controls have verifiable criteria.
- [ ] Test/review/audit evidence matches the exact system and version.
- [ ] Findings have action owners, deadlines, verification methods, and escalation paths.
- [ ] Update triggers exist for changes in architecture, roles, dependencies, or incidents.
- [ ] Residual risk conclusions state limitations and approval authority.

Checklists help structure work but **do not replace** deep assessments when handling sensitive data, critical transactions, or high safety requirements.

## 13. Self-Check Questions

1. In the scenario where user A reads B's order, what are the threat event, vulnerability, risk, and security control?
2. Why can a threat exist before a specific vulnerability is discovered?
3. Describe an unintentional or environmental threat to a Java service, its consequences, and controls.
4. A dependency scan found no critical vulnerabilities. Does that prove the application has no data-exposure threat from broken authorization? Why?
5. For a public API querying by ID, what test cases would you design to prove object-level authorization controls?
6. When modifying the identity system and adding a new role, which threat scenarios should be revisited?
7. If there is no evidence that a control is operating in production, how should you phrase the residual risk conclusion?
8. Who has authority to decide on accepting residual risk, and what must the control owner provide for that decision?

## 14. Key Takeaways

A **threat** is a source, circumstance, or event **with the potential to harm** assets and security objectives; threats **differ from** vulnerabilities, risks, and incidents. Threat management delivers value when teams articulate **specific scenarios in system context**, identify preconditions and consequences, select suitable security controls, and gather **verifiable evidence**. In a **continuous security assurance** program, threat scenarios must evolve alongside architectural, deployment, operational, and intelligence changes—enabling transparent, accountable risk decisions.
