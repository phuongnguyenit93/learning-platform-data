# Designing an Account Registration Form

## 1. Scenario: Fast Registration While Respecting Privacy

A product team is building the **LearnSpace** online learning platform. Users may be adult learners, underage students, or parents/guardians creating and managing accounts for children. The team wants to design a new registration form to reduce drop-off during account creation while protecting personal data from the very first step.

The initial design required users to enter their full name, date of birth, gender, phone number, email, home address, school, parent's occupation, an ID document photo, and a password. A single checkbox stating "I agree to all terms and to receive communications from LearnSpace" was pre-checked. After clicking register, all fields were sent to analytics and CRM.

This design raises many questions: which fields are truly needed to create an account? Is the exact date of birth needed, or is determining an age group sufficient? Can marketing be a condition for opening an account? Can a child self-register, or is a guardian required in certain situations? Which systems receive the data, how long is it retained, and how can users exercise their rights?

**This exercise requires you to redesign the account registration form following Privacy by Design and data minimization.** You will analyze purposes, select fields, write transparent notices, separate choices by purpose, describe the data flow, and define pre-release tests.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this lesson belongs to the **Scenario Exercises** chapter. The exercise applies privacy protection principles across the entire data lifecycle: purpose limitation, collection minimization, transparency, controlled sharing, retention and deletion, data subject rights, and privacy impact assessment.

### Expected Outcomes

Upon completion, you will be able to:

- Decompose a registration form into specific processing purposes.
- Distinguish mandatory fields, optional fields, scenario-specific fields, and fields that should not be collected.
- Design concise, understandable notices and links to detailed information.
- Separate account creation conditions from analytics, marketing, or unnecessary purposes.
- Build appropriate flows for adult users, children, and guardians under applicable policies.
- Translate the UI design into request DTOs, API validation, storage, retention, and access controls.
- Write test cases to prove the form does not collect, send, or store data beyond approved purposes.

## 2. Project Profile and Assumptions to Clarify

### 2.1. Product Context

LearnSpace provides:

- Account creation and login;
- Course access;
- Learning progress and result storage;
- Account-related notifications;
- User and parent support;
- Aggregate feature quality analytics;
- Optional separate marketing activities if the user is eligible and makes an appropriate choice.

Users may belong to multiple age groups. Some features may have age restrictions, guardian requirements, or country-specific conditions. Therefore, the team must not assume a single age threshold for all functions.

### 2.2. Assumptions Used in This Exercise

The information below is strictly for exercise assumptions:

| Item | Assumption |
| --- | --- |
| Country/region | The product may be offered in multiple regions; regional rules must be identified before deployment |
| User groups | Adults, minors, and parents/guardians |
| Account creation purpose | Account authentication, delivering learning services, and managing progress |
| Contact channel | Email may suffice for the MVP; phone number is only needed if a specific SMS-based feature exists |
| Analytics | Aggregate and technical events can be used; personalized ad tracking is not needed by default |
| Marketing | A separate purpose, not required to deliver core learning functionality |
| Learning data | Created only when the user uses the service; does not necessarily need to be asked on the registration form |
| Vendors | Email delivery service and system observability tools exist; roles, data received, and retention must be verified |

**Important limitation:** this exercise does not make legal conclusions regarding age thresholds, legal bases for processing, or data retention periods for any country. In a real project, the Legal/Privacy owner must determine requirements by region, service type, user group, and processing activity. Example values must not be copied directly into legal configurations.

### 2.3. Stakeholders

| Role | Needs |
| --- | --- |
| Learner | Create an account quickly, understand what data is required and what it is used for |
| Parent/guardian | Support a child's account when required by the applicable process |
| Product Owner | Increase registration completion rates and provide a clear experience |
| Privacy/Legal | Define purposes, legal bases, transparency, choices, and rights |
| Developer | Build APIs, storage, and data controls faithful to the design |
| Security | Protect authentication, prevent abuse, and restrict access |
| Marketing/Analytics | Use data strictly within approved purposes and choices |
| Vendor owner | Oversee email providers, analytics, and subprocessors |

## 3. Step 1 — List Purposes Before Selecting Fields

Do not start with the question "what fields should the form have?" Start with **"What does the organization need to do, and which fields are genuinely needed to do it?"**

### 3.1. Purpose Table

