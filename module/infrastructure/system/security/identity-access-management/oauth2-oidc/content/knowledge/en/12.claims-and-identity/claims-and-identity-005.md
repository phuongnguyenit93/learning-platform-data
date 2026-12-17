# Profile Claims Are Different from Business Access Permissions

## Lesson Objectives

After this lesson, learners can distinguish user profile claims from business access permissions; explain the role of the `profile` scope in OpenID Connect (OIDC); identify which information should be used to display identity and which can participate in authorization decisions; and avoid granting permissions based solely on name, email, job title, or other profile attributes.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OIDC for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses applied to web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## Profile Claims and Business Permissions Answer Two Different Questions

After a user signs in via OIDC, the client can receive claims describing the user, such as name, avatar, language, or email. These claims help the application know whose information to display and personalize the interface. They do not by themselves answer which actions the user is allowed to perform in the system.

Business access permission is an authorization decision: whether a subject is permitted to perform a specific action on a specific resource in a specific context. For example: whether the user is allowed to view this customer record, approve a payment, edit organizational settings, or download financial reports.

| Concept | Core question | Example |
|---|---|---|
| Profile claims | How is the user described? | `name`, `given_name`, `picture`, `locale`, `preferred_username`. |
| Identity claims | Who is this subject within an issuer's scope? | `iss` and `sub` in an ID token. |
| OAuth scope | Which API access rights or permission groups is the client requesting? | `orders.read`, `calendar.write`. |
| Business role/permission | Which actions is the subject allowed to perform? | `invoice.approve`, `customer.record.update`. |
| Authorization policy | Is the action allowed for the current resource and context? | Only the assigned team lead may approve invoices belonging to their team under the defined limit. |

An application may know that a user's name is "Nguyen An" and that they have a company email, but that does not prove they are an accountant or authorized to approve invoices. Profile claims describe the subject; business permissions must come from an explicitly designed authorization mechanism and policy.

## What Is the `profile` Scope in OIDC Used For?

In OIDC, the `profile` scope requests access to the standard set of user profile claims. These claims may include:

- `name`, `given_name`, `family_name`, `middle_name`.
- `nickname`, `preferred_username`.
- `profile`, `picture`, `website`.
- `gender`, `birthdate`.
- `zoneinfo`, `locale`, `updated_at`.

The provider only returns claims for which data exists and sharing is allowed under its policy. Requesting `profile` does not guarantee that every claim will appear in the ID token or UserInfo.

The `profile` scope helps applications display information such as a greeting, account name, avatar, or language preference. It is not an administrative scope, does not grant permission to read business data, and does not turn the user into an employee, manager, or administrator.

Example authorization request:

```text
response_type=code
scope=openid profile
client_id=employee-portal
```

This request enables OIDC and asks for the profile claim group. It is not equivalent to:

```text
scope=employees.read payroll.approve admin
```

The scopes in the second example are system-defined API/application permission names, not the meaning of OIDC `profile`. They take effect only if the authorization server and resource server define, issue, and enforce them according to policy.

## Common Profile Claims Are Not Business Permissions

| Claim | Can be used for | Should not be inferred |
|---|---|---|
| `name` | Displaying the user's name. | Administrative or approval permissions. |
| `preferred_username` | Display account name or sign-in hint. | Roles, permission groups, or unique identity across multiple issuers. |
| `email` | Displaying contact address or sending notifications per policy. | Permission to access data just because the email belongs to a domain. |
| `email_verified` | Knowing whether the provider verified the email per its process. | That the user is a current employee or holds business permissions. |
| `picture` | Displaying an avatar image. | Photo-verified identity or account trust level. |
| `locale` | Selecting UI language. | Country of residence, physical location, or regional permissions. |
| `zoneinfo` | Suggesting display time zone. | Current geographic location or location-based access rights. |
| `birthdate` | Displaying date of birth or supporting age-gated workflows when justified and governed by policy. | Automatic legal eligibility or permission to access a service. |
| `website` | Linking a profile website. | That the website owner is authorized to administer the system. |

Some profile attributes may be self-asserted by the user, stale, or verified by the provider only to a limited extent. Even when an ID token is validly signed, the signature only confirms that the token came from the corresponding issuer and does not turn every claim into an authoritative source for every business decision.

## Identity Claims Differ from Profile Claims

In OIDC, the `iss` and `sub` pair is the foundation for a client to identify a subject within an issuer's scope:

- `iss` identifies the OpenID Provider that issued the ID token.
- `sub` identifies the subject at that issuer.

Applications should use the `(iss, sub)` pair as the external identity linking key. Do not use `email`, `name`, or `preferred_username` as a durable identifier because these values can change, collide, or be reused.

