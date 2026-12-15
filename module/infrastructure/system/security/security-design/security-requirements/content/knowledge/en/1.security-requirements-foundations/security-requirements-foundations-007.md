# Users, Assets, and Trust Boundaries

## 1. Three Questions Before Writing Security Requirements

Before deciding how a feature needs authentication, encryption, or logging, the development team must answer three questions:

1. **Who is interacting with the system?** What do they want to do, what permissions do they have, and under which identity do they act?
2. **What needs to be protected?** Which data, functions, technical secrets, or service-delivery capabilities hold value?
3. **Where do trust assumptions change?** When data or control crosses a boundary, what is the receiving component allowed to trust and what must it verify itself?

These three questions correspond to **users and principals**, **assets**, and **trust boundaries**. They form the foundation for turning information security objectives and threat scenarios into concrete, measurable, verifiable requirements.

For example, “protect the grade viewing feature” is still too broad. When clarified that students call an API from a browser to read gradebooks within a school, the team can specify: where identity must be verified, for which student read permission is checked, which school data belongs to, and how responses must handle denied requests.

In this lesson, we use a learning platform serving multiple schools as an example. Each school is a **tenant**, meaning a data and administration scope that must be separated per business rules. One person may participate in multiple schools, yet permissions in one school do not automatically apply in another. This is an assumption of the example and must be stated explicitly when applied to a real system.

## 2. Users Are Not Just People Opening the UI

### 2.1. Distinguishing Users, Actors, Principals, and Roles

In business discussions, “user” usually refers to a human being. In security analysis, one must look broader because many actions are executed by software.

| Concept | Meaning | Example |
| --- | --- | --- |
| User | Human using or administering a function | Student downloading a submission, instructor entering grades. |
| Actor | Person, system, or component interacting in a flow | Notification service receiving a new-grade event. |
| Security principal | Entity identified for assigning and checking permissions | Student account, service account of a report export worker. |
| Role | Group of permissions or responsibilities defined within a scope | Instructor of class A, administrator of school B. |
| Data subject | Person whom the data is about | Student whose personal info appears in a profile. |

One person may use multiple accounts; one account may hold multiple roles across schools or classes. Therefore, do not equate “logged in” with “permitted to perform every user action.”

Conversely, a background job that never opens a browser still has data access permissions. If it runs under an account with broad permissions, it is a principal that must be described in the security model. Ignoring service accounts can leave a permission matrix accurate for the UI yet wrong for backend processing flows.

### 2.2. Listing Principals by Action and Permission Scope

A useful user table must indicate actions and scope, rather than listing only role names.

| Principal | Business need | Expected permission scope | Points to clarify |
| --- | --- | --- | --- |
| Student | View grades, submit and download own assignments | Personal data and shared resources in enrolled classes | May they view classmates’ submissions? What remains accessible after leaving a class? |
| Instructor | View submissions, grade and edit grades | Assigned classes in each school | From when does changing classes or revoking assignment affect permissions? |
| School administrator | Manage users, classes, and assignments | Assigned school | May they read all submission contents, or only manage configuration? |
| Platform support staff | Diagnose bugs and assist accounts | Approved support functions | Do they need access to learning data? If so, under what conditions and audit trail? |
| Report export worker | Generate files from accepted requests | Specific job’s dataset and tenant | Are permissions checked on request intake, execution, or both? |
| Backup service | Read and store copies for recovery | Defined data sources and backup destinations | Who may restore, decrypt, or delete copies? |
| Unauthenticated party | Access public content, submit login requests | Publicly published portions only | Which paths must deny before returning private data? |

“Administrator” does not inherently mean all-powerful. Distinguish platform administration, single-school administration, data read permission, and data modification permission. If business needs emergency privileges, those privileges must also have separate grant conditions, duration, and traceability.

### 2.3. Analyzing Both Legitimate Behavior and Abuse Potential

A student is a legitimate user yet can alter a submission ID to attempt downloading someone else’s data. An instructor account can be compromised. An integrated service can send bad data due to misconfiguration, not necessarily an attack.

Thus, a user table is not a list of “trusted people.” It describes who is permitted to do what and which conditions must be verified, even when actions come from a legitimate account. Errors, abuse, and compromise of principals with access permissions must all be considered.

## 3. Assets Are Anything of Value Needing Protection

### 3.1. Identifying Business Assets and Supporting Assets

An **asset** is data, a capability, or a resource whose exposure, unauthorized modification, loss, or disruption would cause significant consequences in the context under consideration.

In a learning platform, gradebooks are an obvious asset. However, token signing keys, database connection credentials, backups, and the grading service can also be critical assets. They support protecting or operating business assets.

