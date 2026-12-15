# Contact response integrity

## 1. What does a contact's response prove?

In an account recovery flow, a service may collect responses from a pre-established trusted contact. For example, that person confirms having spoken with the account owner about losing an authentication device, or reports that the request shows signs of impersonation.

This response is only useful when the service knows **who responded, which request they responded to, whether the content was altered, and whether the response is still permitted to be used**. A chat screenshot, an email sender name, or a clicked agree button does not by itself sufficiently answer those questions.

Contact response integrity is the protection of the origin, content, context, and lifecycle of a response. In system design, integrity must accompany response source authentication, freshness, replay protection, and verification of the contact's eligibility to participate.

Even when all technical properties are met, a contact can still be deceived, have their account compromised, or collude with the requester. **An intact response is not synonymous with a truthful confirmation; nor does a truthful confirmation by itself prove sufficient authority to recover an account.**

### Scope of this lesson

NIST SP 800-63B-4 describes recovery contacts as the addresses of trusted acquaintances designated to receive issued recovery codes. That mechanism has its own rules regarding codes and usage. This lesson analyzes an application model that collects input directly from contacts; it does not treat an approval vote as automatically equivalent to NIST's recovery contact mechanism or as meeting a specific AAL level. [NIST SP 800-63B-4 — Recovery Contacts](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-contacts)

The content focuses on protecting responses when a user loses a password, MFA, passkey, or device. Do not use friend counts, interaction counts, or social media accounts with similar names as substitute evidence.

## 2. Trust layers to distinguish

| Layer to determine | System's question | What cannot yet be inferred |
| --- | --- | --- |
| Delivery | Was the notification sent to the intended address? | The contact read it or agreed |
| Channel control | Can someone use the registered link or channel? | Certainty that it is the original acquaintance |
| Responder authentication | Is the session or authentication evidence bound to the right contact? | That the contact was not deceived or their account not compromised |
| Context integrity | Is the response bound to the right account, request, and action? | That the recovery request has met all conditions |
| Usage eligibility | Is the contact still eligible, the response unexpired, and not superseded? | That the response can be used for any subsequent changes |
| Evidentiary value | What does that input mean under recovery policy? | That the requester is allowed to skip other evidence |

A signed callback from an email provider may prove the provider emitted a "message delivered" event. It does not turn that event into deliberate confirmation by the contact. Similarly, a valid token proves possession of the token within the scope the system designed, without automatically proving the social relationship of the person holding the token.

## 3. Threats that corrupt or distort responses

| Threat | Example | What needs protection |
| --- | --- | --- |
| Source spoofing | Requester sends an email with a close friend's display name | Source authentication using an appropriate protocol |
| Content tampering | Changing `UNKNOWN` to `CONFIRM` when calling the API | Request authentication and decision content protection |
| Target swapping | Using a response for another account | Server-side account and tenant binding |
| Replay | Resubmitting a used response from an old case | Expiration, nonce, and usage state |
| Duplicate counting | Resending callbacks or changing email aliases to inflate confirmations | Stable contact identifier and unique constraints |
| Action substitution | UI says confirm acquaintance, but server uses it to remove MFA | Confirmed content must match usage scope |
| Automatic link access | Mail scanner opens the agree URL | Separate viewing a page from recording a decision |
| Mid-case contact swap | Changing address to attacker's address after opening the case | Enrollment versioning and revocation checks |
| Coercive pressure | Sending many invitations so the contact clicks just to be done | Send rate limits, clear info, and decline option |

No single `trusted=true` field resolves all threats. Enrollment history, current operation, and case state must all be checked.

## 4. Establishing sufficiently trustworthy response sources

### 4.1. Contacts must be linked in advance

The contact list must be established through an authenticated process with appropriate change management. Once a recovery request begins, the requester must not arbitrarily add a new address and then use that very address to confirm themselves.

