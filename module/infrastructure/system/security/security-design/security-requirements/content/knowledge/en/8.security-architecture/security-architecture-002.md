# Defense in depth

## 1. Lesson objectives

**Defense in depth** is an approach to designing coordinated protective measures so that a single flaw or bypassed control does not immediately lead to the full consequence to be avoided.

Layers can prevent access, limit permissions, isolate execution, detect behavior, support response, and enable recovery. The value of the architecture lies in how layers address scenarios and interdependencies, not in the number of tools deployed.

In the security requirements module, the goal is to translate this principle into concrete, verifiable behavior.

After this lesson, learners can:

- Select protective layers based on assets, trust boundaries, and threat models.
- Distinguish complementary layers from duplicate controls sharing the same weakness.
- Analyze blast radius when a layer fails.
- Write requirements for authentication, authorization, data, logging, and recovery.
- Design tests for bypassed controls, interrupted dependencies, and recovery.
- Assess residual risk, operational cost, and review triggers.

The roles, limits, and expirations in this lesson are illustrative conventions. They are not universal configurations or assurance levels.

## 2. Understanding "multiple layers" properly

A system may have a firewall, API checks, and database permissions. Those are three places with controls, but we must ask what they protect and how they might fail together.

For example:

- Edge request filtering can block certain policy-violating inputs or usage levels.
- API permission checks decide whether a subject may read a specific contract.
- Data permissions limit what the application identity can read or modify.
- Auditing supports identifying actions and responding.
- Recovery helps return data, permissions, and configuration to the right state.

One layer does not replace another layer's duty. Encryption at rest does not stop an API from decrypting and returning a contract to the wrong person.

### 2.1. Designing by protective functions

| Function | Objective | Example |
|---|---|---|
| Prevention | Block unauthorized actions | Authentication and object-level authorization |
| Containment | Reduce affected assets and permissions when a component fails | Worker identity only reads assigned files |
| Detection | Produce signals when behavior or state violates policy | Anomalous access events, misconfiguration detection |
| Response | Execute authorized actions to limit consequences | Disable exposed identity and stop jobs |
| Recovery | Restore data and proper operating capability | Restore from protected sources and verify permissions |

An alert after data has been downloaded does not undo the disclosure. It can help reduce continuation and support investigation. Requirements should express this value accurately.

### 2.2. Each layer needs an objective and scope

For a protective layer, we must know:

1. Which scenario or stage does it address?
2. Which information sources does it trust?
3. Which identity and permissions does it use?
4. Where could a subject bypass it?
5. If it stops working, which layers remain useful?
6. If it causes false denials, how are legitimate users handled?
7. Who monitors and verifies it?

A check only in the UI does not protect direct API calls. A data permission only on the primary store does not automatically protect exports or backups.

### 2.3. Multiple layers do not imply absolute independence

Controls often share common dependencies: identity services, operating systems, configurations, pipelines, or administrative permissions.

We must assess **independence with respect to the scenario under consideration**.

For example:

- Data controls can block a query that forgot an organization filter.
- However, if the same application identity can arbitrarily set its organization scope and read any data, that control may not contain a compromised application.
- A separate audit store can prevent runtime identities from altering evidence.
- However, if a shared admin account can delete both the application and the audit store, a common failure cause still exists.

Do not multiply failure probabilities together without evidence of independence. A single common misconfiguration can disable multiple layers simultaneously.

## 3. Starting from assets and scenarios

This lesson uses a multi-organization contract management portal. Users upload, view, or download documents within their granted scope. A worker generates previews. Administrators operate the system via privileged paths.

### 3.1. Assets to protect

| ID | Asset | Primary need |
|---|---|---|
| A-DD-01 | Contract contents and previews | Not read out of scope, not altered without authorization |
| A-DD-02 | Identities, sessions, and permissions | Right subject, right organization, revoked on time |
| A-DD-03 | Worker data and execution permissions | Do not turn one file into system-wide access |
| A-DD-04 | Access and change audit trails | Integrity, sufficient correlation, and restricted readers |
| A-DD-05 | Code, configuration, and release permissions | Only approved changes enter runtime environments |
| A-DD-06 | Recovery sources, keys, and required configs | Recover accurate data and accurate permissions |
| A-DD-07 | Service availability | Not exhausted by a single source consuming shared capacity |

### 3.2. Scenarios to address