| Asset category | Examples | Consequences to consider |
| --- | --- | --- |
| Business data | Grades, submissions, class rosters | Student info exposed, results tampered with, submitted work lost. |
| Identity and contact data | Account profiles, emails, school info | Personal data exposed, notifications sent to wrong recipients. |
| Credentials and secrets | Passwords, tokens, signing keys, decryption keys | Impersonating principals, accessing data, or weakening other controls. |
| Privileged functions | Editing grades, granting permissions, bulk data export | Acting beyond authority, altering access rights, disclosing bulk data. |
| Evidence and trails | Audits of grade edits and permission grants | Unable to identify actions, actors, or relevant timestamps. |
| Service delivery capability | Login, assignment submission, data restoration | Students unable to submit on time, system unable to recover after an incident. |

Log files and backups are not automatically less sensitive than primary data. An export containing an entire school’s grades can pose greater risk than an API returning individual profiles, because data volume and retention differ.

### 3.2. Describing Assets by Properties to Protect

Three foundational properties are:

- **Confidentiality:** only authorized principals learn the information.
- **Integrity:** data and behavior change only according to valid permissions and rules.
- **Availability:** data and services are usable according to defined needs.

Priority levels are not uniform across every asset. For a public course overview page, content confidentiality may not be a primary goal, yet integrity still matters because someone altering content could direct learners to phishing addresses. For a gradebook, confidentiality, integrity, and timely availability can all be critical.

Authenticity, accountability, and privacy requirements can be added where appropriate. What to avoid is slapping on a “sensitive” label and stopping there: labels must help determine concrete protective behaviors.

### 3.3. Tracking Assets Across Their Lifecycle

An asset inventory should include at least the following fields:

| Field | Question to answer |
| --- | --- |
| Name and scope | Which data or function is being discussed, and which school or class does it belong to? |
| Business owner | Who decides intended use and required protection level? |
| Source and consumers | Who creates it, who may read it, who may modify it? |
| Processing locations and copies | Which APIs, databases, caches, exports, logs, or backups does the data appear in? |
| Lifecycle | When is it created, transmitted, stored, shared, expired, and deleted? |
| Impact | What happens if it is exposed, corrupted, lost, or unavailable? |
| Dependencies | Which keys, services, permissions, or configs are required for use and recovery? |

The business owner is not necessarily the database administrator or the data subject. For instance, academic leadership may decide gradebook usage rules; operations maintains infrastructure; the student is the data subject in the gradebook. These three roles must be distinguished.

## 4. What Is a Trust Boundary?

### 4.1. Boundaries Marking Changes in Trust Assumptions

**A trust boundary is where data or control crosses between contexts with different trust assumptions, privileges, or protective mechanisms.** Upon crossing a boundary, data does not automatically inherit the trust level of the receiving component.

A familiar example is a browser sending requests to an API. The server must treat user IDs, school IDs, data fields, and HTTP headers supplied by the caller as values needing verification. Just because the UI only offers valid selections does not guarantee actual HTTP requests are valid.

Boundaries can also lie between an API and a background worker, between two tenants sharing a database, between application accounts and operational accounts, or between the platform and external providers.

A trust boundary does not necessarily align with firewalls, hosts, or physical networks. Conversely, not every function call arrow needs to be treated as its own boundary. The level of detail should be sufficient to expose privilege and assumption shifts affecting the assets under analysis.

### 4.2. Trust Always Has a Scope

Ask “what is this component trusted for?” rather than merely writing “this component is trusted.”

- An identity service may be trusted to issue identity proof under an agreed configuration; that does not mean arbitrary attributes sent from a browser are accurate.
- A database may enforce technical access rights, yet text values stored inside it may still originate from user input.
- A queue may restrict who can send messages, yet a well-formed message can still contain object IDs outside authorized scope.
- An encrypted connection protects properties of the transport channel; it does not decide whether the caller is allowed to read a specific profile.

**Trust regarding identity, data validity, and business permissions are separate questions.** Collapsing them into one “authenticated” label causes many verification obligations to be missed.

### 4.3. Changes That Commonly Create Boundaries

| Context shift | Boundary to examine | Suggested checks |
| --- | --- | --- |
| User-controlled data enters the server | Browser or client app → API | Authentication, object-level permissions, data validation, and resource limits. |
| Execution shifts from user to service | API → background worker | Job identity, data scope, and execution permissions. |
| Data crosses between tenants | Tenant A → tenant B’s resources | Data and permission isolation by tenant. |
| Input arrives from another organization | External service → integration endpoint | Protocol-level source verification, payload validation, and state-change authorization. |
| Function shifts to administrative privileges | Standard UI → admin functions | Scoped admin permissions and action audit trails. |
| Data leaves primary business flow | API → logs, export files, or backups | Data minimization, access permissions, retention, and recovery. |

