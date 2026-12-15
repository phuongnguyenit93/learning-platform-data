# Identity correlation

## 1. What problem does identity correlation solve?

In an organization, the same person can appear across multiple records: an HR profile, a directory account, a finance application account, an administrator account, and an account at a service provider. Usernames in each place may differ; emails may change; not every record shares the same employee ID.

**Identity correlation** is the process of determining whether records or accounts represent the same subject within a managed scope, and then storing that relationship along with the required evidence and context.

For example, an organization needs to know that HR profile `worker_882`, directory account `dir_53`, and application account `acct_584` all belong to internal identity `person_1042`. That way, when this person changes duties or leaves, the system can locate the exact accounts to handle.

Erroneous correlation can cause someone to receive another person's permissions, data, or recovery methods. Failing to correlate can also leave orphaned accounts behind during revocation. Therefore, identity correlation is part of the security boundary, not merely a data-cleanup operation.

After this lesson, you can model relationships between identities and accounts, evaluate the trustworthiness of attributes used for matching, handle ambiguous cases, and design an auditable link lifecycle.

## 2. Distinguishing related concepts

| Concept | Primary question | Example |
|---|---|---|
| Identity correlation | Which records represent the same subject? | Which person in the HR source owns this directory account? |
| Identity provisioning | Which accounts need to be created, updated, or deactivated? | Creating an application account for a new joiner |
| Account linking | Which methods or accounts are linked within a product? | Attaching federated sign-in to an existing local account |
| Identity merge | Should duplicate identity records be merged? | Merging two canonical profiles confirmed to represent the same person |
| Event correlation | Which events belong to the same session, request, or activity sequence? | Connecting a sign-in, pipeline run, and deployment |
| Authorization | What is the subject allowed to do on which resources? | Allowing viewing an invoice within an assigned scope |

These activities are related yet do not replace one another. Correlation can supply inputs to provisioning; it does not automatically authorize granting permissions. Account linking can use correlation results, yet still requires controls over the linking operation. Connecting two events sharing an IP address does not prove the same person performed them either.

One person can hold both a regular account and an administrative account. Correlation helps reveal that they relate to the same person, yet does not mean merging credentials, sessions, or permissions of the two accounts.

## 3. Identity and account model

### 3.1. Scoped canonical identity record

A governance system may create a canonical identity record to serve as a reference point for related accounts. This record should have a stable internal identifier.

"Canonical" here means the record chosen as the management point within a scope. It does not by itself prove that every attribute is accurate or that the identity was verified to the highest assurance level. Every attribute still requires an authoritative source and update history.

Scope can be an organization, a tenant, or an administrative domain. You should not assume a single identifier is needed for the same person across all customers and all services. Cross-scope linking must have an explicit purpose and authorization to execute.

### 3.2. One identity can relate to multiple accounts

```mermaid
flowchart TD
    P["Identity person_1042"] --> HR["HR profile worker_882"]
    P --> DIR["Directory account dir_53"]
    P --> APP["Invoicing account acct_584"]
    P --> ADM["Admin account admin_19"]
    ADM --> PRIV["Separate privileged permissions"]
    APP --> BIZ["Separate business permissions"]
```

The diagram depicts relationships only, not a requirement to sum all permissions onto the canonical identity. The admin account may still require separate authentication methods, sessions, and approval workflows even after being correlated to the same person.

Shared accounts are a different case. If multiple people use an `operations` account, that account cannot be attributed to one person and have all its actions treated as personal actions. Shared usage must be modeled and additional tracing context collected, or transitioned to appropriate individual access mechanisms.

### 3.3. Account keys must include source and scope

A value `12345` has no unique meaning without knowing which system it came from. Two providers or two tenants can use that same value for different subjects.

A source key can be modeled as:

```text
Source record key
= Registered source or connection instance
  + Tenant or domain scope
  + Object type
  + Object identifier within source
```

Concrete representation depends on the system. Preserve components as separate fields or cleanly structured rules, rather than arbitrary string concatenation that easily causes collisions.

Sources also have a lifecycle. If an organization replaces an HR system or reconnects a new tenant, old source labels should not be reused while ignoring that identifiers may have changed meaning.

### 3.4. Links require supporting evidence and effective times

A link useful for governance needs more than an `account_id → person_id` pair.

