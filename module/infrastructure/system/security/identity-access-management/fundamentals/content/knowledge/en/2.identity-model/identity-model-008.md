# Anonymous identity

A person who has not signed in can still read public documentation, add products to a shopping cart, or submit a contact form. The system must handle those requests even though it has not yet established an account identity for the visitor.

In IAM, **anonymous identity** usually refers to the representation of a subject that the application has not authenticated or bound to a known account identity. This representation helps the application enforce policies, manage certain temporary states, and record activities within an appropriate scope.

However, "anonymous" does not have a single meaning. Not being signed in does not guarantee unidentifiability. A guest session cookie can link multiple activities together. A pseudonymous account can be fully authenticated even though the application does not know the user's legal name.

Understanding these boundaries helps design public permissions, guest sessions, RBAC, ABAC, login flows, and auditing without confusing anonymous status with a permission tier or an unfounded privacy guarantee.

## 1. "Anonymous to whom" and "what is unauthenticated"?

### 1.1. Anonymity is a context-dependent property

When calling an activity anonymous, you must specify the observer and the information that observer can know.

For example:

- Forum readers do not see the author's real name.
- The application does not require creating an account.
- The server does not map the request to an authenticated account.
- An identity provider knows who the user is, while the receiving application only sees a substitute identifier.
- An administrator can correlate activity through logs even though the public UI displays no personal information.

The cases above are not equivalent.

In this lesson, the focus is on **a subject that does not yet have an authenticated account identity in the application under consideration**. This is the common usage in web application and API access models. If a design requires protecting identity from a specific observer, you must separately describe the observer, the data they see, and activity linkability.

### 1.2. Not being signed in does not mean leaving no trace

An unauthenticated request can still contain or generate:

- Network address and device/browser information.
- Cookies or identifiers previously issued by the application.
- Information entered by the user.
- Timestamps, paths, and interaction content.
- Links to a guest session or temporary data.

Someone can also submit a real email in a form while not signed in. In that case, the application holds self-declared contact data, yet cannot conclude the sender controls that address without an appropriate verification step.

Do not display a message claiming "completely unidentifiable" merely because a page has no sign-in button.

### 1.3. Being able to recognize activity does not mean a human was authenticated

A cookie can let the server recognize that two requests belong to the same guest session.

That does not by itself prove:

- Two requests were made by the same human.
- The person using the browser is the owner of a specific account.
- That person belongs to an organization or tenant.
- That person has permission to read data of an account they claim.
- The user's legal identity has been verified.

Shared computers, copied cookies, reset browsers, or multiple devices all make the relationship between a session and a human non-trivial.

## 2. Distinguishing closely related concepts

| Concept | Meaning in this context | Example | What should not be inferred |
|---|---|---|---|
| Unauthenticated | No identity has been established via the application's authentication mechanism | Request without login credentials | That no data exists that can link the visitor |
| Anonymous principal | Security representation for an unauthenticated subject, per framework or application convention | Principal of type `ANONYMOUS` | That this is a distinct personal account |
| Guest session | Temporary context to maintain state prior to sign-in | Shopping cart attached to a session cookie | That the session holder has proven an account identity |
| Pseudonymous identity | Identity using an identifier or alias instead of a real name | Account `member-872` with a sign-in mechanism | That this account is unauthenticated or untraceable |
| Guest account | Account with guest scope per product design | Partner invited into a tenant | That the subject is not signed in |
| Public permission | Permission to perform an action without an authenticated account identity | Reading product introduction articles | That all APIs or all data are public |
| Identity proofing | Process of checking evidence about a declared identity for a specific purpose | Checking identity when registering for a service | That every login account has undergone this verification level |

A "guest user" in an enterprise federated identity system may be someone who has signed in via a partner organization. They have an account, membership, and managed permissions, even though the UI calls them a guest.

Conversely, a "guest shopper" on an online store may merely be a holder of a temporary session. Therefore, policies must rely on actual state and evidence, not merely labels.

## 3. Representing anonymous identity in a security context

### 3.1. Use explicit states

A simple model can distinguish:

```text
ANONYMOUS
AUTHENTICATED
```

An application may need additional states such as requiring additional authentication, invalid credentials, or awaiting completion of a login step. Not all frameworks are required to use the same names or the same number of states.

The context for an anonymous request can be represented as follows:

```json
{
  "subject_type": "anonymous",
  "authentication_state": "unauthenticated",
  "account_id": null,
  "tenant_membership": null,
  "anonymous_session_ref": "guest-context-28a"
}
```

This is an illustrative server-side structure. `anonymous_session_ref` is an internal reference for the example; it is not a real session token and not a standard protocol claim.

Key points:

- `account_id` must not be populated from self-declared data to turn the request into authenticated.
- Do not assume membership simply because the client sent `tenant_id`.
- A guest session reference should not be placed in a field meaning "logged-in account."
- Context is created by the security layer from validated inputs, never directly decided by the client.

### 3.2. An anonymous principal can be a shared object

A framework may create an anonymous principal instead of returning `null`. This helps authorization logic handle cases consistently and avoid errors when no user is present.

However, that principal might only represent **a class of state**, such as "everyone not signed in." It does not distinguish individual guests.

If the system uses the same name `anonymous` for every request, that name must not be used as the ownership key for a shopping cart or temporary document.

```text
Wrong:
  cart.owner = principal.name
  principal.name = "anonymous" for every guest

Consequence:
  multiple guests can be merged into the same data scope
```

Permission for the entire public-access group and permission over each guest session's data are two separate decisions.

### 3.3. Check authentication status per framework semantics

Having a principal, an authentication object, or a flag in an object does not guarantee it is a logged-in user.

Some frameworks use special tokens or principals to represent anonymous users. When integrating, use the status check defined by the framework, rather than assuming "non-null object means authenticated."

Similarly, a name like `ROLE_ANONYMOUS` when used by a framework is a policy label. It does not prove an individual identity and should not be treated as a regular account with a default password.

## 4. Authorizing anonymous subjects

### 4.1. Deny by default, allow by specific action

Anonymous identity does not mean "skip authorization." It is an input to the authorization decision.

Policy examples:

| Action | Resource | Condition | Decision for unauthenticated guest |
|---|---|---|---|
| Read intro article | Publicly published content | Correct public status | Allow |
| Search products | Public catalog | Within usage limits | Allow |
| View temporary cart | Cart belonging to guest session | Valid session and permission on that cart | Can allow |
| View invoice history | Account data | Requires account identity and appropriate permission | Deny |
| Approve invoice | Enterprise invoice | Requires role, tenant, and business conditions | Deny |
| Change user permissions | IAM configuration | Requires appropriate admin permissions | Deny |

"Public" is typically an attribute of a resource or route. It should not automatically spread to all resources of the same type.

For example, a published article may be publicly readable; a draft of the same article must still be protected.

### 4.2. Unauthenticated identity has no right to select another account

The following request does not prove the caller is the account owner:

```http
GET /api/accounts/account-2048/invoices
X-User-Id: account-2048
```

An account ID in a URL or header is merely input data without an additional trust mechanism. The server must require authentication and check appropriate permissions for the invoices.

Similarly, a guest endpoint to view a cart must not simply accept `cart_id` and return data if the design requires that cart to belong to the active guest session.

### 4.3. RBAC and ABAC still apply

In RBAC, the system can use a minimal permission set for unauthenticated access. Those permissions should include only intentionally public actions.

In ABAC, policies can combine subject state and resource state:

```text
Allow article.read when:
  resource.publication_status == "published"
  and resource.visibility == "public"
```

The public read permission in the example can apply to both signed-in and unsigned-in users. There is no need to force a signed-in user to sign out just to read public content.

For session-scoped data, policy needs its own condition:

```text
Allow cart.read when:
  guest_session is valid
  and cart.guest_session_ref == guest_session.internal_ref
  and cart is within usage lifetime
```

This is an access control model based on a system-issued session, not proof that the session holder is a specific person.

## 5. Guest sessions: stateful without an authenticated account

### 5.1. When is a guest session needed?

Not every public read requires creating a session. A static introduction page can be served without establishing a per-visitor identifier.

A guest session is useful when state must be maintained, such as:

- A temporary shopping cart.
- Selections across a multi-step flow.
- Unsubmitted form content.
- A temporary task that the session holder is allowed to resume.

Creating sessions for every request increases data, cost, and activity linkability. Create them only when functionality truly requires it.

### 5.2. A session identifier can also be an access secret

Three kinds of values must be distinguished:

| Type | Function | Should permissions be granted based on it alone? |
|---|---|---|
| Request ID | Correlate logs of a single request | No |
| Public identifier of resource | Point to a cart or draft | No, unless explicitly designed as a capability |
| Session token or capability | Allows the holder to perform a set of operations per system mechanism | Potentially, but validity, scope, and conditions must be verified |

If anyone holding the session token can open the shopping cart, that token is security data. It cannot be treated as harmless merely because the session is not logged in.

In implementations using opaque tokens, the server issues an unpredictable value, stores a mapping to the session context, and verifies that value on subsequent requests. Use supported session mechanisms and a secure randomness source from the platform, rather than concatenating timestamps, incrementing numbers, or device details.

If the system uses self-contained tokens, integrity, expiration, intended purpose, and revocation mechanisms must also be designed appropriately. A signed token still does not by itself prove a human identity.

### 5.3. Access rights via token possession

In a capability model, holding a secret value can permit certain actions on a specific resource.

For example, a draft-viewing link can grant its holder read access to a draft for a set period without signing in.

This is an intentional authorization mechanism. The design must specify:

- Which resource the token grants access to.
- Whether reading, editing, or sharing is allowed.
- How many times or for how long it can be used.
- How it can be revoked or replaced.
- Risks of exposure via browser history, referrer, logs, or link forwarding.
- Which cases must require account authentication.

Do not use predictable identifiers as capabilities. Nor turn every URL containing a resource ID into an unchecked access path.

For sensitive data or privileged operations, a secret link may not meet requirements. Choose an appropriate mechanism rather than assuming "having the link allows doing everything."

### 5.4. Protecting guest sessions

For web applications using cookies, measures that typically must be considered include:

- HTTPS and the `Secure` attribute for security cookies.
- `HttpOnly` when client-side JavaScript does not need to access that cookie.
- `SameSite` aligned with the usage flow.
- CSRF protection for cookie-based state-changing operations.
- Appropriate inactivity timeout and absolute lifetime.
- Session invalidation and temporary data cleanup mechanisms.
- Preventing session identifiers from appearing unnecessarily in logs or analytics data.

Cookie attributes serve specific purposes; no single attribute replaces full authentication and authorization controls.

Guest sessions can still be abused to generate junk data, consume resources, or access someone else's temporary state if the token leaks. Therefore, they need limits and protections commensurate with the data held.

## 6. Transitioning from guest session to authenticated identity

### 6.1. Successful authentication is not a command to transfer all data

A guest has a cart and then signs in. The application must decide which data is kept, merged, or discarded.

There should not be a blanket rule that "everything in the guest session becomes owned by the newly signed-in account."

Data can be handled differently by type:

| Pre-login data | Potentially appropriate handling |
|---|---|
| Items in shopping cart | Merge under explicit rules, recalculate prices and availability |
| UI language | Keep as a preference if it does not conflict with policy |
| Guest-selected tenant | Treat only as a selection; verify membership after sign-in |
| Client-sent role | Do not use as an account permission |
| Self-declared email | Do not automatically mark as verified |
| Draft with sensitive data | Require appropriate transfer conditions and conflict handling |
| Object already owned by another account | Do not transfer merely for sharing a browser or matching email |

On a shared computer, guest state may have been created earlier by someone else. Signing in proves control of the account under the authentication method; it does not automatically prove the signer authored all pre-existing browser state.

### 6.2. Creating a new session boundary

After sign-in, use the framework's mechanism to rotate the session identifier or issue a new authentication context, while handling the old token per design.

The goal is to prevent a pre-login identifier from continuing to unlock a higher-privilege session. This relates directly to preventing session fixation.

Illustrative flow:

```mermaid
flowchart TD
    A[Guest has temporary session] --> B[Start sign-in]
    B --> C[Authenticate and verify result]
    C --> D[Map right account and check status]
    D --> E[Create new authenticated session context]
    E --> F[Evaluate temporary data eligible for transfer]
    F --> G[Attach data per application rules]
    G --> H[Invalidate ability to use old context for new permissions]
```

In token-based architectures, the same principle is never turning an old guest token into reusable evidence for account permissions. Implementation depends on the active authentication and session management mechanisms.

### 6.3. Pseudocode for transferring a cart