This table is a way to locate boundaries, not a complete control set. Every system must define requirements based on actual assets, flows, and risks.

## 5. Mapping a Business Flow

### 5.1. Picking a Concrete Scope

Consider three actions on the learning platform:

- Students submit and download their own assignments.
- Instructors read submissions, enter, and edit grades in assigned classes.
- An authorized user requests a gradebook export; a background worker generates the file for the requester to download.

Within this scope, track identities, schools, classes, submissions, grades, and export files. Payment or forum features must not be assumed covered just because they reside in the same platform.

A simple data flow diagram:

```mermaid
flowchart LR
    subgraph CLIENT[Caller-controlled device]
        U[Student or instructor browser]
    end
    subgraph APP[Application processing domain]
        API[Business API]
        DB[(Profiles, classes, grades, and permission links)]
        JOB[Report generation worker]
        Q[(Job queue)]
    end
    subgraph FILES[File storage domain]
        STORE[(Submissions and report files)]
    end
    subgraph OPS[Operations domain]
        AUDIT[(Audit store)]
        BACKUP[(Backups)]
    end
    U -->|F1: request with auth context| API
    API -->|F2: read or write within permission scope| DB
    API -->|F3: scoped export request| Q
    Q -->|F4: pick up job| JOB
    JOB -->|F5: read data for report| DB
    JOB -->|F6: write result file| STORE
    API -->|F7: control download or issue download link| STORE
    API -->|F8: audit events| AUDIT
    DB -->|F9: backup data| BACKUP
```

The groups in the diagram highlight different management domains. They do not automatically identify all boundaries: inside the application domain, permission boundaries can still exist between the API, background workers, and each tenant’s data. The diagram also does not depict every response, protocol, or error flow; during detailed design, necessary details must be added.

### 5.2. Documenting Data Crossing Each Boundary

| Flow | Data or context crossing | What the receiver must verify |
| --- | --- | --- |
| F1: Browser → API | Auth credentials, school ID, class ID, submission ID, user inputs | Who the principal is; whether credentials remain valid; whether the principal has permission for this action and object. |
| F2: API → database | Queries, update payloads, tenant scope | Whether queries and updates restrict to the exact permitted dataset; whether data satisfies business rules. |
| F3–F5: API → queue → background worker → data | Job ID, requester, tenant, data filters | Whether the job came from a valid source; whether it was tampered with or replayed improperly; which permissions apply at execution. |
| F6–F7: File generation and download | Export file, file identifier, download permission or capability | Who and which tenant the file belongs to; who may download; how download permission expires or is revoked. |
| F8: API → audit store | Actor, action, object, timestamp, outcome | Whether data suffices for tracing while omitting unnecessary secrets; who may read or modify records. |
| F9: Database → backup | Data copies along with recovery dependencies | Who can read copies; how long copies are retained; whether restoration works if primary environment is lost. |

Do not reuse one generic “secure internal connection” line for all these flows. Each flow carries different assets and grants different capabilities to the receiver, requiring distinct verification obligations.

## 6. From Map to Verifiable Security Requirements

Each boundary can be analyzed along the chain:

```text
Principal → action → asset → boundary
          → assumption that can fail → consequence
          → required obligation → verification evidence
```

For example, a student sends a submission ID through the API. The false assumption is “the ID appeared on the user’s screen so it must belong to that user.” The consequence is downloading a classmate’s work. The requirement must bind download permission to the exact caller and submission, rather than merely requiring a valid login session.

The illustrative requirements below apply only to the stated example scope.

