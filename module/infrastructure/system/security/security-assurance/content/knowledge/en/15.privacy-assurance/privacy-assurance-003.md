# Sensitive data – Identifying and assuring protection of sensitive data

## Learning objectives

After this lesson, you can:

- Explain **sensitive data** within the scope of **privacy assurance**; distinguish personal data, personal data requiring heightened protection, confidential business data, credentials, and **contextually** sensitive data.
- Classify data based on **processing purpose, identifiability, linkability, harm potential, authorized subjects, and applicable legal context**, rather than relying solely on column names.
- Build a **data inventory**, data flow diagrams, and trust boundaries; detect sensitive data in APIs, databases, caches, queues, logs, traces, analytics, AI, backups, test environments, and third parties.
- Select security/privacy controls for **collection, use, sharing, retention, access, encryption, masking, pseudonymization, deletion, and incident response**.
- Design verifiable requirements and tests, including **positive/negative authorization**, preventing log leakage, tenant isolation, copy lifecycles, and secret/key governance.
- Build a **security assurance** record following **risk → objective → requirement → control → test → evidence → finding → remediation/retest**, tied to the exact version and operational environment.
- Identify decision roles, exception scenarios, reassessment triggers, and monitoring metrics, without equating "having a policy" with "proven control effectiveness".

## 1. What is sensitive data?

**Sensitive data** is data whose unauthorized access, disclosure, combination, modification, or out-of-scope processing can cause significant impact on individuals, organizations, business operations, or systems. In **privacy assurance**, the focus is on **rights, interests, and impacts on the people to whom the data relates**, while examining security and governance requirements to control risk.

There is no single list of "sensitive data" applying to every company, industry, and country. A data field must be evaluated according to **actually applicable regulations, processing purpose and context, identifiability, and consequences if misused**.

For example:

- Home address combined with purchase history can reveal personal habits and increase risk upon leakage.
- A seemingly harmless internal identifier may connect to customer data in another system.
- Time-series location data can infer residence, habits, or presence at a sensitive venue.
- Health, biometric, financial status, and certain private-life information typically demand heightened review and protection.
- An access token is not necessarily "personal data" by content, yet it is a **critical security secret** because anyone holding the token can access personal data.

In module **SECURITY_SECURITY_ASSURANCE**, the goal is to establish an **evidence-based** evaluation method proving the system meets security objectives: from risk assessment and requirements to security controls, testing, auditing, and remediation. For sensitive data, you must prove **data is processed within scope, by authorized actors, for approved purposes, within retention limits, and with appropriate protections**, not merely checking an "encrypted" box.

### Distinguishing terminology

| Term | Focus | Assessment note |
|---|---|---|
| **Personal data** | Data relating to an identified or identifiable individual under applicable rules | Can be indirectly identifying when combining multiple sources |
| **Sensitive personal data / special categories** | Categories of personal data determined by applicable texts or organization to need higher protection | Categories, conditions, and obligations **depend on jurisdiction**; do not infer a single global list |
| **Confidential business data** | Trade secrets, contracts, strategy, corporate assets | Can be highly sensitive even if unrelated to individuals |
| **Credentials / secrets** | Private keys, passwords, API keys, bearer tokens, recovery codes | Must be protected as they grant access; do not log or export as "evidence" |
| **Derived/inferred data** | Risk scores, classification profiles, inferred data, embeddings | Must evaluate ability to infer sensitive info or link identities |
| **Pseudonymized data** | Data with identifiers replaced while still linkable | **Does not automatically** become anonymized data |
| **Anonymized data** | Data processed to no longer be identifiable under appropriate criteria | Must evaluate context and re-identification risk; not just dropping name/email |
| **Masked/redacted data** | Values hidden or truncated at one processing point | Originals may still exist at source, logs, cache, or backups |

**Sensitivity is not merely an attribute of a single field.** Sensitivity can emerge from **relationships** between fields, population scope, precision, historical timeline, and recipient permissions.

## 2. Why privacy assurance must look beyond a static classification table

Organizations often have classification tiers such as Public, Internal, Confidential, Restricted. That is a good foundation, yet insufficient if labels are only placed on databases without checking actual system processing.

### Four additional questions

1. **Who are the data subjects?** Customers, employees, users, partners, children, or people subject to special impact in a specific context.
2. **What conclusions can be inferred?** A set of locations, searches, transaction histories, or metadata can reveal sensitive details even without a column named `healthCondition`.
3. **Who receives and uses the data, and for what purpose?** The same field may be appropriate for customer care yet inappropriate to send to a third-party analytics tool.
4. **What happens if others learn, alter, or mishandle it?** Privacy exposure, discrimination, fraud, unauthorized tracking, risk to individuals, or business consequences.

### Three layers of classification decisions

| Layer | Question | Required output |
|---|---|---|
| **Classification by regulation/obligation** | Which category does data fall under per applicable texts and scope? | Basis/clauses confirmed by accountable role |
| **Classification by content and linkability** | Are there direct/indirect identifiers, inferred data, secrets, or special data groups? | Data catalog, linkability/inference assessment |
| **Classification by context and consequence** | What are the actors, purposes, timing, granularity, recipients, and harm potential? | Risk scenario, impact, control requirements |

**Example:** a string `customerSegment=VIP` may carry little meaning in an aggregate statistic, yet if linked to identity and transaction history, it can affect privacy, service treatment, or ability to infer economic status. Do not classify based solely on the name `segment`.

### Do not turn technical guidance into legal assertions

Privacy protection regimes may impose distinct conditions when processing special data, notices, legal bases, retention, or transfers. **This lesson does not establish universal legal obligations** or fixed retention periods; real designs must be checked by Data/Privacy/Legal Owners per region, contract, industry, and specific situation.

## 3. Identifying sensitive data across the entire lifecycle

A field may be well protected in the primary database yet copied to less monitored places: event buses, caches, DLQs, logs, traces, object storage, test systems, analytics notebooks, AI tools, or vendors.

### Lifecycle map

~~~mermaid
flowchart TD
    SUB["Data subject / authorized source"] --> IN["Collection / API ingestion"]
    IN --> APP["Spring Boot services"]
    APP --> DB[("Database")]
    APP --> CACHE[("Cache / Search")]
    APP --> QUEUE["Queue / DLQ / Events"]
    APP --> OBS["Logs / Traces / Monitoring"]
    APP --> OUT["Exports / File downloads"]
    APP --> VENDOR["Third-party service"]
    DB --> BACKUP[("Backup / DR replicas")]
    QUEUE --> ANALYTICS["Analytics / ML / Feature store"]
    OUT --> USER["Recipients / partners"]
    DB --> PURGE["Retention / deletion"]
    CACHE --> PURGE
    QUEUE --> PURGE
    OBS --> PURGE
    BACKUP --> PURGE
    ANALYTICS --> PURGE
~~~

This is an illustrative DFD. In a real system, each path must specify **assets, actors, trust boundaries, data, purpose, permissions, recipients, duration, and protection methods**.

### Verifiable inventory steps

1. Enumerate **systems and data sources**: schemas, APIs, object stores, brokers, logs, SaaS, pipelines.
2. Gather **approved processing purposes** and lists of data classes/owners.
3. Identify **fields and derived data**: not just obvious PII, but also metadata, join keys, embeddings, scoring.
4. Map **ingress, internal, egress, and copy flows**; record tenant/environment/region/partner boundaries.
5. Inspect **access conditions**: user roles, workload identities, resource policies, debug access, BI queries, operator privileges.
6. Compare **design against actual runtime**: manifests, configs, queries, event schemas, logging flags, sanitized samples.
7. Record **insufficient-evidence areas**: unscanned zones, unresponsive vendors, uninventoried caches, unverified backups.
8. Assign owners and review dates; create triggers when adding fields, services, tenants, regions, or recipients.

### Minimum data inventory template

