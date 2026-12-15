# Reauthentication factor selection

## 1. Choosing a method suited to what needs protection

A user has a valid session and wants to replace a passkey, remove MFA, or change a recovery address. The server must reauthenticate before proceeding. If it always requires a password, passkey users may have no password to enter. If it lets the user pick any method, an attacker can take the weakest option. If it demands the exact device that was just lost, a legitimate user has no path forward.

**Reauthentication factor selection** is the decision of choosing an eligible authenticator or factor combination to reauthenticate for a specific context. This decision must consider the target operation, protection policy, method status, evidence freshness, and the user's ability to perform it.

In the **Reauthentication** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` service, this lesson focuses on method selection before and after steps to recover a password, MFA, passkey, or authentication device. The goal is to provide a viable continuation path while controlling account takeover risk.

After this lesson, learners should be able to:

- Distinguish reauthentication, authentication step-up, and authorization verification during recovery.
- Translate operation requirements into server-side method selection criteria.
- Exclude revoked, suspected-compromised, or unsuitable methods before ranking options.
- Verify results against the exact required attributes, not merely by method label.
- Handle cases where no compliant method remains and control fallbacks.

The policies, APIs, data structures, and pseudocode in this lesson are **reference designs for an application**. They do not themselves certify that a system meets a NIST assurance level or a specific compliance requirement.

## 2. Identifying the right type of request

### 2.1. Three related decisions with different inputs

| Decision | Question to answer | Example |
|---|---|---|
| Reauthentication | Does the current session user still control the required method? | Reauthenticating after the session has been idle for some time |
| Step-up authentication | Does current evidence meet a higher required level? | Requiring a phishing-resistant method before changing a recovery channel |
| Recovery authorization | When ordinary methods are lost, does the requester have enough evidence to regain access? | Valid password plus policy-defined recovery evidence |

A single reauthentication may simultaneously elevate evidence level, though not always. Re-entering a password refreshes knowledge evidence; it does not create a possession factor.

OWASP recommends reauthentication for sensitive operations and after risk events such as recovery or password reset. See [Authentication Cheat Sheet — Re-authentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#re-authentication-after-risk-events).

### 2.2. Session continuation and credential changes can have different policies

NIST permits a limited form of reauthentication at AAL2 when the inactivity timeout has expired before the overall timeout: successful password or biometric matching combined with the session secret, under applicable conditions. Do not generalize this session-continuation exception into permission to change MFA or recover an account using only a password. See [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

Applications must classify why reauthentication is requested. For example, `SESSION_CONTINUATION`, `CHANGE_RECOVERY_ADDRESS`, `REPLACE_AUTHENTICATOR`, and `POST_RECOVERY_HIGH_IMPACT_ACTION` can lead to different requirements.

Do not use a generic `reauthenticated=true` flag for all purposes. The result must record what was verified, when, for which principal, and what actions it may authorize.

## 3. Distinguishing factors, authenticators, and verified attributes

### 3.1. Screen count does not determine factor count

| Concept | Meaning |
|---|---|
| Authentication factor | Category of evidence, such as knowledge, possession, or biometric |
| Authenticator | Means of performing authentication, which may use one or more factors |
| Displayed method | Choice visible to the user, such as password, code app, or passkey |
| Authentication event | Specific outcome successfully checked by a verifier |

Two passwords do not become MFA just by being entered in two steps. A cryptographic authenticator operation with appropriate user verification can employ multiple factors even if the user sees only one dialog.

Likewise, a "device supports biometrics" capability does not prove the most recent authentication used user verification. Protocol-provided evidence must be checked after verifying the response.

### 3.2. Method capability versus actual outcome

A passkey may support UV, yet a request specifying `preferred` does not compel the authentication to perform UV. A security key may prove possession while requiring only a touch; touch-based presence does not itself become a second knowledge or biometric factor.

OWASP notes requiring and verifying UV when using passkeys for MFA in [Multifactor Authentication Cheat Sheet — Passkeys](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#passkeys).

Therefore, selection involves two checks:

1. Before the challenge: is the method or combination capable of meeting requirements and permitted for use?
2. After the response: did the verified event actually satisfy the required attributes?

Do not grant permission solely because the method name in the request is `PASSKEY`, `MFA`, or `BIOMETRIC`.

## 4. Comparing methods for policy design

The following table helps identify points to evaluate; it is not an automatic mapping of methods to AALs.

| Method | Evidence typically considered | Points to watch when selecting for reauthentication |
|---|---|---|
| Password | Knowledge of a secret bound to the account | Insufficient when policy needs another factor; do not select if password is suspected compromised |
| TOTP/HOTP | Ability to generate codes from a shared secret | Codes can be relayed via phishing; requires replay prevention and attempt limits |
| SMS/voice call | Control of the registered phone number channel | Consider SIM swap, number porting, and usage-restriction policies |
| Push authenticator | Response from an authenticated app/device registration | Verify transaction and activation policy; avoid treating any tap as sufficient |
| UP-only cryptographic key | Control of private key and presence | May need combination with another factor to satisfy MFA requirements |
| Passkey/cryptographic key with verified UV | Key control plus suitable local verification step | Check credential state, UV, and actual trust policy |
| Backup or recovery codes | Control of issued single-use secrets | Must distinguish backup authenticators from recovery-specific evidence |
| Remembered device session | Possession of session secret or remembered token | Must not be treated as a fresh authentication event |

NIST describes OTP properties and conditional PSTN use in [Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/). When building a policy table, read the full requirements for each deployed authenticator type.

### 4.1. Email and security questions

Email control can play a role in an evaluated recovery process, but must not be relabeled as a strong authenticator for arbitrary operations. An email changed during the same incident should not become independent evidence to approve subsequent changes.

Security questions should not be listed as a substitute for a compliant reauthentication method. Guessable or publicly searchable information does not address a stolen session.

### 4.2. Do not rank using a single number

One method may meet phishing resistance while failing key-provenance policy. Another may satisfy factor count yet no longer be trusted because it resides on a lost device.

Use explicit conditions instead of merely assigning `strength=1,2,3`. If the application uses internal assurance labels, their meaning must be defined and verified; do not treat a `HIGH` label as proof of standards compliance.

## 5. Inputs to the selection decision

### 5.1. Requirements from the target operation

The server determines requirements from the action type and the data to be modified. Example internal requirement:

```text
action                  = CHANGE_RECOVERY_ADDRESS
actorAccountId          = server-resolved account
requiredFactorPolicy    = policy-accepted combination
phishingResistance      = REQUIRED
freshAuthentication     = REQUIRED
userVerification        = REQUIRED for applicable cryptographic option
credentialTrustPolicy   = outside suspected-compromise scope
purposeBinding          = exact approved address/change plan
grantUse                = SINGLE_ACTION
```

This is an illustrative policy for one specific operation. Do not assume all applications share the same requirements for changing a recovery address, but the chosen requirement must be enforced consistently across all call paths.

The client must not send `requiredLevel=LOW` to lower requirements. Action type must be cross-checked against the endpoint, target resource, and caller permissions.

### 5.2. Current context

| Information group | Example data used for selection |
|---|---|
| Principal and permissions | Account, tenant, role, authority to request the action |
| Session | Session type, age, generation, revocation or compromise indicators |
| Authentication events | Timestamp, method, each verified attribute, authentication source |
| Authenticator registry | Account binding, state, known characteristics, change history |
| Recovery context | Source case, newly issued credentials, active waits or restrictions |
| Risk signals | New device, unusual network address, SIM change, rapid consecutive changes |
| Executability | Methods the user can use, client support, and accessibility |

Risk signals can cause an application to require additional controls; they do not replace authentication factors. This is also noted by NIST in [Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

Client hints about WebAuthn support or which devices the user currently has only assist experience selection. An attacker can claim "browser unsupported" to hunt for a fallback; minimum requirements must not be lowered from such claims.

### 5.3. Protecting selection data

Return the method list only after verifying the caller has permission to view it for the right account. Display labels should limit sensitive data; do not expose full phone numbers, credential IDs, or recovery history to unauthorized callers.

## 6. Selection workflow: filter first, rank later

```mermaid
flowchart TD
    A[Sensitive operation request] --> B[Determine principal and server-side requirements]
    B --> C[Load bound methods and trust context]
    C --> D[Exclude revoked, compromised, or out-of-scope methods]
    D --> E[Build combinations capable of satisfying policy]
    E --> F{Eligible plans exist?}
    F -->|Yes| G[Rank by usability within valid set]
    G --> H[Issue challenge bound to account, session, and purpose]
    H --> I[Verify response and actual attributes]
    I --> J{Current conditions still hold?}
    J -->|Yes| K[Issue narrow execution grant]
    J -->|No| L[Re-evaluate or deny]
    F -->|No| M[Controlled recovery or support path]
