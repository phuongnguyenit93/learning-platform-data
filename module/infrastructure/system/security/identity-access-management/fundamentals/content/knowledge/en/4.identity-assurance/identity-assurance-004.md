# IAL1

An application can stably identify an account, authenticate with a strong method, and enforce strict permissions while still not having verified who the account user is in the real world.

For example, Lan registers on a forum using a pseudonym, confirms an email, and then binds a security key. The system has evidence of control over the sign-in method, yet that does not by itself prove the legal name, workplace, or representative relationship Lan claimed.

**Identity Assurance Level — IAL** describes the assurance level of establishing identity under a specific framework. Understanding IAL1 helps distinguish self-asserted data from verified identity, while avoiding using sign-in results to infer unproven facts.

## 1. Version Scope and Meaning of IAL1 in This Lesson

### 1.1. Assurance Labels Must Accompany Standard and Version

A value like `IAL1` should not be stored or interpreted without the applicable framework. The requirements for an assurance level can change across standards, versions, or deployment profiles.

**This lesson uses the meaning of IAL1 in NIST SP 800-63-3 to explain the model that does not require identity proofing linking an applicant to a real-world identity.** This lesson does not claim this is the definition for every other version, nor does it use this content to declare compliance with an unspecified requirement set.

When a project applies another version, the requirements of that version must be re-determined. Do not carry over the conclusion "IAL1 does not require proofing" to another version just because the label still contains the number 1.

In data models and identity federation agreements, at least the following should be retained:

```text
assurance_framework
assurance_version
assurance_profile, if applicable
assurance_level
basis or reference to evaluation result
```

The field names above are only modeling suggestions, not a mandatory standard claim set.

### 1.2. IAL1 Under the Selected Scope

According to the NIST SP 800-63-3 classification used in this lesson:

- Linking the applicant to a specific real-world identity via identity proofing is not required.
- Attributes supplied by the applicant are not automatically treated as verified information about a real-world identity.
- The system can still create an account, enroll authenticators, and manage access.
- Users may use a pseudonym or a representation that does not disclose a real name.

The conclusion to retain is: **the system has no basis from this IAL1 level to assert that the account corresponds to a verified real-world identity**.

Do not infer that the account has no subject, has no history, or needs no protection. Also do not infer that the application must collect identity documents in order to create every type of account.

### 1.3. Presence of Personal Information Does Not Mean Verified

A form with fields for name, birth date, company, and job title may still contain only self-asserted data.

The number of fields does not determine the assurance level. What matters are the source, evidence, checking process, and relationship between the evidence and the applicant under the applicable framework.

For example:

```text
Display name: Nguyễn Lan
Company: Company A
Title: Administrator
```

If these three values were self-entered by the user, the application does not yet have sufficient basis to treat them as an employee of Company A or an administrator of the organization.

## 2. Separating Identity Assurance from Authentication and Authorization

### 2.1. Three Different Questions

| Aspect | Primary Question | Example |
|---|---|---|
| Identity assurance | What basis exists for the link to the claimed identity? | Was the applicant linked to a real-world identity via a proofing process? |
| Authentication assurance | With what assurance level does the accessing party prove control over the authenticator? | Does the session satisfy the application's authentication requirements? |
| Authorization | Is the subject allowed to perform the action on the resource? | Does the account have permission to edit its own draft? |

In frameworks with corresponding classifications, IAL, AAL, and FAL describe different dimensions: identity, authentication, and federation. They should not be summed into a single total score or substituted for one another.

This lesson only explains conceptual boundaries; do not infer a specific AAL or FAL from the name of a method or a type of token.

### 2.2. MFA Does Not Automatically Raise Identity Assurance

Lan can register an account with a pseudonym and then use MFA.

MFA supports authentication assurance according to the mechanism and policy satisfied. It does not by itself prove the pseudonym is a legal name, the email belongs to a current employee, or the user owns an external profile.

Conversely, a strong proofing process does not waive login and session protection requirements. A proofed account can still be compromised if credentials or recovery workflows are unprotected.

