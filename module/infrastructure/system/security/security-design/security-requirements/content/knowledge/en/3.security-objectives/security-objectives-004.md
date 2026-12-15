# Authenticity

## 1. What does Authenticity protect?

**Authenticity is the property that provides grounds to trust that an entity, message, or artifact is genuinely the object or source it claims to represent.** In software, the core questions are typically: "Which identity is this request genuinely bound to?", "Did this result come from an accepted source?", or "Is this the exact release artifact the system intends to use?".

For example, a learning platform receives results from an automated grading service. The message contains student ID, assignment ID, and score. Just because the JSON has a field `source: grading-service` or the request has an `X-Service-Name` header does not mean the sender has been verified. If the system immediately trusts these self-asserted values, another party can impersonate the service to submit scores.

The authenticity objective is to establish a trustworthy basis for the source and object being used. To become a security requirement, the objective must be concretized: which source is verified, for which data, in which context, which evidence is accepted, and what the system does when evidence is invalid.

In this lesson, the running example is a learning platform with logged-in users, instructors editing grades, and an automated grading service submitting results. Illustrative assumptions and numbers in the lesson serve only to explain how to specify requirements, not a universal configuration for every system.

## 2. Distinguishing easily confused concepts

| Concept | Key question | Example |
| --- | --- | --- |
| Authenticity | Is the object or source genuinely what it claims to be? | Is the grading result bound to the exact configured grading service? |
| Identity authentication | Which process verifies identity evidence? | The server checks credentials to establish the caller's principal. |
| Integrity | Has the data been altered contrary to protected conditions? | The score and assignment ID were not altered within the verified data scope. |
| Authorization | Is this principal allowed to perform this action on this resource? | The grading service may only submit results for assigned jobs in the right school. |
| Confidentiality | Who may know the data? | Eavesdroppers cannot read scores in transit. |
| Contextual freshness | Are the evidence or message still valid at the time of use? | An old result cannot be replayed to cause another side effect. |
| Accountability | Which principal and evidence can the action be linked to? | Audits store the verified identity and corresponding job ID. |

Authentication is a process that establishes a basis for identity authenticity within a given scope. Authenticity can also relate to data, connection endpoints, software packages, and backups, not just login screens.

Authenticity and integrity are often protected together. However, attention must be paid to **what is actually verified**. If evidence covers only the score value without covering the student ID or event type, parts outside that scope can be misused while verification still succeeds.

A message coming from the right source is also not necessarily permitted to cause every change. A valid grading service does not automatically have permission to edit grades for every school. Similarly, source-verified data can still be wrong in business terms due to a bug at the source; authenticity does not guarantee that the grade is accurate or that a user truly intended to perform the action.

## 3. What components does an authenticity assertion require?

A decision to use data can be analyzed using four components:

1. **Claim:** who or what the principal or message claims to be, where it comes from, or which object it represents.
2. **Evidence:** information enabling verification of that claim, such as credentials, cryptographic proof, or verified endpoint identity.
3. **Trust anchor and mapping:** the basis for knowing which source the evidence belongs to; for example, identity provider configuration or key-to-integrated-service mapping.
4. **Acceptance context:** which receiving system, action type, tenant, resource, and timeframe the evidence is permitted to be used for.

A **principal** is the entity recognized by the system to evaluate permissions, such as a user account or service identity. When evidence verification succeeds, the system establishes the corresponding principal; usernames or source names inside the request payload must not automatically replace that result.

Example:

```text
Claim:
The message is a result from grading service S for job J.

Evidence:
Message authentication evidence according to the agreed integration protocol.

Trust anchor:
Keys or credentials configured on the receiving side,
linked to service S and a specific integration scope.

Context:
Intended for this platform, grading-completed event type,
correct job J, assigned student and tenant,
within defined validity conditions.
```

If the system blindly accepts any public key attached by the sender and uses that key to trust the source, verification may only prove the message matches whichever key the sender chose. It does not prove the key belongs to an accepted service. Therefore, requirements must clarify how the relationship between evidence and identity is established and maintained.

## 4. Objects requiring authenticity in a system

| Object | Claim to verify | Consequence if falsely trusted |
| --- | --- | --- |
| Users and sessions | Which principal the request binds to, whether authentication context is still valid | An impersonator operates with another person's permissions. |
| API-calling services | Which technical identity is calling | An unaccepted application sends data or commands. |
| Servers or endpoints | Whether the connection peer is the intended service | Data or credentials are sent to an impostor endpoint. |
| Messages and events | Whether content binds to the right source and context | Fake results or swapped events enter business workflows. |
| Deployment packages and configs | Whether artifacts come from the right release source and approved version | Code or config created by an unauthorized source is deployed. |
| Backups | Whether the backup comes from the right source and dataset to restore | Restoring from fake data, wrong environment, or wrong point in time. |
| Audit trails | Which component generated the record and which action it links to | Hard to distinguish real evidence from self-asserted or injected data. |

