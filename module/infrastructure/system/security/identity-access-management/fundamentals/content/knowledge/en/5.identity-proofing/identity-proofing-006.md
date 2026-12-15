# Attribute Verification — Verifying Identity Attributes

## 1. Why Must Individual Attributes Be Verified?

A person successfully signs into an internal portal and updates their personal profile:

```json
{
  "displayName": "Nguyễn Minh An",
  "department": "Platform",
  "employmentStatus": "active",
  "requestedRole": "administrator"
}
```

The system knows the account just authenticated successfully. However, An entering `department` or `employmentStatus` on her own does not prove that information is true. `requestedRole` is only a request, not an approved entitlement. If the application uses these values directly to open administrative access, a user could grant themselves privileges just by editing their profile.

**Attribute verification is the process of evaluating evidence to determine whether a specific attribute is true of a specific subject, within a defined scope and at a given point in time.** In Vietnamese, it can be called "kiểm chứng thuộc tính". Using "verification" here helps distinguish this activity from authentication—verifying the party accessing an account.

A verified attribute always requires context:

- **Which attribute?** For example: employment status, department, or control over an email address.
- **Of whom?** Must bind to the exact person or entity the account represents.
- **True in what sense?** "Has a company-domain email" differs from "is currently an employee of the company".
- **Based on which source?** The source must be appropriate for the type of information being verified.
- **True as of when?** A relationship may have changed since the previous check.
- **Used for which decision?** An attribute sufficient for displaying a profile is not necessarily sufficient for granting privileges.

In IAM, attribute verification results serve as inputs to identity proofing, account provisioning, RBAC, ABAC, and permission lifecycle management. The process's value lies in downstream components knowing exactly which information is trustworthy and the limits of that trust.

## 2. Distinguishing Related Concepts

### 2.1. Valid Format Does Not Mean True in Fact

An email address may be syntactically valid yet not exist. An employee ID may have the right character length yet belong to someone else. A `department` field may come from an allowed dropdown list yet not reflect the sender's department.

| Activity | Question Addressed | Example | Limitation |
| --- | --- | --- | --- |
| Format checking | Does the value comply with the required structure? | Email has valid syntax | Does not prove mailbox control |
| Data normalization | Do systems represent the value consistently? | Mapping department code to internal standard code | Does not prove the user belongs to that department |
| Attribute verification | Is the attribute true for the right subject within the scope considered? | Cross-checking department from HR source | Does not automatically grant access permissions |
| Identity proofing | Is there sufficient basis to bind a person to the claimed identity? | Evaluating evidence and verifying participant | Does not guarantee all attributes remain true later |
| Authentication | Does the accessing party prove control over the account's authentication method? | Signing in with passkey or password and MFA | Does not automatically prove current employment relationship |
| Authorization | What is the subject allowed to do with the resource in the current context? | Allowing read access to project documents | Depends on policies and input data quality |

Format checking and normalization remain necessary, yet they do not replace verifying the provenance and content of attributes.

### 2.2. Passing One Attribute Does Not Pass the Whole Profile

Suppose the system verified that a user has access to the mailbox `an@example.com` at execution time. That result does not automatically confirm:

- The full name in the profile is that person's real-world identity.
- That person currently works for the organization appearing in the email domain.
- That person is a member of a specific project.
- That person holds administrative privileges.

Similarly, an HR system can confirm employment status yet not be an authoritative source for all project access permissions. A profile can have a self-asserted name, an email with verified control, and a cross-checked employee relationship. The three attributes must preserve three separate trust semantics.

Hence, a generic flag like `profileVerified=true` usually lacks enough information for access decisions. The system needs to know which attributes were verified, by what method, and whether they remain suitable for the intended use.

## 3. Common Attribute Groups in IAM

Not all attribute groups are verified the same way.

