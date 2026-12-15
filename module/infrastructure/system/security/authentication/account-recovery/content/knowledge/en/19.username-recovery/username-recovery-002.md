# Information disclosure control in username recovery

## Objectives and scope

In the **Username Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, username recovery helps users recall the identifier needed to sign in. This operation may look less sensitive than password reset, but it can expose account existence, organizational affiliation, and how a person is linked across multiple profiles.

This lesson focuses on **username recovery disclosure**: deciding what information is disclosed, to whom, over which channel, and after what evidence.

After this lesson, learners should be able to:

- Identify direct and indirect leaks in the username recovery flow.
- Design public responses that do not confirm account existence.
- Determine appropriate disclosure levels after verifying control over a contact channel.
- Handle multiple accounts, multiple tenants, shared mailboxes, and recently changed channels.
- Keep username disclosure permissions separate from password reset, MFA recovery, or adding passkeys.
- Control single-use tokens, result viewing state, abuse, and operational data.

The accounts, scenarios, paths, and policies in this lesson are design examples. None of them are test results from a real system.

## 1. Usernames are not passwords, yet still require a disclosure policy

Usernames are usually not designed as authentication secrets. However, knowing a username and knowing **who that name belongs to and which service it is used on** are two different levels of information.

A username might be public on a profile page while the link between that username and a private email is still not permitted to be public.

| Disclosed information | What an observer can infer |
| --- | --- |
| Full username | An identifier that can be used to attempt sign-in |
| "This email has an account" | A person has a relationship with the service |
| "Three matching accounts found" | One contact channel is linked to multiple profiles |
| Workspace or tenant name | Which organization or group the person belongs to |
| Administrative role | The account may be a high-value target |
| Locked or disabled status | Operational or account history information |
| Partially masked recovery channel | Part of a phone number or address that might not have been known |
| Old username | Linkage between identities before and after a rename |

The risk is not limited to assisting password guessing. Disclosure can also help build target lists, correlate identities, or infer participation in a sensitive service.

Therefore, designs should not rely on the argument "usernames aren't secret so they can be returned to anyone." Both the returned value and the newly confirmed association must be evaluated.

## 2. Threat model and trust boundaries

Actors to consider include:

| Actor | Capabilities or data they may hold | Disclosure goal |
| --- | --- | --- |
| Outsider knowing the victim's email | Public or leaked email lists | Confirm who has an account |
| Actor controlling multiple request sources | Multiple IPs or browser sessions | Probe in bulk with few requests per source |
| Person with access to a shared mailbox | Department or family email | View usernames of others sharing the address |
| New owner of a contact address | Reassigned mailbox or phone number | Discover accounts of the previous owner |
| Actor who compromised a mailbox | Reads recovery emails | Link identities and expand attack surface |
| Support staff | Has internal account lookup tools | Read or export information beyond case needs |
| Log or analytics viewer | Request, URL, or response data | Harvest links between emails, usernames, and tenants |

At least three boundaries must be separated:

1. **Public endpoint caller:** has not proven control of the account or contact channel.
2. **Actor who proved control of a channel:** holds narrow proof, which does not automatically prove rights to every profile ever linked.
3. **Actor permitted by policy to view a specific dataset:** receives only the authorized fields and accounts.

A clear design does not jump straight from the first boundary to a list of all usernames.

## 3. Disclosure levels should be defined before building APIs

An illustrative policy:

| Context | What can be provided? | What is not automatically provided? |
| --- | --- | --- |
| Unverified, just entered email | Generic guidance on next steps | Username, existence, account count, associated tenants |
| Opened challenge via valid channel | Proceed to policy check step | All accounts sharing that email historically |
| Eligible to view one account's identifier | Current username needed to sign in | Roles, profile data, or authentication secrets |
| Eligible to view a defined set of accounts | Minimal list within that exact scope | Out-of-scope accounts, unauthorized other tenants |
| Signed in and appropriately authenticated | Information per current session permissions | Access to other accounts merely for sharing an email |
| Lost channel control | Support guidance or other registered options | Identifier hints based on easily found biographical info |