| Field | Must answer |
|---|---|
| Data class and sensitivity | What data, sensitive under which basis and context? |
| Purpose and approved uses | Why processed; are there secondary-use limits? |
| Data subject and source | Who does it relate to, where collected, is accuracy verified? |
| Store/copy/recipient | Which copies exist and who owns them? |
| Actors and effective permissions | Which users/services/vendors read, modify, transfer, or delete? |
| Protection | Encryption, access, segmentation, redaction, DLP, key governance |
| Retention/deletion | When does purpose end; how are rules/holds/backups handled? |
| Control/evidence refs | Which requirements, tests, and evidence artifacts in which environment? |
| Open gaps | Where has verification not occurred or discrepancies been found? |

**A data dictionary with 100% of field names does not prove 100% of data has been seen**, if raw payloads in logging agents, legacy APIs, or replicas were outside the survey scope.

## 4. Classifying by exposure level and inference risk

### Examples of data to evaluate in applications

| Data | Why it can be sensitive | Common risks |
|---|---|---|
| Name + email + phone number | Can identify/contact individuals | Contact abuse, phishing, linking with other sources |
| Exact address and delivery time | Links location and daily schedule | Tracking, inferring residence/absence |
| Purchase or transaction history | Can reveal preferences and economic status | Behavioral profiling, transaction exposure |
| Health data | Can cause severe harm if misused | Health status exposure, discrimination in some contexts |
| Biometric images or auth templates | Can permanently tie to identity | Identity abuse / hard to rotate if leaked |
| Device, IP, location, ad identifiers | Can link users over time | Tracking, re-identification |
| Fraud score or classification model | Can infer info and affect decisions on individuals | Misuse, logic leakage, bias |
| Customer CSV export | Concentrates many sensitive records in one place | Out-of-scope download, URL valid too long |
| Token/session/secret | Grants access even if not PII itself | Account takeover, bulk access |
| Hash/embedding/feature vector | Can assist recovery/linking of info | Linkability, membership inference depending on system |
| Security audit log | Contains identity, IP, sensitive actions | Activity exposure, tracking profile creation, tampering/deleting evidence |

**A low-risk field alone can become highly sensitive when combined with other groups.** Do not build a classification system relying solely on regex `email|phone|password` and declare all sensitive data managed.

### Derived and inferred data

For example, an ML team builds a churn prediction model from transaction history. The output `churnProbability` may attach to a user ID and combine with income or location data. Even without storing raw transactions in the feature store, the system must assess **profile sensitivity, access permissions, duration, secondary use, and misuse potential**.

An embedding is not harmless simply because humans cannot read it directly. Retrieval, linkage, membership inference, or information recovery risks may exist depending on the model and data. Apply appropriate threat modeling rather than assuming every vector is anonymized data.

## 5. From processing purpose to privacy control objectives

Protecting sensitive data starts with defining **permitted purposes** and **the level of information needed for the purpose**.

Suppose an application needs to display order status.

| Field | View order status | Approved delivery handling | Authorized incident investigation |
|---|---|---|---|
| `orderId` | Needed | Needed | May be needed |
| `status` | Needed | Needed | Case-dependent |
| `customerEmail` | Not by default | May be needed for notification channel | Per investigation scope |
| `deliveryAddress` | Not needed to view status | May be needed for logistics | Only when relevant |
| `paymentDetails` | Not needed | Not by default | Not by default; needs separate scope |
| `fraudRiskScore` | No need to display | Not needed by default | May be relevant but needs authority |
| `auditEventId` | No need to display | Not by default | May be needed for tracing |
| `userAccessToken` | Not needed | Not needed | Never used as raw "evidence" |

From this table, establish objectives:

- **OBJ-PRIV-01:** process only fields necessary for approved use cases.
- **OBJ-CONF-01:** users/services access sensitive data strictly within permission scope.
- **OBJ-INT-01:** data and processing decisions have required source, integrity, and accuracy checks.
- **OBJ-TRACE-01:** privileged actions have audit trails sufficient for investigation without logging excess raw sensitive payloads.
- **OBJ-LIFE-01:** data/copies have lifecycles, retention, and deletion matching purpose/obligations.
- **OBJ-ACCOUNT-01:** claims about privacy controls have clear evidence sources, owners, timestamps, and scope.

**"Needed for business" does not automatically mean "permitted to share with any recipient".** A field needed in the backend may still be barred from UI, logs, analytics, or partners.

## 6. Threat modeling for sensitive data

### Formulating concrete scenarios

| Risk ID | Scenario | Asset/impact | Required control |
|---|---|---|---|
| RISK-SD-01 | Tenant A user retrieves tenant B's record because API only checks generic role | Data confidentiality, privacy | Object/tenant-level authorization, negative tests |
| RISK-SD-02 | API returns extra address/email in DTO and gateway logs raw response | Unnecessary data propagation | DTO allowlist, logging policy, and sampling |
| RISK-SD-03 | Worker uses wildcard IAM role to read every bucket | Workload compromise causes wide data breach | Scoped IAM, workload identity, deny tests |
| RISK-SD-04 | BI export containing identifiers placed in public bucket | Out-of-scope data disclosure | Export approval, storage policy, object lifecycle |
| RISK-SD-05 | Debug trace contains bearer token | User/service impersonation, further access | Never log secrets, rotate, incident response |
| RISK-SD-06 | Pseudonymized dataset joined with uncontrolled mapping table | Identity re-linking | Segregate mappings, purpose/access, re-identification review |
| RISK-SD-07 | Backup restore brings deleted data back into active system | Out-of-lifecycle access | Backup lifecycle, post-restore reconciliation |
| RISK-SD-08 | Vendor holds rights to use data for unapproved purposes | Secondary use and increased exposure | Contract/data-flow review, processor controls, evidence |
| RISK-SD-09 | Internal operator downloads entire customer list when needing one order | Large dataset breach, abuse | Least privilege, query limits, approval/monitoring |
| RISK-SD-10 | Analytics model builds sensitive profile outside purpose | Out-of-purpose classification/inference | Purpose review, derived-data governance, access controls |

### Multi-layer attack path

~~~mermaid
flowchart LR
    A["Attacker steals support credential"] --> B["Support API accepts valid role"]
    B --> C["Missing resource/tenant check"]
    C --> D["Endpoint returns full customer profile"]
    D --> E["Proxy and APM log raw response"]
    E --> F["Log warehouse readable by many"]
    D --> G["CSV export / object storage"]
    F --> H["Leakage, profiling, or misuse"]
    G --> H
~~~

Blocking one branch with TLS **does not fix** the other gaps: object-level authorization, excess payloads, raw response logging, and storage access. A privacy assurance case must identify **the real harm pathways**, rather than just ticking "HTTPS enabled".

### Risk prioritization decisions

Consider **sensitivity, population size, re-linkability, accessible actors, network exposure, exposure duration, blast radius, current control effectiveness, and evidence reliability**. Do not use PII field count alone as a risk score; one field containing biometric identifiers can be more severe than many low-sensitivity configuration fields.

## 7. Data minimization for sensitive data: take and transmit only what is needed

Minimization reduces the amount of data that can be compromised, leaked, or misused. For sensitive data, apply it **at the source and at every boundary**, not just when serializing HTTP responses.

### Implementation guidance

1. **Request:** define request DTOs with allowlists, validate inputs, avoid requesting extra data without purpose.
2. **Business logic:** do not load sensitive fields into memory/cache when the task does not need them.
3. **Database:** use projections and filters by **trusted tenant/resource scope** rather than `SELECT *`.
4. **Response:** dedicated response DTOs per use case, user role, and purpose; never serialize JPA Entities.
5. **Events:** publish schemas by consumer purpose; do not send full customer profiles by default.
6. **Logs/APM:** emit only metadata needed for detection, tracing, and operations; strip raw tokens/payloads.
7. **Analytics:** use appropriate aggregates/precision; assess small cohorts and re-identification risk.
8. **Export:** select exact columns, population, permissions, link expiry, and storage location.
9. **Copies:** reduce dataflows and ownerless copies; apply retention/deletion to stale data.

