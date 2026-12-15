# Data Classification and Security Controls

## 1. From classification labels to protective behavior

**Data classification** is the categorization of data based on its value, sensitivity, impact if compromised, and related handling requirements. **Security controls** are administrative, operational, or technical measures used to reduce risk to that data.

The two concepts are closely connected yet perform two different jobs:

- Classification provides the basis for deciding how strongly data must be protected.
- Controls produce protective behavior in processes and systems.
- Security requirements connect both sides through an implementable and verifiable specification.

A data table labeled "Restricted" can still be read without authorization if the storage bucket allows public access. Conversely, enabling encryption does not prove the system returns only the right data to the right people.

The required design chain is:

**Data and context → impact and threats → classification → control objectives → security requirements → enforcement mechanisms → evidence.**

This lesson helps you build that chain, select risk-appropriate controls, and write verification criteria. Classification levels, asset IDs, and timeframes in this lesson are hypothetical examples needing organizational approval before application.

## 2. Distinguishing classification, requirements, and control mechanisms

| Element | Questions to answer | Example |
|---|---|---|
| Data classification | How valuable or sensitive is the data in this context? | Customer list is rated "Restricted" |
| Control objective | What must be prevented, detected, or remediated? | Prevent staff from viewing customers outside assigned scope |
| Security requirement | What must the system or role do, under what conditions? | The server must check customer scope on every read request |
| Control mechanism | How is the requirement enforced? | Role- and object-scope access policy at the API |
| Verification criteria | What is observed to conclude pass or fail? | Account assigned group A cannot read group B records |
| Evidence | What output is retained to prove the result? | Test results, policy version, access decision logs |

One requirement may need multiple mechanisms. For example, protecting data exports needs download authorization, expiration limits, storage protection, and recipient management. One mechanism can also serve multiple requirements: audit logs can support detecting anomalous access and investigating data changes.

### 2.1. Types of controls

By organizational execution mode:

- **Administrative:** classification policies, data owners, approval authority, and exception workflows.
- **Operational:** permission reviews, alert handling, responsibility handoffs, recovery drills.
- **Technical:** authorization checks, encryption, response field filtering, logging, export limits, and auto-expiration.

By effect:

- **Preventive:** reduces likelihood of unauthorized behavior occurring, such as blocking out-of-scope access.
- **Detective:** recognizes anomalies or suspicious events, such as alerting on unusual data exports.
- **Corrective and recovery:** limits consequences and returns the system to an acceptable state.

These perspectives complement each other. A detective mechanism does not replace authorization decisions; an approval workflow is likewise ineffective if the system still permits bypassing it.

## 3. Classification must reflect context and impact dimensions

### 3.1. Never derive all requirements from one confidentiality label

Many organizations use classification levels to represent disclosure sensitivity. In that case, integrity and availability must be evaluated additionally:

| Impact dimension | Question | Examples needing protection |
|---|---|---|
| Confidentiality | What happens if data is known or used by out-of-scope parties? | Customer records, secret keys, negotiation terms |
| Integrity | What happens if data is modified, inserted, or deleted without authorization? | Published price lists, shipping addresses, permission configs |
| Availability | What happens if data cannot be used on time? | Sales catalog, order-processing data, service startup configs |

A published price list may need few reader restrictions, yet still needs editor controls, version approvals, and recoverability. A rarely used internal document may require confidentiality without needing the same recovery targets as a transactional system.

Therefore, data records should capture at least confidentiality level, integrity impact, and availability needs rather than letting a single label represent all dimensions.

### 3.2. Scope, purpose, and combinability

Classification must consider:

- Field content and granularity.
- Record volume and timespan covered by the data.
- Linkability with other sources.
- Recipients, purpose, and usage environment.
- Potential consequences and post-incident recoverability.
- Mandatory requirements or commitments the organization must meet.

A customer ID containing no name can still join with a contact table. An aggregate statistic can still expose information if statistical groups are too small or queries allow deducing an individual.

Masking, encrypting, or tokenizing identifiers does not automatically lower classification. To reduce protection on outputs, evaluate the transformation, residual data, linkability, and usage conditions.

### 3.3. Primary data and copies

Classification scope must follow data flows, including databases, read replicas, caches, queues, exports, search indexes, logs, test environments, and backups.

For example, an API that filters fields well yet logs full responses can create a sensitive copy outside the API's access policy.