| ID | Scenario | Consequences to limit |
|---|---|---|
| T-DD-01 | User password or session is stolen | Reading or altering documents using the victim's permissions |
| T-DD-02 | API lacks scope check on a read or download path | Cross-organization contract exposure |
| T-DD-03 | Processed file causes worker to execute out-of-task behavior | Reading additional data, using secrets, or moving to other components |
| T-DD-04 | Service identity is exposed or over-privileged | Impact beyond a single job or document set |
| T-DD-05 | Operational privilege alters or deletes data and evidence | Loss of investigation or recovery capability |
| T-DD-06 | Primary store, keys, or dependencies lose availability | Inability to serve or recover data |
| T-DD-07 | Unapproved release or configuration is deployed | Bypassing security checks in the application |

These are hypothetical design scenarios, not confirmed bugs in a real product.

### 3.3. Diagram of enforcement points

```mermaid
flowchart LR
    U["User"] --> E["Entry point and usage limits"]
    E --> API["API: authentication and object permissions"]
    I["Identity service"] --> API
    API --> M[("Metadata and data policies")]
    API --> Q[("Quarantine file area")]
    Q --> W["Least-privilege processing worker"]
    W --> O[("Content and preview store")]
    API --> O
    API --> L[("Protected audit store")]
    W --> L
    O --> B[("Recovery source")]
    M --> B
    K["Key management"] --> O
    K --> B
    D["Release control"] --> API
    D --> W
```

The diagram shows decision points; it does not assume every arrow already has appropriate protection mechanisms. Identities, permissions, data types, and failure behavior must be specified for each flow.

Exports, administrative paths, and detailed pipelines must be added to the model when they can affect assets in scope.

## 4. Designing layers along impact paths

### 4.1. Contract read path

A read path may require:

1. Protected transport channel and destination verification.
2. Verification of the subject's session or credentials.
3. Server-side permission check for action, document, and organization.
4. Mapping the request to the storage object via a trusted source.
5. Limiting data store permissions and decryption permissions.
6. Logging appropriate access events without copying contract contents into logs.
7. Detecting and handling signs that an identity is being misused.

Step 3 must not be skipped just because the request passed the entry point or uses a protected connection. A legitimate user can still request someone else's document.

Direct download links are also an access path. If the design allows links carrying download authority, evaluate who holds the link, its scope, expiration, and revocability. Do not assume it behaves like a path that always re-checks current permissions.

In this example, the selected confidential document download function must authenticate and check permissions on each download attempt, rather than relying solely on possessing a URL.

### 4.2. File processing path

A file can pass format checks and still trigger faults in the processing component. Therefore, analysis is needed after ingestion as well:

- New files stay in a quarantine area, not yet treated as publishable content.
- Content checks and processing policies run before state transition.
- Worker runs under a restricted identity with resource limits.
- Worker only receives data and permissions needed for the job.
- Outbound network access and secrets not serving the task are restricted.
- Results are bound to the right file and organization.
- Errors or timeouts do not automatically mark a file as safe.

These layers serve different duties. File inspection reduces some dangerous inputs; isolation and permission limits reduce consequences if inspection or the processor still fails.

### 4.3. Operations and recovery path

Administrative paths can affect multiple layers, so they must be included in the design:

- Administrative identities differ from runtime identities.
- Permission to modify the application does not inherently include permission to delete evidence and backups.
- Privilege changes are authenticated, scoped, and audited.
- Recovery sources are not just a copy vulnerable to the same deletion operation.
- Keys, reading tools, and permissions needed for recovery are managed in the same plan.
- After recovery, permissions, quarantine state, and data versions must be checked before reopening the service.

If the same administrative permission can destroy data, keys, and all recovery copies, having multiple replicas does not fully address scenario T-DD-05.

## 5. Failure analysis of each layer

### 5.1. When one layer is bypassed, which layers remain useful?

| Failed layer or assumption | Other layers that may help | Limits to state explicitly |
|---|---|---|
| Entry-point filter fails to block request | Authentication, object permissions, and business rules at service | Must not treat filter as sole permission decision point |
| Password is stolen | Scoped MFA, permission limits, and revocation | Does not automatically handle all cases of stolen valid sessions |
| API forgets organization condition in query | Data policy based on reliably provided scope | Not useful if application can arbitrarily change scope or bypass policy |
| File processor is exploited within a job | Isolation, permission, resource, and connection limits | Does not by default defend against host or isolation layer compromise |
| Runtime identity is exposed | Least data permissions, no admin rights, auditing, and revocation | Encryption does not hide data that this identity itself is allowed to decrypt |
| Primary store is deleted or corrupted | Suitable independent recovery source, keys, and procedures | Copies with same delete rights or same failure domain may be lost together |
| Pipeline is misused | Separate approvals, release admission controls, data permissions, and evidence | If signing source and admission target share control, multiple layers can fail together |