| Group | Example | Verification Basis Commonly Considered | What Requires Caution |
| --- | --- | --- | --- |
| Identifying attributes | Full name, details linked to identity record | Identity evidence and suitable reference sources | Matching names or similar data is insufficient to merge subjects |
| Contact attributes | Email address, phone number | Channel control check via appropriate workflow | Current control does not prove permanent ownership or real-world identity |
| Organizational affiliation | Employment status, department, contract type in internal systems | Source managing the corresponding relationship | Relationships can expire or change |
| Membership | Project member, business group | Membership management source and approvals for that scope | Membership in one project does not mean access across all projects |
| Roles and privileges | Admin role, deployment permission | Entitlement provisioning workflow and authoritative permission source | Roles are usually outcomes of policy or approval, not self-asserted info to trust immediately |
| Contextual attributes | Device posture, runtime environment | Telemetry source or appropriate attestation mechanism | Freshness matters; stale results may not reflect the current access attempt |

This list helps clarify who is responsible for each piece of information. It does not mean human identity verification processes apply verbatim to devices or workloads. For background services and automated tasks, suitable mechanisms are needed to verify software provenance, environment, and ownership relationships.

## 4. Authoritative Sources and Trust Scope

### 4.1. Defining Authority per Attribute

An authoritative source is a source entrusted by the organization to manage a type of data within a defined scope. Authority does not depend merely on whether data originates internally or externally.

For example, in the fictional enterprise Minh Sơn:

- The HR system manages employee employment status and departments.
- The project management system manages members of each project.
- The entitlement management system records approved roles.
- The email verification service records control checks on a mailbox.
- The personal profile form records user self-asserted info.

All five sources can be useful, yet their roles are not interchangeable. A record in a customer support system does not automatically become proof that a person is an employee. A project approver also does not inherently have authority to confirm every identity detail of a member.

### 4.2. Three Elements to Trust a Value

To use a value in IAM, consider simultaneously:

1. **Content authority:** is the source responsible for that attribute?
2. **Transmission authenticity and integrity:** did the data truly come from that source and remain protected from tampering?
3. **Subject and scope binding:** does the source record correspond to the right account, organization, and relationship under consideration?

A validly signed response only helps evaluate the issuer and integrity under the mechanism used. It does not automatically make the source authoritative for every attribute inside the response. Conversely, an authoritative source can still be misintegrated or contain erroneous data needing handling.

### 4.3. Do Not Count Copies as Independent Evidence

Suppose three applications all display An belonging to the Platform department, yet all three synchronize from one self-asserted form. This is not three independent confirmations; these are three copies of the same initial claim.

When consolidating data, preserve provenance. Keeping only the latest value while discarding the source can cause applications to accidentally promote self-asserted information into a trusted attribute for authorization.

## 5. Attribute Verification Workflow

### Step 1: Precisely Define What Needs to Be Known

Before collecting data, describe the business meaning of the attribute. For example:

> `employment.status = active` means organization A's HR source records an employee relationship currently in force for the linked subject.

This definition differs from "previously worked here", "has a directory entry", or "has a company email". Also define which relationship types are accepted if the organization has employees, contractors, and vendors.

Policy must specify accepted sources, freshness requirements, and handling when info cannot be fetched. These decisions should be established before the attribute enters access-granting rules.

### Step 2: Establish the Right Subject

The application needs to know whom the checked record belongs to. Prefer stable identifiers and controlled mapping relationships rather than matching records solely by name or email.

In federated architectures, subject identifiers must be interpreted alongside their issuer and corresponding scope. An identifier value from provider A does not automatically carry the same meaning as an identical value from provider B. When multiple organizations share a system, mappings must also preserve organizational boundaries.

If users must link additional accounts, the linking flow needs appropriate checks. Finding two matching emails is not enough to automatically conclude it is the same person.

### Step 3: Collect Evidence or Query the Source

The system fetches only the data needed for the attribute under consideration. Depending on context, this may use a source API, a verification result from a provider, validated documents, or a human-executed review process.

There is no need to copy the entire HR dossier to every application just so the app knows whether the user is still an employee. A clearly scoped result can suffice, provided the receiving system understands its provenance and meaning.

### Step 4: Check Source, Evidence, and Content

Checks depend on integration mechanisms, yet usually must answer:

- Did the response come from an accepted source?
- Is the result intended for the system or transaction being processed?
- Was the evidence altered, expired, or reused out of context?
- Does the attribute belong to the right subject and organization under consideration?
- Do the value's meaning and format match the internal model?
- Is there conflicting data or signs requiring review?

