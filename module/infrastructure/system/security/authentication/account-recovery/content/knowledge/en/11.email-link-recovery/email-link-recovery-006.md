# Recovery link confirmation

When a user opens a recovery link in an email, the server must determine what has been proven and which actions are permitted next. A single URL load is not enough to conclude the user has actively confirmed: email scanning systems, link preview tools, and browsers can open the page before them.

This lesson belongs to the **Email Link Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module. The focus is designing the email link confirmation step when a user has lost a password, MFA, passkey, or authentication device. The flow must protect single-use tokens, prevent replay, assess risk, and control privileges and sessions to reduce account takeover risk.

After this lesson, you can:

- Separate page opening, link confirmation, and recovery completion into steps with distinct privileges.
- Avoid consuming tokens merely because scanners or preview mechanisms load the link.
- Verify tokens and transition state atomically, including when two requests arrive concurrently.
- Issue restricted recovery grants, protect confirmation against CSRF, and minimize token leakage.
- Handle expiration, page reloads, lost responses, and opening links on another device.

## 1. What does link confirmation prove?

A recovery link typically contains a random secret sent to the account's verified email. Whoever presents the secret likely had access to the email, a forwarded copy, or another place where the link leaked.

This is proof of access to the email channel's secret in a specific context. It does not prove absolute legal identity, mailbox security, or permission to bypass all other authentication factors.

Three steps must be distinguished:

| Step | What does the user or software do? | What may the server allow? |
|---|---|---|
| Open link | Load landing page via GET | Display instructions and create a temporary form context |
| Active confirmation | Submit POST from a protected form | Verify token, consume link privilege, and create a restricted recovery grant |
| Complete recovery | Submit new password or complete additional proof | Apply only the authorized change and handle sessions per policy |

The "Link confirmed" screen must not lead the user to believe the password has already changed or MFA has been restored. UI state must accurately reflect the business step.

An email link sufficient for the product's password reset flow is not necessarily sufficient to recover MFA or register a replacement passkey. Required assurance is decided by recovery purpose and account risk.

## 2. Why not consume tokens via GET?

Email systems may load links to detect malware. Messaging apps may fetch metadata to build previews. Users may open a link by mistake and close the page. If GET marks the token used, the real user will see an invalid-link notice without having acted.

Dangerous example:

```text
GET /recovery/link?token=...
    mark token used
    remove MFA or sign in to account
    redirect to next page
```

Changing GET to an endpoint named "confirm" does not solve the problem if the page still auto-submits a POST on load. An intentional confirmation action, such as a "Confirm and continue" button, is required instead of JavaScript auto-submitting when the page opens.

Page-loading requests such as GET, HEAD, or prefetch must not:

- Change passwords, update email, or remove authentication factors.
- Mark recovery completed.
- Consume the recovery token or put the token into a scanner-reserved state.
- Create a regular sign-in session or revoke the victim's sessions.
- Extend token lifetime or reset security counters.

Creating an anonymous browser cookie or temporary form context does not equate to changing the account's privilege state. Creating this context still needs resource limits so it does not become an abuse vector.

A POST with a confirmation button separates ordinary page-loading behavior from business actions. It does not definitively prove a human is present: capable automated software can still submit POSTs. For high risk, additional proof and risk assessment are required rather than relying solely on user agent, CAPTCHA, or assuming scanners only send GET.

## 3. A reference confirmation flow

This lesson uses the design: **a confirmation POST consumes the link and creates a server-stored recovery grant bound to the flow and browser**. The grant confers only restricted privilege to proceed; it is not a regular sign-in session.

```mermaid
sequenceDiagram
    participant U as User or scanner
    participant B as Browser
    participant S as Recovery service
    participant D as State store
    U->>B: Open email link
    B->>S: GET link containing token
    S->>S: Validate structure and create temporary context
    S-->>B: Redirect to clean confirmation page
    B->>S: GET form page
    S-->>B: Instructions and confirm button
    Note over S,D: Link not yet consumed, no recovery privilege granted
    U->>B: Actively confirm
    B->>S: POST confirmation with flow and CSRF token
    S->>D: Atomically verify and consume link
    D-->>S: Restricted grant bound to flow and browser
    S-->>B: Redirect to appropriate recovery step
    B->>S: POST completion with required proof
    S->>D: Consume grant and apply change
    S-->>B: Completion result
```