Identify for each destination:

1. Which data actually reaches that destination?
2. Which classification level applies?
3. Who is the owner and who is the technical custodian?
4. Which controls are inherited, and which must be implemented separately?
5. When data changes or is deleted, how are copies handled?

### 3.4. Accountability for classification and controls

The data owner confirms purpose, impact, classification level, and permitted user groups. The technical custodian team implements, operates, and supplies evidence on controls. The information security team supports risk analysis, criteria design, and verification.

When meeting a requirement requires resources or involves risk exceeding the owner's authority, escalate the decision to the appropriate authority level. Implementation teams must not unilaterally downgrade classification merely because a control is hard to implement.

## 4. Building baselines and classification-based control profiles

A **baseline** is the foundational control set applied to a defined scope. A **classification-based control profile** adds or strengthens requirements based on classification level and context.

Baselines prevent every team from starting from scratch. Classification profiles ensure assets with similar traits are handled consistently. However, both must still be tailored to specific risks.

### 4.1. Common baselines do not disappear when data is public

An illustrative baseline for online systems may require:

- Every dataset has an identifier, owner, purpose, and scope.
- Administrative paths are authenticated, authorized, and audited.
- Transit paths and stored copies are protected per approved design.
- Data changes enforce validation and restrict authorized editors.
- Configurations, permissions, and dependencies have change management.
- Retention, deletion, and recovery plans match operational needs.
- Procedures exist for discrepancies, incidents, and exceptions.

"Public" describes read access for the approved publication version. It does not mean drafts are public, everyone may edit, or the system needs no protection.

### 4.2. Illustrative data handling matrix

The table below uses four levels **for confidentiality**. Naming is an organizational illustrative convention and does not imply a legal classification scheme.

| Aspect | C0 — Public | C1 — Internal | C2 — Confidential | C3 — Restricted |
|---|---|---|---|---|
| Readers | Anyone for the exact publication-approved version | Authorized internal personnel or services | Roles with a defined business need | Specifically approved groups, scoped by object and action |
| Authorization | Authentication and authorization for admin and publication actions | Role-based, revoked upon job changes | Need approval and scope reviews | Approval, time limits, separation of sensitive duties, strengthened auth conditions |
| Sharing, export | Approved public outputs only | Approved internal channels | Restricted recipients, fields, purpose | Dedicated export permission, per-scope approval, destination controls |
| Logging | Log admin and publication changes | Log access or edits per risk | Log sensitive operations, avoid raw data | Log sensitive decisions and operations with appropriate monitoring |
| Non-production | Approved public versions may be used | Use per target environment policy | Prefer synthetic or approved processed data | Real data only via scoped, time-limited exceptions |
| Downgrading | Control version publication | Owner approves based on rationale | Assess content and copies before changing | Explicit risk evaluation, transformation, and authority before changing |

Baseline controls still apply across all four columns. This table is not yet a deployment configuration: phrases like "reviews" or "appropriate monitoring" must be further specified into cadences, triggers, handling deadlines, and verification criteria.

### 4.3. Additions for integrity and availability

Level C3 does not automatically require faster recovery than all C0 data. Add requirements according to actual impact:

| Impact | Direction for additional requirements |
|---|---|
| Erroneous modification causes major harm | Change approval, validation checks, restricted editors, history tracking, reconciliation checks |
| High data loss is unacceptable | RPO target and corresponding backup or change-logging mechanism |
| Disruption causes major impact | RTO target, redundancy, dependency monitoring, recovery drills |
| Must prove who did what | Individual identities, protected logs, linking requests and data versions |
| Data is hard to replace after exposure | Limit collection, reduce copies, restrict outputs and accessors |

RPO is the target for acceptable data loss, typically expressed as a data lag timeframe. RTO is the target time to restore service capability within a defined scope.

### 4.4. Selecting controls by risk scenario

Control profiles should follow this mental formula:

**Baseline + classification requirements + integrity and availability requirements + threat- and obligation-driven requirements.**

For instance, C2 data used by an internal service and C2 data exported to a partner may require different controls at the sharing boundary.

If a control in the profile is unsuitable, record the reason, risk, alternative measure, approver, and expiration. Adjustments must preserve the protection objective or be handled as an authorized risk exception.

## 5. Process for turning classification into control design

### Step 1: Identify data and usage paths

