# Data Minimization — Minimizing Data in IAM

## 1. Collecting and Using Just Enough Data for a Specific Purpose

**Data minimization** is designing systems to collect, use, share, and retain only the amount of data necessary for a defined purpose. In identity and access management, the question is not only "can we obtain this attribute?" but also "which decision does this component need to make with that attribute?"

An application that only needs to know whether a user is signed in and authorized to view a report does not necessarily need their date of birth, home address, personal phone number, or every group they belong to. The fact that an IdP holds an attribute is not a reason to send it to every integrated application.

Data minimization also applies to seemingly ordinary data. When combining company name, department, sign-in history, and device identifier, a system may infer more information than each individual field reveals on its own. W3C Privacy Principles also apply the minimization principle to personal data in general, not only data already known to be sensitive or directly identifying. [W3C Privacy Principles — Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

The goal is not to arbitrarily delete data that the system needs. IAM still needs sufficient evidence for authentication, trustworthy attributes for authorization decisions, data for access recovery, and traces for incident investigation. Good design clearly defines what is necessary for each purpose, rather than copying the entire profile as a fallback for every potential future need.

## 2. Distinguishing Minimization from Other Safeguards

| Safeguard | Core Question | What That Safeguard Does Not Solve on Its Own |
|---|---|---|
| Data minimization | Is this data truly needed at this component? | Does not replace access control and securing data that is still needed |
| Principle of least privilege | Which principal may perform which action? | An application with valid permissions can still be provided with too many attributes |
| Encryption | Who can read the data without the key? | Does not make redundant data necessary |
| UI data masking | Which parts can a screen viewer see? | Does not prevent full data from being sent in responses, logs, or exports |
| Using pseudonymous identifiers | Can a direct identifier be replaced with a reference? | Does not guarantee unlinkability or prevent re-identification |
| Retention limits | How long does the data still need to be kept? | Does not justify over-collection from the start |

For example, encrypting an entire HR profile and then copying it to 20 applications still creates 20 places storing that data. If only two applications need a personal address, a minimized design avoids providing that field to the remaining 18 applications while protecting the data in the two places where it is genuinely needed.

A plain hash of an email address also does not make the email anonymous data. The email space can be guessable, and the same hash value can correlate activity across systems. Pseudonymous references or keyed mechanisms can reduce certain risks, but linkability, access permissions, and auxiliary information still need to be managed.

## 3. Starting from Purpose and the Decisions to Be Made

### 3.1. Listing Attributes by Purpose

For each field, define the purpose, recipient, granularity, and required duration. The following table illustrates design questions, not a mandatory schema:

| Purpose | Data That May Be Needed | Data to Consider Avoiding |
|---|---|---|
| Linking a login session to an application account | Subject identifier scoped to the identity provider | Full HR profile |
| Sending account notifications | Appropriate contact address verified through the workflow | Home address or multiple phone numbers not used for notifications |
| Deciding access to a report | Permissions appropriate to the resource, tenant, and context | Full list of organization groups if only one specific permission is needed |
| Confirming an age condition | A condition verification result from a trusted source | Full date of birth or document images at every receiving application |
| Syncing accounts to SaaS | Fields actually required by the target system | All attributes in the source directory |
| Investigating anomalous sign-ins | Timestamp, outcome, event code, subject reference, and necessary context | Passwords, OTPs, tokens, or entire request bodies |

"Might be useful later" is not a sufficiently clear purpose to include a field in a default contract. When a new need arises, evaluate that change rather than exposing all attributes to all recipients upfront.

### 3.2. Reducing Granularity When a Result Suffices

If a service only needs to know whether a user meets a condition, it can be given the condition result instead of the raw data. For instance, a result stating "verified to meet the service's age threshold" reveals less than a full date of birth.

A reduced result still needs clear semantics: who verified it, which condition was checked, when it was checked, and whether it remains suitable for the current decision. An `eligible: true` field submitted by the browser itself does not replace trustworthy evidence. Data minimization does not allow bypassing source, integrity, or attribute freshness checks.

In ABAC, reduction must also preserve policy semantics. For example, replacing a department attribute with a permission flag can reduce shared data, but it is only valid if the issuer genuinely computes that flag according to an approved policy and the receiving system checks the proper usage scope.

## 4. Applying Minimization to Profiles, Authentication, and Account Recovery

### 4.1. An Identity Profile Is Not a Copy of a Complete Person Record

A directory serving IAM should have an attribute model tied to its function. HR, billing, or customer support data may need to exist in dedicated systems without being copied verbatim into the sign-in directory.

When adding a profile field, you must be able to answer who uses it, which workflow breaks without it, and where the authoritative source is. If an application only needs to display a name, do not grant read access to the entire profile out of data-fetching convenience.

Email addresses can change or be reassigned over an organization's lifecycle. Identity linking design should use the respective provider's identifier and rules rather than assuming email is always the single stable key. With OIDC, when handling account linking, `sub` must be treated within the scope of a verified issuer—do not use a bare `sub` to merge identities from different issuers.

### 4.2. Authentication and MFA

The choice of authentication method affects the types of data that must be processed. If a workflow uses a method that does not require a phone number, requesting a phone number from every user needs a separately defined purpose, such as an evaluated recovery channel. Contact information should not be added to forms simply because legacy systems used to do so.

However, removing a field without considering fallback flows can leave users unable to recover access. You must design the primary method, fallback method, contact-channel change verification, and anti-account-takeover controls together.

Authentication data also has its own protection requirements. Do not write raw passwords into profiles, logs, or tickets. Still needing to maintain password verification data does not mean replacing secure password storage mechanisms with a simple hash to "reduce data."

### 4.3. Identity Proofing and Source Documents

Some workflows require checking documents or highly sensitive identifying information. Separate the need to perform the check from the need to retain document copies long-term. An application receiving the outcome may only need an appropriate confirmation rather than storing document images from the verification workflow itself.

If a system must retain source data for a specific purpose, define its storage location, authorized access group, and corresponding retention period. Do not duplicate documents into technical logs, test environments, or support systems merely for debugging convenience.

## 5. Minimizing Claims in SSO and Identity Federation

### 5.1. Designing Per-Recipient Contracts

An IdP may know more attributes than a single application needs. When configuring SSO, define the claims permitted to be issued per client or service rather than configuring one massive shared claim set.

For example, a reporting portal may need an application identifier, tenant, and permission to view reports. It does not necessarily need phone numbers, dates of birth, salaries, or a list of every group the user belongs to. A user authenticating successfully does not mean the application needs to receive all of that person's data.

In OIDC, selecting scopes and configuring claims is part of the data-sharing contract. Do not automatically request additional `profile`, `email`, `phone`, or `address` scopes if the feature does not need them. An approved scope should also not be interpreted as a guarantee that all corresponding attributes are always returned; the application must properly handle the provider's contract and policies.

The ID token helps the client verify the authentication result; the access token serves resource access according to the corresponding contract. Do not use an ID token as a generic profile container and forward it to every API. When reducing optional data in a token, required fields of the protocol or profile in use must still be preserved and validated.

The following example only illustrates the intended business data elements for a recipient; this is not a complete token:

```json
{
  "subject_ref": "subject-for-report-portal-27",
  "tenant_ref": "tenant-demo",
  "permissions": ["reports:read"]
}
```

An actual token also contains protocol structure and security metadata such as issuer, audience, and expiration. The receiving system must still validate the token and check permissions on the specific resource. Merely having the string `reports:read` does not prove the user is authorized to read every report across every tenant.

A signed-only JWT typically has a payload readable by anyone holding the token; the signature protects integrity and does not encrypt the contents. Therefore, do not put unnecessary private data into a token assuming that an opaque-looking token string provides sufficient confidentiality.

### 5.2. Reducing Unnecessary Cross-Application Identity Linkability

A single identifier shared across all applications makes it easy to correlate activity across recipients. When compatible with integration requirements, use scoped identifiers instead of issuing a single global identifier with the same value everywhere.

OIDC supports pairwise subject identifiers: the `sub` value is differentiated by Sector Identifier. Because multiple clients can share a sector, this mechanism should not be interpreted as a guarantee that "every client always gets a different value." Nor should a pairwise `sub` be mistaken for absolute anonymity: the OpenID Provider can still correlate them, and other claims such as email can reveal the link. [OpenID Connect Core 1.0 — Pairwise Identifier Algorithm](https://openid.net/specs/openid-connect-core-1_0.html#PairwiseAlg).

If business logic requires linking accounts across applications, it must be done through an appropriate mechanism and authorization. Do not automatically merge profiles just by guessing that two emails, display names, or similar attributes belong to the same person.

## 6. Minimization in APIs and Provisioning

### 6.1. Server-Side Data Filtering

A UI may display only a name while the API still returns date of birth, address, and recovery data. That is display reduction, not sharing reduction. A user or component authorized to read the response can still obtain the fields hidden from the screen.

Use separate response models per feature and an explicit allowlist of fields. A conceptual processing flow might look like this:

```text
Authenticate caller
    → check permissions against specific tenant and object
    → read attributes needed for the feature
    → map to allowed response
    → record audit event using constrained schema
```

Do not directly serialize entire directory entities or internal profile objects to an API. A new field added to an entity should not automatically appear in every response or export.

The field allowlist also needs to be tied to authorization. Permission to read a display name does not imply permission to read account recovery information. Search APIs, bulk exports, and admin tools must also enforce this boundary, not just user-facing UI APIs.

### 6.2. Attribute Mapping per Target System

In provisioning, create mappings tailored to the receiving application's needs. One SaaS app might need an identifier, display name, and account status; another might also need an organizational attribute for authorization. Verify each requirement instead of copying a generic mapping containing the entire directory.

When removing a field from a mapping, do not assume old data at the target will automatically disappear. Some sync mechanisms retain existing values if a field is no longer sent. Check the connector's and target system's attribute update or deletion semantics, then verify state after the change.

Minimization also applies to workload identities. A service account typically needs a service identifier, a responsible owner, and appropriate permissions; it does not necessarily need a full copy of its creator's personal profile. Owner information must still be sufficient for auditing and managing the service account's lifecycle.

## 7. Preserving Auditability with Just-Enough Logging

### 7.1. Selecting Events and Attributes for Investigation

IAM needs visibility into sign-ins, MFA method changes, permission grants, permission revocations, and administrative actions. Minimization does not mean stopping logging those events. Instead, select fields sufficient to know what happened, when, to which entity, and with what outcome.

An illustrative event:

```json
{
  "event_id": "event-demo-934",
  "event_type": "authentication_failed",
  "occurred_at": "2026-10-12T02:10:00Z",
  "subject_ref": "audit-subject-61",
  "application_ref": "report-portal",
  "reason_class": "invalid_credential",
  "correlation_id": "flow-demo-82"
}
```

This is a condensed schema for illustration, not a complete list for every system. An abuse-prevention system may additionally require network source or device information, but must define the corresponding purpose, granularity, access controls, and retention period.

Internal event details are also not content permitted to be returned verbatim to unauthenticated callers. For example, a login response should not reveal whether an account exists simply because internal logs record the detailed cause.

Do not log passwords, OTPs, access tokens, refresh tokens, or session cookies. The OWASP Logging Cheat Sheet recommends excluding or appropriately handling data such as passwords, tokens, secrets, and sensitive personal data rather than writing them directly to logs. [OWASP Logging Cheat Sheet — Data to Exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

### 7.2. Controlling Less Visible Copies

Request tracing, error reporting, reverse proxies, support systems, and analytics tools can all inadvertently create extra copies of identity data. Reducing fields in the primary database is insufficient if middleware still logs entire headers or request bodies.

Build explicit event schemas and restrict data right at the point of emission. Merely masking data when displaying dashboards does not remove the raw copy in log storage. Temporary debugging features need appropriate scope, expiration, and controls so they do not become permanent data-collection channels.

Pseudonymous identifiers in audit logs still carry behavioral correlation value. If mapping back to a real identity is needed for incident handling, protect the mapping mechanism separately and restrict who may use it. Do not treat replacing an email with an internal code as eliminating all data protection obligations.

## 8. Reducing Data Across the Entire Lifecycle

### 8.1. Defining Retention Durations by Data Category

Active profiles, recovery data, entitlement history, and technical logs can have different purposes and retention periods. Retention policies must be defined for each category based on the organization's actual requirements and operational context; there is no single day count suitable for all IAM data.

Disabling an account does not mean immediately deleting all data. Some traces may still be needed for incident handling or auditing, but that also does not justify keeping every profile copy indefinitely. Distinguish between operational data still needed, historical data with a specific purpose, and data that can be removed.

Processes must account for caches, search indexes, analytics stores, exports, copies in SaaS apps, and backups. For backups, policies must clarify lifecycle, restore permissions, and how expired data is handled if a backup is restored. Do not promise that deleting a row in the primary database has instantly deleted every copy.

### 8.2. Preventing Legacy Data from Continuing to Be Issued

When an attribute is no longer needed by an application, stop issuing it in the corresponding claims, responses, and mappings. At the same time, check data already cached or stored at the recipient. Issued tokens may still carry old values until they expire or are handled by system mechanisms; removing a claim from future issuances does not automatically revoke every prior copy.

Test data should be synthetic data suited to the test scenarios rather than arbitrarily copied real profiles. If a support activity requires production data, provide only the necessary portion through controlled channels and permissions.

## 9. Example Design for a Reporting Portal

Suppose a reporting portal initially receives name, email, personal phone number, date of birth, home address, employee ID, and all directory groups from the IdP. The application stores the raw response in the users table and logs that response on every sign-in.

After functional analysis, the design team determines that the portal only needs account linking, name display, tenant identification, and report authorization checks. A more appropriate design could be:

| Component | Data Retained or Received | Rationale |
|---|---|---|
| IdP | Data needed for authentication and defined purposes | Do not issue all fields to the reporting portal |
| Portal account linking | Issuer-scoped subject identifier along with tenant when needed | Correctly identify the application account |
| Portal UI | Display name if required by the feature | Show the active account |
| Authorization component | Trusted permissions or attributes relevant to reports | Make decisions on the right resource and tenant |
| Audit log | Event, outcome, and references sufficient for investigation | Traceability without storing full profiles or tokens |

In this design, dropping unnecessary data does not eliminate token validation, tenant checks, or per-report authorization checks. At the same time, a plan is needed to handle redundant data stored previously; fixing only new payloads does not address historical copies.

Progress can be tracked via the number of fields without a clear purpose, number of data recipients, number of over-scoped mappings, and log inspection results for secrets. Do not pursue minimizing claim count at all costs: a claim required for security verification can be more important than shrinking token size.

## 10. Self-Check

**An application displays only the last four digits of a phone number, but the API returns the full phone number. Has sharing been minimized?**

No. The recipient of the response still receives the full data. Check whether the feature actually needs the full number and restrict the response server-side according to purpose and access permissions.

**Do encrypting profiles and setting strict access permissions replace reducing redundant data?**

No. Those measures protect existing data. Minimization decides which data actually needs to be collected, shared, or stored in each place from the beginning.

**Should permission-granting logs be deleted to reduce personal data?**

Do not arbitrarily delete traces still needed for defined audit and investigation purposes. Design appropriate log fields, access permissions, and lifecycles while avoiding logging full profiles or unnecessary secrets.

**What are the signs of a data-minimized IAM design?**

Every attribute has a clear purpose and recipient; every API, token, and mapping provides only appropriate data; data still needed is protected and has a defined lifecycle. The system still authenticates, authorizes, recovers, and audits properly while reducing unnecessary exposure and duplication of information.
