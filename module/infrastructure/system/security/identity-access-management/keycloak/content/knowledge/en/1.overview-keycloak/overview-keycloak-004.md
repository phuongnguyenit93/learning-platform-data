# Responsibilities Belonging to Keycloak vs. Responsibilities Belonging to Applications

Keycloak centralizes identity management and login flows, yet applications must still protect their own data and business actions. A sensible boundary prevents two design mistakes: rewriting identity capabilities that already exist, or assuming every request arriving at an application is safe simply because Keycloak is deployed.

Consider a training platform with Keycloak, a learner portal, and a course management API. Keycloak knows which account just authenticated. The API knows which course belongs to which organization, who owns the course, and whether its current state permits editing. Both kinds of information must be combined when handling a request.

## 1. Responsibility Split Table

| Concern | Keycloak and identity admin team | Application and development team |
|---|---|---|
| Login | Orchestrate authentication flows, factors, SSO, and linked IdPs per config | Initiate and handle protocol flows with an appropriate library; create secure app sessions |
| Accounts | Manage or link identities, credentials, and account status | Link the authenticated principal to the required business profile |
| Clients and tokens | Configure clients, issue tokens, manage signing keys and lifetimes | Configure clients properly; use the right token type; validate tokens on the receiving side |
| Roles and groups | Manage roles, groups, and agreed claim mappings | Interpret permissions in the context of specific functions and resources |
| Authorization | Can store policies and evaluate decisions when using Authorization Services | Ensure decisions are enforced across every relevant access path |
| Sessions and logout | Manage SSO sessions and handle logout per configured protocol capabilities | Destroy local sessions/cookies and handle logout notifications if integrated |
| Data | Store or link appropriate identity data | Own courses, transactions, orders, learning progress, and business rules |
| Logging | Record identity/admin events per configuration | Record business events and resource-level access decisions |
| Operations | Protect, monitor, back up, and maintain availability of the identity service | Protect, monitor, and maintain applications; handle integration errors properly |

This is the division of labor for the example system. "Belonging to Keycloak" means the capability sits in the identity service, while still requiring proper configuration and operation. A feature existing in the product does not mean every needed policy is enabled or configured appropriately.

## 2. Identity Authentication Does Not Complete Business Authorization

**Authentication** verifies an identity or credentials. **Authorization** decides whether a principal may perform an action on a resource in the current context.

For example, instructor An logs in successfully and holds the `instructor` role. When An submits a request to edit course 123, the API must still answer:

- Does course 123 belong to an organization An is permitted to manage?
- Is An assigned to manage this course?
- Is the course locked for content or currently under review?
- Is the requested operation editing a draft, publishing, or deleting data?

These conditions depend on business data. A token having a valid signature and containing a role provides only one input to the decision.

A language-independent representation:

```text
principal = validate_access_token(request.token)
course = load_course(request.course_id)

require(principal has permission to edit courses)
require(principal is permitted to access course's organization)
require(principal is assigned or has appropriate admin rights)
require(course is in an editable state)

apply_change(course, request.change)
record_business_event(principal, course, "course.updated")
```

This pseudocode illustrates where responsibilities sit, not a runnable library. In real systems, queries and updates must also ensure consistency so state or permissions do not change adversely between check time and write time.

## 3. Centralized Policies Still Need an Enforcement Point