```text
function finishLogin(loginResponse, request):
    authenticatedIdentity = validateLoginResponse(loginResponse)
    account = resolveAccount(authenticatedIdentity)

    if account is missing or account is not allowed to sign in:
        deny()

    guestContext = resolveValidGuestSession(request)
    newSession = createAuthenticatedSession(account)

    if guestContext exists:
        transferableCart = loadCartOwnedBy(guestContext)

        if transferableCart exists:
            mergeCartUsingApplicationRules(
                source = transferableCart,
                destinationAccount = account,
                recalculatePrices = true
            )

        closeGuestContextForTransfer(guestContext)

    return newSession
```

The pseudocode only illustrates responsibility boundaries, not complete implementation code.

In real systems, the data transfer step needs concurrency and consistency controls. For example, two concurrent login completions must not transfer the same draft to two accounts or produce unintended duplicate results.

More importantly, transferred data is data that the guest session is authorized to control under the chosen model. No step may take a client-supplied account ID and transfer that account's data.

### 6.4. Sign-out must terminate the privileged context

Upon sign-out, the authentication context must be destroyed or invalidated per design. If the application allows continuing to browse in guest state, the new guest context must not retain account permissions.

Displayed data must also be reviewed:

- Caches in the client-side application.
- Sensitive data remaining in memory or UI.
- Carts and drafts already attached to the account.
- Related tokens or cookies.

A new guest using the same device should not see the personal data of the person who just signed out merely because the UI retained old results.

## 7. Do not confuse missing credentials with failed authentication

### 7.1. Three cases to keep separate

```text
No credentials sent
    → can be handled as anonymous if the endpoint permits

Valid credentials sent
    → establish authenticated subject, then authorize

Invalid credentials sent
    → apply the endpoint's authentication error rules
```

Invalid credentials can be an expired token, invalid signature, unaccepted issuer, or a token not intended for the API.

Do not automatically treat all of these cases as "normal guest" on a flow requiring sign-in. If there is a write step, downgrading to anonymous can cause data to be written in the wrong scope or mislead the user about session status.

### 7.2. Endpoints with optional authentication must have a clear contract

A public endpoint may support personalization when a user is signed in. For example, a product page is always public yet adds favorite status if an account is present.

The design must specify what happens when a client sends broken credentials:

- Return an error for the client to handle the session.
- Or continue serving the public portion under predefined conditions.

If choosing the second behavior, never use unverified claims or retain partial permissions from a failed credential. Responses and the client side must also avoid indicating that an identity was authenticated.

There is no reason for a token that failed validation to still supply `account_id`, role, or tenant to an authorization decision.

### 7.3. Enforce on the server side

Hiding buttons in the UI does not protect the API. Sensitive endpoints still need to check authentication status and permissions when handling direct requests.

Conversely, attaching an arbitrary cookie to a request does not grant it permissions. The server must check what kind of cookie it is, whether it is valid, and what it permits.

Values like `isGuest=false`, `loggedIn=true`, or `role=admin` in client data are merely self-declared claims unless established and verified through a trusted mechanism.

## 8. SSO and workload identities do not erase the anonymous boundary

### 8.1. Having a session at the identity provider does not guarantee a session at the application

Someone may be signed in at an SSO provider while the application has not yet completed receiving and verifying the login result.

The application should establish an account identity only after completing the protocol flow and mapping according to its policy.

Knowing a visitor's email address, seeing a redirect parameter, or receiving a JWT-shaped string is not enough to transition a subject from anonymous to authenticated.

### 8.2. A backend holding credentials does not make a guest an authenticated user

A public website can use service credentials to call internal APIs. The internal API recognizes the website's workload, yet the person interacting with the website may still not be signed in.

Keep distinct:

- **Service actor:** the backend making the call.
- **User subject:** authenticated, unauthenticated, or absent from the task.
- **Actions authorized for the service:** the scope the backend is permitted to execute.

If a service has broad permissions yet lets any guest arbitrarily choose a target account or resource, the service can be abused to perform unauthorized actions on a guest's behalf.

Therefore, the public layer must restrict operations, and internal APIs must verify workload permissions and related constraints. Do not attach a fabricated user identity merely so the call "has a user."

## 9. Anti-abuse without assuming a known human

Anonymous access still needs resource and behavioral limits. However, technical signals should not be interpreted as certain proof of identity.

### 9.1. Session identifiers are not "one per person"

One person can create multiple guest sessions or use multiple devices. Many people can also share a single network address or browser.

Therefore:

- Rate limiting by session only limits one session context.
- Rate limiting by IP can affect many people on the same network.
- A user-agent string does not uniquely identify a device or person.
- A deleted cookie does not mean a new human appeared.