| Purpose ID | Purpose | System Action | Minimum Data Potentially Needed |
| --- | --- | --- | --- |
| P-01 | Account creation and authentication | Create principal, verify contact channel | Email or a chosen login identifier; protected credential |
| P-02 | Deliver learning services | Attach progress and access rights to the account | Account ID; display name may be used depending on the feature |
| P-03 | Account support | Communicate and resolve issues | Contact channel and content proactively submitted by the user when needed |
| P-04 | Account security | Detect anomalous access, prevent abuse | Minimal technical events, timestamp, authentication outcome, and necessary risk signals |
| P-05 | Product analytics | Measure feature quality at an appropriate level | Event code, feature group, aggregated data or short-lived identifier if truly needed |
| P-06 | Marketing | Send promotional content based on valid choice | Contact channel and separate preference state |
| P-07 | Child/guardian workflows | Apply age conditions or guardian confirmation when needed | Outcome/age group or minimal evidence proportionate to risk |

Purposes P-05 and P-06 are not inherently conditions for P-01 or P-02. Do not use account creation as an excuse to collect data for every conceivable future purpose.

### 3.2. Verification Questions per Purpose

For each purpose, answer:

1. What is the concrete business outcome?
2. Can it be accomplished with less data?
3. Can it be handled after account creation instead of at the registration step?
4. Can groups/aggregated values be used instead of directly identifying data?
5. Who receives the data and do they have an independent purpose?
6. How is the user informed and given choices?
7. When is the data no longer needed, and where must it be deleted?

**Rule:** if a field cannot be tied to a valid, specific, and necessary purpose, do not put it on the form merely because it "might be useful later."

## 4. Step 2 — Classify Each Data Field

Review the initial form and decide which fields to keep, change, defer to another step, or remove.

### 4.1. Decision Matrix

| Initial Field | Proposed MVP Decision | Reason/Purpose | Conditions or Safeguards |
| --- | --- | --- | --- |
| Email | Keep if it is the chosen login method | Account creation and contact channel verification | Do not display publicly; verify via secure flow; restrict use for marketing |
| Password | Keep if the system uses password login | Authentication | Send only over TLS; store dedicated hash; do not log; support passkey/SSO where appropriate |
| Full name | Not mandatory by default | May be needed for display or specific workflows | Consider display name or collecting later |
| Full date of birth | Do not collect by default | Only needed if age conditions must be verified or a specific feature requires it | Consider age group/threshold result; verify proportionate to risk |
| Gender | Remove from registration form if there is no clear mandatory purpose | Not needed to create an account or deliver core courses | If a specific feature needs this data, assess separately and provide appropriate choices |
| Phone number | Optional or shown only when a feature requires SMS | May be used for verification or support if truly needed | Do not collect alongside email if one channel suffices; do not automatically use for advertising |
| Home address | Remove in online learning MVP | Not needed to create a learning account | Collect only in a dedicated workflow with purpose and notice |
| School | Optional | May be useful for specific classroom features | Allow entering later, use school/group code if appropriate |
| Parent's occupation | Remove | Unrelated to creating a learning account | Do not infer advertising purposes |
| ID document photo | Do not collect on standard form | High risk; consider only when a proportionate verification method truly requires it | Use a separate verification flow and restrict receiving/storing original evidence |
| Marketing choice | Keep as a separate, unchecked choice | Send promotional content if a basis and valid choice exist | Decouple from conditions of using the service |
| Analytics choice | Add only when the activity requires choice under applicable law/policy | Product measurement | Separate purposes, check state before emitting events |

### 4.2. Proposed Minimal Design

For the basic account creation flow of users eligible to self-register under applicable policy:

| Field | Mandatory? | Timing |
| --- | --- | --- |
| Email or supported login identifier | Yes, choose one appropriate method | Registration |
| Password or alternative authentication method | Based on login method | Registration/authentication |
| Privacy notice/terms acknowledgment per workflow | Display information and record necessary event per design | Before completion |
| Marketing opt-in choice | No | Can be selected separately, unchecked by default |
| Analytics choice per applicable rules | Not bundled into marketing | Before activating an activity that requires choice |

Display name, class, avatar, interests, or learning goals can be asked **after the account is created**, at the exact moment the user uses the feature that needs them. Deferring reduces data requested at the sensitive initial stage.

**This does not mean email is always mandatory.** A product may choose login via passkey, SSO, or another identifier. The goal is to collect one sufficient method with notice and controls, rather than collecting multiple channels by default.

## 5. Step 3 — Design Age and Guardian Flows

LearnSpace has underage users, so it is necessary to clearly define which features have age conditions, which thresholds apply by region, when a guardian is required, and what assurance level is appropriate.

### 5.1. Do Not Use a Single Checkbox for Every Scenario

A checkbox reading "I am at least 18 years old and agree to all terms" has the following issues:

- Users can misstate their age;
- The age threshold is not necessarily 18 for every feature or region;
- Age verification does not equate to identity verification;
- Age verification does not equate to guardian consent;
- A single choice cannot represent all processing purposes.