Technical validation of a token or callback must match the protocol in use. Never let the browser send `verified=true` and treat it as a result from a trusted source.

### Step 5: Conclude per Attribute

Outcomes do not have to be only "true" and "false". There may be insufficient evidence, a failing source, or stale information. The system must represent these situations rather than collapsing every unconfirmed case into a default value.

If a document only suffices to confirm one attribute, do not extend the conclusion to other attributes. If the HR source reports a terminated relationship, record that value with its proper semantics rather than merely keeping a historical "verified" flag.

### Step 6: Store Provenance and Hand Off to IAM Policies

The result is bound to the right subject along with its source and evaluation timestamp. The authorization component then decides whether the result meets requirements for the action being evaluated.

```mermaid
flowchart TD
    A[Request needs an attribute] --> B[Define semantics, source, and freshness]
    B --> C[Link right subject and organization]
    C --> D[Collect evidence or query source]
    D --> E[Check source, content, and scope]
    E --> F{Sufficient basis to conclude?}
    F -->|Insufficient| G[Mark undetermined or needs review]
    F -->|Sufficient| H[Record value and verification result]
    G --> I[Policy handles insufficiently trusted state]
    H --> J[Check freshness and authorization conditions]
    J --> K[Allow or deny specific action]
    H --> L[Monitor changes from source]
    L --> J
```

## 6. Data Model: Values Must Accompany Verification Status

An attribute record should separate the **business value** from the **verification status**. The internal example below illustrates modeling only, not a standard protocol format:

```json
{
  "subjectId": "usr_demo_0042",
  "organizationId": "org_demo_a",
  "attributeName": "employment.status",
  "value": "active",
  "verificationStatus": "verified",
  "source": {
    "systemId": "hr_demo_a",
    "recordReference": "person_demo_018"
  },
  "sourceEffectiveAt": "2026-05-20T00:00:00Z",
  "verifiedAt": "2026-05-20T08:30:00Z",
  "verificationPolicyId": "employee-status-check-v1",
  "transactionId": "attr_demo_0097"
}
```

Fields play distinct roles:

- `subjectId` and `organizationId` specify whom the attribute describes, within which organization.
- `attributeName` has defined semantics, avoiding vague names like `valid` or `trusted`.
- `value` is the conclusion regarding business content.
- `verificationStatus` describes the verification status of that conclusion.
- `source` indicates the cross-check basis and reference to the appropriate record; this reference also needs protection.
- `sourceEffectiveAt` denotes when the value took effect per the source in this example.
- `verifiedAt` is when the system successfully executed the check under the recorded policy.
- `verificationPolicyId` aids understanding of the conditions and method used.
- `transactionId` aids reconciliation of a processing run; it does not by itself replace transaction protection or anti-replay mechanisms.

If the system knows the expiration timestamp, it can store that information per the agreed model. If unknown, do not infer that the attribute has infinite validity. Storing provenance and history must balance against data protection needs and necessary retention periods.

### 6.1. An Illustrative Status Model

| Status | Meaning | What Should Not Be Inferred |
| --- | --- | --- |
| `self_asserted` | Self-declared by the user or sender | That the value was confirmed by an independent source |
| `pending` | Request is currently being checked | That permissions depending on the result can be granted immediately |
| `verified` | Satisfied the recorded verification policy | That every other policy accepts it, or that the value stays true forever |
| `stale` | Previous result is no longer fresh enough for the purpose under review | That the value is definitely wrong |
| `disputed` | Conflict exists requiring resolution | Arbitrarily picking one source to proceed |
| `unknown` | Insufficient basis to conclude yet | That the value defaults to true or false |

Status names may differ in real implementations. What must be preserved is the distinction in meaning and how policies use them.

### 6.2. "Verified" Does Not Mean "Eligible"

Both records below may have been verified successfully:

```text
employment.status = active       verificationStatus = verified
employment.status = terminated   verificationStatus = verified
```

The second record indicates the system checked and has basis to believe the employment relationship ended. It is not a failure of the verification process. When evaluating access reserved for active employees, policy must inspect both verification status and business value.

Similarly, "unable to query HR source" differs from "HR source confirms this person no longer works here". Both situations may lead to not permitting a sensitive action, yet their reasons and handling directions differ.