Limits can combine endpoint, resource, session, network address, and total system capacity. Each signal has its own limitations and must be operated for its specific purpose.

### 9.2. Data and cost limits

Anonymous features may require:

- Size and count limits on temporary data.
- Retention lifetimes for drafts or carts.
- Limits on the number of expensive tasks created.
- Frequency controls on form submissions or email-sending requests.
- Input and content checks tailored to feature type.
- Cleanup mechanisms for resources no longer in use.

Quotas do not have to be identical for guests and authenticated accounts. However, successful sign-in is not a reason to remove all quotas either.

### 9.3. Additional challenges do not prove account identity

An anti-bot mechanism can help reduce automation. It does not by itself prove the person completing it is an account owner or has permission over specific data.

Similarly, confirming an email or using a one-time link supports a conclusion only within that workflow's design scope. A contact confirmation step should not be turned into administrative privileges or proof for all profile attributes.

If an action requires an account identity, tenant permissions, or MFA, those exact conditions must be required. Anti-abuse mechanisms and authentication/authorization mechanisms serve different roles.

## 10. Privacy and auditing

### 10.1. Collect according to functional need

Not every public page needs a durable identifier. If a feature only needs to serve public documentation, creating a long-term tracking profile may be unnecessary.

For stateful guest sessions, determine:

- Which data must be kept for the feature to work.
- What scope and lifetime the identifier has.
- Whether pre-login and post-login activities are linked.
- Which parties may access that link.
- How long data and logs are retained.
- Whether user-facing disclosures accurately reflect actual operation.

Do not call data unlinkable merely because real names are not stored.

### 10.2. Record the exact level of knowledge

An event can be logged as follows:

```json
{
  "event": "authorization_decision",
  "subject_type": "anonymous",
  "authentication_state": "unauthenticated",
  "account_id": null,
  "guest_context_ref": "internal-guest-28a",
  "action": "cart.read",
  "resource_ref": "cart-93b",
  "decision": "PERMIT",
  "reason": "VALID_GUEST_CONTEXT",
  "request_id": "request-71f",
  "occurred_at": "2026-10-01T08:00:00Z"
}
```

The values above are examples only. `guest_context_ref` is an internal reference permitted for correlating events, not a raw cookie or bearer token.

If there is no guest session, the reference field may be absent. Do not create sessions merely so every log entry has a user ID.

Logs should reflect the limits of conclusions: the system knows a request was allowed based on a valid guest session; it does not know for certain which real human sits behind it.

### 10.3. Protect data that can act as credentials

Do not log full:

- Guest session tokens.
- Authentication cookies.
- Capabilities or secret links.
- Access tokens.
- Sensitive form contents merely for debugging convenience.

An identifier used in logs should be separated from values granting access. Correlated data in logs can still be sensitive and requires appropriate access permissions, purpose, and retention limits.

If the system stores network addresses for operations or anti-abuse, do not treat them as human identifiers by default. This data must also be controlled according to its defined purpose.

### 10.4. Linking pre- and post-login is a data decision

Transferring a cart to an account and merging all prior browsing activity are two distinct purposes.

A feature may need to transfer a few cart items without creating a permanent tracking profile of the entire guest history.

Therefore, specify separately:

- Which operational data is transferred to complete functionality.
- Which relationships are kept for auditing.
- Which analytics data is linked.
- When links are deleted or not created.

Do not treat user sign-in as a reason to automatically expand all prior data-processing purposes.

## 11. Practical examples and reasoning

### 11.1. Public documentation and internal drafts

A documentation portal lets guests read published articles. Each article has an identifier and publication status.

**Right decision:** the endpoint checks the resource's public status. Knowing a draft's identifier does not grant guests permission to read the draft.

Simply marking all of `/documents/**` as public while skipping per-object checks can expose internal documents. Public permissions must match actual resources.

### 11.2. Two guests sharing a principal named "anonymous"

Guest A and guest B both add data to shopping carts.

**Right decision:** each session has its own data context per the session mechanism. A shared anonymous principal only helps apply general policies; do not use it as an ownership key.

When guest A sends guest B's cart identifier, the server still checks the relationship to the active session or an appropriate capability. Do not allow it merely because both are anonymous.

### 11.3. Losing the cookie for a draft

Someone creates a draft in a guest session, deletes cookies, and returns requesting the data using the name they entered.