The system should store an internal contact identifier, how it is linked to the account, the confirmed address, enrollment version, and current status. Whether a contact was recently added or had their address changed is risk-relevant information, not merely an address book update.

When opening a case, the server takes a snapshot of contacts permitted to participate and the applicable policy. The snapshot helps identify which configuration the response is based on, but does not mean ignoring subsequent safety changes. If a contact is revoked or identified as compromised, the system must re-evaluate related responses before granting access.

Changing an address, swapping contact identity, or changing request purpose requires rules to invalidate old invitations. Do not let a token sent to an old address automatically gain confirmation authority for a new enrollment.

### 4.2. Distinguish two collection approaches

**Contact with their own account:** the contact signs into the service using their own account. The server checks whether the authenticated principal matches the contact in the invitation. Depending on risk, the confirmation action may require appropriate re-authentication. The recovery requester's signed-in session must not be used in place of the contact's session.

**Contact with only an invitation destination address:** the service sends a link or code to a pre-confirmed address. Responses via this channel must be recorded at the right level: there is evidence of channel or token control per design, but certainty about the human may be lower than in the signed-in contact model. If a recovery path demands a stronger level, do not silently downgrade requirements to accept a bearer link.

In both approaches, do not trust `contactId`, email address, or sender name self-declared by the requester. The server determines the contact from the invitation and verified source evidence.

### 4.3. Communication channels do not replace confirmation protocols

A contact may need to communicate with the account owner via a previously established familiar channel to understand the situation. A new phone number placed inside the requester's message should not be treated as an already-trusted independent channel.

Private conversations can inform the contact's decision, but a forwarded chat snippet does not automatically constitute an authoritative service response. The contact's final decision must still be submitted through the confirmation flow controlled by the system.

## 5. Binding content to the exact context

A response must bind at minimum to server-managed values:

- Tenant and account being recovered.
- Recovery request along with the request's content version.
- Contact and the version of the contact's link to the account.
- Specific invitation or challenge, issuance time, and expiration.
- Response type and the purpose for which the response is used.
- Response source authentication mechanism along with revoked, consumed, or superseded status.

Clients may send identifiers for routing, but those identifiers must be verified against server-bound data. A URL having a valid `requestId` does not prove the visitor is authorized to respond to that request.

For example, a contact confirms "I spoke with this person about them losing their device". The system must not interpret that as "the contact authorizes changing the recovery email to address X". If the target or critical action changes, a new request version and re-confirmation are needed when required by policy; do not reuse old input for a new context.

The principle of clearly displaying critical data before confirmation aligns with OWASP's guidance on transaction authorization. When applied to this problem, what the contact sees must match the meaning the server will record, rather than using an ambiguous agree button. [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

### Information the contact should see

The confirmation page may present the service name, a masked account reference, a case code for cross-checking, the request type, and the consequences of the response. Display only enough information to recognize the situation, without providing the full personal profile or details of other contacts.

Suitable phrasing for a supportive-opinion model:

> You are responding to a recovery assistance request for the account ending in `…42`. Your input is used to evaluate this request; this action does not sign in on that person's behalf. If you do not have enough information, select "Unknown".

If there is requester-entered content, the interface must distinguish it from service-established information and display it safely. A self-declared message must not look like an official instruction from the security team.

## 6. Designing tokens and confirmation actions

### 6.1. Tokens must have narrow scope

Each invitation needs a separate challenge. If using random tokens, the token must be generated from a suitable random source, have sufficient entropy for the use case, and be stored in a verifiable form. Tokens must not be derived from email, send time, or predictable sequence numbers.

A contact's token is only for the specified response purpose. It is not a password reset token, an MFA bypass token, or permission to register a new passkey.

If using a signed or MAC-protected object, verify the algorithm, key, issuer, audience, purpose, and expiration per the chosen format. A signature protects content from modification within the signed scope. It does not automatically provide single-use, revocation, or confirmation that the token holder is the intended human.

