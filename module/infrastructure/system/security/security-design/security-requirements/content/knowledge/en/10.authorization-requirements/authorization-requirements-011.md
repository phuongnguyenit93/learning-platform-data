# Field-level authorization

## 1. Object-level permissions are not enough to protect individual fields

**Field-level authorization** is controlling permissions on individual fields or attributes of data. A subject may be allowed to access a record yet permitted only to read part of its content, see a field masked, or edit a defined subset of fields.

For example, an instructor can view enrollment records of their assigned class yet see only a masked phone number. A learner can edit their own phone number yet cannot edit their final exam score. Permission to read a record does not imply full read access to every field; permission to read a field also does not imply permission to edit it.

In the **Authorization requirements** chapter, the goal is turning such conditions into measurable specifications: which fields, which operations, who may perform them, in which context, where enforcement occurs, and what evidence verifies compliance.

Distinguish related mechanisms:

| Mechanism | Question addressed | Limitation to remember |
| --- | --- | --- |
| Object- or row-level permission | May the subject access this record? | Does not decide per-field permissions |
| Field-level permission | Which attributes may the subject read, mask, edit, or use? | Still must combine with object-level permissions |
| Hiding UI elements | Which inputs does the user see on screen? | Does not protect data already inside responses or the DOM |
| Data encryption | Is data protected in transit or at rest? | Services can decrypt and still return to the wrong person |
| Masking | Which version of the value is displayed? | A way to carry out a decision, not a replacement for permission policies |

An API returning a full phone number and using JavaScript to swap it with asterisks has not enforced field protection at the API boundary. The secret already reached the browser before masking.

## 2. Identifying assets, access paths, and threat model

Consider a multi-tenant learning platform. An enrollment record links a learner, a course, and a training unit. Data is accessed through detail APIs, lists, reports, and support tasks.

Subject groups in the example:

- Active learners accessing their own records.
- Instructors currently assigned to oversee the course.
- Support staff holding an assigned, purposeful, currently valid support ticket.
- Business services executing a scoped task.

Infrastructure admins or membership admins do not automatically get to read all learning data. If special permissions are needed, specify them separately rather than treating the “admin” label as grounds to bypass all checks.

### 2.1. Sample field and permission catalog

| Logical field | Read | Write | Notable conditions |
| --- | --- | --- | --- |
| `displayName` | Learner, assigned instructor, scoped support | Learner via profile update flow | Do not use display name as a permission identifier |
| `contact.phone` | Learner sees full; instructor sees masked; support sees full only when granted | Learner via contact change command | Masked read permission differs from full read permission |
| `contact.email` | Learner and suitably scoped support | Via separate verified email change flow | Do not open direct edit just because readable |
| `learning.progress` | Learner and assigned instructor | Progress calculation service only | Never accept self-declared values to replace system results |
| `assessment.finalScore` | Assigned instructor; learner only after publication | Eligible instructor while still in editable state | Never let subject edit their own score |
| `internalNote` | Staff with specific business permission | Permitted staff per course and state | Exclude from learner responses |
| `tenantId`, `learnerId`, `courseId` | Per API identifier contract | Managed by server or dedicated transfer commands | Never editable via ordinary profile PATCH |

This is an illustrative policy. Each system must confirm its own subjects, business flows, and sensitivity levels. Logical field names need not match database columns; one API field may aggregate multiple sources.

### 2.2. Risks to link

| ID | Scenario | Impact | Requirement group |
| --- | --- | --- | --- |
| R-FL-01 | API returns full entity and UI hides fields | Privacy leak | Server-side field projection |
| R-FL-02 | Client adds non-UI fields to requests | Alters scores, owner, or tenant | Writable field allowlist |
| R-FL-03 | Renaming, aliases, nested paths, or alternate endpoints | Bypasses field filters | Canonical field contract and all enforcement points |
| R-FL-04 | Filtering, sorting, or aggregating by hidden fields | Infers sensitive values | Permission to use fields in queries |
| R-FL-05 | Shared cache serves one response across users | Serves broad view to narrow-right caller | Cache scoping and revocation |
| R-FL-06 | Exports, background jobs, or logs capture full data | Leaks outside main API | Field scope across the entire data pipeline |
| R-FL-07 | State or permissions change between check and write | Writes to a field no longer permitted | Version checks and transactions |
| R-FL-08 | New field added and serializer auto-exposes it | Unintended permission expansion | Default non-disclosure for new fields |