A design may choose to consume the email token only when the user submits the new password, rather than having an intermediate grant. If choosing that approach, still ensure GET does not alter privileges and the final step consumes the token atomically. Do not mix the two models to the point where the token gets marked used with no valid way to continue.

## 4. Moving the token from URL into a controlled context

### 4.1. Initial entry page

An illustrative link can be:

```text
https://accounts.example.com/recovery/link?t=<opaque-token>
```

`opaque-token` is an unpredictable random secret, not an email, account ID, or time-derived string. For example, a design might generate 32 cryptographically random bytes encoded in Base64url. Randomness size and encoding must be explicitly specified in implementation.

The server enforces length limits and character-set validation before processing. The token is opaque data: do not change casing, normalize Unicode, strip characters, or try fixing near-match strings to find a valid token.

The entry page can perform these steps without consuming the link:

1. Receive the token over HTTPS and parse strictly.
2. Compute the lookup digest; do not log the raw token.
3. Create a temporary flow bound to a browser cookie secret and the candidate digest.
4. Redirect to a confirmation page with no token remaining in the URL.

Example redirect response:

```http
HTTP/1.1 303 See Other
Location: /recovery/confirm?flow=<random-flow-handle>
Cache-Control: no-store
Referrer-Policy: no-referrer
Set-Cookie: __Host-recovery-browser=<random-secret>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The illustrative cookie is server-generated, has no Domain attribute, and travels only over HTTPS. When a valid cookie already exists, the system needs proper lifecycle management rather than unconditionally overwriting it every time a tab opens.

The flow handle must not itself grant recovery privilege. The server must verify it is accompanied by the right browser binding; someone knowing only the handle from the URL must not be able to use it to confirm or continue.

### 4.2. Do not lock the token to the first browser on GET alone

A scanner may create its own temporary flow. That flow has no authority to consume the token and must not claim ownership of the link to block the real user from opening it later.

A GET open can record a short-lived form context, but must not set a "token now belongs to this browser" flag on the link record. Binding the grant to the browser happens when the confirmation POST succeeds.

If the user opens the same link in two tabs, each tab needs a clear flow. Avoid a single session variable like `currentRecoveryAccount` overwritten by a new tab, causing an older tab's form to affect the wrong account.

In this model, the server can store the candidate token's digest in the flow instead of the raw token. Public APIs must not accept the digest in place of the original token. Access to the flow store must be restricted because its internal state participates in privilege issuance.

### 4.3. Clean URLs do not erase every trace

Redirecting does not delete the token that already passed through CDNs, load balancers, reverse proxies, or access logs on the first request. Redaction or stripping configuration must cover the entire path, including tracing, error reporting, and customer support tools.

Recovery pages should avoid third-party resources, analytics tools, and unnecessary scripts. Use `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, and an appropriate content policy. Do not allow service workers or application caching mechanisms to store recovery secrets.

If choosing URL fragments to reduce sending the token in the initial request, a dedicated client design is required: fragments do not reach the server on their own, JavaScript must handle them, and risks remain from XSS, history, or extensions reading the token. This is not an automatic substitute for token protection and active confirmation.

## 5. Confirmation page and CSRF protection

The confirmation page should describe the specific action, for example:

> Confirm the link to continue resetting your password. Your password has not been changed at this step.

The confirm button sends a POST with the flow handle and a CSRF token bound to the flow and browser binding. Do not use the email token as the CSRF token and do not check only "request has cookie" and treat that as sufficient.

An illustrative request:

```http
POST /recovery/confirm HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Origin: https://accounts.example.com

flow=<flow-handle>&csrf=<csrf-token>&operation=<confirmation-operation-id>
```

Relevant checks include:

- The flow exists, is unexpired, and belongs to the right browser binding.
- The CSRF token matches the form context.
- Origin or source metadata matches application policy where applicable.
- Content type, method, and request size conform to contract.
- Quotas and risk signals are evaluated per policy.