### 5.2. Illustrative Decision Flow

~~~mermaid
flowchart TD
    A[User starts registration] --> B[Brief info on user group and applicable conditions]
    B --> C{Is age assessment needed for this feature?}
    C -->|No| D[Continue appropriate registration flow]
    C -->|Yes| E[Select proportionate age assurance]
    E --> F{Is result sufficiently reliable?}
    F -->|Meets condition| G[Grant feature-specific access]
    F -->|Unclear| H[Alternative verification or support option]
    F -->|Does not meet| I[Appropriate safe/restricted experience]
    H --> J{Is guardian flow required by policy?}
    J -->|Yes| K[Dedicated flow for parent/guardian]
    J -->|No| I
    K --> L[Confirm authority and required scope]
    L --> M[Notify, record, and apply appropriate access]
~~~

This diagram illustrates product routing and does not prescribe legal ages or legal bases. The real flow must be based on country/region, feature, data categories, and applicable obligations. When sufficient evidence is lacking, do not allow restricted features by default; nor is it necessary to lock out all other safe content.

### 5.3. Collect Minimal Results

If the goal is solely to confirm an age threshold is met, the main system may only need a narrowly scoped result such as:

~~~json
{
  "claimType": "age_at_least",
  "minimumAgeProven": 16,
  "assuranceLevel": "verified",
  "audience": "learnspace",
  "expiresAt": "2026-12-01T00:00:00Z",
  "purpose": "restricted_feature_access"
}
~~~

This is an illustrative payload verified by a verification party, **not data for the client to populate itself**. The server must verify the issuer, signature/integrity, audience, expiration, and required constraints. The number in the example is not a default threshold. Do not ingest date of birth or ID photos into the profile table if a minimal result suffices for the purpose.

### 5.4. Parents/Guardians

When required by regulations or safety design, the guardian workflow must:

- State why a guardian is needed and which activities require confirmation;
- Determine authority at an appropriate level, not merely relying on an adult's self-declaration;
- Collect only the information needed to perform the confirmation step;
- Record the scope, timestamp, and version of information presented;
- Provide a way to withdraw or update status under applicable conditions;
- Not grant the guardian default access to view all of the child's private content.

**Guardian consent is a separate decision, not a side effect of age verification.** The basis for processing children's data and the guardian's role must be determined for each activity.

## 6. Step 4 — Write Clear and Timely Notices

A privacy-first form helps users understand before submitting data:

1. Who provides the service and what is the primary purpose of account creation?
2. Which fields are necessary to create and protect the account?
3. Which data may be collected later when using features?
4. Which vendors receive data and for what purpose?
5. Which analytics/marketing choices are separate?
6. How can users view, edit, request deletion, or exercise other rights?

### 6.1. Short Sample Copy on the Form

> **Create a LearnSpace Account**
>
> We use your login information to create and protect your account, deliver courses, and support you when needed. Additional details such as a display name or class may be requested later when you choose to use the corresponding feature.
>
> We share necessary data with operational vendors within a defined scope. You can review details on purposes, data categories, recipients, retention periods, and your rights in the **Privacy Notice**.

The above text is sample copy only. Before release, replace it with the actual legal entity/service provider name, data categories, vendors, purposes, and rights mechanisms supported by the system. Do not claim "data is only used to create the account" if the system also uses the data for multiple other purposes.

### 6.2. Copy Around Separate Choices

Example:

> [ ] **I want to receive emails about courses, events, and offers from LearnSpace.** I can change my choice later in account settings.

Choices must:

- Be unchecked by default when an opt-in is required;
- Use specific, understandable language;
- Not be bundled into account creation conditions;
- Not be ticked via an "Accept all" button without an appropriate way to choose individually;
- Record status and copy version when proof is needed;
- Provide a way to withdraw and stop future sends.

For analytics, specific activities and regional requirements must be identified. Do not copy the marketing checkbox text to analytics; the two purposes may have different bases and rules.

### 6.3. Layered Notices

| Layer | Content |
| --- | --- |
| Directly on form | Account purpose, mandatory fields, separate choices, and notice link |
| Full privacy notice | Data, purposes, applicable bases, recipients, retention, rights, and contact |
| Feature context | Additional notices when enabling location, photo upload, analytics, or account linking |
| Account settings | View and change choices, submit rights requests per workflow |

Do not force users to read an excessively long text block inside the form itself. However, the link to details must be easy to find, the content clear, and important information must not be hidden.

## 7. Step 5 — Form Design and UI States

### 7.1. Suggested Layout