## 7. End-to-End Example: Accessing Project Documents

### 7.1. Business Requirements

An wants to read documents of project Phoenix in organization A. Illustrative policy requires:

1. Account authenticated per application requirements.
2. Active employee relationship per organization A's HR source.
3. Active project Phoenix membership per project management source.
4. Results meeting freshness and accepted-source requirements of the document-reading policy.

An self-declaring `department=Platform` does not substitute for Phoenix membership. Someone in the same department may still not belong to that project.

### 7.2. Retrieving Attributes for the Right Account

The application obtains the subject identifier from the server-verified authentication context, then uses internal mapping to look up source records. Never use an arbitrary `employeeId` sent by the browser as proof that the record belongs to the signed-in user.

The system obtains two results with separate provenance:

| Attribute | Value | Accountable Source | Scope |
| --- | --- | --- | --- |
| `employment.status` | `active` | Organization A HR source | An's employee relationship with organization A |
| `project.membership` | `active` | Project management source | Relationship between An and Phoenix in organization A |

Project membership must bind to the project identifier, not merely a shared `isProjectMember=true` flag across all projects.

### 7.3. Policy Evaluation

The pseudocode below illustrates the order of reasoning. Check functions represent server-side policy, not complete implementation code:

```text
evaluateReadProjectDocument(request, policy):
    subject = authenticatedSubjectFromServerContext(request)
    if subject is missing:
        return REQUIRE_AUTHENTICATION

    resource = loadRequestedDocumentOnServer(request)
    if resource is missing:
        return DENY

    employment = loadEmploymentAttribute(subject, resource.organizationId)
    membership = loadMembershipAttribute(subject, resource.projectId)

    for attribute in [employment, membership]:
        if attribute is missing:
            return REQUIRE_VERIFICATION
        if not boundToExpectedSubjectAndScope(attribute, subject, resource):
            return DENY
        if not acceptedSource(attribute, policy):
            return DENY
        if attribute.verificationStatus != "verified":
            return REQUIRE_VERIFICATION
        if not freshEnough(attribute, policy):
            return REQUIRE_REFRESH

    if employment.value != "active":
        return DENY
    if membership.value != "active":
        return DENY
    if not policyPermits(subject, "read", resource):
        return DENY

    return ALLOW
```

`REQUIRE_REFRESH` is not a branch that automatically allows access. The system must fetch fresh results and re-evaluate or handle per defined policy. A failed refresh must also never update `verifiedAt` as if verification succeeded.

### 7.4. Scope Limits of Results

An being allowed to read Phoenix documents does not mean An may edit documents, delete the project, or access other projects. Action permissions depend on resources, roles, relationships, and corresponding policies.

If administrative permissions require MFA, separate approval, or time-bound access, those conditions still must be checked. Attribute verification provides trustworthy inputs, while least privilege limits permissions granted from those inputs.

## 8. Freshness and Attribute Lifecycle

### 8.1. Check Time Differs from Effective Time

Suppose the HR source records An transferring departments effective at the start of the day. The application syncs in the afternoon. Distinguish when the change takes effect at the source, when the source updates, and when the application learns of the change.

A value freshly loaded from cache was not necessarily freshly verified against the origin source. Copying data across multiple systems must not strip away true check timestamps and sources.

### 8.2. No Single Expiration Fits All Attributes

Display name, project membership, and device posture change at different rates. Each intended use needs freshness requirements matched to the consequences of stale info.

Options can be combined:

- **Periodic sync:** simpler, though a lag window exists between syncs.
- **Change events:** source notifies updates so consumers invalidate stale data; must handle lost, duplicate, or out-of-order events.
- **Query at decision time:** reduces reliance on stale copies but increases reliance on source availability.
- **Supplemental reconciliation:** detects drift between source data and downstream copies.

These approaches can work together. Do not arbitrarily choose a uniform timeout just because the application has a default cache configuration.

### 8.3. Revocation Must Reach Where Permissions Are Held

When An leaves a project, updating the membership record does not guarantee existing access disappears immediately. Systems may still hold granted roles, decision caches, tokens carrying stale info, or sessions with precomputed permissions.