Not every object uses the same verification mechanism. A user logging in does not prove a deployment package came from the right source; verifying a software package does not prove an API caller has permission to use data. Each requirement must specify the object and evidence scope.

## 5. Supporting mechanisms and their limits

### 5.1. User or service identity authentication

Login mechanisms and service credentials help the system establish identity based on accepted evidence. Requirements must state the identity source, validity conditions, mapping to principals, and behavior when checks fail.

Afterward, permissions for specific actions and resources must still be checked. A validly logged-in user may not be allowed to view another person's grades; a valid integrated service may only be allowed to operate within one tenant.

### 5.2. Transport channels with endpoint authentication

A properly established and verified channel can protect data over the transport leg and provide assurance regarding the corresponding endpoint. However, authenticating the server does not automatically authenticate the user sending requests. If TLS terminates at an intermediary component, clarify which identities and contexts are forwarded across subsequent hops.

Do not write "there is HTTPS so every request is genuine." Requirements must identify which endpoints are authenticated, on what basis, and what the application must still verify before accepting data.

### 5.3. MACs and digital signatures

A **MAC — Message Authentication Code —** is a message authentication code based on a shared secret. In a model where only legitimate parties hold the secret and the mechanism is used properly, it helps verify that the message was not altered outside protected conditions and was created by a party capable of using that secret.

An important limitation is that parties sharing the secret can generally all produce valid MACs. Thus, a MAC does not by itself distinguish which party among the secret-holding group created the message. Having many services share one secret can reduce the ability to identify a specific source.

**Digital signatures** use a signing key and a corresponding verification key. When the mechanism and check are performed properly, they provide evidence regarding the signed data and possession/use of the signing key. Conclusions about source identity still depend on which source the verification key is linked to, whether the key is still accepted, and whether the signing key was compromised or misused unintentionally.

A valid signature does not automatically prove a specific human directly approved an action. Establishing accountability requires additional key management, processes, and related evidence; it cannot be inferred solely from a `signature` field in a message.

### 5.4. Hashes without a trusted source anchor are insufficient

A hash value helps compare data against a reference value. If an attacker can modify both the file and the reference hash, matching values do not prove the file's origin.

Similarly, file names, email addresses, IP addresses, logos, or `source` fields can provide contextual clues but do not replace an appropriate source verification mechanism. Distinguish sender-asserted identifying data from identities that the receiver has grounds to accept.

## 6. From authenticity objectives to threat scenarios

For a platform receiving automated grading results, assets to protect are scores, relationships between scores and students/assignments, and evidence of updates. A high-level objective may be written:

> Only use grading results when there is verifiable basis that they originate from an accepted grading source and were created for the exact context the platform is processing.

To decompose this objective, examine assumptions that might fail:

| False assumption | Threat scenario | Obligation to specify |
| --- | --- | --- |
| The source name in JSON suffices to identify the sender | A party self-asserts the grading service name and submits fake scores | Verify evidence and map to a configured source. |
| Only the score value needs protection | Student ID or job ID is altered while the score stays unchanged | Cover all fields affecting message meaning and impact. |
| Messages from a valid source are always accepted | A valid-source result for another receiver, tenant, or job is reused | Check context and permissions against the target resource. |
| Valid evidence implies a fresh request | An old result is replayed or sent concurrently multiple times | Define time validity and maximum side effects of a single event. |
| Previously valid keys remain valid forever | Messages are verified with a revoked key | Manage state, validity, and updates of trust anchors. |
| Internal processing can drop source info | Background processes do not know where the result was verified | Preserve verification context or re-verify per design. |

Not all obligations are authenticity in the narrow sense. Threat modeling reveals properties that must work together: valid source, right data protection scope, valid permissions, and appropriate timing. Specifying only one of them can let the system accept a message with valid evidence that causes a wrong side effect.

## 7. End-to-end example: automated grading results

### 7.1. Defining the message and field semantics

Suppose an integrator sends an event with the illustrative structure:

```json
{
  "eventId": "event-demo-001",
  "eventType": "grading.completed",
  "sourceId": "grader-demo-a",
  "recipient": "learning-platform-demo",
  "schoolId": "school-demo-a",
  "jobId": "job-demo-101",
  "studentId": "student-demo-09",
  "assignmentId": "assignment-demo-04",
  "score": 8.5,
  "issuedAt": "2030-01-01T10:00:00Z"
}
```

