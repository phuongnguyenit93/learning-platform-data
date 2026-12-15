# Confidentiality

## 1. What does Confidentiality protect?

**Confidentiality** is the property ensuring that information is not disclosed to unauthorized principals. A "principal" can be a user, an administrative account, a service, a background job, or an external system.

Confidentiality does not mean all data must be hidden from everyone. The goal is that **the right information is disclosed to the right principal, within the permitted scope and conditions**.

For example:

- Staff members may read customer records assigned to them, but may not read records belonging to another business.
- Administrators may manage members, but are not automatically permitted to view all private notes in records.
- An export worker needs to read certain business fields, but does not need to receive the requester's password or token.
- An operator needs to know that an operation failed, but does not necessarily need to see all processed data.

A system that already has login can still violate confidentiality. A valid account can receive the wrong data, an API can return excess fields, or logs can contain secrets that log readers are not authorized to know.

### 1.1. Distinguishing from related objectives

| Concept | Core question | Example |
| --- | --- | --- |
| Confidentiality | Who is allowed to know this information? | A user in tenant A cannot read tenant B's records |
| Integrity | Has information been modified without authorization? | A user with view-only permission cannot edit a contract |
| Availability | Can an authorized principal use it when needed? | Authorized staff can still look up records when one component fails |
| Authentication | Who is the interacting principal according to the chosen mechanism? | Verifying the login session |
| Authorization | What is that principal allowed to do with which resource? | Checking read permission on the target record |
| Privacy — privacy and personal data handling | For what purposes is personal data collected, used, and shared? | Not collecting fields unnecessary for business operations |

Confidentiality is an important part of protecting personal data, but it does not cover all issues regarding the purpose of data collection or use. An organization can keep data confidential while still using it in ways inconsistent with the specified purpose.

Authentication, authorization, and encryption are mechanisms that can support confidentiality. They are not synonymous with that objective and do not automatically substitute for one another.

### 1.2. Disclosure vectors that must be considered

Disclosure can occur through:

- Content returned from APIs, web pages, export files, or notifications.
- Data fields that are not displayed in the UI but are still present in the response.
- Logs, error traces, and support tools.
- Caches, temporary files, backups, or test environments.
- Download links, object names, headers, or metadata.
- Search results, statistics, or the way responses behave for forbidden resources.
- An account or service with overly broad permissions.

An attacker does not need to modify data for a security incident to occur. Merely reading a document outside authorized permissions can already violate confidentiality.

## 2. Identifying assets, principals, and disclosure policies

Consider a customer record management service serving multiple businesses. Each business is a **tenant**, with its own data and permission scope.

The data includes contact information, care notes, attached contracts, exports, logs, and backups. Some staff members may only view assigned records. Permission to view contracts or export data is granted separately.

### 2.1. Do not start with "encrypt everything"

Before choosing a mechanism, answer:

1. What data needs to be kept confidential?
2. Who owns or is responsible for the data?
3. Who may read all of it, and who may only read part of it?
4. For which business operations and purposes may it be used?
5. What conditions make a permission valid or invalid?
6. Which copies fall within the protection scope?
7. Are there assumptions about operators, devices, and recipients?

If it is not yet known who is allowed to read, encryption only protects certain data access paths; the application can still decrypt the data and return it to the wrong user.

### 2.2. Identifying sensitivity levels

An internal classification such as the following may be used:

| Illustrative group | Example | Implication for specification |
| --- | --- | --- |
| Public | Service introduction content approved for publication | No read restriction needed for confidentiality reasons within the published scope |
| Internal | Non-public operational guidelines | Identify personnel or services authorized to access |
| Restricted | Customer records, private notes, contracts | Control by tenant, resource, field, and assignment |
| Authentication secrets | Passwords, verification codes, tokens, keys used for protection mechanisms | Strictly restrict where they are received, stored, and whether they can appear in logs |

This is an illustrative grouping, not a mandatory classification system for every organization. Each group must have appropriate definitions and handling rules.

Derived data must also be considered. A report with customer names removed may still contain record IDs, addresses, or enough information to re-link individuals. Do not automatically treat reformatted data as public data.

### 2.3. Representing policy with a read permission matrix