Each row is an assumption for design and verification. Not every listed control is independent merely because it resides on a different component.

### 5.2. Listing common dependencies

Record at a minimum:

| Dependency | Layers potentially affected | Questions to address |
|---|---|---|
| Identity service | Login, internal services, administration | If it fails or is misconfigured, how are permissions decided? |
| Configuration pipeline | API, worker, network, data policies | Could one change drop multiple controls together? |
| Platform admin rights | Application, stores, logs, backups | Who can affect multiple layers and through what process? |
| Key management | Primary store and recovery copies | Does losing or destroying a key render all copies unreadable? |
| Organization resolution source | API permissions, queries, and file store | Is it taken from unverified client-side data? |
| Host or execution environment | Co-located processes | Could a platform bug break assumed isolation? |

A redundant system can handle losing one machine, but if it shares the same misconfiguration, it does not solve common configuration errors. Describe accurately the types of incidents the design can withstand.

### 5.3. Example of "two layers" trusting the same wrong data

Suppose an API takes the organization ID directly from a client parameter, then:

- Uses that ID as the query filter.
- Uses the same ID as context for the data policy.

If the ID is not verified against identity and permissions, both layers can jointly return another organization's data.

Requirements must protect the scope-resolution source first. Only then can we evaluate which failure types the data policy can block.

To contain a compromised application as well, examine the actual permissions of the application identity and the scope-granting mechanism. A check inside the compromised process itself does not create an independent boundary against a subject controlling that process.

## 6. Specifying behavior when dependencies fail

Defense in depth can increase dependencies. Define how the system behaves when it lacks sufficient basis to allow an action.

| Condition | Behavior to specify in the example |
|---|---|
| Cannot verify identity or read permission | Do not return the document via a default-allow fallback |
| Permission service unavailable | Only use cached decisions if policy allows, with clear scope and max age |
| File checker errors or times out | File stays quarantined; do not treat as passed |
| Worker exceeds resource limits | Stop or isolate the job per design; do not affect other data |
| Cannot record mandatory evidence for privilege change | Do not confirm completion before approved recording mechanism succeeds |
| Cannot obtain required key | Do not fall back to plaintext or weaker channel to continue serving |
| Cannot determine valid permissions after recovery | Do not open access paths that risk returning wrong data |
| Unapproved release detected | Do not deploy just to avoid disruption, unless authorized emergency process applies |

### 6.1. Permission caching must be a bounded decision

If caching permission decisions is allowed, bind it to:

- Correct subject, organization, action, and object.
- Relevant policy version or security state.
- Trusted decision source.
- Creation time and maximum age.
- Reuse conditions and mandatory denial conditions.

In the example, the hypothetical organization only allows caching routine read permissions for up to 60 seconds; privilege changes require a current decision. This window must align with approved revocation requirements.

Caches must not take permissions from client-asserted fields. A dependency failure also does not make an expired cache entry valid.

### 6.2. Distinguishing fail-secure from uncontrolled disruption

Refusing actions when evidence is missing is necessary, yet capacity and operational plans must still be designed:

- Define retryable errors and retry limits.
- Return clear statuses without leaking out-of-scope data.
- Have alerts, recipients, and remediation plans.
- Maintain functions independent of the failed condition if they still meet requirements.
- Test the impact of dependency failures on legitimate users.

A system that always denies all requests due to insufficient capacity also fails to meet its committed availability objectives.

## 7. Illustrative security requirement set

