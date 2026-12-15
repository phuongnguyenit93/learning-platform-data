# High risk recovery: account recovery at high risk

## 1. Purpose and scope

High risk recovery is the process of restoring account control when signs indicate a request may come from an attacker, or when the consequences of a wrong decision are especially severe. Users may lose their password, the phone containing their MFA app, a passkey, or all authentication devices. At the same time, the system may observe that the recovery email recently changed, multiple failed attempts occurred, or a login session shows signs of being hijacked.

Within the Risk Based Recovery chapter of the account recovery module, the goal of this lesson is to design a clear handling path for those situations: collecting evidence, deciding recoverable privileges, restricting actions, and eliminating any remaining access held by an attacker.

Three questions must be answered separately:

1. What link to the account has the requester proven?
2. Does the current context indicate that this evidence is weakened or compromised?
3. Given that evidence and context, what privileges is the system permitted to re-grant?

A familiar IP can make the context less unusual, but does not prove the requester is the account owner. A successfully delivered code also does not prove the recipient is permitted to replace all authentication methods.

## 2. Identify high-risk situations

Risk depends on both the likelihood that a request is forged and the damage if the system wrongly approves it. The same evidence might suffice for an ordinary forum account yet be insufficient to re-grant system administrator privileges.

| Signal group | Example | Meaning for the decision |
| --- | --- | --- |
| Contact method changes | Recovery email or phone number recently changed | Must inspect change origin and timing before using as evidence |
| Loss of multiple authentication methods | User lost password, MFA, and device at the same time | Ability to use normal auth paths drops; another evidence path is needed |
| Signs of takeover | User reports not recognizing a new passkey | Must also examine validity of changes preceding the current request |
| Abusive behavior | Multiple accounts probed from same infrastructure, repeated code requests | Must throttle request flow and protect contact channels |
| Unusual context | New device, new network location, unusual time | Supporting signal; may have a legitimate explanation |
| High-impact account | Administrators, payment approvers, accounts holding deployment keys | Requires a re-granting policy matched to the consequences |
| Missing evaluation data | Verification service or historical data unreachable | Sensitive decisions must wait or switch to an approved fallback |

Do not turn every signal into a conclusion that an attack is underway. Business travelers may use new networks; people who lose a phone often must use a new device. The system needs to distinguish explainable anomalies from real evidence of lost control.

Another issue is untrusted data. A `deviceTrusted=true` field sent up by the browser does not carry the same value as server-verified proof of possessing a device key. Each signal must carry its source, timestamp, and how that source is authenticated.

## 3. Identity evidence and risk signals

### 3.1. Two types of data have different roles

**Recovery evidence** helps prove recovery rights per policy: a previously issued backup code, a still-usable authenticator, or identity verification results through an appropriate workflow.

**Risk signals** help assess a request's safety: email change history, automation indicators, access network, or takeover alerts. Risk signals do not by themselves create recovery rights.

Examples:

- Knowing a user's name, birth date, and phone number is information about the user, not yet proof of account control.
- An old cookie can aid investigation, but cookies can be stolen.
- Confirming a new email only proves the requester receives mail at that email.
- A signature from a registered passkey can be strong evidence within the scope where the server verified the exact challenge, account, and context.

NIST SP 800-63B-4 distinguishes account recovery from normal authentication and describes method categories such as recovery codes, pre-established contacts, and re-proofing identity. Selecting the evidence combination must meet the account's assurance requirements. An AAL level cannot be inferred solely from a "high risk" label or the number of UI steps. [Source: NIST — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery).

### 3.2. Check independence of evidence

Two confirmations are not necessarily two independent sources of evidence:

- Email and OTP app both reside on the stolen phone.
- New email and new phone number were both added by the requester in a suspected session.
- Two codes sent consecutively to the same mailbox only re-verify access to the same channel.
- A support agent reading back the exact data the requester typed does not create independent verification.

