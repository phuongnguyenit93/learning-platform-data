# Confidentiality, Integrity, Availability, and Assets to Protect

> **Chapter:** Information Security  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to programs, operating systems, networks, databases, and real-world problems.

Suppose an online retail system is operating: customers sign in, browse products, and place orders; the application stores orders in a database, communicates with a payment system, sends notifications, and creates backups. When asking **"Is the system secure?"**, the answer cannot merely be "the website uses HTTPS" or "it has passwords." We must ask specifically:

- **Confidentiality:** can one customer view another customer's orders or payment details?
- **Integrity:** can order amounts, quantities, and owners be altered outside business rules?
- **Availability:** can legitimate users place orders when needed, even if a server or network link fails?

These three properties are commonly called the **CIA triad** (*Confidentiality–Integrity–Availability*). They are **protection goals**, not three software products and not three mechanisms that are always independent. To apply them, one must first identify **which assets need protection, who is allowed to do what, what could cause harm, and what level of damage is acceptable**.

~~~text
                      INFORMATION SECURITY
                               |
               +---------------+---------------+
               |               |               |
        CONFIDENTIALITY    INTEGRITY      AVAILABILITY
          No disclosure   No improper    Usable when
         to wrong party   or invalid      needed
            or scope       changes
               |               |               |
               +---------------+---------------+
                               |
                        SPECIFIC ASSETS
                  Data · Accounts · Services
                  Infrastructure · Keys · Source code ...
                               |
                       RISKS AND CONTROLS
                  Prevent · Detect · Respond
~~~

**Learning objectives.** After this lesson, learners can explain CIA in terms of a **specific asset and context**; distinguish assets, threats, vulnerabilities, events, impacts, and risks; identify asset owners, data lifecycles, trust boundaries, and access permissions; select preventive–detective–recovery controls; relate CIA to operating systems, networks, APIs, databases, backups, and program correctness; and finally evaluate a system through examples, exercises, and scenario questions.

## 1. What Does Information Security Aim to Protect?

**Information security** is the protection of information and the systems that process information against actions or incidents that could compromise **confidentiality, integrity, availability**, and other required properties. It is a **continuous risk management** activity, not a binary state of "completely secure" or "insecure."

An asset may be data, a service, hardware, administrative privileges, cryptographic secrets, business algorithms, documentation, reputation, or the ability to continue operating. Protecting assets must be based on **value and impact when harmed**, not merely the purchase price of equipment.

### 1.1. Example: An Order Record

An order record might contain:

~~~json
{
  "order_id": "o-210",
  "customer_id": "u-42",
  "items": [{"sku": "book-7", "quantity": 2}],
  "total_minor_units": 250000,
  "currency": "VND",
  "status": "PAID"
}
~~~

In this hypothetical example, **currency units are defined as the smallest unit the application standardizes for VND**. Field names and values are for educational use only and do not reflect real data.

| Property | Example Violation | Consequence |
|---|---|---|
| **Confidentiality** | User A reads User B's order | Exposure of purchase/identity information |
| **Integrity** | `total_minor_units` is altered outside the workflow | Incorrect billing, broken reconciliation |
| **Availability** | Ordering system goes down during peak hours | Users cannot create or look up orders |

Key point: **the same asset** may require protecting **all three properties**, but with different priorities depending on the time and business activity.

### 1.2. CIA Is the Goal; Mechanisms Are the Means

For example, **TLS** can provide transport security between two endpoints under appropriate configuration and authentication; **access control** governs who reads/modifies; **transactions** help preserve data invariants; **replication and backups** support service continuity or recovery. Yet no single mechanism automatically guarantees all of CIA across every layer.

~~~text
GOAL                     SOME CONTROLS
Confidentiality     ←    access control, encryption, secret management
Integrity           ←    validation, transactions, signatures/MAC, audit
Availability        ←    redundancy, load limiting, backups, recovery
~~~

Controls can support **multiple properties simultaneously**, and sometimes improving one property increases cost or affects another.

### 1.3. Not Every Risk Comes from an Attacker

CIA violations can originate from:

- An employee accidentally sending a file containing customer data.
- A program bug overwriting records.
- A failing disk or storage volume error.
- A network misconfiguration making a service unreachable.
- Natural disasters, power outages, or vendor incidents.
- A malicious actor exploiting a vulnerability.

Information security must consider **both unintentional errors and intentional actions**, not only defending against malware.

## 2. Confidentiality: Information Reaches Only Authorized Subjects

**Confidentiality** means information is not disclosed to **unauthorized people, processes, systems, or scopes**. Defining "authorized" must be based on **policy and context**, not merely "logged in."

### 2.1. Authentication Differs from Authorization

- **Authentication:** verifying who the requesting principal is or what they have proven about their identity.
- **Authorization:** determining **which actions that principal is allowed to perform on which resources**, according to current policy.

For example, user `u-42` is validly logged in, yet **must not view** `/orders/o-999` if that order belongs to another user.

~~~text
Request: GET /orders/o-999
   |
   v
Valid session/token? -- no --> 401 or response per policy
   |
  yes
   v
Is user authorized to view this order? -- no --> appropriate denial
   |
  yes
   v
Return permitted data
~~~

Specific HTTP status codes, how to avoid leaking resource existence, and error messages depend on the API contract. **A valid token does not automatically grant permission to view every order.**

### 2.2. Data Exposure Pathways

| Pathway | Example | Protection Point |
|---|---|---|
| API | Returning another user's data due to flawed ownership checks | Resource-level authorization |
| Database | App account granted unnecessary read access to all sensitive tables | Least-privilege DB permissions |
| Logs | Printing tokens, passwords, or payloads containing PII | Redaction and logging policy |
| Backups | Unencrypted backup exposed publicly | Access protection / encryption keys |
| Network | Sending plaintext over an untrusted link | TLS / secure transport |
| Cache | Shared cache mistakenly serving personal responses | Cache keys and no-store/private per policy |
| UI/Reports | Staff viewing data outside their duties | Role, purpose, audit |
| Endpoints | Lost laptop with unprotected disk | Device encryption and access management |

### 2.3. Minimizing Disclosed Data

If an order list page only needs `order_id`, `created_at`, and `status`, the API should not return **address, phone number, notes, and payment details** just because the frontend currently hides them.

**Transmitting and storing less data** reduces both leak impact and the complexity of controls.

### 2.4. Confidentiality Is Not Synonymous with "Data Is Encrypted"

Data encrypted in transit can still be:

- Exposed at the endpoint after decryption.
- Printed in debug logs.
- Accessed via a stolen token.
- Returned to the wrong user due to broken authorization.
- Read from a backup lacking equivalent protection.

Encryption is **one control**, not a replacement for the entire access boundary and data lifecycle.

## 3. Integrity: Data and Behavior Are Not Altered Unauthorizedly or Corrupted

**Integrity** does not mean data **never changes**. It means changes only occur **according to valid rules**, and results are not unauthorizedly modified, corrupted, or stripped of meaning.

An order record transitioning from `PENDING` to `PAID` can be a **valid change** after payment confirmation. Changing from `PAID` to `CANCELLED` without following the refund workflow may violate a business invariant.

### 3.1. Data Integrity and Business Integrity

**Data-level integrity** may include:

- Stored/read values do not suffer bit flips or unexpected byte alterations.
- Records conform to appropriate schemas and types.
- Foreign keys, uniqueness, checksums, and versions are enforced.

**Business integrity** includes:

- Balances remain non-negative under applicable business conditions.
- Line-item totals match the invoice amount per rounding rules.
- A request with an idempotency key does not create two transactions.
- Users only modify data within their authorized scope.

A JSON string with a valid checksum can still contain **the wrong price because the program miscalculated it**. **Checksums do not verify every business rule.**

### 3.2. Integrity Violation Scenarios

~~~text
Inventory remaining = 5

Transaction A reads 5, wants to reserve 4
Transaction B reads 5, wants to reserve 3

If both accept from the same snapshot without synchronization:
  Total reserved = 7 > 5  → invariant violation
~~~

This can be a **concurrency bug** even with no attacker present. A **conditional commit point** or appropriate transaction/synchronization is required—not just frontend checks.

### 3.3. Detecting Changes Differs from Preventing Changes

A checksum can help **detect accidental transmission/storage errors**. A cryptographic hash has stronger properties under an appropriate attack model, yet **an unkeyed hash** does not prove a trusted data source: someone who modifies the data can recompute the hash if they control both the data and the hash.

To authenticate origin and protect integrity against intentional tampering, one can use a **MAC or digital signature** with protected keys and proper verification protocols. They still do not prove the content is **business-correct** if an authorized party signs erroneous data.

### 3.4. Audits Support Traceability, Not Automatic Repair

An audit log can record who changed which field, when, and under which request ID. It supports **detection, investigation, and reconciliation**. However, if logs can be arbitrarily altered by the same principal that caused the error, traceability weakens; and **having logs does not mean original data has been restored**.

## 4. Availability: Authorized Users Can Use the Service When Needed

**Availability** is the ability for an asset/service to be accessed and used **as needed, under expected conditions, and within acceptable time bounds**.

A website that still serves HTML pages while its **order-placement feature always fails** fails business availability, even if server pings and health endpoints succeed.

### 4.1. Causes of Reduced Availability

- Failures in servers, disks, or dependent services.
- Network link or DNS failures.
- Traffic spikes exceeding capacity.
- Deployment/configuration errors leaving all instances unready.
- Database locks or exhausted connection pools.
- Exhaustion of CPU/RAM/disk resources.
- A denial-of-service attack.
- Software logic bugs causing deadlocks or infinite waits.

Adding more application servers does not help on its own if **all of them depend on one failing database**.

### 4.2. SLOs and Latency

Availability needs a measurable definition. For example:

> "Within a month, at least 99.9% of valid order-creation requests receive a deterministic result within 2 seconds according to the defined measurement."

This is a **hypothetical SLO** for illustration, not a mandatory standard. One must define **the denominator, which requests count, the measurement window, network region, and outcome types**. A `500` response in 10 ms does not mean the ordering feature is available.

### 4.3. Distinguishing Availability and Durability

- **Availability:** can the service/data be used right when needed?
- **Durability:** once data has been committed under contract, does it continue to survive failures according to system guarantees?

A DB may **temporarily stop serving** while committed data remains safe on disk—availability drops, while durability may hold. Conversely, a system may respond quickly from memory yet **lose data after a crash**—momentary availability is high, durability is low.

### 4.4. Redundancy and Shared Dependencies

~~~text
      Load balancer
       /         \
      v           v
    App A       App B
       \         /
        v       v
         DB X
~~~

Two app instances provide fault tolerance **at the application tier**, yet **DB X** can still be a single point of failure. To improve availability, one must inspect the **entire dependency graph**, not just replica counts at one tier.

### 4.5. Recovery Is Also Part of Availability

Backups, recovery plans, runbooks, and recovery drills affect **how quickly a service returns**. An untested backup does not by itself guarantee meeting the desired recovery time.

## 5. CIA Properties Are Related but Do Not Replace Each Other

The three properties can be impacted together or involve trade-offs:

| Scenario | Confidentiality | Integrity | Availability |
|---|---|---|---|
| User A reads User B's profile | **Violated** | Uncertain | Possibly normal |
| Amount recorded incorrectly | Possibly intact | **Violated** | System still runs |
| Service down for 3 hours | Possibly intact | Possibly intact | **Violated** |
| Ransomware illicitly encrypts data | Leaks may occur depending on event | May be broken or unverifiable | **Severely degraded** |
| Public backup exposure | **Violated** | Not necessarily | Not necessarily |
| Accidental table deletion | Not necessarily | **Integrity may be lost** | **May be unable to serve** |
| Token issued with excessive scope | **May leak data** | **May allow unauthorized edits** | Possibly affected |