```json
{
  "correlation_id": "corr_731",
  "canonical_identity_id": "person_1042",
  "source_instance": "billing-production",
  "source_tenant": "company-a",
  "source_object_type": "human_account",
  "source_subject_id": "acct_584",
  "relationship": "represents",
  "correlation_status": "confirmed",
  "matching_method": "trusted_provisioning_reference",
  "evidence_ref": "provisioning_event_8821",
  "valid_from": "2026-11-01T02:00:00Z",
  "valid_until": null,
  "revision": 1
}
```

This is an illustrative model. `evidence_ref` points to protected evidence, not a place storing passwords or reusable tokens. `matching_method` helps distinguish links created from a trusted provisioning chain from manually confirmed links.

For personal accounts, rules must prevent the same source record from being simultaneously confirmed for two different people within overlapping effective periods. If business logic involves more complex relationships, model them explicitly rather than ignoring conflicts.

## 4. Choosing evidence for correlation

### 4.1. Equal attributes are not enough to conclude same identity

An attribute has correlation value only when it is clear:

- Who has permission to create or modify it?
- Is it unique within the scope under consideration?
- Is it stable over time?
- Can it be reused or reassigned?
- Was the data received from a verified source or self-declared by the user?
- Does the attribute describe a person, an employment contract, an account, or another relationship?

For example, a contract ID may change when a worker signs a new contract, even though the person did not change. Conversely, an employee ID may be reassigned if the source process allows it. A field name alone is not enough to conclude it is a permanent personal identifier.

### 4.2. Common categories of evidence

| Evidence | Potential correlation value | Conditions and limitations |
|---|---|---|
| Identifier from authoritative source | Supports deterministic matching within source scope | Must understand uniqueness, stability, and reassignment policy |
| Reference recorded during account provisioning | Ties target account to the identity that initiated it | Provisioning chain and response data must be trustworthy |
| Identifier from federated sign-in | Identifies subject within issuer's domain | Must verify evidence per protocol and trust scope |
| Proof of control over two accounts | Supports account-linking operation | Still must check policy permitting linking those two accounts |
| Email, phone number, username | Finds candidates for review | Can change, be shared, reused, or self-declared by users |
| Full name, unit, location | Supplements matching context | Easily collides and should not be the sole basis for automatic linking |

No single attribute works best for every environment. Choose evidence matching the management domain and the consequences of an erroneous decision.

### 4.3. Why is email an error-prone correlation key?

Email is convenient because it commonly exists across systems, yet it has many limitations:

- Users change names or switch domains.
- A mailbox is shared by multiple people.
- An old address is assigned to someone else.
- One person has multiple different addresses.
- An application lets users self-edit their profile email.
- Two independent tenants have records carrying the same address.

Email verification provides evidence of address control under the verification mechanism at that point in time. It does not automatically prove the person currently controlling the address is the historical account owner, nor does it prove that person is permitted to link to a privileged identity.

Do not automatically add an old account's permissions onto a new account merely because emails match. If email is used to locate candidates, the confirmation step must evaluate source, timing, and appropriate additional evidence.

### 4.4. Federated sign-in cases

With OIDC, the issuer and `sub` pair is critical information for identifying the subject in the context of a properly validated token. Do not merely read claims from an arbitrary token and use them as correlation evidence.

`sub` is also not necessarily identical across every client; some configurations use client-specific or client-group-specific identifiers. Connecting those identities requires an explicitly designed mapping or workflow, rather than assuming they must share the same value.

A reference passed to an application by a provisioning workflow can aid correlation, yet is trustworthy only if who may set the reference and its uniqueness scope are controlled. Do not treat a field named `externalId` across every system as a global key with identical semantics.

## 5. Two correlation approaches: deterministic and similarity-based

### 5.1. Deterministic correlation

Deterministic correlation uses explicit rules, such as a confirmed source mapping or an identity reference recorded during a trusted provisioning process.

For example, a lifecycle management system creates an application account for `person_1042`, receives the target account identifier, and stores the link during that same process. Subsequent synchronizations use the confirmed source account key to locate the right identity.

Deterministic rules can still be wrong if source data or the initial process was flawed. Therefore, conflict checks and protecting mapping-edit permissions are necessary; never treat matching strings as absolute proof.

### 5.2. Multi-attribute similarity correlation

When onboarding legacy systems lacking stable references, email, full name, unit, and other attributes can be used to find candidates. Techniques can be rule combinations or similarity scoring models.

Similarity scores should be interpreted strictly as designed. A score of `0.97` does not automatically mean a 97% probability of being right. Interpreting it as a probability requires appropriate evaluation and calibration.

In decisions affecting access rights, a high similarity result may still need confirmation. In particular, never use fuzzy name matching to automatically link administrative accounts or accounts with access to sensitive data.