For example, two providers can both return `email=an@example.com` while having different `sub` values. They can be two distinct identities despite the matching email. Conversely, the same person can change their email while keeping the same `sub` at the issuer.

`sub` identifies the subject, but by itself is also not a permission. Knowing a user has subject `user-481` does not mean that user is permitted to access every record associated with that subject. The system still needs to map the subject to an internal account and apply authorization policy.

## Where Do Business Access Permissions Come From?

Business permissions may be represented by scopes, roles, permissions, groups, or policies depending on the architecture. Common sources include:

1. **Authorization server:** grants scopes or rights to the client in an access token based on grant, consent, and policy.
2. **Identity and access management (IAM) system:** manages roles, groups, employee relationships, and responsibility assignments from an authoritative source.
3. **Business application:** stores user relationships to organizations, projects, records, or resources and decides permissions in context.
4. **Resource server/API:** verifies the access token, checks scopes/permissions, and enforces policy before returning data or mutating state.

For example, an access token may carry the `invoices.read` scope. The API uses that scope to know the client is allowed to invoke the invoice-reading capability. However, the API still needs to check whether the user is permitted to read the specific invoice in the corresponding organization. Broad scopes should not replace per-resource permission checks.

### Scopes Are Not Necessarily Roles

A scope typically expresses the extent of what a client is permitted to request from an API. A role typically expresses the responsibility or authority position of a subject within a business domain. One role can map to multiple permissions; one permission can be granted through multiple roles or policies.

Example:

```text
Role: finance-approver
Permissions:
  - invoice.read
  - invoice.approve

OAuth scopes published by the API:
  - invoices.read
  - invoices.write
```

An API can use scopes to constrain the client's capabilities, and then use internal roles/permissions to determine whether the user is authorized to approve a specific invoice. Both layers of checks serve different purposes and should be combined under the principle of least privilege.

## ID Token, UserInfo, and Access Token Have Different Roles

OIDC defines the ID token for the client to verify authentication results and receive subject-related claims. The UserInfo endpoint returns claims about the user when the client calls it with an access token holding appropriate permissions. The access token is used by the resource server to decide whether to allow API access.

| Artifact | Primary consumer | Purpose |
|---|---|---|
| ID token | OIDC client | Verify authentication session and read requested identity/profile claims. |
| UserInfo response | OIDC client | Retrieve user claims from an endpoint protected by an access token. |
| Access token | Resource server/API | Verify permission to call resources, scopes, audience, and related constraints. |

Never use an ID token in place of an access token when calling an API. Never assume an access token is always a JWT or always contains profile claims. If the access token is opaque, the API may need introspection or another verification mechanism provided by the authorization server.

If a JWT access token contains claims such as `roles`, `groups`, or `permissions`, the resource server may use them only under the trust contract established with the issuer: verifying signature, issuer, audience, expiration, token type, and claim semantics. Never take a claim named `role` from an arbitrary token and automatically grant administrative privileges.

## Can Profile Attributes Be Used in Policy?

User attributes can be used in an Attribute-Based Access Control (ABAC) style policy, but only when the attribute has an origin, meaning, freshness, and trust level suited to the decision being made.

For example, `locale` can be used to choose the UI language; it should not decide which country's data the user is permitted to view. A `department` attribute may participate in policy if it comes from an authoritative HR system, is reliably synchronized, and has clear update rules. If `department` is merely a user-editable profile field, it should not be used to grant approval permissions.

Before using a profile claim in an authorization policy, answer:

- **Source:** Who issues or manages the attribute? Can the user modify it themselves?
- **Semantics:** What does the value mean, and is it defined consistently across providers?
- **Freshness:** When was the claim updated? How stale can the token be?
- **Scope:** Which issuer, tenant, organization, or resource does the attribute apply to?
- **Integrity:** Have the token and claim been verified for exact issuer, audience, signature, and expiration?
- **Consequences:** If the attribute is wrong or altered, what additional permissions could the user gain?

For sensitive decisions, look up attributes from an authoritative system or policy service rather than relying on long-lived profile claims in a token. It may be necessary to re-check organizational relationships, employment status, resource ownership, or current assignments at request time.

## Why Not Grant Permissions Based on Email or Job Title?

Some seemingly convenient rules are unsafe:

```text
if email ends with "@example.com":
    grant administrator

if name contains "Admin":
    allow configuration changes

if preferred_username starts with "manager":
    allow invoice approval
```

These conditions do not verify business roles. An email domain can include many user groups, contractor accounts, or service accounts. Emails can change or be reused. Display names and `preferred_username` can be chosen by users or changed by administrators.

A job title like "Manager" in a profile is also insufficient to determine permissions. A person may be a manager in one department yet have no authority over resources in another department. Permissions must be tied to specific scopes, relationships, and policies.