Lifecycle flows must define how changes propagate to these components. Depending on the model, this may require recomputing roles, invalidating caches, bounding token attribute lifetimes, or acting on related sessions per policy.

With RBAC, source attributes may be the basis for role assignment; when attributes change, role assignments must also be reviewed. With ABAC, policies can still make wrong decisions if evaluated against stale attributes.

## 9. Handling Conflicts, Missing Data, and Source Errors

### 9.1. When Two Sources Disagree

HR reports An in Platform, while the directory still shows Operations. First determine whether the two fields truly mean the same thing. One field might be official department, while the other is a contact group or unsynced value.

If they describe the same attribute, policy must designate the accountable source and discrepancy handling path. "Take the most recently updated value" is insufficient if the newer source lacks authority. A user editing their profile after a sync must also not overwrite an HR-managed attribute.

Unresolved cases need clear statuses, an accountable person, and decision trails. Do not merge values into whichever conclusion is most favorable for granting access.

### 9.2. When the Source Is Unreachable

Network errors or source outages leave the system lacking fresh info. This proves neither that the attribute is true nor that it is false.

Policy can distinguish actions:

- Public functions can keep working because they do not depend on that attribute.
- Actions restricted to project members need bounded handling of stale data per rules.
- New privilege grants may have to wait for sufficient confirmation basis.

If the organization has an emergency access mechanism, that mechanism must be separately defined with approvers, scope, duration, and auditing. Never silently treat source errors as successful verification outcomes.

### 9.3. When Users Need to Correct Information

A person may change names, transfer departments, or discover a mis-mapped record. Clarify which attributes are self-editable and which must be fixed at an authoritative source.

For attributes affecting permissions, proposed changes should remain separated from verified values until the appropriate workflow completes. Support paths must help fix inaccurate data without becoming a way to bypass verification through an arbitrary request.

## 10. Identity Federation, SSO, and OAuth/OIDC

In SSO architectures, applications may receive attributes from an identity provider instead of directly querying each source. This shifts part of the responsibility onto the issuer and the trust agreement between parties.

Receiving applications must understand:

- Is the issuer trusted for this attribute?
- Which internal subject does the identifier in the response map to?
- Is the attribute self-asserted by the user or verified?
- Did verification check channel control or a real-world event?
- When was data updated from the source, and how are changes propagated?
- Are organizational scope, purpose, and audience appropriate?

A value like `email_verified` must be understood under the issuing system's semantics and policy. Do not extrapolate it to "confirmed as employee" or "real-world identity proofed". Role or group attributes also need clear semantic contracts; the same group name across two organizations does not guarantee the same permissions.

OIDC can carry subject info and attributes via its mechanisms, yet a claim's presence alone does not reveal attribute verification quality. OAuth serves authorization flows as designed by the protocol; it does not automatically verify all user info. Using these protocols still requires policies on provenance and data usage.

When placing attributes in tokens, consider minimal data, readable audiences, and value staleness over the token's acceptance lifetime. Do not send full profiles or raw evidence just so the recipient knows one condition was satisfied.

## 11. Common Design Mistakes

| Mistake | Consequence | Appropriate Handling |
|---|---|---|
| Letting users edit attributes used to grant permissions | Users can elevate their own privileges | Separate self-declared info from managed, verified attributes |
| Checking only string syntax | Accepts structurally valid data for the wrong subject or false content | Verify source, subject binding, and semantics |
| Using a single `verified` flag for the whole account | Unknown which attributes were actually verified | Store results per attribute and policy |
| Treating every internal source as authoritative | Data from unsuitable sources enters authorization | Assign accountability per attribute and scope |
| Arbitrarily matching records by name or email | Attaches one person's attributes to another's account | Use controlled identifiers and linking workflows |
| Stripping provenance after syncing | Cannot distinguish self-asserted from verified data | Retain necessary source and timestamp info |
| Updating verification timestamp when query fails | Stale data looks freshly confirmed | Record success only when conditions are genuinely met |
| Treating `unknown` as `active` | Grants access lacking evidence | Define explicit handling branches for undetermined states |
| Checking only `verificationStatus=verified` | May accept values confirming a terminated relationship | Inspect verification status, business value, and scope |
| Updating only the attribute store without handling granted permissions | Old permissions remain active | Connect changes to roles, caches, tokens, and sessions per IAM model |