| ID | Risk source | Illustrative requirement | Verification evidence |
| --- | --- | --- | --- |
| SR-ID-01 | Identity spoofing via input parameter | The API must derive the acting principal from the server-verified authentication context; caller-asserted parameters must not serve as identity proof. | Log in as A while sending a parameter claiming to be B; permissions and trails still resolve to A or the request is denied per spec. |
| SR-TENANT-01 | Cross-school access via object ID | For every grade read or edit request, the system must verify the principal’s permission within the target resource’s tenant; when unauthorized, deny and disclose no grade contents. | Create two schools with separate data; swap school and object IDs across each access path in scope. |
| SR-SUBMIT-01 | Student downloads another person’s submission | The student-facing submission download API must supply contents or a usable download link only when the principal has download permission for that exact submission. | Test downloading own submission and another student’s submission, including download link issuance flows. |
| SR-GRADE-01 | Instructor edits grades outside assigned classes | Every grade edit request must verify the instructor’s active assignment and edit permission for the class containing that grade. | Use an instructor authorized in class A but not class B; submit edit requests in both classes. |
| SR-EXPORT-01 | Background worker reads beyond assigned scope | Before reading data to generate a report, the background worker must check the requester’s current export permission and restrict data to the job’s authorized tenant and filters. | Revoke permission before execution; test a job referencing another tenant; confirm no report with out-of-scope data is created. |
| SR-AUDIT-01 | Unable to trace grade modification actions | Every successful grade edit must create an audit record bound to acting principal, tenant, object, action, timestamp, and transaction correlation ID. | Edit a grade then reconcile the audit event with the corresponding transaction. |
| SR-LOG-01 | Secrets flow from HTTP requests into logs | Flows in scope must strip raw passwords and access tokens before writing application logs. | Send tagged dummy data through success and error branches; inspect relevant log outputs. |
| SR-RECOVERY-01 | Data loss and unusable copies | The system must restore grade data from copies within business-approved RPO and RTO for defined incident scenarios. | Recovery drill, data reconciliation, and measuring milestones per specification. |

Here, **RPO** is the target limiting data loss measured in time; **RTO** is the target service recovery time against agreed measurement points. Recovery requirements need concrete numbers before sign-off, yet numbers should not be picked arbitrarily without business and operational justification.

Requirement `SR-EXPORT-01` chooses to re-check current permissions when the job executes. That is a choice of the example. Another system might need a separately scoped and time-bound delegation mechanism for approved jobs. In that case, the requirement must specify delegation validity and revocation explicitly instead of letting the background worker guess.

Statements in the table may still need splitting or detailed criteria added when brought into design. Their primary value is pointing out risk sources, observable obligations, and how to find evidence, instead of an isolated list of technologies.

## 7. Scenarios Requiring Careful Trust Boundary Reading

### 7.1. Same Application, Same Database Still Have Tenant Boundaries

Two schools can share servers and database tables. The boundary to protect here is **permissions over each school’s data**, not necessarily a separate network connection.

For example, an API accepts `schoolId` from the caller to choose the working school. That value is a proposed selection, not proof that the caller belongs to the school. The system must verify membership or corresponding permissions while ensuring the target resource truly falls within the allowed scope.

Flows not shown in the UI must also be examined: file exports, search, caches, and background jobs. If the main API checks tenant yet reports query all data, the boundary is still broken. A cache using keys that omit authorization context can return wrong data even when database queries are properly scoped.

Hence, requirements must cover all identified access paths. Writing “the system supports multi-tenancy” alone creates no commitment on data isolation.

### 7.2. Passing Through a Database Does Not Make Input Trusted

Suppose a student enters a submission filename or note. The API stores those values, and the instructor views them later on the grading page. Data already sitting in the database still originates from a user-controlled source.

Therefore, distinguish:

- **Store write permission:** who may save or modify that value.
- **Business validity:** whether the value satisfies format, length, and feature rules.
- **Output handling:** when placing the value into HTML, filenames, or another context, the system must handle it appropriately for that context.

Input validation does not automatically replace output handling. A note-display requirement can specify that student-entered content must be displayed as data per the allowed feature, not executed automatically as code in the viewer’s browser. Evidence must be observed where data is consumed, not only at the initial write API.

### 7.3. Background Workers Must Not Inherit All Server Permissions

A user has permission to request a report at 9:00 AM, yet loses permission before the job runs at 10:00 AM. If requirements do not clarify when permissions are evaluated, developers and testers may hold two contradictory interpretations.

Under `SR-EXPORT-01`’s choice, permissions are re-checked at execution. Consequently, the job needs context sufficient to identify requester, tenant, report type, and data scope. The worker must not interpret “message pulled from internal queue” as “permitted to read all data.”

The worker’s technical identity and the requester’s identity answer two different questions. The worker needs resource connection permissions to do work; the requester needs business permission over the exported data. If delegation exists, that delegation relationship must be stated explicitly in requirements and audit trails.

### 7.4. A Download Link Can Be an Access Capability

An export file can be downloaded via a permission-checking API or via a link bearing temporary access rights. If merely holding the link suffices to download the file while valid, the link itself becomes information needing protection.

Then ask: who receives the link, which exact file does it point to, how long is it valid, what are the consequences of unintended sharing, and what happens when the requester’s permissions change? Revocation and expiration behavior must be specified according to the capabilities of the chosen design.

“Checked permissions when creating the report” is insufficient to conclude subsequent file downloads are also controlled. The asset has moved to a different form and access path, so requirements must follow through to that output.