`SameSite` helps mitigate certain cross-site request styles but does not replace a CSRF token. Origin is also not proof of account ownership and should not be compared against an untrusted Host header. Canonical origins must come from controlled configuration.

Do not embed the confirmation page in an external party's iframe. Policies such as `frame-ancestors 'none'` can reduce clickjacking where appropriate for the product. The UI must not auto-submit or attach confirmation to page-load events.

If the user is signed in to account B while the link belongs to account A, the server must not pull B from the active session and apply recovery to B. The flow's target comes from the authenticated token record. Account-switching context should be clarified appropriately without silently altering the current sign-in session.

## 6. Atomic token verification and grant issuance

### 6.1. Fields that must be bound

A link record may include:

```text
RecoveryLink
  link_id
  token_digest
  account_id
  tenant_id
  purpose
  channel_id
  channel_version
  security_version
  expires_at
  state
  consumed_at

ConfirmationFlow
  flow_id
  browser_binding_digest
  candidate_link_digest
  csrf_digest
  confirmation_operation_id
  state
  resulting_grant_id
  expires_at

RecoveryGrant
  grant_id
  flow_id
  account_id
  tenant_id
  purpose
  proof_type
  permitted_actions
  required_additional_proofs
  security_version
  channel_version
  expires_at
  state
```

Field names are a conceptual model. `proof_type` records email link proof; it must not be promoted to a stronger authentication level simply because the page displayed successfully.

Upon confirmation, the server checks at least:

1. The candidate token digest matches a valid link.
2. The link is not consumed, revoked, or expired per server time.
3. Tenant and purpose match the endpoint and flow being processed.
4. The account remains eligible for that recovery type.
5. Delivery channel and channel version still comply with policy.
6. Security state version has not changed in a way that invalidates the link.
7. Risk requirements or additional proofs remain intact.

Do not trust `account_id`, email, purpose, or action submitted via hidden fields to override values already bound to the token.

### 6.2. Do not use separate read-then-write

Doing `if token unused -> issue grant -> mark used` can let two requests pass together. A transaction, locks, or conditional updates with appropriate uniqueness constraints are required.

Illustrative pseudocode:

```text
confirmRecoveryLink(flowHandle, csrf, operationId, browserSecret):
    validateRequestAndApplyLimits()
    validateFlowBindingAndCsrf(flowHandle, browserSecret, csrf)

    begin transaction
        flow = lockFlow(flowHandle)
        recheckFlowBindingAndExpiry(flow, browserSecret)

        if flow.alreadyConfirmedFor(operationId):
            grant = loadGrantBoundToSameBrowserAndFlow(flow)
            requireGrantStillEligibleForContinuation(grant)
            commit
            return redirectToExistingRecoveryStep()

        link = loadCandidateLink(flow.candidateLinkDigest)
        lockAccountSecurityStateAndLinkInDefinedOrder(link)
        requireLinkEligible(link, serverNow())
        requirePurposeAndVersionsStillValid(link, flow)

        grant = createRestrictedServerSideGrant(
            accountId = link.accountId,
            purpose = link.purpose,
            flow = flow,
            expiry = allowedGrantDeadline(link)
        )

        consumeLinkWithConditionalUpdate(link)
        recordSuccessfulConfirmation(flow, operationId, grant.id)
    commit

    return redirectToRecoveryStep()
```

The pseudocode illustrates privilege and storage boundaries, not a complete implementation. Lock ordering must be consistent with channel-change, security-version-increment, and recovery-completion endpoints to prevent deadlocks or checking against stale state.

Creating the grant, consuming the link, and recording confirmation must succeed together. If the consumption update affects anything other than exactly one record because another request won, the transaction must not leave a new grant behind.

If two browsers confirm the same link concurrently, only one state transition may win. The other browser must not read the winning browser's grant merely because it knows the same email token.

## 7. Grants after confirmation must carry restricted privileges

A recovery grant may allow viewing the new-password form or proceeding to a defined verification step. It should not access internal mailboxes, edit profiles, create API keys, make payments, or open the entire application like a regular sign-in session.

Limits to define:

| Property | Requirement |
|---|---|
| Target | One fixed account ID and tenant |
| Purpose | One bound recovery type |
| Permissions | Only the actions required for that flow |
| Lifetime | Short lifetime, with an absolute deadline |
| Browser | Bound to the flow and appropriate browser-binding secret |
| Proof | Explicitly records email proof obtained and what remains missing |
| Replay | Consumed grants cannot be reused to repeat the action |

For example, a product might set the email link limit to 15 minutes and the grant to at most 5 minutes. One option sets the grant deadline to the lesser of the link's remaining lifetime and confirmation time plus 5 minutes. These numbers are illustrative only; choose based on risk and actual experience.

Page refreshes or POST retries must not extend the deadline. Do not copy the query token into URLs of subsequent steps and do not return the original token in JSON for the frontend to hold long-term.

In a server-side grant design, the browser secret issued before confirmation alongside its corresponding flow allows continuing only that flow's grant. The browser secret must be server-generated and unpredictable, never accepting an arbitrary client-chosen value. A bare flow ID or a cookie pre-fixated by someone else must not suffice for privilege.

Regular sign-in sessions have their own lifecycle. If sign-in occurs later, create or rotate the session per session-fixation prevention policy; do not upgrade an entire recovery flow into a full-privilege session merely by flipping a simple flag.

## 8. Completing recovery and controlling sessions

The link confirmation step should not change credentials. When the user submits the final action, the server must re-check that the grant is valid, purpose matches, security state has not changed, and additional proofs are sufficient.

For password reset, the flow may include:

1. Validate the new password against policy to avoid consuming privilege merely over fixable input errors.
2. Perform expensive work appropriately outside long lock scopes where possible.
3. Inside a transaction, re-verify the grant and account state.
4. Apply the new password, consume the grant, and increment required security versions consistently.
5. Invalidate old recovery privileges per policy.
6. Record notification intent and handle sessions or refresh tokens via an appropriate durable mechanism.

Two concurrent completion requests must not execute as two independent privileges. If the session store resides in a separate system, a consistent process is needed for revoking or checking session versions; do not assume a database transaction automatically rolls back external network calls.

For MFA or passkeys, email proof may only unlock additional verification steps, waiting periods, or review. Do not allow an endpoint with purpose `PASSWORD_RESET` to be used to invoke `REMOVE_MFA` or `REGISTER_REPLACEMENT_PASSKEY` actions merely by altering a parameter.

Apply session controls only after an eligible action per policy. Someone merely opening or confirming an incomplete link should not automatically wipe all of a victim's sessions and become a disruption vector.

## 9. Retries, expiration, and other devices

### 9.1. Lost response after confirmation POST

The server may commit link consumption and grant creation, yet the browser fails to receive the redirect. Returning only "token already used" on retry leaves the legitimate user stuck between steps.

In this model, the flow stores the confirmation operation ID and resulting grant. A retry from the right browser binding and right flow can resume the still-valid grant without consuming the token again. Because the grant lives server-side, there is no need to return the email token or expose an API fetching secrets by operation ID.

Conditions to recover the outcome must be strict:

- Same confirmed browser binding and flow.
- Same recorded confirmation operation.
- Grant is unexpired, unconsumed, and unrevoked.
- No change in account ID, purpose, or proof requirements.

If the grant has already been used to complete, do not reopen the privileged form merely because an old POST was resent. An appropriate result can be shown in a permitted context without creating new privileges.

### 9.2. Expired or used links

Display brief guidance such as "This link is no longer available. You can start a new recovery request." Do not return the token, full address, or internal account details in public error messages.

Do not silently extend the link when the page is opened, and do not endlessly auto-send new emails. New requests must pass normal anti-abuse limits and issuance policies.

### 9.3. Opening email on another device

Email is often opened on a different device from where the request began. Requiring an identical IP or always having cookies from the initiation step can block legitimate users.

If the product allows continuing across devices, an unconsumed link can create a new temporary flow on the device opening the email and confirm there. Only after confirmation succeeds is a grant bound to the continuing device or browser.

If a high-risk flow requires returning to the original device or adding proof, the UI must explain and provide a safe alternative path. Never copy a grant to a new device merely by entering an email or knowing a flow ID.

