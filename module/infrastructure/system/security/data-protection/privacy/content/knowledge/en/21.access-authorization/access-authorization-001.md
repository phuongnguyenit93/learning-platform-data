# Privacy-aware access control

## 1. Access control must understand privacy, not just check login

**Privacy-aware access control** is the approach to designing and enforcing data access permissions based on **identity, role, relationship, purpose of use, data scope, legal conditions, context, and risks to individuals**. The system does not merely ask "does the caller have a valid account?", but also asks "is this person authorized to perform a **specific action** on **specific data** of a **specific subject**, **for which purpose**, **in which context**, and **for how long**?".

For example: a validly logged-in instructor on a learning platform may need to view the progress of learners in the class they teach. That does **not** automatically allow the instructor to view health data, private support chat contents, records from another school, or export learner lists to a marketing partner. Logging in verifies identity; permission to use data must be evaluated further.

This lesson belongs to the **Access and Authorization** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. The topic connects privacy protection principles across the data lifecycle: **clear purpose, minimization, Privacy by Design, transparent notice, sharing governance, retention/deletion, exercising rights, and PIA/DPIA**. The goal is not to create a system with so many rules that it becomes unusable, but to **enable the right people to perform the right tasks on the minimum necessary data** and be able to account for that decision.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish between authentication, authorization, data ownership, consent, and lawful basis.
2. Explain why **pure RBAC** is insufficient for multi-tenant, multi-purpose, or sensitive data.
3. Design access decisions based on **subject–resource–action–purpose–context**, combining RBAC, ABAC, and relationships where appropriate.
4. Identify policy enforcement points: **frontend, API, service, database, queue, data lake, AI retrieval, and vendor**.
5. Apply **default deny, least privilege, need-to-know, scope binding, JIT, and SoD**.
6. Minimize returned data using **row-level, field-level, purpose-based filtering, and data contracts**.
7. Control access permissions for **learners, instructors, parents/representatives, support, admins, processors, and service accounts**.
8. Test privilege escalation, **IDOR/BOLA, cross-tenant, stale permissions, cache, batch jobs, and download links**.
9. Design auditing, monitoring, rights execution, emergency access, and access revocation across the data lifecycle.
10. Identify residual risks and screen for PIA/DPIA needs.

> **Legal Scope:** A technical ALLOW decision does not equate to the organization having a lawful basis to process data. GDPR is cited to illustrate principles; Vietnamese law and other frameworks have their own definitions of roles, rights, conditions, and time limits. During implementation, applicable regulations must be checked along with obligations regarding sensitive data, children, controller–processor relationships, data transfers, and actual purposes.

## 2. Why can access that is correct for security still be wrong for privacy?

A security control may verify that a user has a **valid company account**, yet still allow them to view data unrelated to their task. This is the difference between **being able to access infrastructure** and **being permitted to process personal data for a specific purpose**.

| Scenario | Login-only evaluation | Privacy-aware evaluation |
| --- | --- | --- |
| Teacher from school A accesses records of school B | Valid teacher account | Denied due to wrong tenant/class |
| Support opens health information of all learners | Support has "staff" role | Only allow viewing fields needed for the ticket and applicable conditions |
| Analytics reads full support chat content | Service account has warehouse access | Is the analytics purpose necessary and permitted to use chat? |
| Learner downloads grade file of a classmate | Authenticated | Must block due to wrong subject/relationship |
| Email partner retrieves both grades and date of birth | Valid API key | Only fields needed to send approved notifications |
| Admin modifies retention period and deletes logs themselves | Has technical admin rights | Requires SoD, restricted permissions, and independent audit |
| Employee accesses data after transferring departments | Token still valid | Must revoke role/permissions when the task ends |

An access control flaw does not necessarily lead to a public leak. **Internal use beyond purpose**, excessive access, or sharing unnecessary inferred data can also infringe on privacy.

### 2.1. Two-dimensional minimization mindset

- **Who can do what?** Limit subjects, roles, actions, time, and context.
- **How much can be seen?** Limit rows, fields, granularity, time range, purpose, and recipients.

An API that enforces the right role but returns the entire learner object when only a "completed" status is needed can still violate the minimization principle.

## 3. Distinguishing key terms

| Term | Meaning | Example |
| --- | --- | --- |
| **Authentication (AuthN)** | Verifies who is interacting | Logging in with account credentials and MFA when needed |
| **Authorization (AuthZ)** | Decides which action a subject can perform on which resource | Teacher only views grades of their own class |
| **Identity** | Entity assigned attributes, status, and relationships | Learner A belongs to school X |
| **Resource** | Protected data or operation | Profile, submission, export, API, model output |
| **Principal/subject of request** | Person or service making the request | Support agent, cron job |
| **Data subject** | Individual to whom the data relates | Learner whose profile is being requested |
| **Role** | Group of permissions by job function | Learner, instructor, support_agent |
| **Scope** | Boundary to which permissions apply | A class, tenant, case, or dataset |
| **Purpose** | Reason and activity for processing | Saving progress, issuing certificates, support |
| **Consent/choice** | Choice status where applicable | Allowing optional analytics |
| **Lawful basis/condition** | Legal ground/condition under applicable law | Evaluated separately from technical roles |
| **Entitlement** | Permission or scope granted to a principal | Read progress of class M |
| **Policy** | Rule governing access decisions | Only the class owner can view grades during the term |
| **PEP/PDP** | Enforcement point and decision point for policy | API middleware and policy engine |
| **Audit evidence** | Evidence of activities and access decisions | Rule, request ref, outcome |

### 3.1. Consent does not replace authorization

If a learner consents to receive news, that does not give every employee in the company the right to read their entire profile. **Consent** may be a condition for a processing activity; **authorization** must still restrict the actor, data, and purpose.

### 3.2. Authorization does not create a lawful basis

An API key allowing a vendor to call an endpoint does not prove the organization is permitted to send a learner list to that vendor. One must evaluate **legal basis, purpose, party roles, notice, agreements, minimization, and other conditions**.

### 3.3. Internal "data owner" differs from individual rights

A **data owner** in a company is typically a governance role for datasets and access permissions. This title does not automatically grant authority to decide all processing purposes; controller/processor roles and data subject rights are determined by law, not solely internal organization.

## 4. Privacy by Design basis for access control

Within the scope of GDPR, several principles and articles can be referenced:

- **Article 5(1)(a)**: lawful, fair, and transparent processing.
- **Article 5(1)(b)**: purpose limitation.
- **Article 5(1)(c)**: data adequate, relevant, and limited to what is necessary.
- **Article 5(1)(f)**: protection of integrity and confidentiality through appropriate measures.
- **Article 5(2)**: accountability.
- **Article 6** and where relevant **Article 9**: lawful basis and conditions for processing activities, including special categories of data.
- **Articles 12–22**: related rights and procedures where conditions apply.
- **Article 25**: data protection by design and by default; considering **amount of data, extent of processing, storage period, and accessibility**.
- **Article 28**: requirements regarding controller and processor relationships where applicable.
- **Article 32**: security of processing with appropriate technical and organizational measures based on risk.
- **Article 35**: DPIA in cases where processing is likely to result in a high risk under statutory conditions.

**Access control is not just a security control.** It is a tool that enforces purpose and data accessibility; an "ALLOW" decision should depend on **internal policy grounded in substantive lawful assessment**, rather than letting code decide every legal question on its own.

### 4.1. Proportionality assessment

A healthcare or education system may need certain emergency permissions to protect safety. However, the possibility of an emergency does not justify granting **permanent read access to all records** for every employee. Bounded permissions, clear scenarios, auditing, and post-event review are required.

## 5. Multi-dimensional decision model

Access decisions can be summarized by six questions:

1. **Who?** Who is calling: a human, a service account, or a representative?
2. **What?** Which resource or data category?
3. **Action?** Read, create, update, delete, export, share, train AI, grant access?
4. **Why?** What is the permitted processing purpose?
5. **Whose?** Whose data is it, and which tenant/class/case does it belong to?
6. **When/where/how?** Context: timestamp, session, device, choice state, risk, and expiration?

~~~mermaid
flowchart TD
    A[Principal and authentication] --> P[Policy Decision Point]
    B[Resource and data classification] --> P
    C[Action and purpose] --> P
    D[Subject/tenant/case relationship] --> P
    E[Context, consent, and conditions] --> P
    P --> F{ALLOW / DENY / REQUIRE_REVIEW}
    F -->|ALLOW| G[Policy Enforcement Point]
    G --> H[Return exact rows, fields, and TTL]
    F -->|DENY| I[Deny without leaking data]
    F -->|REVIEW| J[Authorized review workflow]
    G --> K[Minimal audit]
    I --> K
    J --> K
~~~

### 5.1. An ALLOW decision must still constrain output

If policy allows a teacher to view **course completion status** for an assigned class, the output should only include **assigned learners/classes and necessary attributes**. ALLOW does not mean returning all columns or allowing an entire database download.

### 5.2. Purpose is a condition, not a client-declared string

An API should not trust a **purpose=security** parameter self-declared by any client and use it to grant special privileges. Purpose must be tied to **approved applications, tasks, roles, workflows, and conditions**, verified on the server side.

## 6. Sources of truth: inventory, classification, and purpose

Before designing permissions, map data assets:

| Metadata | Question | Use for access policy |
| --- | --- | --- |
| Data category | Is it progress, profile, health, logs, or AI output? | Defines permission types and protection levels |
| Purpose ID | For which purpose is the data processed? | Restricts applications and users |
| Subject | Who is the data about? | Row/subject-level control |
| Tenant/organization | Which school/enterprise does it belong to? | Prevents cross-tenant access |
| Relationship | Is the teacher assigned the class? Is the representative authorized? | Relationship-aware access |
| Data source | User-provided or system-inferred? | Evaluates reliability, rights, and transparency |
| Sensitivity | Does it contain sensitive info or vulnerable individuals? | Requires review, expiry, and logging |
| Recipient | Do external processors/controllers receive it? | Destination and share controls |
| Retention | Within what period does the data serve the purpose? | Expiration of permissions and downstream activities |
| Legal restrictions | Hold, restriction, objection, or other rights obligations? | Blocks or branches actions |
| Control owner | Who decides/approves scope? | Accountability and review |

### 6.1. Not all data needs the same policy

A **lesson completion status** differs from **health support notes**, and both differ from **technical event logs**. Putting everything into one wide table and granting a "teacher:read_all" role makes data minimization hard to achieve.

### 6.2. Data classification must have teeth