### Why a small DTO alone is insufficient

If a controller builds `CustomerView(email=null)` yet the repository loaded full health/address history, APM logs still record raw entities, or an event consumer receives the full profile, only the **HTTP response** was minimized. You cannot conclude **end-to-end minimization PASS**.

### How to record a decision

Each sensitive field should have:
- Data class ID, content description, usage locations, and source.
- Processing purpose/basis confirmed by accountable party.
- Actors/recipients needing the field; permission grant method and duration.
- Less granular alternatives considered and rationale for accepting/rejecting.
- Reviewer and policy/data contract version.
- Tests/evidence in relevant environments, plus limitations needing further review.

## 8. Access protection: authorization, purpose, and field-level disclosure

**Authentication** answers "who is calling?". **Authorization** answers "what can this person/service do on which resource?". For sensitive data, also check **approved purpose and permitted disclosure scope**.

### Examples of the distinction

- A support agent may view `orderStatus` to assist, yet does not automatically get to load `customerHealthRecord` if such data exists.
- A user may view **their own profile** when authenticated, yet cannot edit someone else's profile simply by changing `customerId`.
- A background worker may process data for an approved job, yet must not freely read the entire customer table.
- An auditor needs to inspect certain events to prove controls, yet does not necessarily need raw tokens, passwords, or payloads.

### Policy decisions should evaluate multiple attributes

| Attribute | Example | Failure if omitted |
|---|---|---|
| Authenticated principal | Trusted user/workload ID | Trusting `X-User-ID` from client |
| Role and effective permissions | Support agent, case reviewer, customer owner | Relying only on generic role names |
| Resource and ownership | Which tenant/person owns the record | BOLA/IDOR, cross-tenant leak |
| Sensitivity label | Restricted, special handling, secret | One policy for all data classes |
| Purpose/case context | Approved support case, self-service action | Trusting client-supplied `purpose=support` string |
| Session/device/risk | Authn level, timing, access conditions if needed | Using stale sessions/emergency paths outside policy |
| Data contract | Fields allowed to be displayed | Endpoint returns full entity |
| Audit/approval | Who authorized and why | Untraced special privileges |

**A `purpose` string in an API is not a trusted basis.** If an endpoint accepts `purpose=incident` from a client and grants access to sensitive records, that is an escalation path. Case assignment, approval, and caller identity must be **verified server-side** from an authoritative system.

### Separation of duties

Someone able to create datasets, grant access permissions, and delete audit logs can conceal data misuse. Separation of duties (SoD) controls should examine both **cloud/IAM technical privileges and business permissions**, time-bound emergency exceptions, approvers, and post-use evidence.

## 9. Java 17 / Spring Boot: sensitive contact disclosure decisions

The example below illustrates **a policy deciding when full contact info may be returned**. It does not make legal conclusions on lawful bases and does not trust a self-declared `purpose` field from a request as authorization.

### 9.1. Pure Java policy, independently testable

~~~java
import java.util.Objects;

public final class ContactDisclosurePolicy {

    public enum Purpose {
        SELF_SERVICE,
        APPROVED_SUPPORT_CASE
    }

    public record Actor(
            String principalId,
            String tenantId,
            boolean authenticated,
            boolean trainedSupportOperator) {}

    public record Subject(
            String principalId,
            String tenantId) {}

    public boolean mayDiscloseRawContact(
            Actor actor,
            Subject subject,
            Purpose purpose,
            boolean caseVerifiedByServer) {

        Objects.requireNonNull(actor, "actor");
        Objects.requireNonNull(subject, "subject");
        Objects.requireNonNull(purpose, "purpose");

        if (!actor.authenticated()) {
            return false;
        }
        if (actor.tenantId() == null ||
                !actor.tenantId().equals(subject.tenantId())) {
            return false;
        }

        // Self-service: verified subject and tenant match.
        if (purpose == Purpose.SELF_SERVICE) {
            return actor.principalId() != null &&
                    actor.principalId().equals(subject.principalId());
        }

        // Systems outside this policy must verify case assignment,
        // role permissions, and applicable approvals/conditions on server.
        return purpose == Purpose.APPROVED_SUPPORT_CASE
                && actor.trainedSupportOperator()
                && caseVerifiedByServer;
    }
}
~~~

**Critical boundary:** `caseVerifiedByServer` must come strictly from **server-verified case state**, never assigned from a client-sent boolean. `trainedSupportOperator` must match verified effective permissions, not a self-declared header. Checking same-tenant is only part of the policy: cross-tenant support systems require a **distinctly assessed authorization model**, not skipping checks.

### 9.2. Illustrative unit tests with JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ContactDisclosurePolicyTest {
    private final ContactDisclosurePolicy policy =
            new ContactDisclosurePolicy();

    @Test
    void selfServiceMayViewOwnContact() {
        var actor = new ContactDisclosurePolicy.Actor(
                "u-01", "tenant-A", true, false);
        var subject = new ContactDisclosurePolicy.Subject(
                "u-01", "tenant-A");

        assertTrue(policy.mayDiscloseRawContact(
                actor, subject,
                ContactDisclosurePolicy.Purpose.SELF_SERVICE, false));
    }

    @Test
    void anotherTenantMustBeDenied() {
        var actor = new ContactDisclosurePolicy.Actor(
                "u-01", "tenant-A", true, true);
        var subject = new ContactDisclosurePolicy.Subject(
                "u-02", "tenant-B");

        assertFalse(policy.mayDiscloseRawContact(
                actor, subject,
                ContactDisclosurePolicy.Purpose.APPROVED_SUPPORT_CASE, true));
    }

    @Test
    void supportRoleWithoutApprovedCaseIsInsufficient() {
        var actor = new ContactDisclosurePolicy.Actor(
                "support-01", "tenant-A", true, true);
        var subject = new ContactDisclosurePolicy.Subject(
                "u-02", "tenant-A");

        assertFalse(policy.mayDiscloseRawContact(
                actor, subject,
                ContactDisclosurePolicy.Purpose.APPROVED_SUPPORT_CASE, false));
    }

    @Test
    void untrustedActorIsDeniedEvenWithCaseFlag() {
        var actor = new ContactDisclosurePolicy.Actor(
                "support-01", "tenant-A", false, true);
        var subject = new ContactDisclosurePolicy.Subject(
                "u-02", "tenant-A");

        assertFalse(policy.mayDiscloseRawContact(
                actor, subject,
                ContactDisclosurePolicy.Purpose.APPROVED_SUPPORT_CASE, true));
    }
}
~~~

These tests only verify **function logic with assumed inputs**. They do not prove the user/token was authenticated, case assignment is trustworthy, or the database does not return sensitive data via another endpoint. Assurance requires adding **integration tests and runtime verification**.

### 9.3. Purpose-separated DTOs, avoiding Entity returns

~~~java
// DTO for features needing only support request status.
public record SupportCaseSummary(
        String caseId,
        String status,
        java.time.Instant updatedAt) {}

// Sensitive DTO strictly for authorized disclosure actions.
public record ContactDetails(
        String subjectId,
        String email,
        String phone) {}
~~~

Real controllers/services should **construct `ContactDetails` only after the server-side policy allows it**. Never serialize the entire entity and rely on UI CSS to hide fields; data has already been transmitted to the browser, proxies, and observability tools.

### 9.4. What code alone does not prove

- Are the authentication flow, token issuer/audience, and session valid?
- Where are Data Subject/tenant sourced from, and do they match database records?
- Has the support role been reviewed with minimal scope?
- Is the case genuinely approved or just a flag in the request?
- Do HTTP responses, caches, access logs, and tracing contain out-of-policy emails/phones?
- Can export, BI, vendor, and backup permissions bypass service policies?
- Have revocation, time-bounded access, and audit events been tested?