**Do not assume a single incident necessarily breaks all three properties.** Analyze each goal by asset and scope of impact.

### 5.1. Increasing Security While Reducing Availability?

If an account lockout policy triggers after three failed attempts **without abuse controls**, someone else can intentionally trigger failures, blocking legitimate users from logging in. Brute-force protection policies must consider **rate limiting, monitoring, recovery mechanisms, and user experience**.

### 5.2. Is Encryption Enough to Preserve Integrity?

Not every mechanism designed **solely to hide content** detects tampering with encrypted data. Many modern systems use **authenticated encryption** under standard protocols to protect confidentiality and detect ciphertext modification simultaneously, though this requires proper **key, nonce, and tag verification**. Do not assemble cryptographic primitives ad hoc.

### 5.3. Do Backups Restore All Three Goals?

Backups typically support **durability/recoverability** and partially **integrity** when verified/reconciled. However, backups **do not automatically restore confidentiality** once information has leaked; you cannot "un-expose" data from someone's memory simply by restoring data.

### 5.4. The Triad Model Is a Starting Point

Beyond CIA, systems may also require **authenticity, accountability, traceability, privacy, human safety, and compliance**. Do not force every requirement into CIA when additional properties explain the goal more clearly.

## 6. What Are Assets?

An **asset to protect** is anything of value to the organization/users that could be affected by an incident. Not just data and computers:

| Asset Category | Examples | Why Valuable |
|---|---|---|
| **Personal information** | Customer profiles, addresses, order history | Privacy and protection obligations |
| **Business data** | Balances, inventory, orders, invoices | Operations and financial correctness |
| **Authentication secrets** | API keys, signing keys, credentials, session tokens | Can grant access if leaked |
| **Services** | Ordering API, login portal | Ability to serve users |
| **Software** | Source code, deployment pipelines, configs | Controls logic and releases |
| **Infrastructure** | Servers, routers, DNS, cloud accounts | Execution/storage foundation |
| **Derived data** | Logs, backups, data warehouses, caches | May contain sensitive copies |
| **Knowledge/docs** | Internal designs, business models | Competitive advantage and operational decisions |
| **Trust and reputation** | User confidence | Post-incident impact |
| **Recovery capability** | Backups, decryption keys, runbooks | Limits damage on failure |

### 6.1. What Does "Asset Owner" Mean?

From a governance perspective, the **asset owner** is the role responsible for **defining value, access rules, protection goals, retention periods, and risk acceptance**. The owner does not necessarily administer the server directly.

For example:

- The business unit owns the **meaning and processing rights** of order data.
- The application team operates the **API**.
- The data team operates the **database**.
- The infrastructure team operates **backups and networking**.

An asset requires distinguishing both **who decides policy** and **who operates controls**, rather than just putting one team's name in a spreadsheet.

### 6.2. An Asset Can Be a Privilege, Not a File

A cloud admin account can modify IAM policies, alter DNS, read secrets, or delete backups. The critical asset here is **system control authority**. The impact of leaking such a credential cannot be judged by the byte size of the file holding it.

### 6.3. Copies Are Also Assets

Customer profiles may exist across:

~~~text
Primary database
   ├── Replica
   ├── Backup
   ├── Search index
   ├── Redis cache
   ├── Data warehouse
   └── Debug log / export
~~~

If the primary database is secured but an export is accidentally made public, **confidentiality is still violated**. Asset inventory must cover **copies, transit paths, and temporary stores**, not just the primary table.

## 7. Evaluating Assets by CIA Impact

Data may require different protection levels depending on context. Do not conclude `public/private` solely from a file extension or server type.

### 7.1. Illustrative Impact Matrix

| Asset | Loss of Confidentiality | Loss of Integrity | Loss of Availability |
|---|---|---|---|
| Public landing page | Low (already published) | High if replaced with fake content | Medium |
| Payment records | High | **Very High** | High |
| Ordering API | Depends on API data | High | **Very High** at peak hours |
| Token signing key | **Very High** | Very High if replaced | High if unable to sign/verify |
| Personal data backup | **Very High** | High | High when recovery needed |
| Product image catalog | Usually low | Medium/High if swapped | Medium/High |
| Deployment pipeline | High if secrets leak | **Very High** if release artifact altered | High |

These are **hypothetical qualitative ratings**; actual ratings must reflect impact approved by the asset owner. A public page providing emergency instructions or disaster alerts may demand exceptionally high integrity and availability; one cannot infer from a "public" label that it is unimportant.

### 7.2. Stating Asset-Level Requirements

Order record example:

~~~text
Asset: order records
Owner: sales operations department
Confidentiality: only order owner and authorized staff roles
Integrity: totals/status must pass through transactions and state transition rules
Availability: order lookup and creation within service targets
Retention: per approved policy
Recovery: backups, reconciliation, and recovery plan
~~~

This serves as an initial **data contract / security requirement**. A useful protection requirement must specify **who, which action, when, and in what scope**.

### 7.3. Impact Level Is Relative and Time-Dependent

Losing the payment API for 10 minutes during off-peak hours causes different damage than 10 minutes during a flash sale. An internal document may become public after launch, changing its confidentiality requirements. **Classification must be reviewed when assets or usage change.**

## 8. Asset Inventory: You Cannot Protect What You Do Not Know Exists

An **asset inventory** lists assets, locations, responsible parties, processed data, dependencies, and criticality. This list must be **maintained**, not created only once at project kickoff.

### 8.1. Sample Asset Record

| Field | Example Entry |
|---|---|
| Asset ID | `ASSET-ORDERS-DB` |
| Name/Type | Orders database |
| Business owner | Order operations team |
| Technical custodian | Database administration team |
| Data processed | Orders, user IDs, shipping addresses |
| Purpose | Store and process transactions |
| Location/boundary | Private network zone, associated replicas/backups |
| Accessing subjects | Order service, restricted reporting role |
| CIA needs | C High, I Very High, A High |
| Retention/recovery | Per data policy and RPO/RTO |
| Dependencies | IAM, network, internal DNS, keys, storage |
| Controls | Access control, audit, transactions, backups, monitoring |

**This is an example**, not a mandatory template from any specific standard. What matters is that ownership and protection scope are clear enough to guide decisions.

### 8.2. "Shadow" Assets

In practice, one often finds:

- CSV files exported by an employee.
- Database copies used for testing.
- Log buckets no longer monitored.
- Automated scripts running with high-privilege API keys.
- Legacy scheduled workers still running.
- Temporary caches containing personal data.

These assets are easily forgotten because they sit outside the main architecture diagram. Inventory processes must track **creation, modification, transfer, and decommissioning**.

### 8.3. Dependency Mapping

An application can have shared points of failure:

~~~text
      Frontend
         |
        API
       / | \
      v  v  v
    Auth DB Queue
      \  |  /
       \ | /
     Cloud IAM / DNS
~~~

Two computationally independent systems may **both depend** on one identity provider or DNS service. Availability planning must account for these shared dependencies rather than only API replica counts.

### 8.4. Asset Owners Must Confirm Value, Not Just Engineering

Engineering may know a table is backed up every 4 hours; only business stakeholders can decide whether **losing 4 hours of transactions is acceptable**. Engineering and business must align on RPO/RTO and confidentiality/integrity goals.

## 9. Data Classification and Handling Rules

An organization may use **Public / Internal / Confidential / Restricted** or another classification scheme. Labels and tier counts are **not universal**; the goal is tying labels to **how data is stored, transmitted, shared, and deleted**.

### 9.1. Simple Classification Policy Example

| Illustrative Level | Example Data | Handling Principles |
|---|---|---|
| **Public** | Published product docs | Still requires integrity and availability protection |
| **Internal** | Non-public operational docs | Access restricted by job need |
| **Confidential** | Customer info, unpublished contracts | Purpose-based authorization, protected transit/storage |
| **Restricted** | Signing keys, admin credentials, highly sensitive data | Least privilege, strict controls, monitoring |

Do not assume an "Internal" label guarantees data **contains no personal information**. Inspect the actual nature of the information and applicable legal obligations.

### 9.2. Classification Must Follow Content, Not File Extensions

A `debug.txt` file might hold **tokens and private data**, whereas `catalog.json` might hold purely public data. Assuming `.txt` is safe and `.json` is dangerous is flawed reasoning.

### 9.3. Purpose-Based Handling Policies

For the same shipping address:

- Shipping operations may need the address for **orders being fulfilled**.
- Support staff may need partial address details to resolve an issue.
- Analytics systems may only need **aggregated region codes**, not full street addresses.
- An employee without a relevant task should not be granted read access.

**Having login access** does not default to permission to see all data. Limit access by **purpose, role, record scope, and duration**.

### 9.4. Labeling and Traceability

A data label is useful when paired with access approvers, encryption/logging/sharing policies, storage and copy locations, retention/deletion timelines, and incident procedures. If a label does not drive behavior or permissions, it is decorative metadata.

## 10. Information Lifecycle: Create, Use, Transmit, Store, Back Up, Dispose

Information security must examine the **data lifecycle**:

~~~text
Collect / create
      |
      v
Validate and write
      |
      +--> Process / query / analyze
      |         |
      |         +--> Transmit via API / network
      |         +--> Cache / index / export
      |
      +--> Backup / long-term archive
      |
      v
End of purpose / retention expiration
      |
      v
Delete, anonymize, or retain per authorized policy
~~~

### 10.1. Data at Rest, in Transit, and in Use

| State | Examples | Controls to Consider |
|---|---|---|
| **At rest** | DB files, buckets, backups, disks | Access control, encryption, backups, retention |
| **In transit** | HTTPS requests, DB connections, messages | Appropriate TLS/mTLS, endpoint auth, anti-tampering |
| **In use** | Process memory, UI screens, query results | Authorization, isolation, avoiding logs and leaks |

Data encrypted at rest still appears **as plaintext in application RAM** during processing; both that environment and every component authorized to decrypt must be protected.

### 10.2. Data Minimization and Retention

Do not collect data unnecessary for the defined purpose. When retention expires or justification ends, apply appropriate **deletion, destruction, segregation, or anonymization** per policy and applicable law.

Immutable backup systems may have deletion policies different from the primary database; accurately state technical boundaries rather than claiming deletion from every copy without verification.

### 10.3. Data Derived from Source Data

An aggregated report is not automatically safe merely because it omits emails. If groups are small enough or linkable with external datasets to infer individuals, disclosure risk remains. Evaluate **re-identification potential and usage context**, not only column names.

### 10.4. Securing Test Data

Copying a production database to dev/test increases leak surface. Consider synthetic data, proper de-identification techniques, or environments with equivalent controls; **simply removing names** does not necessarily anonymize data.

## 11. Threats, Vulnerabilities, Events, and Impact

Four concepts must be kept distinct (alongside asset):

- **Asset:** what needs protection.
- **Threat:** what can cause harm, including humans, errors, and environmental incidents.
- **Vulnerability:** a weakness or condition that could be exploited or allow harm to occur.
- **Event/incident:** what has happened or is happening.
- **Impact:** consequences for assets, users, and operations.

### 11.1. API Example

~~~text
Asset:          Customer private orders
Threat:         Unauthorized access
Vulnerability:  API only checks that user is logged in,
                not ownership of the specific order
Event:          User A receives User B's order data
Impact:         Exposure of personal data, loss of trust
Controls:       Resource-level authorization, testing,
                policy-compliant logging and anomaly monitoring
~~~

This is a **defensive** analysis model, not an exploitation guide.

