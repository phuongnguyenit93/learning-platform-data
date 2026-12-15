# Identity Attribute Minimization

## 1. What Is Identity Attribute Minimization?

**Identity attribute minimization** is limiting the identity attributes collected, processed, transmitted, and retained to what is necessary for a specific purpose. In an IAM system, the question is not just "can the application obtain this data?", but also "which feature does the application need this data for, for how long, and at what granularity?"

An account may be associated with a full name, email, phone number, date of birth, organizational unit, job title, permission groups, devices, and many other attributes. The fact that an identity store holds that data does not mean every application signing in via SSO needs to receive the entire profile.

For example, an internal learning portal needs to recognize the same person across multiple sign-ins to save progress. It may need a stable application-scoped identifier, but it does not necessarily need date of birth, home address, or phone number. If a notification feature genuinely uses email, email should be supplied specifically for that feature rather than automatically placed into every token and log.

Minimization reduces the data exposed when a token, application, or log suffers an incident; reduces cross-system activity correlation; and reduces the number of copies that must be updated, revoked, and processed when the account lifecycle changes.

This is not about deleting all attributes or depriving the system of enough information to authenticate, authorize, and audit. The goal is **enough information for the permitted decision, within an appropriate scope and duration**.

## 2. Types of Data to Include in Scope

In IAM, identity attributes are not limited to profile information entered by the user.

| Category | Examples | Questions to Ask |
| --- | --- | --- |
| Identifiers | Subject ID, employee ID, email | Does the recipient need stable recognition or real-world identity? |
| Profile | Full name, date of birth, address, photo | Which feature uses each field and to what granularity? |
| Organizational attributes | Department, unit, job title, manager | Is the raw value needed or only an eligibility result? |
| Entitlement attributes | Roles, groups, entitlements | Does it need permissions for this app or all permissions across the organization? |
| Authentication context | Auth timestamp, assurance level, method used | Does the access decision require this information? |
| Access context | Device, location, risk signals | Does the decision need detailed signals or only an evaluated status? |
| Derived data | Of age, belongs to eligible group, employment status | Does the derived result itself disclose sensitive information? |

Credentials such as passwords, private keys, workload secrets, and recovery material require separate protection mechanisms; do not treat them as ordinary profile fields to distribute to applications. An application relying on an IdP for authentication normally does not need to receive the password or MFA code the IdP used.

Even a boolean value can be sensitive. `eligible_for_benefit=true` can reveal membership in a particular group of individuals. Therefore, "fewer bytes" does not automatically mean sufficient risk reduction; consider meaning, recipients, and combinability with other data.

## 3. Minimization Across Multiple Dimensions

### 3.1. Attribute Count

Do not collect or issue a field simply because a form, SDK, or schema supports it. If a learning progress tracking feature only needs a subject, adding date of birth creates no value for that feature.

### 3.2. Granularity

A decision may only need to know "at least 18 years old" rather than day, month, and year of birth; or "device complies with policy" rather than an entire device inventory report. If an authoritative party has already evaluated the condition, the consuming party may only need the protected result along with necessary source and validity information.

Switching to derived results does not automatically eliminate risk. The issuer may still need to process the raw data, and the recipient must understand the scope, trustworthiness, and evaluation time of the result. Do not create a sourceless boolean and treat it as authentication evidence.

### 3.3. Recipient Scope

An attribute needed by an HR system is not automatically needed by a learning portal, time-tracking tool, or analytics provider. Sharing permissions must be tied to specific applications, APIs, and purposes.

### 3.4. Lifetime

Data needed at decision time does not necessarily need to be stored in a profile, session, or long-term analytics store. It can be read from an authoritative source when needed, held in a bounded cache, or recorded as minimal decision evidence instead of copying full attributes.

### 3.5. Linkability

A global ID sent to every application allows them to correlate the same user's activity. Using application-scoped or federation-domain-scoped identifiers can reduce unnecessary correlation. However, email, phone number, the same avatar image, or rare attributes can still recreate the link even when IDs differ.

### 3.6. Accessibility

Just because one authorization component needs to read an attribute does not mean every controller, support service, and operations staff member needs access. Restricting data internally within an application is also part of minimization.