Access path inventories must cover REST, GraphQL if present, messages, files, notifications, admin pages, and support tools. Checking only primary screens misses the threat model.

## 3. Writing permission contracts by operation, field, and context

Per-field decisions can be represented as:

~~~text
fieldDecision = evaluate(
    subject,
    actor,
    resource,
    operation,
    fieldPath,
    context,
    policyVersion
)
~~~

Object-level permission is the baseline condition. Only then evaluate individual fields within accessed scope. A subject lacking permission on a record must not receive partial data just because they hold read access to that field name on another record.

### 3.1. Separating field usage capabilities

| Capability | Example | Why distinguish |
| --- | --- | --- |
| Full read | View own phone number | Allows receiving exact unmasked value |
| Masked read | Instructor sees last four digits | Allows receiving only a bounded representation |
| Write | Change phone number | Creates impact distinct from reading |
| Clear value | Set field to null | Can lose data or disable controls |
| Use in filters | Search records by phone number | Can probe whether a value exists |
| Use in sorting | Sort by unpublished scores | Can expose ordering even without returning scores |
| Aggregate | Compute statistics on scores | Different scope and inference risks than detail reads |
| Export | Include field in downloadable file | Data can persist long-term and be reshared |

You do not need separate permissions for every cell if the product does not require them. Yet specifications must state which permission covers which capability; never assume masked read implies searching by full value.

### 3.2. Decision attributes must have trusted sources

Conditions like matching owner, same tenant, course assignment, and active support case must come from authoritative sources. Clients can send IDs to request operations, yet must not self-assert ownership or publication state.

For writes, policies may need both old values and proposed changes. For example, score-edit permission holds only while the record is DRAFT and the editor is not the learner owning the result. Checking an “instructor” role alone cannot express that requirement.

Specify attribute data types, enums, expirations, and freshness. If record state cannot be read, never assume it remains editable. If a support case cannot be confirmed, do not grant full contact read access.

### 3.3. Outcomes must be explicit enough to enforce

For reads, the system can resolve policy into a view plan:

~~~yaml
viewPlan:
  policyVersion: field-policy-demo-v1
  resourceRef: enrollment-demo-01
  fields:
    displayName:
      mode: FULL
    contact.phone:
      mode: MASK
      transform: PHONE_LAST4
    assessment.finalScore:
      mode: OMIT
    internalNote:
      mode: OMIT
~~~

FULL, MASK, and OMIT mean return full value, return defined masked representation, and omit field from release, respectively. This is an illustrative format, not syntax of a specific library.

Mandatory forbid rules must have clear precedence. If multiple rules yield conflicting outcomes and the contract lacks resolution rules, never pick the broadest outcome automatically. Missing attributes or evaluation errors never become FULL.

For writes, the server needs a permitted set of paths and actions, plus state conditions. Read plans must never be reused as writable field allowlists.

## 4. Specifying read and masking behavior

### 4.1. Response handling options

Multiple contracts are valid, yet one must be chosen intentionally:

| Response style | When suitable | What to clarify |
| --- | --- | --- |
| Omit field | Permissioned view does not promise all attributes | Forbidden fields are always absent, regardless of whether a real value exists |
| Return masked representation | Subject is allowed partial information | Masking algorithm and how much info may leak |
| Return null | Schema has clear semantics for hidden data | Must not be confused with an actual business value of null |
| Reject request | Client explicitly requests a forbidden field or data cannot be safely separated | Never put real values in errors |

In the sample scenario, detail or list responses omit unauthorized fields by default. If an API offers an explicit field-selection parameter and the client requests a forbidden field, reject the entire request per published contract. Never alternate between omitting and erroring depending on whether a real value is currently populated.

For GraphQL or schemas with different presence constraints, pick behavior compatible with the schema and protocol. Never force a REST field-omission rule onto every protocol without defining data structures and error semantics.

### 4.2. Masking must execute before data crosses authorized boundaries

A `PHONE_LAST4` rule can be specified as:

> Return only a fixed masking prefix and at most the last four digits of a valid normalized phone value. For values with four or fewer digits, return a generic mask token rather than returning the original value. The rule never releases the original value in auxiliary fields, tooltips, HTML attributes, metadata, or errors.

Those last four digits are still intentionally released data. Business owners must confirm legitimate need and evaluate inference risk. Never treat asterisked strings as unconditionally public data.

Database encryption or TLS does not change this obligation. If the server decrypts, builds full JSON, and lets the client mask later, the boundary was already crossed.

### 4.3. Derived values can carry the same secrets

An unreturned field can still leak via:

- Messages paraphrasing the value.
- Paths or filenames containing the value.
- A label calculated directly from hidden data.
- HTML attributes, hydration payloads, or analytics events.
- Validation errors or traces logging real values.

Computed fields must be classified by what information they disclose. For instance, revealing age bracket without revealing birth date can be a valid business choice; specify the transformation and read permissions for that result. Never auto-publish derived fields just because their names differ from source columns.

## 5. Specifying write permissions and preventing mass assignment

**Mass assignment** happens when client input binds too broadly onto business objects, updating unintended attributes. A UI sending only `contact.phone` does not stop an API caller from adding `tenantId` or `assessment.finalScore`.

Write requirements must cover both creation and updates. A record-creation command must also disallow clients from self-granting permissions, choosing out-of-scope tenants, or setting approved status.

### 5.1. Sample processing sequence

~~~text
handle_update(request):
    authenticate_subject_and_actor()
    parse_request_against_unambiguous_schema()
    load_trusted_resource_and_context()
    check_object_level_permission()

    changedPaths = identify_changed_paths_and_change_types(request)
    check_write_permission_for_every_changedPath()
    check_state_conditions_and_proposed_values()
    validate_permitted_business_data()

    conditional_write_with_version()
    build_response_from_current_read_plan()
~~~

This pseudocode describes obligations. Basic format checking and input limits are still required before deep processing; examples do not mean skipping parser protections.

When a request includes a forbidden field, the sample scenario rejects the entire update with no business side effects. Never silently apply remaining fields unless the API has a distinct partial-update contract understood by all consumers.

### 5.2. Absent fields differ from null fields

| Submitted data | Semantics to specify |
| --- | --- |
| Field omitted | Keep unchanged or handle per command type contract |
| `null` sent | Requests clearing or nulling per schema; requires corresponding permission |
| Empty string sent | A concrete value, not automatically equivalent to omitting the field |
| Resending old value | Still must pass permissions for the proposed writable field |
| Sending masked display value from screen | Must never overwrite real data with the masked string |

A form viewing only part of an object should not be permitted to resubmit the entire entity and overwrite fields it cannot see. For PUT or full-replacement APIs, define exactly how server-managed fields are preserved; never wipe them merely because the client omitted them on read.

When using masked strings as placeholders, separate them from input values. A clearer approach is sending field-change commands only when the user supplies a genuinely new value, rather than relying on an ambiguous “asterisks mean keep unchanged” convention for every value.

### 5.3. Write permissions do not replace business workflows

Permission to read email does not imply permission to change email immediately. Change flows may require re-authentication and verifying the new address. Similarly, editing draft scores does not imply publishing scores or bypassing approvers.

Fields like owner, tenant, role, approval status, and system-computed metrics should be managed via explicit-purpose commands. If a valid ownership transfer flow exists, give it dedicated permissions and criteria; do not expose that field in every PATCH.

Validation checks whether a value is well-formed, whereas authorization checks whether the subject has permission to make that change. A score within valid numeric range must still be rejected if submitted by a learner editing their own result.

## 6. Nested fields, aliases, and equivalent write paths

One logical field can appear under multiple representations: `contact.phone`, JSON Pointer `/contact/phone`, query aliases, or serializer-mapped names. Policies must use a canonical field catalog and controlled mappings rather than arbitrary string matching.

Requirements must define:

- Canonical names and paths of every security-relevant field.
- How API names, business domain names, and storage columns map.
- Behavior for unknown names, duplicate keys, or invalid representations.
- Permissions when replacing an entire parent object vs. editing one child field.
- How array elements and child object identities are checked.