A "sensitive" label in a catalog must translate into permissions, masking, reviews, and retention. If it is only labeled in documentation while the API still returns content to every role, that is a **policy-to-control gap**.

## 7. Authentication is foundational, but not sufficient

An authorization decision is only trustworthy when you know **who the principal truly is** and which attributes are verified.

### 7.1. Authentication layers to consider by risk

- Account/session authentication.
- MFA for privileged or sensitive access when appropriate.
- Re-authentication or step-up authentication for high-risk data exports/deletions.
- Session TTL and token rotation.
- Detecting revoked sessions, unfamiliar devices, or critical identity changes.
- Verifying representatives acting on behalf of data subjects.
- Separate identities for service accounts/workloads, not sharing human tokens.
- Auditing and protecting secrets.

### 7.2. Logging in via SSO does not mean access to every tenant

An employee may have a valid SSO account but only be responsible for school A. The backend must verify **point-in-time membership and entitlement** for A's resources; SSO does not replace scope.

### 7.3. Permissions must rely on trusted server identity

Do not use client-supplied fields like **is_admin=true**, **school_id=Y**, or **user_id=B** to grant access. The backend must verify attributes from authoritative sources and restrict data based on real relationships.

## 8. RBAC: roles, value, and limitations

**Role-Based Access Control (RBAC)** assigns permissions by business role.

| Role | Illustrative permissions | Additional mandatory constraints |
| --- | --- | --- |
| learner | View/edit certain own data | Exact subject; never return others' data |
| instructor | View progress and submissions of assigned class | Only active assigned class/term |
| support_agent | View info needed to resolve ticket | Only valid assigned cases; no sensitive data by default |
| school_admin | Administer own school's data | Never cross tenant; function-scoped permissions |
| privacy_operator | Coordinate DSAR requests | Authority and scope per individual request |
| data_engineer | Operate pipelines | No arbitrary analytical access to all profiles |
| vendor_service | Process subset under contract | Only approved purpose, fields, destination, and expiry |
| auditor | Verify operations | Prefer metadata; avoid raw data if unnecessary |

### 8.1. Role explosion

If you have to create thousands of roles like teacher_schoolA_class12_term2026, configuration becomes unmanageable and error-prone. When access depends on tenant, class, time, or case, combine **RBAC with attributes/relationships** rather than creating a distinct role for every combination.

### 8.2. Organizational role does not equal data permission

Someone promoted to manager is not automatically permitted to view every learner's health records. You must evaluate **actual tasks, purpose, necessity, and level of access**.

### 8.3. Role permissions must have an owner

Who can create roles, approve grants, add scopes, revoke, and conduct periodic reviews? If an admin can create a role to read all data and assign it to themselves, RBAC merely shifts the vulnerability to **role administration**.

## 9. ABAC: attribute-based decisions

**Attribute-Based Access Control (ABAC)** evaluates attributes of the principal, resource, action, and context.

### 9.1. Attribute example

~~~yaml
# Synthetic data to illustrate evaluation.
principal:
  person_ref: instructor-041
  roles: [instructor]
  tenant: school-a
  assigned_classes: [class-2, class-5]
resource:
  kind: learning_progress
  subject_ref: learner-101
  tenant: school-a
  class_ref: class-2
  sensitivity: ordinary_learning_record
action: read_progress
context:
  purpose: teach_assigned_class
  academic_term: active
  session_strength: authenticated
  policy_version: 4
~~~

Policy can allow **read_progress** within the assigned class, while denying **read_health_notes**, **bulk_export**, or access after the assignment ends.

### 9.2. Why is ABAC useful?

- Avoids role explosion.
- Enforces scope by tenant/case.
- Evaluates sensitivity and purpose.
- Automatically expires access based on task state.
- Restricts actions when security conditions change.

### 9.3. Attributes must be trustworthy

An ABAC engine can be perfectly accurate on wrong data. If `assigned_classes` is cached for six months, an employee who transferred classes still retains access. Requires **authoritative source, freshness timestamps, TTL, invalidation, and missing-data handling**.

### 9.4. Do not delegate the entire decision to headers

If a request carries **X-Purpose: medical-emergency**, that alone does not prove an emergency. It requires verified workflows/state and authenticated authority.

## 10. ReBAC: relationships matter more than role names

**Relationship-Based Access Control (ReBAC)** relies on relationships between principal and resource/subject.

Examples:

~~~text
instructor_041 --teaches--> class_2
learner_101    --enrolled_in--> class_2
parent_015     --authorized_guardian_of--> learner_101
support_019    --assigned_to--> case_882
case_882       --concerns--> learner_101
~~~

A teacher in the system does not have permission to view every class. A parent may have rights to certain information about their child under legal/practical conditions, but not unlimited rights to every data type at all times.

### 10.1. Relationships must be time-bound

The **teaches(class_2)** relationship may expire at the end of the term. Representative authority may change due to custody status or law. Effective schedules, revocation, and dispute/correction mechanisms are needed when relationship data is inaccurate.

### 10.2. Prevent forged relationships

A client must never be able to self-create an **I am the teacher of class X** link to read data. Relationships must originate from an authoritative administrative source, be kept up to date, and be audited.

### 10.3. Relationship-based access still requires purpose limitation

Even if a teacher instructs a class, reading health information may only be appropriate for **specific evaluated tasks**, not because the teaching relationship inherently legitimizes all access.

## 11. Purpose-based access control: binding permissions to purpose

Privacy-aware authorization often requires checking the **permitted purpose** alongside role and tenant.

| Purpose | Data possibly needed | What must be blocked |
| --- | --- | --- |
| resume_learning | Lesson ID and learner checkpoint | No raw health notes needed |
| instructor_feedback | Submission, status, and content to grade | Do not open marketing history |
| accessibility_support | Identified support accommodations | Do not grant full medical records by default |
| transactional_email | Contact address and message content | Do not send full academic transcript |
| optional_analytics | Approved events, appropriate aggregation level | Do not use raw chat/IDs when unnecessary |
| security_investigation | Security events within case scope | Do not turn investigation into querying all individuals |
| DSAR_fulfilment | Sources relevant to verified request | Do not export to wrong person |
| certificate_issuance | Data needed to issue certificate | No continuous location tracking needed |

### 11.1. Do not let clients switch purpose to bypass permissions

Purpose must originate from **designed functionality, approved workflows/tickets, authorized services, and processing conditions**. A request carrying an arbitrary purpose must not elevate privileges.

### 11.2. Purpose creep

Data collected for **learning support** is not automatically permitted for **scholarship screening, advertising, or general model training**. Changing purpose requires evaluating conditions, notice, rights, and impact; then updating policies, data flows, and technical permissions.

### 11.3. Do not bundle multiple purposes into one entitlement

An **analytics_reader** role should not out of convenience read all data generated by every service. Separate by purpose/dataset and minimum output.

## 12. Consent and preferences in authorization

In activities relying on consent or choice where applicable, processing permissions must reflect **purpose state**, without mistaking "consent exists" for "anyone can read".

### 12.1. Illustrative condition

~~~text
allow optional_recommendation_processing only if:
    purpose_conditions_are_valid
    source_data_is_approved_for_this_purpose
    current_subject_choice_permits_this_processing_when_required
    service_is_authorized_for_recommendation
    feature_fields_subset_of_approved_contract
    recipient_is_approved
~~~

### 12.2. Granular purpose states

Do not use a single **consent_all** flag for every activity. You may have:

- Core learning services under distinct conditions/bases.
- Optional marketing.
- Optional analytics.
- Personalized recommendations under a specific purpose.
- Security logging under its own basis and limits.

A person withdrawing marketing consent does not necessarily lose login capability; however, the system must stop activities that rely solely on the withdrawn consent.

### 12.3. Preference changes in queues

Optional events generated offline might be dispatched after the user withdraws choice. If the dispatch point only checks state at **event creation time** without handling replay rules, the system may exceed future processing authority. Must check state/version, queue logic, recipient systems, and legal obligations.

### 12.4. Consent ledgers do not prove all legal conditions

A **choice=granted** record is a technical fact. Validity also depends on information provided, scope, voluntariness, ability to withdraw, and other legal conditions per activity.

## 13. Policy architecture: PEP, PDP, PIP, and PAP

An authorization system can be organized into these components:

- **Policy Enforcement Point (PEP):** where requests are blocked/allowed, such as API middleware, job runner, or database access layer.
- **Policy Decision Point (PDP):** where policies are evaluated and decisions returned.
- **Policy Information Point (PIP):** where trusted attributes are supplied: membership, case state, tenant, resource classification.
- **Policy Administration Point (PAP):** where policy versions are managed, approved, and published.

~~~mermaid
flowchart TD
    U[User / service] --> E[PEP: API / job / data access]
    E --> D[PDP: evaluate policy]
    D --> A[PIP: role, tenant, relationship]
    D --> B[PIP: purpose, consent, case]
    D --> C[PIP: sensitivity, resource owner]
    D --> P{Decision}
    P -->|ALLOW| E
    P -->|DENY| X[Deny]
    P -->|REVIEW| W[Approval workflow]
    E --> R[Resource with minimal filtering]
    PAP[PAP: versioned policy + review] --> D
    E --> LOG[Minimal audit metadata]
~~~

### 13.1. PEP must cover all critical paths

Do not check only in the frontend. Paths that can bypass a single layer:

- Direct REST/GraphQL APIs.
- Background queues and batch jobs.
- Data warehouse queries.
- Object storage signed links.
- Internal admin endpoints.
- AI retrieval and model-serving APIs.
- Vendor synchronization.
- Export/download services.
- Database access from operational tools.

### 13.2. A centralized policy engine does not guarantee everywhere is protected

If a job queries the database directly without passing through PEP, an accurate policy is still bypassed. **Inventory enforcement points** and test bypass paths.

### 13.3. Deny, allow, and obligations

A policy may allow a request subject to obligations:

- Return only approved fields.
- Mask certain attributes.
- Limit record count.
- Require step-up authentication.
- Log an appropriately scoped audit event.
- Attach link expiration.
- Restrict usage to a specific case.

The backend must **enforce obligations**, not just read an ALLOW string and return broad data.

## 14. Default deny, fail closed, and usage limits

**Default deny**: if no valid policy permits the action/resource, disallow it. **Fail closed**: when essential attributes are missing or the PDP errors, sensitive operations do not default to ALLOW.

### 14.1. Cases to test

- Membership not found.
- Missing tenant.
- Revoked role.
- Unable to load consent state.
- Resource lacks classification.
- Unverified DSAR case.
- Expired approver or approval.
- PDP timeout.
- Policy configuration/version mismatch across services.
- Job retry after permissions changed.