Record datasets, fields, purposes, owners, environments, copies, and target destinations. Avoid overly broad scopes like "all company data."

### Step 2: Assess impact and classify

Owners confirm impacts if data is exposed, tampered with, or unavailable. Results need rationale, confirmation date, and version so it is clear which assessment a control decision relies on.

### Step 3: Write threat scenarios

Do not ask only "is the data sensitive?", also ask:

- Can a valid account read beyond its scope?
- Is there a direct path bypassing application checks?
- Do logs, exports, or support tools create unintended copies?
- Who can change labels or downgrade classification?
- During data recovery, can old permissions or deleted data return?
- If the policy service fails, how will the system decide?

### Step 4: Define control objectives

For example: prevent access outside assigned groups, prevent exporting unapproved field sets, detect unauthorized label changes, ensure recovery does not resurrect revoked permissions.

Every objective must link to at least one risk scenario. Avoid adding controls solely because they appear on a popular checklist without understanding their objective.

### Step 5: Specify requirements

State behavior, scope, conditions, timing, and evidence clearly. For operational requirements, record executor and deadline. For system requirements, record enforcement points and failure behavior when conditions are missing.

### Step 6: Select mechanisms and assign implementation

An authorization requirement may require checks at APIs, business services, data stores, and export flows. Identify which component owns which decision rather than assuming "the other team probably handled it."

### Step 7: Define verification and discrepancy handling

This may require behavioral tests, configuration checks, recovery drills, and approval record audits. When requirements are unmet, decide remediation or authorized exceptions rather than marking pass simply because a tool was installed.

## 6. Illustrative scenario: order data and public catalog

### 6.1. Scope and classification

An e-commerce platform has two datasets:

| Dataset | Content and context | Illustrative assessment |
|---|---|---|
| DS-ORDER-011 | Orders, delivery details, contacts, processing status, and internal reconciliation data | C3 confidentiality; high impact if status is tampered with; requires recovery to continue processing |
| DS-CATALOG-011 | Product names, descriptions, and prices approved for publication | C0 for public version; still requires protecting editors, accuracy, and availability |

The order owner is the role responsible for order operations; incumbent and backup are recorded in the profile. The application and data teams execute technical custody per assigned scope.

Staff may process only orders within their assigned scope. Permissions to view full contacts, change statuses, and export data are separate permissions. Order data can pass through APIs, queues, read replicas, export stores, logs, and backups.

DS-CATALOG-011 illustrates a key point: opening public read access does not open public edit access. Draft files containing internal costs also do not belong to the C0 version merely because they are used to build the catalog.

### 6.2. Risk scenarios to address

| Scenario | Control objective |
|---|---|
| Staff changes order ID to read another team's order | Enforce server-side object-level authorization |
| Contact field added unexpectedly to output | Build responses from an allowlisted field list |
| User alters label from C3 to C0 | Protect label-change permissions and downgrade workflows |
| Export exceeds approval or is kept indefinitely | Control scope, recipients, download permissions, and lifecycle |
| Logs record full orders or tokens | Log only necessary event data per approved schema |
| Read replica grants broader rights than main service | Apply equivalent controls on alternative access paths |
| Recovery brings old permissions back | Apply current permission state before reopening service |
| Public catalog edited by read-only account | Separate read rights from admin and release-approval rights |

### 6.3. Verifiable requirement template

A usable structure:

> For [data and scope], when [condition], [component or role] must [behavior]. Limits are [objects, fields, time, or thresholds]. Verifier is [role]. Evidence includes [outputs]. Passes when [criteria].

The requirements below use hypothetical timeframes. They illustrate specification structure rather than establishing defaults for every system.

### 6.4. Classification and change-authority requirements

**CL-CLASS-01 — Classification before release.** Before releasing a new field, dataset, or data sink for DS-ORDER-011, an owner-approved classification record must exist stating confidentiality level, integrity impact, availability needs, and applicable control profile. Release pipelines must verify the record for the exact change version.

**Verification:** add a field or export destination missing from the record; the pipeline must block release. Once approved, reconcile the record against schema, API contracts, and actual deployment destinations.

**CL-LABEL-01 — Protecting classification metadata.** Labels governing control decisions must come from a trusted server-side managed source. API callers must not set classification levels via request parameters. Every label change must record identity, reason, before/after versions, and valid approval; downgrades require an owner decision per authority.