Each piece of evidence can be modeled with the following attributes:

| Attribute | Question to answer |
| --- | --- |
| Provenance | When was this method registered, and through which workflow? |
| Scope | Does the evidence permit password reset or also replacing MFA? |
| Freshness | Is the verification still valid at the time of completion? |
| Compromise domain | Does the evidence depend on a suspected device or channel? |
| Binding | Is the evidence bound to the exact account, request, and action? |
| Single-use | Has the code or temporary grant already been used in another request? |

This information is managed by the server. The client must not self-mark a method as "registered before the incident".

## 4. Policy-driven decision design

An aggregated score can assist prioritization, but should not be the sole condition for changing credentials.

Suppose the system adds favorable points for familiar IP, familiar browser, and familiar access hours. If an attacker has taken control of the victim's device, all three signals may appear. Adding multiple signals from the same source will make the system overconfident.

One design approach applies mandatory conditions first, then uses risk assessment to choose the handling path:

1. Identify the requested action and impact level.
2. Check whether the evidence is accepted by policy for that action.
3. Exclude evidence that is revoked, expired, or dependent on a compromised channel.
4. Apply account protection and incident response constraints.
5. Select an outcome with a specific privilege scope.

| Condition | Applicable outcome | Immediately granted privilege |
| --- | --- | --- |
| Valid strong method remains, no unresolved conflicts | Require step-up authentication with that method | Only privilege to execute the approved action |
| Valid evidence exists, but waiting is needed to detect fraud | Place into a waiting period | Cannot change credentials yet |
| Verification basis exists, but exception handling is needed | Route case to manual review | Only privilege to track or supplement the case |
| Insufficiently strong evidence yet | Require a policy-supported option | No recovery privilege granted |
| Forged evidence or request violates protection constraints | Reject current request | No privilege granted |
| Mandatory decision data is missing | Hold or switch to an approved fallback path | Do not silently lower security conditions |

This is a policy example for system design, not a standard threshold set applicable to every product. A decision needs to store `policyVersion`, `reasonCodes`, accepted evidence types, and permitted actions. As a result, operators can explain why two requests were handled differently.

Public notifications still need to limit detail exposure. Requesters do not need to know which internal signal just caused them to be classified as high risk.

## 5. Manage recovery with a state machine

A request needs its own lifecycle, rather than using an indefinitely persisting `recoveryPassed=true` flag.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> EVIDENCE_PENDING
    EVIDENCE_PENDING --> STEP_UP_REQUIRED
    STEP_UP_REQUIRED --> EVIDENCE_PENDING
    EVIDENCE_PENDING --> HOLD
    EVIDENCE_PENDING --> MANUAL_REVIEW
    EVIDENCE_PENDING --> APPROVED
    HOLD --> EVIDENCE_PENDING: Due and re-evaluate
    MANUAL_REVIEW --> EVIDENCE_PENDING: Substantiated verification result
    APPROVED --> COMMITTING: Use one-time temporary grant
    COMMITTING --> COMPLETED: Changes and access controls effective
    REQUESTED --> DENIED
    EVIDENCE_PENDING --> DENIED
    MANUAL_REVIEW --> DENIED
    HOLD --> CANCELLED
    APPROVED --> CANCELLED
    EVIDENCE_PENDING --> EXPIRED
    APPROVED --> EXPIRED
    COMPLETED --> [*]
    DENIED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Meaning of key states:

- `HOLD`: waiting for a time condition or investigation; change not yet approved.
- `MANUAL_REVIEW`: case is being processed under a specific workflow.
- `APPROVED`: conditions met to issue a temporary grant for the specified action.
- `COMMITTING`: applying changes and related access controls.
- `COMPLETED`: completion conditions have taken effect.

Every state transition must be checked on the server. A URL leading directly to the new-password page must not bypass the current state.

In real systems, pending states also need appropriate expiration or cancellation paths. The diagram above focuses on main branches; implementations must define all valid transitions and handling mechanisms for interrupted work.