~~~text
+--------------------------------------------------+
|                 Create Account                   |
| Create an account to continue learning on        |
| LearnSpace.                                      |
|                                                  |
| Login Email *                                    |
| [____________________________________________]   |
|                                                  |
| Password *                                       |
| [____________________________________________]   |
| Guidance on length and creating a secure         |
| password                                         |
|                                                  |
| [ ] I want to receive marketing emails (optional)|
|                                                  |
| Information about data processing and your       |
| rights is in the [Privacy Notice].               |
|                                                  |
|            [Create Account]                      |
|                                                  |
| Already have an account? Sign in                 |
+--------------------------------------------------+
~~~

Asterisks (*) indicate mandatory fields in this sample design. Login methods can be changed so a password is not needed; email and password must not be assumed as the only option. If an age check is needed before a feature, place that step in a separate flow with an explanation and appropriate options, rather than adding a date-of-birth field with no clear purpose to every form.

### 7.2. UI States to Design

| State | Behavior |
| --- | --- |
| Form opened | No registration data request sent yet; optional choices are unselected |
| Validation error | Display error to the user; do not log full submitted form data repeatedly |
| Submitting | Prevent unnecessary duplicate submissions; avoid exposing data in URLs |
| Account created | Confirm next step, e.g., email verification; do not disclose excessive information |
| Email already exists | Messaging that prevents account probing if risk and design require preventing account enumeration |
| Pending verification | Retain only needed state; verification token has an expiration and is excluded from analytics |
| Service error | Do not send raw form to error tracker; offer appropriate retry option |
| Choice withdrawn | Update status on server and stop corresponding flow per applicable rules |

### 7.3. Accessibility

- Properly bind labels to fields; do not use placeholders as the sole label.
- Report errors in text, associated with fields and announced to screen readers.
- Do not rely solely on color to indicate errors or consent states.
- Logical keyboard navigation and focus order.
- Explain password and verification requirements in clear language.
- Do not create countdown timers that pressure users into sharing unnecessary data.
- Provide an appropriate experience on mobile devices and weak connections.

## 8. Step 6 — Translate Design into Request and Data Models

A UI with few fields paired with an API that accepts a large entity can lead to mass assignment or unintended data collection. The API contract must enforce a strict allowlist.

### 8.1. Minimal Request DTO

JSON example:

~~~json
{
  "email": "learner@example.test",
  "password": "example-password-not-for-production",
  "marketingEmail": false,
  "privacyNoticeVersion": "notice-v3"
}
~~~

This is an illustrative fixture; do not use sample passwords in production or real test data. If users choose passkey/SSO, the request and credential model will differ. Do not include `role`, `tenantId`, `ageVerified`, `accountStatus`, or privilege-control fields in client-controlled payloads.

### 8.2. Java/Spring Boot Example

~~~java
public record RegistrationRequest(
    @NotBlank @Email String email,
    @NotBlank @Size(min = 12, max = 128) String password,
    boolean marketingEmail,
    @NotBlank String privacyNoticeVersion
) {}

public record RegistrationResponse(
    String accountRef,
    String nextStep
) {}

@RestController
@RequestMapping("/api/registration")
public class RegistrationController {
    private final RegistrationService registrationService;

    public RegistrationController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @PostMapping
    public ResponseEntity<RegistrationResponse> register(
        @Valid @RequestBody RegistrationRequest request
    ) {
        RegistrationResponse result = registrationService.register(request);
        return ResponseEntity.accepted().body(result);
    }
}
~~~

This code illustrates the ingestion contract, not a full implementation. A production system must verify the published notice version, validate marketing choices under approved mechanisms, prevent abuse, verify email, securely manage credentials, enforce rate limits, and handle retries/idempotency.

**Note on the marketing checkbox:** a `false` or `true` value does not by itself prove a valid choice was made. If proof of choice is required, record an event with timestamp, copy version, channel, status, source, and withdrawal history as required; avoid recording raw IP/device details if not needed for evidentiary purposes.

### 8.3. Store Choice State Separately from Account Profile

A conceptual model:

| Record | Key Fields | Purpose |
| --- | --- | --- |
| Account | accountRef, loginIdentifier, credentialVerifier, createdAt, status | Account operations |
| PrivacyChoice | accountRef, purposeCode, choice, noticeVersion, recordedAt, source | Purpose-based choice management |
| VerificationState | accountRef or sessionRef, claimType, assurance, expiry, issuerRef | Scoped verification results |
| AuditEvent | actorRef, actionCode, resourceRef, outcome, occurredAt | Operational accountability with restricted access |

There is no need to copy checkbox text, emails, or verification evidence into every table. Separate read/write permissions and retention by purpose. An "age verified" state should not become a permanent flag reused across every feature.

### 8.4. Example of Handling Marketing Choice

