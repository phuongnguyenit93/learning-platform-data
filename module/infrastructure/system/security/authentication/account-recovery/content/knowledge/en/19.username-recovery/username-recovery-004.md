# Designing username delivery messages

## 1. Sending a username is an information disclosure action

In the **Username Recovery** chapter, after determining an eligible recovery route, the system needs to deliver the username to the user. A **username delivery message** is the message that does this: email content, text message, or instructions to open a controlled viewing page.

A username is not a password, yet linking it to an email, phone number, organization, or specific service can still be sensitive information. Sending it to the wrong person can expose account existence, identity, or membership, while aiding subsequent attack steps.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the message must help users retrieve their identifier when regaining access, while coordinating with verification, abuse prevention, and session control. It must never silently become a sign-in link, password reset token, or bypass for MFA and passkeys.

For example, Thao forgot her username and entered her email into the recovery form. The submitter's browser has not yet proven control over the mailbox. The system may send information through a permitted channel, but should not display the username directly on the public screen merely because a matching account was found.

A good message clearly answers:

- What information is permitted for disclosure, to which subject, and over which channel?
- Do the subject, preview text, and body disclose more than necessary?
- What action does the user need to take, and what permission does that action actually grant?
- If the recipient did not request it or the link is no longer usable, what should they do?
- If the username or destination address changes while queued for delivery, is the message still accurate?

## 2. Separating the public response from the private delivery message

### 2.1. The public form only confirms intake

An illustrative response for a format-valid request:

> If matching recovery information exists, instructions will be sent through the registered channel.

This response does not confirm the email has an account, does not state how many usernames exist, does not expose organizations, and does not return a partially masked username.

Even partially masked data like `th***89` can help outsiders confirm an account. Masking characters does not automatically make data safe for public disclosure.

### 2.2. Messages sent to an authorized channel have a different goal

The private message may disclose the username since that is the goal of recovery, but only within what policy permits for the receiving channel. This is a deliberate disclosure to whoever controls the channel, not a guarantee that everyone able to read the message is the sole account owner.

Shared mailboxes, unlocked devices, or compromised email accounts all affect the level of protection. If the account relationship is highly sensitive, a more suitable disclosure mechanism is needed—potentially requiring additional proof on a viewing page.

### 2.3. Knowing a destination address is not proof

The server must pick a registered channel authorized for recovery. Do not let submitters supply an arbitrary `deliveryTo` and receive someone else's username.

If the user can no longer access the old channel, a verification workflow is needed to replace or recover the channel. Do not solve this with an "Enter a new email to send to" field lacking independent proof.

## 3. Choose the disclosure format before writing content

There are two common formats, with distinct characteristics:

| Format | How it works | Benefits | Limits |
|---|---|---|---|
| Send username directly | The username appears in the message body | Fewer steps, no need to open a secret link | Information persists in inbox, backups, and device previews |
| Send link to a viewing page | Message holds only instructions and scoped view authorization | Can re-check status before disclosure, bound time and scope | The link is a forwardable secret; needs anti-leak and anti-reuse design |

Switching from a direct username to a link sent to the same mailbox **does not by itself create an independent authentication factor**. Anyone controlling the mailbox can read or use the link, unless the landing page requires further proof per policy.

Conversely, the link format is valuable when you need to re-verify that the account still exists, the username is still current, or the receiving channel has not been revoked. Once a direct-username email is sent, recalling every copy cannot be guaranteed.

Either format must have a clear scope. "View username" does not implicitly include "sign in," "reset password," "add passkey," or "disable MFA."

## 4. Required components of the message

| Component | Appropriate content | What to avoid |
|---|---|---|
| Sender | Product name and trusted configured sending domain | Taking sender name or address from untrusted request data |
| Subject | Short notice about information the recipient requested | Putting username, full email, sensitive organization, or tokens in the subject |
| Opening | State the username recovery purpose | Asserting the recipient definitely made the request |
| Primary information | Permitted username or scoped view link | Passwords, MFA codes, backup codes, other account data |
| Instructions | How to reach the right app or sign-in page | Arbitrary URLs supplied by submitters, hard-to-inspect short links |
| Expiration if any | Real lifetime of the view permission, with clear timezone | Promising an expiration that disagrees with server data |
| Handling unwanted requests | Can ignore; guide to open the app if suspicious signs appear | Causing panic or asking to reply with secrets |
| Impact boundary | Accurately state the request does not change credentials | Promising absolute safety solely from sending a message |