One notable case is confusing permission to edit info with authority to confirm info. Users may be permitted to propose a department change in a profile, yet should not be permitted to confirm their new department for authorization policies. Operators should likewise edit or approve only within their duty scope.

## 12. Data Protection and Auditing

Attribute verification requires sufficient evidence for the purpose, yet does not require every application to hold full source data.

For example, a document-reading app may only need results on employee relationship and project membership. It does not need copies of identity records, biometric data, or An's entire HR file.

Design choices to consider:

- Collect and transmit only attributes necessary for decisions.
- Separate raw evidence from verification results when architecture permits.
- Restrict read, edit, and confirmation permissions on attributes by duty.
- Protect data in transit and at rest; keep sensitive info out of error logs or unnecessary analytics tools.
- Maintain retention periods and deletion mechanisms matched to purpose and applicable requirements.
- Provide error-correction mechanisms and control who may perform edits.

Auditing must help answer:

1. Which attribute of which subject was used for the decision?
2. From which source and scope did the value originate?
3. Under which policy was it verified, and at what time?
4. Who or which service changed the value or verification status?
5. Why was an exception or manual decision accepted?
6. How did an attribute change lead to granting, changing, or revoking permissions?

Audit records must suffice for reconciliation without becoming an unbounded copy of sensitive data. Evidence references can also expose info if accessed arbitrarily, so they must be protected alongside evidence storage systems.

## 13. Monitoring Operational Quality

A high verification success rate is insufficient to conclude a process is healthy. It may reflect clean data sources, or overly permissive acceptance or ignored conflicts.

Useful indicators include:

- Rate of attributes having complete provenance and check timestamps.
- Rate of data already stale when requested for use.
- Latency from effective change at source until related permissions update.
- Conflict rates, subject mis-mappings, and cases needing review.
- Source query failures, retry counts, and recovery times.
- Reconciliation outcomes on confirmed mis-provisioning or false rejections.

Metrics should be aggregated in ways that minimize personal data. Distinguish source errors, integration errors, semantic errors, and policy errors: an API returning success does not prove data was used properly for IAM decisions.

## 14. Self-Check

### Scenario 1: Company Email Checked

An completed checking access control to a company email. Can `employment.status=active` be marked immediately?

**Suggested answer:** insufficient basis. Email control and employment relationship are two distinct attributes. An authoritative source for employment relationship, bound to the right subject, is required.

### Scenario 2: Three Apps with the Same Value

Three apps all record An in Platform, yet they synchronize from the same self-asserted form. Are those three independent pieces of evidence?

**Suggested answer:** no. They are three copies of the same claim. Inspect true provenance instead of counting how many places hold the value.

### Scenario 3: Verified Result Yet Relationship Ended

A trusted source confirms `project.membership=inactive`, with verification status `verified`. Is checking only `verified` status enough to allow reading project documents?

**Suggested answer:** no. Status states that the conclusion was verified; the business value indicates membership is no longer in force. Inspect both alongside subject, scope, and freshness.

### Scenario 4: Source Failing

The latest query failed, while the old value exceeded the freshness limit of the admin access policy. Can `verifiedAt` be updated to the current time to proceed?

**Suggested answer:** no. No new verification succeeded. Preserve accurate history and handle missing data per policy, or use a controlled exception workflow if one exists.

### Scenario 5: Attribute Store Updated

An left Phoenix and the attribute store received the update, yet the app still uses roles or tokens holding stale info. Has attribute verification finished solving the access problem?

**Suggested answer:** no. Accurate data must feed into the permission lifecycle. Places holding old decisions or permissions must be updated per system architecture.

## 15. Key Takeaways

Attribute verification verifies whether an attribute is true of the right subject within a defined scope and timeframe. A trustworthy value requires clear semantics, appropriate sources, accurate subject binding, and freshness info.

When using attributes in IAM, separate declarations from verified conclusions, separate business values from verification status, and separate verification from permission-granting decisions. Results realize their value only when connected to access policies, session management, provisioning, and revocation across the identity lifecycle.