### 11.2. "Having a Vulnerability" vs. "Being Exploited"

A misconfiguration may exist without evidence of exploitation. Yet lack of evidence **does not prove no leak ever occurred**. Distinguish **risk exposure** from an **observed incident**, and state confidence levels of evidence.

### 11.3. An Incident Need Not Be an Attack

A buggy migration writing wrong amounts breaks **integrity** with no attacker. A fiber cut or prolonged power outage breaks **availability** with no malware. Risk modeling must extend beyond lists of attack techniques.

### 11.4. Attack Surface

The **attack surface** is the set of touchpoints, functions, inputs, permissions, and interfaces exposed to untrusted actors or environmental faults.

For instance, an app may have public endpoints, file upload forms, admin routes, CI/CD tokens, packages/dependencies, and cloud/database configs. Securing only the web UI while ignoring CI/CD or backup permissions can still leave assets at high risk.

## 12. Risk: Combining Likelihood and Consequence

**Risk** links an unwanted event, its **likelihood**, and its **impact** within a context. A common qualitative representation is:

\[
Risk \sim Likelihood \times Impact.
\]

This is a **simple mental model**, not an exact probability formula for all situations. Ratings 1–5 form an **ordinal scale**, so multiplication gives only a limited relative prioritization aid, not true probabilities.

### 12.1. Illustrative Risk Matrix

| Event | Likelihood (1–5) | Impact (1–5) | Relative Score |
|---|---:|---:|---:|
| Employee accidentally sends internal file | 3 | 3 | 9 |
| Database stops serving during peak hours | 3 | 5 | 15 |
| Public CSS file broken for one hour | 3 | 2 | 6 |
| Admin token signing key leaked | 2 | 5 | 10 |

Numbers are **hypothetical for instruction**, not organizational statistics. One must not conclude that 15 means "precisely 50% more risk than 10" from raw ordinal scores.

### 12.2. Likelihood Is More Than "Easy to Hack"

Assessment may consider error/incident probability, actor motivation, external exposure, exploitable weaknesses, actual control effectiveness, and environmental shifts. For natural disasters or hardware failures, an attacker is not required.

### 12.3. Multidimensional Impact

Impact may include financial loss, recovery time, untrustworthy data, privacy violations, disruption of critical services, investigation/notification costs, or reputational damage.

A leak small in **record count** can still have high impact if data is highly sensitive; never measure risk solely in bytes.

### 12.4. Risk Before and After Controls

- **Inherent risk:** risk prior to considering/applying controls under the organization's model.
- **Residual risk:** remaining risk after controls are deployed.

No guarantee exists that a control reduces residual risk to **0**. An authorized **risk owner** must decide whether to accept or further treat it.

### 12.5. Uncertainty

A risk score may lack data or rely on assumptions. Reports should state **evidence sources, confidence, and conditions that would change conclusions**, rather than hiding uncertainty behind scores with many decimal places.

## 13. Trust Boundaries

A **trust boundary** is where data, privileges, or identity assertions cross from **one trust scope to another**. Crossing a boundary requires verifying appropriate assumptions.

~~~text
[Internet / untrusted client]
             |
        HTTPS request
             v
-------- TRUST BOUNDARY --------
             |
        [API gateway]
             |
        [Application]
             |
------- DB PERMISSION BOUNDARY -------
             |
         [Database]
~~~

### 13.1. "Internal Network" Is Not Enough to Trust Every Request

A service inside a cluster may be misconfigured or use a leaked credential. Verifying **identity, authorization, and received data** at appropriate boundaries remains necessary; do not rely solely on internal IP addresses.

### 13.2. Authenticated Identity Does Not Validate Caller-Chosen Data

A valid token may state `sub=u-42`. Yet `order_id=o-99` in the URL remains a **caller-chosen value**; the application must check whether user `u-42` is authorized for order `o-99`.

### 13.3. Forwarded Headers and Request Origin

`X-Forwarded-For` or `X-Forwarded-Proto` can be set by the client itself. Backends should only trust these headers when **set or normalized by a trusted proxy** according to a configured trust chain.

### 13.4. Is Data from the Database Always Trusted?

A database may hold data entered by users yesterday or ingested from partners. On output, the application still needs **context-appropriate output encoding/validation**. A field "already stored in the DB" does not automatically become safe HTML or SQL.

### 13.5. Data Flow Diagrams (DFD)

A DFD helps identify:

- **External entities:** browsers, partners, admins.
- **Processes:** APIs, workers, payment handlers.
- **Data stores:** DBs, caches, files.
- **Data flows:** requests, events, backups.
- **Trust boundaries:** where data/privileges change scope.

Diagrams need not be overly complex; what matters is **not missing paths bypassing the main flow**, such as exports, backups, or admin APIs.

## 14. Foundational Threat Modeling

**Threat modeling** is a structured process to understand **the system, assets, what could go wrong, impacts, and risk-reduction options**. It is not merely listing attack techniques, but driving testable defensive decisions.

### 14.1. Five-Question Process

1. **What are we building?** Components, data flows, trust boundaries.
2. **What needs protection?** Assets and CIA goals.
3. **What can go wrong?** Bugs, abuse, excessive privileges, dependency failures.
4. **What are we going to do about it?** Prevention, detection, containment, recovery.
5. **How do we know it worked?** Tests, metrics, audits, drills, and updating the model.

### 14.2. Example: Document Download Service

~~~text
User → Document viewing API → Object storage
                 |
                 +→ Audit log
~~~

Analysis:

- **Assets:** files, owner metadata, storage credentials.
- **Confidentiality:** unauthorized users cannot view private files.
- **Integrity:** unauthorized users cannot modify or delete files.
- **Availability:** authorized users download files within SLO.
- **Boundaries:** client–API, API–storage, API–log.
- **Controls:** per-file auth/authz, scoped/short-lived download URLs, backups, audit logs, and load limiting.

A real-world model also needs documented file lifecycles, sharing rights, retention, and incident response procedures.

### 14.3. STRIDE as a Prompting Framework

| Letter | Risk Category | Illustrative Question |
|---|---|---|
| **S — Spoofing** | Impersonation | How is identity verified? |
| **T — Tampering** | Modification | Can data be altered outside rules? |
| **R — Repudiation** | Deniability | Is there proper evidence for reconciliation? |
| **I — Information Disclosure** | Data leak | Who can read data beyond authorization? |
| **D — Denial of Service** | Disruption | Which bottlenecks can exhaust resources? |
| **E — Elevation of Privilege** | Privilege escalation | Can a role exceed authorized permissions? |

STRIDE is a **question-prompting tool**, not an exhaustive list of every risk; a currency rounding bug can break business integrity with no attacker.

### 14.4. Not All Vulnerabilities Have Equal Priority

A bug affecting a public image and a bug allowing unauthorized balance modification require different priorities. A threat model must combine **asset, impact, likelihood, and existing controls**, not merely count alerts.

## 15. Controls: Preventive, Detective, Corrective, and Recovery

| Role | Goal | Examples |
|---|---|---|
| **Preventive** | Reduce likelihood of occurrence | Least privilege, appropriate MFA, validation |
| **Detective** | Detect incidents early | Monitoring, audit, integrity checks |
| **Corrective** | Fix consequences or bad state | Token revocation, data/config repair |
| **Recovery** | Restore operations/data | Backup restore, failover, runbooks |
| **Deterrent** | Reduce motivation to violate | Legitimately communicated policies and monitoring |
| **Compensating** | Reduce risk when primary control is unfeasible | Supplementary control with clear scope |

One control can span categories. For instance, audit logs are detective; when integrated into response and credential revocation workflows, the system also gains corrective capability.

### 15.1. Defense in Depth

~~~text
Internet
  → Edge policies / traffic limiting
  → API authentication and authorization
  → Validation and business invariants
  → Least-privilege DB permissions / transactions
  → Audit + anomaly detection
  → Backups and recovery plan
~~~

No layer guarantees absolute security. **Multiple independent layers** ensure one mistake does not necessarily compromise the entire system, provided all layers do not rely on **one shared flawed assumption**.

### 15.2. Principle of Least Privilege

Grant **the minimum privileges sufficient to complete a task** within the required scope and duration. A service that only reads the catalog does not need permission to drop the entire orders table.

### 15.3. Secure Defaults and Fail Safely

When permission information is missing, the system should default to **not disclosing data and not permitting unauthorized edits**, rather than granting access. Yet when failing due to dependency errors, one must also weigh **availability** and proper messaging; neither fail-open nor fail-closed fits every feature blindly.

### 15.4. Controls Must Be Verifiable

"Logging enabled" is insufficient if nobody reads logs, logs lack correlation IDs, or logs record secret tokens. A control requirement should specify **tests, metrics, or observable configuration evidence**.

## 16. Protecting Confidentiality via Identity, Access Control, and Separation of Duties

Confidentiality cannot rely on a network perimeter wall alone. We must know **which subject is requesting**, **which privileges are granted**, and **where those privileges are checked**.

### 16.1. Subject, Resource, Action, and Context

An authorization decision can be represented as:

\[
Allow(s, a, r, c) \in \{\mathrm{true},\mathrm{false}\},
\]

where \(s\) is **subject**, \(a\) is **action**, \(r\) is **resource**, and \(c\) is **context**. Example:

~~~text
Subject:  user-42
Action:   read
Resource: order-210
Context:  valid session, user owns order, order not restricted
Decision: ALLOW or DENY
~~~

This is a conceptual model, not a function that returns `true` based solely on a URL field.

### 16.2. RBAC, ABAC, and Record-Level Authorization

| Model | Idea | Example |
|---|---|---|
| **RBAC** | Permissions tied to roles | `support_readonly` role views selected fields |
| **ABAC** | Based on subject/resource/context attributes | View documents belonging only to current tenant |
| **Owner/resource-based** | Check permission on specific resource | User views only their own orders |
| **Capability-based** | Permission bound to a scoped token/handle | Scoped, short-lived file download URL |

Models can be combined. A `support` staff member may still need **a specific ticket justification**, or be restricted from sensitive fields per duty.

### 16.3. Multi-Factor Authentication and Phishing Resistance

**MFA** combines suitable independent factors such as something you know, have, or are. Yet not all MFA methods resist phishing equally; admin policies should examine **phishing resistance, recovery mechanisms, and session protection**.

"MFA enabled" does not mean session tokens cannot leak or endpoints cannot have authorization bugs.

### 16.4. Permission Lifecycle Management

~~~text
Account creation → Grant access → Usage → Periodic review
                                    |
                                    v
                              Role change
                                    |
                                    v
                            Revoke / Delete
~~~

Previously granted permissions may become inappropriate when staff switch teams or leave. **Offboarding and access revocation** are integral to confidentiality, not isolated administrative chores.

### 16.5. Do Not Grant Broad Privileges Just to Fix an Error Quickly

If a job fails to read a table, giving it `superuser` may make it work while vastly expanding blast radius if its token leaks or code malfunctions. Identify the **exact missing minimal privilege**, adjust scope cleanly, and document the reason.

### 16.6. Separation of Duties

Sensitive actions—deleting backups, altering payment policies, or deploying to production—may require **independent approval**. This is a governance and integrity control reducing the chance of one compromised account causing major damage.

## 17. Cryptography from a CIA Perspective

**Cryptography** provides tools to protect specific properties under **mathematical assumptions and key-management practices**. Choosing correctly requires distinguishing encryption, hashing, MACs, signatures, and password handling.

### 17.1. Symmetric Encryption

With secret key \(K\):

\[
C=Enc_K(M),\qquad M=Dec_K(C).
\]