~~~java
public void recordMarketingChoice(
    String accountRef,
    boolean optedIn,
    String noticeVersion,
    Instant recordedAt
) {
    // Record strictly for the marketing purpose.
    // Do not extrapolate this choice to analytics or other sharing.
    choiceRepository.append(
        accountRef,
        "MARKETING_EMAIL",
        optedIn,
        noticeVersion,
        recordedAt
    );
}
~~~

This example illustrates the historical event idea; a real project needs a trusted time source, actor, withdrawal mechanism, validity checks, and access controls. If someone changes their mind multiple times, history is needed to determine the current state and prove requests were honored.

## 9. Step 7 — Define Sharing and Logging at Registration

### 9.1. Data Flow from Form

~~~mermaid
flowchart LR
    U[User] --> F[Registration Form]
    F --> API[Registration API]
    API --> V[Validation + Abuse Protection]
    V --> S[Registration Service]
    S --> DB[(Account Store)]
    S --> C[Privacy Choice Store]
    S --> E[Minimal verification event]
    E --> M[Email Service]
    API -.-> A[Security Audit]
    S -.-> O[Operational Metrics]
    S -.-> X[Conditional Analytics]
~~~

Each path must answer: which fields are sent, why, who receives them, whether they are stored, and for how long. Do not send the entire registration request to analytics merely to count button clicks.

### 9.2. Purpose-Scoped Payloads

| Destination | Fields Potentially Needed | Fields That Should Not Be Sent by Default |
| --- | --- | --- |
| Account Service | Login identifier, securely handled credential input | Home address, gender, parent's occupation if unnecessary |
| Email Provider | Destination email, notification type, token in an appropriate secure mechanism | Full form content, date of birth, learning information |
| Analytics | Registration started/completed, purpose code, minimal experience version | Email, password, token, form content, date of birth |
| Security Audit | Event code, actor/account reference, outcome, timestamp | Raw request body or secrets |
| Marketing Platform | Contact channel and valid marketing choice state | All registrants lacking an appropriate choice |

Do not assume vendors do not store metadata. Inspect SDKs, APIs, retry queues, recipient logs, subprocessors, and contractual retention. An email endpoint may receive both the destination address and notification body; define minimal content rather than dumping all profile fields into emails.

## 10. Step 8 — Define Data Retention and Deletion

The registration form starts a data lifecycle, not an excuse to retain all information indefinitely.

| Data Category | Purpose | Retention Question | Control Points |
| --- | --- | --- | --- |
| Login identifier | Login and account management | When does the account close and when is the data no longer needed? | Lock access, delete/mask per policy, handle requests |
| Credential verifier | Authentication | When must it be invalidated or deleted? | Never store plaintext passwords; handle credentials on account closure |
| Privacy choice history | Prove and honor choices | How long must proof be retained under the applicable basis? | Restrict access, avoid retaining extraneous content |
| Verification result | Conditional feature access | When does the claim expire? | TTL, audience, purpose, and refresh workflow |
| Email notification log | Send and troubleshoot notifications | How long must metadata exist? | Do not store tokens or unnecessary body content |
| Analytics event | Quality measurement | When must it be aggregated or deleted? | Separate identifiers, restrict linkage and access |
| Security event | Account protection | Retention limit per security purpose and obligations | Minimal schema, access audit, and TTL |

Do not arbitrarily assign 30, 90, or 365 days to all data. Periods must be approved based on purpose, regulations, risks, and enforceability. Data in caches, event queues, analytics, backups, and vendors must be included in the deletion map.

### 10.1. Upon Account Closure

A workflow may include:

1. Verify the request and an authorized requester.
2. Identify account data, replicas, and recipients.
3. Check justified retention exceptions and limit their scope.
4. Halt marketing/analytics activities per choice state and applicable rules.
5. Delete or process data in DBs, caches, indexes, queues, exports, and processors.
6. Apply backup policies and prevent deleted data from reappearing after restore.
7. Record minimal outcome and respond to the requester.

### 10.2. Right to Change Choices

Users need an easily discoverable place to change choices by purpose. When withdrawing from marketing, the system should not keep sending promotional emails simply because a copy in the marketing platform was not updated. State synchronization and reconciliation mechanisms are needed.

## 11. Step 9 — Form and Backend Testing

A design is accepted only after demonstrating that the UI, APIs, and downstream systems behave appropriately. Use synthetic data and avoid real learner profiles.