**Right decision:** a self-declared name is not enough to recover access. The system needs a designed recovery mechanism, such as an appropriate proof-of-control workflow or a previously issued recovery capability.

If the feature has no other way to prove control, the data may be unrecoverable. Do not create a backdoor allowing anyone to retrieve any draft merely with guessable information.

This should be considered in experience design: critical data should not depend solely on a temporary session whose limits users do not understand.

### 11.4. A user signs in after someone else used the computer

A shared machine has a guest cart created by person A. Later person B signs in.

**Right decision:** apply cart-transfer rules and confirmation suited to the data's sensitivity. Do not conclude person B authored all prior guest actions.

For sensitive data, automatic transfer may need to be avoided. For low-sensitivity data like a product list, an option to merge or discard can be offered.

### 11.5. Backend calling an API with a service identity

A public form sends requests to a backend; the backend uses its own credentials to create records in an internal system.

**Right decision:** the backend allows guests to use only the published set of operations and validates input data. The internal API recognizes the workload yet must not infer an enterprise user was authenticated.

If requests must be created on behalf of a specific employee, there must be evidence and appropriate permissions for that relationship, rather than taking an employee email entered by a guest as an authenticated subject.

## 12. Design mistakes to avoid

| Mistake | Consequence | Appropriate design |
|---|---|---|
| Treating unauthenticated as unidentifiable | Privacy promises conflict with actual data | Clearly state anonymity scope and linkable data |
| Using one shared `anonymous` account for all data | Mixing ownership across guests | Separate classification principal from session/resource context |
| Treating presence of a principal object as signed in | Ignoring the framework's anonymous state | Check state per framework semantics |
| Trusting client-sent `userId`, role, or tenant | Wrong identity attribution and privilege escalation | Establish context from trusted source and verify scope |
| Using sequential IDs as draft access tokens | Others can guess and open data | Use suitable session/capability mechanisms and check permissions |
| Keeping the old guest token upon privilege upgrade | Increases session fixation risk | Create new authentication context and handle old token |
| Transferring all guest state to the account | Wrongly merging data or unverified attributes | Transfer only permitted data per explicit rules |
| Downgrading failed credentials to guest on all endpoints | Hides errors and can write in wrong scope | Define explicit auth contract per endpoint |
| Treating an IP or cookie as a unique human | Wrong rate limits and conclusions | Use signals for their intended purpose, note limits |
| Logging guest tokens or secret links | Logs become a source of unauthorized access | Use audit references separate from credentials |
| Treating backend credentials as user authentication | Service gets used to act beyond intent | Separate workload actor from human user subject |

## 13. Questions to answer before implementation

1. **Anonymous in what scope?** Unauthenticated account at the application, or protecting identity from a specific observer?
2. **Which actions are truly public?** Does policy check the exact resource and publication status?
3. **Is a session needed?** If only serving public data, can creating a per-visitor identifier be avoided?
4. **What scope does temporary data belong to?** Are shared principal, individual session, and resource permissions clearly separated?
5. **Which values are credentials?** Have session tokens, capabilities, and public identifiers been distinguished?
6. **What does sign-in change?** How is the new context created and which data may be transferred?
7. **How are broken credentials handled?** Do endpoints have clear rules for missing, valid, and invalid credentials?
8. **Does sign-out clean up in the right places?** Do account permissions or sensitive data remain in the guest session or UI?
9. **Which signals prevent abuse?** Do limits accidentally treat an IP, cookie, or device as one human?
10. **What do logs allow concluding?** Is there enough data to explain decisions without storing credentials or overclaiming identity?
11. **How long does temporary state live?** Are there size limits, expirations, and cleanup mechanisms?
12. **Is user-facing information accurate?** Does the term "anonymous" match actual data collection and linking?

## 14. Key takeaways

Anonymous identity in an IAM application is usually the representation of a subject without an authenticated account identity. It does not mean no session exists, no personal data exists, activities cannot be linked, or authorization is unnecessary.

Public permissions must be granted by specific action and resource. Permissions over guest state require an appropriate session or capability mechanism; a shared anonymous principal is not enough to distinguish ownership across individual guests.

When transitioning to an authenticated account, establish a new session boundary, validate transferred data, and keep attribute trust provenance clear. Least-privilege management, session lifecycles, workloads, and auditing still apply in full, even when the interacting user has not signed in.