**Verification:** send a C0 label when reading C3 data, modify metadata using an unprivileged account, and replay an expired change decision. The system must reject invalid label changes and not relax access permissions.

Server administration rights do not automatically grant authority to downgrade business data classifications.

### 6.5. Authentication and authorization requirements

**CL-AUTH-01 — Authentication conditions for sensitive privileges.** Policy administration, viewing full contact info, and exporting DS-ORDER-011 must use personal identities satisfying multi-factor authentication per scenario policy. Service identities must be provisioned per distinct workflow and never used as shared interactive accounts.

**Verification:** attempt each action across inventoried paths using sessions lacking auth conditions, valid sessions, and out-of-scope service identities. Only policy-compliant cases may proceed to authorization checks.

**CL-ACC-01 — Action- and object-level authorization.** Every read, edit, or export request must be verified by identity, role, assigned order set, and action. Read permission does not include edit or export permission. Within at most 5 minutes of the permission system receiving a valid revocation decision, corresponding rights must expire across all in-scope paths, including existing sessions and tokens.

**Verification:** use a group A account to read or edit group B orders; test batch APIs, read replicas, and direct tools with corresponding roles. After revocation, retest with previously opened sessions and reconcile timestamps. If permission caches exist, tests must cover stale-cache scenarios.

The 5-minute timer starts upon receiving the decision, so detection and revocation-dispatch workflows need separate targets if total handling time must be controlled.

### 6.6. Output and export requirements

**CL-OUT-01 — Allowlisted field output.** For standard order-processing roles, responses contain only fields approved for that workflow. Full contact fields must be stripped or transformed server-side per policy. New fields in the storage model must not automatically appear in responses.

**Verification:** inspect API responses, nested fields, expansion parameters, downloadable files, and error messages. Add a hypothetical field to the storage model and confirm it is not returned without an approval decision. UI masking must not be used as sole evidence.

**CL-EXP-01 — Exporting within approved scope.** Export requests must state recipient, purpose, object filters, field set, and destination. Requesters must not self-approve. Export jobs must re-verify approval validity and permission scope at execution time, not only at queue time.

Export files are stored in designated storage, checked for permissions on every download, and deleted within at most 2 hours after completion, absent a valid hold decision. Permission revocation must take effect per CL-ACC-01; expiration must not merely hide download buttons while files remain accessible.

**Verification:** test changing field sets post-approval, expanding filters, revoking permissions while jobs sit queued, downloading as another user, and downloading post-expiry. Reconcile file contents with approvals and verify status in the export store.

Files already downloaded cannot be recalled simply by deleting server files. Sharing decisions must also define authorized destinations, retention accountability, and forwarding rules.

### 6.7. Logging and storage protection requirements

**CL-LOG-01 — Audit events without unnecessary raw data.** The system must log events for permission grants/revocations, label changes, reading full contacts, order state changes, and data exports. Events contain appropriate data or object IDs, actor identity, timestamp, action, result, request ID, and approval ID if any.

Never write full orders, full contact values, passwords, or tokens into logs. Permission to edit or delete log stores must be separated from data operations per approved assignments.

**Verification:** trigger each event type; inject synthetic marker values into request bodies, headers, and error branches to verify they are not written outside allowed schema. Attempt to edit or delete logs using an order-operations-only account.

Reference IDs in logs can still link back to customers. Logs must have their own classification, custodian, and retention period rather than defaulting to low sensitivity.

**CL-STORE-01 — Protecting stored copies and decryption rights.** Primary stores, read replicas, export stores, and backups must be protected with encryption per approved design profiles. Profiles must specify mechanisms, configurations, key management locations, key-authorized identities, network connections, and endpoint verification methods. Storage admin rights must not automatically grant raw data read rights without approval.

**Verification:** compare configs against the design profile version; test identities without decryption rights, non-compliant connections, and direct access to each storage type. Checking one store does not prove all copies are protected.

### 6.8. Integrity and recovery requirements

**CL-INT-01 — Order state transitions per allowed rules.** Only authorized roles may transition order states, and the system must validate state transition rules on the server. Update requests must bind to current data versions to prevent overwriting newer changes with stale data. Automated jobs must have distinct identities and scopes.

**Verification:** attempt invalid state transitions, use read-only roles, replay stale requests, and send two concurrent updates. Outcomes must obey specified conflict-handling rules and retain decision trails.