Therefore, do not use the rule:

```text
MFA enabled
    → real-world identity verified
```

Also do not assign an AAL simply because the interface has an extra code-entry step. Formal classification must satisfy all requirements of the applicable standard and version.

### 2.3. IAL1 Does Not Grant or Forbid a Role by Default

IAL is information about identity assurance level, not a role like `viewer` or `administrator`.

An account in a non-proofing model can still own self-created content and have permission to manage that content under policy.

However, a function requiring knowledge of someone genuinely authorized to represent an organization cannot be satisfied solely by a user-self-asserted role.

All must be evaluated concurrently:

```text
Appropriately scoped granted permissions
+ required identity assurance level
+ appropriate authentication context
+ account and resource status
→ access decision
```

Do not use a single `trusted_user=true` flag to replace all of these dimensions.

## 3. Which Conclusions Can and Cannot Yet Be Drawn?

### 3.1. Identifying an Account Is a Limited Conclusion

If the system creates account `account-2048` and properly manages authentication bindings, it can distinguish that account from other accounts.

After a valid authentication event, the system has a basis to establish the account's principal according to the mechanism used.

Yet a stable account identifier does not by itself prove the user is an individual with a specific name or position outside the system.

```text
Valid:
  "This request belongs to the authenticated context of account-2048."

Do not automatically infer:
  "The sender is Nguyễn Lan, an employee of Company A's finance department."
```

The second conclusion requires a separate basis for the stated attributes and relationships.

### 3.2. What Does Email Confirmation Prove?

An email confirmation workflow can provide evidence of control over the address at the time of checking, under the conditions of the workflow.

It does not by itself prove:

- The legal name of the person controlling the address.
- That the person is the sole individual able to use the mailbox.
- Current employment status.
- Administrative authority over an organization.
- Ownership of every profile sharing the same email.
- Other attributes in the form.

Email remains a useful attribute for contact and certain account flows. Conclusions must stay within its proper scope.

### 3.3. Account Age Does Not Replace Proofing

An account that has been active for a long time or has abundant content does not automatically become a verified identity.

The system may track account reputation, history, or risk scores. These are different signals that can aid operational decisions, but do not automatically satisfy a specific identity proofing process.

Similarly, CAPTCHA, login count, or usual device do not by themselves prove the name and authority of the user.

### 3.4. One Account Is Not Necessarily One Unique Person

Without suitable mechanisms, one cannot treat:

```text
each account = one unique human being in the real world
```

One person may create multiple accounts; multiple people may share one account; credentials may be transferred or stolen.

This impacts features such as "once per person" limits, identifying organizational representatives, or merging profiles.

Those requirements cannot be solved merely with an internal identifier or a self-asserted email.

## 4. Representing Assurance Levels and Attribute Provenance

### 4.1. Storing the Basis Instead of a Lone Number

An illustrative model for the SP 800-63-3 scope of this lesson:

```json
{
  "account_id": "account-2048",
  "identity_assurance": {
    "framework": "NIST_SP_800_63",
    "version": "3",
    "level": "IAL1",
    "scope": "identity_proofing",
    "real_world_identity_proofing": "not_performed"
  },
  "profile_attributes": {
    "display_name": {
      "value": "Lan",
      "source": "self_asserted"
    },
    "organization_name": {
      "value": "Example Organization",
      "source": "self_asserted"
    }
  },
  "contact_verification": {
    "email": {
      "status": "confirmed",
      "confirmed_at": "2026-10-01T08:00:00Z"
    }
  }
}
```

The field names are illustrative internal choices. The record is not a compliance attestation and does not describe requirements of other versions.

In particular, contact confirmation status is separated from proofing status. Do not use a generic `verified=true` field that leads components to interpret it as "all information about the user has been verified."

### 4.2. Cases That Must Be Kept Separate