Values are illustrative only, not real credentials. Authentication evidence is transmitted according to the agreed integration protocol; omitting it from the JSON above does not mean the message is accepted without verification.

The fields have distinct meanings:

- `sourceId` states the self-asserted source, which must be checked against the source established from evidence.
- `recipient` and `eventType` help constrain the intended receiving system and business meaning.
- `schoolId`, `jobId`, `studentId`, `assignmentId` define the scope of impacted resources.
- `score` is the business value to update.
- `eventId` and `issuedAt` support duplicate detection and time-validity rules.

For the design choice using message authentication evidence in this example, all of the fields above must lie within the protected scope. The receiver must also verify relationships among them, such as whether the job was actually assigned to that grading source and belongs to the right student, assignment, and school.

If a protected field contains an unauthorized value, source verification may succeed while the business decision must still deny it. There is no contradiction: a valid source can still send wrong content or exceed its granted scope.

### 7.2. Protecting the exact representation both parties understand

A protocol may protect the received byte sequence or a clearly defined canonical representation. What matters is that the creator and verifier agree on **the exact data fed into verification**.

If the verifier interprets a field differently from business processing, a gap can appear between "verified" and "used." Therefore, the specification must clarify field sets, formats, parsing rules, handling of duplicate fields or malformed structures, and how protocol versions are identified.

Do not simply write "sign the JSON" and let each component arbitrarily choose serialization or field stripping. Requirements must describe protection scope; protocol design must realize that scope consistently.

### 7.3. Valid source does not replace freshness and duplicate prevention

An old message may still carry valid authentication evidence. Accepting it multiple times can overwrite results or create repeated side effects. Two separate decisions are needed:

1. **Time window:** within what interval relative to issuance time a message is accepted.
2. **Resend rule:** whether the same event may cause business changes a second time.

Suppose the example's business rules choose the time condition:

```text
-60 seconds <= received_time - issuedAt <= 300 seconds
```

This allows up to 60 seconds of future skew and up to 300 seconds of message age, calculated against agreed timestamps. This is only an illustrative assumption; real values must fit clock skew, latency, and the system's retry mechanisms.

This window does not yet prevent a message from being replayed multiple times within the valid interval. You can further specify:

> For each pair of verified source and event ID, the system may apply the grade-update side effect at most once. Receiving the same event with the same content must not create duplicate side effects; the same ID with different content must be rejected and recorded for handling.

Uniqueness checking and updating must be designed so concurrent arrivals do not create duplicate side effects. Checking in one place and then updating without coordinated guarantees can let two executions both think the event has not yet been used.

Retention duration for replay-prevention state must also match how long messages can remain accepted, including across key rotations or state recovery. If replay-prevention state is lost while old messages remain valid, the control may fail to work as intended.

### 7.4. Acceptance decision flow

Obligations can be represented conceptually:

```mermaid
flowchart TD
    IN[Receive message] --> FORMAT{Valid format?}
    FORMAT -->|No| REJECT[Reject, do not update grade]
    FORMAT -->|Yes| SOURCE{Evidence and source accepted?}
    SOURCE -->|No| REJECT
    SOURCE -->|Yes| CONTEXT{Right recipient, event, and resource?}
    CONTEXT -->|No| REJECT
    CONTEXT -->|Yes| RIGHT{Source authorized for job?}
    RIGHT -->|No| REJECT
    RIGHT -->|Yes| FRESH{Within validity conditions?}
    FRESH -->|No| REJECT
    FRESH -->|Yes| APPLY[Coordinate duplicate check and apply once]
    APPLY --> AUDIT[Record outcome and verified source]
```

The diagram shows conditions that must be satisfied, not a complete transactional design. Technical sequencing and state storage still depend on architecture, yet no condition may be skipped nor may grades be updated before sufficient acceptance basis exists.

## 8. Writing sufficiently clear authenticity requirements

A useful template is:

> Before **[using data or performing an action]**, the system must verify **[claim about source or object]** using **[accepted evidence type]**, based on **[trust anchor]**, within **[context and validity conditions]**. If verification fails, the system must **[specific rejection behavior]**.

For users, a requirement can be:

> The grade-edit API must obtain the principal from server-verified authentication context. Editor parameters sent by the caller must not substitute for that identity. When no valid context exists, the API must reject the request before modifying grades.

Authorization requirements follow sequentially but should be separated clearly:

> An authenticated principal may edit grades only when holding valid permission for the class and school containing the target record.

Separating the two obligations enables independent verification: one requirement checks identity source, while the other checks resource permissions. Do not use a single phrase "logged in so allowed to edit" to cover both.