For DS-CATALOG-011, the corresponding requirement is publishing only approved versions and restricting editors; public read rights do not alter those conditions.

**CL-REC-01 — Recovery checking both data and policies.** In approved scenarios, DS-ORDER-011 has RPO at most 15 minutes and RTO at most 4 hours. Test quarterly and after major changes affecting recovery. Before opening access, verify integrity, current permissions, deletion-decided data, and revoked secret states.

RTO is measured from when a simulated incident renders the selected workflow unresponsive until that workflow operates and passes acceptance checks. RPO must be verified with fully recoverable data rather than relying solely on backup file creation times.

**Verification:** restore in an isolated environment, reconcile transactions and states, test revoked permissions, and check records deleted per retention schedules. Record results alongside dependencies like keys, service identities, and configs.

Recovery targets for DS-CATALOG-011 must be assessed from its own outage impact. Never infer those targets solely from C0 or reuse DS-ORDER-011's targets verbatim.

## 7. Embedding classification into enforcement architecture

Classifications must be stored and managed in a trusted source for consistent consumption across components. Policy decision points must know data, identity, action, and context; enforcement points must apply decisions before returning data or mutating state.

```mermaid
flowchart LR
    U["User or service"] --> A["API: authenticate and enforce permissions"]
    A --> S["Service: business logic and field limits"]
    S --> D["Data store"]
    A --> P["Policy decision"]
    S --> P
    M["Approved classification source"] --> P
    S --> E["Controlled export flow"]
    S --> L["Filtered logs"]
    D --> B["Backup and recovery"]
```

This diagram is a conceptual model; not every system must deploy a separate policy microservice. What must be ensured is a clear policy source, decision accountability, and enforcement locations.

### 7.1. Metadata must suffice to trace decisions

An access decision may need the following information:

| Information | Purpose |
|---|---|
| Dataset and object IDs | Know what the request is targeting |
| Classification version | Know which classification the decision rests on |
| Control profile version | Know which requirement set is active |
| Identity, role, and scope | Determine what the caller may do |
| Action and field set | Distinguish read, edit, export, and limit outputs |
| Approval or exception | Verify basis, expiration, and scope |
| Decision result | Enforce and support investigation per approved log schema |

Never treat client-claimed classification labels, roles, or approval IDs as sole authority. Verify them from authoritative sources and bind them to exact objects, actions, and actors.

### 7.2. Illustrative enforcement logic

```text
Receive request:
    Verify identity and session state.
    Identify dataset, object, and action.
    Fetch classification and policy from trusted source.
    If classification or policy for action is missing:
        Do not grant additional access.
        Log discrepancy event per allowed schema.
        Route issue to accountable owner.
    If valid policy exists:
        Verify role, scope, auth conditions, and approvals.
        If unmet: deny.
        If met:
            Execute exact permitted action and field set.
            Log result with matching policy version.
```

This is pseudocode expressing requirements. Real implementations must also handle transactions, caching, permission changes, errors, and direct access paths.

### 7.3. When policies cannot be retrieved

Pre-specify behavior when the policy source is unavailable:

- Never grant new permissions by default or treat unknown labels as C0.
- If using cached policies, specify validity lifetime, usage scope, and how revocations are honored.
- Emergency privileges must follow a dedicated workflow with scope, trails, expiration, and review.
- Have monitoring, redundancy, and recovery plans to reduce availability impact.

For approved public content, the system may serve cached copies if design confirms the copy remains an authorized publication version. This must be explicitly specified rather than expanding into permission to serve arbitrary data when policy fails.

Never write authorization requirements and then leave an error-handling branch returning data without checks.

### 7.4. Protecting across alternative paths

Classification does not apply only to UI-to-API paths. Also examine:

- Background jobs and queue messages.
- Batch APIs, admin tools, and read replicas.
- Search indexes, caches, and preloaded data.
- Analytics queries and reporting files.
- Error trackers, traces, and support files.
- Backups, recovery, and non-production environments.

Background jobs still need identity, scope, and policy. Permissions at job creation time may differ from execution time; export requirements in the scenario specified re-checking at execution time.

## 8. Changing classifications and maintaining controls across the lifecycle

### 8.1. When new data or purposes arrive

A new field, vendor, or analytics purpose can alter risk. Update:

1. Data records and flows.
2. Classification rationale and impacts.
3. Control profiles and concrete requirements.
4. Access policies, field sets, and destinations.
5. Verification scenarios and evidence to retain.

For instance, adding free-form notes to orders can introduce unexpected sensitive info. Updating only the database schema without updating logs, search, and exports leaves gaps.

### 8.2. When increasing protection levels

Upgrading classification needs a plan covering existing copies, not just new data:

- Narrow permissions no longer fitting.
- Update policies, configurations, and cache lifetimes.
- Handle still-valid export files or sharing paths.
- Assess queued jobs and in-progress outputs.
- Define completion deadlines and tracking owners.

If classification changes while an export job is running, establish clear rules: halt, quarantine outputs for re-evaluation, or proceed under an approved decision for that case. Never let jobs keep running merely because they started before the change.

### 8.3. When lowering protection levels or publishing outputs

Downgrading classification must tie to a specific data version and rationale. For example, a report stripped of customer details and assessed safe for publication is an output with its own separate record. That decision does not automatically lower classification of source order data.

Confirm:

- Which fields, records, or granularity remain in the output.
- Potential to link, infer, or reconstruct sensitive information.
- Recipients and usage conditions.
- Version authorized for publication.
- Authorized approver and assessment evidence.

If a dataset mixes multiple info types, separate a controlled output version rather than relaxing permissions on the entire source set. When unassessed, handle per conservative protection rules defined in policy.

### 8.4. Retention, deletion, and decommissioning

Each data group needs purpose, retention start trigger event, duration, and valid hold cases. Classification guides protection during retention, while duration must rest on actual needs and obligations.

Upon deletion, cover primary stores, read replicas, caches, indexes, exports, and managed recipients. For backups lacking selective deletion, define expiration schedules, usage limits, and how deletion decisions reapply during recovery.

Decommissioning evidence must demonstrate permissions revoked, data flows halted, and copies processed per plan. Changing status in a catalog does not prove those tasks finished.

## 9. Verifying the relationship between classification and controls

A control has value only when actual behavior meets requirements. Choose verification methods matching the requirement's nature:

| Requirement type | Appropriate method |
|---|---|
| Has owner, rationale, and classification approval | Inspect records and authority |
| Only right roles access right objects | Behavioral tests across diverse identities and scopes |
| Encryption and key-usage rights | Inspect configs, permissions, and attempt invalid access |
| Approved exports with auto-expiration | Flow tests, inspect contents and store state |
| Complete event logs without raw data | Emit events, inspect outputs and error branches |
| Meets RPO, RTO, and accurate permission recovery | Measured drills and data/business checks |
| Revocation applies across all paths | Test old sessions, caches, and alternative paths |

### 9.1. Scenario test matrix

Test datasets and accounts below are hypothetical, set up with predetermined permissions and expected outcomes.

| Test case | Expected result | Related requirement |
|---|---|---|
| Unauthenticated user reads right public catalog version | Able to read published content, cannot edit | C0 Baseline, CL-INT-01 within catalog scope |
| Group A staff reads allowed fields of group A order | Returns exact field set with policy-compliant trail | CL-ACC-01, CL-OUT-01 |
| Group A staff swaps ID to read group B order | Receives no out-of-scope data | CL-ACC-01 |
| Caller sends C0 label for C3 data | Client-sent label does not relax permissions | CL-LABEL-01 |
| Storage model gets new field not approved for output | Field does not automatically appear in API or file | CL-CLASS-01, CL-OUT-01 |
| Permission revoked while export job is queued | Job re-checks and produces no unauthorized output | CL-ACC-01, CL-EXP-01 |
| User uses old download path past file expiry | Download fails; store state matches deletion requirement | CL-EXP-01 |
| API errors while receiving synthetic marked sensitive input | Logs contain only permitted fields | CL-LOG-01 |
| Policy unavailable or cache expired | Does not grant access beyond specified policy | CL-ACC-01 and error-handling design |
| Restoring old backup containing revoked permissions | Current permissions apply before reopening service | CL-REC-01 |

Testing only the happy path is insufficient. Denials, errors, concurrent edits, and delayed jobs commonly uncover gaps between policy and enforcement.

### 9.2. Evidence must link to versions

A verification record should capture:

- Datasets, environments, and scope tested.
- Versions of classification, control profile, policies, and release.
- Initial preconditions and test data.
- Expected outcomes, observed outcomes, and timestamps.
- Discrepancies, handlers, and follow-up decisions.

Never put sensitive production data or active secrets into test reports merely to prove they were protected. Use synthetic data or controlled evidence-presentation mechanisms.

### 9.3. Tracking implementation quality

Metrics to track may include:

- Percentage of in-scope datasets with confirmed classification and owner.
- Number of data sinks not yet linked to a control profile.
- Number of expired permissions or exceptions not yet revoked.
- Time to propagate policy changes across enforcement points.
- Percentage of recovery scenarios meeting approved criteria.

Record denominators, measurement sources, and timestamps explicitly. A catalog with 100% labeled records does not prove labels are accurate or controls are operating.

## 10. Assessing cost, operability, and residual risk

Applying more controls does not automatically yield better outcomes if operability is lacking. For example:

- Logging excessively can multiply sensitive data and hinder investigation.
- Reviewing permissions very frequently without anyone resolving discrepancies adds little value.
- Manually approving every operation creates bottlenecks and encourages shared accounts.
- Overly short recovery targets without resources, dependencies, or drills lack credibility.

Evaluate controls by risk reduction, coverage scope, business impact, resource needs, and evidence capability. For repetitive operations, pre-approve grant rules or automated rules provided conditions, scope, and verification are clearly defined.

If a requirement cannot be met yet, an exception record needs:

| Element | Content |
|---|---|
| Scope | Affected data, systems, and requirements |
| Reason | Conditions preventing compliance |
| Risk | Threats, impact, and remaining gap |
| Compensating controls | Interim controls and their limits |
| Accountability | Handler and authorized approver |
| Expiration | Expiration date and remediation plan |
| Evidence | Monitoring results, reviews, and renewal decisions if any |

Exceptions must never auto-renew upon expiration. Internal risk acceptance also does not eliminate mandatory obligations the organization must comply with.

## 11. Common errors

| Error | Consequence | Remedy |
|---|---|---|
| Treating labels as protective measures | Classified yet system still allows broad access | Connect labels to requirements, enforcement points, and tests |
| Skipping modification protection for C0 data | Public content can be altered without authorization | Evaluate integrity and availability separately |
| Assuming C3 data always needs the same RTO | Wastes resources or misses real needs | Select RTO from outage impact and dependencies |
| Applying one control set to all data | Hard to operate, unfocused controls | Use baselines then supplement by risk |
| Letting clients self-declare classification | Labels can be downgraded to bypass permissions | Use trusted metadata sources, restrict change rights |
| Enforcing policies only in UI | APIs or direct paths become bypasses | Enforce at server-side access points |
| Encrypting then granting broad decryption rights | People without need-to-know still read raw data | Authorize data and keys by duty |
| Protecting only the primary database | Logs, exports, and copies are missed | Track entire data flows and sinks |
| Downgrading source when one report is published | Source data rights expand unintentionally | Manage output versions and approvals separately |
| Failing open when policy errors occur | Dependency outages drop access control | Specify failure behavior, cache limits, and emergency workflows |
| Installing a tool and marking requirement met | Unknown if actual behavior is right | Verify against requirements and retain evidence |
| Restoring data without restoring right policies | Old permissions or deleted data return | Check current states before opening access |

## 12. Practice exercise

An organization has three datasets:

1. User guide approved for publication.
2. Customer list, order history, and delivery info.
3. Operational logs containing user IDs, access timestamps, and error messages.

Complete the following:

1. Define scope and owner for each set, including at least two related copies or data sinks.
2. Propose confidentiality levels and separately assess integrity and availability impacts.
3. Write one common baseline and supplemental controls for each set.
4. For the customer list, specify read, edit, and export rights by role, object, field, and purpose.
5. For logs, define events to retain and values prohibited from logging.
6. Write three requirements with clear limits, accountable parties, and pass criteria.
7. Describe behavior when labels are missing, permissions were just revoked, and the system restores from an old backup.

Self-practice output should include a traceability table with columns:

**Data → classification and impact → threat → requirement → enforcement point → evidence.**

Cross-check whether every risk has a mitigating requirement, every requirement has an implementer and verification method, and copies fall inside protection scope.

Data classification achieves value when it leads to enforceable decisions. A complete design must explain why controls were chosen, where controls operate, and what evidence proves requirements are met.