"Verified" must specify **what was verified**. For instance, opening a link sent to a mailbox shows the requester reached that link; it does not by itself prove they are the sole reader of the mailbox or the account owner since registration.

Higher proof requirements may apply when the username or service affiliation is highly sensitive. Conversely, a service with public identifiers still needs to control linking those identifiers to private emails.

## 4. Leaks can exist outside the displayed message

### 4.1. Returning the username directly

Weak design:

~~~http
POST /account/username-recovery

{
  "email": "linh@example.test"
}
~~~

~~~json
{
  "found": true,
  "username": "linh.study",
  "tenant": "engineering-class",
  "role": "ADMIN"
}
~~~

A caller who only knows the email has received both the sign-in identifier and privilege information.

Changing the UI to display only "Request received" does not fix this if the JSON still contains those fields. An observer can read the response without using the UI.

### 4.2. Masked usernames can still disclose information

Values such as "li***dy" or "Account l*** exists" still confirm that a match was found. With a small candidate set, the remaining characters may suffice to deduce the full name.

Masking is a data-minimization measure after a disclosure decision; it does not replace deciding whether the recipient has the right to know the account exists.

Do not send the full list to the client and mask it only with CSS. Data in the DOM, HTML attributes, application state, or response can still be read.

### 4.3. Signals via HTTP, navigation, and UI

| Discrepancy | Leak example |
| --- | --- |
| Status code | Email with account gets 202, email without gets 404 |
| Response structure | `deliveryStatus` field appears only when an account exists |
| Element count | Empty list differs from a list containing one masked item |
| Redirect | Only valid accounts redirect to the code-entry page |
| Cookie | Only matches receive a special cookie |
| Resend button | Countdown appears only when a channel was actually found |
| Provider error | Mail delivery error returned only for real accounts |
| Result URL | Path contains username, tenant, or user ID |

OWASP recommends generic responses in authentication and recovery flows and warns that differences in HTTP codes or timing can aid account enumeration. See [OWASP Authentication: Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages).