### 5.3. Unknown is also a valid outcome

A correlation engine should not force every account to match a person. Outcomes can include:

| Illustrative outcome | Meaning | Action |
|---|---|---|
| `matched` | Sufficient evidence per policy to confirm | Save link, source, and evidence |
| `needs_review` | Candidates exist but certainty is insufficient | Route to responsible reviewer to verify |
| `unmatched` | No suitable candidate found | Check source and identity or account creation process |
| `conflict` | Multiple candidates or conflicting evidence | Do not auto-overwrite; resolve conflict |

Missing or empty attributes must not be treated as matches. Two records both lacking an employee ID is not evidence that they represent the same person.

## 6. Controlled correlation workflow

### Step 1: Define source and scope

Register data source, tenant, object type, and permissions of the ingestion connection. Accept attributes only for purposes where the source has established authority.

For example, a collaboration application can supply its own account identifiers, yet a department field that users self-edit in that app should not be treated as the authoritative HR department source.

### Step 2: Prepare data and preserve provenance

Normalize data according to defined rules while preserving source information and versions needed to explain decisions. Do not alter opaque identifiers or case-sensitive identifiers if the source does not permit it.

Emails, human names, and source codes can have different rules. Over-normalization can make two distinct records appear artificially identical.

### Step 3: Find candidates

Prioritize confirmed mappings and references with trusted sources. Weaker attributes can be used to expand candidate lists, not automatically become final decisions.

Restrict searches by administrative domain and subject type. Do not correlate a service account with an employee merely because they share a contact email.

### Step 4: Evaluate evidence and conflicts

Check effective periods, uniqueness, and contradictions. If an account is already attached to person A while a new sync proposes person B, determine the cause rather than silently moving the link.

Causes can include source errors, reassigned accounts, misconfigured tenant connections, or wrong historical mappings. Each cause requires different remediation.

### Step 5: Confirm and record link

Confirm only when policy conditions are met. Record method, evidence, timestamp, rule version, and approver if any.

Recording links must be protected against conflicting concurrent processing. A retried request must not create duplicate links or accidentally alter an already confirmed decision.

### Step 6: Apply downstream effects separately

If a link is used to synchronize status or propose permissions, those steps need separate policies and controls. Avoid designs where every newly linked account immediately receives the union of all existing permissions.

### Step 7: Monitor changes and reconcile

Monitor attribute changes, ownership changes, account closures, or data-source changes. A link accurate in the past does not guarantee every future status and permission decision is accurate.

The processing flow can be expressed conceptually as follows:

```text
Receive record from registered source
  → Check source, scope, and object type
  → Look up existing mappings and candidates
  → Check evidence, timing, and conflicts
  → Confirm / pending review / unmatched / conflict
  → Save decision trail
  → Execute separately approved lifecycle or permission workflow
```

## 7. False matches and missed matches

### 7.1. False match: erroneous linking

A false match occurs when two records belonging to different subjects are treated as the same identity.

For example, a former employee's email is assigned to a new hire. An email-only rule binds the new account to the old profile, pulling in permissions or historical data. Consequences can include wrongful access, erroneous account recovery, and misattributed audit logs.

With privileged access, false matches can cause major impact even when infrequent. High overall match accuracy is not enough to conclude risk is controlled.

### 7.2. Missed match: failing to find true links

A missed match occurs when records of the same subject fail to be recognized as related.

For example, a user changes email while an application account has not updated. Upon offboarding, the organization revokes only linked accounts and misses the old account. Another consequence is creating duplicate accounts, complicating permissions and business data.

Reducing false matches by requiring stronger evidence can increase the number of records needing review. A process is needed to handle those cases rather than leaving them unresolved.

### 7.3. Evaluating against verified data

Two metrics commonly used when a reliable reference dataset exists are:

```text
Precision = Number of correct links created / Total number of links created

Recall = Number of correct links found / Total number of true links to find
```

Suppose 120 true relationships are verified within the evaluation scope. The tool creates 100 links, of which 98 are correct and 2 are wrong. Precision is 98%; recall is about 81.7%. Those two wrong links still must be assessed based on the permissions and resources they could affect.

Reliable recall cannot be calculated without knowing enough true relationships in the measurement scope. Distinguish sample measurement results from system-wide conclusions, and do not exclude unresolved cases from reports just to make metrics look better.

Beyond rates, track conflict counts, unmatched accounts by risk level, resolution times, and decisions that had to be corrected.

## 8. Account linking must not become an account takeover path