Subjects and preview snippets can appear on lock screens. Do not put secrets or protected identifiers in those places. Even the product name in the sender field can indicate service usage; weigh this against product sensitivity, not just the message body.

Do not insert full name, avatar, customer ID, administrative role, or full IP address just to make a username recovery email feel personalized. Every added field increases exposed information if the message reaches the wrong person.

## 5. Template for sending a username directly

The template below is suitable only when policy permits direct disclosure over an evaluated receiving channel. Variables are placeholders for illustration, not real data.

```text
Subject: Information you requested

Hello,

A request to find your username on {{product_name}} was received.

Username:
{{username}}

To sign in, you can open the {{product_name}} app directly
or visit the official page:
{{official_login_url}}

This request does not change your password, MFA, passkeys, or sign-in sessions.
If you did not send this request, you can ignore this message.

If these messages repeat frequently or you notice unusual activity,
open the app or official site to review security guidance.

Do not send passwords, verification codes, or backup codes when replying to this message.
{{product_name}}
```

Statements about impact are accurate only if the username delivery flow truly makes no changes to credentials or sessions. Never copy the template onto a flow with different behavior while keeping the same promises.

`official_login_url` must come from trusted configuration. An illustrative address could be `https://accounts.example.com/login`; real products use their own configured official domain. Do not use `Host`, `returnUrl`, or arbitrary submitter-supplied domains to construct links in the message.

The username must be shown accurately, distinguished from display names or contact emails. Do not strip diacritics, change case, replace spaces, or add decorative characters if doing so could cause the user to copy a different identifier.

If the system supports multiple login identifiers, send only the type the user can use in the current context. An internal SSO identifier is not necessarily a string to type into a local password form.

## 6. Template leading to a username viewing page

### 6.1. Message body

```text
Subject: Instructions to recover your username

Hello,

A request to find your username on {{product_name}} was received.

You can open the following page to continue:
{{username_recovery_url}}

View access is valid until {{expires_at_with_timezone}}.
This link is only for viewing your username and does not change
your password, MFA, or passkeys.

Do not forward this link to others.
If you did not send this request, you can ignore this message.

You can also open the {{product_name}} app or official website directly
to start recovery again.

Do not send passwords or verification codes when replying to this message.
{{product_name}}
```

Displayed times must be built from the server-side expiration with an explicit timezone. Do not promise "single-use" if the server does not enforce it, or print a deadline different from the token's actual expiration.

If the viewing page requires additional proof, the message should state clearly that the user may be asked to complete a verification step. Do not promise that clicking the link will unconditionally display the username in every case.

### 6.2. View permission must be separated from sign-in permission

A challenge model might include:

```text
username_disclosure_challenge:
  challenge_id
  token_verifier
  purpose = DISCLOSE_USERNAME
  account_id
  tenant_id
  identity_version
  recovery_channel_id
  recovery_channel_version
  expires_at
  consumed_at
```

Tokens must be generated unguessably and verified server-side. They bind to a stable account identifier, not merely a mutable username string that could be reassigned to another account.

At disclosure time, the server checks purpose, expiration, single-use status, account state, and relevant versions. Do not let the client alter `account_id` or `tenant_id` to use the view permission for someone else.

This token must not be accepted at sign-in, password reset, MFA removal, or passkey registration endpoints. A username-viewing context must also never be promoted into a full-privilege account session.

### 6.3. Link scanner considerations

Mail systems may open links ahead of the user. One design approach is having the `GET` request render only an intermediate page, without immediately disclosing data or consuming the final view permission. The user actively continues via an appropriately protected state-changing action, at which point view permission is re-verified and consumed.

This reduces the impact of scanners that simply fetch links normally. It does not prove the button clicker is the account owner, does not stop all automated tools, and does not replace extra proof when policy requires it.

Pages carrying view permissions or usernames need appropriate cache headers, such as `Cache-Control: no-store`, and proper referrer controls. Avoid tracking assets or third-party content that could receive the recovery URL or data. Tokens in URLs must be stripped from logs across all layers that can log URLs, not just application code logs.

## 7. Building safe and usable messages

### 7.1. Separating data from message structure

Usernames, product names, and display values must be treated strictly as data. For HTML, use the template engine's context-appropriate auto-escaping; never mark a user-influenced value as trusted raw HTML.

Example display structure, assuming the template engine auto-escapes variables:

```html
<p>Your username:</p>
<p><bdi>{{ username }}</bdi></p>
<p>Open the app or official sign-in page to continue.</p>
```

Display elements are not an authorization layer. The username value must still come from authoritative data and be escaped. Links inside HTML attributes must also be constructed from allowed domains, rather than merely escaping a client-provided URL.

Headers such as sender, recipient, and subject must be constructed with proper libraries, not raw string concatenation that could allow newlines or submitter-controlled header structure.

### 7.2. Keeping the plain-text version complete and meaningful

Do not put the username only inside an image or an ambiguously labeled button. People using assistive tools, disabling image loading, or using simple mail clients must still understand the essential content.

If both HTML and plain text exist, both versions must agree on username, target domain, expiration, and action scope. Do not let the HTML say "view username" while the plain-text version contains an automatic sign-in link.

Avoid formatting that causes users to accidentally copy decorative punctuation along with the username. For identifiers containing Unicode, verify rendering and bidirectional text handling; do not alter the identifier inside the message to mask a naming-policy issue.

### 7.3. Locale and branding from trusted sources

Select translations from vetted configurations or language choices. If a translation is missing, use a clear fallback. Never insert verbatim free-form text from the submitter as a system message.

In multi-tenant environments, tenant names and branding must come from managed configuration. Customizations must be constrained so recovery emails cannot be turned into vehicles for spoofed messaging.

## 8. Choosing the right recipient when data changes

### 8.1. The address used must be an authorized channel

A previously verified channel still needs evaluation against current policy. Phone numbers can be reassigned, mailboxes can become shared, or addresses may have changed on the account.

Do not treat a non-empty email field as sufficient eligibility to receive information. Do not automatically apply rules like deleting dots or stripping `+` suffixes to merge addresses across all providers. Use mappings and recognition rules designed when the channel was registered.

### 8.2. Queues must bind the right account and channel version

A delivery job should reference the account and channel by stable identifiers while recording expected versions. When dequeuing the job, the worker re-checks that the account remains eligible, the channel remains permitted, and the versions still match.

If the channel changed, do not silently redirect to the new channel simply by reading the latest email field. Authority from the initial request may not cover the new address. Policy should cancel the stale job or re-evaluate to create a newly authorized job.

The username can also change while queued. Never send a username that has since been granted to another account. One simple policy is canceling when the identity version changes and asking to restart; another is re-evaluating and building the message with the current identifier. Choose explicitly, rather than accidentally mixing an old username with a new account.

### 8.3. Pre-send checks do not make sent messages recallable

Checking immediately before sending reduces stale-data risk, yet a window still exists between check, provider acceptance, and recipient reading. No ordinary database transaction can guarantee recalling all copies of a direct email once sent.

If validity control right up to viewing time is required, the link format allows re-checking and invalidating permissions based on channel or identity version. However, once a recipient has viewed or copied the info, that mechanism cannot revoke knowledge already disclosed.

## 9. Multiple accounts, multiple tenants, and shared contact channels

One email may relate to multiple accounts, or one person may have multiple usernames across organizations. Do not assume every account sharing an email string may be listed in a single message.

Determine:

- Which accounts have that channel verified and authorized for recovery?
- Is the current organizational context reliably established?
- Is disclosing organization names or account counts permitted?
- Does the mailbox belong to an individual, a group, or a shared role?

If recovery is authorized only within a single tenant, the content must not pull in lists from other tenants. If policy permits multiple identifiers in one message, label them enough for the recipient to use them correctly, without adding roles, permissions, or organizational details beyond necessity.

Do not send phrases like "You also have three accounts in other organizations" just as an extra tip. That is a separate disclosure requiring a separate authorization decision.

For SSO-linked accounts, the message can direct users to the organization's sign-in page instead of giving a username unusable on a local form. Instructions must match the authentication model rather than inadvertently encouraging users to start password reset in the wrong place.

## 10. Email, SMS, and in-app notifications

### 10.1. Email

Email suits instructional content, though bodies can be forwarded, backed up, and synced across devices. Choose sender addresses and sending-domain authentication suited to the mail infrastructure while keeping links consistent with official domains.

Do not add tracking pixels or third-party analytics links to messages merely to see whether the user opened them. Those elements can generate extra recipient correlation data and complicate the recovery path.

### 10.2. SMS

SMS has limited display space, can appear directly on lock screens, and carries phone-number channel risks. Do not shorten messages to the point of losing the product name, purpose, or cues for recognizing official links.

Example if policy permits direct delivery:

```text
{{product_name}}: Your requested username is {{username}}.
This request does not change your password. If not requested, ignore.
```

This is only a content sample. Test actual length and encoding, especially with Vietnamese diacritics and long usernames. Never truncate a username to fit a limit and send a wrong identifier. When content does not fit, use another permitted format instead of arbitrarily splitting secrets across messages.

Do not use hard-to-verify shortened URLs just to save characters. If choosing a view link, users still need to recognize the official domain and operation purpose.

### 10.3. In-app or push notifications

A registered device can offer another delivery path, yet push notifications do not mean the person holding the device is a recently authenticated owner. You can notify only that instructions exist and require opening the app before viewing the identifier.

Do not push the full username onto lock screens unless policy permits. Do not select an old device token or a revoked device simply because it still exists in the database.

## 11. Anti-spam, resends, and delivery failures

### 11.1. Request submission must not become a harassment tool

Outsiders can enter a victim's address repeatedly. The system needs appropriate limits by account, destination, access source, and time window. Do not rely on IP alone and do not let public requests permanently deprive the real owner of recovery ability.

Repeated requests within a window can be coalesced or ignored per policy. The public response must stay neutral, never revealing whether an email received a message or is currently throttled per account.

A username recovery request itself should never change passwords, log users out, or revoke authentication methods. Those side effects exceed the purpose and can be abused for denial of service.

### 11.2. Resending does not mean revoking all prior view permissions

If every new request immediately invalidates prior links, an outsider can continuously request to prevent the legitimate user from opening the email they just received. Design active view counts, lifetimes, and resend policies so they do not create a trivial disruption path.

On the other hand, do not issue unlimited links. Finite limits, request coalescing, and clear challenge states balance usability with abuse prevention.

If only a token verifier is stored, the system cannot recompute the plaintext token to reconstruct the exact same link. Resending the exact original secret message requires a mechanism holding protected content for the needed period, such as a short-lived encrypted delivery payload. In that case, manage read permissions, keys, and deletion timelines; do not describe it as if only one-way data existed.

Another option is issuing a new view permission under a defined policy. That requires weighing the validity of older permissions and external disruption risks, rather than blindly minting a new token on every click.

### 11.3. Do not promise exactly-once delivery when infrastructure cannot guarantee it

If the provider accepted a message yet the response was lost, the worker might not know it was accepted. Retrying can produce duplicates. Use operation identifiers, delivery states, and provider deduplication where available, while designing content to tolerate duplicate receipt.

Do not let delivery retries create extra accounts, alter credentials, or grant broader access. For used or expired links, the landing page should offer appropriate next steps without leaking data solely from an unauthorized code.

### 11.4. Bounces and provider errors are operational data

Do not return raw delivery errors to unverified callers, as errors can disclose address existence or status. Provider callbacks must be authenticated via the integration mechanism before updating internal state.

A delivery failure does not authorize changing the destination address, switching to an unpermitted channel, or asserting the account does not exist. Separate delivery errors from identity decisions and recovery authorization.

## 12. Message orchestration pseudocode

The example below chooses a policy that cancels the job if identity or channel versions changed. This is an illustrative choice, not mandatory for every system.

```text
acceptUsernameRecoveryRequest(request):
    enforcePublicRequestLimits(request)
    normalizedIdentifier = normalizeUsingRegisteredIdentifierRules(request)

    # Lookup results and decisions must not enter the public response.
    decision = evaluateUsernameDisclosureRoute(normalizedIdentifier)
    if decision permits delivery:
        transaction:
            insertDeliveryOutboxIfAllowed(
                accountId = decision.accountId,
                tenantId = decision.tenantId,
                channelId = decision.channelId,
                expectedChannelVersion = decision.channelVersion,
                expectedIdentityVersion = decision.identityVersion,
                templateVersion = configuredTemplateVersion,
                deliveryMode = decision.deliveryMode,
                operationId = newOperationId()
            )

    return genericAcknowledgement()
```

Reads and writes when scheduling the job must ensure constraints are checked under the system's consistency model. The worker still re-evaluates before delivery:

```text
deliverUsernameRecoveryMessage(job):
    claimJobWithBoundedRetryPolicy(job)
    state = loadAuthoritativeAccountIdentityAndChannel(job)

    if not stillEligibleForUsernameDisclosure(state, job):
        cancelWithoutRevealingDetails(job)
        return

    if state.channelVersion != job.expectedChannelVersion:
        cancelAsStale(job)
        return

    if state.identityVersion != job.expectedIdentityVersion:
        cancelAsStale(job)
        return

    recipient = resolveApprovedDestination(state.channel)
    model = buildMinimalTrustedTemplateModel(state, job)

    if job.deliveryMode == CONTROLLED_VIEW_LINK:
        model.recoveryUrl = obtainScopedDisclosureLinkUsingDefinedLifecycle(job)

    message = renderEscapedTemplate(model, job.templateVersion)
    result = deliverViaApprovedProvider(recipient, message, job.operationId)
    recordDeliveryOutcomeWithoutMessageBody(job, result)
```

Functions in the example represent responsibilities, not a complete library. Token issuance, verifier storage, and holding delivery payloads if needed must have clear boundaries. Do not log message bodies or secret links to support retries.

Locking a database row does not make a mail provider transaction atomic with the database. Acknowledge the duplicate-delivery window and state-change window, choose an appropriate policy, and re-verify upon disclosure via a controlled page.

## 13. End-to-end scenario: changing email while message is queued

Vy requests username recovery when her account has email channel version 7 and identity version 12. A delivery job is created with those versions, not yet dispatched.

1. Before the worker runs, Vy completes a valid flow to change her email. The old channel is revoked and current state advances to a new version.
2. The worker re-reads data, sees the channel version mismatch, and cancels the stale job per the example's policy.
3. The worker neither sends to the old email nor silently redirects the job to the new email. A new request can be initiated under current conditions.
4. If a viewing link had already been sent before revocation, the disclosure step must check the channel version; that link does not keep granting views merely because its time window has not expired.
5. If an email containing the username directly was already sent and received, the system cannot guarantee recalling copies. This limitation must be weighed when choosing the initial disclosure format.

In another variant, Vy's old username changed and was assigned to someone else. Because the job binds to the stable account along with the identity version, it does not look up the old username in reverse and send the new owner's details.

No step in this scenario automatically changes passwords, disables MFA, registers passkeys, or creates sign-in sessions. The user recovers the username and proceeds to authenticate or recover any missing factors through the respective flows.

## 14. Verification scenarios and operational traces

### 14.1. Behavioral criteria

| Scenario | Expected outcome |
|---|---|
| Identifier does not exist or no eligible route | Public response does not confirm lookup results |
| Account has a username, caller lacks browser proof | Username is not displayed in the public response |
| Caller specifies a new destination address | Account details are not sent without the corresponding verification flow |
| Subject or preview appears on lock screen | No username or token in disallowed locations |
| Username has special characters | Displayed accurately, does not become HTML or mail structure |
| Target URL comes from untrusted parameter | Not used to construct recovery links |
| One email links to multiple tenants | Associations outside permitted scope are not listed |
| Receiving channel changes after job creation | Job is canceled or re-evaluated per explicit policy, never silently redirected |
| Username changes or is reassigned | Reference stays bound to stable account; new owner's data is not leaked |
| Mail scanner opens link | Does not grant sessions, alter credentials, or consume final disclosure under intermediate design |
| Token used on password reset or sign-in endpoint | Rejected for wrong purpose |
| Channel revoked before user views | View permission is re-checked, not just expiration |
| Resending when only token verifier is stored | Does not assume plaintext token can be reconstructed from verifier |
| Provider accepts mail but response is lost | Retry mechanism does not expand permissions; content and state tolerate duplicates |
| Bounce or internal failure | Raw details are not exposed publicly to unverified callers |
| Username recovery requests sent repeatedly | Throttled without altering passwords or permanently locking out owner |
| User knows username but lost MFA or passkey | Transitions to appropriate factor recovery flow, without treating message as sufficient proof |

These are criteria for implementers to verify designs, not test results of a specific system.

### 14.2. Recording events instead of copying full messages

Audits can retain operation IDs, internal account and channel references, message types, template versions, identity versions, send/cancel decisions, delivery outcomes, and timestamps. Read access and retention periods need appropriate controls because these references can still indicate account activity.

Do not log usernames unless required for operational goals, full recipient addresses in metric labels, entire bodies, URLs containing tokens, or recovery proofs. Test messages should use synthetic data; do not copy real emails into issue trackers just to inspect UI rendering.

A username delivery message fulfills its purpose only when the right information travels through the right channel, within permitted scope, and with accurate guidance for the next action. Being able to read a username helps users resume access; it does not by itself prove authority to change passwords, MFA, passkeys, or account sessions.
