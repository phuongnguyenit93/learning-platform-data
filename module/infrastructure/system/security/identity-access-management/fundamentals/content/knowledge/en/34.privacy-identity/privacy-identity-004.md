# Consent for Attributes

## 1. What Is Consent Permitting?

In IAM, an **attribute** is a property describing an identity or related context: display name, email, organizational unit, groups, verification status, or other data managed by the system.

**Consent for attributes** is recording a subject's choice regarding a scope of attribute sharing or usage clearly presented in a flow requiring consent. For example, a user agrees for a scheduling app to receive their display name and email to send confirmations, while declining to share their phone number for optional schedule reminders.

A meaningful choice must be tied to specific questions: which attributes, which recipient, which purpose, and what validity scope. A generic "I agree" button does not by itself supply enough context for the system to decide which data may be released.

This lesson looks at consent from an IAM technical design perspective. Whether a data processing activity requires consent or on what basis it is performed must be determined by applicable policy; it cannot be inferred merely from whether the UI shows a checkbox.

## 2. Distinguishing Consent, Authentication, and Authorization

Three related concepts that do not substitute for one another:

| Concept | Core Question | Example |
| --- | --- | --- |
| Authentication | Who is the interacting subject at the required assurance level? | User completes login and MFA |
| Authorization | Which actions may the subject or application perform in this context? | Client is allowed to request a set of claims for a specific API |
| Attribute consent | Has the subject agreed to the sharing scope requested in this flow? | Agreeing to share email with the scheduling app to send confirmations |

A user signing in successfully does not mean every application may receive their entire profile. A user clicking agree also cannot grant an application permissions prohibited by IAM policy, or allow an application to read someone else's profile.

For example, a client is registered to receive only display name and email. If the client requests internal privileged groups as well, the user clicking accept does not make that attribute permitted for release.

Similarly, an internal system may need an organizational unit attribute to enforce access policy. IAM can use that attribute inside the decision point without releasing the value to the application. "Needed for a permission decision" and "needed to be shared with a recipient" are two distinct needs.

## 3. Defining the Unit of a Consent Choice

Do not merely store a single `consent=true` flag on the account. That flag does not tell you which application or which data the user agreed to.

A consent unit can be modeled as a combination of:

```text
Subject
  + tenant or identity scope
  + verified application/recipient
  + registered purpose
  + explicitly described attribute set
  + version of scope and related notice
  + timestamp and validity status
```

Components that must be properly understood:

| Component | Why It Must Be Stored Explicitly |
| --- | --- |
| Subject | Prevent applying one person's choice to another person |
| Tenant, issuer, or appropriate namespace | Avoid confusing identical identifiers across different identity domains |
| Client and recipient | Prevent using consent for app A on app B |
| Purpose | Distinguish sending booking confirmations from service promotions |
| Attribute set | Enable enforcing the exact accepted fields |
| Version | Detect when scope or explanation text has changed |
| Status and timestamp | Distinguish active, expired, or revoked grants |

An application's display name can change; the client identifier must be stably managed under system contracts. The subject's identity should also not be identified solely by email, since email can change or be reassigned.

## 4. Minimizing Data Before Asking for Consent

Consent should not become an excuse to request all data and leave the user to weigh it themselves. Before displaying choices, the application and IAM must determine the minimal data serving the feature.

Illustrative examples:

| Functional Need | Data to Consider | Design Question |
| --- | --- | --- |
| Displaying greeting | Display name | Is full legal name needed? |
| Sending confirmation | Email permitted in this context | Are phone number or home address needed? |
| Checking an age condition | Condition verification result from appropriate source | Is sending full date of birth needed? |
| Applying member pricing | Relevant membership status | Is a list of all user groups needed? |

A derived attribute such as "meets age condition" can reduce shared data compared to date of birth. However, derived attributes can still relate to an individual; they require a trusted source, clear definition, and proper release controls. Do not turn a client-asserted value into verification evidence.

Separate the data required for the requested feature from optional choices. For instance, SMS schedule reminders can be a separate option; declining a phone number should not accidentally break email confirmations that do not use the phone number.

If an application genuinely cannot perform a feature without an attribute, the UI should clearly explain the consequence of declining. Do not describe an option as optional while the system still forces sharing to proceed with the same feature.

## 5. Designing a Sufficiently Specific Consent Screen

An illustrative screen might present:

```text
Application: Scheduling Portal A

Feature: Book appointments and receive confirmations

Information requested:
- Display name: display who booked the appointment.
- Email: send confirmations and changes related to your booked schedule.

Additional option:
[ ] Share phone number to receive schedule reminders via SMS.

You can view and revoke sharing choices in your account settings.

[Decline] [Agree to Selected Scope]
```