Allowing edits to `/contact` must not automatically open all current and future child fields. When replacing parent objects, compute changes across controlled child fields rather than checking only prefixes.

If an API supports patch operations like `copy` or `move`, check both source read permission and destination write permission, plus operation conditions. Never check only the destination path and copy a secret field somewhere the caller can read it.

Array index positions are not stable identifiers. If a client reorders elements or items change between reads, index-only checks can mutate the wrong object. Bind permissions to actual elements or business IDs alongside suitable version checks.

Query aliases and fragments must never create new permissions. Permissions must be evaluated on the target logical field and real resource, not the alias the client chose for rendering results.

## 7. Preventing leakage via filtering, sorting, aggregation, and metadata

Omitting a column is insufficient if users can ask questions about that very column. For example, unpublished scores are omitted from JSON yet users filtering `finalScore > 8` can still infer values.

| Surface | Leak example | Requirement to examine |
| --- | --- | --- |
| Filters | Probing full phone numbers to see if results match | Permission to use fields as search predicates |
| Sorting | Sorting by unpublished scores | Permission to use fields and ordering granularity |
| Counts or statistics | Counting a tiny cohort by sensitive attribute | Aggregation scope and inference risk |
| Error messages | “Current value is ...” | Never embed forbidden values |
| Version metadata | Detecting a hidden field just changed | Evaluate signals from `version`, `ETag`, and `updatedAt` |
| Reports or charts | Accessing same data through another presentation path | Apply matching policy to derived results |

Distinguish **internal system use** of an attribute to scope queries from **client permission to query** that attribute. The server may use `tenantId` or publication state to filter safely even when omitted from responses. That does not grant clients freedom to query arbitrary internal fields.

A statistics API might allow aggregate results without allowing row-level views. That must be a distinct scoped policy with inference evaluation; never assume aggregates are harmless. Reducing precision or setting minimum group thresholds are design choices needing verification, not universal numbers.

Response contracts should describe permissions on counts, pagination, and search results. Never take totals from a dataset broader than what the caller is allowed to know.

## 8. Enforcement architecture: from policy to released data

A design can separate responsibilities:

| Component | Responsibility |
| --- | --- |
| Policy decision point | Determines permissions by object, field, operation, and context |
| Attribute source | Supplies ownership, tenant, assignments, state, and supporting evidence |
| Business enforcement point | Blocks operations and binds decisions to real resources |
| Data access layer | Restricts rows, columns, and required write conditions |
| Response builder | Performs field projection, masking, and omission of disallowed data |
| Release point | Returns API responses, generates files, sends notifications, or transmits data to recipients |

Responsibilities may live inside one application. It is unnecessary to add separate services just to create a multi-tier diagram.

~~~mermaid
flowchart LR
    C["Client"] --> E["API / business command"]
    E --> P["Object and field permission decision"]
    P --> A["Authoritative attribute source"]
    E --> Q["Conditional read / write"]
    Q --> D["Data store"]
    P --> V["View plan or writable field set"]
    Q --> S["DTO and serializer"]
    V --> S
    S --> O["Response / file within permission scope"]
    E --> L["Audit without secret values"]
~~~

DTOs are data contracts returned or accepted at a boundary, not automatic copies of full entities. Systems should maintain explicit mappings for each command and view. Fields added to entities must not automatically appear in public DTOs.

Projecting columns at the data store reduces sensitive data flowing through the app. The response layer still must enforce the right view so joins, resolvers, or serializers do not bring data back. Multiple protection layers must share identical permission semantics rather than inventing divergent interpretations.

If decisions pass between services, evidence must bind to subject, actor, resource, operations, fields, version, and expiration. An “already checked permissions” header is insufficient if the recipient cannot verify provenance and scope.

When attributes are missing, the decision point times out, or view plans are invalid, the sample scenario never releases data under a broad default view. Return a controlled error or deny per contract. If mandatory masking fails, never fall back to raw values.

## 9. Caching and permission revocation at the field level

### 9.1. One resource has multiple security views

The same record can produce different responses for learners, instructors, and support staff. If a cache keys only on resource ID, a support response might be served to an instructor or learner.

A view cache must bind to sufficient dimensions producing the result: tenant, subject or proven-equivalent permission group, actor if any, view type, policy version, resource version, and active conditions. If variants cannot be safely represented, do not share response caches.