Evidence must extend **across trust boundaries**, not stop at `true/false` unit tests.

## 10. Encrypting sensitive data: right goal, right key, right place

Encryption is a key control for **confidentiality**, yet does not complete privacy assurance by itself.

### 10.1. Encryption in transit

- Use appropriate TLS across trust boundaries, not only at the Internet-facing gateway.
- Validate endpoints/certificates and configure trust properly; never disable certificate verification to "make it work".
- Inspect connections between service–database, service–queue, service–object storage, replication, and vendors.
- If TLS terminates at a proxy, define how the proxy–backend leg is protected.
- Maintain **runtime** config evidence, abnormal-access tests, and certificate/rotation lifecycles.

**TLS does not restrict who may view data once a request is accepted.** An API over HTTPS can still return another tenant's data or transmit too many attributes.

### 10.2. Encryption at rest

- Define scope: database volumes, table/column, application-level, object stores, and backups.
- Manage keys via proper mechanisms with **owner, usage permissions, rotation, backup, revocation/destruction policy, and audit**.
- Separate data viewing permissions from key/policy modification permissions when risk requires.
- Check **copies** too: snapshots, restore copies, exports, persisted caches, temporary files, and third-party storage.
- Assess limits: disk/volume encryption protects some scenarios, yet does not stop someone with database/application access from reading plaintext during processing.

Do not invent cryptographic algorithms, build custom key-custody protocols, or use improper hashing as "encryption" for data that must be read back. Prefer cryptography libraries and services evaluated to fit requirements.

### 10.3. Appropriateness of cryptographic controls

| Objective | Possible approach | What must be verified |
|---|---|---|
| Protect channel in transit | TLS with server authentication or mTLS per risk | Trust, config, downgrade/bypass, all relevant paths |
| Protect backup copies | Encryption at rest and backup access control | Key access, restore process, backup lifecycle |
| Restrict infra operators from reading sensitive fields | Application/field-level encryption or isolated processing service | Key separation, decryption point, plaintext access permissions |
| Limit identifier propagation | Tokenization or pseudonymization | Mapping store, reversibility, permissions, data linkage |
| Protect authentication passwords | Suitable password hashing with salt and current policy | No plaintext storage, migration/credential compromise response |
| Prove integrity/evidence | Hashes/signatures/audit chains within a trust model | Creation source, key ownership, verification, anti-tampering for evidence |

**Hashing an email does not automatically anonymize it.** With a guessable value space, a static hash can be dictionary-attacked or used to link across datasets. Evaluate purpose, reversibility/guessability, and combined data.

## 11. Tokenization, pseudonymization, masking, and anonymization

These methods differ in how much they reduce identifiability and in their operational models.

### 11.1. Masking for a display scenario

For example, a support agent only needs to confirm a customer is using the right email without reading the whole address. Displaying an approved hint may help; yet **hints can also leak information** for some data types. Measure risk, guessability, population, and combinability.

Do not blindly apply "show last four digits" to all data types. The last four digits of a field with a small value space can suffice to identify an individual in a specific context.

### 11.2. Pseudonymization

Replacing customer IDs with pseudonymous IDs can reduce direct identifier exposure. However, if a **mapping table**, re-linking key, or joinable auxiliary sources exist, privacy risk remains. Controls must consider:
- Who can read the mapping and which datasets?
- Is the same pseudonym reused across purposes/partners enabling unwanted linkage?
- How are keys/mappings retained and revoked?
- Does the dataset contain other indirectly identifying fields?
- When deleting/rectifying a record, which derived copies are affected?

### 11.3. Anonymization and aggregation

To conclude data is anonymized under applicable criteria, you must **assess re-identification risk in the real context**, not just drop names/emails. Daily/district aggregates can still expose one person's behavior if cohorts are tiny or overlapping queries leak data.

For statistical or ML models, additional privacy-preserving techniques, query controls, or output limits may be needed. Never claim any technique provides an absolute guarantee without assessing data, adversaries, and method limitations.

## 12. Logs, traces, metrics, and security evidence

Systems used for **security assurance** can themselves contain sensitive data. For instance, raw JWTs, payment details, or support ticket contents logged and forwarded to a SIEM/SaaS readable by many people.

### 12.1. What should be logged?

To trace sensitive actions, metadata is typically needed such as:
- Event/action ID, action type, outcome/decision.
- Authenticated principal/service and role/authorization path at necessary granularity.
- Resource reference or correlation ID revealing less than payloads.
- Timestamp, environment, deployment version, and event source.
- Reason/approval for privileged processing, case record ID.
- Reject/denied statuses and permission/policy change events.

**Never store raw passwords, refresh tokens, access tokens, private keys, or full sensitive payloads** merely for debugging convenience.

### 12.2. Java anti-pattern

~~~java
// Avoid: request may contain personal data and tokens.
log.info("Support request received: {}", request);
~~~

Prefer emitting an explicitly designed **structured event**:

~~~java
// logEventId, actorReference, and caseReference must come from
// trusted sources; these variables are defined illustrative values.
log.info("sensitive_contact_access event={} actorRef={} caseRef={} result={}",
        logEventId, actorReference, caseReference, "allowed");
~~~

Do not treat the format string above as complete protection: an ID can still link to an individual; store logs under appropriate **purpose, permissions, retention, and classification**, check collector sources, and avoid accidental PII logging in `toString()` or exception messages.

### 12.3. End-to-end logging tests

A worthwhile test:
1. Send a test request with a **synthetic marker** designed to detect info leaks.
2. Inspect app logs, reverse proxy, gateway, tracing/APM, queue/DLQ, and log collectors in scope.
3. Confirm sensitive markers **do not appear against policy**, while necessary security events still arrive completely.
4. Verify log viewing permissions, retention, owners, and log-loss alerts.
5. Tie the test run to deployment/config version and evidence location.

**Empty logs do not mean good controls.** A collector may have failed or lost read permissions on a source, so **telemetry completeness** must be verified simultaneously. A check returning "no PII found" after losing 70% of log sources is insufficient evidence.

### 12.4. Privacy of audit evidence itself

Assurance evidence can contain identities, actions, risk profiles, or customer details. Use **metadata, purposeful hashes/digests, test markers, counts, schemas/versions, sanitized reports**, rather than copying full sensitive records into tickets or audit spreadsheets.

Manage owners, access, integrity, retention, and chain of custody for investigations. **Keeping evidence for its purpose** does not mean keeping raw data forever.

## 13. Sensitive data in non-production and CI/CD

Test and staging environments are not automatically low-sensitivity. A staging environment holding a copy of real customer records can carry **near-production risk**, especially with public ingress, shared accounts, or broad vendor access.

### Common exposure paths

| Path | Failure example | Requirement |
|---|---|---|
| Database snapshot | Cloning production to a dev laptop | Data-owner approval, synthetic/properly treated data, permissions, and lifecycle |
| Test fixtures | Committing customer CSVs to repository | Synthetic fixtures, secret/PII scanning, handling exposed data |
| CI pipeline | Printing request bodies or tokens in build logs | Log minimization, CI permissions, source-level redaction |
| Staging gateway | Enabling raw response debugging during tests | Config policy, effective runtime check |
| Preview environment | Public URLs, leftover data after PR | Access isolation, TTL/decommission |
| Data science notebook | Copying data to personal workspace | Controlled datasets, scope, output/share review |
| Vendor sandbox | Using real data due to missing fixtures | Contract/purpose, test data strategy, deletion evidence |
| Test backups | Snapshots surviving after staging deletion | Retention/backup inventory and purge |

**A "de-named" dataset is not necessarily anonymous.** If full birth dates, locations, or CRM-linkable IDs remain, risk persists. Using production data for testing requires appropriate methods and authority, never assumed valid by default.

