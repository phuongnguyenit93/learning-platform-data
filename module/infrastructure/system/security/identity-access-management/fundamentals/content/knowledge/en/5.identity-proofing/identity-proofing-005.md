# Attribute Validation

## Lesson Objectives

In identity proofing, registrants provide many attributes such as full name, date of birth, address, employee ID, or affiliation with an organization. Plausible-looking data is not enough for the system to trust and use for enrollment. **Attribute validation** evaluates whether an attribute value is confirmed by an appropriate source, within what scope, and at what time.

After this lesson, you will be able to:

- Distinguish attribute checking from format checking and verifying the person registering.
- Select appropriate sources for each attribute type rather than trusting all data from the same place.
- Handle match, mismatch, inconclusive, and source query error outcomes.
- Record provenance, timestamps, and decision scope without copying unnecessary sensitive data.
- Use validated attributes in IAM while keeping authentication and authorization decisions separate.

## 1. Attributes, Values, and Claims

An **identity attribute** is a characteristic or piece of information associated with a subject in a context. For example:

- Full name and date of birth serve to distinguish human records.
- Contact address serves a specific business purpose.
- Employee ID and employment relationship status serve internal systems.
- Organization and department serve enterprise account management models.

Three components must be distinguished:

| Component | Example | Meaning |
|---|---|---|
| Attribute name | `employmentStatus` | What the system needs to know |
| Declared value | `ACTIVE` | What the registrant or a system says the attribute's value is |
| Acceptance basis | HR record authorized to provide data, checked at a specific time | Why the relying party can trust that value for a specific purpose |

A filled-in field only creates input data. When an applicant enters "currently an employee" on their own, that is a **claim about an attribute**, not a check result.

Attribute validation is the process of cross-checking or verifying that value using appropriate sources, evidence, and rules. The goal is to reach a well-founded conclusion: acceptable, mismatched, or insufficient information to conclude.

Not every attribute needs to be checked in the same way. A display name might be allowed as self-asserted; employee status used to open internal access requires a more trustworthy basis. The level of checking must tie to the usage purpose and consequences of erroneous acceptance.

## 2. Distinguishing Types of Checks

| Activity | Primary Question | Example | What Remains Unproven |
|---|---|---|---|
| Format check | Does the value follow the required type and structure? | Valid date per defined format | That the birth date actually belongs to the applicant |
| Normalization | By what rules can representations be compared? | Converting dates to a uniform representation | That two records definitely belong to the same person |
| Attribute validation | Is the value supported or confirmed by an appropriate source? | Cross-checking employee status with the HR system | That the person operating the session is the employee in the record |
| Evidence checking | Is the evidence used trustworthy? | Checking issuing source, integrity, and relevant content | That the person holding the evidence is the described subject |
| Verifying link to applicant | Is the applicant the person to whom the record or evidence refers? | Performing an appropriate verification step to bind the registrant to the claimed identity | That the subject is granted all permissions in the application |
| Authentication | Does the accessing party control the authenticator bound to the account? | Signing in with a registered passkey | That all real-world attributes of the account are true |
| Authorization | Is the subject allowed to perform this action? | Allowing read access to one's own HR profile | That this decision holds for all resources and all times |

Activities can be combined in one flow, but the meaning of results must stay clear. Evidence checking and attribute checking can also support each other: trustworthy evidence provides data to cross-check attributes; cross-checking appropriate sources helps evaluate evidence content.

### Example: Confirmed Email

An applicant enters an email address and opens a link sent to that mailbox. The system has basis to believe the actor controlled the mailbox at the time of checking.

This result does not automatically confirm full name, age, employment relationship, or authority to represent an organization. A mailbox with a company domain is also insufficient to conclude the account belongs to an active employee; the account could be for a contractor, shared, or not yet revoked on time.

Therefore, record strictly what was checked, such as "email control confirmed", instead of using a generic label like "identity verified".

## 3. Appropriate Sources Depend on Each Attribute

A source can be trustworthy for attribute A yet hold no authority to confirm attribute B.

### 3.1. Authoritative Source Within Business Scope

This is a source responsible for issuing or maintaining relevant information within a defined scope. For example, an organization's HR system can be the authoritative source for employee IDs, departments, and employment relationship status within that organization.

This does not mean the HR system has authority to confirm all other information. A contact address in an HR profile might simply be self-updated by the employee without independent verification.