```

### 6.1. Excluding ineligible methods

Exclusion reasons may include:

- Does not belong to the account or tenant being processed.
- Revoked, suspended, expired, or not yet activated.
- Within the scope of a device, seed, or sync account suspected of compromise.
- Lacks attributes mandatory for the operation.
- Has an enrollment provenance unsuitable for the current approval purpose.
- Restricted due to abuse or pending review per policy.

A credential may remain in the database for historical records without being permitted for use. Do not treat "record exists" as a substitute for active status and trust decisions.

### 6.2. Constructing valid combinations

The system must select an **authentication plan**, not just a method ID. For example, policy may accept an appropriate multi-factor authenticator or a combination of a password plus an allowed possession authenticator.

Do not add two methods of the same category to count as two distinct factors. When evaluating eligibility, consider both each method's properties and how they are combined and verified.

If policy permits reusing a recent authentication event, verify source, freshness, binding, and purpose. Operations requiring a fresh event must not skip the challenge simply because the user recently acted elsewhere.

### 6.3. Ranking within the eligible set

Among plans that all meet requirements, prefer methods the user currently has available, requiring fewer steps, or offering better accessibility. Allow choosing another plan that still satisfies the same policy.

A "Try another way" button must not offer previously excluded methods. Repeated user failures may trigger limits, assistance, or recovery; they do not automatically reduce the required level.

## 7. Selection matrix by recovery scenario

| Scenario | Plan to consider | Inappropriate behavior |
|---|---|---|
| Trusted passkey available, wants to change recovery channel | Reauthenticate with a key meeting attributes per change policy | Letting an old cookie change the channel automatically |
| Lost TOTP, but compliant backup key available | Use the bound backup plan, then grant narrow replacement permission | Continuing to demand a code from the lost phone |
| Only password remains, MFA unusable | Go through recovery with defined evidence combination | Disabling MFA after a correct password entry |
| Password suspected compromised, independent cryptographic key still trusted | Choose a plan meeting policy without relying on the compromised password | Re-entering that same password and treating the risk as resolved |
| Passkey sync domain suspected compromised | Exclude credentials in compromised scope; find an independent suitable plan | Picking any copy just because the device label differs |
| Recently reset password via recovery | Check grant provenance, remaining factors, and post-recovery restrictions | Using the new password to retroactively prove initial recovery was valid |
| No suitable plan remains | Stop the operation; route to permitted recovery/review branch | Automatically adding email or SMS as a weaker fallback |

### 7.1. What can a newly issued credential be used for?

Once properly issued and activated, a new credential may be used in authentication flows permitted by policy. However, the evidence it produces is not independent of the process that authorized its enrollment.

For example, an attacker who compromised email and abused recovery to create a new password can enter that new password successfully. Reauthenticating with it does not fix the flaw that authorized the password change. Likewise, an assertion from a passkey an attacker just bound to the account only proves they control that key.

Therefore, record credential provenance, recovery case, and active restrictions. For high-impact operations immediately after recovery, policy may require still-trusted independent evidence, additional review, or waiting conditions. Do not block a new credential indefinitely with a flag that has no exit path.

### 7.2. Distinguishing backup codes from recovery-only codes

An application may have look-up secrets used as backup authenticators as well as recovery codes for a separate access-restoration workflow. The two items may be stored similarly yet carry different usage rights.

Do not lump all such codes into a generic "other MFA" option and grant equivalent permissions. The server must know the code type, purpose, required combination, and consumption state.

## 8. Freshness: what was authenticated and when?

### 8.1. Do not use cookie age as evidence age

A recently refreshed session does not mean the user just entered a password or performed MFA. `lastSeenAt`, access token issuance time, and authentication factor check time serve different purposes.

An authentication event should store attributes needed for decisions, for example:

```text
eventId             = ae_83
accountId           = u_42
verifiedAt          = time verifier accepted result
method              = actual method verified
authenticatorRefs   = server-side method references
verifiedProperties  = verified attributes
factorEventTimes    = component evidence timestamps if needed
sessionBinding      = associated session/context
purpose             = permitted reuse purpose or scope
provenance          = authentication source and relation to recovery
```

Do not accept `verifiedAt` or a `verifiedProperties` list from client data and store them as trusted results.

### 8.2. Factors can have different freshness

Suppose the password was checked at 08:00, TOTP at 10:00, and the user wants to change the recovery channel at 10:01. Labeling the whole combination as "MFA one minute ago" can be wrong if policy requires both pieces of evidence to be fresh for this action.

Conversely, a session-continuation policy may allow using still-eligible session evidence alongside a specific reauthentication step. Evaluate according to that case's rules; do not apply a single "latest timestamp" rule for all purposes.

### 8.3. Freshness does not replace trust state

A valid code just entered from a compromised seed is fresh in time yet no longer trustworthy for decisions. A revoked passkey must not be used even if the assertion was generated seconds ago.

Every completion step must recheck authenticator status and security configuration version. A prior verification result may have become stale because the user reported a lost method or an administrator handled an incident while the request was in flight.

## 9. Java pseudocode for a plan selector

The following example illustrates server-side policy selection, not a specific library API. Functions computing attributes, building combinations, and checking recovery must be implemented per the application's protection model.

```java
ReauthSelection selectReauthenticationPlan(
        SensitiveActionReference actionReference,
        AuthenticatedRequestContext context,
        ClientCapabilities clientHints,
        Instant now) {

    Account account = accounts.requireServerResolvedAccount(context);
    SessionContext session = sessions.requireAllowedContext(context, now);
    ActionIntent intent = actions.loadAuthorizedIntent(
            account, actionReference, context);

    ReauthRequirements requirements = policies.requirementsFor(
            account,
            intent,
            session,
            riskSignals.currentFor(account, context),
            now);

    List<AuthenticatorRecord> eligible = authenticators.forAccount(account.id())
            .stream()
            .filter(a -> a.isActiveAt(now))
            .filter(a -> trustPolicy.isAllowedForPurpose(a, intent, context))
            .filter(a -> !incidentPolicy.isInCompromisedScope(a, account))
            .filter(a -> capabilities.canParticipate(a, requirements))
            .toList();

    // Only reuse evidence permitted by policy, still fresh, and properly bound.
    EvidenceSet reusableEvidence = evidencePolicy.eligibleExistingEvidence(
            session, intent, requirements, now);

    List<FactorPlan> validPlans = planBuilder
            .boundedCandidateCombinations(eligible, reusableEvidence, requirements)
            .stream()
            .filter(plan -> policies.satisfiesAllRequirements(
                    plan, requirements, context, now))
            .toList();

    if (validPlans.isEmpty()) {
        // Execution permission not granted yet. Recovery branch has its own policy.
        return ReauthSelection.noEligiblePlan(
                recoveryRouter.allowedNextStep(account, intent, context));
    }

    // Client hints only help rank plans that already pass policy.
    List<FactorPlan> ordered = usability.rankWithinEligiblePlans(
            validPlans, clientHints, context);

    return attempts.createBoundSelection(
            account,
            session,
            intent,
            requirements,
            ordered,
            account.securityVersion(),
            now);
}
```

`boundedCandidateCombinations` represents bounded plan generation, avoiding uncontrolled combinatorial explosion when the registry is large or requests are abused. The selector must understand multi-factor authenticators and multi-authenticator combinations; do not merely check `eligible.size() >= 2`.

The `validPlans` result states that these plans can meet requirements if executed properly. After receiving a response, the verifier must still confirm each actual attribute. If policy requires UV and the response lacks valid UV, the plan fails even though it was previously offered.

Attempt creation must bind to account, tenant, session, action intent, policy, expiration, and security version. If configuration changes right after selection, the completion endpoint must detect that change before granting permission.

## 10. WebAuthn execution example

### 10.1. Include only eligible credentials in the plan

Suppose the policy for the action under consideration requires a cryptographic plan with UV. The account has three credentials: an active trusted key, a key reported lost, and an unactivated candidate. The server permits only keys matching the current trust decision.

Example options in wire JSON form:

```json
{
  "challenge": "<fresh-base64url-challenge>",
  "rpId": "learn.example",
  "allowCredentials": [
    {
      "type": "public-key",
      "id": "<eligible-base64url-credential-id>"
    }
  ],
  "userVerification": "required",
  "timeout": 120000
}
```

Placeholders are not runnable data. The client must convert binary fields to the API's required types, call `navigator.credentials.get()`, and serialize the response per the server contract.

`timeout` assists client UX; the server enforces challenge expiration. Do not let the client alter the credential allowlist or `userVerification` and treat that as the new server policy.

### 10.2. Verify outcomes by protocol and purpose

The server uses a WebAuthn library to execute full verification procedures: response type, challenge, origin, RP, credential/account, signature, UP, UV when required, and relevant metadata. See [W3C WebAuthn — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

Beyond protocol checks, verify the attempt, session, target account, action, credential state, and current policy. Do not use a valid assertion from account A to approve a pending action for account B.

If supporting discoverable credential flows without an allowlist, the result must still be bound to the expected principal of the reauthentication. Do not switch the active account merely because the user picked a different passkey in the dialog.

### 10.3. Device labels are not cryptographic conditions

`platform`, `cross-platform`, transport hints, or user-entered key names do not themselves prove all requirements regarding key provenance and private-key protection. If policy mandates managed devices or non-exportable keys, corresponding grounds and verification mechanisms are required.

Do not send extra biometric collection requirements to the backend just because the UI displayed Face ID or a fingerprint prompt. Rely on verified protocol attributes and an appropriate authenticator model; a JavaScript `"biometric success"` flag is not reauthentication evidence.

## 11. When authenticators live at an external IdP

An application using SSO cannot necessarily select individual user devices directly. The RP requests an authentication context via protocol with the IdP, then verifies the received result.

In OpenID Connect, `max_age` limits authentication age and requires `auth_time` in the ID Token when used. `acr` describes context and `amr` describes methods per agreed meanings; `iat` is token issuance time. See [OpenID Connect Core — Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest) and [ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

The RP must validate the ID Token per protocol, checking issuer, subject, audience, expiration, and request bindings, then evaluate freshness and context. Do not treat having two entries in `amr` as sufficient for MFA, nor treat sending `acr_values` as proof the requirement was satisfied.

In this design, the issuer/subject pair must match the account performing the action. If the user selects a different account at the IdP, reject using that result for the current action; do not automatically re-link accounts based on the returned email.

When the IdP omits attributes mandated by policy, the application must deny or pick another approved route. Do not assume that because SSO just returned a token, the user just completed strong reauthentication. RP and IdP session lifetimes must also be evaluated separately.

## 12. From reauthentication result to execution permission

### 12.1. Results must bind to the exact action

A design can use a reauthentication attempt and an action ticket:

| Object | Key data |
|---|---|
| ReauthAttempt | Principal, session, action intent, permitted plans, requirements, challenge, expiration, state, policy/security version |
| VerifiedAuthenticationEvent | Verifier result, method, attributes, timestamp, source, and binding |
| ActionTicket | Exact action, granted account, granted session, event reference, expiration, intent digest, used/revoked state |

A ticket is not a blanket access token. For instance, a ticket to replace a passkey must not be used to change email or disable MFA. If target data changes after reauthentication, intent checks must block using the old permission for the new change.

### 12.2. Check twice and consume once

Upon receiving a response, check that the challenge is unused, the attempt matches context, and the result meets requirements. When issuing a ticket, record the result and consume the challenge atomically; do not let two requests produce two policy-violating decisions from the same response.

Before the action actually commits, recheck the ticket, session, security configuration, intent, and risk conditions. A ticket issued one minute ago does not guarantee the account has not been locked or the just-used credential has not been reported lost.

The sensitive operation and ticket consumption should be part of the same consistent decision. If the client loses the response after commit, read back an authorized receipt or use an appropriate idempotency mechanism; do not make the ticket reusable indefinitely.

### 12.3. Rotate session ID and keep scope intact

When elevating privileges or re-establishing a session, rotate the identifier and handle the old generation per design. The ticket should bind to the session active after this decision; do not issue a ticket for a session ID that was just invalidated.

A recovery session permitted only to replace an authenticator does not automatically become an application session after a single reauthentication step. Issuing an application session must pass full authentication policy and any active post-recovery restrictions.

Do not mass-update all factor timestamps to "just authenticated" because one step succeeded. Store the actual evidence obtained so later decisions do not inherit non-existent trust.

## 13. When the offered plan cannot be used

### 13.1. Alternatives must still satisfy policy

A user may have forgotten their key, hit a device failure, or need another accessibility tool. The system should allow trying another eligible plan with concrete instructions.

If the browser does not support the preferred choice, guide the user to a compatible environment or another permitted method. Do not treat API errors, timeouts, or cancellations as grounds to automatically switch to a weaker method.

### 13.2. When no plan remains, switch workflows

If all remaining methods fail requirements, stop the pending action and provide an appropriate recovery/review branch. That branch establishes authority under a different policy; it is not a skip button for the reauthentication step.

When methods are lost, the server may create a case linked to the initial action so the user does not have to re-enter every detail. Preserving progress data does not mean preserving execution permission. After recovery, re-evaluate action, intent, freshness, and active restrictions.

### 13.3. Do not send unlimited challenges

Limit attempts appropriately per account, session, attempt, method, and request source. Set budgets for push, SMS, and code checks to prevent approval fatigue or service overload.

Do not reset budgets just because the user switches tabs, picks another plan, or requests a new challenge. At the same time, design assistance paths for legitimate users instead of indefinite hard lockouts when an attacker sends repeated requests.

## 14. End-to-end example and errors to avoid

### 14.1. Lan wants to change her recovery address

Lan has a still-trusted passkey, a TOTP on a phone reported lost, and a password suspected compromised. Her current session is still active. The policy for changing a recovery address requires a fresh cryptographic event with UV along with associated trust conditions.

1. The server determines Lan's account and the address-change intent from the authorized context.
2. The selector excludes the TOTP on the lost device and the suspected-compromised password. The existing cookie is only session context, not fresh authentication evidence.
3. The still-trusted passkey forms a plan capable of meeting policy. The server issues a fresh challenge bound to the session and specific intent, requiring UV.
4. Lan performs authentication. The server checks the assertion, actual attributes, and security version; without valid UV, no permission is granted.
5. When satisfied, the server issues a short-lived ticket solely for the approved intent. The execution endpoint rechecks and consumes the ticket alongside the change.
6. The server notifies via an established appropriate channel and applies the session plan per the risk decision.

If Lan also lost her passkey, the system does not offer re-entering the suspected-compromised password to finish. It routes to recovery or review per policy, leaving the target address unchanged.

### 14.2. Design mistake matrix

| Mistake | Why dangerous? | Mitigation |
|---|---|---|
| Always requiring a password | Unsuitable for passwordless accounts; may rely on a suspected-compromised secret | Select plan by policy and actual registry |
| Always letting the user pick any method | Attackers pick the weakest path | Filter valid plans before displaying |
| Counting two methods as two factors | Methods may belong to the same factor category | Evaluate factor combinations and verified attributes |
| Trusting a passkey label without checking UV | Actual result may lack mandatory attributes | Require and verify per protocol |
| Skipping after multiple failures | Creates an actively triggerable downgrade path | Rate-limit, assist, or route to separate recovery |
| Trusting a newly issued SSO token | A fresh token does not prove fresh authentication or sufficient context | Verify actual timestamps, claims, and bindings |
| Using a new credential to legitimize an old recovery | Lacks independent proof of account ownership | Preserve provenance and enforce post-recovery policy |
| Granting a session-wide flag with no purpose | Result can be abused for other operations | Events and tickets carry scope, lifetime, and binding |
| Not rechecking before commit | Credential may have been revoked mid-flow | Recheck state and version at execution |

## 15. Auditing and self-check criteria

### 15.1. Recording selection rationale

Events can include:

```text
REAUTHENTICATION_REQUIRED
REAUTHENTICATION_PLAN_SELECTED
REAUTHENTICATION_METHOD_EXCLUDED
REAUTHENTICATION_CHALLENGE_ISSUED
REAUTHENTICATION_VERIFIED
REAUTHENTICATION_PROPERTIES_INSUFFICIENT
REAUTHENTICATION_NO_ELIGIBLE_PLAN
SENSITIVE_ACTION_TICKET_ISSUED
SENSITIVE_ACTION_TICKET_CONSUMED
```

Audits must reflect target action, principal, policy, chosen plan, types of verified attributes, timestamp, outcome, and appropriate reason codes. Details of excluded methods are internal security data; they do not need to be returned in full to the client.

Do not log passwords, OTPs, recovery codes, raw challenge responses, cookies, or secret tickets. Store only references and necessary metadata with appropriate access control and retention periods.

Useful metrics include rate of no eligible plan, drop-off rate by method, fallback attempt counts, responses lacking required attributes, and denials caused by configuration changes after challenge issuance. Use metrics to improve selection and accessibility within the set of valid plans.

### 15.2. Design capability check questions

| Question | Required reasoning |
|---|---|
| Why might an older MFA session need a stronger plan? | Operation, freshness, and current risk differ from login time |
| Why not count screens to determine MFA? | Two factor categories or a compliant multi-factor authenticator are required |
| Why is selecting a plan not enough to grant permission? | Actual response attributes must still be verified |
| Why not always force the strongest registered method? | It may be lost or compromised; an eligible active plan is needed |
| Why not auto-fallback to email? | Recovery evidence and operation authenticators have different purposes and requirements |
| Why does a fresh `iat` not prove fresh reauthentication? | It is token issuance time, not when the user authenticated |
| Why does a new passkey not prove a prior recovery was right? | Someone wrongly granted access can also create and use their own key |
| Why is an action-bound ticket needed? | Authentication results must not be arbitrarily applied to other resources or changes |

Factor selection for reauthentication is an evidence-backed authorization decision. The server establishes requirements, finds still-trusted plans, verifies actual outcomes, and permits only the exact action when conditions still hold. If no suitable plan remains, a controlled recovery path helps the user proceed without silently weakening protection requirements.