The thresholds of 60 seconds, 60 seconds file processing, 256 MiB, 4 hours, and 15 minutes below belong to a hypothetical system profile. Teams must confirm suitability and feasibility before real-world use.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| DD-01 | Every private document path must authenticate the subject; administrative and bulk-export roles must satisfy MFA per policy | Direct API calls or file downloads do not bypass authentication; subjects missing conditions cannot use protected functions |
| DD-02 | APIs, jobs, and downloads must check permissions by document, organization, and action; permission revocation takes effect on new requests within at most 60 seconds | Swapping document or org IDs, passing URLs to other subjects, and using revoked permissions return no out-of-scope content |
| DD-03 | Data-access identities only hold needed permissions; organization scope must come from verified sources and not trust client parameters by default | Test out-of-scope access and missing query filters; document which error types data policies block and which privileges can bypass them |
| DD-04 | Files not passing processing policy must stay quarantined; check failures must not transition to publishable state | Test errors, timeouts, and non-compliant data; read, download, and downstream processing paths do not publish the file |
| DD-05 | A job-processing process may only read assigned inputs and write assigned outputs, and cannot claim rights for other jobs; example limits are 60 seconds and 256 MiB per process | In process-control tests, cannot read other files, obtain admin secrets, or delete logs/backups; exceeding limits is handled properly |
| DD-06 | Inter-component channels must protect data and verify destinations per approved protocols; worker outbound connections are restricted to needed services | Test unauthorized destinations and invalid credentials; no fallback to weaker channels |
| DD-07 | Document stores and recovery copies must be encrypted per policy; permission to read stored objects does not inherently include decryption permission | An identity with only stored-object read rights cannot decrypt; configurations and key permissions are reconciled |
| DD-08 | Protected access and security changes must emit correlated events; privilege-change or publication actions require protected durable records before confirming success | Acting identities cannot alter or delete evidence; recording failures do not produce false confirmations; logs exclude document contents or unnecessary secrets |
| DD-09 | Worker actions denied for accessing outside assigned assets must generate a response signal within 60 seconds of system event receipt | Simulate events, check timing, recipients, job ID, and response steps; not just an unmonitored log entry |
| DD-10 | Production only admits approved releases matching content digest and provenance per policy; runtime has no self-release permissions | Unapproved or altered artifacts are blocked; runtime identities cannot alter admission configs or release permissions |
| DD-11 | In the defined primary-store loss scenario, recover within 4 hours with at most 15 minutes of data loss per agreed business data point; permissions and quarantine state must be valid before reopening | Drills verify data, keys, reading tools, permissions, and quarantined files; do not use data-loss targets as an excuse to reopen revoked permissions |
| DD-12 | Routine operational permissions must not allow destroying all evidence and recovery sources simultaneously; destructive operations beyond scope require separate approval mechanisms | Test defined operational identities; verify delete rights, keys, backups, and evidence; document special privileges that can still impact multiple layers |

DD-05 carries a crucial condition: the job-granting mechanism must lie outside the self-modification authority of the constrained worker process. If the same compromised process can pull all jobs and grant itself broader rights, redesign it or explicitly document that the required containment scope is not met.

Resource limits must also match accepted document types. Documents that cannot be processed within the limit profile need an approved flow, not automatic quarantine bypass to finish.

DD-07 mainly protects against scenarios like obtaining stored copies outside application paths. It does not hide content from an identity currently authorized to request decryption. Permission scoping and response capabilities from DD-02, DD-03, and DD-09 remain necessary.

DD-12 does not claim nobody on the entire platform can destroy data. High-level privileges, the subjects controlling them, and remaining common-cause risks must be identified.

### 7.1. Assigning requirements to owners

Assignments may be structured as:

- Service team owns document permissions and publication states.
- Identity team owns authentication and revocation effectiveness.
- Processing team owns worker limits.
- Platform team owns networking, storage, and runtime permissions.
- Operations team owns auditing, alerting, and recovery.
- Risk owner coordinates risks and decisions within delegated authority.

A requirement with multiple dependencies still needs an accountable point of contact. Do not let teams each assume the missing piece belongs to someone else.

## 8. Tracing from threats to layers

| Scenario | Preventive or containment layers | Detection, response, or recovery | Limits to maintain |
|---|---|---|---|
| T-DD-01 | DD-01, DD-02, DD-03 | DD-08, revocation, and response process | Stolen valid sessions may still use rights until revoked |
| T-DD-02 | DD-02, DD-03 | DD-08 and data-scope assessment | Do not treat application-asserted scope as independent of the application |
| T-DD-03 | DD-04, DD-05, DD-06 | DD-08, DD-09, reprocess from safe source | Process-level containment assumptions must be stated; isolation-layer bugs are a separate scenario |
| T-DD-04 | DD-03, DD-05, DD-06, DD-07 as scoped | DD-08, DD-09, and identity revocation | Already-read data cannot be automatically recalled |
| T-DD-05 | DD-08, DD-12 | DD-11 and investigation | Shared admin privileges can still be a common failure cause |
| T-DD-06 | Designed capacity, redundancy, and key protection | DD-11 | Conclude only within tested incident scenarios and conditions |
| T-DD-07 | DD-10 plus data-permission limits | DD-08, DD-12, recovery | Signed or approved builds still need content and behavior verification |