### 3.2. Trusted Supplemental Source

A source can provide useful information without directly managing the original attribute. When using a supplemental source, know where the data came from, how it was checked, how often it updates, and whether it covers the service's user population.

Two supplemental sources copying data from the same origin system do not form two independent confirmations. If the origin data is wrong or stale, both may repeat that error.

### 3.3. Self-Asserted Information

Self-asserted information is useful for initiating record lookups or serving functions not needing high trust. However, do not turn it into a confirmed attribute simply because the user signed in or the field is stored in an internal database.

For example, a user entering the title "administrator" in a personal profile must not give rise to a system administrator role.

### 3.4. Attributes from an Identity Provider

In SSO or identity federation, applications can receive attributes from an identity provider. Both layers must be checked:

1. **Is the message valid?** Comes from a configured trusted issuer, intended for the appropriate recipient, and passes protocol checks.
2. **What trust semantics do the attributes carry?** Through what process did the issuer verify that content, and is it authorized by the organization as a source for that attribute?

A valid signature protects the issuing source and message integrity. A signature does not automatically guarantee all attributes inside were cross-checked against real-world sources, nor that values remain true after issuance.

## 4. Six Dimensions to Evaluate When Checking Attributes

### 4.1. Meaning and Scope

Two fields with the same name do not necessarily share the same meaning. `address` could be residential, mailing, or work address. `employeeStatus` could represent contract status, record status, or login capability.

Before cross-checking, determine the exact business meaning. A match on a field with the wrong meaning does not meet verification requirements.

### 4.2. Provenance and Authority

Which source is confirming the value? For which organization and scope is that source responsible for the attribute? Was data obtained directly, from a controlled replica, or from user-uploaded content?

Do not treat a screenshot of a page showing a result as equivalent to a direct response from the source system. Transmission channels and integrity checks affect result confidence.

### 4.3. Currency (Freshness)

Distinguish between:

- Time the application received or checked the data.
- Time the source updated the data.
- Time the value takes effect, if the attribute is time-bounded.

A successful query at 10:00 AM does not prove the record was updated at 10:00 AM. Someone starting work next week may already have an HR record yet not satisfy access conditions reserved for current employees.

No single refresh period fits every attribute. Date of birth changes less frequently than department; account status or employment relationship may need refreshing close to access decision time.

### 4.4. Match Quality and Data Quality

Match results must rely on defined rules rather than a feeling of "looks similar". Consider missing fields, input typos, accented names, multi-part names, or varying address formats.

Even an exact match is not necessarily enough if the attribute cannot distinguish subjects. Many people share the same full name and date of birth. Do not assume that combination of two fields is a unique identifier.

### 4.5. Linkage to the Right Application

A response confirming an attribute must belong to the exact application being processed. Bind requests and results to the registration application ID, reference subject, organization, and relevant check attempt.

Even after locating the right source record, the system still needs an appropriate step to verify the applicant is the person tied to that record. Checking data correctness and proving the registrant is the data's subject are two related yet distinct requirements.

### 4.6. Necessity for the Intended Purpose

Collect and check only attributes needed for the decision. If a service only needs to confirm a user belongs to an eligible organization, collecting home addresses or unrelated evidence copies can increase risk without improving decisions.

An appropriate design typically supplies the minimal required results or attributes to business applications while protecting raw data within a more restricted scope.

## 5. Attribute Validation Flow in Identity Proofing

```mermaid
flowchart TD
    A[Applicant provides attributes] --> B[Determine purpose and attributes to check]
    B --> C[Check data types and normalize per rules]
    C --> D[Select appropriate source per attribute]
    D --> E[Query or check via protected channel]
    E --> F[Check source, application binding, and currency]
    F --> G[Cross-check per policy]
    G --> H{Result}
    H -->|Match| I[Record result and acceptance scope]
    H -->|Mismatch| J[Supplement or review per process]
    H -->|Inconclusive| J
    H -->|Source unavailable| K[Wait or use defined fallback plan]
    I --> L[Continue remaining verification and enrollment steps]
```

### Step 1: Define Policy Before Comparing

For each attribute, policy must clarify:

- Intended usage and consequences of erroneous acceptance.
- Sources authorized to supply data and trust scope.
- How registration applications link to source records.
- Comparison rules, currency requirements, and missing-data handling.
- Conditions requiring human review or an alternative verification method.