## 9. Linking objectives to requirements, architecture, and evidence

The following table illustrates part of a requirements catalog for the platform. Data scope and idempotency requirements collaborate with the authenticity objective while serving related security properties.

| ID | Illustrative requirement | Design responsibility | Verification evidence |
| --- | --- | --- | --- |
| SR-AUTHENTICITY-01 | The grading-result ingestion endpoint must verify source evidence per the integration protocol and map to a configured source before accepting updates. Unverified sources must be rejected without changing grades. | Ingestion component, trust relationship configuration, and service principal mapping. | Valid requests from accepted sources; requests with only self-asserted source names; invalid evidence or unconfigured sources. |
| SR-AUTHENTICITY-02 | Result message evidence must cover event ID, event type, source, recipient, tenant, job, student, assignment, score, and issuance time in the specified protocol representation. | Message creation, verification, and parsing must agree on the protected dataset. | Altering each field one by one without regenerating evidence; every altered message must be rejected prior to update. |
| SR-CONTEXT-01 | A verified source may only submit results for assigned jobs, matching the right student, assignment, and tenant; events intended for another receiving system must not be accepted. | Server-side job relationship and permission checks. | Valid evidence with wrong recipient, wrong job, or outside the source's assigned scope. |
| SR-REPLAY-01 | Per the example policy, messages must fall within the stated time window and each source–event ID pair may produce an update side effect at most once. | Time rules, receipt state storage, and coordinated side-effect application. | Boundary timestamps, resending the same event, and concurrent delivery of multiple copies. |
| SR-TRUST-01 | Revoked keys must not be used to accept new grading results after the revocation policy takes effect; if verification basis cannot be sufficiently determined, grades must not be updated. | Trust configuration lifecycle, cache validity, and failure behavior. | Messages created with revoked keys; testing missing verification basis under the design's failure model. |
| SR-AUDIT-01 | Processing outcomes must leave an audit trail linking verified source if present, event ID, job, timestamp, and acceptance or rejection reason; do not log raw keys, secrets, or access tokens. | Event-emitting components and access-controlled audit storage. | Inspecting processing branches; distinguishing self-asserted from verified sources; verifying secrets do not appear. |
| SR-RESTORE-01 | Before using a backup to restore, the process must verify source, environment identifier, recovery point, and integrity evidence per the specified mechanism. Unverified backups must not be opened for business use. | Backup process, evidence management, and pre-use checks before bringing restored data online. | Valid backups, tampered backups, wrong-environment backups, and backups from unaccepted sources. |

Requirement `SR-TRUST-01` also needs a concrete operational decision on when revocation policies take effect and permissible propagation latency in distributed architectures. Do not write "revoke immediately" and then use a cache with no validity limit. The chosen value must be documented and verified before accepting this requirement.

A single requirement may be realized across multiple components. For instance, the source is verified at the ingestion endpoint while data is updated in a background process. In that case, design must ensure the background process uses only verified results, preserves exact context, and opens no alternate grade-write path bypassing the obligations above.

## 10. Verifying authenticity through observable scenarios

### 10.1. Both valid acceptance and valid rejection must be tested

Testing only that a fake message is rejected is insufficient. A system rejecting everything would pass that check yet fail business functionality. Both valid sources in valid contexts and unaccepted cases must be tested.

| Scenario | What to observe |
| --- | --- |
| Configured source, valid evidence, and valid job | Result is applied per permissions, with an audit trail linked to the right source. |
| Modifying only the source name field without matching evidence | Grade is not updated; self-asserted name does not become a verified principal. |
| Modifying score, student, or tenant after creating evidence | Altered message is not accepted; target data is unaffected. |
| Valid evidence, but job belongs to another source | No update outside assigned scope. |
| Valid evidence, but wrong event type or recipient | Message is not used outside its defined context. |
| Message outside time window | Rejected per time policy; no business side effect created. |
| Resending an already-processed event | No duplicate side effect created; outcome matches specified resend rule. |
| Multiple copies of the same event arriving concurrently | No multiple applications merely due to parallel duplicate checks. |
| Key revoked per validity policy | New results using that key are not accepted. |
| Cannot sufficiently verify source | Grades are not updated; appropriate operational info generated without leaking secrets. |

An acceptance criterion can be described as follows:

```gherkin
Feature: Verify source and content of grading results

  Scenario: Score altered after creating authentication evidence
    Given a message for job J has valid evidence from source S
    And the original message has score 8.5
    When the sender changes score to 10.0 while keeping the original evidence
    Then the system rejects the message due to failed verification
    And the score of job J is not altered by that message
    And the audit trail does not record S as the verified source for this submission
```