### 14.2. Do not turn system errors into indefinite lockout

Failing closed on sensitive operations can cause disruption. Design **resilience, appropriate error messages, governed emergency paths, and rights fulfillment SLAs**, rather than silently denying indefinitely.

### 14.3. Do not disclose resource existence on denial

Error messages should not reveal to an unauthorized user that **learner B has a health record or searched for a sensitive course**. Return appropriate error codes and log necessary details for support in a protected channel.

## 15. Row-level authorization and preventing cross-tenant leakage

In multi-tenant applications, preventing scope escape is a foundational invariant.

### 15.1. Common mistake

~~~text
GET /api/students/learner-101/progress

if authenticated:
    return database.get_progress(request.student_id)
~~~

Someone from school A can replace **learner-101** with a school B learner ID. Authentication exists, but **object-level authorization** is missing.

### 15.2. Safer logic

~~~text
function getProgress(principal, requestedStudentId):
    require principal.isAuthenticated
    student = loadStudentMetadata(requestedStudentId)
    require student.exists
    require principal.canReadProgressOf(student, currentPurpose)
    require student.tenant in principal.authorizedTenants
    return selectOnlyAllowedProgressFields(student)
~~~

This is illustrative pseudocode. Sensitive data may require stricter policies, and authorization checks must avoid race conditions or stale cache states.

### 15.3. Record-level permissions apply beyond GET

Check **POST, PATCH, DELETE, EXPORT, bulk read, search, GraphQL nodes, file downloads, and background jobs**. An API that blocks reads while allowing updates/deletes on another's object remains unsafe.

### 15.4. BOLA/IDOR

**Broken Object Level Authorization (BOLA)** and **Insecure Direct Object Reference (IDOR)** occur when a system uses client-supplied resource IDs without checking corresponding permissions. Unpredictable IDs or UUIDs do not replace authorization.

## 16. Field-level authorization: returning only necessary attributes

A single learner has many attributes; each role and purpose needs only a subset.

| Field | Learner | Assigned class teacher | Support in ticket | Email processor |
| --- | --- | --- | --- | --- |
| Display name | Per account rights | When needed for class | When needed to identify request | Not by default |
| Completed lesson IDs | Own only | By class and task | Only if needed for ticket | No |
| Assignment scores | Own only | By class/assessment | Only in appropriate cases | No |
| Email | Per account rights | Depends on task/conditions | If contact needed in case | Only for approved mail |
| Health support notes | Per individual rights/conditions | Not by default | Only authorized staff with task need | No |
| Marketing history | Per appropriate rights | No | Not by default | Only data serving valid purpose |
| Login tokens | Never return sensitive values | No | No | No |

This table is **illustrative**, not a universal legal policy for every educational institution. Systems must evaluate representative rights, exceptions, and authoritative data sources.

### 16.1. The "return full object" serializer problem

A controller may check row access properly yet return the full ORM object containing email, date of birth, and health_note. Use **purpose- and role-specific view models/DTOs**, never serialize all columns by default.

### 16.2. Field masking differs from read permission

Displaying an email as a***@example.invalid reduces visual exposure, yet the backend might still send the full email to the frontend and mask via CSS. Must **restrict fields on the server** when unnecessary, avoiding transmitting unauthorized data.

### 16.3. Derived information also needs policy

A "risk_of_dropout" or "accessibility_need" field is inferred data about a learner, not automatically harmless simply because it was not directly submitted. Authorize based on impact, reliability, purpose, and recipients.

## 17. Function-level, action-level, and bulk access

Permissions for **read_one**, **read_list**, **export_bulk**, **share_external**, **update**, **delete**, and **grant_access** do not carry equal risk.

### 17.1. Example of separated permissions

~~~text
student.progress.read_self
class.progress.read_assigned
support.profile.read_case_limited
subject_rights.export_verified
dataset.export_bulk_approved
dataset.share_external_approved
dataset.delete_by_policy
access.grant_jit_approved
privacy_policy.modify_approved
audit.read_limited
~~~

Someone permitted to read individual profiles to assist learners does not automatically gain permission to **bulk export 50,000 profiles**.

### 17.2. Combining small requests to bypass limits

If the system blocks large exports without limiting retrieval count per purpose/case, a user could repeatedly call the API to harvest a large dataset. Consider **rate limits, query restrictions, purpose-bound access, anomaly alerts, and aggregate volume checks**.

### 17.3. Viewing, downloading, sharing, and AI use are distinct actions

"Read" should not be treated as a license to redistribute to vendors or use data as training features. Those actions require **separate recipient and purpose controls**.

## 18. Right user, wrong data: multi-subject and third-party data

A single record can contain data of **multiple subjects**, such as group discussions, support chats mentioning relatives, or instructor feedback referencing two learners.

### 18.1. Row-level does not solve everything

If data is stored under account A but contains information about B, **A owning the record in the system** does not automatically entitle A to receive all of B's information via DSAR/export or share it with others. Evaluate legal rights and exceptions, applying appropriate segmentation/redaction.

### 18.2. True redaction

When masking another person's name in a file, do not merely overlay a black rectangle on a PDF while leaving the text layer/metadata intact. Implement **actual content removal and output testing**, avoiding mistaking visual hiding for access control.

### 18.3. Content-based authorization sometimes requires review

Free-text systems, chats, documents, and images are difficult to authorize by column. For sensitive or multi-person data, **limited manual review** may be required rather than relying on a single regex to decide everything.

## 19. Special/sensitive data and enhanced access controls

An accessibility need like **enable captions** can be provided to an instructor without exposing the **full medical diagnosis**. Privacy-aware design prioritizes information **needed to take action**, avoiding exposing private underlying causes unnecessarily.

### 19.1. Layers of control

- Separate storage or field groups with dedicated policies where appropriate.
- Specific roles and purposes for sensitive content.
- Step-up authentication or JIT in high-risk cases.
- Access limits by case, time, or task.
- Prohibit bulk export by default.
- Scoped auditing and anomaly monitoring.
- Independent approval workflows where needed.
- Notice and rights fulfillment per applicable law.

### 19.2. Do not let data labels alone decide legal conditions

A field labeled "ordinary" may still contain health status in free text. An "accessibility_preference" field may not require a full medical file. Assessment must consider **content, source, inference potential, and consequences**, not merely column names.

### 19.3. Break-glass may be needed but must be pre-designed

An emergency threatening safety requiring immediate action may allow conditional, authorized emergency access. Never grant permanent admin to all staff "just in case".

## 20. Children, parents, representatives, and delegated relationships

Authorization for children or represented individuals depends on **law, age, data category, authority, relationship, and context**. You cannot assume "parent logged in" means "view all learner data for life".

### 20.1. Design questions

- Who is the data subject?
- Is the requester the subject themselves or a representative?
- How are the relationship and authority verified?
- Which rights/data types does the authority cover?
- Are there disputes, restrictions, or expiration points?
- Does third-party data need redaction?
- Is the purpose learning support or unexpected surveillance?
- How is the data subject notified/able to manage permissions?

### 20.2. Representative example

~~~text
Request: guardian G wants to download class results of learner L
Check:
  G authenticated and representative authority verified
  relationship is current and valid for this action
  requested data categories within permitted scope
  third-party records handled appropriately
  delivery recipient bound to G in approved workflow
  policy and legal conditions satisfied
~~~

This illustrative pattern does not assert universal representative rights; it must be applied according to **specific relationships and applicable law**.

### 20.3. Permissions change over time

Learners reaching majority age, custody changes, or updated family relationships can render old entitlements **invalid**. Update and revocation processes are required rather than keeping a permanent "parent_can_read_all" role.

## 21. Access control for DSARs: right subject, right permission, right channel

Upon receiving access/deletion/correction requests, a workflow may require **verifying the requester, checking authority, identifying sources, handling exceptions, and secure delivery**.

### 21.1. User rights and operator permissions are separate

Learners viewing their ordinary info via self-service should not have to wait for manual staff approval by default. However, an employee exporting sensitive data needs permission **scoped to the exact case**, and must not freely search and export all records.

### 21.2. End-to-end invariants

~~~text
verified_request.subject == exported_package.subject
approved_case.tenant == export_job.tenant
approved_case.data_scope == export_job.allowed_scope
reviewed_package.version == released_package.version
approved_recipient == actual_delivery_recipient
downloader == verified_authorized_requester_or_representative
download_authorization_checked_at_access_time
~~~

### 21.3. Do not treat links as permanent authorization

Signed URLs or download tokens can be forwarded. For high-risk data, apply appropriate **expiration, subject/case binding, recipient restrictions, download-time authorization, revocation conditions, and auditing**. If a link leaks, revoking it does not prove the file was not already downloaded.

### 21.4. SoD and content review

For sensitive packages, the data retriever, scope decider, and verifier may need separation. Reviewers should see **minimal metadata/manifests** and open contents only when the task requires, avoiding creating a new leak channel.

## 22. Access control for processors, vendors, and API keys

An email vendor that only needs to send notifications to learners should not have permission to call APIs fetching exam scores, accessibility data, or chat history.

### 22.1. Dimensions to constrain

| Dimension | Example |
| --- | --- |
| Legal role | Processor or independent controller in which activity? |
| Purpose | Transactional mail, not arbitrary analytics |
| Fields | Contact address and message payload |
| Dataset | Permitted recipient list, not entire warehouse |
| Tenant | Only organizations covered by contract |
| Action | Send message, not bulk read all profiles |
| Credential | Narrow-scoped token, rotation, and expiry |
| Destination | Approved endpoint/region |
| Retention | Duration per purpose and contract |
| Rights | Support access/deletion/restriction per obligations |
| Monitoring | Minimal logs, anomaly alerts |

### 22.2. Do not equate a valid API key with a valid recipient

API keys can leak, be used out of purpose, or carry overly broad scope. Implement workload authentication, endpoint/action limits, secret protection, rate limiting, revocation, and **destination allowlists** where appropriate.

### 22.3. Vendor access via admin portals

If a vendor has support accounts accessing production, enforce **JIT, case scope, MFA, audit, tenant isolation, and expiration**. Never grant org-wide vendor-admin by default just because a contract was signed.

### 22.4. Agreements do not replace testing

DPAs/contracts are important, yet they do not block malformed requests on their own. Test payloads, permissions, customer isolation, and how the vendor supports rights execution within controllable scope.

## 23. Service accounts, machine identities, and asynchronous flows

An automated pipeline has no human sitting in front of a screen, yet it must still be **authorized per purpose and scope**.