| Data or Outcome | Meaning to State Clearly |
|---|---|
| Self-entered display name | Self-asserted information for profile display |
| Confirmed email | Outcome of a contact confirmation process |
| Registered security key | Authenticator bound to the account via a process |
| A successful login | Authentication event for a session or request |
| Identity proofing result | Outcome under a specified standard, version, and profile |
| Organization membership | Relationship requiring an appropriate authoritative source or grant workflow |
| Application role | Permission granted within a specific scope |

Outcomes may relate to one another, but must not substitute for each other merely because they share the word "verified".

### 4.3. Authoritative Sources for Each Attribute

Users may self-manage their display name, but should not necessarily self-modify a department attribute used to grant permissions.

An HR system may be the authoritative source for employee status. An invitation sent by an authorized tenant administrator may serve as the basis for creating membership under policy.

Such processes provide a basis for a specific attribute or relationship. One should not automatically infer that the whole account has achieved a higher IAL if the full requirements of the chosen framework have not been met.

Identity assurance level, attribute provenance, and permission provenance must each be described distinctly.

## 5. Account Registration and Authentication in a Non-Proofing Model

### 5.1. An Illustrative Registration Flow

```mermaid
flowchart TD
    A[User supplies registration info] --> B[Validate inputs and usage conditions]
    B --> C[Create stable account identifier]
    C --> D[Confirm contact channel if feature requires]
    D --> E[Bind authenticator per policy]
    E --> F[Record self-asserted attributes and data source]
    F --> G[Grant minimal initial permissions]
    G --> H[Manage session and account lifecycle]
```

This flow does not contain a step automatically proving real-world identity. Contact confirmation or authenticator enrollment must not be renamed to proofing merely to raise an assurance label.

Specific steps depend on the product. Not every application needs the same set of attributes or the same registration mechanism.

### 5.2. Keeping Identifiers Stable

An account needs its own identifier to attach content, permissions, and history. Names or emails can change without automatically transferring those relationships to someone else.

When an account is deleted or retired, do not arbitrarily re-assign the old identifier to a new registrant with the same email.

If an email address is reassigned, control over the address at a later time does not by itself prove the new person owns all data from the old account.

### 5.3. Account Protection Remains a Practical Requirement

In the IAL1 model of this lesson, the system still needs to design:

- Authentication methods suited to risk.
- Credential protection and mechanisms for enrolling new methods.
- Login attempt throttling and abuse controls.
- Session protection and state-changing operation protection.
- Lock, revocation, and recovery mechanisms.
- Permissions over the account's resources.
- Auditing of security-relevant changes.

Not proofing real-world identity does not make credentials public data or strip an account's private resources of protection.

A pseudonymous forum still needs to prevent other accounts from editing a user's content. A personal notes store still needs to check resource ownership, even without collecting legal names.

### 5.4. Do Not Infer Authentication Level from IAL

An unproofed account can use a stronger authentication method than the minimum required by a low-risk function.

Conversely, a proofed account may also use a session insufficient for sensitive operations.

Policy must evaluate the proper dimensions:

```text
Does identity_assurance meet the function's requirement?
Does authentication_context meet the session's requirement?
Does authorization cover the action and resource?
```

Do not merge them into a numeric comparison like `user.level >= 2` without knowing which dimension and version the number belongs to.

## 6. Account Recovery and Sign-In Linking

### 6.1. Recovery Must Rely on Previously Established Bases

If an account only holds self-asserted data, support staff cannot use a caller reciting a name, birth date, or company to conclude with certainty that they own the account.

Such information may be public, guessable, or known by others. An answer matching the profile does not prove account control.

Recovery mechanisms must be designed beforehand—for example, through authenticators, codes, or channels previously bound and protected under policy.

Do not create a recovery path much weaker than normal sign-in and then assume MFA is sufficient to protect the account.

### 6.2. Losing All Authenticators May Leave Insufficient Basis for Recovery

If the application lacks real-world identity proofing and the user loses every established recovery method, there may be no reliable way to distinguish them from someone else.