Support staff should not decide cases ad hoc without criteria or assigned handling authority.

### Step 2: Controlled Input Validation and Normalization

Normalization reduces representation differences, but must not discard critical meaning.

| Data Type | Useful Handling | What to Avoid |
|---|---|---|
| Dates | Specify clear input formats and validate legitimate dates | Guessing day/month when representation is ambiguous |
| Full names | Support Unicode and comparison rules suited to user population | Stripping all diacritics or dropping name parts and concluding two people are one |
| Employee ID | Validate per issuing system spec and organizational scope | Dropping leading zeros or changing data types in ways that alter IDs |
| Addresses | Distinguish address types and normalize per chosen data structure | Treating any similar-looking spelling as the same residence |
| Emails | Validate structure and handle per policies of involved systems | Automatically removing dots or plus-tags for every provider |

If data before and after normalization must be kept for accountability, retention must still follow purpose and needed duration. Not every record needs raw inputs copied into logs.

### Step 3: Source Verification and Cross-Checking

The server executes or controls result retrieval. When integrating external services, verify the response source, integrity, and that the response belongs to the exact request sent.

Do not accept a browser-declared parameter like `attributeValidated=true` as proof of success. Also do not allow an applicant to arbitrarily pick a different source record by altering an ID in the request.

Comparison rules may differ by field. An ID issued by a source system usually requires exact comparison per specification; full names may need to handle representation variations. If fuzzy matching is used, thresholds, uncertainty handling, and appropriate controls are required. Similarity scores do not automatically become definitive proof that two records belong to the same person.

### Step 4: Record Results per Attribute

Results must be granular enough not to turn "some fields passed" into "entire identity passed". For instance, employment status may be confirmed by HR while contact address remains self-asserted.

The following illustrative statuses help preserve accurate meaning:

| Result | Interpretation | Common Next Action |
|---|---|---|
| `MATCH` | Value meets cross-checking rules within defined scope | Continue if other mandatory conditions are also met |
| `MISMATCH` | Discrepancy exists per rules and source in use | Request correction, supplement, or review per policy |
| `INCONCLUSIVE` | Data or distinguishing power is insufficient to conclude | Supplement basis or choose another suitable method |
| `SOURCE_UNAVAILABLE` | Unable to obtain trustworthy result from source | Wait, controlled retry, or use defined fallback plan |

These are illustrative status names, not a mandatory status set. Cases where the source has no record must also be interpreted per source coverage and response semantics. "Not found" does not automatically mean user info is fake.

### Step 5: Decide the Next Step

Cross-check results are inputs to proofing. If a mandatory attribute lacks sufficient basis, do not silently flip it to passed just to finish the flow.

The system can keep the application pending, request supplementation, or route to manual handling. A service permitting limited functionality before completion must clearly define that scope; source query failures must never open permissions that require successful check results.

## 6. Example: Checking Attributes in an Employee Portal

Suppose an internal portal needs to enroll new employees and uses an HR system as the source for employment relationships. The registrant enters name, employee ID, and contact email.

### 6.1. Identify the Exact Data Needed

| Attribute or Condition | Source/Checking Mechanism | Scope of Conclusion |
|---|---|---|
| Employee ID belongs to organization | HR system in corresponding organization | Record for that ID exists and links to a specific source record |
| Name per HR record | Cross-check against linked source record | Declared value matches HR data per comparison rules |
| Active employment relationship | Status and effective dates at HR source | Record meets employment conditions at evaluation time |
| Email control | Completing challenge sent to mailbox | Actor controlled the mailbox during the check |
| Department | Organization-designated HR source | Department per source data at relevant time |

An applicant knowing a valid employee ID does not prove the applicant is the person tied to that ID. If an enrollment invitation is pre-linked to the HR record, the system must protect the invitation and check that link—not merely trust an employee ID retyped in the UI.

### 6.2. Matching Yet Not Ready to Complete Enrollment

Name and employee ID match the source. However, the applicant has not completed verifying their link to the identity in the record, or has not registered an authenticator per policy.

The system should record that those attributes passed cross-checking and continue with remaining missing steps. Do not activate the account for normal use just because a cross-check service returned success.

### 6.3. Differing Name Representations

The HR source stores names with diacritics, while the applicant enters a name without diacritics. This could be an input difference, or it could cause misidentification if matched only approximately.

The system applies defined rules and uses appropriate additional basis. If distinguishing power is insufficient, the application needs supplementation or review. Do not modify the name in the HR source to make the result match.