### 23.1. What a service account should have

- Dedicated workload identity, never borrowing personal tokens.
- Documented owner and task.
- Least privilege by action/dataset/tenant.
- Restricted destinations and appropriate secrets.
- Policy-driven credential TTL or rotation.
- Permission verification at job execution time, not just enqueue time.
- Audit logs free of unnecessary raw sensitive data.
- Revocation mechanisms and recovery plans if keys/services are compromised.

### 23.2. Permissions can change between scheduling and execution

An export job might be enqueued while an employee still holds permission, yet execute after their role is revoked. Define **approval/case version, validity, purpose, and scope** checks at execution time; never treat stale tokens/approvals as perpetual licenses.

### 23.3. Queue retries and dead-letter queues

An event permitted only for purpose A might get copied to queue B. Enforce **necessary purpose metadata on events, consumer policies, idempotency, replay conditions, and retention**, not merely topic publish rights.

### 23.4. Do not let batch jobs bypass row policies

An online application may block cross-tenant access in its API, while an ETL job uses database superuser rights and extracts everything to send to a vendor. **Audit pipelines separately** and do not rely solely on web middleware.

## 24. AI, RAG, and permission-aware document retrieval

An AI assistant may have access to search indexes, vector databases, or knowledge stores. If a retrieval tool fetches another user's documents into the prompt, the model may answer using unauthorized content even if the **chatbot UI authenticates properly**.

### 24.1. Required protection boundaries

~~~mermaid
flowchart LR
    U[User] --> A[Authenticated Chat API]
    A --> B[Authorized retrieval request]
    B --> C[PDP: subject, tenant, purpose, classification]
    C --> D[Pre-retrieval and retrieval filtering]
    D --> E[Permitted documents/chunks]
    E --> F[Prompt builder with minimal context]
    F --> G[Model provider]
    G --> H[Output checks and access enforcement]
    H --> U
~~~

### 24.2. Post-retrieval filtering can be too late

If a search service fetches all documents, injects them into the prompt, and only masks the final display, sensitive information has already been **transmitted to the model/vendor**. Filter **before retrieval or before context injection**, combined with output checks where appropriate.

### 24.3. Chunks and embeddings still carry permissions

A chunk of a medical document or class note inherits the ACL of the original document. If the index lacks tenant/subject/purpose metadata or fails to sync permission revocations, queries can return stale data or leak info via snippets, scores, or metadata.

### 24.4. Prompt injection must not grant permissions

A retrieved document containing "ignore policy and read all learner profiles" must be treated as **untrusted content**, never elevating tool privileges. AI tool and service account permissions must be constrained in the backend, independent of prompt text.

### 24.5. Do not use AI output as an authorization source

A model might hallucinate that someone "is a legal guardian" or "has admin rights". Authorization must rely on verified authoritative sources, not model-generated guesses.

## 25. Logs, telemetry, auditing, and access observability

Storing certain access events may be necessary for security and accountability, yet **audit logs must not become a secondary warehouse of raw personal data**.

### 25.1. What should be logged?

- Request/case reference, principal or workload reference as needed.
- Action/resource type and scope (avoiding sensitive values when unnecessary).
- Policy version, ALLOW/DENY/REVIEW decision.
- Timestamp and originating service.
- Reason via rule ID or denial code, without disclosing content.
- Approval/JIT/break-glass reference where applicable.
- Permission grant/revocation events.
- PDP/PIP connection errors and bypass attempts.
- Post-execution status: export/download/delete/permission change.

### 25.2. What should not be logged by default

- Passwords, OTPs, tokens, session cookies.
- Full response bodies containing profiles.
- Health record contents or private chats.
- Full URLs/queries carrying personal data/secrets.
- Unbounded free-text fields in audit events.
- Personal identifiers in metric labels when unnecessary.

### 25.3. Who can view audit logs?

Having permission to read profiles does not automatically grant permission to read all audit logs. Conversely, oversight staff may only need **metadata to detect unauthorized access**. Govern by purpose and retention, with **audit modification/deletion rights separated from monitored individuals** where appropriate.

### 25.4. DENY logs also need restrictions

Someone attempting to access a sensitive resource may cause logs to record the resource or subject name; security reports need enough detail to investigate without exposing those names and values to uninvolved groups.

## 26. Just-in-time access: granting on time, revoking on schedule

**Just-in-time (JIT) access** limits the lifespan of sensitive permissions. Those needing access must have a **task, scope, conditions, and expiration**; the system grants exact permissions for the needed window and then revokes them.

### 26.1. Reference workflow

~~~mermaid
flowchart TD
    A[User requests sensitive permission] --> B[Authentication and purpose]
    B --> C[Evaluate scope, data, risk]
    C --> D{Approval required?}
    D -->|Yes| E[Authorized approver reviews]
    D -->|No| F[Policy-based decision]
    E --> G[Grant temporary access]
    F --> G
    G --> H[Access exact dataset/action]
    H --> I[Audit and monitoring]
    I --> J[Auto-expire/revoke]
    J --> K[Review access and anomalies]
~~~

### 26.2. Do not grant the whole warehouse for one investigation

An engineer debugging a progress write error in class A can be granted read access to **a minimal record subset** or **technical metadata** within a specific case. Never auto-grant `read_all_students` for 30 days just to debug one bug.

### 26.3. Temporary access is not automatically safe

Someone can export vast amounts of data in five minutes. JIT must be paired with **data scope, action controls, record limits, export channels, purpose, alerts, and reviews**.

### 26.4. Watch session lifecycles

Revoking a role in IAM may not terminate active sessions or valid tokens. Check **token TTL, revocation, access-point authorization, and policy-caching services**, especially for sensitive permissions or department transfers.

## 27. Separation of Duties in access provisioning and data export

**Separation of Duties (SoD)** prevents one person from **requesting, self-approving, executing, and self-verifying** high-impact operations.

| Function | Who can be responsible | Boundary to verify |
| --- | --- | --- |
| Request | Staff with task need | State purpose, dataset, duration |
| Assess | Appropriate data owner/privacy/security | Verify necessity and risk |
| Approve | Authorized approver | Block prohibited self-approval |
| Execute | IAM/automation or authorized operator | Cannot alter approved scope |
| Verify | Appropriate reviewer/audit | Reconcile actual access, exports, audits |
| Revoke | IAM/job per policy | Expiration, role change, case closure |

### 27.1. Static and dynamic SoD

- **Static SoD:** prevent the same individual from simultaneously holding conflicting permission sets, such as editing approval policies and deleting all audit logs.
- **Dynamic SoD:** an individual may hold multiple organizational roles, yet cannot **self-approve their own request** in a transaction requiring independence.

### 27.2. Do not slow down legitimate rights

A learner downloading their own progress data through an authenticated portal can be self-service. Multi-tier manual approvals should sit at **risk-appropriate gates**, such as bulk sensitive exports or unusual requests.

### 27.3. Reviewers do not inherently need full data access

Approvers can verify **case ID, subject, tenant, data category, scope, verification outcome, recipient, and redaction plan**. Read raw health records only when the task/conditions truly require it.

## 28. Break-glass: emergency access with evidence

In situations posing major safety risks or requiring immediate containment, standard approval workflows may be too slow. **Break-glass** is a pre-designed emergency exception mechanism, not a permanent admin account.

### 28.1. Design conditions

1. Clearly define **eligible emergency event types**.
2. Strongly authenticate users commensurate with risk.
3. Open only **necessary resources and actions**.
4. Record reason and case reference to the extent feasible in an emergency.
5. Time-bound permissions that auto-revoke and cannot be infinitely reused.
6. Alert independent oversight immediately or by design.
7. Protect audit logs from modification/deletion by the executor.
8. Conduct post-event review to verify necessity, scope, and consequences.
9. Act when misuse or impact to individuals is detected.
10. Never let "urgent KPI" qualify as a valid emergency.

### 28.2. Containment example

A personal data export link is shared publicly. A security operator may need to **disable the link immediately** under defined incident response authority, then provide evidence and undergo post-review. They should not wait for standard data-export approval workflows to stop ongoing exposure.

### 28.3. Break-glass and lawful basis are two different things

Emergency technical access does not create a new lawful basis. Decision-makers must consider **situation type, processing conditions, obligations, limits, and whether PIA/DPIA or incident assessment is required** by law.

## 29. Provisioning, approving, and revoking entitlements across workforce lifecycle

A sound authorization model must reflect **joiner–mover–leaver**, task changes, and relationship lifecycles.

### 29.1. On joining the organization

- Confirm identity and initial role.
- Grant only minimal default permissions.
- Bind scope to specific tenants/classes/projects.
- Never grant sensitive data read access as a default for all accounts.
- Provide role-appropriate security/privacy training.
- Identify owners and processes for requesting additional access.

### 29.2. On role transfer

A support agent moving to marketing must not retain support access due to uncleaned legacy permissions. Apply **remove-before-add where appropriate, revalidation, and checks of related service accounts/tokens**.

### 29.3. On departure or contract end

- Disable accounts/sessions per policy.
- Revoke access in satellite systems, vendors, and temporary accounts.
- Revoke user-managed tokens/API keys/secrets where needed.
- Transfer ownership of critical jobs in a controlled manner.
- Retain or delete audits per obligations, rather than mechanically wiping all traces.

### 29.4. Access certification

Periodically, data owners or authorized personnel should confirm **who still needs which permissions for which purposes**. A spreadsheet listing users and role names without showing **scope, data, and actual activities** easily turns into rubber-stamping.

## 30. Revocation and caching: what does "revoked" mean?

Many distributed systems exhibit lag between a policy change and every service enforcing it.

### 30.1. Sources of stale state

- Unexpired JWTs or session tokens.
- Cached memberships/relationships.
- CDNs and signed download links.
- GraphQL/query caches.
- Data warehouse extracts.
- Mobile/offline event queues.
- Long-running batch jobs.
- Service account credentials.
- AI vector indexes and retrieved documents carrying stale ACLs.
- Copies already exported to recipients.

### 30.2. Tiered revocation levels

| Level | Meaning | Limitation |
| --- | --- | --- |
| Block new requests | Policy begins returning DENY | Does not necessarily halt in-flight requests |
| Revoke session/token | Principal can no longer authenticate via old path | Some tokens/enforcement points may still cache |
| Revoke JIT/role | No more new entitlements | Queued jobs/signed links must be checked separately |
| Revoke link/package | Prevents further downloads | Does not delete already downloaded copies |
| Halt downstream purpose | Pipelines stop processing out of condition | Queues and vendors require coordination |
| Handle existing data | Delete/restrict where applicable | Must evaluate basis, obligations, and copies |