To prevent replay of the same token, the system still needs state or an equivalent mechanism to know the token has been consumed. Having an expiration only bounds the replay window; it does not prevent replay within that window.

### 6.2. Do not consent merely by opening a link

Links in emails or messages can be opened unintentionally by security software, previewers, or users. Therefore, reading a page must not automatically record agreement, denial, or consume response authority.

An appropriate flow for a web page is:

1. Open the page solely to view information and instructions.
2. Establish source evidence or require the contact to authenticate via the chosen route.
3. Display the content to confirm and clear choices.
4. Submit the decision via an appropriately protected state-changing request.
5. The server re-checks constraints before recording the response.

With cookie-based sessions, appropriate CSRF protection is required, such as built-in framework mechanisms and server-side checks. Using `POST` alone is insufficient to prevent CSRF. OWASP recommends against using `GET` for state-changing operations. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

Pages containing sensitive data or response capabilities must avoid leaking tokens via logs, analytics tools, third-party resources, and referrer headers. Do not use arbitrary redirect URLs supplied by the requester as the post-confirmation destination.

### 6.3. Do not mix two types of codes

A recovery contact mechanism may intentionally ask the contact to pass a recovery code to the account owner following its own workflow. In the direct-response model of this lesson, the contact's confirmation token serves a different purpose and should not be forwarded to the requester for them to click on the contact's behalf.

Guidance documentation must state clearly which type may be passed, to whom, and under what conditions. Never ask contacts to give their passwords, sign-in codes, MFA codes, or private credentials to the requester or support staff.

## 7. Classifying responses and processing states

The entire outcome should not be represented by a single `approved` boolean variable. The system must distinguish the decision made by the contact from the technical status of collection.

| Value | Meaning in the illustrative model | Handling |
| --- | --- | --- |
| `CONFIRM` | Contact provides confirmation within the displayed scope | Can be included in evaluation if all usage conditions are met |
| `DENY` | Contact does not confirm or notices suspicious indicators | Retain the signal and evaluate per policy |
| `UNKNOWN` | Contact lacks sufficient information to conclude | Do not count as positive confirmation |
| `NO_RESPONSE` | No deliberate response recorded yet | Do not infer agreement or denial |
| `INVALID` | Unable to verify source, content, or constraints | Do not include in valid evidence set |
| `EXPIRED` / `REVOKED` | Response authority or usage conditions have expired/been revoked | Do not accept as a new response |

`NO_RESPONSE` and `INVALID` are processing states, not necessarily options the contact sees in the UI. The data model can separate them into distinct fields to avoid confusion.

Do not automatically convert timeouts, delivery errors, or provider failures into `CONFIRM`. A "notification read" event must also not be mapped to a positive choice.

A `DENY` response may cause the case to require further review, but should not automatically grant any contact the power to permanently lock someone else's account. Policy must consider compromised contacts, disputes, and denial-of-service behavior.

## 8. Atomic recording, duplicate-count prevention, and replay protection

### 8.1. Identify the responder, do not count messages

A contact may resend due to network drops, using multiple devices, or having multiple contact addresses. All remain one response source per registered identifier, not multiple independent people.

A uniqueness constraint is needed for the contact's contribution to the same request version. Keying by the provider's `eventId` only prevents duplicate event delivery; it does not prevent a contact from generating multiple distinct events to be counted multiple times.

When resending invitations, the service must determine whether the new invitation replaces the old one or shares the same response capability. Either way, a contact must not gain extra votes by receiving extra emails.

### 8.2. Verify and consume within the same atomic boundary

If two nodes both see an unused token and then both record responses, the system can double-count or accept two conflicting decisions. The operation must check current state, record the response, and consume the challenge atomically over shared state.

The following pseudocode describes the route where the contact has their own account; routes using only channel control require separate checks matched to their evidence level:

```text
recordContactResponse(contactSession, token, decision, idempotencyKey):
    require validContactAuthentication(contactSession)
    require validStateChangingRequestProtection()
    require decision in {CONFIRM, DENY, UNKNOWN}

    challengeRef = resolveServerChallengeFromToken(token)

    return transaction:
        lockRequestContactAndChallengeInStableOrder(challengeRef)

        require challengeRef.contactSubject == contactSession.subject
        require currentContactEnrollmentIsEligible()
        require enrollmentVersionMatchesChallenge()
        require requestVersionAndPurposeMatchChallenge()

        previous = findIdempotentResponse(idempotencyKey, challengeRef)
        if previous exists:
            require previous.matches(decision, challengeRef.context)
            return authorizedViewOf(previous)

        require requestIsOpen()
        require challengeIsUnusedNotExpiredAndNotRevoked()
        require noEffectiveResponseFromThisContactForThisRequestVersion()

        response = insertUniqueBoundResponse(decision, challengeRef)
        markChallengeConsumed()
        invalidateSiblingInvitationsForSameContactContribution()
        appendDecisionEvaluationEventToOutbox(response)

        return RESPONSE_RECORDED
```

`RESPONSE_RECORDED` means the input has been saved, not that the recovery request is approved. Subsequent evaluation events must be processed idempotently; using an outbox ties writing data to the work to be dispatched without assuming exactly-once network delivery.

A retry with the same content returns the old status per current access permissions. Same idempotency key with a changed decision must be rejected with a conflict. Do not allow editing a recorded response by resending the same token with a different value.

If a contact wants to change their mind, a separate authenticated, context-bound, policy-governed operation is needed. Preserve history, record a replacement, and recompute the decision; do not add both the old and new entries together. Once recovery has completed, a late change must enter an appropriate incident-handling process rather than pretending to undo all effects that already occurred.

### 8.3. Re-evaluate before granting access

A response valid at the time of receipt may no longer be eligible when the system prepares to grant authority. For example, the request was cancelled, the contact was revoked, or compromise indicators were detected during the waiting period.

The final decision step must check the status and versions of the evidence set it uses. Do not use a stale `quorumReached=true` flag to ignore new changes. Finalizing the decision and issuing the grant need an atomic boundary or equivalent version check to avoid granting access based on outdated data.

## 9. Responses through intermediary systems

A provider may send webhooks regarding invitation status or a contact's decision. The service must clearly define what each event type actually represents.

- Delivery events only update delivery status.
- Link-open events only update access information if policy permits storing them.
- Confirmation events are treated as responses only if the integration contract and accompanying evidence prove the exact confirmation flow was executed.

For webhooks, authenticate the source using the mechanism supported by the provider; verify signatures or MACs over the exact protected data, along with time constraints and appropriate replay protection. If the protocol signs over the raw body bytes, do not parse and re-serialize before verifying the signature.

After source authentication, still verify tenant, transaction, invitation, contact, request version, and decision type. An authenticated webhook from a provider does not have authority to update any arbitrary case merely because the body contains an existing `requestId`.

Do not trust email display names, `From` fields, message screenshots, or social media handles as evidence equivalent to an authenticated response. If communication artifacts are used as information for staff review, clearly record their source and limitations.

When source authentication fails or context cannot be reconciled, hold the event in an invalid or pending state. Never let integration errors become a bypass around checks.

## 10. Evidentiary value and limits of aggregation

A technically valid set of responses is only an input to the recovery decision. Policy must consider what the responses say, how the contact knows the information, and what other independent evidence exists.

Two contacts do not automatically equate to two authentication factors. They may share a mailbox, be influenced together by one attacker, or merely repeat the requester's story. Two different emails also do not prove two different human beings.

If the application uses quantity conditions, it must clearly define independent sources, contact eligibility, and handling of conflicting responses. Do not automatically discard a credible alert merely because there are more agreeing responses. Application quantity conditions must not be labeled as satisfying an identity assurance standard if they do not actually meet the relevant requirements.