| Principal | Basic information | Private notes | Contracts | Multi-record exports |
| --- | --- | --- | --- | --- |
| Assigned staff | Within assigned scope | When granted corresponding specific permission | When granted permission to view contracts | Only when granted export permission and within valid scope |
| Staff in the same tenant but unassigned | According to defined sharing policy | Not readable by default | Not readable by default | Not exportable by default |
| Tenant administrator | According to granted data permissions | Not inferred from member management permission | Not inferred from admin permission | Requires separate export permission |
| Users of another tenant | No | No | No | No |
| Support personnel | No content read permission by default | No by default | No by default | No by default |

"Not by default" means there must be an explicit granting rule, rather than letting the system guess. An undecided policy is an open question; it must not be silently turned into an allow permission.

A matrix is only one way to present policy. Permissions can also depend on record state, assignment, time, purpose, or a special approval. Those conditions must appear in the specification.

## 3. Following data across its entire lifecycle

A record may be well protected in the database yet exposed in an export or log. Therefore, the confidentiality objective must apply to **the original data and in-scope copies**.

~~~mermaid
flowchart LR
    D["Original records and contracts"] --> P["Processing service"]
    P --> U["User response"]
    P --> E["Exports and temporary files"]
    P --> C["Cache and search index"]
    P --> L["Logs and diagnostic data"]
    D --> B["Backup process"]
    B --> S["Backup storage"]
    S --> R["Restore process"]
    R --> D
~~~

The diagram illustrates places where data can appear; it does not assert that every system has all these flows. For a specific system, the actual paths, transferred data, and who may access each point must be confirmed.

### 3.1. In transit, at rest, and in processing

| State | Example | What needs protection |
| --- | --- | --- |
| In transit | Client calling API; service reading file store; transferring backups | Content cannot be read by outside parties; the receiving endpoint is appropriately verified |
| At rest | Databases, file stores, disk caches, logs, backups | Users and services can only read data within their permissions |
| In processing | Decrypted data in processes, memory, debugging tools | Limit who has observation access and avoid unnecessary copying |

Protecting the connection does not prevent the receiving service itself from disclosing data improperly afterward. Encryption at rest does not prevent an application with decryption privileges from returning data to an unauthorized user.

Memory, dump files, and debugging tools can also contain plaintext data. The level of protection must be determined according to the threat model and operational capabilities, not merely by whether disks are encrypted.

### 3.2. Copies with different access permissions from the original data

Examine:

- Do exports preserve the same tenant and viewer scope?
- Do caches distinguish tenants and permission states?
- Does the search index store restricted contract contents or private notes?
- Can temporary files left after a worker failure be read by anyone else?
- Do test systems use copies of real data?
- Can log readers see data they are not allowed to view in the application?
- Can restore personnel download entire backups outside the prescribed process?

A secondary read path can defeat controls on the primary API. For example, the detail API blocks properly, but the search endpoint still returns snippets of private notes.

### 3.3. Metadata and inference

Not only document content can be sensitive. File names, record IDs, the existence of a customer, contract counts, or lists of assignees can be restricted information.

If the existence of a resource must be concealed, the requirement must clearly state the scope: response content, status codes, error messages, and related observable channels. Choosing the same error code alone does not prove all ways of distinguishing existence have been eliminated.

Aggregated reports can also leak information through very small groups or overlapping queries. If the product provides data analytics, the viewer model and appropriate disclosure controls must be defined instead of assuming "aggregated means safe."

## 4. Linking confidentiality objectives to risk scenarios

A statement like "do not leak data" is too broad to assign responsibility. You can start with the following table:

| Risk ID | Scenario | Consequence to prevent or reduce |
| --- | --- | --- |
| R-C01 | User alters record ID or tenant when calling API | Reading records outside granted scope |
| R-C02 | List, search, or export APIs return excess fields | Receiving notes or contracts despite having only basic info read permission |
| R-C03 | Logs record tokens, contract content, or sensitive data | Log readers accessing secrets beyond their need |
| R-C04 | Data sent over an unprotected connection or to the wrong recipient | Unauthorized party reading data in transit |
| R-C05 | Storage accounts, backups, or key usage permissions are too broad | Reading large amounts of data via operational paths |
| R-C06 | Old links, caches, or permissions continue to be used | Reading data after permissions were revoked or results expired |

This list is illustrative context, not proof that the system currently has those weaknesses. In a project, likelihood, impact, assumptions, and risk owners must be assessed.

For each risk, also ask:

- Who is the unauthorized principal?
- What data could reach them?
- Which disclosure path produces the consequence?
- Which parts do existing mechanisms protect?
- What residual risk remains after the planned controls?

For example, additional authentication can reduce certain account takeover paths, but it does not solve an API bug that returns another tenant's data to a logged-in account.

## 5. Translating objectives into specific requirements

A confidentiality requirement should describe:

> **Data to protect + authorized principal + operation/channel + conditions + failure behavior + verification method.**

Not every sentence must contain all details, but the requirements specification must make them traceable.

### 5.1. C-REQ-01: read permission on resources

> For every in-scope API request to read a record, the service must verify the principal's identity and check permission for the target record according to tenant and assignment policy. If permission is absent or cannot be determined, the service must deny the request and return no record content.

Acceptance criteria:

1. Authorized users receive the correct record data within their granted scope.
2. Users in tenant A do not receive tenant B's record content, even when knowing the record ID.
3. Users in the same tenant but outside assignment scope cannot bypass policy.
4. Client-supplied tenant IDs do not themselves serve as proof of permission.
5. Missing valid identity or failed permission checks do not result in default allow.
6. Denied responses contain no record content in data payloads or error messages.

The word "every" must be paired with the list of in-scope endpoints and versions. A single test case on one endpoint does not prove this entire obligation has been met.

### 5.2. C-REQ-02: field-level permissions and output formats

> Each role and access condition must have an allowed set of fields. Detail, list, search, notification, and export APIs may only output fields in that set for the corresponding principal.

If a staff member does not have permission to read private notes, that field must not be sent downstream and merely hidden in the UI. Raw responses, exports, and secondary fields that may contain copies of the content must all be checked.

Data presentation methods must be specified individually:

- **Field removal:** omit the field from the output.
- **Partial masking:** return only the permitted portion according to defined rules.
- **Reference replacement:** return an identifier with separate access control.
- **Aggregation:** return grouped results after evaluating inference risks.

Masking in the UI provides no protection if the full value remains in the response or in hidden attributes.

### 5.3. C-REQ-03: exports and permission at download time

> Exports may only contain data within the scope the requester is permitted to export according to defined policy. Before transmitting file content, the system must verify identity, permission for the export, and access expiration.

The evaluation checkpoints must be fixed: when accepting the job, when the worker starts processing, at download time, or a combination of checkpoints. When permissions change between steps, the system must follow the documented rule.

A bearer-valid link can allow a recipient to forward download access. If policy requires verifying the exact identity on every download, a design meeting that condition must be chosen, or requirement changes must be handled through an authorized owner.

## 6. Specifying protection channels beyond business APIs

### 6.1. C-REQ-04: protecting data in transit

> Every connection in the sensitive flow catalog must use an approved in-transit content protection mechanism and verify the receiving endpoint according to the accepted design. When a policy-compliant connection cannot be established, the sending component must not automatically fall back to a less protected channel to continue transmitting sensitive data.

The catalog must include client–service, service–data store, worker–file store, logging, and backup connections if they carry data requiring protection.

The verification plan must determine:

- Which flows are in scope and which configurations apply.
- How to test invalid endpoints or disabled verification configurations.
- Behavior when protected connection establishment fails.
- Whether any redirect paths, side channels, or environments use different settings.

Transport protection does not protect data against a compromised endpoint or one already granted overly broad permissions. Those cases require different requirements.

### 6.2. C-REQ-05: read access to stored data and key usage permissions

> Databases, contract stores, caches holding sensitive data, logs, and backups must have a catalog of authorized principals along with their permitted operation scopes. Granting permission to use decryption keys must be restricted to principals specified in the design; decryption permission must not be inferred solely from permission to download encrypted data.

When encryption is the chosen control, the specification must clarify:

- Which data and copies are encrypted.
- Which principals have permission to encrypt, decrypt, or manage keys.
- Whether keys are stored alongside data in a way that a single read permission retrieves both.
- How key rotation processes affect existing data and old copies.
- During restore, through which path required keys are retrieved and who is authorized to use them.

Separating data download permission and decryption permission is only valuable if management mechanisms genuinely maintain that separation. If an account can grant itself both permissions, that privilege escalation path must be evaluated in the threat model.

Do not implement a cryptographic mechanism merely to satisfy a requirement name. The design must select appropriate mechanisms, key management, and configuration verification; a single algorithm does not address the entire data lifecycle.