Do not solve this by asking for an arbitrary document and automatically treating the sender as the old account owner. Documents must be evaluated and linked via an appropriate process; matching names alone are insufficient.

Product design must clarify recovery limits and encourage preparing suitable methods, rather than promising account recovery in all circumstances.

### 6.3. Linking Another Sign-In Source Is a Change in Control

If an account is linked to a new identity provider, whoever controls that external identity gains another path to access the account.

Therefore, check the authority of the acting party and linking evidence under policy. Do not automatically merge two accounts solely based on matching name or email.

The new login source using MFA also does not by itself prove the link points to the same person in the real world.

### 6.4. SSO Does Not Automatically Elevate IAL

When an RP receives a login result from an IdP or OP, it must understand what that source asserts and under which framework.

A valid OIDC result can establish the issuer and subject for an account. It does not by itself assert that the subject was proofed at a specific level.

Claims such as `acr`, `amr`, or `email_verified` should not be arbitrarily interpreted as IAL. If a profile specifies conventions for passing assurance information, the RP needs a trust relationship and clear mapping for standard, version, scope, and basis.

Do not compare a string containing the number 2 from one issuer against a string containing the number 1 from another issuer and conclude the first identity is "more trustworthy" for all purposes.

## 7. Using Assurance in Access Decisions

### 7.1. Classifying Needs by What Must Be Known

The design question is not merely "does the app have login?" but also:

- Is it enough to know which account is acting?
- Is it necessary to know whether the person is affiliated with an organization?
- Is it necessary to prove the user corresponds to a specific real-world identity?
- Is it necessary to prove delegation or authority to perform the action?

These needs require different bases.

A feature letting an account manage self-created content may not need the user's legal name. A feature linking an existing profile belonging to someone else cannot rely on a self-asserted name.

Examples only illustrate how to analyze; formal assurance selection requires evaluating system risk and requirements.

### 7.2. RBAC Does Not Make Self-Asserted Attributes Trustworthy

If an applicant inputs `role=administrator`, the application must not grant that role simply because the data is present.

Roles must be granted by an authoritative source or process, with appropriate scope and lifecycle.

An unproofed account can still receive a permission through a designed workflow, provided the basis for that grant is understood. Do not turn an IAL label into a mechanism that automatically infers all roles.

### 7.3. ABAC Must Preserve Attribute Provenance and Scope

A policy using `subject.department == resource.department` will not provide the expected protection if the subject can edit their own `department`.

Authoritative sources for attributes and update methods must be defined. When only self-asserted data exists, policy must not interpret it as a verified organizational attribute.

For example:

```text
display_name:
  can be used for UI display

self_asserted_company:
  does not automatically create enterprise membership

membership from an authorized workflow:
  can be used per designed policy and scope
```

### 7.4. Workloads Should Not Receive an IAL Label Simply for Holding Credentials

A service proving key usage or receiving identity from a platform is a workload authentication problem.

Do not automatically assign `IAL1` or a human-proofing IAL simply because the service has a client secret or access token.

A service model must manage owner, identity issuer, environment, permissions, and credentials via suitable mechanisms. Those bases are not identical to establishing a human applicant's real-world identity.

## 8. When a Feature Requires Higher Assurance

### 8.1. Define Requirements Before Collecting Evidence

If a feature requires a stronger identity basis than the current model, the system must determine the target standard, version, and profile.

Only then should it design a process satisfying those requirements, including data sources, evidence, checking methods, relationship to the applicant, and related controls.

Do not elevate an assurance label simply because:

- The user uploaded an image file.
- Support staff saw a name matching the profile.
- The account has existed long enough.
- MFA was enabled.
- The user answered an extra self-asserted attribute.

A document image does not by itself state that the document is valid, belongs to the sender, or was checked per requirements.

### 8.2. Elevation Must Preserve Accurate Account Binding

Upon completing a proofing process, the result must be bound to the exact account and exact transaction.

If the person executing the process does not control the account being elevated, the system could bind one person's real identity to someone else's account.

All of the following must be protected:

- Access to the account at initiation time.
- The proofing transaction and returned outcome.
- Linking rules or conflict handling.
- Which party is permitted to write assurance state.
- Audit trail of changes.

Do not merge permissions of two accounts simply because a process identifies them as belonging to the same person. Regular accounts and privileged accounts may still need separation.

### 8.3. Updating Substantiated Outcomes

An outcome record may need to retain:

```text
Standard, version, and profile
Evaluated level or status
Source performing evaluation
Completion timestamp
Outcome reference, minimizing sensitive data
Linked account
Review or validity conditions per policy
```

This is conceptual information, not a checklist of requirements for a higher IAL.

Do not use an assignment `ial = 2` as a substitute for the process. An assignment should only reflect a result that has been substantiated and properly recorded.

### 8.4. Changes and Revocation Require Proper Scope

A proofing outcome, a contact status, and an employment relationship have different lifecycles.

An email change may require email re-confirmation. Changing jobs may require updating membership. Compromised credentials may require revocation and recovery.

Do not assume every event erases the same assurance result, or that no event has an effect. Handling must follow the requirements and policy of the active profile.

Outcome history must also be separated from current eligibility for a decision. A historical verification event does not automatically prove all current conditions remain met.

## 9. Data Minimization and Auditing

### 9.1. Do Not Collect Extra Data Just to Make an Account Look Trustworthy

If a feature does not need to prove real-world identity, requesting excessive personal information can increase data risk without providing the needed basis.

For each attribute, determine:

- What purpose it serves.
- Whether it needs verification and what is verified.
- Which source manages it.
- Who can read or modify it.
- How long it is retained.
- When missing or changed, which behaviors are affected.

A non-proofing model may still store sensitive data entered by users. "Unverified" does not mean "needs no protection."

### 9.2. Pseudonyms Do Not Guarantee Absolute Anonymity

A pseudonymous account may have a stable identifier, email, access logs, and activity history.

That data can allow linking activity or identifying the user in certain contexts.

Therefore, do not describe IAL1 in this lesson's scope as a guarantee of untraceability. It describes limits on identity proofing, not the entirety of the system's privacy properties.

### 9.3. Recording Conclusions Within Proper Scope

An illustrative event:

```json
{
  "event": "protected_note_read",
  "account_id": "account-2048",
  "identity_assurance_basis": {
    "framework": "NIST_SP_800_63",
    "version": "3",
    "level": "IAL1"
  },
  "authentication_context_ref": "auth-context-71f",
  "action": "note.read",
  "resource_id": "note-9001",
  "authorization_decision": "PERMIT",
  "authorization_reason": "ACCOUNT_OWNS_RESOURCE",
  "request_id": "request-28a",
  "occurred_at": "2026-10-01T08:00:00Z"
}
```

The schema only illustrates separating identity basis, authentication context, and authorization reason. It does not describe complete compliance evidence.

Logs can state that the account was allowed to read a resource owned by that account. Do not log "Verified Nguyễn Lan read the document" if the system only has a self-asserted name.

Do not log passwords, private keys, session cookies, recovery codes, or full tokens. If referencing proofing results is needed, protect references and related data according to their usage purpose.

## 10. Application Examples and Reasoning

### 10.1. Forum Using Pseudonyms and Security Keys

A user registers with a pseudonym, confirms an email, and signs in using a strong method.

**Analysis:** the system can manage accounts and authentication per its mechanisms. Under the SP 800-63-3 model of this lesson, without a process linking the applicant to a real-world identity, self-asserted names must not be treated as verified.

Strong sign-in protects account control; it does not verify occupation or legal name.

### 10.2. Personal Notes Store

An account creates private notes. The API obtains the subject from a valid session and checks that the account owns the note before returning data.

**Analysis:** permission relies on an internal relationship between the account and the resource. The application can enforce that permission without needing a real name as the ownership key.

However, one must still evaluate data risk, protect the account, recovery, and sessions. Do not infer from the example that every type of data suits the same assurance level.