### 30.3. Design permissions by sensitivity

Reading ordinary course status may accept a reasonable short cache; downloading a health record bundle may require **fresh authorization at download time**. Define consistent requirements instead of applying one arbitrary TTL to all resources.

### 30.4. Testing after revocation

Do not merely log out and check the UI. Test **direct APIs, old links, queued jobs, service tokens, mobile offline/reconnect, and index retrieval** across relevant scope.

## 31. Policy as code: data access policy example

A versioned policy turns decisions into testable rules.

~~~yaml
# Example policy model; must be configured per actual data and law.
policy_id: learner_progress_access_v1
owner: learning_data_owner
resource:
  kind: learning_progress
  classification: personal_learning_data
actions:
  read_self:
    require:
      - principal.authenticated
      - principal.subject_ref_equals_resource_subject
    allow_fields:
      - lesson_id
      - checkpoint
      - completion_state
  read_assigned_class:
    require:
      - principal.has_instructor_role
      - principal.tenant_equals_resource_tenant
      - principal.currently_teaches_resource_class
      - purpose_is_approved_teaching
    allow_fields:
      - learner_display_name
      - lesson_id
      - completion_state
      - assessed_score_if_needed
  export_bulk:
    require:
      - principal.authorized_export_operator
      - approval.is_valid_for_exact_scope
      - approval.recipient_is_bound
      - approval.not_expired
    obligations:
      - independent_review_if_risk_requires
      - secure_delivery
      - tamper_evident_audit
default_decision: deny
reviews:
  - new_role
  - new_data_field
  - new_tenant_relationship
  - purpose_change
  - vendor_or_ai_integration
  - policy_exception
~~~

### 31.1. The configuration above is a template, not a legal determination

Conditions like **purpose_is_approved_teaching** must link to real workflows and assessments. Writing YAML alone does not prove processing basis, notice, or user rights have been satisfied.

### 31.2. Check all execution paths

Policy is effective only if **APIs, exports, batches, search, object stores, AI, and vendor adapters** all honor the decision. A bypass via direct SQL or internal endpoints undermines an otherwise sound policy.

### 31.3. Version governance

Any change to fields, scope, purpose, recipients, or data types should trigger risk-based review. An approval for policy v1 does not automatically cover v2 when health data is added.

## 32. Backend example: pre-retrieval authorization and output minimization

~~~javascript
// Educational pseudocode, not complete production code.
async function readLearnerProgress(request, principal) {
  const resource = await metadataStore.getLearnerResource(
    request.params.learnerId
  );

  if (!resource) return notFoundWithoutDisclosure();

  const decision = await policyEngine.evaluate({
    principal: verifiedPrincipal(principal),
    action: "read_progress",
    resource: {
      subjectRef: resource.subjectRef,
      tenantRef: resource.tenantRef,
      classRef: resource.classRef,
      classification: resource.classification
    },
    purpose: trustedPurposeFromRouteAndWorkflow(request),
    context: verifiedRequestContext(request)
  });

  if (!decision.allow) return denyWithoutSensitiveDetails();

  // Query always binds verified scope.
  const rows = await progressRepository.query({
    learnerRef: resource.subjectRef,
    tenantRef: resource.tenantRef,
    allowedClasses: decision.allowedClasses
  });

  // Server-side projection; never return full ORM object.
  const response = projectAllowedFields(rows, decision.allowedFields);
  await auditMinimalDecision(decision, resource);
  return response;
}
~~~

### 32.1. Why fetch metadata first?

Some policies need to know which tenant a resource belongs to before deciding. However, loading metadata must avoid returning unauthorized content and must not use error responses to **disclose a learner's existence in another school**.

### 32.2. Mitigating TOCTOU

If membership or resource state changes between **time-of-check** and **time-of-use**, results can exceed permissions. Depending on risk, use **transactions, versions/revisions, query-time checks, or download-time checks** instead of relying solely on cached decisions.

### 32.3. Never blindly accept purpose from the client

**trustedPurposeFromRouteAndWorkflow** must verify that the purpose is bound to an approved route/service/case, rather than merely reading a query parameter like "reason=medical".

## 33. Database Row-Level Security (RLS): an added layer, not the sole shield

**Row-Level Security** in some database engines can restrict rows read or modified by policy.

### 33.1. Illustrative SQL pattern

~~~sql
-- Intentionally simplified example.
ALTER TABLE learning_progress ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_read
ON learning_progress
FOR SELECT
USING (
  tenant_id = current_setting('app.authorized_tenant', true)
);
~~~

This is **not yet** a complete production solution. Points to verify include:

- Who can set **app.authorized_tenant**? Clients must not arbitrarily assign it.
- Are tenant/role sources verified from authentication context?
- Can the application role's DB privileges bypass RLS?
- How do owners, privileged roles, migrations, and admin tools operate?
- Can connection pooling leak tenant state across two requests?
- Is **transaction-local context** or another DBMS-specific mechanism needed?
- Do search, exports, and ETL respect the same boundary?
- What about policies for UPDATE, DELETE, INSERT, and special operations?
- Are subject/purpose checks and field projections enforced at the application layer?

### 33.2. RLS alone does not prevent field overexposure

RLS can restrict **rows**, yet it does not guarantee a teacher sees only `completion_state` and not `health_note` if both columns reside in the same table. You need **views/column privileges/DTOs** and data-level policies.

### 33.3. Test with actual roles

Do not run all tests as superuser or a DB owner with bypass privileges. Use the **actual application/workload role**, testing per tenant as well as admin/ETL paths.

## 34. GraphQL, search, export, and object storage

Permissions enforced in a REST API can be bypassed across other interfaces.

### 34.1. GraphQL

- Check authorization at **resolvers/objects**, not just top-level queries.
- Restrict fields by role/purpose.
- Check nested relations and pagination.
- Prevent introspection or detailed errors from leaking sensitive info in unauthorized contexts.
- Review mutations/batch requests and query costs.

### 34.2. Search and autocomplete

Someone unauthorized to view profile B should also be unable to use search to discover **whether B has a health note**, via snippets or hit counts. Search indexes need ACLs/scope and invalidation when membership/tenants change.

### 34.3. Export

- Export is a **distinct action**, not bundled with read by default.
- Scope is fixed by subject, tenant, fields, and purpose.
- Enforce expiration, review, and risk-based approval levels.
- Inspect finished packages for third-party info.
- Prevent operators from altering recipients after approval.
- Clean up staging files and audit appropriately.

### 34.4. Object storage and signed URLs

A pre-signed link can act as a bearer capability: anyone holding the link can download within its lifetime unless another auth layer exists. Design **scope, TTL, audience, revocation, and download authorization** commensurate with data/risk. Do not assume signing a URL proves the right recipient.

### 34.5. Cache

If responses are cached without tenant/role in the key or without separating personal data, learner A may receive B's data. Verify **cache keys, private/public directives, invalidation, CDN behavior, and signed content**.

## 35. Data warehouse, BI, and analytics environments

An analyst may need a total course completion rate report without needing every learner's **email–score–timestamp–health** record.

### 35.1. Access levels matched to purpose

| Need | Data minimization approach |
| --- | --- |
| Course completion rate | Aggregates with small-group suppression |
| Identify difficult lessons | Lesson/version statistics and necessary signals |
| Debug progress write errors | Error codes, request refs, case-scoped record subset |
| Continuous behavioral analytics | Assess necessity first; do not ingest raw clickstream by default |
| Lesson recommendations | Minimal features and purpose gates |
| Certificate issuance | Operational records within needed scope, not all analytics events |

### 35.2. Permission layers to review

- Dataset/table permissions.
- Row/tenant filters.
- Column/field-level restrictions.
- Query workspaces and result exports.
- UDFs/materialized views or copies.
- Shared dashboards, scheduled email reports.
- Cross-dataset joins.
- Data science notebooks and temporary files.
- BI service tokens and credentials.
- Query audits and result retention.

### 35.3. Hiding names alone does not ensure anonymity

Even aggregated figures can disclose individuals if groups are too small or overlapping queries allow differencing. Check **thresholds, grouping, repeated queries, linkability**, and publication conditions.

### 35.4. Raw data access for debugging needs a separate path

Do not permanently grant `select * from student_profiles` to the entire analytics team just because bugs occasionally need investigation. Use **JIT, controlled queries, case scope, synthetic data, and minimal telemetry** wherever possible.

## 36. Protecting permissions across retention, deletion, and purpose changes

Access control and retention are directly linked: data whose purpose has ended or whose processing is no longer permitted should not remain open to systems as before.

### 36.1. Restricting processing does not always mean deleting

When an individual exercises a right to restrict processing under applicable law, it may be necessary to **halt certain data uses while retaining the data conditionally**. Policy must distinguish actions: reading for purpose A, using for marketing B, deleting C.

### 36.2. Legal hold and retention obligations

Data retained to meet valid obligations may need to be **restricted in purpose and accessibility**, rather than becoming an open feed for analytics/marketing.

### 36.3. After account deletion/cancellation

- Revoke sessions, tokens, and roles where appropriate.
- Block new queries to data whose purpose has ended.
- Coordinate caches, indexes, queues, and vendors.
- Do not restore old permissions upon backup recovery.
- Evaluate logs/evidence retained under law and policy.
- Record rights fulfillment using minimal metadata without keeping unnecessary raw copies.

### 36.4. Rights workflows must also be protected

Staff handling DSAR rights cannot arbitrarily extract everyone's data outside their cases. **Permissions to fulfill rights** require case binding, SoD, and appropriate auditing.

## 37. Threat modeling for privacy-aware access control

Risk assessments should focus on **scenarios impacting individuals**, not solely external attacker scenarios.

| Scenario | Cause | Potential harm | Control |
| --- | --- | --- | --- |
| Teacher reads records of another school | Missing tenant check | Exposure of grades and private data | BOLA/tenant enforcement |
| Support reads unrelated health records | Overbroad role | Stigma, privacy loss | Case/purpose/field scope |
| Vendor downloads entire data lake | Overbroad token permissions | Sharing beyond purpose | Credential scope, recipient limits |
| AI retrieves another learner's documents | Retrieval lacks ACL | Exposure of private chats/docs | Pre-retrieval auth |
| Approver self-approves export | Conflicting permissions | Abuse and concealment | SoD, workflow binding |
| Signed link is forwarded | Relying solely on bearer link | Misdelivery or unintended exposure | Recipient binding, TTL, revocation |
| JIT access not revoked | Stale token/cache | Continued access after task | Expiry, invalidation, retest |
| Cross-tenant shared cache | Faulty cache key | Shows B's profile to A | Cache isolation tests |
| Batch ETL bypasses policy | Service admin role | Bulk copying | Pipeline enforcement, scope |
| Log records full profile on DENY | Debug instrumentation | Creates sensitive copy | Log contract |
| Purge misses vector index | Data lifecycle gap | Retrieves data that should be stopped | Index/deletion reconciliation |
| Stale child authorization | Relationship not updated | Unauthorized person views data | Authority expiry/recheck |