### Test data strategy

Prioritize:
- Synthetic fixtures matching business structure without containing real people.
- Datasets suitably treated for testing, with re-linkability assessed.
- Intentionally invalid identifiers or test domains like `example.invalid`.
- Workflows for permissions, retention limits, deletion, and verification upon test completion.
- Negative tests for permissions, tenants, and logs using **synthetic markers**, needing no real data.

If tests must rely on rare properties in real data, document the reason, bounded scope, and compensating controls; never default to copying all of production.

## 14. Sharing and transferring sensitive data to third parties

Organizations often send data to delivery partners, payment services, CRMs, analytics, identity providers, or monitoring SaaS. This is a distinct **trust boundary**, not merely an HTTP call.

### Assessment questions

1. Who is the recipient, and how are roles and responsibilities defined per applicable context?
2. What is the sharing purpose and which data fields are **actually needed** by the recipient?
3. May the recipient use data for secondary purposes, retain onward, sub-share, or train models? What terms apply?
4. Through which geographic regions, storage, backups, and subcontractors does data pass?
5. How are identities/API keys authorized? Are they scoped by action/resource with expiration dates?
6. Are there protections in transit/at rest, logs, incident response, and contractual deletion?
7. Who can collect recipient evidence and verify claims?
8. If the provider changes APIs, scopes, or subprocessors, where is the review trigger?

Do not conclude "vendor compliant" based solely on a website badge. Require evidence matching **the exact service/scope/period**, examining limitations, exceptions, and the organization's rights over the data.

### Outbound schema contracts

A practical approach is defining a **schema field allowlist per vendor use case**, backed by contract/integration tests ensuring no new sensitive fields leak when an Entity expands.

For webhooks, if the recipient only needs `trackingId` and `deliveryStatus`, do not attach the entire buyer profile. Webhook signatures protect integrity and sender authenticity in a model, yet **do not prove shared data is necessary**.

## 15. Data retention, deletion, and legal holds

Sensitive data needs **retention rules by data type, purpose, and obligations**, plus copy lifecycles. Timeframes cannot be chosen by a blanket "sensitive data must be deleted after X days" rule across all cases.

### Copy types to examine

- Primary database, archives, and replicas.
- Caches and search indices.
- Object storage holding temporary files, exports, or attachments.
- Queue retries, DLQs, event replays.
- Logs, traces, SIEM, security evidence repositories.
- Data warehouses, feature stores, ML training snapshots.
- Backups, DR replicas, restore copies.
- Vendor copies and third-party systems.

### Handling sequence upon expiry

~~~mermaid
flowchart TD
    A["Data class + policy version + deadline"] --> B{"Valid hold/retention condition?"}
    B -- "Yes" --> H["Preserve in exact scope, review, and restrict access"]
    B -- "No" --> C{"Expired and rule clear?"}
    C -- "No/unclear" --> R["REVIEW, do not delete by guesswork"]
    C -- "Yes" --> D["Purge/anonymize/archive per approved rule"]
    D --> E["Handle related copies/caches/events"]
    E --> F["Reconcile storage and verify access rights"]
    F --> G["Save minimal evidence, finding if error"]
    H --> A
~~~

**TTL is not proof of deletion.** `expiresAt` only expresses a condition. Check jobs, backlogs, per-store errors, and actual download permissions. A backup may operate on a different cycle than live data; restore workflows must avoid **resurrecting expired or validly deleted records**.

### Legal/preservation holds

A hold may require preserving data related to an investigation/dispute within permitted scope. Yet holds require **authority, rationale, scope, timestamp, review, and release conditions**. Do not use holds to keep all data indefinitely, nor blindly delete when a matter requires preserving evidence.

### Data subject requests and related requests

Requests for access, correction, deletion, or processing restriction may arise depending on applicable rights and regulations. Workflows must:
- Verify identity/representative proportionate to risk.
- Look up processable data scope and copies, without missing derived sources.
- Check **valid exceptions, obligations, and deadlines** rather than applying rights mechanically.
- Execute the right operation on relevant data stores and verify outcomes.
- Protect responses and audit trails from exposing others' data.
- State technical limits/approved exceptions and where review is needed.

Never allow any arbitrary email sender to receive a full sensitive profile merely for requesting "please send my data". This is an **identity/authorization scenario** requiring dedicated verification.

## 16. Assessable requirements and security controls

A requirement like "sensitive data must be well protected" is unassessable. Break it into measurable control objectives tied to evidence sources.

| Requirement ID | Illustrative requirement | Control | Verification check |
|---|---|---|---|
| **SD-REQ-01** | Sensitive data classes in prod services have owner, purpose, source, and copy inventory | Data catalog, DFD review | Reconcile schemas/APIs/storage/inventory, handle gaps |
| **SD-REQ-02** | Sensitive data disclosed only per approved actor/resource/purpose | Fine-grained authorization | Positive/negative tests, cross-tenant and case approval |
| **SD-REQ-03** | APIs/queues/vendors send only fields in approved contracts | DTO and schema allowlists | Contract tests, safe runtime payload samples |
| **SD-REQ-04** | Data across channel-protected boundaries transmitted with control | TLS/mTLS and endpoint trust | Effective config, invalid connections blocked |
| **SD-REQ-05** | Sensitive stores and copies have storage/key-management protection per policy | Encryption, KMS, access separation | Effective config, key permissions, restore tests |
| **SD-REQ-06** | Logs/traces store no raw secrets or out-of-scope sensitive payloads | Source logging policy, field filtering | Synthetic marker tests, collector samples, coverage |
| **SD-REQ-07** | Service identities and admin roles have least privilege | IAM policy, role review, JIT | Effective grants, deny tests, access reviews |
| **SD-REQ-08** | Non-prod uses no real data against rules | Synthetic test data and transfer gate | Fixture scans, environment inventory, reviews |
| **SD-REQ-09** | Exports/temp data and copies retained/deleted per policy | TTL + purge + reconciliation + backup lifecycle | Deadline tests, negative storage access, job evidence |
| **SD-REQ-10** | Third-party sharing aligns with purpose, scope, and approval | Vendor agreement/control register | Contracts, outbound tests, recipient reviews |
| **SD-REQ-11** | Derived/analytics data classified and linkability assessed | Derived-data catalog, aggregation/re-id review | Assessments, queries/tests, permissions |
| **SD-REQ-12** | Config or schema changes trigger privacy risk review | CI contract gates, change management | PRs, DFD updates, tests, deployment validation |
| **SD-REQ-13** | Data subject requests identity-verified and executed in right scope | Request workflow, authorization, and copy tracking | Impersonation tests, completion evidence |
| **SD-REQ-14** | Failed controls or missing evidence never reported PASS | Evidence register and finding workflow | Assessment reports, reviewers, corrective actions |

Depending on applicable frameworks and obligations, some requirements may need stronger levels or dedicated evidence. **Do not treat this as a legal standard table**; it is a technical structure for learning how to build an assurance case.

## 17. Designing risk-based sensitive data tests

### Functional and security tests