Distinguish:

- Internal raw data caches in permitted zones: still must build permissioned views on release.
- Decision or view-plan caches: must factor permission and attribute expirations.
- Filtered response caches: must never be reused across different permission contexts.
- Browser or intermediary caches: must have contracts suitable for private data.

Setting cache headers is only one part; verify real behavior of CDNs, reverse proxies, and clients. Never let sensitive routes cache publicly by inheriting global configs.

### 9.2. Revocation latency must be measured from the source

The sample scenario requires: after permission to view full contacts is revoked and committed at the source, all new releases must stop returning full values within at most 60 seconds. This is an illustrative target, not a default timeframe for field-level authorization.

To achieve it, sum impacts across attribute caches, decision caches, response caches, and release services. Data pulled from caches must never receive fresh timestamps extending validity. Original expirations of support evidence or granted permissions must be preserved.

Cache eviction notifications help react quickly, yet dropped messages must be handled. If valid view freshness cannot be confirmed past the limit, do not release stale full values.

`304` responses or stale-content revalidation also must evaluate current permissions per contract. Never check only that the record didn't change and let callers keep using an expired-permission view.

If `ETag` or `updatedAt` derives from the full entity, they can reveal that a hidden field changed. Decide whether that signal is acceptable or derive metadata from the granted view; when unnecessary, avoid publishing leaking metadata.

Revoking permissions does not delete data users already validly downloaded. Commitments must state whether they cover new releases, running jobs, or still-downloadable files, rather than promising to recall every copy.

## 10. Concurrent updates, bulk operations, and background tasks

### 10.1. Permission checks must bind to execution state

Suppose an instructor is permitted to edit `finalScore` while a record is DRAFT at version 7. Another transaction publishes the record at version 8 before the edit writes. If checking permissions only at the start, mutation can occur on a state no longer permitting it.

An illustrative update condition:

~~~sql
UPDATE enrollment_assessment
SET final_score = :score,
    version = version + 1
WHERE enrollment_id = :authorizedEnrollment
  AND tenant_id = :authorizedTenant
  AND state = 'DRAFT'
  AND version = :authorizedVersion;
~~~

SQL conditions do not replace subject and field checks. They bind writes to evaluated state and version. When zero rows update, never retry by dropping conditions; re-evaluate or return a conflict.

Cross-field conditions must also stay consistent. Do not allow changing a secondary field to make a sensitive field's condition true and writing both in one request if policy forbids that state transition.

For permission attributes in external services, state the freshness and revocation model. Transactions in the record database do not automatically ensure external permission sources are synchronized instantaneously.

### 10.2. Bulk requires defining the unit of success

A request containing multiple records and fields must be checked per resource and corresponding change set. The sample scenario chooses **all or nothing** for bulk write commands: if one change is unauthorized, apply no business changes from the command.

If a product chooses partial results, define succeeded elements, failures, committed effects, and retry handling. Never return a generic error while silently writing some fields.

Exports do not automatically inherit all permissions of detail-read endpoints. They need granted row and field sets for the export action plus recipient permissions. Accuracy must hold across CSV, spreadsheets, PDFs, metadata, and hidden columns if formats support them.

### 10.3. Background jobs must preserve and properly evaluate context

Report export or notification jobs must know requester, executing actor, tenant, purpose, field scope, and approval source. A worker's technical database read permission does not grant release rights for every field.

Evaluate permissions at meaningful points: at intake, at execution, and when users retrieve or download results. If revocation occurs meanwhile, handle per committed guarantees rather than keeping endless permissions via a creation-time “already allowed” snapshot.

Emails, webhooks, and notifications must use recipient-appropriate views. Fields blocked in APIs can still leak through email bodies or attachment filenames if full templates are used.

Time-limited download links must be evaluated against real revocability. If release mechanisms do not re-check permissions, link expiration must fit commitments or a more suitable mechanism must be chosen.

## 11. Auditing, errors, and schema changes

### 11.1. Log sufficient evidence without copying sensitive data

An illustrative event:

~~~json
{
  "eventType": "FIELD_UPDATE_REJECTED",
  "requestId": "server-demo-request",
  "subjectRef": "subject-demo",
  "actorRef": "actor-demo",
  "resourceRef": "enrollment-demo-01",
  "operation": "ENROLLMENT_PATCH",
  "fieldPaths": ["assessment.finalScore"],
  "policyVersion": "field-policy-demo-v1",
  "reasonCode": "FIELD_NOT_WRITABLE"
}
~~~

Examples use dummy data. Audits should show requester, object, operation, field group, outcome, and policy version. Never log passwords, tokens, full phone numbers, internal notes, or raw request bodies just to explain decisions.

Field names themselves can be sensitive in some domains. When needed, use managed field codes or group codes and restrict audit read access. If business value history must be retained, store it in a separately protected vault rather than dumping all values into general logs.

Error paths, debug logs, APMs, and support records must obey the same rules. A clean response paired with traces holding full entities is still a leak.

### 11.2. Error responses must not carry forbidden values

Errors can indicate violation type or invalid requests without returning current field values. If public schemas allow knowing field names, indicating the failing path may be appropriate; if names or existence are sensitive, minimize details per contract.

Check ordering should avoid confirming secret data to unauthorized callers. For example, do not report “phone number matches stored number” before confirming the subject holds permission to change that contact info. Never return full entities in conflict or validation messages.

### 11.3. New fields require explicit release decisions

Adding a column, entity property, or resolver changes the data surface. Governance requirements must specify classification owner, read/write permissions, masking rules, query rights, and recipients.

Fields missing from approved catalogs must not be automatically read, written, or exported. Maintain this default across serializers, mappers, schemas, query builders, and report templates.

Policies and schemas must release compatibly. On rollback, account for view caches and older clients; reverting a policy file while leaving broad responses in cache does not establish proper protection.

Shadow evaluation can observe differences of candidate policies. Experimental decisions must never release extra data to real users.

## 12. Writing requirements with IDs, owners, and evidence

Complete requirements should specify logical field, action, subject, conditions, enforcement points, error behavior, and acceptance criteria.

| Specification field | Example |
| --- | --- |
| ID | SR-FIELD-02 |
| Goal | Prevent instructors from receiving full phone numbers outside permissions |
| Risks | R-FL-01, R-FL-03, R-FL-06 |
| Scope | Detail, list, nested queries, and reports for instructors |
| Obligation | When holding record access, `contact.phone` is released only via PHONE_LAST4; raw value excluded from secondary fields or metadata |
| Conditions | Same tenant, active course assignment, lacking dedicated full-read permission |
| Enforcement point | View plan, serializer, and report release points |
| Failure behavior | Inability to produce valid masked value means raw value is never released |
| Owners | Business team approves scope; API team enforces; reporting team applies matching contract |
| Evidence | Compare payloads, files, errors, DOM, and telemetry using synthetic data |
| Limits | Last four digits are intentionally disclosed info; already downloaded data cannot self-revoke |
| Exceptions | Have approved scope, rationale, accountable owner, and expiration |

Sample requirement matrix:

| ID | Obligation | Architectural link and evidence |
| --- | --- | --- |
| SR-FIELD-01 | Object and tenant permissions are the baseline condition | Check real resource before field permissions; ID/tenant swap cases |
| SR-FIELD-02 | Full read, masked read, and omission have unambiguous semantics | View plans and serializers; payloads hold no out-of-scope values |
| SR-FIELD-03 | Writes limited to granted field sets and operations | Command DTOs and write points; mass assignment, null, and system field cases |
| SR-FIELD-04 | Paths, aliases, nested fields, and patches share one catalog | Mappers, resolvers, and parsers; parent replacement/copy/move cases |
| SR-FIELD-05 | Filtering, sorting, and aggregations do not bypass permissions | Query planner and stats APIs; result-set inference cases |
| SR-FIELD-06 | Every release point uses recipient-appropriate views | APIs, jobs, files, emails; route inventory and content checks |
| SR-FIELD-07 | Caches and revocation uphold scenario's 60-second new-release limit | Cache tiers; measure from revocation commit to last response |
| SR-FIELD-08 | Writes bind to evaluated state and version | Transactions or conditional updates; concurrency races |
| SR-FIELD-09 | Audits and errors exclude unauthorized values | Logs, traces, errors, and support tools; tagged synthetic data |
| SR-FIELD-10 | New fields default to non-published and non-writable | Schemas, serializers, exports; add mock property to verify |