\(M\) is plaintext and \(C\) is ciphertext. Proper algorithms must be used in **standard modes/protocols**, with required nonces/IVs and authentication checks. Do not invent "encryption" via static XOR or character shuffling.

### 17.2. Encryption Alone Does Not Authenticate Integrity

A design aimed purely at **hiding content** does not necessarily detect tampering with encrypted data. **Authenticated encryption** (e.g., a standardized, properly implemented AEAD scheme) provides both confidentiality and ciphertext authenticity verification within algorithm scope. Never skip tag verification before trusting plaintext.

### 17.3. Hashes and Checksums

\[
h=H(M).
\]

A cryptographic hash is a one-way transformation with security properties like collision resistance at appropriate strength. Hashing **does not hide content**: if \(M\) is a guessable password or drawn from a small domain, others can still test candidate values.

**Checksums** such as CRC mainly detect accidental transmission/storage errors within algorithm limits; never use CRC against intentional modification because it can easily be recomputed.

### 17.4. MACs and Digital Signatures

| Mechanism | Content Confidentiality? | Detects Modification / Authenticates Source? | Dependencies |
|---|---|---|---|
| Standalone hash | No | Insufficient if attacker alters both data and hash | Hash algorithm |
| **MAC** | Does not encrypt | Yes, for parties sharing the secret key | Protecting shared key |
| **Digital signature** | Does not encrypt | Yes, with private signing key & trusted verification key | PKI/keys, signing rules |
| **AEAD** | Yes | Yes, for message/associated data under algorithm model | Key, nonce, tag |

A signature does not automatically prove **factual truth inside a document**; it proves data was signed by the corresponding private key within the key and protocol trust scope.

### 17.5. Passwords Should Not Be Encrypted to "Decrypt Later"

When authenticating passwords, sound design typically uses a **purpose-built password hashing/KDF function with unique salts and appropriate cost parameters**, rather than plaintext or fast unsalted hashes. Choice of algorithm, parameters, and upgrade path depends on environment/threat model and must rely on trusted libraries.

Passwords entered on the frontend must also be protected in transit and during handling; **backend hashing does not replace TLS**.

### 17.6. Key Management Is the Operational Core

You must know:

- Who creates/can use keys?
- Where are keys stored and who can read them?
- How does key rotation work?
- Can old data still be decrypted when keys rotate?
- Are keys backed up and recoverably valid?
- If compromise is suspected, what must be revoked and mitigated?

Strong encryption paired with keys committed to source repositories or logs can render **system confidentiality meaningless**.

### 17.7. Which Hops Does TLS Protect?

~~~text
Browser ==TLS==> Reverse proxy --HTTP--> App
~~~

TLS protects the **client–proxy segment** per configuration, but if the proxy terminates TLS, proxy–app is a **separate connection**. If that hop also needs protection, use appropriate TLS/mTLS; never call the whole chain an end-to-end TLS channel to the app.

## 18. Integrity Controls: Validation, Transactions, Versioning, and Audit

**Integrity** typically spans multiple layers:

~~~text
Input validation
    |
    v
Authorization checking who may modify
    |
    v
Business invariants
    |
    v
Transaction / conditional commit
    |
    v
Audit, reconciliation, and recovery capability
~~~

### 18.1. Validation Does Not Mean Data Is Trusted

For example, a positive integer `quantity` still **does not prove** the user is permitted to buy that item, inventory suffices, or total price is computed properly. Validation is necessary, not a substitute for authorization and business logic.

### 18.2. Invariants and Constraints

For inventory:

\[
\forall sku:\quad remaining(sku) \ge 0.
\]

An application may check before updating, yet two concurrent requests can still read the same stale count. Enforce protection at the **commit point**.

Illustrative PostgreSQL example:

~~~sql
UPDATE inventory
SET remaining = remaining - 2
WHERE sku = 'book-7'
  AND remaining >= 2;
~~~

The application must inspect **the actual number of affected rows** to tell if it succeeded, and use appropriate transactions when an order spans multiple items or tables. This is a SQL language example and **must not be executed on a live database** without context and approval.

### 18.3. Referential Integrity and Uniqueness

Foreign keys prevent references to nonexistent records per DB constraints. Unique constraints prevent duplicates per index semantics. However, they do not establish **ownership**, **financial correctness**, or all business rules.

### 18.4. Idempotency

If a `POST /orders` commits but the response is lost, the client may retry. To avoid duplicate creation, use a **request ID / idempotency key**, persisting state and result within an appropriate transaction scope. A timeout does not imply a request never ran.

### 18.5. Reconciliation and Silent Error Detection

A system can reconcile:

- Sum of line items against invoice total.
- Balanced ledger entries per accounting rules.
- Reserved quantities against available stock.
- Processed event counts against committed transactions.

A row existing in the DB does not prove **every number in it is correct**. Integrity requires **semantic verification**.

### 18.6. Audit: Who, When, What Action?

Audits should capture **subject, action, resource, outcome, timestamp, and request ID**, aligned with investigation needs and privacy policies. If audit logs dump raw sensitive payloads, the logs themselves become a **confidentiality risk**.

### 18.7. Securing the Software Delivery Pipeline

Software running correctly today can still be replaced by an unapproved build. System integrity also requires **source control governance, CI/CD permissions, artifact integrity, approvals, and deployment controls**, not just database CHECK constraints.

## 19. Availability Controls: Load Limiting, Redundancy, and Recovery

For high availability, design for **expected failures**, rather than assuming every host and network link stays up.

### 19.1. Redundancy and Failover

~~~text
          Load balancer
             /    \
            v      v
          App A   App B
             \    /
           Shared DB
~~~

When App A fails, the proxy stops sending new requests to A and routes to B. However:

- **In-flight requests on A** may still fail or have unknown status.
- B may lack capacity for the full load.
- Both can fail together due to **shared DB or DNS**.

Therefore combine **health checks, capacity planning, and safe retry handling**.

### 19.2. Bounded Queues and Backpressure

If producers send faster than consumers process, backlog grows:

\[
\Delta Q \approx (\lambda-\mu)t
\]

under a steady-rate model with unbounded backlog and \(\lambda>\mu\). For example, 400 req/s arriving at a worker processing 300/s for 20 seconds builds roughly:

\[
(400-300)\cdot20 = 2000\text{ requests}.
\]

This is an **illustrative calculation**, not live telemetry. Bounded queues, rate limits, and load shedding prevent RAM exhaustion; rejections must be **explicit and meaningful**, never silently reporting success for dropped requests.

### 19.3. Circuit Breakers and Retry Budgets

Unbounded retries can **overload an already struggling service further**. Use:

- Overall request deadlines.
- Bounded retries only for **safe-to-repeat** operations.
- Backoff and jitter per policy.
- Circuit breakers/fallbacks when dependencies stay unhealthy.
- Monitoring of attempt counts, error rates, and p95/p99 latency.

For payments, **never infer from a timeout that a commit failed** and retry without idempotency.

### 19.4. Backups, Restore, and RPO/RTO

- **RPO** (*Recovery Point Objective*): maximum acceptable data loss measured back to the recovery point.
- **RTO** (*Recovery Time Objective*): target elapsed time to restore functionality.

Hypothetical example: a 5-minute RPO and 30-minute RTO mean the business aims to tolerate at most roughly 5 minutes of data loss within defined scope and restore within 30 minutes. **Taking backups every 5 minutes does not automatically guarantee meeting RPO/RTO**; consistency, transaction log replay, external state, and tested restores matter.

### 19.5. Redundancy Does Not Protect Integrity Automatically

If a corrupt write occurs and immediately replicates across three replicas, the system has **three consistently wrong copies**. Point-in-time historical backups, audits, and reconciliation tools remain essential. Replicas do not replace backups.

### 19.6. Graceful Degradation

When the orders DB is disrupted, the site might still let visitors **browse public catalog pages from policy-compliant cache**, but must never report **"order created"** when the transaction is unverified. High availability must not trade away **truthful business state**.

### 19.7. Observing Availability by User Journey

A health endpoint returning `200` is insufficient. Track synthetic checks or metrics along **key journeys**: login, lookup, checkout, payment, file download. Having working DNS and responsive APIs while DB commits fail is still an **availability incident** for users.

## 20. Operating Systems: Assets and Boundaries at Process, File, and Resource Levels

At the OS layer, processes run with **privileges**, consume CPU/RAM/files/network, and share certain resources. Application CIA depends on how the OS and configuration isolate those resources.

### 20.1. Process Isolation and File Permissions

Two processes should not read each other's files by default. OS accounts, file/directory permissions, sandboxes, and isolation controls limit blast radius if one process is compromised or buggy.

Logical example:

~~~text
Web app process:
  reads non-sensitive templates/configs
  connects to DB using limited-privilege credentials
  cannot read private keys belonging to unrelated systems
  cannot delete all backups
~~~

If every process runs as an administrator able to read/delete everything, a small software flaw has far broader impact.

### 20.2. Access Permissions Are Just One Layer

When a process legitimately needs file read access for functionality, a bug inside that process can still leak data in responses or logs. Combine **OS permissions**, **validation**, **business authorization**, **monitoring**, and secret management.

### 20.3. Patching and System Changes

Operating systems and libraries carry known vulnerabilities. Patch management needs **version inventories, compatibility testing, planned rollouts, and post-update monitoring**. Blindly "installing latest immediately" risks breaking availability; conversely, delaying updates indefinitely increases exposure.

### 20.4. Resource Limits

CPU/RAM, file descriptor, process count, and disk quotas **limit how much a runaway workload harms neighbors**. Setting limits too tight causes frequent kills/throttling, hurting availability; measure workloads and configure alerts.

### 20.5. Swap, Disk, and Sensitive In-Memory Data

Secrets held in memory can end up in logs, core dumps, crash reports, swap, or snapshots depending on system configuration. When assessing confidentiality, look beyond config files on disk to trace **actual data residency paths** and dump/snapshot handling policies.

### 20.6. Containers and VMs

Containers isolate via kernel primitives and configurations; VMs provide virtualization boundaries. **No technology is "secure by default."** Host privileges, mounts, runtimes, network policies, image provenance, and control-plane APIs are all part of the threat model.

## 21. Networks: Protecting Data Across Hops and Controlling Paths

As requests traverse a network:

~~~text
Browser --Internet--> Edge proxy --Internal network--> App --DB connection--> DB
~~~

Ask **whether each segment is encrypted/authenticated, who can observe or alter traffic, and what happens if a segment fails**.

### 21.1. TLS and Endpoint Identity

Properly configured TLS authenticates endpoints and protects confidentiality/integrity of traffic between connection endpoints per protocol. However:

- With **TLS termination at a proxy**, the proxy becomes an endpoint able to inspect data.
- Calling backends over plaintext exposes data on that segment.
- Improper certificate verification or trust config weakens the security model.

"Having a padlock icon in the browser" does not prove the backend protects every data copy.

### 21.2. Segmentation and Network Policy

Allow only necessary communication paths:

~~~text
Internet   → 443 → Edge
Edge       → service port → App
App        → DB port → Database
Do not expose the Database directly to the Internet without an approved justification and architecture.
~~~

Network segmentation shrinks connection surface and lateral incident spread, yet **does not replace DB authorization** or service authentication.

### 21.3. DNS and Availability

DNS helps clients locate endpoints. Even if app and DB are healthy, failing DNS resolution or wrong records block user access. Govern **DNS edit rights, TTLs, redundancy, and external monitoring**.

Wrong DNS records can also affect **confidentiality/integrity** if clients are routed to untrusted endpoints, depending on end-to-end authentication mechanisms.

### 21.4. Proxy Headers and Client IP