| Test ID | Scenario | Expected result |
|---|---|---|
| **SD-T01** | Actor reads own sensitive data in an authorized use case | Receives only contract fields and valid permissions |
| **SD-T02** | Tenant A actor requests tenant B record | Denied; no data leaked via body, cache, or errors |
| **SD-T03** | Support agent has role without approved case | Raw contact not disclosed |
| **SD-T04** | Client supplies `purpose=incident` or fake role header | No privilege escalation |
| **SD-T05** | Entity adds sensitive field while DTO/schema unapproved | API/queue does not auto-add field |
| **SD-T06** | Request contains out-of-contract field, e.g., `paymentToken` | Rejected or safely ignored, not stored/forwarded out of scope |
| **SD-T07** | Direct DB/storage access via service role outside allowed resources | Denied per effective IAM policy |
| **SD-T08** | Change TLS config or issuer/trust | Invalid peer/token blocked; valid paths still work |
| **SD-T09** | Synthetic request with fake "PII" marker | Marker does not leak against policy in logs/traces/APM |
| **SD-T10** | Collector or scanner loses permissions and returns sparse data | Missing source detected; never marked PASS |
| **SD-T11** | Expired export file with old link and copy | Cannot download past expiry; purged/reconciled per rule |
| **SD-T12** | Old backup restored into test environment | Permissions not expanded; retention/deletion re-checked |
| **SD-T13** | New consumer added to event carrying sensitive data | Triggers data purpose review and consumer permission checks |
| **SD-T14** | Small-cohort BI aggregate capable of inferring individual | Restricted, handled per approved re-id risk rule |
| **SD-T15** | DSR/access request submitted by unauthorized person | Record not disclosed; identity verification and audit occur |
| **SD-T16** | Emergency access granted and incident closed | Access bounded, actions logged, revocation verified |
| **SD-T17** | Vendor outbound schema adds sensitive field | Review/gate or test catches unapproved addition |
| **SD-T18** | Production config drift enables debug body logging | Alert/finding and remediation/retest |
| **SD-T19** | Purge job loses storage connection | Does not report false success; retry/backlog, evidence |
| **SD-T20** | Moving from staging to prod with different config | Evidence matches actual runtime/deployment, not inferred PASS from staging |

### What to test beyond the "happy path"?

- **Coverage:** API endpoints/versions, tenants, internal APIs, jobs, admin paths, object storage, and vendor routes.
- **Identity:** users, support, system accounts, break-glass, impersonation, or subject representation.
- **Context:** purpose, approved cases, resource ownership, role permissions, and time conditions.
- **Failure modes:** issuer/collector/KMS failure, expired tokens, backup restores, queue retries, network bypasses.
- **Data contracts:** field-level allowlists, population, generated/inferred data, and accuracy.
- **Operational reality:** running configuration, right build deployed, caches/replicas, evidence freshness.
- **Negative tests:** prohibited actions are genuinely denied, not merely "main test returns 200 OK".

Tests must use **authorized resources/data**, avoiding destructive actions or writing extra sensitive data into CI/logs. For production-like tests, state exactly which environment was tested so conclusions do not overreach scope.

## 18. Evidence register and substantiated conclusions

### Illustrative verification chain

~~~text
RISK-SD-01: Tenant A user views tenant B sensitive data
  -> OBJ-CONF-01: No disclosure outside resource/tenant authorization
  -> SD-REQ-02: Field-level and object-level authorization
  -> CTRL-SD-01: Trusted identity + resource ownership + purpose policy
  -> SD-T02 / SD-T03: Cross-tenant and unapproved-case negative tests
  -> EV-SD-01: Policy, CI tests, runtime deployment, review
  -> FIND-SD-01: If support API still has a bypass path
  -> REMED-SD-01: Fix policy/controller, deploy, retest
  -> RISK-REVIEW-01: Remaining limits and approval
~~~

### YAML evidence record template

Fields `<...>` are placeholders, **not collected evidence**. Never put raw PII/secrets into examples or records unless necessary.

~~~yaml
assessment_id: SD-ASSURANCE-001
module: SECURITY_SECURITY_ASSURANCE
service: customer-support-api
environment: production
assessment_period: "<START_END_UTC>"
risk_ids: [RISK-SD-01, RISK-SD-02]
objective_ids: [OBJ-CONF-01, OBJ-PRIV-01]
requirement_ids: [SD-REQ-01, SD-REQ-02, SD-REQ-03, SD-REQ-06]
control_ids: [CTRL-SD-01]
claim: "Sensitive contact is disclosed only to approved actors and use cases"
scope:
  endpoints: ["<SUPPORTED_API_PATHS>"]
  resources: ["customer-contact-record"]
  actors: ["verified-data-subject", "authorized-case-operator"]
  data_classes: ["customer-contact"]
  stores: ["application-db", "gateway-log", "audit-event-store"]
  excluded_flows: "<KNOWN_UNTESTED_COPIES_OR_VENDORS>"
data_governance:
  data_owner: "<AUTHORIZED_DATA_OWNER>"
  approved_purpose_refs: ["<PURPOSE_REGISTER_IDS>"]
  sensitivity_policy_version: "<VERSIONED_CLASSIFICATION_POLICY>"
  data_flow_ref: "<DFD_AND_COPY_INVENTORY>"
implementation:
  source_commit: "<COMMIT_ID>"
  artifact_digest: "<ARTIFACT_DIGEST>"
  deployment_id: "<PRODUCTION_DEPLOYMENT_ID>"
  authorization_policy_ref: "<EFFECTIVE_POLICY_VERSION>"
  gateway_logging_config_ref: "<ACTUAL_RUNTIME_CONFIG>"
  retention_policy_ref: "<APPLICABLE_RETENTION_RULE>"
verification:
  observed_at: "<ISO_8601_UTC>"
  positive_test_ref: "<AUTHORIZED_VIEW_RESULT>"
  negative_test_refs: ["<CROSS_TENANT_RESULT>", "<UNAPPROVED_CASE_RESULT>"]
  log_test_ref: "<SANITIZED_MARKER_SCAN_AND_SOURCE_HEALTH>"
  runtime_evidence_refs: ["<AUTHZ_RUNTIME_CHECK>", "<ACCESS_POLICY_SNAPSHOT>"]
  result: "<PASS_FAIL_INCONCLUSIVE>"
  reviewer: "<AUTHORIZED_ASSESSOR>"
findings: ["<FINDING_IDS_IF_ANY>"]
exception_ref: "<APPROVED_EXCEPTION_IF_ANY>"
limitations: "<MISSING_STORES_OR_UNTESTED_RUNTIME_PATHS>"
residual_risk: "<REVIEWED_RISK_RATIONALE>"
reassessment_triggers:
  - "New sensitive field, service, consumer or recipient"
  - "Change in role, IAM, API contract, logging or retention"
  - "Security incident, privacy request, drift or audit finding"
~~~

### Three evidence categories

| Category | Examples | Insufficient to infer |
|---|---|---|
| **Design** | Data classification, DFD, purpose–field matrix, policy, and owner | That actual production is deployed as documented |
| **Implementation/test** | PRs, schemas, DTOs, queries, SAST, contract/negative tests | That no legacy routes, logs/copies exist outside tests |
| **Operational effectiveness** | Effective IAM/configs, sanitized runtime sampling, access denials, purges, monitoring | That unexamined times, regions, tenants, and vendors are safe |

A dashboard showing `encryption=enabled` may be **implementation evidence** for one control, yet fails to prove **purpose, authorization, key separation, data minimization, retention, and safe responses**.

### Conclusion statuses

- **PASS:** sufficient evidence for the requirement within the assessed scope/environment/period.
- **FAIL:** verifiable data shows control does not meet criteria, e.g., cross-tenant disclosure.
- **INCONCLUSIVE:** missing observation sources, vendor lacks evidence, or critical copies untested.
- **NOT_RUN / OVERDUE:** activity has not occurred or is past assessment schedule.
- **EXCEPTION_APPROVED:** governance decision with scope/timeframe; does not turn a FAIL control into PASS.

**Fresh evidence does not equal good evidence.** A newly run report that lost read permission on sensitive buckets may return "0 findings"; verify **source health, population coverage, and test relevance**.

## 19. Privacy impact assessment and role participation

For changes likely to significantly impact privacy, a **privacy impact assessment (PIA)** or **data protection impact assessment (DPIA)** may be required per applicable policies/obligations. Do not assume every change needs the same form or a fixed threshold; requirements and authority depend on context.

### Core questions of an assessment