## 6. Tokens and temporary grants scoped strictly to recovery actions

OWASP recommends that password reset tokens be generated by a cryptographic random generator, sufficiently unpredictable, stored securely, have an expiration, and be used only once. OWASP also recommends avoiding automatic login after a password reset. [Source: OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

For high risk recovery, a **recovery grant** can be designed: a temporary privilege issued by the server after completing approval conditions. This grant only carries privileges for one request and a defined set of actions.

Example server-side record:

```json
{
  "requestId": "rr_7a41",
  "accountId": "acct_204",
  "purpose": "REPLACE_LOST_AUTHENTICATOR",
  "state": "APPROVED",
  "allowedActions": [
    "ENROLL_REPLACEMENT_AUTHENTICATOR"
  ],
  "verifiedEvidenceRefs": [
    "ev_saved_code_18",
    "ev_review_92"
  ],
  "accountSecurityVersion": 27,
  "policyVersion": "recovery-policy-v3",
  "grantExpiresAt": "2026-11-23T09:10:00Z",
  "grantConsumedAt": null
}
```

This record illustrates structure; it does not imply that the two pieces of evidence in the example are always sufficient for every account. `verifiedEvidenceRefs` references system-generated verification results; the API does not accept a self-reported list from the requester.

Important constraints:

- `accountId`, `requestId`, and `purpose` must match at every step.
- An authenticator replacement grant does not automatically grant permission to change email, read profiles, or create API keys.
- A recovery session must not be treated by standard middleware as a full login session.
- If implementing the grant in a cookie, protect the cookie and defend against request forgery per the application model.
- Changes in evidence or security state can invalidate the grant before expiration.
- Opening a page from a link only renders the UI; sensitive changes require a confirmation action verified by the server.

Self-contained grants in JWT form also need appropriate usage-control and revocation mechanisms. A valid signature only indicates the token has not been tampered with; it does not prove the token has not been used in a concurrent request.

## 7. Safe completion under concurrent requests

A user might open two tabs; an attacker might also send two nearly simultaneous requests. Therefore, checking `consumedAt == null` and then updating in a separate operation is insufficient.

The pseudocode below illustrates where to place constraints, not complete implementation code:

```text
completeRecovery(requestId, opaqueGrant, proposedAuthenticator, idempotencyKey):
    locate server-side grant record from opaqueGrant

    begin transaction
        lock recovery request, grant record and affected account

        if this idempotencyKey already has a committed result:
            return that recorded result

        require request.state == APPROVED
        require grant.requestId == request.id
        require grant.accountId == account.id
        require grant is not expired and not consumed
        require grant.purpose permits the requested action
        require grant.accountSecurityVersion == account.securityVersion

        re-evaluate mandatory recovery conditions
        require accepted evidence is still valid for this action
        verify the proposed authenticator registration

        atomically consume the grant
        apply the approved credential changes
        increment account.securityVersion
        invalidate competing recovery authorizations
        record the idempotent result and required follow-up work
        set request.state = COMMITTING
    commit transaction

    ensure required access-control effects are effective
    durably schedule notifications
    mark COMPLETED only when completion conditions hold
```

Operations belonging to the same database can be protected by transactions and appropriate locks. When external services are involved, a database transaction does not make network calls an atomic part of it.

For example, if refresh token invalidation resides in another service, the system needs a failure-recoverable design. A durable queue or outbox can be used to retry work, combined with the `COMMITTING` state and mechanisms blocking still-valid privileges. Do not report completion merely because an asynchronous message was sent.

`idempotencyKey` allows retries to receive the same business outcome. It does not replace one-time token checks or access controls.

## 8. Waiting periods and manual handling

### 8.1. Waiting periods must have a purpose

A waiting period can create an opportunity for the account owner to notice and respond to an unusual action. However, time elapsing does not generate additional identity evidence.

A waiting policy needs to specify:

- Start time, re-evaluation eligibility time, and expiration time.
- Which changes force the request to be re-evaluated from the beginning.
- Which actions are restricted during the waiting period.
- Channels for receiving feedback when the account owner reports fraud.
- How multiple simultaneous requests are handled.

For example, a product chooses a 24-hour wait for requests replacing all authentication methods. This number is only a design assumption. When due, the system still checks evidence, new alerts, and the account's security version; it does not automatically transition to success by the clock.

Also do not let someone who only knows the victim's email continuously create new requests to push back completion indefinitely. Distinguish anonymous requests from requests with valid evidence and clearly define relationships between requests.

### 8.2. Support staff handle cases through substantiated workflows

The manual path must specify accepted evidence types, authorized decision-makers, and decision scope. For high-impact accounts, the organization may require different people for verification and approval.

Urgency, the caller's status, or knowledge of personal information should not be used as reasons to bypass conditions. Photo IDs must also be checked via an appropriate workflow and linked to the account; receiving an image file does not by itself prove the sender is the account owner.

If the product did not initially verify real-world identity, a government ID may not establish a reliable link to a pseudonymous account. When no approved method exists to prove ownership, the outcome may be that the account cannot be recovered. Policy must explain this clearly and provide valid support options if available.

Support case data must be collected only as needed, access-restricted, and subject to retention limits. Do not put document photos, passwords, OTPs, or backup codes into general support notes.

## 9. Regain control after recovery

Changing a password may not remove all of an attacker's access. In a high risk recovery design, list the types of privileges that may still persist:

| Privilege or configuration type | Issue to resolve |
| --- | --- |
| Logged-in web sessions and devices | Attacker may still hold a valid session |
| Refresh tokens | May continue issuing new access tokens |
| Self-contained access tokens | May still be accepted by resources until expiration |
| Registered authenticators and passkeys | May include methods added by the attacker |
| Recovery email, phone number | May have been changed for the next takeover |
| API keys, app passwords, delegated permissions | Have separate lifecycles and revocation mechanisms |
| Pending recovery requests | May re-grant access right after the user regains the account |

In an architecture using `securityVersion`, tokens or sessions carry the version at issuance. After recovery, the server increments the version and access control points reject older versions. The design only works if services actually check the version with latency meeting policy.

If resources only verify JWT signatures without checking revocation state, a change in the account database is not enough to make old access tokens rejected immediately. Choose a revocation mechanism, state check, or privilege restriction during the lag window and document when enforcement takes effect.

Reviewing old methods must also be scoped. Forgetting a password while MFA remains safe does not automatically create a reason to disable MFA. Conversely, methods identified as compromised must be handled via the incident workflow. Do not automatically restore a historical contact address simply because it is old; that address may have been abandoned due to loss of control.

Once completion conditions are met, the user logs in through the normal path with the confirmed authentication configuration. Recovery privileges must not persist as a non-expiring backup access path.

## 10. Prevent abuse while letting legitimate users proceed

The recovery flow is a public surface, so both abuse and the risk of wrongly blocking users must be addressed.

A design can combine:

- Limits by access source, target account, request, delivery channel, and system-wide capacity.
- Resend budgets to reduce email or SMS flooding.
- Wrong code entry limits on appropriate entities.
- Coalescing repeated requests without creating new privileges.
- Consistent public responses to reduce account existence disclosure.
- Accessible support paths when a user's device or network changes.

IP-only limits are weak against distributed attack sources and can cause difficulty for users sharing a network. Account-only limits can be exploited to exhaust a victim's attempt allowance. Policy needs to combine multiple scopes and define safe quota recovery mechanisms.

Do not lock the entire account simply because someone sends a recovery request. If the system must restrict an account due to a verified incident, that must be a substantiated protective decision with defined scope and follow-up handling.

Notifications must direct users to the official domain and explain how to report unauthorized actions. Do not include authentication secrets or full case data in notifications. Notification delivery failures must be logged and retried durably; do not silently skip a policy-mandated notification condition.

## 11. End-to-end example

Mai lost the phone containing her MFA app and requests recovery on a new computer. The system sees that the recovery email changed two hours earlier, alongside multiple failed login attempts.

### Step 1: Classify the action

Mai needs to replace the lost authenticator. This is a change that can affect full account control, unlike a password-reset-only request when another authentication method remains.

### Step 2: Identify usable evidence

The new email is not automatically treated as a trusted source merely because its status is "verified". The system checks the change origin and methods registered before the incident.

Mai has a backup code stored separately. The server checks the code via a secure mechanism and records the result for the exact request. Product policy also requires another verification step for the current combination of indicators; the backup code does not automatically clear those conditions.

### Step 3: Select the path

The request is routed to the policy-appropriate branch. If there is a waiting period, Mai can only view progress and submit supplementary evidence per granted privileges. She cannot yet use the recovery case to read data or change contact addresses.

If there is insufficient evidence to link Mai to the account, the system does not approve yet. The requester accurately describing the incident still needs to be matched against accepted evidence.

### Step 4: Issue and use the temporary grant

After conditions are satisfied, the server issues a grant solely to register a replacement authenticator. If email or security configuration continues to change before completion, the security version no longer matches and the request must be re-evaluated.

The grant is used once. Enrolling the new method, handling compromised methods, and controlling old access comply with the approved scope.

### Step 5: Confirm effective outcome

The system only closes recovery once completion conditions take effect. Mai logs in through the normal flow and is guided to set up a safe backup plan. Competing recovery requests must not continue re-granting privileges contrary to the new state.

If Mai cannot provide any further policy-accepted evidence, the system keeps the result ineligible or rejects the current request, rather than lowering conditions due to time pressure.

## 12. Design mistakes to recognize

| Mistake | Consequence | Appropriate design direction |
| --- | --- | --- |
| Using low risk score instead of ownership evidence | Familiar context masks missing verification | Check evidence conditions before choosing risk branch |
| Immediately trusting a newly added contact channel | Attackers fabricate their own "verification" source | Evaluate provenance, timing, and compromise domain |
| Counting every OTP as an independent factor | Multiple steps still depend on one channel | Model evidence dependency relationships |
| Letting recovery sessions call ordinary APIs | Temporary privilege turns into full account privilege | Classify and enforce session scope at every endpoint |
| Checking tokens only at the start of the flow | Security state can change before completion | Re-evaluate mandatory conditions at commit |
| Using one-time tokens with separate read-then-write operations | Two concurrent requests can both succeed | Atomic consumption and concurrency control |
| Marking completed before revocation takes effect | Attackers continue using old access | Define completion gate for dependent services |
| Auto-approving when waiting period ends | Time is treated as identity evidence | Re-evaluate after the waiting period |
| Manual support without recording basis | Exceptions are hard to control and investigate | Log policy, referenced evidence, and decision |
| Letting anonymous requests lock accounts | Recovery becomes a denial-of-service tool | Limit requests by risk and decouple from account protection decisions |

## 13. Questions for self-reflection

1. A request arrives from a familiar device but only provides a newly added email. What has been proven, and what has not?
2. If email and the MFA app are both on a stolen phone, why can two confirmations still fail together in terms of assurance?
3. How should the system handle a grant approved at security version 27 when the account has moved to version 28?
4. Why are "revocation task dispatched" and "old access blocked" two different conditions?
5. If there is no reliable link between a government ID and a pseudonymous account, what basis does support staff have to re-grant access?
6. How can an actor who only knows the victim's email exploit waiting periods or code-sending quotas?

When designing a high risk recovery flow, specify the required evidence, privileges granted in each state, conditions that must be re-evaluated, and when old access actually loses validity. That is the basis for recovering accounts while maintaining control against takeover threats.