### 6.4. Employee Prior to Start Date

The source has a valid record and employee ID, but employment takes effect next week. Depending on policy, that person may use certain onboarding preparation features while official internal permissions take effect only on the start date.

This shows that "attribute has a valid record" and "access-granting conditions are currently satisfied" are two distinct conclusions.

### 6.5. HR Source Outage

Being unable to query the source is an operational error, not a conclusion that the applicant declared false info. The application can wait for re-checking or move to a controlled fallback plan.

If the source is unavailable, do not automatically grant the `employee` role based on email domain. Fallback plans must maintain controls appropriate for the decision being made.

## 7. Modeling Results and Provenance

The example below uses dummy IDs and timestamps to illustrate result structure. The data is not a protocol format or mandatory standard.

```json
{
  "applicationId": "app_demo_57",
  "organizationId": "org_demo_3",
  "validationPolicyId": "employee-attributes-v1",
  "checks": [
    {
      "attribute": "employeeId",
      "result": "MATCH",
      "sourceId": "hr-system-demo",
      "sourceRecordReference": "hr_record_demo_21",
      "sourceUpdatedAt": "2026-01-15T07:00:00Z",
      "checkedAt": "2026-01-15T08:00:00Z"
    },
    {
      "attribute": "employmentStatus",
      "result": "MATCH",
      "sourceId": "hr-system-demo",
      "sourceRecordReference": "hr_record_demo_21",
      "effectiveFrom": "2026-01-10T00:00:00Z",
      "checkedAt": "2026-01-15T08:00:00Z"
    }
  ],
  "decision": "REQUIRED_ATTRIBUTES_VALIDATED",
  "correlationId": "corr_demo_62"
}
```

Design points to keep clear:

- `applicationId` binds the decision to the exact application; `organizationId` establishes organizational scope.
- `validationPolicyId` indicates which rule set evaluated the result.
- `sourceId` and reference IDs support source traceability; those IDs themselves still require access controls.
- `sourceUpdatedAt` differs from `checkedAt`. Store source update timestamps only if the source actually provides and defines their meaning.
- `effectiveFrom` illustrates an attribute with an effective timestamp; if an expiration timestamp exists, decisions must evaluate it too.
- The overall conclusion states only that mandatory attributes satisfied policy; it does not automatically confirm all other attributes or complete all identity proofing.

Applications do not necessarily have to copy all source values into results. One can store conclusions with protected references, or pass only minimal attributes needed by the recipient. Accountability and retention needs must be balanced against minimizing sensitive data.

## 8. Illustrative Decision Logic

The pseudocode below shows how to keep source errors, mismatches, and proofing progress separate. It is not complete implementation code.

```text
validateAttributes(application, policy):
    confirmRequestBelongsToRightApplicationAndOrg()
    results = []

    for each requiredAttribute in policy:
        source = selectAuthorizedSource(requiredAttribute)
        response = querySource(source, controlledReference)

        if not receivedTrustworthyResponse(response):
            recordResult(SOURCE_UNAVAILABLE)
            continueNextAttribute()

        if cannotBindToRightApplication(response):
            stopProcessingAndLogLinkageIncident()

        if insufficientDataOrFailsCurrency(response):
            recordResult(INCONCLUSIVE)
            continueNextAttribute()

        recordResult(crossCheckByRules(application, response, policy))

    if allRequiredAttributesPassed(results):
        return(ATTRIBUTES_VALIDATED)

    return(decideNextHandlingPerPolicy(results))
```

In real implementations, ensure result recording and step transitions do not break under retried requests or concurrency. Stale callbacks or results from another check attempt must not mistakenly apply to the current application.

Upon reaching `ATTRIBUTES_VALIDATED`, the enrollment flow must still evaluate remaining conditions such as verifying the applicant, binding authenticators, and activating the account per policy. This is not a direct signal to grant all business permissions.

## 9. Using Attributes After Enrollment

### 9.1. Attributes Have Lifecycles

A checked value can change. Employees transfer departments, change names, change addresses, or end employment. Systems need to know which attributes require event-driven updates, which require refreshing, and who is responsible for correcting origin sources.

When data is disputed or wrong, users need an appropriate resolution path. Editing a value in a downstream app does not guarantee other systems receive the right value if the designated origin source still holds stale data.