### 10.3. Registrant Self-Claims to Be an Employee

A user enters a company name and requests to read internal documents of that company.

**Analysis:** self-asserted information is insufficient to establish membership or grant a role. An authoritative source or process is needed for organizational affiliation per policy.

Email confirmation also does not replace all relationship and permission checks. What the email source or invitation process guarantees must be precisely determined.

### 10.4. SSO with the `email_verified` Claim

The RP receives a valid OIDC login result with confirmed email information.

**Analysis:** the RP must interpret the claim according to the source and applicable agreement. Do not convert it into "identity proofed at a higher level" without basis.

Account linking must use scoped identifiers and suitable workflows. If a specific assurance level is required, there must be a way to transmit, verify, and map that level under the accepted standard and version.

### 10.5. Importing Data from a Legacy System with a `verified` Flag

A legacy system exports data with `verified=true`, without documenting whether that flag means confirmed email, support reviewing a profile, or completed proofing.

**Analysis:** there is insufficient basis to map that flag to an IAL. Meaning and source provenance must be clarified.

Without a basis, retain an undetermined state per policy rather than fabricating a high assurance level. Losing provenance during migration can lead the new system to trust more than the legacy system actually knew.

## 11. Common Design Mistakes

| Mistake | Consequence | Appropriate Design |
|---|---|---|
| Using IAL1 without recording standard and version | Misinterpreting requirements across systems or time | Retain framework, version, profile, and basis |
| Assuming IAL1 always means the same across every version | Applying an out-of-scope definition | Reference the exact chosen version |
| Having lots of personal info means proofed | Self-asserted attributes are over-trusted | Explicitly record source and verification results |
| Confirmed email means all attributes are true | Granting permissions on conclusions exceeding evidence | Separate contact confirmation from proofing |
| Enabling MFA raises IAL | Confusing identity assurance with authentication | Manage the two dimensions separately |
| Long-lived account automatically gets promoted | History used as a substitute for process | Keep reputation and proofing as distinct evidence types |
| Using self-asserted names to recover accounts | Others can take over control | Recover using established methods and processes |
| Receiving SSO means trusting all roles | Expanding permissions from non-authoritative sources | Verify source, mapping, and scope |
| Using one `verified` flag for everything | Components misunderstand verification meaning | Maintain separate status per outcome |
| Proofing success grants admin rights | Assurance level turned into entitlement | Grant roles via independent authorization workflows |
| Assigning human IAL to a service just for having a token | Wrong type of assurance | Use an appropriate workload identity model |
| No proofing means not protecting data | Accounts and content accessed without authorization | Still enforce authentication, sessions, and resource permissions |

## 12. Design Questions to Answer

1. Which standard, version, and profile does the IAL label belong to?
2. Does the feature only need account identification or real-world identity evidence?
3. Which attributes are self-asserted, which were checked, and what was checked?
4. Within what scope is email or contact number confirmation interpreted?
5. How is session authentication level managed separately from identity assurance?
6. Which source grants permissions and memberships, and with what scope?
7. On what basis does account recovery rely when there is no real-world proofing?
8. When linking an additional IdP or login method, who might gain control over the account?
9. If higher assurance is needed, how is the target process defined and bound to the account?
10. Does the system retain enough provenance and timestamps so labels are not raised by a simple assignment?
11. Do logs reflect the boundaries of identity conclusions?
12. What personal data genuinely needs to be collected and stored?

## 13. Key Takeaways

Within the NIST SP 800-63-3 scope chosen for this lesson, IAL1 does not require identity proofing linking an applicant to a specific real-world identity. Self-asserted information does not automatically become verified attributes.

This does not mean the account needs no protection or cannot use strong authentication. Identity assurance, authentication assurance, and authorization answer different questions; confirmed email, MFA, or SSO do not replace proofing.

Every assurance label must accompany its standard, version, and basis. When applicable requirements belong to another version, semantics and corresponding requirements must be re-established before drawing conclusions or declaring compliance.