Instead of inferring permissions from profiles, map the `(iss, sub)` identity to an internal account, then look up roles/permissions and check relationships to the resource. If administrative privileges exist, they must be granted through a controlled governance workflow that is audited and revocable.

## Example: Employee Portal and Invoice Approval System

An employee signs in to an internal portal using OIDC. The client requests `openid profile email`. The verified ID token can provide `iss`, `sub`, `name`, and `email`; the application uses the name to greet the user and the email to display contact information.

When the user opens the invoice approval feature, the backend does not check the name or email domain. The backend executes these steps:

1. Verify the application session created from a valid OIDC result.
2. Identify the internal account via the linked issuer and subject.
3. Fetch current business permissions from IAM or an authoritative permission management system.
4. Verify the access token has the right audience and scopes allowing calls to the approval API.
5. Check whether the user holds the `invoice.approve` permission and is assigned to the organization/unit owning that specific invoice.
6. Check additional conditions such as approval limits, invoice status, separation of duties, and recent authentication requirements.
7. Execute the approval only when all conditions pass; log an audit event capturing subject, resource, and decision.

Thus, profile claims help display and identify the user; scopes constrain the client's API calling capabilities; and roles/permissions together with policies determine permission to execute business actions. No single layer replaces all the others.

## Example: Profile Claims Can Change

Suppose a user has claims `preferred_username=an.nguyen` and `email=an@example.com`. Later, the user changes their username and email address. If the application uses email as its primary key or infers permissions from the username, profile changes can cause account-linking errors or grant unintended permissions.

If the application links the account via `(iss, sub)`, display changes do not alter the subject's identity. Business permissions remain managed in the IAM system and application, and can be revoked independently of the profile. This is why display data must be separated from the source of authorization decisions.

## Common Design Mistakes

| Mistake | Risk | Proper design |
|---|---|---|
| Treating `profile` scope as application access rights | Users are mistakenly assumed to have business permissions. | Use `profile` for profile claims; define separate API scopes and policies. |
| Granting admin for company-domain emails | Contractors, old accounts, or wrong-role accounts may receive elevated rights. | Map identity into IAM and grant permissions through a governance workflow. |
| Using `name` or `preferred_username` as account key | Renaming or name collisions can mis-link accounts. | Use `(iss, sub)` as the external identifier. |
| Trusting role claims from an unclear token source | Tokens from another issuer/audience could be used to escalate privileges. | Verify tokens and use claims only under a specific issuer/resource server contract. |
| Using an ID token to call an API | Confusing authentication tokens with authorization tokens. | Send an appropriate access token to the resource server. |
| Checking only scope and skipping resource checks | A user with general rights can access records outside their scope. | Combine scopes with permissions and per-resource checks. |
| Using stale profile claims as the basis for permissions | Employees who switched departments or lost rights retain rights in old tokens. | Use authoritative data, limit token lifetimes, and check current status when needed. |
| Treating a token signature as proof that every claim is business-authoritative | Claims are valid regarding issuer origin, but unsuitable for policy semantics. | Verify source, semantics, scope, and freshness of attributes. |

## Checklist for Separating Profile and Business Permissions

- Does the application use `profile` for display/personalization rather than granting permissions?
- Are external identities linked using issuer and subject?
- Are ID tokens, UserInfo, and access tokens separated according to their proper purposes?
- Are API scopes defined separately and enforced by the resource server?
- Do roles/permissions have a clear granting authority, revocation process, and audit trail?
- Do access decisions check the necessary resource, tenant, organization, and context?
- Are profile claims used in policy only when their source, semantics, and freshness are appropriate?
- Are email, display name, photo, locale, or job title mistakenly used as proof of permissions?
- Are tokens verified for issuer, audience, signature, and expiration before reading claims?
- When business permissions change, does the system have a mechanism to update/revoke them promptly?

## Self-Check

1. What does the `profile` scope in OIDC request? Why does it not grant business permissions?
2. How do the `name`, `email`, and `preferred_username` claims differ from `iss`/`sub`?
3. Why is a company-domain email insufficient for granting administrative permissions?
4. How do scopes, roles, permissions, and authorization policies relate to one another?
5. When can a profile attribute be used in ABAC? Which factors must be verified?
6. Why should a resource server not check only scopes while ignoring permissions on specific resources?
7. Describe how an employee portal uses profile claims to display a name while using IAM/policies to decide invoice approval permissions.

When designing OAuth 2.0/OIDC, use profile claims to describe and personalize the user experience, use issuer/subject identifiers to link the right account, and use scopes together with roles/permissions/policies to control actions. Include profile attributes in authorization decisions only when their source and semantics are clearly established; never infer permissions from information created primarily for display.