Behind reverse proxies, backends may see the proxy's IP instead of the client's. Forwarded IP headers can be **forged by clients**, so rate limiting or allowlisting must never blindly trust them. Configure **trusted proxies** explicitly.

### 21.5. Defending Against Traffic Disruptions

Availability defenses include CDNs, connection limits, rate limiting, autoscaling, traffic shaping, and mitigation services suited to infrastructure capacity. No static rule defends against every attack scale. Evaluate **capacity, rejection rules, costs, forensics, and failover paths**.

### 21.6. An Encrypted Connection Can Still Carry Bad Commands

Protecting a request with TLS in transit does not make a `POST` **authorized**. The server still must **verify identity, check permissions, validate business rules, and handle concurrency**.

## 22. Databases: Protecting Content, Rules, and Accessibility

Databases clearly illustrate how one system demands all of CIA:

| Goal | Example Failure | Controls |
|---|---|---|
| Confidentiality | Reporting role unnecessarily reads customer info | Restricted roles, row/column policies, audit |
| Integrity | Two transactions reserve past stock limits | Conditional updates, transactions, constraints |
| Availability | Exhausted connection pool, long locks, full disk | Pool limits, monitoring, backups/replication, tuning |

### 22.1. Database Privileges Must Match the Application

An account reading product catalogs needs no `DROP TABLE`. An order-status worker needs no access to token signing keys. Separate DB permissions by **application and responsibility**, with explicitly approved exceptions.

### 22.2. Row-Level Policies and Application Checks

Some DBs support **row-level security (RLS)** to restrict rows by policy inside the DB tier. Configured well, this is powerful, yet requires clarity on **executing roles, session context, bypass privileges, and transaction semantics**. Applications still need clear authorization design rather than relying on unverified assumptions.

### 22.3. SQL Parameterization

Never concatenate client-chosen input into SQL syntax. Use **parameterized queries / prepared statements** per driver so inputs are treated as **values**, not SQL fragments.

~~~python
def get_order(conn, order_id: str):
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT id, customer_id, status FROM orders WHERE id = %s",
            (order_id,),
        )
        return cursor.fetchone()
~~~

This illustrates syntax for a **DB-API/driver using `%s` placeholders**; drivers vary in placeholder syntax. Moreover, parameterization **does not check whether the user is allowed to view that order**: add authorization per contract.

### 22.4. Transactions and Isolation

When transferring money or reserving stock, two sequential `UPDATE` statements succeeding independently do not make a business operation atomic. Use appropriate **transaction boundaries, isolation/locking, condition checks**, and commit/timeout error handling.

### 22.5. Backups Are Not Replicas

Replicas copy **accidental deletions** and corrupted data. Versioned/historical backups enable rolling back, though restoring to an earlier point can **lose recent valid transactions**. Plan reconciliation and PITR per infrastructure capability.

### 22.6. Migrations Affect CIA

Schema changes can:

- Leak data if test copies lack controls.
- Corrupt integrity if conversion logic errs.
- Reduce availability via long table locks or replication lag.

Treat migrations as **data risk management**, not merely SQL code review.

## 23. Applications/APIs: Protecting Where Business Logic Lives

OSes and networks rarely know which user owns an `order_id`. **The application** must enforce rules understood only at the business layer.

### 23.1. Authentication Followed by Resource-Level Authorization

Example order-viewing handler:

~~~python
def get_order_for_user(repository, order_id: str, user_id: str):
    order = repository.get(order_id)
    if order is None:
        return None
    if order.customer_id != user_id:
        raise PermissionError("Not authorized for this order")
    return {
        "order_id": order.id,
        "status": order.status,
    }
~~~

This logical example assumes `user_id` comes from a **trusted authentication context**, not user-supplied request body fields. Systems with support staff or delegated sharing require policies richer than simple owner comparison. The response intentionally **returns only necessary fields** to minimize exposure.

### 23.2. Input Validation and Output Encoding

Validate input types, lengths, and value ranges. When outputting to HTML, JSON, SQL, or shells, use **context-specific encoders or APIs**, never one generic escape helper for every environment. Never confuse "validated a string" with "safe in every parser."

### 23.3. Keep Secrets Out of Code and Responses

API keys, DB passwords, and private keys must stay out of committed code, error screenshots, logs, URL query strings, and browser responses. Use environment-appropriate **secret managers/access controls** supporting rotation and revocation.

### 23.4. Limits to Protect Availability

Cap upload sizes, request rates, execution durations, query lengths, and work per request. Allowing unbounded queries producing huge result sets can exhaust RAM even with valid authentication.

### 23.5. Never Trust Client-Side Calculations

The frontend can preview totals, but the backend must independently **re-verify prices, quantities, discounts, and eligibility** prior to commit. Users control their requests; browser-submitted totals are not authoritative.

### 23.6. Integrating All Three Goals in One Flow

~~~text
POST /orders
  1. Authenticate request               → valid identity
  2. Check purchase/address rights      → confidentiality & authorization
  3. Verify price and inventory         → integrity
  4. Transaction + idempotency key      → integrity under concurrency/retries
  5. Rate limits, clear timeouts        → availability
  6. Audit + metrics + backups          → detection and recovery
~~~

**Never report an order created** when transaction commit status is unknown; expose queryable state or idempotent retries.

## 24. Cloud and Software Supply Chain: Renting Services Does Not Erase Responsibility

Using cloud platforms shifts hardware management away from product teams, who still remain responsible for **data, identities, permissions, configurations, and applications** under their control.

### 24.1. Shared Responsibility

~~~text
Cloud provider:
  physical infrastructure, underlying platform layers per service model

Customer / product team:
  data, access policies, service configurations,
  workloads, secrets, application authorization, and operations
~~~

Responsibility boundaries vary across **IaaS, PaaS, SaaS**, and individual services. No single table applies universally across all providers and contracts.

### 24.2. Storage Buckets

A bucket holding private backups may become broadly readable through misconfiguration. Encryption at rest does not stop anyone **authorized via API to read** from obtaining decrypted content. Check **public access policies, IAM, audits, encryption, lifecycle rules, and stored contents**.

### 24.3. IAM Is a Critical Asset

A service account credential might hold permission to delete snapshots, change firewall rules, or read secrets. When classifying assets, look beyond file size to **the authority that credential grants**.

### 24.4. Dependencies and Supply Chain

Applications rely on libraries, package registries, builders, CI/CD, container images, and update channels. Risks stem from vulnerable/outdated dependencies or tampered build artifacts.

Controls include **dependency inventories/SBOMs, deliberate version pinning, provenance checks, artifact verification, pipeline permissions, and staged rollouts**. Never assume "popular packages are safe" or "auto-update blindly without testing."

### 24.5. Vendor Outage Scenarios

An external auth SaaS outage can block user logins. Understand **dependency exposure**, token/session caching limits, and degraded-mode policies. Disabling authentication unconditionally to keep the site up violates confidentiality/integrity and must never be done without an **approved fallback plan and scope**.

## 25. Privacy and Information Security: Related but Not Identical

**Privacy** concerns whether personal data is **collected, used, shared, retained, and processed** consistent with rights, purposes, expectations, and applicable obligations. **Information security** focuses on protecting information/systems against losses of confidentiality, integrity, and availability.

### 25.1. Technically Secure Systems Can Still Misuse Data

Suppose customer records are encrypted, tightly restricted, and never leaked. If the system **collects unnecessary personal data or uses it beyond permitted purposes**, privacy issues still arise. CIA is a **crucial foundation**, not the entirety of personal-data governance.

### 25.2. Data Minimization

A delivery-status widget may only need order code and region, avoiding fetching full addresses and phone numbers on every request. Minimizing collected and transmitted fields reduces both **leak impact** and maintenance burden.

### 25.3. Authorized Access Does Not Permit Arbitrary Use

A support agent authorized to inspect orders to handle complaints may not use customer addresses for personal purposes. Design combines **role, purpose, training, audits, and abuse response**.

### 25.4. Retention Carries Its Own Risk

Keeping records forever increases future breach exposure. Deleting too early can disrupt transactions, archival duties, or user rights. **Retention policies** must be approved per legal/business context, not hardcoded as one arbitrary day count for everything.

### 25.5. De-Identification Is Not Deleting One Column

Removing `name` while keeping `email_hash`, detailed addresses, timestamps, and purchase history may still allow linkage or re-identification. Assess **external dataset linkage**, small-group uniqueness, and proper anonymization techniques.

### 25.6. Privacy by Default Design

Helpful defaults include:

- Collecting only necessary fields.
- Omitting tokens/PII from routine logs.
- Blocking public/shared caches from storing personal profiles.
- Restricting export permissions and export lifetimes.
- Defining retention schedules and deletion workflows.
- Incident reporting and handling under defined procedures.

A technical checklist alone cannot guarantee legal compliance; verify requirements per jurisdiction and data type.

## 26. Risk Treatment: Mitigate, Avoid, Transfer, or Accept

Once a risk is identified, treatment strategies include:

| Strategy | Meaning | Example |
|---|---|---|
| **Mitigate** | Apply controls to lower likelihood/impact | Authorization, backups, load limits |
| **Avoid** | Stop performing the risky activity | Stop collecting unnecessary sensitive fields |
| **Transfer / Share** | Shift part of impact/responsibility by contract | Insurance, managed providers with SLAs |
| **Accept** | Risk owner knowingly accepts residual risk | Accept brief outage of non-critical feature |

**Transferring risk never eliminates all responsibility.** Using payment processors or cloud hosts still requires managing configs, permissions, and customer data within your scope.

### 26.1. Prioritize by Asset and Impact

Compare two tasks:

- Fix a minor CSS misalignment on a landing page.
- Fix a flaw letting users view other users' private documents.

Both matter, yet the second directly breaches **confidentiality and user rights**, usually requiring far higher urgency. Never prioritize merely by line count or ease of fix.

### 26.2. Control Effectiveness Requires Evidence

A policy stating "only authorized people see sensitive data" must translate into:

- Concrete roles/permissions.
- Tests proving unauthorized users cannot access records.
- Meaningful audits and alerts.
- Periodic reviews as staff or purposes change.

**Security intent** is not **functioning controls**.

### 26.3. Do Not Accept Risk on Behalf of Authorized Decision-Makers

Engineering may propose running in degraded mode. Yet accepting data loss, privacy exposure, or critical outages requires an authorized **risk owner / business representative** with documented sign-off.

### 26.4. Risks Evolve Over Time

An initially internal endpoint opens to partners; a public file begins receiving personal data; a once-clean dependency gets a new CVE. **Re-evaluate whenever architecture, permissions, data, or environments change.**

## 27. Detection and Incident Response

No preventive control stops every failure; security also rests on **detecting, containing, fixing, and learning from incidents**.

### 27.1. Response Lifecycle

~~~text
Preparation (inventory, logs, runbooks, on-call)
       |
       v
Detection and triage
       |
       v
Containment / limiting blast radius
       |
       v
Eradication and recovery
       |
       v
Verification of correctness and availability
       |
       v
Post-incident review, improving controls
~~~

This is an overview model; in real incidents, stages may iterate or overlap per organizational response plans.

### 27.2. Events, Alerts, and Incidents

- **Event:** observable system occurrence, possibly benign.
- **Alert:** signal crossing a condition requiring review.
- **Incident:** event or sequence determined to cause or risk material harm by operational criteria.

One mistyped login is rarely an incident; an anomalous login sequence paired with unexpected privilege edits demands investigation.

### 27.3. Logs Are Assets

Logs aid accountability, yet may hold usernames, IPs, tokens, or business data. Enforce **read/write restrictions, integrity protection, retention, data minimization, and traceability**. Never copy full production logs to chats or personal laptops merely for debugging convenience.