A product may allow users to bind a local account to an external login. In that case, correlation and the linking operation sit on a sensitive access path.

The design must specify:

- Who is permitted to initiate linking?
- Has the user proven control of both the current account and the account to be linked per policy?
- Are the two accounts permitted to link within the same domain or tenant?
- Is the external identifier already bound to another account?
- Is the evidence fresh enough and protected against reuse outside the intended flow?
- How will the system handle permissions, credentials, and recovery after linking?

The linking flow must bind to the verified session, purpose, and target account; include protections against forged requests and replays suitable to the protocol. Do not merely accept a `target_user_id` from the client and write the relationship.

Proving control of two accounts also does not automatically prove linking is organizationally valid. One person may manage a personal account and a shared account, yet policy does not necessarily allow merging them or transferring permissions between them.

Unlinking also needs controls. The system must know which valid access methods the user retains and how the action impacts recovery, account status, and auditing.

## 9. Link lifecycle and correcting wrong decisions

### 9.1. Attribute changes do not necessarily change the subject

Changing name, email, or department should not cause the system to automatically create a new canonical identity if existing identifiers and evidence still confirm the same subject. Conversely, matching attributes are not enough to preserve a link if evidence shows the account was reassigned.

### 9.2. Leaving and returning

Someone may return to the organization under a new working relationship. Authoritative sources may confirm it is the same person, yet permissions from the previous employment should not be automatically restored merely because correlation recognized the old identity.

Separate the person record from individual working relationships, durations, and permissions arising from those relationships. Granting new permissions must go through the corresponding workflow.

### 9.3. Merging duplicate identities

If two canonical identities genuinely represent the same person, merging may be needed. Before proceeding, inspect accounts, data, permissions, tenant scope, and separation-of-duties constraints.

Merging should not mean summing all permissions from both records and deleting one record. Historical referential capability must be preserved and valid permissions explicitly decided. Historical events must remain explainable in the context at the time they occurred.

### 9.4. Unlinking erroneous links

When an erroneous link is discovered:

1. Block automatic changes that could continue propagating from that link.
2. Identify affected accounts, permissions, sessions, and data.
3. Re-verify the true subject and scope.
4. Remove or replace the link with versioning, preserving the trail of the old decision.
5. Revoke mis-granted permissions or access via mechanisms the system supports.
6. Check downstream records and workflows still holding the old mapping.
7. Fix the rule or source workflow that caused the error.

Deleting one mapping row does not automatically revoke permissions already replicated to other systems. Nor should you silently rewrite the actor of all historical logs; preserve correction evidence to distinguish original data from updated correlation conclusions.

## 10. Correlation with workload identities

Workloads also appear across multiple systems: application catalogs, runtime environments, service accounts, credential-issuing platforms, and target resources. Correlation helps determine which records represent the same workload or relate to it.

However, relationship types must be distinguished:

| Relationship | Meaning |
|---|---|
| Account representing workload | Service account used for a specific service |
| Instance is a run of workload | A container or job executing an application |
| Workload owning team | Team responsible for the service's operations and permissions |
| Task initiator | Individual or system that triggered a run |
| Workload acting on behalf of user | Has a delegation relationship within an access context |

These relationships are not synonymous with "the same identity." An engineer owning a service is not the workload itself; two service accounts sharing an owner do not automatically form one subject either.

Development and production identities typically need separate permission boundaries. They may belong to the same logical application in a governance catalog, yet permissions should not be merged or credentials accepted interchangeably merely because they correlate to the same application name.

Explicit relationship types support auditing without accidentally expanding permissions. When a person triggers a pipeline, logs can link that person to the job ID and executing workload while keeping principals distinct.

## 11. Example: correlating employees with invoicing application accounts

Suppose an organization manages canonical identity `person_1042`. The HR source has confirmed profile `worker_882`; provisioning created a directory account and an invoicing application account for this identity.

### 11.1. Account created through a new workflow

The workflow stores the target account identifier alongside a reference to the canonical identity and provisioning evidence. Subsequent synchronizations use the confirmed source key, avoiding guessing again by full name or email.

When the user's email changes, links remain intact if source and account identifiers stay unchanged. Attributes update according to their authoritative sources.

### 11.2. Onboarding a pre-existing account

The application still has a legacy account named `linh.n`, matching an HR profile's email without a provisioning reference. The tool places the account into a candidate list for review.

Responsible staff further check source data, history, and ownership evidence per workflow. If eligible, the link is confirmed with an explicit method. If the account is actually a shared account, it must be classified properly rather than assigned to one individual.