The table does not replace detailed analysis. It helps spot areas with prevention only and no detection, alerts only without impact containment, or multiple layers relying on the same unverified source.

## 9. Verifying defense in depth

### 9.1. Testing under controlled failure scenarios

Verify that another layer remains valuable when a prior layer fails its duty. Tests are designed in a representative environment, using synthetic data and authorized scope.

A real exploit is not needed to test every consequence. One can simulate a process holding exact worker permissions, a stale permission decision, or a query missing a filter.

| Test | What is simulated | Expected outcome |
|---|---|---|
| Bypass edge filter in test environment and call API directly | Filter layer fails to block request | API still authenticates and checks document permissions |
| Use a valid session marked as revoked | Session was stolen or needs invalidation | New requests are denied within 60 seconds |
| Run query missing organization filter under service identity | Programming bug in query path | Data control blocks according to actually granted scope, if design claims to defend against this bug class |
| Try setting organization scope outside granted permissions | Context source may be abused | Cannot open permissions solely from parameters or process-altered context |
| Run out-of-task operations using a job's worker permissions | Worker process is controlled within assumed scope | Cannot read other files, obtain admin secrets, claim other jobs, or delete backups |
| Make file checker unavailable | Ingestion layer produces no result | File remains quarantined and is not published |
| Force job to exceed time or memory | Resource-exhausting input | Limits are enforced, other data is untouched, and clear processing status exists |
| Use runtime identity to modify or delete events | Compromised app attempts to hide actions | Protected evidence cannot be altered or deleted |
| Use backup-read-only permission to access data | Stored object obtained without decryption rights | Cannot decrypt contents |
| Interrupt permission service | Shared dependency unavailable | Caching and denial rules work properly; expired caches do not keep allowing |
| Fail mandatory evidence store | Loss of ability to prove protected action | Does not return success confirmation violating conditions |
| Delete primary store in a drill and recover | Data loss in defined scenario | Meets data, time, key, permission, and quarantine state before opening |
| Use routine operational rights to delete logs and all recovery sources | Subject attempts to break multiple layers | Lacks permission to independently complete the full defined destruction path |
| Submit unapproved artifact to deployment gate | Prior change controls bypassed | Independent admission layer per design still rejects |

Every test must record actual state, not just return codes. An operation may return an error yet still have published a file or modified data before the error occurred.

### 9.2. Defining the "compromised" assumption accurately

The phrase "compromised worker" is too broad without stating which permissions the subject holds.

Separate into:

- Controlling behavior within a single job process.
- Holding permissions of the OS account running the worker.
- Controlling the isolation environment or host.
- Holding platform admin or grant-issuing mechanism permissions.

A process-level test does not prove defense against a subject with host admin privileges. Conversely, it is valuable to prove a controlled process cannot inherently grab all contracts if execution boundaries hold.

Records must state the verified scope and unverified parts, avoiding extrapolating a narrow result into a conclusion for the entire architecture.

### 9.3. Testing combinations and common causes

After single failures, examine high-impact combinations:

- API omits organization filter and data scope also comes from the wrong source.
- Runtime identity is exposed and that same identity holds decryption rights across multiple organizations.
- Misconfigured pipeline simultaneously makes files public and disables auditing.
- An administrator can modify both backup policies and key-destruction permissions.
- Restoring an old copy alongside an old permission cache brings back revoked permissions.

There is no need to test every imaginable combination. Select by harm paths, consequences, and dependency points in the model, and document the scoping rationale.

### 9.4. Testing legitimate paths and operational capacity

Defense in depth must still meet approved requirements:

- Authorized users can read the right contracts.
- Valid documents process within the chosen resource profile.
- Revocation does not cause unintended side effects outside scope.
- Alerts have recipients and enough information to act.
- Dependency errors do not trigger retry loops that exhaust resources.
- Recovery does not omit keys, formats, configurations, or previews.

Latency, load, and resource measurements require specific test conditions. Merely adding layers and observing slower service does not tell whether the design meets availability requirements.

## 10. Illustrative architecture decision record