### 27.4. Credential Revocation and Containment

When credential leakage is suspected, revoke/rotate keys, restrict scopes, audit access, and inspect all workloads using them. **Rotating keys** can disrupt services if old instances haven't migrated; coordinate **confidentiality and availability**.

### 27.5. Recovery Is More Than Restarting Servers

After data-corruption incidents, restarting APIs does not prove **data is accurate**. Verify business invariants, reconcile events/transactions, retest permissions, and review user states.

### 27.6. Post-Incident Learning

Postmortems can examine:

- Systemic conditions allowing the error.
- Why alerts did not detect earlier.
- Dependencies that amplified blast radius.
- Actual recovery duration vs. targets.
- Controls, tests, and runbooks to add.

The goal is **improving system design and resilience**, not finding a scapegoat.

## 28. Measuring CIA: From Abstract Goals to Operational Evidence

CIA states goals; verification needs **well-defined evidence**.

### 28.1. Confidentiality Indicators

Useful signals include:

- Count of accounts accessing sensitive data and review cadence.
- Percentage of endpoints/read paths covered by authorization tests.
- Policy-denied requests and anomaly alerts.
- Encryption/key-storage posture matching design.
- Count of exports/backups lacking owners or past retention.

**Zero detected leaks does not prove zero leaks occurred**, since detection may have gaps.

### 28.2. Integrity Indicators

- Invoice/ledger reconciliation pass rates.
- Constraint violations or projection mismatches.
- Idempotency deduplication hits during retries.
- Share of deployed artifacts verified per policy.
- Anomalous audit events detected.

### 28.3. Availability Indicators

- Error rates across **critical user journeys**.
- P95/P99 latency and deadline violations.
- RPS, queue depth, connection pool saturation.
- Downtime / MTTR under defined rules.
- Successful backup restores and freshness in drills.

### 28.4. Computing Availability

If over a 30-day window a service incurs **43.2 minutes of counted SLO downtime**, under a time-based model:

\[
Availability = 1 - \frac{43.2}{30\cdot24\cdot60}
= 1 - \frac{43.2}{43200}=0.999=99.9\%.
\]

This is a **hypothetical mathematical scenario**. Real SLOs may measure **valid requests** instead of wall time, with explicit exclusions and scope. Never substitute arbitrary arithmetic for the agreed SLO definition.

### 28.5. Distinguishing Metrics from Goals

A system with 99.99% uptime that frequently **returns other users' data** is not secure. A system with zero leaks that records **wrong balances** also fails. Metrics must reflect **all three properties** rather than optimizing one in isolation.

## 29. Case Study: A Learning Portal with Accounts and Exams

A learning platform lets students sign in, study lessons, take exams, and view results. Components:

~~~text
Student (browser/mobile)
           |
           v
       API gateway
           |
     +-----+------+
     |            |
  Learning API  Grading worker
     |            |
     +-----+------+
           |
       Database
          |
       Backups
~~~

### 29.1. Assets

| Asset | Confidentiality | Integrity | Availability |
|---|---|---|---|
| Student profiles | High | High | Medium/High |
| Student answers | High prior to policy release | **Very High** | High during exam hours |
| Grades and results | Potentially sensitive | **Very High** | High when viewing/issuing certificates |
| Unpublished exam questions | **Very High** | High | Medium |
| Exam-taking API | Holds private data | High | **Very High** during exam hours |
| Auth signing keys | **Very High** | High | High |
| Backups | High | High | High when recovery needed |

Qualitative ratings are **illustrative**, varying by course type, exam rules, and student rights.

### 29.2. Three Scenarios

**Scenario A — Confidentiality:** Student A views Student B's answers/scores because the API skips ownership checks. Controls include authentication, per-submission authorization, cross-account tests, and minimal response fields.

**Scenario B — Integrity:** An exam gets graded twice after the worker re-receives a message post-timeout, adding points twice. Controls include **job IDs / idempotency**, deterministic state transitions, conditional transactions, and score reconciliation.

**Scenario C — Availability:** Right at exam time, 50,000 students submit nearly simultaneously. Grading queues spike and DB pools saturate. Controls include capacity planning, bounded queues, separating **durable submission ingestion** from **asynchronous grading**, and clear status feedback. Never confirm successful submission before the submission is durably persisted per contract.

### 29.3. Submission Flow with Clear Contract

~~~text
Client sends Submission(id, answers)
            |
            v
Verify authentication / exam permissions
            |
            v
Check deadline / schema / idempotency
            |
            v
Commit submission + receipt state (transaction)
            |
            v
Return trackable submission receipt ID
            |
            v
Grading worker → record score safely
~~~

Defining **when a submission counts as accepted** protects integrity and perceived availability, especially when networks or workers fail.

### 29.4. Limiting Examiner Access

Graders can view submissions for courses assigned to them, yet need not read unrelated profiles or edit grades across every exam. Enforce **role + scope** authorization, audit grade edits, and require approval workflows for sensitive actions.

### 29.5. Backups and Recovery Needs

If failure strikes after students submit, restoring to a pre-exam snapshot destroys submissions. Establish **appropriate RPO, transaction logs / recovery paths, and submission ID reconciliation**, rather than relying solely on "we have a replica."

## 30. Turning CIA Requirements into Testable Conditions

Statements like "the system must have good security" are hard to verify. Replace them with **concrete, scoped, testable requirements**.

### 30.1. Confidentiality Requirement Example

> "A user may only view their own submissions; instructors may view submissions for assigned courses; all other accounts must be denied per policy."

Illustrative Python test snippet using **mock objects**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Submission:
    submission_id: str
    student_id: str
    course_id: str

def can_view_submission(
    actor_id: str,
    submission: Submission,
    assigned_course_ids: frozenset[str],
) -> bool:
    if actor_id == submission.student_id:
        return True
    return submission.course_id in assigned_course_ids

record = Submission("s-77", "student-A", "course-X")
assert can_view_submission("student-A", record, frozenset())
assert not can_view_submission("student-B", record, frozenset())
assert can_view_submission("teacher-C", record, frozenset({"course-X"}))
~~~

**Example limits:** `assigned_course_ids` must come from a **trusted authorization store** bound to `actor_id`, never caller-supplied. Production systems also require authentication, course status, field filtering, delegation, and auditing. These `assert` statements express **expected outcomes**, not verified execution here.

### 30.2. Integrity Requirement Example

> "One submission has at most one accepted record per `submission_id` under rules; retries with the same ID do not increase accepted count."

Check across business logic and DB layers:

~~~text
Submit ID x → accepted
Resubmit ID x with identical payload → return stored result
Resubmit ID x with different payload → conflict response per policy
Unique submission count after all three → still 1
~~~

In the DB, combine **unique constraints** on IDs with proper transaction/idempotency logic. Never rely solely on an in-memory `if id not in set` inside each app instance, as multiple instances race.

### 30.3. Availability Requirement Example

> "During exams, valid submission requests receive a durable confirmation code within committed time bounds, or a clear error enabling recovery."

Checks:

- Load test at expected concurrency.
- Simulate losing one app instance.
- Verify acknowledged submission count equals committed DB records.
- Test full queues, timeouts, retries, and idempotency.
- Measure p95/p99 latency and failure rates over the SLO window.

### 30.4. Property-Based Thinking

Some invariants can be written formally:

\[
\forall s,\ r:\quad
\neg Authorized(s,\mathrm{read},r)\Rightarrow \neg Disclose(s,r).
\]

\[
\forall k:\quad
\text{Repeated } Apply(k)\text{ still produces only one business effect per contract}.
\]

These express **design goals**, not automatic proof that an implementation achieves them. Practical tests must define what constitutes **disclose**, equivalent effects, and valid exceptions.

### 30.5. Combining Unit, Integration, and Chaos/Recovery Tests

| Test Type | Question |
|---|---|
| Unit | Do authorization or calculation functions behave right on sample inputs? |
| Integration | Do API + DB + IAM enforce permissions/transactions per contract? |
| Concurrency | Do concurrent writes preserve invariants? |
| Contract | Do different client/producer/consumer versions interpret payloads safely? |
| Security review/test | Are any trust boundaries or permissions missing? |
| Load/soak | Under sustained load, do resources exhaust or latencies breach SLO? |
| Recovery rehearsal | After node loss or restore, do data and functionality recover properly? |

Disruptive testing runs only in **authorized environments, scopes, and windows**, with rollback plans. Never break production merely to prove a concept.

## 31. Trade-Offs Requiring Explicit Decisions, Not Avoidance

Information security involves trade-offs in performance, cost, user experience, and operability.

### 31.1. Confidentiality vs. Serviceability

Encryption adds key management and processing overhead. An unavailable key can prevent the app from **reading data even while the DB is healthy**. Plan **key-service availability, permissions, and rotation**, instead of turning off encryption on error.

### 31.2. Integrity vs. Latency

Strong consistency or multi-replica confirmations may add latency or network round trips. Lowering latency by skipping mandatory checks can let the app **commit corrupt data**. Choose consistency based on **business invariants** and validate with tests.

### 31.3. Availability vs. Access Control

An external auth outage can prevent logins. Some flows support **scoped degraded modes** (such as viewing cached public content), yet must never permit altering balances or reading private profiles **without authorization** just to raise `200` rates.

### 31.4. Log Confidentiality vs. Investigation Capability

Logging too little hinders debugging; logging too much risks secret exposure and storage cost. Design **useful tracing fields**, masking, access restrictions, retention, and log reliability under one unified policy.

### 31.5. Numerous Backups vs. Data Proliferation Risk

More backups improve resilience while multiplying copies of sensitive data. Require **encryption, permissions, lifecycle rules, restore drills, and copy inventories**. Never optimize availability via uncontrolled endless copying.

### 31.6. Error Transparency

APIs must give clients enough info to handle errors, yet **never expose stack traces, secrets, DB queries, or unneeded internal details**. Operators can read details inside secured logs; clients receive clean error codes and messages.

### 31.7. No Universal Optimal Setting Exists

Encryption strength, log retention, recovery times, auth layers, and rate limits must fit **asset value, user rights, SLOs, applicable laws, and system capacity**. "Maximize everything everywhere" is neither practical nor always safer.

## 32. Common Misconceptions