This is an application of avoiding **observable discrepancy**: secret information inferred from observable differences. See [CWE-203](https://cwe.mitre.org/data/definitions/203.html).

## 5. Designing the public intake

### 5.1. Conditional response, without asserting delivery occurred

An appropriate message:

> If the information you provided matches an eligible account, instructions will be sent through the registered channel. Check your inbox and spam folder.

Do not say "We have sent your username" when no account may exist or disclosure conditions may not be met.

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json
~~~

~~~json
{
  "code": "USERNAME_RECOVERY_ACCEPTED",
  "message": "If the information matches an eligible account, instructions will be sent through the registered channel.",
  "requestId": "opaque-request-reference"
}
~~~

`requestId` must be generated in the same way for all accepted requests and must not contain an encoded username, `accountId`, or lookup result.

HTTP 202 indicates acceptance for processing, not a guarantee that the task finished or will succeed. Using this status code does not by itself prevent enumeration; content and behavior still need proper design. See [RFC 9110, Section 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3).

### 5.2. Input errors are not lookup results

You can report an unsupported input format or an oversized request if that decision does not require knowing whether an account exists.

For example, rejecting a malformed email differs from returning "valid email but not registered."

Similarly, intake system errors can be reported when the queue is down. Never allow mail-sending errors from the account-matched branch to leak into the public response.

### 5.3. Do not expose delivery status through a side door

An intake API with a generic response can still leak if a `requestId` lookup endpoint returns:

~~~json
{
  "matchedAccounts": 2,
  "emailSent": true,
  "deliveryAddress": "l***@example.test"
}
~~~

If users need to track intake, provide only status appropriate to their current permission; do not turn `requestId` into authorization to inspect lookup outcomes or account state.

In this lesson's example, the public surface has no API reporting how many accounts matched or which account received an email.

## 6. Response timing: decoupling lookup and delivery from the public path

Synchronous designs easily create discrepancies:

~~~text
No account:
    lookup -> return response

Account exists:
    lookup -> create challenge -> call email service -> return response
~~~

Even when messages are identical, the two branches can differ substantially in latency. CWE describes this risk class in [CWE-208: Observable Timing Discrepancy](https://cwe.mitre.org/data/definitions/208.html).

One approach is to route all format-valid requests through the same intake and background-processing path. Finding matches, deciding to send, and calling the provider occur after the public response has been determined.

### Java pseudocode for intake

The APIs below illustrate responsibilities; they are not pre-built library classes.

~~~java
RecoveryAck requestUsername(
        UsernameRecoveryRequest request,
        RequestSource source) {

    PublicScope scope = scopes.fromPublicRequest(request.workspaceKey());
    SubmittedContact contact = contacts.parseSubmitted(request.contact());

    // Applied even when the identifier matches no account.
    intakeLimits.requireAllowed(scope, contact, source);

    RequestId requestId = ids.newOpaqueRequestId();

    // Queue protects data and enforces retention bounds.
    intakeQueue.enqueueProtected(
            new UsernameLookupRequested(requestId, scope, contact));

    return RecoveryAck.accepted(requestId);
}
~~~

Steps prior to the response do not perform lookups to decide whether to generate `requestId`, enqueue the job, or return a different structure.

`scope` here must be a scope allowed in public requests. If tenant names are private information, do not use this feature to return a list of tenants to which a user belongs.

OWASP mentions asynchronous processing as a way to reduce timing differences in password recovery flows. This lesson applies the same anti-enumeration goal to username recovery intake. See [OWASP Forgot Password: Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

### Random delays do not erase systematic differences

Suppose the latencies of two branches have different means. Adding random noise does not automatically make those means equal.

In a simple model with independent noise, the standard error of the sample mean shrinks roughly as `1/sqrt(N)`. Therefore, an observer making repeated measurements can still distinguish a consistent difference.

There is no need to promise that every request takes the exact same wall-clock time. The practical goal is to remove differences caused by account state from the public response path and re-measure system behavior under load.

## 7. Channel verification and disclosure decisions are two separate steps

### 7.1. Use only established contact bindings

During background processing, find active and eligible contact bindings within the right scope. Do not send the username to a new address merely because the caller filled that address into a destination field.

Weak example:

~~~text
Look up account by old email.
Send username to newEmail provided by the caller.
~~~

The caller has not proven authority to redirect results to `newEmail`. Changing a recovery address requires a separate workflow.

Even an address present in the database must have its state checked: is it verified, has it been replaced, has it been revoked, and is the account in a risky state?

Address normalization must follow the system's identifier contract. Do not strip dots, strip `+` suffixes, or merge addresses using one provider's rules if the system has not established that equivalence.

### 7.2. Current email read access has limits

The following situations are not equivalent:

| Situation | What cannot be concluded solely from opening the email |
| --- | --- |
| Shared department mailbox | The opener owns every account linked to the mailbox |
| Parent's email used for multiple people | All profiles are permitted to be disclosed together |
| Company email reassigned to a new employee | The current holder is who registered the old account |
| Compromised mailbox | The link opener is the legitimate account owner |
| Recently changed address | The new binding is trusted enough for sensitive operations |

Policy may require pre-established additional proof, using an available authenticator, or routing to controlled support.

Do not let the requester's knowledge of another username, date of birth, or old address automatically substitute for missing proof.

### 7.3. Two result delivery methods must be deliberately chosen

**Sending the username directly over the registered channel:** simple, but the content can appear in lock-screen notifications, shared mailboxes, and email history. If chosen, it is an intentional disclosure decision.

**Sending a link to a scoped disclosure page:** the email does not contain the username; the landing page enforces expiration, scope, and policy checks before display. This reduces some copies, but the link becomes a capability secret that still requires protection.

Neither option guarantees the recipient will not copy or forward the data once viewed. Evaluate the audience and sensitivity, not just the transport medium.

## 8. Multiple accounts and multiple tenants

A contact address can be linked to multiple accounts. That does not automatically grant global lookup rights.

### Before disclosure eligibility is met

Do not return:

- "You have three accounts."
- A list of tenant names for the requester to pick from.
- Masked usernames for each profile.
- A hint that an administrator account uses a different channel.
- Status "account exists but is disabled."

These pieces of data are already disclosures, even without a full username.

### After eligibility is met

Return only the account set permitted by policy. If multiple results are permitted, a minimal list can contain the current username and a non-sensitive distinguishing label.

Do not automatically add roles, registration dates, last activity, or personal data to help users "recognize the account."

Queries must preserve the authorized tenant and scope. Do not look up by email alone and merge results across all tenants.

If an account uses the same email across two organizations, yet current authorization only permits viewing one organization, the other organization's entry must not appear in the response, error codes, or `totalCount`.

Least privilege and per-request authorization checks are described in [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Here, the resource requiring authorization is the identifier data about to be disclosed.

### When a username has changed

The grant should bind to a stable internal identifier and scope, rather than treating an old username as the anchor identifying the subject.

At display time, read the current username under still-valid permissions. Do not automatically include rename history or old aliases, because that data can link identities the user intentionally changed.

## 9. Disclosure flow using a narrow-scoped token

The following example sends a link and then displays the username on a short-lived page.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant P as Public endpoint
    participant W as Background processor
    participant C as Registered channel
    participant D as Disclosure service

    U->>P: Submit contact and permitted scope
    P-->>U: Generic intake response
    P->>W: Enqueue request into data-protected queue
    W->>W: Check contact binding and policy
    W->>C: Send link if eligible
    U->>D: Open link
    D-->>U: Neutral confirmation page, username not yet shown
    U->>D: Confirm viewing result via POST
    D->>D: Re-verify, consume grant, create narrow view permission
    D-->>U: Display minimal permitted data
~~~

### Grant properties

| Property | Purpose |
| --- | --- |
| Purpose `USERNAME_DISCLOSURE` | Not usable for password reset or MFA changes |
| List of permitted account references | Prevents expanding results if a new account appears |
| Permitted tenant or scope | Restricts which organizational associations are disclosed |
| Contact binding ID and version | Detects changed, revoked, or replaced channels |
| List of permitted fields | Returns only necessary information |
| Issued at, expires at, and status | Bounds lifecycle |
| Binding to server-side context | Separates opening the link from consuming it |

The token can be an unguessable random string referencing only server-side data. For example, 32 random bytes from a secure generator is a design choice, not a mandatory parameter for every protocol.

Do not put the username or tenant list into a merely signed payload and assume they are confidential. A signature protects integrity, not confidentiality.

For high-entropy random tokens, a hashed verifier can be stored per design instead of the raw token. Do not generalize this approach to using fast hashes for passwords or guessable answers.

### Do not consume or disclose on GET alone

Email scanners may open links before the user does. In this design, `GET` only performs preliminary checks and renders a neutral confirmation page; it does not return the username in HTML and does not consume the grant.

A confirmation `POST` re-checks authorization and performs the state transition. When using cookies for context, this request needs appropriate CSRF protection.

A confirmation control does not prove the clicker is human or the account owner. It separates resource prefetching from the disclosure action; proof and policy still govern access.

After consumption, a short-lived read-only context can be issued to view the result. **A single-use token does not mean the username can only be viewed once.** The view context, lifetime, and re-read policy must be defined separately.

## 10. Pseudocode for background processing and disclosure

### 10.1. Send only via policy-accepted contact bindings

~~~java
void process(UsernameLookupRequested event) {
    DisclosurePlan plan = disclosurePolicy.planFromActiveBindings(
            event.scope(),
            event.contact());

    if (!plan.isEligible()) {
        // Internal status must not be exposed via requestId.
        processing.finishWithoutPublicDetails(event.requestId());
        return;
    }

    if (!deliveryLimits.tryAcquire(plan.deliveryBindingId())) {
        processing.finishWithoutPublicDetails(event.requestId());
        return;
    }

    UsernameDisclosureGrant grant = grants.issueUsernameOnly(
            plan.allowedAccountRefs(),
            plan.scope(),
            plan.allowedFields(),
            plan.deliveryBindingId(),
            plan.bindingVersion(),
            plan.expiresAt());

    // Re-check binding status before sending.
    // Use an idempotency key to prevent duplicate sends for the same job.
    delivery.sendNeutralLinkToRegisteredBinding(
            grant,
            event.requestId());
}
~~~

`DisclosurePlan` must be produced by server-side policy, not from an `accountId` list or `allowedFields` submitted by the caller.

The email in the example contains no username. Subject and preview text also omit roles, account counts, or private tenants.

The mail provider, queue, and retry mechanism must be data-controlled. Retries due to transient errors must not generate unlimited links or extend the grant's expiration.

### 10.2. Re-check when the recipient requests to view

~~~java
DisclosureResult disclose(
        DisclosureRequest request,
        HttpRequest http) {

    PendingDisclosureContext context = contexts.require(http);
    csrf.requireValid(context, request.csrfToken(), http);
    limits.requireAllowed(context, http);

    return transaction.run(() -> {
        UsernameDisclosureGrant grant = grants.lock(context.grantId());

        grants.requireAvailable(
                grant,
                Purpose.USERNAME_DISCLOSURE,
                database.currentTime());

        ContactBinding binding = bindings.lock(grant.bindingId());

        DisclosureDecision decision = disclosurePolicy.revalidate(
                context,
                grant,
                binding,
                grant.allowedAccountRefs());

        if (!decision.mayDisclose()) {
            return DisclosureResult.requireFurtherVerification();
        }

        grant.consume();

        ReadOnlyDisclosureView view = views.activate(
                context,
                decision.allowedAccountRefs(),
                decision.allowedFields(),
                decision.viewExpiresAt());

        audit.recordDisclosureGranted(
                grant.id(),
                decision.policyVersion());

        return DisclosureResult.viewReady(view.opaqueReference());
    });
}
~~~

This is pseudocode; the example assumes state transitions can be coordinated in one transaction. A distributed implementation must have corresponding consistency mechanisms, not merely copy the call sequence.

Re-validation needs to check:

- The grant is unused, unexpired, unrevoked, and matches the purpose.
- The context belongs to the exact grant, not mixed with another request.
- The contact binding and its version remain valid.
- The account list remains within the issued scope.
- Current policy still permits disclosure.
- The view lifetime does not exceed policy limits.

The result-reading page continues checking the context and permissions, reading only permitted fields for accounts within scope. Do not treat an `opaqueReference` as authorization to view any profile, or rely on its unguessability to skip authorization checks.

If the contact is revoked after the view is created, the read policy must handle that. Do not let a snapshot containing usernames live indefinitely just because the initial token was once valid.

## 11. Minimal display and distribution

Once authorized, the result should be clear about what the user received:

~~~text
Username for the account in the verified scope:

linh.study

You can use this name on the sign-in page.
If you forgot your password or lost your MFA method,
please use the corresponding recovery process.

[Go to sign-in page]
~~~

Do not display passwords, recovery codes, device lists, or roles just to make the result look more complete.

### Prevent data leakage via side channels

- Render the username as text using proper context-aware output encoding; do not concatenate it as trusted HTML.
- Do not put the username or token in the result page URL.
- Do not automatically send the username to analytics, session replay tools, or third-party scripts.
- Do not auto-copy to clipboard; provide copy functionality only when the user explicitly triggers it.
- Do not include the result in push notifications or email subjects unless policy permits.
- If redirecting to sign-in, use a trusted path; do not pass the identifier in query parameters solely to prefill.
- If preserving a selection within the same system, use a narrow server-side mechanism without creating a sign-in session.

Pages receiving tokens and displaying results need appropriate cache and referrer policies, such as:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

These headers do not erase data that already entered emails, logs, or copies made by the recipient. Data minimization is needed across collection, distribution, and retention.

Privacy evaluations should examine relationships across facts, not only isolated fields. See [OWASP User Privacy Protection](https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html).

### Security limits that must be stated clearly

Once a username is shown to the recipient, the service cannot guarantee they will not record or forward it. View expiration only blocks subsequent accesses via the system's mechanism; it cannot revoke memory or existing copies.

That is why the right decision must be made before disclosure, rather than relying solely on a short display window.

## 12. Abuse prevention without creating new signals

This flow can be abused to enumerate accounts, send bulk emails, harass users, or exhaust resources.

### Intake budgets and delivery budgets

Distinguish between:

| Budget | How it applies |
| --- | --- |
| Intake per request source | Limit a single source from generating excessive requests |
| Intake per submitted identifier | Apply even when the identifier has no account |
| Per scope or service-wide | Protect the system against distributed sources |
| Delivery to registered channel | Limit emails actually sent in background processing |
| Token-to-view exchange | Limit token guessing and context creation |

If only identifiers with accounts hit a public cooldown, the cooldown itself becomes an existence signal. Actual delivery limits can be enforced in the background without returning "found, but sent too many times" to unverified callers.

Do not limit by IP alone. At the same time, do not let an outsider sending many requests lock out all legitimate sign-in paths for the victim.

### Protecting correlation keys

Correlating deliveries by normalized identifier may be necessary. Do not assume a fast hash of an email renders data anonymous: the input domain can be guessed and re-tested.

A pseudonymous key using HMAC with a server secret is an option for narrow purposes, yet it still requires key management, retention bounds, and access control. Data capable of linking requests remains protected data.

### Do not send messages to every address to simulate activity

Sending email even to unmatched addresses can generate spam, costs, and mail-service abuse. Do not treat this as a default way to make both branches look identical.

In the illustrative design, the public caller learns nothing about the delivery outcome. Someone with read access to the receiving channel can observe whether a message arrives and its follow-up content; the information level exposed to that group must be assessed separately under policy.

Anti-enumeration public responses do not mean the system guarantees hiding every service relationship from someone who has already compromised the contact channel.

## 13. Logs, support tools, and other access channels

### 13.1. Logs must not become an account directory

Events can be recorded by type:

~~~text
USERNAME_RECOVERY_REQUEST_ACCEPTED
USERNAME_DISCLOSURE_LINK_ISSUED
USERNAME_DISCLOSURE_GRANTED
USERNAME_DISCLOSURE_DENIED
USERNAME_DISCLOSURE_EXPIRED
~~~

Accompanying data should only be sufficient for investigation and operations inside an access-controlled system. If an internal reference is needed, do not expose that field as public response data.

Never log verbatim:

- Tokens, cookies, or CSRF tokens.
- Full URLs with capability parameters.
- Responses containing username lists.
- Full contact addresses when the log purpose does not require them.
- Email, username, and tenant relationships inside metric labels or analytics.

OWASP distinguishes data that should be logged from data that must be excluded or specially protected, including tokens and personal data. See [OWASP Logging: Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Queues and dead-letter queues can also contain contact inputs. Read access must be restricted, contents protected, and retention enforced—not just web-app logs masked.

### 13.2. Support staff also need disclosure boundaries

If the public API does not disclose usernames, yet a staff member reads the name aloud as soon as a caller recites the right email or date of birth, the disclosure leak still exists.

Support tools need to separate:

- Permission to locate profiles to handle incidents.
- Permission regarding which fields can be viewed.
- Permission regarding what can be disclosed to the caller.
- Permission to modify recovery methods.

Staff being able to see a profile does not mean every caller is entitled to hear that profile's contents. Sensitive accesses and disclosures must be logged per policy.

### 13.3. Do not fix only one endpoint

Check for the same leak across sign-in, registration, password reset requests, mobile APIs, member lookup tools, and admin interfaces.

Closing one disclosure path is ineffective if another path still returns "email already exists" or account lists to the same caller without proper basis. The public exposure of every feature must be a deliberate decision.

## 14. End-to-end example: one email across two scopes

Linh forgot her username on a learning system. The address `linh@example.test` was also used for an account in a private group. All data in this example is hypothetical.

Weak design returns:

~~~json
{
  "accounts": [
    {
      "username": "linh.study",
      "workspace": "engineering-class"
    },
    {
      "username": "linh.private",
      "workspace": "private-community"
    }
  ]
}
~~~

Someone knowing only the email has both relationships confirmed.

Alternative design:

1. The intake endpoint returns a generic message without stating there are two accounts.
2. The request scope stays within the boundaries permitted by that interface, without querying to advertise private groups.
3. Background processing evaluates current contact bindings and the learning scope's policy.
4. If eligible, the system sends a neutral link over the registered channel.
5. When Linh requests to view, the server re-checks the grant and contact binding.
6. The result reveals only `linh.study` if that is the authorized set; it does not include `totalCount` across other scopes.
7. Linh uses the username on the sign-in page and still has to complete password, MFA, or passkey as normal.

If this mailbox is a shared address or shows signs of compromise, policy may require extra proof before step 6. The system does not treat an email verified years ago as a permanent guarantee of the current user.

If Linh also lost her password and MFA device, viewing the username only solves recalling the identifier. Do not use the disclosure grant to pivot automatically into resetting the password, disabling MFA, or registering a new key.

## 15. Scenarios to verify during implementation

The table below describes expected outcomes for building tests, not test results already run.

| Scenario | Expected outcome |
| --- | --- |
| Valid email with an account vs. without an account | Public response does not confirm the lookup outcome |
| Active account vs. disabled account | Status is not exposed via body or HTTP status code |
| Unverified or replaced channel | Username is not sent via an ineligible binding |
| Caller asks to send results to a new address | Data is not routed to that channel based solely on the request |
| One, many, or zero matching accounts | Count is not exposed before authorization |
| Same email across multiple tenants | Results do not expand beyond the permitted scope |
| Generic response, yet client state contains username | Considered a leak; data must be removed from the response |
| Only the matched branch calls a slow email service | That latency must not enter the public response |
| Only real accounts hit delivery throttling | Do not return delivery status or cooldown revealing the outcome |
| Probing across multiple IPs | Controls exist per identifier and scope in addition to IP |
| Submitting multiple variants of the same address | Use consistent identifier contract; do not merge wrongly |
| Email scanner opens GET | Does not receive username and does not consume the grant |
| Token misused for another purpose | Disallowed from setting password, changing MFA, or adding passkeys |
| Two concurrent requests consume one grant | At most one transitions validly to view permission |
| Channel changes after token issuance | Disclosure step detects the change per policy |
| Username changes before viewing result | Does not return old rename history outside granted permission |
| Tampering with `accountId`, `tenant`, or requested fields | Cannot exceed the server-issued list and scope |
| Expired view or revoked contact binding | Cannot continue reading via old context |
| Requester knows victim's biographical info | Not disclosed via support based solely on those facts |
| Inspecting proxy logs, APM, queues, and analytics | No unnecessary copies of tokens or identity links |
| Seeing username then calling another recovery endpoint | Must still satisfy separate proof policy |
| Sending many unverified requests targeting a victim | Does not lock the account or revoke valid sessions |

When evaluating anti-enumeration effectiveness, compare body, HTTP status, redirects, cookies, response size, and latency distributions in an authorized test environment. A single response looking identical is not enough to conclude there is no leak.

Username recovery must help authorized users obtain the right identifier while keeping unauthorized relationships confidential. The critical boundaries run from public request to channel-control proof, and from that proof to the permitted disclosure dataset; no step automatically grants sign-in access or changes authentication methods.