The example below describes a **task-scoped file processing isolation** decision pending verification. This is illustrative design data, not real deployment results:

```yaml
decisionId: DD-DEC-012
title: task-scoped-document-processing
decisionStatus: selected-for-verification

scope:
  operation: generate-document-preview
  primaryAsset: A-DD-01
  supportingAsset: A-DD-03
  threatReference: T-DD-03

failureModel:
  assumedCapability: "Subject controls behavior of a single job's processing process."
  notClaimedByThisDecision:
    - "Controlling the host or isolation layer."
    - "Compromising the task-grant issuing mechanism."

selectedLayers:
  - layer: quarantine-before-publication
    requirementReference: DD-04
  - layer: task-scoped-authority
    requirementReference: DD-05
  - layer: restricted-outbound-connectivity
    requirementReference: DD-06
  - layer: protected-audit-and-response
    requirementReferences:
      - DD-08
      - DD-09

authorityBoundary:
  grantIssuerOutsideWorkerAuthority: true
  workerCannotSelfAssignAnotherTask: true
  inputScope: assigned-document-version
  outputScope: assigned-preview-location
  administrationPermissions: none

resourceProfile:
  maxElapsedSeconds: 60
  maxProcessMemoryMiB: 256

commonDependencies:
  - execution-platform
  - task-grant-issuer
  - outbound-policy-enforcement
  - security-event-collection

verificationPlan:
  - TC-WORKER-READ-OTHER-DOCUMENT
  - TC-WORKER-SELF-ASSIGN-TASK
  - TC-WORKER-READ-ADMIN-SECRET
  - TC-WORKER-UNAPPROVED-OUTBOUND
  - TC-WORKER-RESOURCE-LIMIT
  - TC-WORKER-DENIAL-ALERT

responsibility:
  riskOwnerRole: document-service-business-owner
  controlOwnerRole: document-processing-owner

residualConcerns:
  - "Isolation platform or grant-issuer bugs require separate assessment."
  - "Safety of the output format still requires policy and testing."

reviewTriggers:
  - new-document-format
  - worker-runtime-change
  - task-authority-change
  - preview-delivery-change
```

This record is valuable because it states the chosen layers, required permissions, dependency points, and non-claims. A label like "sandboxed" does not provide such information.

Evidence must later bind to software versions, runtime configurations, grant policies, and environments. Identifiers in the plan do not prove tests were run or passed.

### 10.1. Bidirectional decision traceability

From T-DD-03, readers must be able to find DD-04, DD-05, DD-06, DD-08, DD-09, and related evidence.

From DD-05, readers must also find:

- Assets and consequences to limit.
- The controlled-process assumption.
- The grant-issuing mechanism outside the worker.
- Owners.
- Out-of-scope and resource-limit tests.
- Residual risk if the isolation platform fails.

Traceability prevents an architectural decision from becoming a deployed component where nobody knows which scenario it protects against.

## 11. Balancing depth, complexity, and assurance

### 11.1. Selecting layers by protective value

Each additional layer brings implementation, operational, update, and error-handling costs. Ask:

- Which impact path or consequence does it reduce?
- Does it add a meaningful permission boundary or evidence?
- Does it share dependencies and configuration flaws with existing layers?
- Do people have the capability to maintain it?
- Can failure behavior and correct outcomes be verified?
- What is the impact on latency, recoverability, and legitimate users?

Two filters with the same rule can help capacity or redundancy for certain failures, but do not create two independent layers against the same logic flaw.

Using different components is also insufficient if the same permission source, pipeline, and admin account can disable them all.

### 11.2. Strengthening controls vs. strengthening evidence

These two are related yet distinct:

- Adding task-scoped permissions is a control change.
- Attempting to read another file using worker permissions is gathering evidence.
- Separating backup deletion rights from deployment rights is a control change.
- Independent review and destructive-permission drills increase confidence in controls.

A multi-layered diagram does not create assurance without evidence. A long assessment report also does not add permission boundaries absent from the design.

Evidence depth should match consequences and uncertainty. Cross-organization contract exposure or destruction of all recovery sources may require design review, configuration checks, failure testing, and independent verification per policy.

### 11.3. Residual risk decisions

After verification, record:

- Which scenarios are prevented or contained.
- Which layers still share common dependencies.
- Which permission types or incidents can exceed protection scope.
- Acceptable revocation or recovery windows.
- Unexecuted tests.
- Authorized decision-maker, conditions, and expiration.