In the last step, the system may still store the self-asserted source name in a field explicitly marked unverified, if audit design permits. What must be avoided is turning an unproven claim into seemingly trustworthy information in logs.

The description above is not yet an executable test suite. When implementing, the team needs test data, a way to generate valid evidence, state observation points, and check mechanisms without unintended side effects.

### 10.2. Choosing evidence aligned with requirements

Black-box testing shows observable behavior, yet certain aspects require inspecting design or configuration: where verification keys come from, which fields are covered, which processing paths might bypass checks, and how long trust caches remain valid.

Evidence types can complement one another:

- Integration tests covering acceptance, rejection, timing, and resend branches.
- Inspecting source configs, identity mappings, key statuses, and permission scopes.
- Design review of synchronous, asynchronous, and administrative paths.
- Drills for key revocation, verification-source outages, and related state recovery.

Having a log line saying "verify succeeded" is not sufficient proof. You need to know what was checked, on what basis, and how the result binds to the data actually used. A finite test suite also does not absolutely prove every fake message is rejected under all conditions.

## 11. Maintaining authenticity in the development lifecycle

### 11.1. Managing trust anchors and key changes

Authenticity depends on the lifecycle of evidence and trust configurations. Questions that must be answered include:

- Who may add a new identity source or integration?
- Who confirms a key or credential belongs to the right source?
- Within which tenants and job types is a source allowed to operate?
- Does key rotation have a transition overlap; until when is each key accepted?
- When key compromise is suspected, how do revocation and evaluation of previously received data operate?
- Within what limits are components holding stale state or caches updated?

Do not permanently hardcode an identity to one key while ignoring rotation needs. Nor accept new sources from self-asserted payload data without a trust-establishment process.

### 11.2. Do not equate authenticity with non-repudiation

**Non-repudiation** aims to maintain evidence to help handle cases where a party denies the origin or execution of an action. It relates to, but is not identical with, authenticity of a single processing event.

A message passing MAC verification may suffice for an integration relationship among secret-sharing parties, yet cannot reliably distinguish which of them created it. Digital signatures can support stronger source evidence in an appropriate model, though conclusions still depend on identity-to-key binding, key usage rights, timing, and evidence protection.

Therefore, the requirement "know the source to process an API" and the requirement "preserve evidence to handle later denial" must be described separately. Logging in or signing one message should not be treated as automatically fulfilling all requirements for proving human action.

### 11.3. Re-evaluating when architecture changes

Moving verification from an API to an intermediary gateway, adding queues, changing identity providers, or restoring from backups can all change source assumptions. The team must determine which context is forwarded, which component is authorized to assert prior verification, and which paths can still reach processing directly.

When incidents occur, also distinguish: fake messages without valid evidence; messages using compromised keys; valid-source messages that are wrong in business terms; and valid-source messages used out of context. Each case leads to different requirements and remediation actions.

## 12. Common confusions

| Confusion | Problem | Better way to specify |
| --- | --- | --- |
| "Having a source name is enough." | The name can be self-asserted by the sender. | Specify evidence, trust anchor, and principal mapping. |
| "Logged in means permitted." | Identity and resource permissions are two different obligations. | Check authorization after establishing identity. |
| "Hashes match so the file is from the right source." | Reference hashes can be altered alongside the file. | Identify a trusted source for reference values or artifact authentication mechanisms. |
| "Valid signature means all content is valid." | Signatures do not prove business truth or authorization to cause impact. | Check protected fields, resource relationships, and source permissions. |
| "Authentic messages cannot be replayed." | Old evidence may still be valid. | Specify time windows, event IDs, and maximum side effects on resend. |
| "Internal system so checks can be skipped." | Internal paths can receive sourceless data or be bypassed. | Clarify verification points, context propagation, and allowed write paths. |
| "If verification fails, process anyway to avoid disruption." | Turns control failures into opportunities to update fake data. | Specify behavior when evidence is insufficient for each sensitive function. |

## 13. Key takeaways

Authenticity provides grounds for the system to trust that an entity, source, or artifact is what it claims to be within a defined scope. To concretize this objective, clearly state **claim, evidence, trust anchor, protected data, and acceptance context**.

A valid source does not prove sufficient permissions, business correctness of data, or message freshness. Therefore, authenticity requirements must connect with authorization, integrity, time validity, duplicate-effect prevention, auditing, and appropriate recovery.

The starting question for specification is: **"Before using this object, on what basis does the system know the right source, which parts does evidence cover, and what must happen when verification fails?"** The answer must connect to design components and verification evidence across the development lifecycle.