## 4. Starting from Purpose and Decisions to Be Made

### 4.1. Writing Sufficiently Specific Purposes

"To support user experience" is too broad to decide which fields to keep. Clearer purposes include:

- Recognizing an account across sign-ins to save learning progress.
- Checking access permissions for courses belonging to the current organization.
- Sending notifications requested by the user or a business workflow.
- Recording evidence for permission administration actions.

For each purpose, identify the decision or outcome to be produced. If no component uses an attribute to fulfill a defined purpose, it is a candidate for removal from the data contract.

### 4.2. Tabulating Attributes per Consumer

Example for an internal learning system:

| Purpose | Data to Consider | Minimal Option | Data Not Automatically Needed |
| --- | --- | --- | --- |
| Sign-in and associating progress | Account identifier | Stable app-scoped subject with trusted issuer | Date of birth, phone number, global employee ID |
| Displaying greeting | Display name | Display name if genuinely needed; alias may be allowed | Full HR profile |
| Determining permitted courses | Organizational relationship and entitlements | Verified tenant context and course-related permissions | All enterprise groups |
| Sending notifications | Destination address | Email at the notification service when required by feature | Email in every access token or metric |
| Auditing permission changes | Actor, target, and change | Identity references, action, outcome, timestamp, required evidence | Verbatim copy of token and full profile |

This table does not mean every implementation must use these fields. Check the actual needs of each feature and resource protection constraints. For instance, a tenant identifier may be essential to prevent cross-organization access; do not remove it just to make tokens shorter.

### 4.3. Documenting Both Source and Lifecycle

A retained attribute should have a responsible owner, authoritative source, recipients, purpose, granularity, update rules, and retention period. Distinguish "needed at check time" from "needed to be stored for later use."

For attributes used in authorization, also document required freshness and how missing or unverifiable values are handled. These are inputs to access control, not merely decorative profile information.

## 5. Choosing Identifiers Just Sufficient to Recognize Users

### 5.1. Do Not Default to Email as the Account Key

Email can change, can be reassigned, and often carries identifying meaning outside the application. Using email as the primary key also forces many systems to sync it into logs, data relationships, and tokens.

An internal identifier or IdP-provided subject may be more suitable for account linking, provided you understand the namespace and stability guarantees the provider commits to. In OIDC, applications usually need to process the subject within the context of a verified issuer; do not assume the same `sub` string from two different issuers represents the same person.

In multi-tenant systems, verify and preserve tenant boundaries consistent with the identity model. Do not infer the tenant from a request parameter that is not bound to the current identity or access permissions.

### 5.2. Application-Scoped Identifiers

Each application can be issued a different reference to the same account in the identity store. Pairwise or scoped subject models supported by identity systems help reduce using a single ID to join data across recipients that do not need to share identities.

```text
Account in identity store
  ├─ learning portal:  subject-learning-A17
  ├─ support tool:     subject-support-K92
  └─ other app:        subject-app-M35
```

This illustrates identifier scoping, not an ID generation algorithm. Do not invent an email hash and assume you have created a secure, stable, unlinkable identifier. Generation, mapping, key management if any, configuration changes, and account recovery must follow a controlled design.

Different subjects also do not guarantee that applications cannot recognize the same user if they still receive the same email or distinctive attributes. Identifier minimization must go hand in hand with minimizing remaining attributes.

### 5.3. Distinguishing Pseudonymity from Anonymity

Replacing an email with a pseudonymous ID can still allow correlating activity history or tracing back via a mapping table. Hashing a guessable value can also be matched by testing candidates.

Therefore, do not label data as anonymous simply because full names are removed. Consider linkability, auxiliary data sources, and who can access the mapping. The mapping table, if needed, should be protected and authorized separately rather than copied into every system.

## 6. Applying Minimization to Tokens, Claims, and Identity Federation

### 6.1. A Token Is Not a Profile Copy

Tokens often pass through browsers, gateways, APIs, and error handlers. Every extra claim increases the places where data appears. A signed JWT does not make its payload secret; parties holding the token string can usually read the payload if the token is unencrypted.

Before placing an attribute in a token, determine the recipient, purpose, data type, validity duration, and where the data may be stored. Do not stuff all groups or the HR profile into every token so applications can pick what they want.