### 6.3. C-REQ-06: no disclosure through logs and diagnostics

> Logs, events, and diagnostic records for in-scope flows may only contain permitted fields. Passwords, one-time verification codes, access tokens, refresh tokens, contract content, or private notes prohibited by the logging policy must not be logged. This rule applies across success, denial, exception handling, and retry paths.

To still support investigation, appropriate identifiers, operation types, outcomes, reason codes, and correlation IDs may be logged. Identifiers must also be evaluated for sensitivity; do not assume all IDs are public.

Where filtering is enforced must be specified: application, middleware, libraries, proxies, and error collectors. Filtering only at the final central aggregator can allow sensitive data to appear in intermediate buffers or storage.

Appropriate evidence uses recognizable dummy marker data passed through multiple branches, then verified against in-scope log destinations. Do not use real secrets to prove secret-filtering capability.

### 6.4. C-REQ-07: expiration, permission revocation, and stale data

> The system must block reading or downloading data according to specified expiration times and permission changes. Caches, sessions, exports, and related authorization decision points must not extend permissions beyond the accepted limit.

Suppose the business chooses an illustrative limit: read permission revocation must take effect within a maximum of 60 seconds after the change is successfully recorded. A concrete requirement can be written:

> Every read or download request initiated after the 60-second mark must be denied if permission has not been re-granted, even if the user uses a session created prior to revocation.

The number is a learning assumption. The specification must state how disconnections and operations started prior to revocation are handled. If permission cannot be determined, sensitive operations must follow the chosen denial policy.

When access is blocked and when data is purged are two distinct obligations. Deletion deadlines and scope are needed for temporary files, exports, old versions, and related copies. Backups may have a separate policy; document it explicitly rather than claiming data has disappeared everywhere.

Server-side permission revocation does not automatically delete data a user already legitimately downloaded earlier. This limit must be reflected in the risk model and data-sharing rules.

### 6.5. C-REQ-08: preserving confidentiality during restore

> Before reopening sensitive data read functionality after a restore, the system must verify tenant boundaries, permission states, and required protection configurations. Permission revocation changes occurring after the backup point must be reconciled from a trusted source or handled via an approved permission re-establishment plan.

If a trusted permission state is not yet available, sensitive functionality must not be opened merely because data restoration has finished.

The process must also control access to the restore environment, intermediate files, and key usage permissions. Restoring into a less protected test environment can create an additional disclosure path even while production maintains correct permissions.

### 6.6. Support access and special access

Some incidents require support personnel to view restricted data. If such a mechanism exists, specify:

- Who may request and who may approve.
- Which tenants, records, and data fields are opened.
- Reason, start time, and expiration time.
- Whether access automatically terminates or must be manually revoked.
- Audit evidence and who may view the evidence.
- Behavior when auditing or approval tools are unavailable.

Do not use shared administrative accounts with standing read permissions as an unmanaged exception. Logging access also does not automatically make an unauthorized access valid.

## 7. Understanding the role and limits of mechanisms

| Mechanism | How does it support confidentiality? | What it cannot prove on its own |
| --- | --- | --- |
| Additional authentication | Reduces some identity abuse paths relying solely on a leaked secret | That an authenticated user has permission to read every resource |
| Server-side authorization | Restricts data by principal, resource, and condition | That all secondary channels enforce the same controls |
| Encryption in transit | Protects content across the in-scope transmission segment | That the recipient will use or store data within permissions |
| Encryption at rest | Reduces readability when only the encrypted stored copy is accessed | That an application or principal with decryption permission cannot disclose data |
| Field masking or removal | Limits output according to recipient need | That original data does not remain in logs, caches, or other responses |
| Tokenization or hashing | Supports some goals for reducing direct exposure or one-way checks | That input data certainly cannot be guessed or re-linked |
| Retention limits | Reduces quantity and lifetime of copies | That all downloaded copies or backups are deleted simultaneously |
| Access auditing | Supports detection and investigation | That recorded accesses were all authorized |

**Encryption** uses cryptographic mechanisms and keys to protect content that may need recovery. **Encoding**, such as converting to another format, does not provide confidentiality merely because it is hard for humans to read. **Hashing** is a one-way transformation by design, but low-entropy inputs can still be guessed and matched.