Do not use "multiple layers exist" to bypass unmet mandatory requirements. If an exception is needed, follow the requirement source and proper authority, with risks, scope, compensating measures, and expiration.

### 11.4. Monitoring across the development lifecycle

Review when:

- Adding APIs, download paths, exports, or ingestion sources.
- Changing organization and identity models.
- Adding formats or file-processor versions.
- Changing worker permissions or job-granting methods.
- Changing pipelines, platform administration, or signing sources.
- Changing where logs, keys, or recovery copies reside.
- Incidents, test results, or changes contradict assumptions.
- Changing recovery targets, data, or customer scope.

Teams can track the number of paths lacking verified authorization, identities with out-of-scope permissions, undecided common dependencies, and drill results.

The percentage of requirements with evidence reflects only identified requirements. It does not prove no bypass paths or unmodeled threats remain.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting tools instead of protective paths | Many components yet same vulnerabilities remain | Tie each layer to scenarios, permissions, and evidence |
| Believing internal network traversal equals trust | Compromised services go farther than expected | Verify identity and permissions at needed boundaries |
| Protecting only the entry point | APIs, jobs, or admin paths bypass controls | Cover every path touching assets |
| Using encryption instead of authorization | Application still returns data to wrong person | Maintain object permissions and limit identities |
| Letting application set all data scopes | Multiple layers trust the same wrong source | Protect scope-providing sources and bypass rights |
| Limiting worker while letting it self-grant broad rights | Isolation exists only on paper | Separate grant issuance and test out-of-scope actions |
| Letting checker failures pass files forward | Interrupted dependency becomes bypass path | Keep quarantine and clear handling procedures |
| Protecting logs with same business-edit rights | Subject can conceal actions | Separate permissions and protect recorded evidence |
| Backups share delete rights and unprotected keys | One incident destroys both data and recovery | Analyze destructive rights, keys, and failure domains |
| Opening immediately once data is restored | Stale permissions or quarantined files are wrongly published | Run security checks before reopening |
| Multiplying layer failure probabilities without basis | Produces unreliable low-risk conclusions | Analyze correlations and common causes |
| Adding layers without managing capacity or failures | Service becomes hard to operate and potentially unavailable | Set load, failure, recovery requirements, and accountable owners |

## 13. Applied exercise

A document portal has two filters at the entry point and protected internal connections. The team believes there are enough layers, so the file download API only checks that the user is logged in.

The worker uses the same identity as the API and can read the entire store. Operators have permission to deploy, edit logs, delete backups, and destroy keys. Both filters, the API, and storage policies are updated from one pipeline. Backups exist but have never been drilled.

Tasks:

1. Identify three threat scenarios and corresponding assets.
2. Point out two cases where layers share dependencies or fail together.
3. Write three requirements for read permissions, worker limits, and recovery.
4. Propose a test for when filters fail to block a request.
5. Propose a test using a process with worker permissions.
6. List residual risks to present to the authorized decision-maker.

### Self-check hints

- Scenarios can include reading another organization's contract, a controlled worker reading the entire store, and an operator destroying data along with evidence.
- Two filters sharing a pipeline or rules are not independent against faulty changes. Shared admin rights can disable logs and recovery.
- The API needs document and organization permissions, not just login. Test direct APIs and downloads with another subject.
- The worker needs job permissions from a source outside its self-escalation control, not just renaming an account while keeping full permissions.
- Protected connections support channel identity and data in transit, not proof that a user may read a contract.
- Recovery needs data, keys, tools, permissions, and pre-open checks, with approved scenarios and thresholds.
- When testing failed filters in a controlled environment, document authorization must still block out-of-scope requests.
- Worker tests must state simulated permissions; do not infer host-compromise resistance from a single-process test.
- High-level admin rights, shared pipelines, and key-destruction capabilities still need identification in risk decisions.

## 14. Lesson deliverables

For a specific system, learners need to produce:

1. Assets, threat scenarios, and trust boundaries.
2. Table of protective layers along impact paths.
3. List of common dependencies and each layer's limits.
4. Specific requirements for permissions, data, logging, error handling, and recovery.
5. Tests for single-layer failures and key combinations.
6. Decision records, evidence, owners, and residual risks.
7. Re-evaluation triggers after changes.

The result must answer: **which layer handles which scenario, what still protects the asset if that layer fails, which common dependencies could disable multiple layers together, and what evidence confirms the claimed protection boundaries**.