## 8. Architectural Constraints Must Connect to Requirements

Identifying trust boundaries helps select where controls must be enforced, yet diagrams do not create controls on their own. For each key boundary, connect four pieces of information:

| Information | Example for grade modification |
| --- | --- |
| Assumption to protect | Editor identity and class permission are not decided by self-asserted parameters. |
| Requirement | Only instructors with an active assignment and valid permission in the class may modify grades. |
| Design responsibility | Server-side component handling grade edits must check resource-level permissions and supply context for auditing. |
| Evidence | Results showing allowed in assigned class, denied outside class, behavior post-revocation, and matching audit records. |

One control can support multiple requirements, and one requirement can need multiple coordinated components. For instance, tenant isolation can involve context resolution, data queries, file storage, caches, and background jobs. Do not assign full responsibility to one component merely because it sits at the start of a flow.

When an authentication source or permission check point is unavailable, behavior of sensitive functions must also be clarified. If grade read permission cannot be determined, requirements may specify denying and returning no data. This rule must connect to actual error handling rather than existing only on a design diagram.

## 9. A Repeatable Way of Working

You can use the following short workflow for each feature before writing detailed requirement lists.

1. **Set feature scope and assumptions.** Pick concrete actions, participants, and business conditions. Note undecided items explicitly.
2. **List principals and expected permissions.** Include users, services, background workers, operators, and external parties. Separate requesters from components acting on their behalf.
3. **List assets and impacts.** Track primary data, export files, logs, keys, and copies. Identify who decides protection needs.
4. **Draw flows and mark boundaries.** Note what data crosses, which source controls it, and which assumptions shift on the receiving side.
5. **Try breaking each assumption.** What happens if callers swap IDs, send malformed data, lose permissions, replay jobs, or access copies outside the main flow?
6. **Choose risk treatments and write requirements.** State mandatory behavior, scope, denial conditions, and justified limits. Do not treat every scenario as the exact same mandatory technical requirement.
7. **Attach design, owners, and evidence.** Where is each requirement enforced, how is it verified, and what changes trigger an update?

This is collaborative work. Business owners clarify valid permissions and impacts; development and architecture describe flows and dependencies; testing defines observations; operations clarifies privileged accounts, logs, backups, and recovery.

Maps must be revisited when adding roles, enabling data sharing, integrating providers, moving work to background jobs, or changing storage locations. For example, switching from API-mediated downloads to direct download links introduces new assumptions regarding validity and link sharing.

There is no need to redraw the entire system for every minor change. Identify which principals, assets, boundaries, requirements, and evidence in the relevant scope are affected.

## 10. Common Misunderstandings

| Misunderstanding | Why risks are easily missed | How to clarify |
| --- | --- | --- |
| “Logged-in users are trusted.” | Valid identity does not imply permission to act on every resource. | Check action, object, tenant, and corresponding permission conditions. |
| “Internal APIs have no trust boundaries.” | Permissions across services, users, and data can differ even on a shared network. | Describe calling principal, technical rights, business permissions, and data provenance. |
| “TLS protects access.” | Transport protection does not decide resource-level permissions. | Specify identity, permissions, data, and transport protection separately. |
| “Data is in the database, so it can be used directly.” | Data may originate from parties untrusted to supply code or commands. | Track provenance and handle appropriately for context at point of use. |
| “Admins can do everything.” | Admin rights may exceed need and blur accountability. | State admin scope, data read permissions, and separate grant conditions. |
| “Only database tables need inventory.” | Misses privileged functions, keys, service availability, and copies. | Inventory assets by impact and lifecycle, not merely storage schema. |
| “Drawing boundaries is enough.” | Diagrams describe assumptions, not guaranteed runtime behavior. | Connect boundaries to requirements, enforcement points, and verification evidence. |

One sign of an incomplete model is being unable to answer: “Who or which component is responsible for stopping a legitimate user from accessing the wrong resource via this path?” If the answer is only “the system will handle it,” further clarify scope and ownership.

## 11. Key Takeaways

Users and principals tell **who is acting and which permissions are in use**. Assets tell **what has value and the consequences when compromised**. Trust boundaries tell **where assumptions must be re-evaluated as data or control moves into a different context**.

These three elements must be read together on every flow. An authenticated account can still access the wrong object; stored data can still carry untrusted input; an internal job still needs clear permission scope.

Useful output is not merely a diagram, but a chain linking **principals → assets → boundaries → risks → requirements → architecture → verification evidence**. That chain ensures authentication, authorization, data protection, logging, and recovery requirements have concrete rationale and stay maintained as the system changes.