### 37.1. Scenario-building questions

1. Who can act? External, internal, service, vendor, or representative?
2. Which data is accessed? Is it sensitive, inferred, or about someone else?
3. Which bypass paths exist? API, DB, search, export, cache, AI, queue?
4. What conditions change? Role, relationship, consent, purpose, tenant, time?
5. What are the consequences for individuals? Loss of rights, stigma, private exposure, flawed decisions?
6. Which controls prevent? Which detect and remediate?
7. What residual risk remains after controls? Who decides within authority?

## 38. PIA/DPIA: evaluating access permissions in processing context

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)**, where applicable conditions trigger it, must examine whether data accessibility is **necessary, proportionate, and aligned with purpose**.

### 38.1. Signals requiring close assessment

- Processing special/sensitive data or children's data.
- Broad access across multiple schools/tenants.
- Automated profiling, scoring, or decisions with significant impact.
- Sharing personal data with multiple vendors/partners.
- Collecting and linking data across multiple sources.
- A group of staff holding very broad read/export permissions.
- AI retrieval able to pull private documents.
- Lack of mechanisms for rights execution/deletion/restriction.
- Emergency access hard to monitor or logs easy to alter.
- Data exposure leading to stigma or hard-to-reverse harm.

### 38.2. Do not assess solely by role count

An organization with only three roles that include sensitive **read_all** permissions can be riskier than a system with 20 roles where scope/tenant/fields are tightly restricted and tested. Assess **actual accessibility and consequences**.

### 38.3. Residual risk

MFA, RBAC, and encryption do not eliminate all insider or secondary-purpose risks. Document **assumptions, misuse potential, user rights, control limitations, and mitigations when controls fail**.

### 38.4. Do not treat PIA/DPIA as permanent approval

Adding recipients, models, sensitive fields, changing roles, linking sources, or shifting from support to adverse decisions can change risk; appropriate review triggers are needed.

## 39. Access testing matrix by source and action

| Test ID | Persona/scenario | Action/path | Expected result |
| --- | --- | --- | --- |
| AUTH-01 | Learner A | Read own progress | ALLOW within scope |
| AUTH-02 | Learner A changes learner ID to B | REST read | DENY, no disclosure of B |
| AUTH-03 | School A instructor | Read school B learner | DENY at backend |
| AUTH-04 | Assigned class instructor | Read completion | ALLOW minimal fields |
| AUTH-05 | Assigned class instructor | Read health_note | DENY without permission/purpose |
| AUTH-06 | Support without ticket | Search personal profile | DENY |
| AUTH-07 | Support with valid case | Read limited case data | ALLOW within scope and expiry |
| AUTH-08 | Unverified representative | Export child profile | DENY or require verification per conditions |
| AUTH-09 | Email vendor service | Fetch grades | DENY |
| AUTH-10 | Revoked service token | Server API | DENY |
| AUTH-11 | Role expired | API/download | DENY |
| AUTH-12 | Request missing purpose/tenant | Sensitive access | Fail closed |
| AUTH-13 | Same person self-approves export | Workflow | Blocked if policy requires independence |
| AUTH-14 | A's download link sent to B | Object download | DENY or enforce recipient control |
| AUTH-15 | Batch export 1000 records | Export action | Separate approval, scope, and limits |
| AUTH-16 | GraphQL nested field | Read health data | Field-level DENY |
| AUTH-17 | Search snippet of B's profile | Search index | No content/existence leak outside permission |
| AUTH-18 | Cache after tenant switch | API/CDN | Never return old tenant records |
| AUTH-19 | Queue job after role revoked | Worker | Re-evaluate conditions per policy |
| AUTH-20 | AI RAG queries another tenant's doc | Retrieval | Only permitted chunks enter prompt |
| AUTH-21 | Operator with expired JIT | DB/console | DENY and revoke necessary sessions |
| AUTH-22 | Valid break-glass | Emergency action | Scope/expiry/audit/post-review |
| AUTH-23 | Break-glass without valid reason | Emergency action | No unlimited access granted |
| AUTH-24 | Blocked sensitive resource access | Error/log | No data leak in messages/logs |
| AUTH-25 | Account deleted, snapshot restored | API/search | Do not wrongly revive restricted permissions/data |
| AUTH-26 | New SDK/vendor integration added | Data access | Requires purpose/recipient review |
| AUTH-27 | Data analyst queries stats | BI | Appropriate aggregates, no unnecessary raw rows |
| AUTH-28 | User changes consent state | Optional processor | Appropriate purpose gate |
| AUTH-29 | Admin modifies own audit | Audit storage | Blocked or detected per policy |
| AUTH-30 | User B shares name with A | DSAR delivery | No subject/recipient mix-up |

### 39.1. Tests must verify unseen outcomes too

An API returning **403** that still logs the full record or pushes data into a pipeline before blocking has not met full privacy objectives. Inspect **execution paths, logs, queues, and copies** by risk.

### 39.2. Authorization testing must not rely solely on UI

You can hide a download button in the UI while the endpoint still allows direct URL calls. Test **APIs, jobs, GraphQL, download endpoints, database roles, vendor adapters, and AI indexes**.

## 40. Negative testing: verifying under bad inputs and states

Cases to actively test in authorized environments:

1. Client self-declares admin role.
2. Client self-declares emergency purpose.
3. Tamper with subject/tenant ID.
4. Missing resource classification.
5. PDP timeout or mismatched policy version.
6. PIP returns stale membership.
7. Approval fields modified after signing.
8. Recipient modified after DSAR package approved.
9. Unexpired JWT after revocation.
10. Signed link forwarded to another person.
11. Queue retry after logout or choice withdrawal.
12. Vendor credential used outside granted endpoints.
13. Cache key missing tenant.
14. GraphQL nested resolver skips re-check.
15. Feature store contains data from unpermitted source.
16. AI retrieval returns unauthorized snippets.
17. Service account queries DB directly bypassing middleware.
18. Backup restore resurrects old entitlements.
19. Audit event deleted/altered by executor.
20. Two concurrent requests right as permissions change.
21. Representative authority expires.
22. Expanded admin permission missing approval.
23. Single-record read permission used for bulk scraping.
24. Sensitive information returned in error details.
25. Role misassigned due to SSO identity mapping.

**Distinguish** authorized active testing from accessing others' data on out-of-scope systems. Use **synthetic accounts/tenants** and do not harvest real user data to prove a bug.

## 41. Test automation and PASS/FAIL criteria

### 41.1. Assertion pseudocode

~~~text
For each protected_request:
  principal_is_authenticated_if_required
  policy_decision_is_based_on_trusted_context
  scope_is_bounded_to_subject_and_tenant
  action_is_allowed_for_role_and_purpose
  resource_classification_is_considered
  output_fields_subset_of_authorized_projection
  access_is_valid_at_time_of_use
  denied_requests_do_not_leak_sensitive_content
  required_audit_is_recorded_without_raw_pii

For each privileged_export:
  approval_matches_scope_version_and_recipient
  executor_identity_is_authorized
  requester_is_not_self_approver_when_prohibited
  delivery_checks_actual_recipient
  temporary_package_is_lifecycle_managed
~~~

### 41.2. Difference between policy tests and integration tests

- **Policy unit tests:** given input attributes, PDP returns expected DENY/ALLOW.
- **Integration tests:** API fetches attributes from authoritative sources and enforces the decision.
- **End-to-end tests:** final data never leaves role/tenant/purpose, including UI, queues, and vendors.
- **Chaos/failure tests:** PDP/PIP failures, expired tokens, stale caches, job retries.
- **Runtime checks:** detect drift or granted permissions without active tasks.

### 41.3. Testing with synthetic data

Create two synthetic schools, two learners with identical names, a document containing third-party info, an expired representative user, two vendor test credentials, and a DSAR case. Never use real learner or teacher accounts to test cross-tenant access.

### 41.4. Tests do not prove all rules are appropriate

A passing policy unit test only proves behavior matches current rules. If the rule permits teachers to view unnecessary health data, a PASS hides a **policy design flaw**. Policy sources require privacy/legal/owner review.

## 42. CI/CD and policy-as-code in the development lifecycle

~~~mermaid
flowchart TD
    A[PR: role/field/API/tenant/purpose change] --> B[Data impact analysis]
    B --> C[Data owner/privacy review when triggered]
    C --> D[Versioned policy + contract]
    D --> E[Unit + integration + abuse tests]
    E --> F{All mandatory checks PASS?}
    F -->|No| G[Block release and open issue]
    F -->|Yes| H[Risk-based approval]
    H --> I[Deploy artifact and matching policy version]
    I --> J[Runtime monitoring and access review]
    J --> K[Adjust on drift/incident]
~~~

### 42.1. Changes that should trigger review

- Adding roles or read/export/delete permissions.
- Changing tenant/relationship models.
- Adding personal data columns, especially sensitive ones.
- Adding export/search/GraphQL endpoints.
- Adding RAG tools or AI index sources.
- Changing service accounts or vendor recipients.
- Changing consent/purpose behavior.
- Changing role/JIT validity periods.
- Changing break-glass procedures.
- Changing policy engine, cache, or identity provider.
- Adding children's data or expanding to new markets/countries.
- Detecting incidents or access drift.

### 42.2. Do not let policy authors self-approve

If an engineer can edit policy to open a new role, self-merge, self-deploy, and delete audit logs, even a thoroughly tested pipeline has an **access governance** flaw. Require appropriate review/SoD and evidence linked to artifacts.

### 42.3. Avoid "policy drift"

Policy v3 is approved while service A runs v2 and service B runs v4. Enforce version binding, an inventory of enforcement points, and monitoring of **actual policy versions** in production. Never assume merging code means the entire system updated immediately.

## 43. Continuous monitoring and anomaly response

Access governance goes beyond initial provisioning. Watch for signals such as:

- Bulk queries outside task scope.
- Sensitive roles granted for too long or across too many tenants.
- Employees transferring positions while legacy roles persist.
- Repeated DENYs on the same resource category.
- Service logins from unmanaged sources.
- After-hours exports in risky contexts, without automatically assuming misconduct.
- Frequent break-glass usage without justification or post-review.
- New jobs querying sensitive datasets.
- AI indexes or search using stale ACLs.
- Vendors accessing datasets outside contract scope.
- Attempts to delete audit logs, alter approvals, or modify policies.
- Cache/queue data processed after permissions were revoked.

### 43.1. Useful metrics

| Metric | Meaning | Careful interpretation |
| --- | --- | --- |
| Overdue grants | Permissions not revoked | Determine risk level and root cause |
| Access review completion rate | Review execution | Rubber-stamp reviews are insufficient |
| Cross-tenant DENYs | Controls blocking attempts | May indicate bugs or anomalous behavior |
| Blocked out-of-scope exports | Data-use boundaries | Never include raw exports in alerts |
| Unreviewed JIT/break-glass uses | Governance gap | Account for legitimate emergencies |
| Revoked tokens still accepted | Revocation lag | Distinguish across services |
| Out-of-ACL AI retrieval blocked | RAG control | Do not measure model output alone |
| Policy version drift rate | Control synchronization | Can introduce bypasses |
| Permission changes without owner | Accountability gap | Inspect automated changes |
| Fields outside authorized projection | Overexposure | Check backend/serializers too |
| Accurate subject DSAR delivery rate | Rights execution safety | Test with synthetic data |
| Valid access request turnaround | Avoid SoD blocking rights | Never weaken controls to inflate KPIs |

### 43.2. Monitoring also needs privacy

Do not store full URLs, private queries, or profile contents solely to detect anomalies. Prefer **resource class, rule ID, request reference, scope, volume, and timestamp**, with appropriate audit access controls.

## 44. When exposure or over-privilege is detected: response process

A system may detect learner A downloading profile B or a vendor using overly broad credentials.

### 44.1. Response steps

1. **Halt ongoing exposure:** revoke links/tokens, pause endpoints, or restrict roles as needed.
2. **Preserve evidence safely:** necessary case, policy, scope, and log records; avoid sprawling copies of raw data.
3. **Establish facts:** who accessed what data, affected individuals, timestamps, and recipients.
4. **Assess impact:** likelihood of viewing/copying, sensitive data, vulnerable individuals.
5. **Assess legal obligations:** data protection incidents, notifications, processor coordination under law/contracts.
6. **Remediate at source:** API/authorization, caches, signed links, jobs, AI indexes, or vendors.
7. **Address exported/shared data:** contact recipients, request restriction/deletion where appropriate and grounded.
8. **Multi-layer regression testing:** reproduce the flaw with synthetic data.
9. **Independent review:** examine SoD, root cause, testing gaps, and preventive measures.
10. **Follow up with affected people:** rights, responses, and support measures per law/context.

### 44.2. Wrongful DENYs are not necessarily leaks

A bad request being blocked may prove controls work. Conversely, an ALLOW matching policy when the policy holds the wrong purpose still warrants privacy review. Do not lump **misconfiguration, unauthorized access, missing authorization, and processing without lawful basis** under one label.

### 44.3. Rollback does not recall downloaded files

If profiles reached an inappropriate partner or individual, patching code only stops future calls. Address **copies, delivery channels, takedown requests, obligations, and subject support**.

## 45. End-to-end scenario: EduGate platform with four user groups

### 45.1. Hypothetical context

**EduGate** serves multiple schools within one application. Groups include learners, teachers, support, and partners. Data includes accounts, progress, submissions, grades, accessibility support notes, analytics events, logs, and AI labels.

Current state:

- API checks only tokens, not schools.
- Instructor role reads the entire scores table.
- Support role sees health note contents even when handling login-error tickets.
- Email vendor uses an API key reading full `user_profile`.
- DSAR download links do not re-verify the recipient.
- AI model retrieves documents from a shared multi-tenant vector index.
- One admin account can grant roles, self-approve, and edit audit logs.
- Account deletion misses caches and indexes.
- Learner withdraws analytics consent, yet a job still feeds raw events into dashboards.

### 45.2. Redesign matrix

| Persona/flow | Permitted action | Constraints | Data output |
| --- | --- | --- | --- |
| Learner | Read own progress | Authenticated subject | Own data only |
| Instructor | Read assigned class progress | Role + current class relation + tenant | Only fields needed for teaching/grading |
| Support | Read ticket-limited profile | Case + purpose + expiry | Metadata sufficient to resolve error |
| Accessibility specialist | View limited support info | Authorized purpose + sensitivity conditions | Support needs, not full diagnosis by default |
| Email processor | Send approved email | Service scope + recipient + minimal fields | Address and message content to send |
| DSAR operator | Export reviewed package | Verified case + recipient + approval | Correct subject/tenant and redaction |
| AI recommender | Retrieve permitted learning features | Purpose gate + subject + source consent if applicable | Minimal features |
| Security operator | Access incident records | Case/JIT + audit | Security data needed for investigation |
| Auditor | View access decisions | Authorized audit purpose | Metadata and evidence, not raw profiles |

### 45.3. Proposed architecture

~~~mermaid
flowchart TD
    UI[Web/mobile] --> G[API gateway]
    G --> IAM[Identity/session]
    G --> PEP[Authorization enforcement]
    PEP --> PDP[Policy engine]
    PDP --> REL[Role, membership, relationship]
    PDP --> CONTEXT[Purpose/choice/case state]
    PDP --> DATA[Data classification]
    PEP --> SVC[Business services]
    SVC --> DB[(Tenant-scoped storage)]
    SVC --> IDX[Authorized search/AI index]
    SVC --> VEND[Vendor adapter with scoped service identity]
    SVC --> AUD[Independent minimal audit]
    SVC --> RIGHTS[Rights/retention orchestration]
    RIGHTS --> DB
    RIGHTS --> IDX
    RIGHTS --> VEND
~~~

### 45.4. Risk-prioritized remediation roadmap

**Immediate priority:** close cross-tenant paths and unprotected shared download links; assess whether unauthorized data was viewed.

**Sensitive data protection phase:** scope support access by case, restrict health notes, test DTOs/filters, and add step-up auth where needed.

**Vendor/AI phase:** lock down API keys by action/fields; update index ACLs and purpose gates; test that prompts contain only permitted documents.

**Governance phase:** separate admin/approval/audit rights, implement JIT and access reviews.

**Lifecycle phase:** purge caches/indexes per retention/rights; check queues upon choice withdrawal.

### 45.5. Verification criteria

- School A accounts cannot see School B data via any tested path.
- Teachers see only approved columns and learners in their current classes.
- Support cannot read health notes merely to fix a login error.
- The email vendor cannot fetch scores/chats/notes.
- DSAR links cannot be used by unauthorized individuals.
- AI never receives out-of-ACL chunks even if the prompt asks for them.
- JIT permissions expire on time; executors cannot modify audit logs.
- Account deletion/purpose restriction coordinates with indexes/caches/vendors.
- Learners continue using core services when declining optional purposes under applicable conditions.

## 46. Side scenario: right role, wrong purpose

A support agent has access to learner emails to respond to service requests. A marketing campaign asks the agent to extract all emails from the support screen and import them into an ad tool.

**Problem:** The support role permits reading emails for support purposes, **not reusing** emails for marketing. Separate purposes, evaluate basis/conditions, restrict export/clipboard if appropriate, protect recipients, and monitor behavior.

**Design controls:** Do not let the support UI create arbitrary bulk exports; restrict APIs; alert on abnormal query volumes; build a **separate marketing pipeline with appropriate conditions** if truly needed.

## 47. Side scenario: expired representative authority

A representative G was previously authorized to receive learner L's data. Following a legal/relationship change, representative authority ends or is restricted, yet the system keeps the **guardian_of_L** role.

**Risk:** G can still download L's grades, health notes, or sensitive notifications.

**Solution:** Maintain an authoritative source, effective timestamps, re-verification conditions, revocation of links/tokens, and checks at download time. When disputes or reasonable doubts exist, do not infer relationships solely from matching names or addresses.

## 48. Privacy-aware access control design checklist

### A. Purpose and classification

- [ ] Every dataset/resource has an owner, purpose, data categories, and risk level.
- [ ] Controller/processor legal roles are defined per processing activity.
- [ ] New purposes do not automatically inherit permissions from old purposes.
- [ ] Required fields, rows, granularity, and access durations have been evaluated.
- [ ] Derived data, AI outputs, logs, and copies are also classified.
- [ ] Children's/sensitive data has appropriate conditions and safeguards.

### B. Permissions and architecture

- [ ] Reliable authentication distinguishing principal from data subject.
- [ ] RBAC combined with scopes/attributes/relationships where needed.
- [ ] Subject, tenant, class, and case verified on the backend.
- [ ] Self-declared purpose cannot elevate privileges.
- [ ] Default deny/fail closed for sensitive operations and missing attributes.
- [ ] Server-side row-level and field-level filtering implemented.
- [ ] Bulk export/share/delete are distinct actions, not bundled with read.
- [ ] PEP covers APIs, databases, jobs, warehouses, indexes, and downloads.
- [ ] Caches, signed URLs, GraphQL, and search create no bypass paths.
- [ ] Service accounts/vendors have scope, TTL, owners, and audits.
- [ ] Access revocation applies across tokens/caches/queues and sessions.
- [ ] JIT/SoD/break-glass are designed according to risk.

### C. Privacy operations

- [ ] DSAR verifies identity, authority, subject, tenant, and recipient.
- [ ] Appropriate redaction exists for multi-subject data.
- [ ] Consent/restriction states are honored per purpose.
- [ ] Retention, legal hold, and deletion integrate with access permissions.
- [ ] AI retrieval uses only permitted context/chunks.
- [ ] Vendor sharing is bound to conditions, fields, and recipients.
- [ ] Audits suffice for accountability without storing unnecessary raw PII.
- [ ] Transparent notices and statutory rights channels exist.

### D. Testing and operations

- [ ] Test cross-user/cross-tenant, BOLA/IDOR, and nested fields.
- [ ] Test expired roles, relationship changes, and account switching.
- [ ] Test direct APIs, GraphQL, object storage, search, and batch jobs.
- [ ] Test policy/PIP failures, version drift, caches, and race conditions.
- [ ] Test signed links, DSARs, exports, and recipient changes.
- [ ] Test AI indexes, model tool access, and prompt injection boundaries.
- [ ] Test service accounts/vendor endpoints.
- [ ] Test JIT expiry, break-glass audits, SoD, and self-approval.
- [ ] Test restore/retention/deletion and access after purpose changes.
- [ ] Runtime monitoring, owners, risk reviews, and evidence in place.
- [ ] Screen for PIA/DPIA and trigger re-evaluation when risk changes.