1. **Purpose:** what is data used for; is there a new/secondary processing activity?
2. **Necessity:** why are each data type, granularity, volume, and duration needed?
3. **Individual risks:** what can harm subjects, including inference/profiling and automated decisions if any?
4. **Data flows:** sources, receivers, vendors, regions, environments, derived data, backups/retention.
5. **Threats/controls:** actors, trust boundaries, likelihood/impact, and current measures.
6. **Residual risk:** what remains unaddressed after controls, and who holds decision authority?
7. **Security/privacy testing:** negative tests, contract tests, data inventory verification, and runtime evidence.
8. **Affected subjects:** are there appropriate ways to handle requests, feedback, complaints, or incidents?
9. **Review and change triggers:** what invalidates previous conclusions?

### Typical responsibilities

| Role | Main responsibilities | Evidence provided |
|---|---|---|
| **Business/Product Owner** | Define purpose, business need, and use-case scope | Approved purpose, acceptance criteria |
| **Data Owner / Data Steward** | Classify data, own copies, field-level decisions | Catalog, purpose–field mapping, inventory |
| **Privacy / Legal / Compliance** | Cross-check obligations, rights, processing conditions, and contextual assessments | Reviews, obligations, decisions |
| **Security/AppSec** | Threat modeling, control objectives, test design, residual risk analysis | Risk register, control mapping, findings |
| **Developer / Tech Lead** | DTOs, authorization, query/event/log contracts, tests, and remediation | PRs, CI tests, artifact IDs |
| **Ops / SRE / Platform** | IAM, KMS, TLS, storage, backups, logging, runtime configs, evidence | Effective policies, deployments, monitoring |
| **Vendor / Procurement Owner** | Manage data processors, terms/flows, and assessments | Vendor agreements, control evidence |
| **Risk Owner / Authority** | Decide priorities, exceptions, risk treatment within authority | Acceptance/exception records |
| **Assessor / Audit** | Evaluate design and operating effectiveness, limitations, and retests | Audit trail, review reports |

A small organization may combine some roles, yet must still identify **who proposes, who approves, who implements, who conducts independent review when needed, and who accepts residual risk**. The API author does not automatically have authority to decide to use sensitive data for a new purpose.

## 20. Case study: sensitive data in multi-tenant `report-service`

### Context

The `report-service` written in Java/Spring Boot provides financial reports to multiple customers. Components:
- `report-api` and an `export-worker` on Kubernetes.
- PostgreSQL storing transactions, contact emails, account metadata.
- Queue and object storage for temporary CSV files.
- API gateway, APM/tracing, and SIEM.
- Data warehouse used for product metrics.
- Backup/DR in another region.
- A ticket support vendor; the support team can search customer reports.

During review, the team observes:
1. API `GET /reports/{id}` returns the full `ReportEntity` including email, truncated stored account number, and internal risk score.
2. Support role can view documents of all tenants without needing an approved case.
3. APM stores raw requests/responses for an export endpoint during debugging.
4. Expired CSVs remain in a secondary backup bucket without an owner.
5. Data warehouse uses a shared pseudonym across products, allowing profiles to link with CRM.
6. Staging tests use a production database snapshot containing real contact details.
7. Dashboard only displays `TLS=ON` and `DB_ENCRYPTED=YES`.

### Finding analysis

| Finding | Why current controls are insufficient? | Evidence to gather |
|---|---|---|
| **F-SD-01:** excess response fields | TLS does not prove fields are necessary or permitted for disclosure | Response contract, field mapping, runtime sample |
| **F-SD-02:** support cross-tenant | Valid role does not prove purpose/case/resource authorization | Effective roles, case approval policy, negative tests |
| **F-SD-03:** APM raw payloads | Sensitive copies in another pipeline with broad recipients | Runtime APM config, trace samples, access, retention |
| **F-SD-04:** backup bucket holds old CSVs | Object lifecycle on primary bucket does not cover copies | Store inventory, purges/backups, reconciliation evidence |
| **F-SD-05:** pseudonym linkage | Pseudonymization insufficient to prevent profiling or re-identification | Join key review, mapping permissions, derived-data assessment |
| **F-SD-06:** staging uses real data | Non-prod is not automatically exempt from protection requirements | Data transfer approvals, fixtures, IAM, cleanup |
| **F-SD-07:** green dashboard with narrow scope | Two metrics do not prove privacy control effectiveness | Requirement mapping, control/test/evidence coverage |

### Remediation plan

1. **Confirm risk and scope:** Data Owner/Privacy/Security classify sensitive fields, tenants, copies, and data paths; check if exposure signs require incident response.
2. **Reduce exposure immediately if needed:** restrict support privileges, debug logging, and download routes per approved workflow, while preserving necessary investigation artifacts.
3. **Fix data and API contracts:** create use-case response DTOs, database projections, stop returning out-of-purpose risk scores/emails.
4. **Fix authorization:** policy by actor + case assignment + tenant/resource, never trust client-supplied purpose/tenant; test denied cases.
5. **Handle telemetry:** drop raw bodies/headers at source and APM; run synthetic marker checks on collectors; assess old logs per retention/holds.
6. **Fix exports and copies:** manage object TTLs, download authorization, bucket inventory, backup lifecycles, and reconciliation; test restores.
7. **Evaluate analytics:** restrict pseudonym linkability, authorize mappings, check small cohorts and dataset purposes.
8. **Replace test data:** use synthetic fixtures or suitable de-identification solutions; inventory existing clones.
9. **Deploy + verify:** attach PRs, build digests, deployments, actual configs, IAM, test results, and reviewers; never conclude solely from staging.
10. **Substantiated finding closure:** retest fixed paths, list unverified vendors/stores, residual risk, owners, and review dates.

### Writing properly scoped assurance claims

**Do not write:** "Customer data is completely protected because the entire database is encrypted."

**Can write if evidenced:** "Within the evaluated production `report-api` deployment D, report endpoint responses contain only fields approved by the Data Owner; actors lacking appropriate case/tenant authorization are denied; inspected in-scope logs/APM contain no raw sensitive payloads; expired export files in inventoried buckets have been handled per policy. Unverified copies, vendors, or cases are listed."

A claim is not an absolute guarantee. It is an **evidence-based conclusion** at a defined point in time, environment, version, and scope.

## 21. Continuous assessment, drift detection, and metrics

### When is reassessment needed?

| Trigger | Action needed | Evidence to update |
|---|---|---|
| API/Entity adds field | Check purpose, schema, DTO, query, log/event, and recipients | Data catalog, PR, contract tests |
| Adding vendor/analytics consumer | Review data sharing, purpose, scope, retention | DFD, vendor controls, outbound tests |
| IAM/role/service account changes | Review effective permissions, SoD, tenant exposure | Actual IAM policies, positive/negative tests |
| New debug/APM/tracing enabled | Check raw payloads/headers, source health | Runtime configs, sanitized log tests |
| Creating staging or copying real data | Data classification, protection, cleanup | Transfer approvals, fixture/data checks |
| Changing keys/KMS/TLS | Check trust, key access, restore, and rotation | Effective encryption configs, tests |
| Changing backup/DR/lifecycle | Which sensitive copies remain/move regions | Backup policies, restore/purge verification |
| Data subject request or incident | Check identity, inventory, evidence preservation | Workflow records, tests, and findings |
| New derived model/feature | Re-identification and purpose review | Dataset inventory, model/data assessment |
| Finding or exception expires | Reassess residual risk, fix, retest, and approve | Remediation, evidence, decision |

### Metrics requiring bounded interpretation