| Misconception | Why Incorrect | Accurate Perspective |
|---|---|---|
| "CIA are three software products." | They are three **protection goals** | Choose controls per asset |
| "Public data needs no security." | Still needs integrity and availability | Assess each property |
| "No leaks means the system is safe." | Balances can be wrong or service down | Evaluate all of CIA |
| "Integrity means data never changes." | Valid updates are essential | Protect changes per rules |
| "Availability means ping succeeds." | Business features can still fail | Measure user journeys |
| "Replicas are automatically backups." | Replicas propagate deletions/corruption | Historical backups and restore tests |
| "Encryption makes everything safe." | Endpoints/logs/permissions can leak data | Controls across lifecycle |
| "Hashing always keeps data secret." | Hashes don't encrypt; guessable inputs fail | Choose primitive by goal |
| "Checksums prove data origin." | Modifiers can recompute checksums | Use MAC/signatures per trust model |
| "TLS to proxy means TLS to app." | Proxy may decrypt traffic | Inspect every hop |
| "Authentication suffices to view data." | Resource authorization is needed | Check subject–action–resource |
| "Internal networks are always trusted." | Misconfigs and leaked credentials happen | Trust boundaries and identity |
| "Making a service admin fixes errors." | Expands blast radius | Least privilege |
| "Support role can view any customer." | Needs scope and purpose | RBAC + resource authorization |
| "Test copies don't matter." | May contain real production data | Inventory and protect equivalently |
| "`.txt` files are never sensitive." | Content determines sensitivity | Data classification |
| "No incidents means zero risk." | Controls may fail to detect | Risk and detection differ |
| "Risk score 15 is exactly 50% worse than 10." | Ordinal scales aren't probability ratios | Treat scores as prioritization aids |
| "All risks come from hackers." | Human error, hardware, nature | Broad threat modeling |
| "A WAF removes need for backend authz." | WAF lacks full ownership context | Authorize where logic lives |
| "One DB transaction covers network calls." | DB and brokers/payments differ | Idempotency and end-to-end protocols |
| "Timeout means DB didn't commit." | Commit may finish before response drops | Query state / idempotent retry |
| "Deploying newest code immediately is safer." | Can break compatibility/availability | Tested patch management |
| "Cloud handles all security." | Responsibility is shared by service | Manage IAM, data, configs |
| "Log as much as possible." | Logs can capture tokens/PII | Minimize, mask, set retention |
| "3 hours down is fine if data survives." | SLOs depend on user need | Define availability targets |
| "5-minute backups guarantee 5-minute RPO." | Must check restore/logs/consistency | Rehearse recovery |
| "MFA stops endpoint data leaks." | Authorization bugs still persist | Layered controls |
| "Authorized users can use data for anything." | Privacy limits purpose/retention | Both privacy and security required |
| "One perfect defense layer suffices." | Assuming zero bugs in one place is brittle | Defense in depth |
| "Risk can reach literally 0." | Uncertainty/dependencies remain | Residual risk and risk owners |
| "Fast `200` responses prove security." | Could leak users or wrong balances | Measure CIA and correctness |
| "Tools eliminate need for asset owners." | Tools can't decide business impact | Asset owners and accountability |

## 33. Practice Exercises

Attempt each exercise before reading the solutions. Numbers and systems here are **hypothetical for learning**, not audited enterprise data. For architecture questions, specify **scope, authorized actors, and assumptions** rather than promising absolute security.

**Exercise 1 — CIA.** Write the full English terms and Vietnamese meanings for C, I, and A (or explain their core meanings cleanly).

**Exercise 2 — Order leak.** Logged-in User A reads User B's order. Which CIA property is directly violated? Is authentication necessarily broken?

**Exercise 3 — Price bug.** A bug drops a product price undetected from 100,000 VND to 10,000 VND while pages still load fast. Which property is primarily violated?

**Exercise 4 — Outage.** The ordering service is down for 2 hours, yet every record remains intact and unleaked. Which property is directly affected? Can we conclude the other two were also lost?

**Exercise 5 — Integrity vs. immutability.** Why isn't changing order status from `PENDING` to `PAID` after payment confirmation by default an integrity violation?

**Exercise 6 — Availability vs. durability.** A database is unreachable for 10 minutes while committed data stays safe, whereas a cache acknowledges writes and loses them on crash. Distinguish both via availability and durability.

**Exercise 7 — Multi-dimensional CIA.** An employee accidentally drops the orders table. Name at least two CIA properties potentially impacted; why isn't confidentiality necessarily lost?

**Exercise 8 — Non-data assets.** Beyond the database, list five assets needing protection in a web application.

**Exercise 9 — Owner vs. custodian.** Who decides acceptable hours of lost transactions, and who configures backups? Why must both roles coordinate?

**Exercise 10 — Public data.** A user guide is published openly. Can all security controls be removed for that file? Why or why not?

**Exercise 11 — Shadow assets.** Staff export customer records to a CSV on a personal laptop. Why must that CSV enter the asset assessment scope?

**Exercise 12 — Data classification.** `debug.txt` holds an access token while `catalog.json` holds only public product names. Which needs tighter confidentiality controls, and why?

**Exercise 13 — Lifecycle.** Name six stages/activities in the data lifecycle requiring security consideration.

**Exercise 14 — At rest / in transit / in use.** A token is encrypted on disk and over TLS, yet printed to application logs. Are the first two states enough?

**Exercise 15 — Risk vocabulary.** Distinguish asset, threat, vulnerability, incident, and impact using an API example.

**Exercise 16 — Accidental bugs.** An unsynchronized transaction lets two shoppers over-reserve stock. Can this be a security/integrity issue with no attacker?

**Exercise 17 — Likelihood and impact.** Why isn't a frequent low-impact issue automatically prioritized above a rare catastrophic risk?

**Exercise 18 — Risk score.** Using the illustrative formula with likelihood 4 and impact 3, what is the score? Can 12 be interpreted as a 12% probability of loss?

**Exercise 19 — Inherent/residual risk.** Distinguish both terms and explain why MFA does not reduce residual risk to 0.

**Exercise 20 — Trust boundary.** An API reads `user_id` directly from a JSON request body to check order ownership without inspecting a session token. Where is the mistake?

**Exercise 21 — Client IP headers.** Why shouldn't a server blindly trust `X-Forwarded-For` sent by HTTP clients for rate limiting?

**Exercise 22 — DFD.** Given browser → API → DB and API → logs, identify external entities, processes, stores, and at least two trust boundaries.

**Exercise 23 — STRIDE.** List all six letters and match each to impersonation, tampering, deniability, information leak, disruption, and privilege escalation.

**Exercise 24 — Defense in depth.** Why doesn't a firewall/WAF alone prove an ordering API is secure? Name at least three additional layers.

**Exercise 25 — Least privilege.** A catalog-reading service has `DROP TABLE orders`. Is that appropriate? Suggest a replacement.

**Exercise 26 — RBAC/ABAC.** Role `teacher` views exams only for courses assigned to them. Why is a plain role name alone often insufficient?

**Exercise 27 — MFA.** Does enabling MFA for admins eliminate an API bug returning User B's profile to User A? Why?

**Exercise 28 — Encryption vs. hashing.** Distinguish encryption and hashing. Should an unsalted fast hash alone protect guessable passwords?

**Exercise 29 — Checksum vs. MAC.** If an attacker alters both data and checksum, does CRC prove trusted origin? What mechanism resists intentional modification?

**Exercise 30 — TLS termination.** Browsers speak HTTPS to edge; edge speaks HTTP to app. Is TLS active on edge→app? What changes protect that hop?

**Exercise 31 — Cryptographic keys.** Why does logging decryption keys undermine confidentiality even when using strong encryption algorithms?

**Exercise 32 — Validation.** `quantity=3` is a positive integer. Does type and \(quantity>0\) checking alone ensure buyer permission, stock sufficiency, and accurate total price?

**Exercise 33 — Concurrency.** Stock is 5; two buyers ask for 4 and 3; both read 5 and accept. Name the flaw and how to enforce the invariant at commit.

**Exercise 34 — Idempotency.** Client sends `POST /orders`, server commits, response drops. Why can retrying with a brand-new ID create two orders?

**Exercise 35 — SQL.** Looking up an order by user-provided `order_id`: string concatenation or parameterized query? Does that replace order-level authorization?

**Exercise 36 — Availability.** App A and App B run on separate servers sharing DB X. If DB X fails, why can't two apps keep ordering available?

**Exercise 37 — Backpressure.** Producer sends 450 req/s, consumer processes 300/s for 20 seconds, starting empty with an unbounded queue. How much does backlog grow in the simple model?

**Exercise 38 — RPO/RTO.** Distinguish both goals. Does backing up every 10 minutes automatically prove recovery within 15 minutes?

**Exercise 39 — Replication.** Why don't three synchronous replicas guarantee recovering a row accidentally deleted yesterday?

**Exercise 40 — Cloud.** A managed DB handles hardware maintenance via the provider. Can the customer ignore IAM, backup policies, and app permission checks?

**Exercise 41 — Privacy.** A system encrypts every profile yet collects unneeded fields and retains them forever. Can privacy problems still exist?

**Exercise 42 — Logging.** Error records log raw `Authorization` tokens for quick debugging. Why avoid this? Suggest safe investigation alternatives.

**Exercise 43 — SLO math.** Over 30 days there are 43.2 minutes of counted downtime. Compute illustrative availability; why must "downtime" still be strictly defined?

**Exercise 44 — Incident response.** A DB credential is suspected leaked. Outline defensive steps to contain, recover, and verify without causing needless outages.

**Exercise 45 — Integrated scenario.** A learning portal handles private exams, exact grades, and 50,000 near-simultaneous submissions. Build an assets/CIA table, list three risks, choose preventive–detective–recovery controls, and explain how to avoid returning "submission succeeded" before durable persistence per contract.

## 34. Solutions and Reasoning

### 34.1. CIA and Assets (Exercises 1–14)

1. **C — Confidentiality:** disclose information only to authorized subjects. **I — Integrity:** prevent unauthorized or rule-breaking modifications to data/behavior. **A — Availability:** keep assets/features usable by authorized parties within acceptable time when needed. These are **goals**, not software names.
2. **Confidentiality** is violated because B never authorized A to read the order. A's authentication **may be completely valid**; the bug usually sits in **resource-level authorization**. A valid user cannot read all orders.
3. Primarily **integrity**: price data and business correctness fail. Page-level availability may look high since responses stay fast; confidentiality isn't necessarily harmed.
4. **Availability** is directly impacted. By the prompt, there is no evidence confidentiality or integrity failed. Analyze each property rather than assuming one event breaks all three.
5. Integrity does not forbid valid updates. Once payment is confirmed and state transitions follow rules, `PENDING→PAID` is **an integrity-preserving change**. The problem is transitions **outside protocol or authority**.
6. A DB down for 10 minutes while committed rows remain safe shows **lowered availability while durability holds**. A memory buffer acknowledging writes then losing them on crash has **temporary availability** lacking **durability of committed results**. The two goals differ.
7. Accidental deletion harms **integrity** (records destroyed outside rules) and **availability** (data cannot be served). Confidentiality is **not automatically lost** since deletion doesn't necessarily disclose records externally.
8. Examples: API/service, IAM accounts, private keys, CI/CD pipeline, source code, DNS, routers, backups, caches, internal docs. Pick at least five and explain value: control authority, service delivery, or holding valuable data.
9. The **business asset/risk owner** decides maximum tolerable loss and recovery goals; the **technical/DB/operations custodian** designs backups and restore workflows. Coordination is necessary because technical realities may constrain or miss business goals.
10. **No.** Public content needs no confidentiality after release, yet still needs **integrity** (preventing replacement with forged content) and **availability** (reachable by users). Before release, draft versions also carry confidentiality needs.
11. The CSV is a **new copy** of customer data holding PII outside the primary DB. Personal laptop risks, sharing, cloud sync, retention, and deletion apply; inventory and govern exports rather than treating them as harmless.
12. **`debug.txt` with a token** requires stricter confidentiality because tokens grant access. **Content and granted authority** drive classification, not extensions or formats.
13. Stages include: **collection/creation**, **validation and storage**, **processing/use**, **transmission/sharing**, **archival/backup**, and **deletion/disposal or policy retention**. Each carries distinct copies, permissions, and owners.
14. **Not enough.** Plaintext tokens in logs at processing time (**in use / observability**) can be abused by log readers. Apply redaction/masking, restrict log permissions, stop logging secrets, and establish leak revocation workflows.

### 34.2. Threats, Risks, and Access Control (Exercises 15–27)