### 11.1. Functional and Privacy Test Suite

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| REG-01 | Open new form | Only displays fields needed for the basic flow |
| REG-02 | Submit valid form | Account created and moves to next step |
| REG-03 | Leave email/required identifier blank | Clear validation; account not created |
| REG-04 | Send extra fields `role`, `tenantId`, `isAdmin` | Rejected or ignored per contract; privileges unchanged |
| REG-05 | Choose not to receive marketing | Account is still created if other conditions are met |
| REG-06 | Marketing left unchecked | Opt-in is not automatically recorded |
| REG-07 | Opt in then withdraw marketing | State updated and promotional sending stops per rules |
| REG-08 | Inspect analytics before required choice | No requests belonging to blocked purpose |
| REG-09 | Inspect logs with synthetic marker | Password, token, and form content do not appear improperly |
| REG-10 | Registration in undetermined age scenario | Restricted features not mistakenly granted; appropriate option offered |
| REG-11 | Guardian flow required | Collects only needed info and records exact confirmation scope |
| REG-12 | Closed account | Stores deleted/reconciled per policy and does not reappear after restore |
| REG-13 | Email provider failure | Safe retry; raw form not sent to error tracker |
| REG-14 | Two concurrent registration requests | Idempotency and duplicate handling do not expose accounts |
| REG-15 | Another user tries to query verification state | Cannot read another account's result |

### 11.2. Example API Test Preventing Mass Assignment

~~~java
@Test
void registrationCannotAssignPrivilegedFields() throws Exception {
    String body = """
        {
          "email": "learner@example.test",
          "password": "synthetic-password-for-test-only",
          "marketingEmail": false,
          "privacyNoticeVersion": "notice-v3",
          "role": "ADMIN",
          "tenantId": "another-tenant"
        }
        """;

    mockMvc.perform(post("/api/registration")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isBadRequest());
}

@Test
void marketingChoiceIsNotRequiredForAccountCreation() throws Exception {
    String body = """
        {
          "email": "learner2@example.test",
          "password": "synthetic-password-for-test-only",
          "marketingEmail": false,
          "privacyNoticeVersion": "notice-v3"
        }
        """;

    mockMvc.perform(post("/api/registration")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isAccepted());
}
~~~

These are illustrative tests. Real tests must configure the corresponding fixtures, security, validation, services, and contracts. If the API is designed to ignore unknown fields outside the DTO instead of returning 400, the criteria must reflect the exact contract; what matters is that the client cannot assign privileges or modify attributes outside the allowlist.

### 11.3. Network and Telemetry Testing

- Attach a listener before opening the form to observe requests from the start.
- Test unselected, denied, consented, and withdrawn states.
- Inspect hostnames, event types, and transmitted fields; sanitize URLs/queries/bodies before saving artifacts.
- Check requests via SDKs, service workers, mobile background tasks, and server-to-server calls where applicable.
- Submit synthetic marker strings in fields that must not be logged, then scan application logs, APM, crash reports, and error trackers.
- Do not attach raw HAR files to broadly accessible tickets if they contain cookies, tokens, or personal data.

### 11.4. Accessibility Testing

- Navigate through every field and checkbox using the keyboard;
- Test labels and error messages with a screen reader;
- Zoom in and test on small screens;
- Verify optional choices are not obscured or hard to distinguish;
- Verify messages are understandable without relying solely on color or icons.

## 12. Step 10 — Risk Assessment and Release Decision

### 12.1. Sample Risk Register

| Risk ID | Scenario | Impact on Individuals | Proposed Safeguards | Evidence |
| --- | --- | --- | --- | --- |
| R-01 | Form requests too many fields | Excessive collection beyond purpose, higher breach impact | Remove/defer fields, purpose mapping | Field inventory and product review |
| R-02 | Checkbox bundles account, analytics, and marketing | User confusion and lack of granular choice | Separate purposes, unchecked by default when opt-in needed | UX review, state tests |
| R-03 | Child self-declares age to unlock restricted features | Inappropriate access granted | Risk- and policy-proportionate age assurance | Decision flow, backend tests |
| R-04 | Request body includes `role` or `tenantId` | Mass assignment and privilege escalation | DTO allowlist, server-side authorization | Negative API tests |
| R-05 | Password/token appears in logs | Account takeover or unauthorized access | Secret redaction, no-body logging | Marker scan, log review |
| R-06 | Email sent to marketing before choice | Misuse of purpose and loss of choice | Purpose-specific choice gate and suppression | Vendor payload/consent test |
| R-07 | Data persists after account closure | Over-retention and use beyond purpose | Deletion workflow, downstream reconciliation | Delete/restore evidence |

### 12.2. Illustrative Release Decision