### 9.2. RBAC and ABAC

In RBAC, validated attributes can serve as inputs to suggest or assign roles per policy. In ABAC, attributes can be used directly as conditions for access decisions.

For instance, a user's department may help define the scope of readable documents. However, policy still needs to specify who may read which document types and when. `department=Finance` does not automatically mean the user may view all financial data.

Do not let users edit personal profile attributes and have the system automatically treat those values as trusted privilege sources. Attributes affecting privileges need controlled update sources and modification rights.

### 9.3. SSO, Tokens, and Sessions

Tokens or sessions may capture a snapshot of attributes at issuance time. If job status or permissions change later, that snapshot can be stale even while the token remains technically valid.

Designs must define how changes are handled: appropriate lifetimes, data refreshes, server-side re-evaluation, session revocation, or event-driven synchronization depending on architecture. For sensitive decisions, do not implicitly trust indefinitely an attribute placed in a session at enrollment time.

MFA increases confidence that the accessing party controls an appropriate authenticator. MFA does not automatically fix a wrong attribute or renew an expired employment relationship.

### 9.4. Workload Identities

For workload identities, attributes such as runtime environment, owning project, and operating subject also need trusted sources. Labels self-reported by a workload should not automatically grant special privileges.

Confirmation sources typically belong to provisioning systems, runtime platforms, or appropriate attestation mechanisms, rather than human evidence-collection workflows. The general principle holds: know who confirms the attribute, in what scope, and whether data is fresh enough to use.

## 10. Common Mistakes

| Mistake | Why It Is Dangerous | Appropriate Design Direction |
|---|---|---|
| Treating format checking as content confirmation | Fake data can still fit templates | Keep format check results separate from source cross-check results |
| Using one `verified` flag for all attributes | Recipients do not know which fields were checked or how | Store scope, source, and timestamps per attribute or clear check group |
| Trusting all fields from an SSO provider equally | Some fields may only be self-asserted | Identify semantics and process of each received attribute |
| Auto-merging accounts by name or email | Can attach wrong identity and permissions | Use controlled subject links and proper account-linking flows |
| Treating two copies of the same source as two independent confirmations | Does not reduce risk of origin source error | Track provenance and degree of source independence |
| Treating network errors as fake info | Falsely rejects users due to operational outages | Separate source errors from business cross-check outcomes |
| Treating record-not-found as proof of fraud | Source may lack coverage or lag synchronization | Evaluate coverage and provide supplement or review paths |
| Reading browser attributes to grant roles | Applicants can tamper with requests | Server retrieves or verifies data from authorized sources |
| Writing raw sensitive data into logs | Expands exposure surface | Log outcomes, reason codes, and minimal required references |
| Reusing a one-time result for all later decisions | Dynamic attributes may have changed | Manage effective windows and refresh policies |

## 11. Auditing, Data Protection, and Exception Handling

An attribute check decision needs enough trail to explain:

- Which attribute of which application and in which organization was checked.
- Which source and policy were used.
- Whether the result was match, mismatch, inconclusive, or unavailable.
- When the query happened, when the decision happened, and which person or service executed it.
- Any manual handling or exceptions, and who with authority approved them.

Passwords, OTPs, access tokens, evidence photos, or full responses containing personal data do not need to be placed in logs to meet this goal. Where evidence must be kept for processing, data must have read controls, integrity protection, and purpose-aligned retention periods.

Attribute lookup channels also need protection. If anyone can send a name or employee ID and receive detailed responses, the system can become an enumeration tool probing others' existence or details. Restrict queries by application, authorize callers, control request rates, and limit returned details.

For manual reviewers, evidence access and conclusion-editing rights must fit their duties. An exception requires a reason and audit trail—not just a direct database edit turning all fields to "passed". Exception-handling rights also do not implicitly include rights to grant business privileges.

## 12. Key Takeaways

- Attribute validation evaluates attribute values using sources and rules suited to the intended purpose.
- Valid formats, email control, and successful sign-ins do not automatically confirm full real-world identity.
- Trust depends on attribute semantics, provenance, currency, match quality, and binding to the right application.
- Mismatched, inconclusive, and source-unavailable results must be kept separate for proper handling.
- Validated attributes are inputs to identity proofing and IAM policies; they do not replace applicant verification, authentication, or authorization.
- Attributes have lifecycles. Current permissions must rely on data trustworthy and fresh enough for the decision being made.