Actual content also needs to describe the recipient, duration, or validity conditions per organizational design and policy. If data is forwarded to another system to perform the feature, the explanation must accurately reflect the approved data flow.

Use attribute names users can understand, paired with a specific purpose. Showing only technical strings like `profile.read.extended` is usually insufficient to explain the underlying data group.

Optional choices should let users actively opt in, with clear decline behavior. The ability to revoke must also correspond to real backend functionality; a link incapable of changing state does not satisfy that requirement.

If a system allows a representative to make choices on someone's behalf, model the data subject and the acting person separately, along with a mechanism to verify representative authority per policy. Do not treat an administrative session as blanket authority to accept every choice on a user's behalf.

## 6. Consent in SSO Flows and Claim Issuance

An illustrative flow consists of these steps:

```mermaid
flowchart TD
    A[Application requests an attribute set] --> B[IAM checks client and release policy]
    B --> C[Identify subject and transaction context]
    C --> D[Evaluate consent scope per policy]
    D --> E{Valid prior choice exists?}
    E -->|No or scope changed| F[Present and record choice]
    E -->|Yes| G[Build claim set to release]
    F --> G
    G --> H[Issue to right recipient or terminate per outcome]
```

Detailed ordering depends on protocol and architecture. The mandatory design point is that the backend determines the released dataset from authoritative sources; never take a list of checkboxes from the browser as final release authorization.

The final claim set can be understood as the intersection of multiple boundaries:

```text
Released dataset
  = data requested for the feature
  ∩ data the client is permitted to receive
  ∩ data policy permits releasing in context
  ∩ data within active consent scope, when policy requires consent
  ∩ data that actually exists and meets source/quality conditions
```

The condition "when policy requires consent" must be determined server-side. A client must never send a "no consent needed" flag to bypass evaluation.

### Scope Does Not Always Equal One Attribute

In OAuth/OIDC, applications can request scopes or claims according to mechanisms supported by the implementation. A scope can represent a group of data or an access permission, not necessarily a single profile field.

If the UI lets users select individual attributes while the backend handles only a very broad scope, the system needs corresponding release-restriction mechanisms. Do not display per-field choices and then send the entire data group regardless of selection.

Signed tokens also do not inherently keep claim contents confidential. Evaluate who receives the token and who can read the data inside it. Avoid adding attributes to tokens solely for convenience, especially when the recipient does not need the data or it is hard to revoke after issuance.

Consent at the IdP for one application also does not automatically permit the application to forward data to arbitrary third parties. Recipient scope and purpose must be described, governed, and enforced according to the defined flow.

## 7. Storing Evidence Without Copying Profiles

An illustrative record could look like this. Field names are system-defined; IDs and expirations are for example only:

```json
{
  "grant_id": "consent-demo-01",
  "subject_ref": "subject-demo-01",
  "tenant_ref": "tenant-demo-01",
  "client_id": "appointment-client",
  "recipient_id": "appointment-service",
  "purpose_id": "appointment-confirmation",
  "attributes": ["display_name", "email"],
  "optional_attributes_declined": ["phone_number"],
  "scope_version": "2",
  "notice_version": "3",
  "status": "active",
  "recorded_at": "2026-01-01T02:00:00Z",
  "expires_at": "2026-04-01T02:00:00Z"
}
```

This record stores the choice scope; it does not need to copy the actual email or phone number into the same record. If you later need to explain what the user saw, you can store a reference to a managed notice version and retain the corresponding version content per retention policy.

Do not assume a timestamped record alone proves the validity of the entire workflow. The backend must also ensure the choice is bound to the right session, right client, right presented attribute set, and right authentication context.

State changes such as creation, scope modification, and revocation should have sufficient history for reconciliation. Audit safeguards must prevent unauthorized tampering and restrict who can view records. Audit storage must also have a purpose and retention limit; do not keep all detailed data indefinitely merely by calling it consent evidence.

## 8. Enforcing Choices on the Backend

A conceptual processing pattern:

```text
releaseAttributes(authenticatedTransaction, registeredClient, requestedFields):
    subject = subjectFromTrustedTransaction(authenticatedTransaction)
    purpose = purposeFromServerSideClientConfiguration(registeredClient)

    validateRequestedFields(requestedFields)
    eligibleFields = evaluateAttributeReleasePolicy(
        subject, registeredClient, purpose, requestedFields
    )

    if serverPolicyRequiresConsent(subject, registeredClient, purpose):
        grant = loadApplicableActiveGrant(
            subject, registeredClient, purpose
        )
        eligibleFields = intersect(eligibleFields, grant.acceptedFields)

    return projectTrustedIdentityData(subject, eligibleFields)
```

This is pseudocode describing responsibilities, not a complete library. Production systems must explicitly handle missing grants, expired grants, or missing attributes needed by the feature. Never let a `null` value accidentally become "allow all fields."