Example of an overly broad payload for a learning portal:

```json
{
  "sub": "global-employee-1842",
  "email": "learner@example.org",
  "phone_number": "+84000000000",
  "birthdate": "1995-01-01",
  "home_address": "illustrative-address",
  "employee_number": "EMP-1842",
  "manager_email": "manager@example.org",
  "all_enterprise_groups": ["group-a", "group-b", "group-c"],
  "learning_role": "learner"
}
```

This is only an example of fields that may be over-issued, not a complete or valid token for use. If the purpose is sign-in and account recognition, the identity contract may only require the subject plus essential protocol claims. Permissions for which courses can be taken can be looked up separately by the business service.

A leaner illustrative identity payload:

```json
{
  "iss": "https://id.example.org",
  "sub": "subject-learning-A17",
  "aud": "learning-portal",
  "iat": 1760000000,
  "exp": 1760000300
}
```

This payload illustrates the idea of narrowing data, not a complete OIDC implementation template; required claims and checks also depend on the flow and libraries used. Do not use an ID token as an API access token or drop protocol security constraints just to reduce field count.

### 6.2. Issuing Attributes Strictly per Recipient

Mechanisms such as scopes, claim release configuration, userinfo endpoints, and audience can help restrict issued data. However, requesting a narrow scope does not guarantee every product automatically strips extra claims. Inspect the data actually issued and returned by each endpoint.

The IdP should have an attribute contract per application or group of applications with a defined shared need. Applications should also restrict fields ingested into internal models and returned externally. Do not control only one side and assume downstream layers will preserve the scope on their own.

An application being allowed to read an attribute does not mean every downstream API is allowed to receive it. When calling another API, use credentials and data intended for that recipient; do not forward the raw token or entire principal across a service chain for convenience.

### 6.3. Fetching Additional Attributes Only When Needed

If a notification feature needs an email, it can fetch the email through an authorized access path at the time of use or delegate destination address handling to the notification service. This reduces the number of places carrying email, though you must consider availability, latency, caching, and access permissions of the attribute endpoint.

Do not shift from "every token contains the profile" to "every service has an API reading the full profile." Both widen data exposure. Supplementary endpoints must restrict by caller, queried user, data fields, and purpose.

## 7. Minimizing While Keeping Authorization Accurate

### 7.1. RBAC: Application Permissions Instead of the Whole Org Structure

An application only needs to know whether a user has permission to read materials or administer courses—it does not necessarily need all enterprise groups. Source groups can be mapped to application-specific roles or permissions at an authoritative component.

The mapping process must preserve semantics and scope. Do not collapse every administrative type into a single global `admin` role just to shrink data; doing so erases permission boundaries and can cause over-privileging.

### 7.2. ABAC: Minimal Attributes for a Specific Decision

A policy allowing profile edits within the same tenant may need subject, tenant context, resource tenant, and operation permission. Another policy needs to know whether a user belongs to an eligible group. Two decisions do not automatically need the same input profile.

A policy decision point can read detailed attributes and return `allow`/`deny` along with required obligations to the enforcement point. Then the application may not need to receive the raw data. However, the outcome must be bound to the exact subject, action, resource, context, and expiration; do not reuse a generic `allow` for every subsequent operation.

```text
Authoritative attribute source
  → decision component reads fields needed for policy
  → decision is bound to the specific request
  → enforcement component receives outcome and required obligations
```

This is separation of responsibilities, not an automatic guarantee against data leakage. The decision point, its cache, and its logs still belong within the minimization scope.

### 7.3. Never Trade Off Provenance and Freshness

A claim with fewer fields that is self-asserted by the client cannot replace a trustworthy attribute from an authoritative source. For data such as employment status, tenant membership, or entitlements, you must know the issuer and freshness level appropriate to the risk.

If a policy requires an attribute that is missing, expired, or unverifiable, handle it according to the designed contract. Do not default to "missing means allowed," do not infer values from email or display name, and do not pull an unbounded stale value from the session to avoid an error.

Short token lifetimes can reduce the window of carrying stale data, but do not automatically ensure immediate permission revocation. Consider sessions, caches, attribute APIs, and update/revocation mechanisms across the entire decision path.