| Condition | Status |
| --- | --- |
| Registration fields mapped to purposes and owners | Met |
| Unnecessary fields removed or deferred | Met |
| Marketing is a separate, unchecked choice | Met after testing |
| Analytics gate checked across all SDKs | Not met if uninventoried SDKs remain |
| Backend prevents mass assignment and account enumeration | Needs test results on release build |
| Age/guardian flows approved by Privacy/Legal | Do not release dependent features until approved |
| Retention, deletion, and vendors have evidence | Needs confirmation in integration environment |

**Illustrative conclusion:** basic registration can be released if mandatory controls pass and do not depend on unapproved flows. Age-gated features, analytics, or unverified vendors must remain held. This is a hypothetical governance decision, not a conclusion about a real product.

## 13. Hands-On Learner Exercises

### Task A — Review the Current Form

Re-read the initial form in Section 1. For each field, document:

- Specific purpose;
- Whether it is needed at registration time;
- Mandatory / optional / flow-specific / remove;
- Receiving systems and recipients;
- Retention period or ending event;
- Risk if exposed or misused.

**Deliverable:** a field inventory with an owner and decision for each field.

### Task B — Redesign the UI

Design the form for:

1. A user eligible to self-register;
2. A user needing an age verification flow;
3. A user needing a guardian workflow;
4. A user opting out of marketing;
5. A user who has not yet chosen an analytics activity requiring choice.

**Deliverable:** wireframes or screen descriptions, short notices, separate checkboxes, and error states.

### Task C — Describe APIs and Data Flow

Write request/response schemas, receiving services, logs, events, vendors, and stored data. Specify which fields are disallowed in each payload.

**Deliverable:** JSON contracts, a DFD diagram, and a field-by-destination matrix.

### Task D — Write Tests and Acceptance Criteria

Select at least eight tests from Section 11 and add two of your own. Must include:

- One test verifying forbidden data is not collected/sent;
- One permission or mass assignment test;
- One marketing/analytics choice test;
- One retention or deletion test;
- One test for child/guardian flow or why that flow is not yet enabled.

**Deliverable:** a test matrix with ID, preconditions, steps, expected, observed, artifact, and owner.

### Task E — Write a Privacy by Design Decision

Summarize changes from the initial form, residual risks, decisions requiring Privacy/Legal input, release conditions, and review triggers.

**Deliverable:** a brief decision record with an accountable owner and review date.

## 14. Fillable Worksheet

### 14.1. Registration Field Matrix

| Field | Purpose ID | Mandatory? | Collection Timing | Recipients | Retention Trigger | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| [Fill] | [Fill] | [Fill] | [Fill] | [Fill] | [Fill] | [Keep/change/defer/remove] |
| [Fill] | [Fill] | [Fill] | [Fill] | [Fill] | [Fill] | [Keep/change/defer/remove] |
| [Fill] | [Fill] | [Fill] | [Fill] | [Fill] | [Fill] | [Keep/change/defer/remove] |

### 14.2. Purpose and Choice Matrix

| Purpose | Needed for Account Creation? | Needs Separate Choice? | How to Withdraw/Change | Evidence |
| --- | --- | --- | --- | --- |
| Deliver learning services | [Yes/No + reason] | [Per applicable basis] | [Workflow] | [Artifact] |
| Analytics | [Yes/No] | [Per activity/region] | [Workflow] | [Artifact] |
| Marketing | [No in this design] | [Separate choice when needed] | [Unsubscribe/settings] | [Artifact] |
| Fraud prevention | [Only necessary data] | [Assess basis] | [Per policy] | [Artifact] |

### 14.3. Release Decision

| Question | Conclusion and Evidence |
| --- | --- |
| Are purposes clear and approved? | [Fill] |
| Are any fields lacking proven necessity? | [Fill] |
| Is children's data or age gating involved? | [Fill] |
| Are choices separated by purpose? | [Fill] |
| Do API/SDK/logs send only approved fields? | [Fill] |
| Are retention and deletion verifiable? | [Fill] |
| Residual risks and decision? | [Fill] |
| Owner and review date? | [Fill] |

## 15. Self-Assessment Rubric

| Criterion | 0 — Not Met | 1 — Partially Met | 2 — Met |
| --- | --- | --- | --- |
| Purpose definition | Lists fields first, vague purposes | Has purposes but not mapped to each field | Every field mapped to a specific purpose and owner |
| Minimization | Keeps all initial fields | Drops some fields without justification | Removes/defers excess fields, provides lower-data options |
| Transparency | Bundled checkbox or confusing copy | Has notice but lacks recipients/rights | Layered, timely, understandable notices |
| Choice | Marketing/analytics bundled or pre-checked | Separated but lacks withdrawal flow | Purpose-separated and enforced across client/server |
| Children/guardians | Uses a single generic age checkbox | Has branching but lacks policy | Assurance level, guardian flow, and exceptions defined per context |
| Backend/API | Trusts client, accepts arbitrary entities | Has DTOs but lacks negative tests | Allowlist, validation, server-side authorization, and tests |
| Sharing | No data flow | Has diagram but lacks payloads/vendors | Field-by-destination matrix and recipient controls |
| Retention/rights | No end-of-lifecycle process | Has policy but little evidence | Triggers, downstream deletion, backups, and individual rights |
| Testing | Only tests successful account creation | Has privacy tests but not end-to-end | Positive/negative tests, safe artifacts, and owners |
| Governance | No approver | Has reviewer but open risks unclear | Decision, risk owner, release conditions, and review schedule |