Keycloak Authorization Services can provide a place to manage policies and evaluate permissions. The documentation distinguishes the **Policy Decision Point — PDP**, where decisions are evaluated, from the **Policy Enforcement Point — PEP**, where access is blocked or allowed. The resource server must have an appropriate enforcement point; merely creating permissions in the admin UI does not protect application endpoints automatically. [Keycloak Authorization Services — Architecture](https://www.keycloak.org/docs/latest/authorization_services/#_architecture).

You can choose to evaluate part of the permissions in Keycloak or evaluate them inside the application. Whichever option you choose, clarify:

1. Where are policies stored and who may modify them?
2. Where is data such as organization, ownership, and resource state provided from?
3. At which point is the allow/deny decision enforced?
4. What happens if the decision or input data cannot be retrieved?

In the training example, the `instructor` role can be managed centrally, while the relationship "An is assigned to course 123" lives in the application database. If that relationship is pushed to the policy engine, the team must design synchronization and handle latency. Do not create two independent sources of truth and assume they always stay identical.

## 4. Tokens Issued by Keycloak Must Be Validated by the Receiver

Tokens cross network boundaries and can be sent by a buggy client or an untrusted party. The API is responsible for validating tokens according to its protocol and trust configuration.

For JWT access tokens, baseline checks include the signature and accepted algorithms, expected issuer, appropriate audience, and lifetime. The API must also check the scopes/roles/permissions required for the request. Specific conditions must follow the token type and deployed profile; do not enforce a single `typ` header across every token from every provider. [RFC 9068 §4 — validating JWT access tokens in the RFC profile](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

For example, an API that trusts only the `learning` realm should not accept tokens from the `testing` realm just because both realms run under the same domain name. Similarly, a token meant for a profile API is not implicitly usable at a payment API.

The right separation of responsibilities here is:

```mermaid
flowchart LR
    K[Keycloak issues access token] --> C[Client holds and sends token]
    C --> V[API validates token]
    V --> P[Check permissions and business context]
    P --> D[Read or modify data]
```

Keycloak manages the signing key lifecycle; the API or authentication library manages fetching/caching public keys and handling key rotation per the integration design. Decoding the payload to view JSON is not signature verification.

Validation at an API gateway can help provide common protection. If the backend has alternative access paths, or the gateway lacks awareness of course-specific permissions, the system still needs enforcement where full context exists and cannot be bypassed.

## 5. Centralized Identity, Separately Owned Business Data

An application should maintain a stable link from an authenticated identity to its own profile. With OIDC, the issuer and subject pair provides the identifying context; email or display name can change and should be treated according to their intended purpose. OpenID Connect scopes `sub` within the issuer. [OpenID Connect Core — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Illustrative example in an application database:

```text
external_identity
  issuer:  https://sso.example.com/realms/learning
  subject: user-7f3a
  learner_id: 8421

learner_profile
  id: 8421
  preferred_language: vi

course_enrollment
  learner_id: 8421
  course_id: 123
  progress_percent: 40
```

These table names and identifiers are invented for the example. The point is to show that learning progress belongs to the training data model, while the identity link locates the right principal.

Stuffing all learning progress, transactions, or owned resource lists into user attributes/tokens creates update coupling and unnecessary token bloat. Agree on which data serves identity and which must be read from the business store when making access decisions.

Deleting an account in Keycloak also does not automatically determine that all application transactions must be deleted. Profile lifecycles, anonymization, and business audit trails require a coordinated workflow tailored to actual system requirements.

## 6. SSO Session, App Session, and Tokens Are Distinct States

Keycloak has an SSO login session. An application may have its own local cookie and session. Issued access tokens have their own lifetimes and validation rules. Acting on one state does not guarantee the remaining states vanish immediately.

Keycloak supports session administration and mechanisms to propagate logout to clients as configured. Applications must integrate and handle the corresponding mechanism if local sessions are expected to end alongside SSO. [Keycloak Server Administration — Managing user sessions](https://www.keycloak.org/docs/latest/server_admin/#_user-session-management).

Consider a scenario where an admin locks An's account at 10:00. An API that only validates JWTs locally does not automatically know about the change that just occurred on the identity server. If the token remains valid under the conditions the API checks, requests may still be accepted for some period.

The system must clearly define revocation requirements: acceptable delay window, token lifetimes, online status checks, or additional revocation mechanisms if used. Do not describe "logout" as a guarantee that every token copy across every service becomes invalid immediately.

A useful coordinated test case is logging into two applications, executing logout, and then checking the SSO session, each application session, and API calls using the old token separately. Expected results must be documented upfront according to the chosen design.

## 7. Problems Applications Must Still Solve

Keycloak does not handle safe database queries, input validation, XSS prevention, CSRF protection for cookie-authenticated actions, or upload controls on the application's behalf. These concerns sit along the application's data-handling path.

Likewise, login-attempt rate limiting at the identity service does not replace abuse limiting on an email-sending or report-export API. Those involve different resources, costs, and attack models.

In login integration, both teams must align on callbacks, redirect URIs, issuer, audience, client type, and how client credentials are protected. A secret only has security value where it can be kept confidential; bundling a secret into code distributed to a browser does not provide that capability.

## 8. Operational Coordination and Fault Isolation

| Situation | Primary investigation responsibility |
|---|---|
| Account fails authentication step | Check flow, account status, and authentication source on the identity side |
| Keycloak returns a result but app callback fails | Check both client configuration and the application's protocol handling |
| API rejects the token | Compare the sent token, the issuer/audience trusted by the API, clock time, and verification keys |
| User edits another organization's data by mistake | Check the permission enforcement point and organization-scoped data queries |
| Login succeeds but no course edit history exists | Check business logs; login events do not replace data-modification events |

The operations team needs to know how Keycloak unavailability impacts new logins, token refreshes, and online permission decisions. An API performing local JWT verification may continue serving some requests using valid tokens and cached keys; that does not guarantee all application features keep working.

Responsibility boundaries should be written down as verifiable behaviors: who issues identities, who verifies messages, who decides permissions, and who blocks denied requests. When these four duties have clear owners, Keycloak and the application work together as a complete protection mechanism for every feature.