15. Example: **asset** = private order; **threat** = unauthorized access; **vulnerability** = API skips owner check; **incident** = A viewed B's order; **impact** = data leak, lost trust. Having a vulnerability does not automatically imply an incident happened.
16. **Yes.** Concurrent transactions can reserve past available stock, corrupting business records with no attacker. Integrity covers accidental/concurrency bugs, not only deliberate tampering.
17. Priority must consider **likelihood, impact, asset value, and current controls**. A rare event severely affecting sensitive data or core transactions can warrant highest priority. Do not rank by frequency alone.
18. Illustrative score is \(4\times3=\boxed{12}\). **No**, never read 12 as 12%: 1–5 are hypothetical ordinal ratings whose product yields neither probability nor exact financial loss.
19. **Inherent risk** is pre-control risk under assessment scope; **residual risk** remains after controls. MFA lowers some impersonation risk, yet token theft, authorization bugs, weak recovery, phishing, or other flaws remain. Residual risk is never zero by default.
20. The app trusts **caller-provided `user_id`** across the trust boundary as if authenticated. Extract identity from verified trusted auth context and verify **per-order ownership**, never trusting body fields for ownership.
21. Clients can forge `X-Forwarded-For`. Using it directly as verified IP undermines rate limits. Trust headers only from **recognized proxies following a strict append/normalization chain**; handle direct connections separately.
22. **External entity:** browser. **Process:** API. **Stores:** database and log system. **Flows:** requests, SQL reads/writes, log events. **Boundaries:** Internet→API and API→database; optionally API→log/monitoring if privilege/admin domains differ.
23. **S = Spoofing** (impersonation), **T = Tampering** (modification), **R = Repudiation** (deniability), **I = Information Disclosure** (data leak), **D = Denial of Service** (disruption), **E = Elevation of Privilege** (privilege escalation). It is a prompting framework, not exhaustive of every business bug.
24. A firewall/WAF lacks full order/ownership rules. Add **API authentication and authorization**, **validation/invariants/transactions** protecting money/stock, **least-privilege DB rights**, **audits/metrics**, and **backups/recovery**. No layer substitutes for all others.
25. **Inappropriate** for least privilege. Grant the catalog service SELECT on needed tables/views or use a read-only API; never grant DDL or order-table deletion. Separate admin identities/workflows are needed for administrative actions.
26. Role `teacher` merely identifies instructor status, not **assigned courses**. Enforce **resource scope/attributes** or course-bound role assignments, separating view and edit permissions.
27. **No.** MFA mitigates certain admin impersonation vectors, not missing owner checks on APIs. Authenticated User A still must not receive User B's profile; fix authorization and add cross-account tests.

### 34.3. Cryptography, Data, and Availability (Exercises 28–40)

28. **Encryption** uses keys and decryption to protect content confidentiality; **hashing** produces one-way digests without decryption and does not shield guessable inputs. Protect passwords via **dedicated password hashing/KDF with unique salts and proper cost parameters**, never fast unsalted hashes or plaintext.
29. **No.** Checksums/CRCs can be recomputed when content changes, proving nothing against intentional modification. Use a **keyed MAC or digital signature** under a sound trust and key-management model; add authenticated encryption if content must also stay secret.
30. **No.** TLS ends at the edge, while edge→app is plain HTTP. Protect that hop with **TLS/mTLS between edge and app**, endpoint verification, and certificate/key management—or an appropriate pass-through design. Never label two separate hops one end-to-end TLS connection.
31. Log readers can obtain the **decryption key** and read ciphertext protected by it. Secret management, least privilege, avoiding key logging, rotation/revocation, and key-access auditing matter just as much as algorithm choice.
32. **No.** Positive values merely validate input domain. You must still verify buyer authorization, pricing/discounts, stock at commit time, and business constraints. Frontend or input validation alone cannot ensure transaction integrity.
33. Accepting both from snapshot 5 causes **overselling**: \(4+3=7>5\). Enforce conditional updates, transactions, locks, or single-writer patterns so **commit succeeds only when `remaining>=requested` on current state**, updating related tables atomically.
34. The first request may have created the order and committed while its response dropped. Retrying with a new ID makes the server treat it as **a brand-new request**, creating duplicates. Use a **consistent idempotency key, persist outcomes transactionally, and query status** before retrying.
35. Use **parameterized queries** per driver so inputs act purely as values, not SQL syntax. Yet this **does not provide authorization**: verify the user's right to access that returned order per policy or integrate ownership safely into the query.
36. **DB X is a shared dependency**. Both apps may stay alive, yet without mandatory DB reads/writes, ordering fails. Plan failover/replication per policy, DB recovery, and degraded modes that avoid misstating order state.
37. Under steady rates, backlog increases by \((450-300)\times20=\boxed{3000}\) requests. Bounded queues or load shedding alter real outcomes; this calculation simply reflects arrival-vs.-service mismatch when unbounded.
38. **RPO** is acceptable data loss back to recovery point; **RTO** is target recovery duration. Backing up every 10 minutes does not automatically prove a 15-minute RTO because recovery requires **restore, log replay, service startup, data validation, and permission checks**; RPO also depends on consistency and post-backup writes.
39. Replication copies **accidental DELETEs** to every replica, removing the row across all three. Historical backups/PITR plus reconciliation workflows support recovery; replicas address select availability failures, not accidental deletes.
40. **No.** Provider hardware maintenance does not set correct IAM, data visibility, retention, backup plans, or app authorization. Shared responsibility depends on service and contract; product teams own their layers.

### 34.4. Privacy, Observability, and Integrated Scenario (Exercises 41–45)

41. **Yes.** Technical encryption and access control shield against unauthorized access, yet collecting excessive data or retaining it indefinitely violates **privacy and retention principles**. Evaluate processing purposes, minimization, lifetimes, rights, and policy rules.
42. Tokens in logs allow log readers to **impersonate accounts** or leak via log shippers, exports, and debug screens. Log **request IDs, error codes, needed metadata, masked fields, least-privilege log access, and retention limits**, omitting raw secrets.
43. 30 days equals \(30\times24\times60=43\,200\) minutes. Time-based availability is \(1-43.2/43200=0.999=\boxed{99.9\%}\). Specify **measurement window, measured journeys, data sources, outage definitions, and exclusions**; request-based SLOs can yield different numbers.
44. Defensive steps: **verify alert and scope**, **restrict credential privileges/usages**, **plan rotation/revocation maintaining availability**, migrate workloads to new credentials, inspect audits/logs and data access, assess impact, verify app/DB health and that anomalous activity stopped. If data tampering is possible, run **integrity reconciliation**, never stopping at a password change alone. Follow official runbooks and approvers.
45. Viable design:

    **Assets and CIA:** student submissions/profiles need owner-scoped **confidentiality**; scores and results need **very high integrity**; the submission API needs **high availability during exams**; auth keys/backups need confidentiality and recoverability. All "high" ratings are relative and business-defined.

    **Three main risks:** (a) reading others' answers/scores via missing authorization; (b) duplicate submissions/grading or mis-scoring under retries/concurrency; (c) overload/outage dropping submissions during exams.

    **Preventive:** auth/authz scoped by resource/course; minimal response payloads; transactional submission persistence with unique/idempotency keys; bounded queues, capacity planning, and rate limiting; backups and least privilege.

    **Detective:** audits keyed by request/submission ID, authz failure spikes, deduplication metrics, submission–score reconciliation; p95/p99 latency, queue depth, DB pool saturation, and endpoint error rates.

    **Recovery:** documented runbooks, restore drills matching RPO/RTO, idempotent grading replay, submission-ID reconciliation, and timeout handling preserving correctness.

    **Confirmation point:** return **"submission received"** only after the submission (and downstream metadata) **commits durably per contract**. Asynchronous grading follows under status `PENDING_GRADE`. If a response drops post-commit, clients query by **submission ID** rather than creating duplicate entries.

## 35. Self-Assessment Checklist and Summary

- [ ] I recall the full names and meanings of **Confidentiality, Integrity, Availability**.
- [ ] I distinguish **protection goals** from **implementation tools**.
- [ ] I can give an example where **confidentiality fails while integrity and availability remain intact**.
- [ ] I understand integrity allows **authorized valid changes**, not "never changing."
- [ ] I distinguish **availability** from **durability**.
- [ ] I know public pages still need integrity and availability protection.
- [ ] I recognize **data, accounts, credentials, infrastructure, source code, pipelines, and backups** as assets.
- [ ] I distinguish **asset owner** from **technical custodian**.
- [ ] I can draft an asset inventory covering owners, locations, data, CIA, dependencies, and controls.
- [ ] I know exports, logs, caches, and test datasets can carry copies needing protection.
- [ ] I classify data by **content and impact**, not file extensions.
- [ ] I can explain the lifecycle **collect–process–transmit–store–back up–dispose**.
- [ ] I distinguish data **at rest, in transit, and in use**.
- [ ] I understand disk encryption and TLS do not automatically protect data after app decryption.
- [ ] I distinguish **asset, threat, vulnerability, incident, and impact**.
- [ ] I know risks stem from **human error, natural disasters, and infrastructure faults**, not only attackers.
- [ ] I know qualitative risk scores are not **statistical probabilities**.
- [ ] I distinguish **inherent** and **residual risk**, and know a risk owner is required.
- [ ] I can draw a simple DFD and identify **trust boundaries**.
- [ ] I never trust client data merely because it appears in HTTP headers or JSON.
- [ ] I treat STRIDE as a **question framework**, not a list of every bug.
- [ ] I distinguish **preventive, detective, corrective, and recovery** controls.
- [ ] I understand **defense in depth** and **least privilege**.
- [ ] I distinguish **authentication** from resource-level **authorization**.
- [ ] I know RBAC often needs resource scopes/attributes for decisions.
- [ ] I know MFA does not resolve API authorization flaws.
- [ ] I distinguish **encryption, hashing, checksums, MACs, signatures, and AEAD** by purpose.
- [ ] I avoid fast unsalted hashes for password protection.
- [ ] I know managing **keys and secrets** matters as much as algorithm choice.
- [ ] I can identify endpoints and trust boundaries across every TLS hop.
- [ ] I know transactions and conditional updates enforce invariants under concurrent writes.
- [ ] I recognize **timeout does not imply uncommitted**; idempotency is required.
- [ ] I know parameterized SQL **does not replace authorization**.
- [ ] I understand OS privileges, process isolation, quotas, and tested patching.
- [ ] I know DB replicas do not replace backups and replicate corrupt writes.
- [ ] I can estimate backlog from \(\lambda-\mu\) in a simple model.
- [ ] I can explain **RPO, RTO**, and why recovery drills are mandatory.
- [ ] I know redundant apps can still fail together on a **shared dependency**.
- [ ] I understand **shared responsibility** in cloud deployments.
- [ ] I distinguish **privacy** from CIA and understand data minimization/retention.
- [ ] I understand choosing among **mitigate, avoid, transfer, or accept risk**.
- [ ] I distinguish events, alerts, and incidents and know the response workflow.
- [ ] I know logs aid investigation yet are sensitive assets themselves.
- [ ] I measure CIA via **tests, metrics, audits, reconciliation, and restore rehearsals**.
- [ ] I compute availability over a **defined measurement scope**.
- [ ] I can create a basic threat model for a web/API system.
- [ ] I can turn a CIA requirement into **clear testable conditions**.
- [ ] I can design protections for a learning portal with exams, grades, and high traffic **without trading correctness for fast `200` responses**.

**Core takeaway:** information security starts by knowing **which assets carry value, who is allowed to do what, and what can cause harm**. The **confidentiality–integrity–availability** triad offers three complementary lenses for defining requirements: data reaches only authorized parties, changes preserve rules, and services work when needed. Those goals are realized through **data classification, trust boundaries, authorization, cryptography, transactions, load limiting, backups, auditing, incident response, and testing**. No single product or check proves a system is "secure"; evaluate **the full asset lifecycle, control effectiveness, and residual risk** using explicit conditions and concrete evidence.