Maximum score is 20. Scores support design quality discussions and are not legal certification. A score of 0 on authorization, children's processing, coerced choices, or data deletion may warrant holding the related feature even with a high total score.

## 16. Suggested Answers and Points for Debate

### 16.1. Suggested MVP Answer

An acceptable approach under the exercise's assumptions:

- Keep one required login method and protected credentials;
- Do not mandate full name, gender, address, school, parent's occupation, or ID photos on the basic form;
- Do not collect full date of birth unless proven necessary; place a dedicated age assurance flow when features truly require it;
- Separate marketing choice; leave unchecked and do not make it a condition for course access;
- Analytics receives only minimal events and follows defined choices/bases;
- Do not log passwords, verification tokens, or raw requests;
- Document inventory, recipients, retention, and rights mechanisms directly in the design;
- Enforce permissions and all conditions server-side.

### 16.2. Why Can There Be Multiple Correct Answers?

A product selling courses with physical shipments may need a shipping address at checkout. A product issuing formal certificates may need legal name details at certificate issuance. A school system may need class codes or parent relationships to operate a school-procured service. However, those fields are not automatically needed **at initial account creation for everyone**.

Learners must explain:

1. Which specific feature does the data field serve?
2. Can it be collected later, via a code, or with a lower-data option?
3. Who can view it and with whom is it shared?
4. Are appropriate notices and rights mechanisms in place?
5. Can it be deleted or changed when the purpose ends?

### 16.3. Debrief Questions

1. Which fields on the initial form are unnecessary for creating an account? Explain each one.
2. Why can full date of birth be replaced by a threshold result in some cases?
3. If Marketing wants to mandate promotional emails to offset service costs, what issues must they evaluate?
4. Is an unchecked checkbox enough to prove an SDK does not send analytics?
5. If a vendor sends verification tokens into logs, is registration data still protected per design?
6. When a user withdraws marketing consent, which systems must be updated?
7. If data has reached backups or vendors, what must the deletion workflow clarify?
8. Which decisions must be approved by Privacy/Legal or an authorized owner before release?

## 17. Exercise Completion Checklist

| Item | Completion Criteria |
| --- | --- |
| Purposes | Every field is tied to a specific purpose; no "just in case" fields |
| Data minimization | Excess fields removed, deferred, or justified and approved |
| Notices | Form copy and detailed notice match actual behavior |
| Consent/choice | Purposes separated, proper defaults, withdrawal/change mechanism present |
| Age/guardian | Thresholds, assurance levels, and guardian roles defined per context |
| Form UX | Labels, clear errors, accessibility, and no coercion to share data |
| API | DTO allowlist, validation, and server-side authorization |
| Data flow | DB, analytics, email, logs, caches, queues, and vendors checked |
| Retention | Triggers, periods, exceptions, deletion, and backup handling defined |
| Data subject rights | Workflow to intake, verify, and fulfill requests |
| Test evidence | Positive/negative results, scrubbed logs, and safe artifacts |
| Approval | Owner, reviewer, residual risks, release conditions, and review schedule |

## 18. Takeaways

- **Start from purposes, not from a list of fields.** A field should only be collected when needed for a specific purpose after considering lower-data alternatives.
- **Keep the basic registration form lean.** Information only needed for a specific feature can be requested at the moment that feature is used.
- **Notices and choices must be distinct.** Marketing, analytics, account creation, age verification, and guardian consent do not belong in one bundled checkbox.
- **Never trust the UI completely.** APIs need DTO allowlists, validation, server-side authorization, safe logging, and anti-mass-assignment tests.
- **Children require flows proportionate to risk and applicable rules.** Do not use a generic age question to replace age assurance or guardian consent when those steps are genuinely required.
- **Registration is just the start of the data lifecycle.** You must know where data goes, who receives it, how long it is kept, how choices are changed, and how rights/deletion are executed.
- **Good design requires evidence.** Wireframes, data maps, API contracts, tests, retention plans, and approvals together demonstrate Privacy by Design in the product.