Thresholds, IDs, and contracts here illustrate specification structure. Invoking a principle like least privilege still requires translating into concrete product fields, operations, and evidence.

## 13. Acceptance plan by data surface

Cases below are a test plan, not executed test results.

| Case | Operation | Expected outcome |
| --- | --- | --- |
| AT-FL-01 | Learner reads own record | Only granted fields; unpublished scores and internal notes absent |
| AT-FL-02 | Assigned instructor reads contact | Only specified masked format; no raw value in secondary fields |
| AT-FL-03 | Swap record ID or tenant while keeping valid field names | Receives no data from out-of-scope objects |
| AT-FL-04 | Support lacking valid case or scope requests full contact | Not granted FULL |
| AT-FL-05 | Add `finalScore`, owner, or tenant to contact edit command | Rejects entire command; zero business changes |
| AT-FL-06 | Send null, empty string, and omitted field | Exact semantics for each; no silent data deletion |
| AT-FL-07 | Send masked string from form without a contact change command | Never overwrites real value with display mask |
| AT-FL-08 | PUT from client seeing only partial object | Does not lose or alter unauthorized fields |
| AT-FL-09 | Replace parent `contact`, use aliases and nested fields | Every change resolves to right logical field and undergoes matching checks |
| AT-FL-10 | Copy/move from unreadable field or to unwritable field | Rejected, zero leaked copies |
| AT-FL-11 | Filter or sort by unpublished scores | No query channel outside defined permissions |
| AT-FL-12 | Fetch counts, pagination, or small-cohort statistics | Returns only info allowed by policy for that result type |
| AT-FL-13 | Inspect payload, DOM, hydration data, errors, and traces | Zero values outside granted view |
| AT-FL-14 | Prime cache with support view then read with instructor account | Never receives broader-permission view |
| AT-FL-15 | Revoke permission while caches warm and drop invalidation notices | After at most 60s, no new releases return full values based on old permissions |
| AT-FL-16 | Use revalidation or 304 after permissions change | Cannot continue using stale views outside contract |
| AT-FL-17 | Transition record out of DRAFT between check and score update | Never writes under decision bound to stale state |
| AT-FL-18 | One bulk element contains forbidden field | Writes zero elements per all-or-nothing contract |
| AT-FL-19 | Export, send email, or run job after permission revocation | Keeps exact field scope and committed check points |
| AT-FL-20 | Add new property to entity or schema | Does not auto-appear in responses, write requests, or files |
| AT-FL-21 | Decision engine timeout or masking failure | No fallback branch returning full entity |
| AT-FL-22 | Use tagged synthetic data on success and error paths | Zero unauthorized sensitive values in telemetry and support tools |

Every case must check both returned data and storage side effects. A `403` does not prove safety if the database updated before returning the error. Likewise, a `200` does not mean failure if the contract allows partial views and returned data matches scope.

Denied cases must pair with allowed cases to prove the system still supports valid business workflows. For masking, test short values, missing values, and invalid inputs per contract to avoid falling back to plaintext.

For revocation and concurrent updates, control timing and measure across every relevant layer. Never run two operations sequentially and conclude race windows are handled.

## 14. Maintaining requirements across data and development lifecycles

During analysis, inventory fields and consumers; tie every permission to business goals and risks. During design, define read/mask/write semantics, attribute sources, and all release points.

During implementation, separate command contracts from read views and avoid mapping whole entities outward. During acceptance, tie each requirement to payloads, data side effects, and failure scenarios. In operations, monitor anomalous denials, view-building errors, revocation latency, and new release paths.

Changes requiring re-evaluation include adding fields, renaming or nesting structures, opening flexible queries, adding exports, changing notification templates, introducing new caches, or letting services process on users' behalf. A column added solely for operations can still become a leak if serializers or reports automatically emit all properties.

Complete field-level authorization is an end-to-end contract: subjects receive only their granted representation, modify only their permitted fields, and cannot bypass policy via alternate queries or release paths. Evidence must connect field permissions to real resources, enforcement points, error behaviors, and actual data crossing system boundaries.