Non-response does not mean fraud. A contact may have lost their device, lost access to an old address, or be unaware of the situation. When information is insufficient, a risk-appropriate alternative path is needed; do not lower standards by asking to find just anyone willing to agree.

## 11. Preventing coerced confirmation and protecting privacy

An attack may repeatedly send invitations until the contact clicks confirm to stop the nuisance. The service must rate-limit sending by case, target account, recipient, and request source; resending must not expand budgets or create extra contributions.

The interface needs clear "Unknown" and "Report suspicious" options. If the contact lacks sufficient basis, the system should not apply pressure claiming the account owner will definitely lose access permanently unless they agree immediately.

Contents that should be protected include the contact list, contact addresses, relationships, explanations, and specific choices. The requester does not need to see what every contact responded or details that could be used to pressure someone who declined.

Notifications to contacts should provide only the amount of information needed to understand and act on the invitation. Do not send full identity data, account secrets, MFA codes, or details of other contacts. Self-entered content from the requester must be restricted and displayed safely.

After processing, data must be retained and deleted according to defined policy. Do not replicate tokens, addresses, or full conversations across every logging system just for investigative convenience.

## 12. Audit trail needed to explain decisions

A response record may include:

| Data group | Examples |
| --- | --- |
| Internal identifiers | Request ID, response ID, contact reference |
| Versions | Request version, contact enrollment, and policy |
| Verified source | Channel type, authenticated principal, transaction reference |
| Context | Purpose and version of confirmed content |
| Lifecycle | Timestamps of issuance, response, consumption, revocation, or superseding |
| Outcome | Choice, technical status, eligibility or ineligibility reasons |
| Impact | Which decision used the response, at which version |

Do not write raw tokens, cookies, authentication credentials, or full sensitive conversations into routine logs. If storing verifiers of sufficiently strong random tokens, access controls and protection of related keys (if MAC is used) are still required.

When a contact is discovered to be compromised, the system must be able to find responses and cases dependent on that contact to assess impact. History should not be deleted or edited to a "never responded" state just because an issue was discovered later.

## 13. Applied scenarios

| Scenario | Appropriate handling |
| --- | --- |
| Email scanner automatically opens invitation URL | Do not record decision and do not consume response authority via view operation alone |
| Requester obtains link but signs in with an account different from the contact | Route requiring contact sign-in must reject due to principal mismatch |
| Contact resends same response because success message was missed | Return already-recorded status per current permissions, do not count extra |
| Same token submitted with both `CONFIRM` and `DENY` | Only the atomically accepted operation takes effect; changing minds uses a separate flow |
| Properly signed callback belongs to a different tenant | Reject case update due to context mismatch |
| Case changes purpose after contact confirms | Re-evaluate constraints; do not use old confirmation for new scope |
| Contact is revoked while awaiting decision | Recompute usage eligibility before issuing grant |
| Two different addresses map to the same contact | Do not count as two independent sources |
| Contact does not respond or selects unknown | Do not treat as agreement; use alternative path per policy |
| Suspicious alert alongside multiple positive confirmations | Evaluate conflict and risk, do not just take majority |

## 14. Boundary with the recovery completion step

A contact's response must go into the evidence record, not directly become a full session of the account being recovered. Nor may a contact receive permission to sign in on behalf of the account owner simply for participating in assistance.

Only when the entire recovery process is eligible does the system issue a specifically scoped grant for the authorized party to perform an action such as resetting a password or registering a new factor. That grant needs an expiration, binding to the corresponding account and decision, and single-use control. Handling sessions, refresh tokens, and suspected lost or compromised authenticators belongs to the completion step.

A well-protected flow preserves the chain: registered contact → valid response authority → deliberate input on the right context → tamper- and duplicate-proof record → policy evaluation → recovery decision. Each link has its own conditions; merely knowing someone clicked agree is not enough to replace that entire chain.