For passwords, specialized storage and verification mechanisms are required; do not store passwords in plaintext or treat a general-purpose hash as sufficient. For business data that must be read back, hashing does not replace encryption and access management.

Each mechanism must be tied to a risk scenario and protection scope. Saying "it is encrypted" is not sufficient to conclude the confidentiality objective has been met.

## 8. Verifying the confidentiality objective

Multiple types of evidence must be combined: behavioral testing, design inspection, permission configuration checks, data flow observation, and operational drills. No single test represents all of confidentiality.

### 8.1. Traceability matrix from risk to verification

| Risk | Related requirements | Evidence to collect |
| --- | --- | --- |
| R-C01: cross-tenant or out-of-assignment reading | C-REQ-01 | T-C01: call APIs with cross-tenant, out-of-scope, and unprivileged identities |
| R-C02: receiving excess fields | C-REQ-02, C-REQ-03 | T-C02: compare field sets across detail, list, search, and export |
| R-C03: data exposure via logs | C-REQ-06 | T-C03: pass dummy values through success/error branches and inspect log destinations |
| R-C04: exposure in transit | C-REQ-04 | T-C04: verify connection settings, endpoint verification, and protected connection failure behavior |
| R-C05: reading via data stores or backups | C-REQ-05, C-REQ-08 | T-C05: inspect permissions and attempt access with unauthorized identities; drill restore environment controls |
| R-C06: continued reading using stale state | C-REQ-03, C-REQ-07, C-REQ-08 | T-C06: use stale sessions, caches, and links; check permissions before and after restore |

This is an illustrative verification plan, not a report that a product has passed.

One requirement may require multiple test cases. For example, T-C01 must be decomposed across in-scope endpoints and scenarios; one row in the table does not mean sending only one API request.

### 8.2. Example test against cross-tenant record reading

~~~text
Requirement: C-REQ-01
Scope: Record detail read API

Preconditions:
- Tenant A and tenant B have separate data.
- User A only has permission to read certain records of tenant A.
- Record A is within User A's read scope.
- Record B belongs to tenant B and contains easily recognizable dummy data values.

Steps:
1. Use User A's session to read Record A.
2. Use the same session to directly call the API to read Record B.
3. Modify the tenant field wherever the API accepts it.
4. Inspect the response, secondary fields, and error messages.

Expected results:
- The control step returns the exact permitted data of Record A.
- Every attempt to read Record B is denied per the API contract.
- No content of Record B appears in the response.
- Modifying the tenant does not expand permissions.
~~~

The control step avoids mistakenly concluding that protection works when in reality all requests fail due to a broken environment.

Expected data must be based on permissions and records established independently for the test. Do not reuse the authorization function under test to derive expected results, because the same bug could exist on both sides.

### 8.3. Testing both valid and forbidden paths

The system must both serve the right users and deny the right cases. Scenario groups to consider include:

- Correct tenant, correct assignment, and sufficient permission.
- Same tenant, but lacking resource or field permission.
- Different tenant, even when knowing the resource ID.
- Missing identity, expired session, or invalid credentials.
- Revoked permission while session and cache still exist.
- Background jobs or exports created before permission changes.
- Failures in authorization check components, key stores, or logging systems.
- Data restored from a point prior to a permission change.

For denied cases, related output channels must be inspected. If the API returns no data but the log records the entire forbidden record, the confidentiality objective can still be violated.

### 8.4. Evidence must be tied to version and scope

Each result must identify:

- The build and configuration tested.
- Versions of requirements, permission policies, and test cases.
- Environment, data, identities, and endpoint scope.
- Actual results with secret-filtered evidence.
- Dependencies, assumptions, or unverified channels.
- Defects found and retest results after fixes.

Passing results on an API download path do not automatically apply after switching to direct downloads from storage. Similarly, inspecting application logs does not prove proxies or error collectors also filter data.

Confidentiality evidence itself must also be protected. Do not put real tokens or real records into widely shared reports just to prove a disclosure was found.

## 9. Measuring without allowing unauthorized disclosure

Management metrics that may be tracked include:

| Metric | Question answered | Limitation |
| --- | --- | --- |
| Assessed data channels over total in-scope channels | Were any APIs, exports, logs, caches, or backups missed? | Does not prove controls in each channel are correct |
| Criteria with valid passing evidence over total mandatory criteria | Where is evidence still missing? | Depends on evidence quality and validity |
| Time for permission changes to take effect | How long do old permissions persist after revocation? | Meaningful only if measured at enough authorization decision points |
| Number of prohibited fields appearing in test outputs | Were any disclosure paths found in the test run? | Finding none does not mean all paths were tested |
| Number of open findings by risk level | What issues still affect the release decision? | Counts do not replace impact assessment |

Do not write "99% of requests must maintain confidentiality" to permit partial unauthorized access. If a requirement forbids reading another tenant's records, a single unauthorized read success fails that requirement.

Nor use an aggregate percentage to mask a serious issue. Hundreds of passing tests on non-sensitive fields do not compensate for one endpoint downloading entire contracts without checking permissions.

When calculating coverage percentages, keep denominators, unrun states, blocked states, failures, and stale evidence clear. An accepted exception must be reported separately; it does not turn into evidence that the requirement was met.

## 10. Handling trade-offs with other objectives

### 10.1. Confidentiality and availability

Denying access when permissions cannot be determined prevents disclosure, but can prevent legitimate users from reading data when a dependency fails.

Solutions must address the reliability of the authorization check path, operations, and policy for using verified state. If caching is used, staleness must be bounded per revocation requirements. Do not bypass permissions merely to maintain success response rates.

### 10.2. Confidentiality and investigability

Logging entire requests can be convenient for debugging, but increases the number of people accessing the data. Minimum fields sufficient for investigation must be defined, using correlation IDs and controlling read access to observability tools.

If detailed diagnostics must be collected during an incident, scope, duration, and an accountable owner are required. Special handling paths must not become permanent data-logging configurations.

### 10.3. Confidentiality and recovery

Backups support recovery but create additional copies and access paths. Encryption supports confidentiality, but if required keys are lost, data may become unrecoverable.

Therefore, requirements must go together: key usage permissions are restricted, yet a controlled and evidenced recovery process still exists. Do not solve recoverability by storing keys where everyone can read them.

### 10.4. Sharing scope and business needs

A team may need broader reports to coordinate work. Instead of granting all data for convenience, define the fields, aggregation level, recipient group, and retention period truly needed.

If requirements cannot be satisfied simultaneously, document the conflict, options, impact, and the decision of an authorized owner. A risk acceptance decision must not be recorded as "tested and passed."

## 11. Common specification mistakes

| Statement or practice | Problem | How to fix |
| --- | --- | --- |
| "Data must be kept confidential" | Unclear data, recipients, and channels | State assets, permissions, conditions, and prohibited outputs |
| "Once logged in, reading is allowed" | Equates identity with resource permission | Check tenant, assignment, and operation |
| "Hiding fields in the UI is enough" | Full data may still reach the client | Remove or transform at the output generation point |
| "Encrypting the database is enough" | Misses decryption permissions, exports, and logs | Track all copies and principals able to read |
| "Only internal staff use it, so no restrictions needed" | Fails to define need and privilege boundaries | Grant permissions by specific responsibility, manage special access |
| "Data is hashed so it is no longer sensitive" | Can be guessed or re-linked | Assess value domain and usage context |
| "Revoking permission deletes all copies" | No control over already downloaded copies | Explicitly state revocation scope and post-sharing limits |
| "No incident reports means no disclosure" | Disclosure paths may not yet be observable | Combine proactive verification and appropriate monitoring |
| "One cross-tenant test passing is enough" | Fails to cover other endpoints and channels | Maintain a catalog of read paths with corresponding evidence |

## 12. Integrating confidentiality objectives into the development lifecycle

When clarifying needs, define data, principals, and disclosure policies first. Use data flow models to identify where copies exist and which boundaries need protection.

During design, assign responsibilities for authentication points, authorization, field filtering, export generation, data storage, logging, and recovery. Maintain traceability from risks to requirements, design decisions, and verification.

During implementation, control every relevant output path. A change adding a field to an API, report, or log can alter disclosure scope even without changing login mechanisms.

Before release, review evidenced requirements, gaps, unresolved findings, and exceptions. During operations, re-evaluate when changing service permissions, file download methods, observability systems, vendors, or backup processes.

A sufficiently clear confidentiality specification enables designers and testers to answer: **which data is permitted to reach whom, through which channel, at what time, and what evidence demonstrates that unauthorized disclosure paths are controlled within the defined scope**.