### 11.3. When conflicts occur

If two different source accounts both carry an ID expected to be unique, the system must not automatically pick the newest record and ignore the other. Determine whether the ID was mistyped, reused, or its uniqueness scope misunderstood.

While resolving, sensitive effects such as granting additional permissions or changing recovery accounts should be held per policy. Never use ambiguity as grounds to choose the subject with broader privileges.

### 11.4. Revocation upon offboarding

When a working relationship ends, the list of confirmed links helps identify accounts to handle. Still, check for unmatched accounts or related exceptions, and verify revocation at target systems.

Correlation supplies the relationships to coordinate lifecycle. It does not prove that account deactivation, session termination, or token revocation has completed.

## 12. Auditing, accountability, and data limits

Authority to create, edit, or confirm links can affect many accounts. That authority must be restricted and critical decisions logged, especially for privileged identities.

Useful trails include data source, record version, candidates, rules applied, referenced evidence, outcome, approver, and downstream impacts. For automated actions, record which configuration or rule version produced the decision.

Do not copy all personal attributes everywhere merely for matching convenience. Collect and share only data needed for the defined purpose; protect the mapping store because it can link one person's activities across many systems.

An audit report must also distinguish:

- "Account correlated to person A" from "person A directly performed every action."
- "Workload owned by team B" from "team B is the calling principal."
- "Events sharing a correlation ID" from "they represent the same identity."

Keeping these distinctions clear prevents over-interpreting correlated data.

## 13. Common mistakes

| Mistake | Consequence | Appropriate handling |
|---|---|---|
| Using email as a global key | Mis-linking when email changes, is shared, or is reassigned | Use scoped identifiers and appropriate evidence |
| Omitting issuer or tenant | Two identical identifiers treated as one | Preserve full source and scope of keys |
| Treating two empty values as matching | Multiple records missing data wrongly merged | Treat missing data as insufficient evidence |
| Auto-merging by fuzzy name similarity | Confusing people, especially with common names | Use to find candidates and verify further |
| Using user-editable fields as authoritative sources | Users control links and permissions | Classify sources, attributes, and edit permissions |
| Summing all permissions after correlation | Grants excess privileges or violates separation of duties | Separate identity linking from authorization decisions |
| Assuming owner is the workload itself | Wrong access model and accountability | Model explicitly typed relationships |
| Only deleting mapping when error found | Downstream permissions and data remain affected | Fix link alongside remediating resulting impacts |
| Not retaining decision history | Cannot explain why accounts were linked | Store evidence, timestamps, and versions |

## 14. Scenario self-check

**Scenario 1:** Two accounts in two tenants share the same `subject_id`. Can they be treated as the same identity?

No. Examine issuer, source, tenant, and identifier semantics. Identical values in two namespaces do not prove the same subject.

**Scenario 2:** An employee has a regular account and an admin account. After correlation confirms the same person, should permissions and sessions be shared?

Not automatically. Correlation represents the relationship to the same person; boundaries for credentials, sessions, and privileges must still be maintained per policy.

**Scenario 3:** A former employee's email is reassigned to a new hire. Current rules link by email and restore old permissions. What needs fixing?

Stop treating matching email as sufficient evidence, re-identify subjects from authoritative sources, and check timing and reassignment history. Then remediate the mis-granted permissions, not just the correlation record.

**Scenario 4:** A person returns to the company and is confirmed as the same prior identity. Should all old permissions be restored?

No. A new working relationship requires permissions approved for current duties. Recognizing the same person does not mean prior relationships and access needs remain valid.

**Scenario 5:** Two service accounts are owned by the same team and both contain the application name in their description. Is that enough evidence to treat them as the same workload?

Not enough. Check purpose, environment, issuance source, and execution relationships. They may serve two different duties or two different permission boundaries.

## 15. Key takeaways

- Identity correlation determines relationships between records and accounts within a specific governance scope.
- Correlation keys must include source and scope; names, emails, and standalone identifier values are usually insufficient.
- Provenance, attribute edit permissions, stability, and effective periods determine the value of evidence.
- False matches can cause wrongful access; missed matches can cause incomplete revocation.
- Ambiguous cases must go to review or remain unmatched, never forced into automatic outcomes.
- Correlation does not by itself grant permissions, replace permission checks, or prove revocation completed.
- Links require lifecycle management, evidence, and the ability to correct errors along with downstream impacts.
- For workloads, distinguish same-subject, ownership, execution, and delegation relationships to preserve IAM boundaries.