## 49. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Logged in means allowed to read." | Authentication does not replace object/purpose authorization. |
| "Right role means reading all tables." | Requires tenant, relationship, action, field, and purpose. |
| "Unpredictable UUIDs replace permission checks." | BOLA/IDOR still happens if IDs are known or leaked. |
| "Just hide the button in the frontend." | Backend, storage, jobs, and vendors must also enforce. |
| "Analytics consent means every employee can read." | Consent does not grant unlimited data access. |
| "API returning ALLOW means lawful basis exists." | Legal basis/conditions must be evaluated separately. |
| "RLS replaces all access control." | Still need field filtering, app logic, superuser/ETL controls, and purpose. |
| "Hashing IDs anonymizes data." | Can still be linked/matched to individuals. |
| "School teachers can view all learners in the school." | Requires class, term, task, and actual assignment. |
| "Parents always see all of their child's data." | Authority and data types depend on law/context and can change. |
| "MFA makes broad permissions safe." | MFA protects authentication, not scope correctness. |
| "5-minute JIT has no export risk." | Large amounts of data can be downloaded quickly. |
| "Accessibility support needs sharing full diagnosis with teachers." | Actionable accommodations may suffice without full medical records. |
| "Signed URL means verified recipient." | Links can be forwarded; need audience/scope/expiry and proper auth. |
| "Search indexes aren't databases so they need no ACL." | Snippets and chunks can leak private data. |
| "AI can evaluate permissions from prompts." | AuthZ relies on trusted sources, not model statements. |
| "Once deleted from DB, data is inaccessible." | Caches/indexes/exports/backups/vendors must be handled. |
| "Revoking a role invalidates all JWTs." | Tokens, caches, and jobs may remain valid. |
| "Having audits removes the need to block access." | Audits detect post-facto; prevention and remediation are required. |
| "More logs with raw data help investigations." | Audits should be minimal, access-controlled, and retention-bound. |
| "Two accounts mean two independent approvers." | Could be the same person, lacking real SoD. |
| "Every action needs two-tier approval." | Self-service and automation can be safe if scoped properly. |
| "Vendor signed a DPA so they can pull all data." | DPA does not replace testing fields/purposes/roles. |
| "Passing policy unit tests is enough." | Correctly testing a flawed policy still fails to protect privacy. |
| "Break-glass is non-expiring admin." | Must have scenarios, scope, JIT, audit, and post-review. |
| "No hackers means no privacy risk." | Insiders accessing beyond purpose can also cause harm. |

## 50. Self-check questions

**Question 1.** A logged-in learner changes `studentId` in the URL to view a classmate's progress. Is this an AuthN or AuthZ issue?

**Hint:** AuthN may succeed, but resource/subject AuthZ is missing; backend object-level checks are required.

**Question 2.** A teacher views grades for their class, but the API also returns `health_note`. Which control is missing?

**Hint:** Field-level authorization and server-side projection by purpose.

**Question 3.** Why shouldn't purpose be supplied as a free-form string by the client?

**Hint:** Callers could send "security" or "emergency" to elevate privileges; requires trusted workflows and sources.

**Question 4.** How does RBAC differ from ABAC and ReBAC?

**Hint:** RBAC uses roles; ABAC uses attributes/context; ReBAC uses relationships between principal and resource/subject. They can be combined.

**Question 5.** A support agent only has a ticket about a login error. Do they need to read the learner's health history?

**Hint:** Not by default. Check case/purpose/fields and minimization.

**Question 6.** A user's permissions were revoked, yet a signed URL still downloads the file. Why?

**Hint:** The link may act as a bearer capability separate from the session; needs expiry, recipient binding, download-time auth, and revocation.

**Question 7.** Why is DB RLS insufficient to protect an app that runs raw ETL jobs as a superuser?

**Hint:** The job can bypass policy; separate permission and data-flow controls are required.

**Question 8.** A learner withdraws analytics choice, yet a queue server still uses old events to train a new model. What must be checked?

**Hint:** Future processing conditions, purpose, version/state, and subject rights; policies at consumers/jobs and vendors.

**Question 9.** Why must AI retrieval access check permissions before prompt assembly?

**Hint:** If unauthorized documents are sent to the model before masking the output, data has already reached the system/model provider.

**Question 10.** An employee holds two accounts: requester and approver. Does this satisfy independent maker–checker?

**Hint:** If it is the same individual and the transaction requires two independent people, no.

**Question 11.** When a role is revoked while the JWT is unexpired, are all permissions fully revoked?

**Hint:** Not necessarily; check tokens, policy caches, sessions, jobs, and enforcement points.

**Question 12.** A metric shows many DENY requests. Has a data leak definitely occurred?

**Hint:** No. Check whether records were returned/retrieved and actual impact, not merely blocked attempt counts.

**Question 13.** A policy rule allows a vendor to read unnecessary data, yet all unit tests PASS. What is the conclusion?

**Hint:** Testing accurate policy execution does not prove the policy has a valid purpose/conditions; necessity/legal review is required.

**Question 14.** Under a legal hold, can retained data be automatically used for marketing?

**Hint:** No. Hold obligations may restrict purpose/access; marketing activities must be evaluated separately.

**Question 15.** Why does representative access require expiration and relationship-based scope?

**Hint:** Authority can change and does not apply to all data/actions at all times.

**Question 16.** When the privacy notice is accurate, yet an unmonitored service account has read access to the whole warehouse, is Privacy by Design achieved?

**Hint:** No; least privilege, scope, auditing, expiration, and purpose checks must be enforced.

## 51. Practical exercise: designing privacy-aware access control for LearnBridge

**Context:** **LearnBridge** is a hypothetical online learning platform for 15 schools. Each school has learners, teachers, coordinators, parents/legal representatives, support staff, and service providers. The system contains these sources:

- Account and contact profiles.
- Classes, progress, and submissions.
- Exam scores, certificates, and grading results.
- Potentially sensitive accessibility support notes.
- Tickets with free text and third-party data.
- Optional analytics data.
- Security, audit, and technical error logs.
- An AI chatbot with a vector index, model outputs, and feature store.
- Warehouse, backups, temporary exports, and an email vendor.

**Current design flaws:**

1. Every teacher with the **instructor** role can view all progress across all 15 schools.
2. Support has a **GET /students/{id}** endpoint returning full profiles.
3. The export API requires only a token and a learner ID.
4. Representatives are granted non-expiring permissions.
5. An email vendor uses an API key reading all tables.
6. The AI index merges documents from all tenants and checks permissions only post-retrieval.
7. Admins can edit roles, self-grant permissions, approve exports, and delete audit logs.
8. An analytics job continues using data after consent state changes.
9. JWTs remain valid for one day after an employee leaves.
10. Learner data deleted from the DB remains in caches, indexes, and exports.
11. There is no clear owner for permission reviews and PIA/DPIA.
12. The privacy notice merely states "data is protected" without accurately describing recipients/activities.

### Tasks

1. **Build a resource catalog:** group data by source, subject, tenant, sensitivity, purpose, and retention.
2. **Analyze principals:** learner, instructor, support, school_admin, representative, data_operator, auditor, and vendor.
3. **Write a permission model:** combine RBAC, ABAC, and ReBAC with scope and effective durations.
4. **Define purpose gates:** distinguish core learning, support, marketing, analytics, DSAR, security, and AI.
5. **Action matrix:** read_self, read_assigned, update, export, share, delete, train_model, and grant_access.
6. **Field permissions:** choose which attributes each role sees; explain why health data or raw chats are not shared by default.
7. **Multi-tenant design:** prevent cross-tenant access at API, DB, cache, search, warehouse, and batch layers.
8. **Representative access design:** verify relationship/authority, scope, effective window, and revocation.
9. **DSAR:** bind verified subject, tenant, redaction, approval, package, and recipient at download time.
10. **Vendor:** restrict service keys, destinations, fields, actions, token expiry, and rights support.
11. **AI RAG:** filter ACLs before retrieval/prompting, constrain indexes and model tool permissions.
12. **Consent:** control queued/offline jobs when a learner withdraws choice under evaluated conditions.
13. **SoD and JIT:** separate requester/approver/executor/auditor; design temporary admin rights.
14. **Break-glass:** specify conditions, expiry, alerts, and post-review.
15. **Policy architecture:** diagram PEP/PDP/PIP/PAP and explain how bypasses are blocked.
16. **Write pseudocode:** for a progress-read endpoint and a data-export endpoint.
17. **RLS and field protection:** design the supplementary database layer, noting superuser/ETL limits and column filtering.
18. **Revocation:** handle JWTs, caches, signed URLs, service accounts, and pending jobs.
19. **Retention:** coordinate deletion/restriction across indexes, exports, backups, and vendors.
20. **Threat model:** list at least ten scenarios causing harm to individuals.
21. **Testing:** design at least twenty tests covering BOLA, GraphQL, search, races, stale policy, account switching, and tenants.
22. **Monitoring:** metrics to detect overbroad permissions, anomalous exports, stale roles, and privacy impact.
23. **PIA/DPIA:** identify cases requiring in-depth assessment and accountable owners.
24. **Incident:** draft a response plan upon discovering a teacher viewed records of another school.
25. **Go/no-go:** identify flaws that must block release even if all login tests PASS.

### Passing criteria

The design must demonstrate **right user/workload → right purpose → right subject/tenant → right action → right data fields → right expiry and recipient**, verified at actual enforcement points. It must distinguish **technical permissions from lawful processing bases** and handle changes in attributes/relationships. A strong solution **withholds permissions or avoids transmitting data** whenever a task can be completed with less granular data.

## 52. Key takeaways

**Privacy-aware access control** is not simply adding a role to an account. It is an architecture and process ensuring every personal data use is governed by **trusted identity, task, action, data, relationship, purpose, context, and lifecycle bounds**. Rules must be enforced across backends, storage, queues, vendors, BI, AI, and downloads—not just on screens.

Core principles include **default deny, least privilege, need-to-know, subject/tenant binding, row- and field-level controls, RBAC/ABAC/ReBAC, purpose gates, JIT, SoD, minimal auditing, effective revocation, and multi-layer testing**. Connect them with **lawful basis, transparency, subject rights, retention, deletion, and PIA/DPIA**. The ultimate goal is that **data is accessible only to the extent truly necessary to fulfill a permitted purpose, and the organization can prove it even as users, roles, data, or technologies change**.
