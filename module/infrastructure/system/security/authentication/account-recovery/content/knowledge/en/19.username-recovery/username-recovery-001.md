# Username recovery request — Intake of username recovery requests

## 1. Objectives and scope

In the **Username Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson explains how to accept username recovery requests while still protecting account information and limiting abuse.

Users may remember their contact email or phone number but forget the username they used to sign in. The system needs to help the right person recover appropriate information without becoming a tool to check whether an individual has an account, belongs to which organization, or holds which role.

After this lesson, learners can:

- Distinguish a username recovery request from sign-in and credential recovery.
- Design forms, APIs, and responses that prevent account enumeration.
- Verify control of a contact channel before providing information.
- Handle a contact linked to multiple accounts or multiple tenants.
- Organize queues, tokens, delivery limits, and request data securely.

The APIs, schemas, expiration periods, and Java code below are a **reference design for this lesson**. They are not mandatory configurations for every application.

The key point to maintain throughout: **accepting a request does not mean an account was found; finding an account does not mean disclosing the username; knowing the username does not mean signing in.**

## 2. What does username recovery actually recover?

### 2.1. Username, display name, and internal identifier

| Component | Purpose | Relationship to recovery |
| --- | --- | --- |
| Username | Value the user enters when signing in | May be reminded or provided according to policy |
| Display name | Name shown in the interface | Not necessarily unique and does not by itself prove an account |
| Internal Account ID | Stable identifier for data relationships | Should not be used as public information in responses |
| Email or phone number | Contact channel, sometimes also the username | Used for recovery only according to its established state |
| Tenant or realm | Account space or authentication authority | Must be clearly identified and bounded |

An application may allow sign-in with an email and have no separate username. In that case, the product should explain the appropriate way to sign in rather than creating an unnecessary account lookup mechanism.

If the username is a public email, the relationship "this email has an account in this service" can still be sensitive information. A string not being secret does not mean every association with that string is allowed to be disclosed.

### 2.2. Operations outside the scope of username recovery

A username recovery request must not automatically:

- Change the password or send a password reset token along with it.
- Remove MFA, passkeys, or trusted devices.
- Change the recovery email.
- Re-enable a disabled account.
- Create a sign-in session or API token.
- Merge accounts that share the same email into a single account.

After finding the username, the user returns to the normal sign-in flow. If they forgot their password or lost MFA, they use the corresponding flow and satisfy its separate requirements.

### 2.3. Examples of real-world implementations