## 8. Provisioning and Data Lifecycle

### 8.1. Provisioning Only Fields the Target System Needs

A provisioning connector should not sync every field just because the target schema has columns for them. For each application, identify fields for account creation/linking, fields for permissions, fields for contact, and optional fields.

If the target needs an external identifier to match accounts, an appropriate integration identifier can be used instead of government ID numbers or global employee IDs. The mapping must be stable enough to update and deprovision the right person, avoiding duplicates or mis-linking when display attributes change.

### 8.2. Tracking Where Copies Are Created

An attribute can appear in the identity store, application, session, cache, provisioning queue, dead-letter queue, support tickets, data exports, and backups. Merely removing it from the UI does not make those copies vanish.

When retiring a field, check the issuer, consumers, storage schemas, and data export paths. Deleting or discontinuing copies must follow the system's lifecycle and retention constraints; do not arbitrarily delete evidence or data with a valid retention requirement.

### 8.3. Inactive Accounts

Locking or deleting login rights does not automatically remove profile data in downstream applications. Distinguish revoking access, disabling an account, deleting attributes no longer needed, and retaining necessary audit references.

Minimal references may be retained to explain a past operation while restricting detailed profiles, if aligned with defined retention needs. Do not use a single `disabled` flag to assume all data lifecycle work is complete.

## 9. Sessions, Logs, Audits, and Analytics

### 9.1. Sessions and Internal Models

Do not serialize the entire principal object or IdP response into the session purely for convenience. Sessions need data serving current features and decisions, with an appropriate lifetime. A large, stale profile copy in the session both increases exposure and risks policies using outdated information.

Separate security models from DTOs returned to the UI. The backend may need tenant context or authentication metadata to make decisions, while the UI does not necessarily need to receive all those fields.

### 9.2. Operational Logs

Record structured events with permitted fields instead of logging raw requests, tokens, principals, or profiles. A token verification error is not a reason to print the token to logs; a claim mapping error also does not require dumping the entire profile.

An illustrative audit event:

```json
{
  "event_type": "role_assignment_changed",
  "actor_ref": "actor-internal-7",
  "target_ref": "subject-internal-42",
  "action": "grant_learning_editor",
  "resource_scope": "course-scope-12",
  "result": "success",
  "timestamp": "2026-01-15T08:30:00Z",
  "request_ref": "request-example-52"
}
```

This is a minimal field example for one scenario, not an audit schema sufficient for every business process. Some cases require before/after values, policy version, approver, or additional authentication evidence. Keep the evidence needed to explain the operation, but do not copy tokens, emails, phone numbers, and full profiles when that data does not serve the audit purpose.

`actor_ref`, `target_ref`, resource scope, and action history can still identify or correlate a person's activity. Enforce authorization, query limits, export controls, and retention periods; using references does not turn audit logs into anonymous data.

### 9.3. Metrics and Analytics

Aggregate metrics usually need service group, action, and outcome—not email or user ID as labels. High-cardinality identifiers generate excessive time series and spread personal data into monitoring infrastructure.

For behavioral analytics, consider aggregated data, time granularity, and whether per-person history needs to be kept. Separate IAM operational purposes from product analytics; having login data in a system does not automatically make every secondary use necessary.

## 10. Enforcement via Data Contracts and Allowlists

### 10.1. Explicitly Allowing Each Field

An attribute contract should specify the application/recipient, purpose, required attributes, optional attributes, source, freshness, and retention period. Allowlists prevent newly added IdP attributes from automatically flowing to every application.

An illustrative contract for a progress-tracking feature:

```yaml
purpose: track_learning_progress
consumer: learning-progress-service
required:
  - trusted_subject_reference
  - verified_tenant_context
optional: []
profile_storage: none
```

This is not a standard configuration for a specific IAM product. Field names express design intent; mapping from verified claims must follow the actual architecture. If a feature needs other data to enforce proper access control, add it with justification rather than applying this list mechanically.

### 10.2. Verify First, Then Narrow Data for the Consumer

A sound sequence is:

```text
Receive identity data
  → verify against protocol, trusted source, and recipient
  → build security context with validated semantics
  → enforce access control using required attributes
  → construct separate model/DTO from field allowlist
  → pass or store only the data the feature needs
```

Do not strip claims required for verification before the security component processes them and then treat the remainder as a trusted identity. Do not modify a signed token's payload to "remove extra fields" and forward it as the original token; change issuance configuration, issue an appropriate token, or build an internal model that is not a substitute credential.

### 10.3. Blocking Side-Channel Leaks

Even when the primary API has a minimal DTO, profiles can still leak through debug endpoints, error handlers, tracing, caches, or auto-serialized objects. Control these data egress points under the same contract.

Allowing a new attribute should be a deliberate change: document the purpose, update the contract, evaluate the consumer, and verify actual payloads. Do not use wildcards such as "copy all claims" in a mapping layer and expect every recipient to discard redundant data on its own.

## 11. Illustrative Scenario: Narrowing Profiles in a Learning Portal

Initially, a learning portal receives from the IdP a profile containing email, phone, date of birth, address, employee ID, manager, and all groups. Middleware stores the raw profile in the session; the error handler also logs the profile on errors.

A functional inventory shows that saving progress only requires account recognition; course access requires tenant context and relevant entitlements; notifications require an email address at the sending service only. None of these features need date of birth, home address, or groups from other applications.

The implementation team updates the claim release contract for the learning portal, uses an appropriately scoped subject, and retains essential protocol claims. The authorization service supplies course-related entitlements; the notification service accesses destination addresses under a separate contract. Sessions hold only necessary references and context, and UI DTOs do not serialize the principal.

During the transition, the team checks linkage with existing accounts. Changing the subject or mapping without a plan could cause the system to create new accounts and lose users' progress links. Migration must ensure the right person is matched, avoiding mis-attaching accounts by duplicate or reassigned emails.

The team also stops logging profiles and handles legacy copies under the defined retention policy. Fixing only new tokens will not address data remaining in old sessions, caches, or historical logs.

The outcome to verify is that sign-in and progress still work, tenant boundaries and course permissions remain intact, while each recipient retains only data serving its function. Do not measure success solely by shorter payloads.

## 12. Scenarios to Test in Design

| Scenario | Expected Behavior |
| --- | --- |
| IdP adds a new profile field | Does not automatically appear in DTOs/tokens of unauthorized consumers |
| User changes email | Account linkage and progress are not mis-associated just because contact address changed |
| Token lacks an attribute required for policy | Handled safely per contract; never defaults to allow |
| User belongs to another tenant | Access boundaries remain enforced even after profile narrowing |
| A role is revoked | New decisions reflect permission lifecycle per design, not stale copies indefinitely |
| Claim mapping or token validation error | Logs contain diagnostic info needed, without tokens or full profiles |
| Account is disabled | Access revocation and attribute lifecycle handling execute as explicit tasks |
| Consumer requests an additional attribute | Purpose, scope, source, and duration are established before expanding contract |

These scenarios help verify the completeness of a minimization design. They do not replace verifying actual permissions or protocol security testing in the deployed system.

## 13. Misconceptions That Lead to Mistakes

- Assuming that once data is encrypted, you can collect and keep as much as you want. Encryption protects existing data; it does not prove that data is necessary.
- Removing tenant context, audience, or source metadata just to shorten tokens. Some data is essential for identity protection and accurate authorization.
- Keeping global email across all applications and assuming different subjects alone prevent correlation.
- Removing attributes only from the UI while sessions, logs, caches, and provisioning pipelines keep them intact.
- Treating an email hash as proof that data is anonymized.
- Replacing a raw attribute with a boolean and ignoring the boolean's provenance, validity, and sensitive meaning.
- Mapping all enterprise groups into every token for development convenience.
- Storing full tokens for auditing instead of designing audit records with a clear purpose.
- Treating token expiration as the retention limit for all data copies.
- Dropping attributes without checking consumers, causing policies to default wrongly or breaking account links.

Identity attribute minimization is an end-to-end design decision from the identity source through tokens, applications, access controls, and operational data. Every retained attribute needs a clear purpose, recipient, and lifecycle; every removal must preserve necessary authentication, authorization, and audit capabilities.