Once a link has been consumed on device A, reopening the same link on device B must not automatically retrieve A's grant. The system needs a specifically designed handoff protocol or an appropriate new recovery request.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| GET consumes token | Scanner burns the link before the user | Separate page load from active confirmation POST |
| Page auto-POSTs on load | Preview mechanism can trigger confirmation | Require explicit action and maintain risk checks |
| GET locks token to first browser | Scanner claims context and blocks user | Temporary flow holds no claim over the token |
| Checking expiration only | Used or revoked tokens still accepted | Check state and versions alongside atomic transitions |
| Grant issued before marking token used | Race condition creates multiple privileges | Combine changes within an atomic boundary |
| Link belongs to A yet uses account ID from session B | Recovery modifies the wrong account | Take target from authenticated token record |
| Email confirmation auto-creates full session | Email proof is over-privileged | Scope grants strictly by purpose and action |
| Token appears in analytics, logs, or external redirects | Others can steal the recovery secret | Strip tokens from sinks and control page resources |
| Retry from different browser retrieves grant | Anyone with old link hijacks next step | Resume outcome only within matching browser binding and flow |
| Confirming allows disabling MFA | Lowers account assurance | Preserve additional verification requirements |

Redirect destinations must come from configuration or permitted sets. Never concatenate the Host header or accept an arbitrary `returnUrl` and forward tokens or grants to another domain. Request redirect parameters must not alter the recovery authorization target.

Even a link with an intact signature or valid token can be forwarded by an attacker to a victim. Therefore, avoid auto-signing in or auto-linking accounts right upon confirmation, and make the action's purpose explicit. How account context is displayed must balance helping verify the right target with protecting personal data.

## 11. Real-world scenario

Lan requests a password reset. Before Lan opens the email, the corporate scanning system accesses the link via GET.

In a secure design, the scanner only creates its own form context. The link remains unconsumed. Lan opens the email on a phone, sees the instruction page, and actively clicks the confirm button.

Lan's POST checks flow, CSRF, token, purpose, and security version. The server consumes the link and creates a grant allowing only continuing password reset. If the response is lost, the same flow on the phone can resume the still-valid grant.

Lan submits the new password. The server re-verifies the grant, applies the change once, invalidates necessary old privileges, and handles sessions per policy. Neither a scanner GET nor a late old confirmation POST alters account state again.

If Lan is recovering MFA rather than a password, the email confirmation outcome may only advance to the next step required by policy. The same email link does not become permission to remove all authentication methods.

## 12. Design verification criteria

| Scenario | Expected outcome |
|---|---|
| Scanner sends GET or HEAD multiple times | Does not consume token and does not grant privileges |
| Scanner creates flow before user | Does not claim confirmation rights from the real user |
| Page loads without user clicking button | Does not auto-POST confirmation |
| POST missing CSRF or wrong browser binding | Does not consume link or grant privilege |
| Malformed token, wrong purpose, or wrong tenant | Controlled rejection; does not try fixing or switching target |
| Two browsers POST simultaneously | Only one link consumption succeeds |
| Transaction fails after grant creation step | Leaves no privileged grant behind when link consumption failed to commit |
| POST succeeds but redirect is lost | Matching flow and browser can resume the created grant |
| Retry via another flow after token is used | Does not retrieve the winning flow's grant |
| Opening two tabs for two accounts | Each flow preserves its own account ID without overwriting each other's context |
| Account changes channel or security version before confirmation | Re-checked and invalidated per policy |
| Grant expired or consumed | Cannot reopen privilege via refresh or old POST |
| MFA recovery with email proof only | Retains additional verification step when required |
| Initial URL traverses proxies and tracing | Token removed from recorded data at all necessary layers |
| Client modifies redirect to another domain | Does not forward secret or privilege outside permitted destinations |
| Link confirmed without completing | Credentials and sessions remain unchanged outside policy |

Operational observability should distinguish page opens, valid confirmations, blocked confirmations, issued grants, and completed recoveries. Log correlation IDs alongside appropriate reason codes; do not log raw tokens, secret cookies, or CSRF tokens in regular logs.

The confirmation step succeeds in its goal when privileges are granted only after active verification and atomic state transition; scanners cannot burn links; grants permit only the exact recovery action; and all credential and session changes continue to await the security prerequisites of the completion step.