| Metric | Useful for measuring | Does not prove |
|---|---|---|
| % sensitive data classes with owner/purpose | Catalog and governance coverage | That data is minimized or safe |
| % flows with tests and runtime evidence | Actual observability level | That undiscovered flows are safe |
| Number of unauthorized/cross-tenant disclosure findings | Discovered risks | "0 findings" = zero risk |
| % privileged access reviewed | Review coverage | That all effective permissions are appropriate |
| % logs passing synthetic data-leak tests | Controlling out-of-policy logging | That unscanned log sources are clean |
| Number of ownerless copies/buckets | Shadow data needing handling | Fewer copies always means lower risk |
| Time from finding to verified retest | Remediation and verification capability | Ticket Done = issue vanished |
| Purge backlog rate and backup coverage | Data lifecycle | Data deleted properly everywhere |
| Number of overdue exceptions/holds | Governance decisions needing action | Having an exception means control PASS |
| Evidence freshness | How close artifacts are to runtime | A new report is automatically trustworthy |

**Do not set a KPI to "reduce field count as much as possible"** when doing so breaks business needs or required evidence preservation. The goal is **right data, right purpose, right subject, right permission, right time, with trustworthy verification**.

## 22. Practical exercise

**Scenario:** a Java/Spring Boot platform processes customer profiles. The system has a profile API, notification queue, Redis cache, audit logs, data warehouse, file exports, support tool, staging environment, and backups. Issues:
- `GET /customers/{id}` returns email, exact address, order history, internal risk score in every response.
- Support role can read profiles of any tenant, merely declaring `purpose=support` in the request.
- Analytics consumer receives both phone numbers and payment history even though it only needs daily revenue.
- Gateway logs store the `Authorization` header.
- Staging uses a real customer database copy with no deletion schedule.
- An expired temporary CSV export file can still be downloaded via its old URL.
- A pseudonymized table in the warehouse has a mapping key readable by too many BI accounts.
- The risk dashboard displays "privacy compliant" because storage encryption is enabled.

### Tasks

1. **Classify** at least eight fields/data types by sensitivity, purpose, related subjects, and linkage risk; explain why hashes or pseudonyms can still be sensitive.
2. Draw a **data flow diagram** with key trust boundaries, including API, tenant, queue, logs, analytics, staging, and backups.
3. Write **three risk scenarios** describing actor, entry point, data, harm pathway, and consequences.
4. Design a **Purpose–Data Matrix** for viewing profiles, approved-case support, and aggregate statistics.
5. Propose **five security/privacy controls** with verifiable requirements.
6. Write **at least eight tests**, covering cross-tenant, fake purpose, field allowlists, token/log leakage, queues, exports, staging data, and warehouse re-linking.
7. Explain why encryption at rest, TLS, and pseudonymization **are insufficient to score an overall PASS**.
8. Draft a sample evidence register including data owner, field purpose, actual IAM/config, deployment, tests, reviewer, and limitations.
9. Define how to handle old copies/backups while respecting appropriate retention/holds.
10. Assign roles among Data Owner, Privacy/Legal, Developer, Ops/SRE, Security, Risk Owner, and Assessor in treatment decisions.

### Solution hints

| Issue | Control in the right direction | Required evidence |
|---|---|---|
| API returns excessive fields | Response DTOs per use case and actor, appropriate query projections | API contract tests, runtime responses, field mapping |
| Support trusts `purpose` | Server-side case approval, object/tenant authorization | Policy, approved-case test, and fake-purpose negative test |
| Analytics receives raw data | Consumer purpose schemas, aggregates, restricted link keys | Data product approval, event samples, query reviews |
| Gateway logs tokens | Stop logging at source, assess exposed tokens, rotate/revoke as needed | Config diffs, synthetic log tests, sanitized incident record |
| Staging uses real data | Synthetic/properly treated data and copy lifecycles | Data-transfer records, scans, access/cleanup evidence |
| Expired CSV still downloadable | Expiry enforcement, purges, copy inventory, and reconciliation | Negative download tests, job/storage evidence |
| Broad pseudonym mapping access | Restrict mapping, separate duties, review joinability | Effective access tests, derived-data assessment |
| Dashboard relies on encryption | Map purpose/access/log/retention/recipient controls as well | Control/evidence coverage, findings, reviewer |

### Advanced question

A team says: "We removed email from the response and replaced customer ID with a hash, so data in analytics is no longer sensitive." Yet the same hash is used across three products, and staff can combine time/location to identify an individual.

**Which claim would you score PASS, and which FAIL or INCONCLUSIVE?**

**Answer guidance:** you may verify **reduced response fields**, yet cannot infer the **dataset is anonymized**. You must evaluate linkability, re-identification risk, access rights, purpose, other datasets, and receiving paths; base conclusions on properly scoped evidence. A good change in an HTTP response does not automatically remediate warehouse risks.

## 23. Common mistakes

| Wrong assumption | Problem | Appropriate practice |
|---|---|---|
| "Sensitive data is just email and phone number." | Sensitivity also arises from context, inference, location, profiles, secrets | Inspect content, linkability, risk, and obligations |
| "Data is encrypted so it can be shared widely." | Encryption proves neither permission nor purpose | Purpose, actor/resource authorization, contracts |
| "A hash/pseudonym ID is completely anonymous." | Can be guessed or linked | Pseudonym mappings and re-identification assessments |
| "Authenticated support staff may read all records." | Authentication does not prove object/purpose-level rights | Server-side case approvals, tenant/resource checks |
| "App logs have no PII so SIEM is clean." | Proxies/APM/queues/vendors may store raw payloads | E2E inventory, marker tests, source completeness |
| "Collector reports 0 sensitive data so none exists." | May lack permissions or log source may be disconnected | Health/population coverage, INCONCLUSIVE if missing |
| "We have vault/KMS so secrets cannot leak." | Apps/logs may read or print plaintext | Least privilege, logging controls, runtime tests |
| "Staging data does not need production standards." | May hold real data and public endpoints | Classify by data/exposure, isolate environments |
| "Removing fields on UI is end-to-end minimization." | APIs, databases, and events may still over-process | Contract/query/event/log validation |
| "Deleting a DB row completes deletion." | Caches, backups, warehouses, DLQs, vendors remain | Copy inventory, lifecycle/reconciliation |
| "Legal hold means keeping all data forever." | Holds require authority, scope, and release conditions | Hold registry, review, handle upon closure |
| "With right of access, anyone requesting gets it." | Could disclose data to impersonators | Identity verification, case workflows, audit |
| "Privacy audits only need policies and config screens." | Controls can drift or miss real routes | Runtime evidence, negative tests, retests |
| "Approved exception means the control passed." | Risk acceptance does not replace effective security controls | Report FAIL/INCONCLUSIVE separately plus residual risk |
| "Staging tests prove production passes." | Permissions, data, logs, vendors, versions may differ | Scope/deployment verification |
| "PR closed means the finding is fixed." | Fix may be undeployed or miss copies/routes | Runtime retest and post-remediation evidence |
| "100% of data classes classified is enough." | Classification proves neither purpose/permissions/retention | Map controls across flows and assess periodically |

## Takeaways

- **Sensitive data is a concept dependent on content, context, linkability, and consequences**, not merely a fixed list of field names.
- Privacy assurance needs to know **what data, whose, for what purpose, where it lives, who accesses it, how long it is kept, and how it is verified**.
- **Authentication, encryption, masking, and pseudonymization do not prove authorization, purpose limitation, minimization, deletion, or anonymization.** Objectives must be verified independently.
- Sensitive data can exist in **derived profiles, queues/DLQs, logs/APM, exports, analytics/ML, backups, staging, and vendors** even when primary APIs/databases are protected.
- A **SECURITY_SECURITY_ASSURANCE** program must connect **risk → requirement → control → test → evidence → audit/finding → remediation/retest**, attached to scope, environment, version, time, reviewer, and limitations.
- **Without sufficient evidence, never score PASS**; report FAIL/INCONCLUSIVE and handle under proper authority, especially when population coverage or copy verification is missing.
- **Privacy assurance is a continuous activity** across the data lifecycle and system changes: adding fields, roles, consumers, vendors, models, log configs, or backups can all invalidate prior conclusions.