The subject is obtained from the authenticated transaction, not from an arbitrary `user_id` sent by the browser. The client, target redirect, and purpose must be bound to protocol-verified configuration and transactions. The attribute set received from the client is a request to validate, not a pre-authorized list.

At the data egress layer, project using an explicit allowlist. Returning the entire profile object and only hiding fields in the UI does not prevent data from reaching the client. Likewise, protecting issued tokens while letting a profile endpoint return all attributes defeats the purpose of consent limits.

Business APIs must also enforce access control independently. Consent for a user's own email does not permit the application to read other accounts' emails or access administrative features.

### Protecting Choice Recording Operations

Accept or revoke requests must be protected against forged actions and bound to the exact session and transaction. The backend must not trust a crafted form claiming a different client, different purpose, or different notice version.

Verify the presented choice scope against the recorded scope. If the dataset changes while the screen is open, handle it through versioning mechanisms instead of silently recording consent for the new scope.

UI and session protections such as anti-CSRF, framing controls, and input handling should match the architecture. However, those measures do not substitute for server-side data release checks.

## 9. Scope Changes and Re-Prompting Choices

A grant for display name and email to send confirmations does not include phone number for service promotions. When an application expands its needs, re-evaluate compatibility with existing grants.

| Change | How to Evaluate |
| --- | --- |
| Adding attributes | Do not auto-expand accepted set; consider requesting a new choice |
| Adding purpose | Evaluate as a new scope instead of reusing grant by client name |
| Adding or changing recipients | Re-verify presented sharing boundaries |
| Wording changes without scope change | Manage versioning and evaluate per system rules |
| User changes email | Check grant semantics, verification status, and current-value release policy |
| Account linking or merging | Reconcile subjects and scopes; do not copy grants just because emails match |

Not every UI version change invalidates prior consent, and not every data change is covered by prior consent. The system needs substantive scope-evaluation rules rather than merely comparing a single generic version number.

When re-prompting is necessary, explain what changed so users understand what they are choosing. Do not silently turn a normal login action into agreement to a new purpose.

## 10. Revocation and Limits After Data Has Already Been Released

Revocation must change enforcement state, not just clear a checkbox on screen. After revocation, new data releases under that grant must be re-evaluated according to policy.

A technical workflow can include:

1. Verify the subject or authority executing the operation.
2. Mark the grant inactive and record the change event.
3. Invalidate consent caches and related decision records per design.
4. Handle affected tokens or access rights through mechanisms supported by the system.
5. Notify or coordinate the change with the recipient when required by the sharing flow.
6. Verify that new releases actually stop within the system's committed timeframe.

Already-issued self-contained tokens may still pass signature and expiration checks after a grant is revoked. If an API checks only those conditions, it will not automatically know the new consent state. The design must choose suitable mechanisms such as relevant state checks, revocation where supported, or bounded lifetimes, while understanding any remaining lag.

Data already read or copied by a recipient also cannot be "retroactively pulled back" solely by changing grant status at IAM. Stopping use, deleting, or continuing retention of received data depends on workflows and applicable policies at the recipient; clear coordination procedures are required if the feature demands it.

Revoking consent also does not automatically mean deleting the account, deleting all audit logs, or revoking all unrelated permissions. Each action has its own defined scope to prevent accidental deletion or unintended continued processing.

## 11. Complete Example and Mistakes to Avoid

A scheduling application requests display name and email for sending confirmations; phone number is for optional reminders. The user accepts the first two attributes and declines phone number.

The design-correct outcome is that the backend releases only attributes belonging to the allowed and accepted set in this flow. Profile endpoints, tokens, and data export jobs must all preserve the same relevant boundary. The SMS feature must not be activated using another source of phone numbers just to bypass the recorded choice.

If the application adds a promotional purpose, the grant for booking confirmations does not automatically cover the new purpose. If the user revokes email sharing, the system must explain the impact on dependent features and process subsequent releases according to the new state.

| Design Mistake | Consequence |
| --- | --- |
| Storing one generic consent flag on the account | Cannot distinguish applications, purposes, and attributes |
| Equating SSO sign-in with accepting all data | Expands sharing beyond the chosen scope |
| Filtering fields only in the UI | Data still reaches the client or other endpoints |
| Letting checkboxes grant beyond client policy | Consent becomes a privilege-escalation path |
| Checking consent only at token creation and forgetting state changes | Revocation has no real effect on access during the remaining validity window |
| Writing the full profile into the consent record | Creates unnecessary copies of data |
| Using email to link grants across accounts | Can misapply choices to another subject |

Consent for attributes is well-enforced when a subject's choice binds to a specific sharing scope and stays consistent across every relevant release point. Notice UI, grant data, client policy, and revocation mechanisms must all express that exact same scope.