Microsoft describes a flow using security contact information, verifying a code, and then showing a username hint. Google describes a flow to find a username using recovery information along with an account confirmation step before presenting the result. These are product examples, not a universal standard for how much data is disclosed. [Microsoft Support, Forgotten your Microsoft account username](https://support.microsoft.com/en-us/accounts-billing/manage/forgotten-your-microsoft-account-username), [Google Account Help, Recover your Google Account or Gmail](https://support.google.com/accounts/answer/7682439?hl=en)

This lesson's reference design chooses to send neutral instructions over an established channel, then grant limited permission to view the result. Do not include the username in the public form response.

## 3. Threat model of the request submission step

| Threat | Example | Boundary to protect |
| --- | --- | --- |
| Account enumeration | Submitting many emails to find who uses the service | Do not leak results via body, status code, or noticeable timing |
| Membership exposure | Determining whether someone belongs to a sensitive tenant or organization | Do not look up and return data outside the allowed realm |
| Email or SMS spam | Repeatedly sending requests targeting a victim | Delivery budgets per contact and per request source |
| Channel takeover or reassignment | A phone number is reassigned; a mailbox is compromised | Do not treat receiving a code as authorization for all data of all accounts |
| Address normalization mismatch | Automatically stripping `+tag` or merging non-equivalent addresses | Use the same comparison contract as registered data |
| Token leakage | Tokens appearing in logs, trackers, or referrers | Tokens and view permissions must be protected as secrets |
| Token purpose confusion | Using a username recovery token to reset a password | Enforce server-side scope checks |
| Support abuse | Staff disclosing a username based on date of birth or full name | Clear procedures and profile read permissions |
| Concurrency and stale data | Contact channel changes after the request is created | Re-verify the binding and version before disclosure |

Full name or employee ID can help filter data under policy, but potentially public information is not by itself proof of ownership.

The username recovery request endpoint is a public surface that can be automated. Therefore, resource limits must be designed starting at intake, not only at the verification code entry step.

## 4. Forms and input data

### 4.1. Minimal collection

A simple form might include:

- Contact channel type: email or phone number if supported by the product.
- Contact value.
- Public realm or tenant path, when required by the product.
- Interface locale.
- Anti-automation signals according to policy.

Do not ask for passwords, recovery codes, identity documents, or a username the user is trying to remember just to submit the initial request.

A product may need additional information to reduce account ambiguity. Explain its purpose and do not turn that data into a security question used to bypass verification.

### 4.2. Syntax validation is not proof of channel control

Email validation helps catch data incompatible with the system, bound input size, and prevent misinterpretation. It does not prove the submitter receives mail there.

OWASP distinguishes email format checking from verifying mailbox reachability and recommends using a library compatible with the mail-sending system. [OWASP Input Validation Cheat Sheet, Email Address Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html#email-address-validation)

Do not perform a synchronous DNS or SMTP probe and then return a message saying "this mailbox has an account." Mail deliverability, mailbox existence, and account association are separate concerns.

### 4.3. Normalize consistently with registration

Use the same contact comparison policy applied across the account system:

- Do not automatically merge all emails by removing dots or `+tag` parts.
- Do not strip diacritics or normalize a username as if it were an email address.
- If supporting internationalized domain names or internationalized email, use the rules and library chosen system-wide.
- Phone numbers require a defined country context and canonical representation; do not guess from IP geolocation.
- Oversized inputs must be rejected, not truncated to continue lookup.

RFC 5321 distinguishes case-insensitive domains from the local-part, which must be preserved according to the receiving system's semantics. Therefore, lowercasing the entire address is not a universally safe transformation across all providers. Applications must maintain a consistent comparison contract and store the verified delivery target. [RFC 5321, Section 2.4](https://www.rfc-editor.org/rfc/rfc5321.html#section-2.4)

Changing a normalization policy is a data change that can cause duplicate or misattributed contacts. Do not modify only the recovery endpoint while leaving registration and sign-in on different rules.

### 4.4. Determine the realm server-side

The realm is a lookup scope, not proof that the requester belongs to that tenant. The server can derive the realm from a path or trusted domain configuration, then verify whether it is open for the public flow.

If the client sends a public tenant code, still validate the value and constrain the query. Do not accept an arbitrary internal tenant ID to scan data across organizations.

For a system-wide account discovery model, a dedicated policy is needed for disclosing multi-tenant associations. Do not assume that verifying one email authorizes listing all memberships.

## 5. Intake API contract

### 5.1. An illustrative request

~~~http
POST /public/realms/learning/username-recovery/requests
Content-Type: application/json
Idempotency-Key: 8f2c2e40-1e48-45a9-9508-6fe8f2874b02

{
  "contact": {
    "type": "EMAIL",
    "value": "minh@example.test"
  },
  "locale": "vi-VN"
}
~~~

The `USERNAME_RECOVERY` purpose is enforced by the server endpoint, not taken as an arbitrary scope from the client. Limit body size and accepted fields to prevent mass assignment.

Response for a structurally valid request:

~~~http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{
  "requestId": "urq_7mK4nR2pT9wX6aV8",
  "message": "If the information matches, instructions to find your username will be sent via the registered channel."
}
~~~

Under RFC 9110, 202 indicates the request has been accepted for processing but is not yet complete; the status itself does not commit that the final action will occur. In this reference design, it does not confirm that an account was found or that a message was sent. [RFC 9110, Section 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3)

The Request ID is generated independently of any account ID, and does not encode the email or result count. It serves support correlation; it is not a credential to view the username or verify the channel.

### 5.2. What not to return before verification

Do not return fields such as:

~~~json
{
  "accountExists": true,
  "matchedCount": 2,
  "maskedUsername": "m***.nguyen",
  "deliveryTarget": "m***@company.test",
  "isAdministrator": false,
  "tenantNames": ["..."],
  "ssoProvider": "..."
}
~~~

The snippet above is an **example response to avoid**. Masking can still disclose an association that the caller is not yet authorized to know.

OWASP recommends generic responses when an account does not exist, credentials are wrong, or an account is locked; processing time differences can also become an enumeration signal. This lesson applies that principle to the username recovery request step. [OWASP Authentication Cheat Sheet, Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

Do not add a public status endpoint returning `SENT`, `NO_MATCH`, `ACCOUNT_DISABLED`, or account counts. If pre-verification progress tracking exists, provide only a generic intake status without branching on internal lookup outcomes.

### 5.3. Error handling must still remain consistent

| Case | Reference response behavior |
| --- | --- |
| Malformed JSON or contact exceeds syntax limits | 400 with a generic format error, without looking up accounts |
| Valid request; with or without matches | 202 with the same structure and message |
| Public source rate limit exceeded | May return 429, provided the rule does not depend on account existence |
| Contact delivery budget exceeded | Coalesce or throttle internally; keep the generic intake response |
| System cannot durably accept work | Generic 503, independent of lookup results |
| Mail delivery failure after intake | Handle internally; do not expose it as a signal that an account exists |

Do not vary `Retry-After` depending on whether an email has an account. In particular, per-contact limits must be tracked for inputs that match no account as well; if counters are only created when an account is found, the counter itself can cause a leak.

A format error independent of account data can be clearly explained so the user can fix it. Preventing enumeration does not mean accepting arbitrary nonsense strings and silently failing.

## 6. Asynchronous processing pipeline

### 6.1. Separating the intake path from the lookup path

~~~mermaid
sequenceDiagram
    actor U as Submitter
    participant API as Public API
    participant DB as Request and outbox store
    participant W as Internal Worker
    participant A as Account contact store
    participant M as Delivery channel

    U->>API: Submit contact and realm
    API->>API: Validate input, rate limits, idempotency
    API->>DB: Persist intake record and pending work
    DB-->>API: Commit
    API-->>U: 202 with generic message
    W->>DB: Claim job
    W->>A: Look up established contacts in the right realm
    W->>W: Check policy and delivery budget
    alt Eligible destination exists
        W->>DB: Persist challenge and protected delivery intent
        W->>M: Deliver verification instructions
    else Ineligible or no match
        W->>DB: Close internally, without exposing outcome
    end
~~~

The API does not wait for the SMTP or SMS provider to respond. The intake path still needs protection against heavy load; asynchronicity does not by itself solve DoS.

The queue is not a place for arbitrary plaintext. You can put only the request ID in the job, while keeping required contact data encrypted, access-controlled, and retention-bounded in the request store.

If using a transactional outbox, writing the request and processing intent happens in the same transaction. Consumers receiving duplicates must have deduplication or conditional state updates.

### 6.2. Looking up via established bindings

The worker considers only verified contacts permitted for username recovery. Do not treat a shipping email, billing email, or staff note field as a recovery channel merely because the string matches.

The final delivery destination comes from the established contact record. The submitter-provided contact is used only for lookup under the comparison contract; do not allow redirecting delivery via an auxiliary field.

Do not send instructions to a new address added in a support ticket as a substitute for a lost channel. Lost-channel cases require a separate verification branch with its own policy.

A request matching no account can terminate without sending an email. The public response does not reveal that outcome. There is no need to send a "no account found" email to every entered address, as doing so can increase spam.

### 6.3. Internal states

A reference state set:

~~~text
RECEIVED
PROCESSING
SUPPRESSED
NO_ELIGIBLE_MATCH
PROOF_PENDING
CONTACT_PROVED
RESULT_AUTHORIZED
COMPLETED
EXPIRED
STALE
DELIVERY_FAILED
~~~

These states are internal data. Do not expose them verbatim to the browser that submitted the request simply because the browser holds the request ID.

`CONTACT_PROVED` only means channel proof was completed for the right purpose and scope. `RESULT_AUTHORIZED` still requires checking disclosure policy, the current contact binding, and account restrictions.

Do not mark `COMPLETED` merely when the provider accepts the message for sending. In this model, completion means the authorized person has received or viewed the result through the permitted flow.

## 7. Delivering channel-control proof

### 7.1. Designing a low-disclosure notification

The initial notification should state that a username recovery request occurred and how to continue if the recipient requested it. It does not need to contain the full username, sensitive tenant names, roles, account counts, or device details.

Example content:

> A request was made to find sign-in information associated with this contact channel. If you want to continue, follow the instructions in this message. Otherwise, you can ignore it; this request does not change your password or authentication methods.

That illustrates the reference design. The system still needs to evaluate whether the service name or sender name itself could disclose a sensitive association via email, SMS, and lock screens.

Do not let the submitter fill in the subject, body, URL, or reply-to address, turning the feature into a phishing delivery tool.

### 7.2. Challenge and permission to view the result

One reference option is a link containing an opaque token generated from 32 cryptographically random bytes, valid for 15 minutes. The DB stores a digest; the raw token exists only during protected delivery.

The challenge is bound to:

- Request ID and purpose `USERNAME_RECOVERY`.
- Realm or permitted scope set.
- Contact used, recovery binding version, and policy version.
- Issuance time, expiration time, and usage state.
- Candidate set reference or a constrained way to recompute the candidate set.

Secure randomness, single-use semantics, and expiration are cited by OWASP for reset tokens. This design adapts those properties to username recovery tokens, with a narrower scope and no credential-change capability. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Do not use the same token or the same endpoint for both username recovery and password reset. If short codes are supported, apply attempt limits, verifier storage, and lifetimes suited to low entropy; do not generalize the digest mechanism of long random tokens to every OTP.

### 7.3. Verification must not unlock access for an anonymous initiator

A serious bug is:

1. An attacker submits a request using the victim's email.
2. The victim opens the email and confirms.
3. The attacker's browser automatically receives the username because the system marks the request as verified.

The result must be bound to the context presenting the proof and authorized to view it, not pushed back to any client holding the request ID. If cross-device verification is desired, there must be an explicit binding and approval protocol.

A `GET` from email only opens an explanatory page. An active `POST` step can exchange the token for a session scoped solely to `USERNAME_RECOVERY_VIEW`. Token exchange and session creation must be atomic.

The scoped session can allow re-reading the same result for a short period, such as 5 minutes and not exceeding the challenge's absolute limit. Single-use applies to token exchange, not forcing the user to load the page strictly once.

For an SMS code entered on another device, the recipient needs to understand what the code is for and not read it out to callers. Technical bindings do not completely eliminate real-time code-relay attacks.

## 8. Disclosure decisions when a contact is linked to multiple accounts

### 8.1. Channel control is not authorization for every account

A shared family email, department mailbox, or reassigned phone number can be associated with multiple people. Receiving a code is not enough to automatically list every account ever linked.

The product needs to define:

- Which account types allow discovery via that contact.
- Tenant scope and what types of data are displayed.
- When additional proof is required.
- Whether full usernames are displayed or only hints.
- How deleted, disabled, privileged, or disputed accounts are handled.
- Result count limits and safe escalation paths to support when exceeded.

An illustrative profile for a typical application might show usernames of active accounts where the contact is confirmed as a personal channel permitted for username recovery within the right realm. This profile does not automatically apply to shared mailboxes or privileged accounts.

### 8.2. Masking must be useful and deliberate

If only the first character and asterisks are shown, the user might still not remember the username. If too much is shown, masking provides little protection. Choose the visibility level based on data and risk.

Accounts with similar names should be distinguished using permitted information, not administrative roles, sign-in history, or sensitive data as convenience labels.

Do not send a full list of usernames or account IDs to the client and mask them only in the UI. Data is already disclosed as soon as it arrives in the response.

### 8.3. Re-check before viewing

While the request is pending, the recovery email might be changed, the binding revoked, or the username updated. Before providing the result, the server re-checks:

1. The challenge or scoped session is still valid.
2. The contact is still permitted for this purpose.
3. Account versions and states have not changed in ways requiring re-evaluation.
4. The result set remains within the authorized scope.
5. The current disclosure level conforms to policy.

If the old snapshot no longer applies, transition to `STALE` or require re-verification. Do not return a historical username simply because it was captured at request creation time.

For SSO, appropriate information might be guidance to sign in via the configured IdP, disclosing organizational affiliation only when permitted. Do not create a local password or link new accounts in this flow.

## 9. Abuse prevention without locking out legitimate users

### 9.1. Separate budgets

At least the following budget types should be separated:

| Budget | Purpose |
| --- | --- |
| Intake per source | Limit API resources before storage and lookup |
| Intake per realm | Protect a tenant from concentrated attacks |
| Delivery per contact | Mitigate email bombing or SMS bombing |
| Delivery per provider | Control cost and handle overload |
| Challenge attempts | Prevent guessing codes or tokens on the verification endpoint |
| Result views | Limit queries within the scoped recovery session |

Counters are shared across instances and updated atomically. Do not allow creating a new request, changing cookies, or switching channels to erase all related attempt history.

For example, a product may choose a maximum of three deliveries to a contact within one hour and no more than two active challenges in a realm. These are illustrative numbers that must be tuned to risk and usability.

If the delivery budget is exhausted, keep the generic response and coalesce or defer the work. Do not lock the account, break sign-in ability, or revoke valid challenges solely due to additional unverified requests.

### 9.2. Counter keys should not contain readable PII

A reference key for per-contact rate limiting:

~~~text
contact_rate_key = HMAC(
    K_rate,
    encodeLengthPrefixed(
        "username-recovery-rate/v1",
        realm_id,
        contact_type,
        normalized_contact
    )
)
~~~

HMAC avoids storing readable emails in Redis key names or operational metrics. It does not make the data completely anonymous: someone holding the key and a candidate set can still correlate values.

`K_rate` must be governed by purpose and version. Do not share session signing keys or keys for unrelated purposes. Key rotation should avoid inadvertently wiping active attempt budgets.

Do not use emails as metric labels or embed them in tracking URLs. Monitoring systems often have broader readership than the account store.

### 9.3. CAPTCHA and device signals

CAPTCHA can partially curb automation, but it does not prove the submitter is the account owner. Provide accessible alternatives and do not vary display conditions based on whether a contact has an account.

Familiar IPs or devices can assist risk assessment. They are not sufficient to bypass channel proof or disclosure policy.

An email-flooding incident should be mitigated with appropriate budgets and sending controls. Do not treat a user not opening emails as proof that they are attacking.

## 10. Data model and illustrative Java code

### 10.1. Intake record

A record can contain:

~~~text
request_id
realm_id
purpose = USERNAME_RECOVERY
contact_type
encrypted_contact_reference
contact_key_version
contact_lookup_or_rate_key
normalization_policy_version
locale
policy_version
idempotency_fingerprint
internal_status
created_at
expires_at
~~~

There is no need to bind an account ID at intake, because a contact may match zero or multiple accounts. If storing a candidate set later, place it in an access-controlled internal data area with versioning and retention limits.

Lookup keys and rate keys may serve different purposes. If the design uses a keyed index to find contacts, use separate keys and query contracts; do not assume the anti-spam key is also the global identity index.

The encrypted contact reference points to encrypted data for worker use, not a public URL containing the email. Encryption requires integrity protection appropriate to the storage mechanism.

Retention periods for requests, contact data, challenges, and audits may differ. Do not retain every payload indefinitely merely for investigation convenience.

### 10.2. Intake API without synchronous account lookup

The following is Java pseudocode. The repositories, policies, and cryptographic classes express the contract to implement; this is not runnable code.

~~~java
AcceptedReceipt createUsernameRecovery(
        String publicRealm,
        RecoveryRequestInput input,
        RequestMetadata metadata,
        String idempotencyKey) {

    Realm realm = realms.requirePublicRecoveryRealm(publicRealm);
    sourceLimits.requireCapacity(realm.id(), metadata.sourceSignals());

    inputRules.requireBoundedSupportedInput(input);
    NormalizedContact contact = contacts.normalizeForLookup(
        input.contact(), realm.contactPolicyVersion());

    String locale = locales.requireSupportedOrDefault(input.locale());
    byte[] contactRateKey = rateKeys.forContact(realm.id(), contact);

    RequestFingerprint fingerprint = fingerprints.forRequest(
        realm.id(), USERNAME_RECOVERY, contact, locale);

    // Persists request and outbox in the same transaction.
    // Does not check accountExists and does not call the delivery provider.
    IntakeRecord record = intake.acceptOrReplayAtomically(
        realm.id(),
        idempotencyKey,
        fingerprint,
        protectedContactStore.seal(contact),
        contactRateKey,
        locale,
        clock.instant()
    );

    return AcceptedReceipt.generic(record.publicRequestId());
}
~~~

Key contracts of the example:

- The public realm is an already-discoverable resource; if organizational membership must be hidden, use a more suitable routing interface.
- The idempotency key is bounded in size, lifetime, and scope; reusing the same key with a different payload is rejected without depending on account data.
- Replays return only the generic receipt, never the contact, challenge, or lookup results.
- Data used for the fingerprint is encrypted or keyed-hashed by purpose; do not store a guessable email hash as the sole protection.
- The protected contact store must not leave a raw copy in jobs, logs, or exceptions.

If `seal` creates an external resource outside the DB, handle uncommitted resources or use an envelope design that can be stored atomically within the record. The word "atomically" does not by itself turn distinct systems into a single transaction.

### 10.3. Worker creating the delivery plan

~~~java
void processRecoveryRequest(UUID requestId) {
    RecoveryRequest request = requests.claimForProcessing(requestId);
    if (request == null) {
        return;
    }

    if (!clock.instant().isBefore(request.expiresAt())) {
        requests.markExpired(request.id());
        return;
    }

    NormalizedContact contact = protectedContactStore.open(request);
    DeliveryPermit permit = deliveryLimits.reserveForContactAndRealm(
        request.realmId(), request.contactRateKey());

    if (!permit.allowed()) {
        requests.markSuppressed(request.id());
        return;
    }

    CandidateSet candidates = directory.findByEligibleRecoveryContact(
        request.realmId(), contact, request.normalizationPolicyVersion());

    DisclosurePlan plan = disclosurePolicy.planBeforeProof(
        request, candidates, clock.instant());

    if (!plan.maySendProof()) {
        requests.finishWithoutPublicResult(request.id(), plan.reason());
        return;
    }

    // Inside transaction: re-check claim/version, create challenge,
    // store protected delivery payload, and write outbox.
    proofDelivery.prepareAtomically(request, plan, permit);
}
~~~

Claims need leases and retry mechanisms after worker crashes. `prepareAtomically` must verify that the request is still validly owned, unprocessed, and unexpired. A stale worker returning after losing its lease must not create extra challenges beyond the limit.

A delivery permit needs a defined lifecycle: reserved, confirmed used, or terminated per policy. Do not refund budgets indefinitely for non-matching guesses, because an attacker can still consume lookup resources.

The snippet stops at delivery preparation. A separate delivery worker handles retries and checks challenge expiration. Do not call the provider inside a long transaction assuming a rollback can recall an already-sent email.

## 11. Queue reliability and error handling

| Failure | Safe behavior in the reference model |
| --- | --- |
| Unable to durably persist intake | Return generic service error; do not falsely report accepted |
| Client retries after lost response | Idempotency returns generic receipt of the same operation |
| Job delivered twice | Claim, unique constraint, or conditional state prevents duplicate challenge creation |
| Worker dies mid-processing | Lease expiration allows continuation using stored request |
| Email provider timeout | Retry by operation ID and budget; accept bounded duplicate delivery risk |
| Provider sends callback | Authenticate callback; do not expose delivery status via public API |
| Challenge expires before sending | Do not send an expired authorization and do not auto-extend it |
| Recovery channel changes before send or view | Check version; re-evaluate or mark `STALE` |
| Unable to decrypt contact | Do not send to another address or bypass verification |
| Policy system unavailable | Do not disclose results yet; instruct appropriate retry |

Exactly-once email delivery cannot be guaranteed if the provider accepted the message but the response was lost, unless a supporting protocol exists. Use provider idempotency, bounded retries, and have duplicate emails reference the same still-valid challenge.

Delivery budgets must be accounted for at the point where delivery actually occurs. Retries must be capped so a provider outage does not turn into excessive messages and unintended costs.

If a request has multiple candidates, a successful delivery callback does not authorize disclosing all of them. View permissions are still checked at verification and result retrieval.

A username recovery failure should not trigger a password reset or session revocation. This is an identifier assistance flow; its impact must stay within that scope.

## 12. User interface and support

### 12.1. Helpful guidance without data disclosure

After the generic response, the UI can guide the user to:

- Check their inbox, spam folder, or the channel they selected.
- Double-check for typos and verify they are on the right sign-in portal.
- Try other contact details the user themselves registered.
- For organizational accounts, use the published administrator channel.
- If the recovery channel itself is lost, transition to an approved recovery procedure.

Do not display "this email has no account, use the phone number ending in 1234." That hint both confirms an account relationship and discloses another channel.

Resend countdowns should be driven by UI policy and must not reflect whether an account exists. Switching tabs or reloading must not reset server-side limits.

### 12.2. When a user reports a lost channel or missing email

Support staff need clear scripts, least-privilege read access, and access logs. Do not look up and read out a username merely because a caller knows a name, old email, or date of birth.

If an additional verification process exists, it must rely on evidence and scope approved by the organization. Do not ask users to send passwords, OTPs, or reset tokens over support chat.

An account without an eligible channel might not be able to obtain a username via self-service. This does not prove the account does not exist and does not justify lowering controls.

## 13. Audit, privacy, and monitoring

Internal events should include request ID, realm, policy version, channel type, processing stage, reason code, service actor, and required timestamps.

Do not put tokens, URLs containing tokens, full emails, or username lists in standard logs. Use internal references and restrict raw data access strictly to authorized personnel with a need to know.

Useful metrics include:

- Intake traffic, throttling rates, and queue depth.
- Delivery attempts, retries, and failed callbacks.
- Rate of challenges completed before expiration.
- Rate of stale requests caused by contact changes.
- Unusual spikes in requests by source, realm, or contact.
- Spam complaints and rates of users still unable to find how to sign in.

Do not expose these metrics per individual address. High-cardinality metrics keyed by email both increase cost and spread PII.

When retention expires, delete or minimize request data according to policy. Backups and restores must be considered so they do not resurrect revoked challenges or contacts no longer permitted for use.

## 14. End-to-end example

Minh remembers his recovery email but forgot his username for the learning application.

1. Minh goes to the right public realm, enters his email, and submits the request.
2. The API validates structure, persists a generic receipt, and returns 202. The browser receives no username, account count, or masked address.
3. The worker searches eligible contacts in the realm; if none exist, it closes internally under the same public contract.
4. If permitted, the system sends neutral instructions to the established destination.
5. Minh opens the link, actively continues, and receives a view-only session for the result.
6. The server re-checks the contact status and disclosure policy, then displays the permitted information.
7. Minh uses that information on the sign-in page; password and MFA are still required as before.

Variations to understand:

- If someone else creates a request with Minh's email, Minh's confirmation does not automatically send the result to that person's browser.
- If the email is linked to multiple accounts, the system applies the profile per candidate, without returning all data across tenants.
- If the recovery email changes while pending, the old challenge does not automatically retain view permission.
- If the submitter repeats requests many times, the system throttles deliveries without locking the account or invalidating valid challenges.
- If Minh has also lost access to the email, the flow transitions to support or another recovery path; do not change the destination based solely on claims.

## 15. Invariants of a safe request

A concrete design must ensure:

1. Unverified callers cannot distinguish lookup outcomes from the public contract.
2. Request ID, receipt, and idempotency key do not grant permission to view usernames.
3. Only established and permitted channels are used for delivery.
4. Channel proof grants are bound to the presenter of the proof and the appropriate scope.
5. Results are filtered server-side by realm, account, policy, and current state.
6. Delivery and attempt limits remain enforced across request changes or instances.
7. Credentials, application sessions, or access privileges are not altered merely by a username recovery request.
8. Sensitive data is not copied into logs, queues, or unprivileged helper APIs.

Handling username recovery requests means designing a scoped assistance privilege. The flow's value lies in helping the right person recover their sign-in information while keeping all remaining authentication boundaries intact.
