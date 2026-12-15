# Step-Up Assurance — Elevating Authentication Assurance When Needed

**Step-up assurance** is requiring and verifying a **higher authentication assurance level** when the context or action demands greater confidence than the current session provides. A user may have already logged in successfully to view a profile, yet before changing recovery methods, exporting sensitive data, or approving a payment, the system must check additional appropriate authentication evidence. Step-up decisions must originate from risk policy and be enforced on the server side.

Within authentication fundamentals, step-up connects knowledge of **credentials, passwords, MFA, passkeys, certificates, sessions, tokens, identity federation, and recovery**. Proper design elevates assurance for sensitive operations, reduces the impact of phishing, replay, session theft, and login abuse, while avoiding forcing users through strong authentication on every unnecessary operation.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **assurance**, **step-up authentication**, **reauthentication**, **MFA**, **authorization**, and **risk-based authentication**.
2. Explain why an already logged-in session may still lack sufficient confidence for a sensitive action.
3. Define **assurance level policy requirements** by action, resource, sensitivity, and authentication timestamp.
4. Diagram a step-up flow with **trust boundaries**, authentication evidence, pending operations, and final confirmation.
5. Implement server-side checks using verified session data, authentication timestamps, and authentication method properties.
6. Understand the role of claims **auth_time, acr, amr** and parameters **max_age, prompt, acr_values** in OpenID Connect scenarios.
7. Design defenses against bypass, downgrade, replay, CSRF, session hijacking, and recovery abuse; propose concrete test cases.

## 2. What Is Assurance?

**Assurance** is a substantiated level of confidence in an assertion or verification result. For authentication, the main question is: "How strong a basis do we have to trust that the accessing principal controls the authenticator enrolled for the account?" Different types of assurance should not be collapsed into a single number.

| Type of Assurance | Question | Example |
| --- | --- | --- |
| **Identity assurance** (often tied to IAL) | How reliably is the digital identity bound to a real-world person/entity? | Identification details verified upon opening an account via an appropriate workflow. |
| **Authentication assurance** (often tied to AAL) | With what assurance level did the principal just prove control of the authenticator? | Password login, TOTP, or WebAuthn with user verification. |
| **Federation assurance** (often tied to FAL) | To what extent can the application trust federated identity results received from another party? | OIDC/SAML federation with appropriate assertion/token protections. |
| **Authorization** | What actions is the account permitted to perform? | Only an administrator may add another administrator. |
| **Transaction assurance** | Did the user intentionally approve the exact sensitive operation and contents? | Re-confirming the recipient and amount of a transaction. |

Labels IAL/AAL/FAL are commonly used when referencing the **NIST SP 800-63** family of standards. Exact levels and technical requirements depend on the **applicable standard version and policy**. Do not assume that having MFA meets every AAL level, or that using a passkey grants a fixed level in every environment.

**Key point:** step-up authentication can increase confidence in **who controls the credential at the time of check**, yet it does not automatically improve identity proofing quality, add account permissions, or prove the user read, understood, or consented to transaction details. Those requirements need separate controls.

## 3. How Does Step-Up Differ from Related Concepts?

| Concept | Behavior | Relationship to Step-Up |
| --- | --- | --- |
| Initial login | Authenticating to start a session. | May use an assurance level sufficient for ordinary tasks. |
| **Reauthentication** | Requiring re-proof of identity within an active session. | Only refreshes recency if the same weak level is used; does not necessarily elevate assurance. |
| **Step-up authentication** | Verifying additional or replacement methods meeting a higher required level. | A purposeful case of reauthentication/elevation. |
| **MFA** | Checking independent factor categories or using a multi-factor-capable authenticator meeting policy. | A common way to satisfy step-up, though phishing resistance and actual assurance must be evaluated. |
| **Risk-based/adaptive authentication** | Using risk signals to decide whether to allow, block, or require stronger authentication. | The **decision mechanism** for when to step up; IP/location signals do not become authentication factors. |
| **Step-up authorization** | After authenticating, the system permits an action requiring stricter conditions. | Occurs only if **both authorization and assurance** policies are met; step-up does not grant permissions. |

**Example:** A student is viewing lessons after logging in with a password. When wanting to change their recovery email, the application requires authentication via a passkey with user verification. Verifying the passkey can satisfy a higher assurance policy. Conversely, asking to re-enter **the same password** improves only recency evidence and does not address the risk that the password was phished.

## 4. Why Is Step-Up Needed?

### 4.1. An Active Session Is Not Eternal Proof

A cookie or access token preserves login context after an authentication event. Over time, a device may be left unattended, a session stolen, or a user moved into a less trusted environment. A request with a valid token is **not enough** to approve changing permissions or transferring assets.

### 4.2. Asset Value Varies by Action

The same account may read class schedules, download materials, change passwords, delete data, or grant permissions to others. Each action has a different impact if performed without authorization. Step-up allows **protection proportional to risk** without forcing every operation through the same complex authentication flow.

### 4.3. Risk Evaluation at Request Time

Even routine operations can become risky if signals appear such as a login from an unfamiliar device, abnormal access patterns, repeated failed attempts, recent credential changes, or suspected session takeover behavior. Signals should be evaluated carefully, with error tolerances and support workflows; risk signals are **not a second identity proof**.

## 5. Selecting Assurance Targets for Each Action

There is no single mandatory level table for all products. The table below is an **illustrative policy** for a hypothetical learning platform named **StudyHub**; real products must define requirements based on damage severity, applicable standards, and authenticator capabilities.

| Action | Illustrative Risk Level | Suggested Condition | Reason |
| --- | --- | --- | --- |
| View enrolled courses | Low | Valid session, proper authorization | Avoid unnecessary friction. |
| View general profile info | Low/medium | Valid session; step-up if high risk signals | Risk scales with data type and device. |
| Change password or add passkey | High | Recent authentication with sufficiently strong method; change alert | Prevent adversaries from maintaining account control. |
| Change recovery email/phone | High | Step-up per policy; verify new channel, consider alerting old channel | Recovery paths can determine long-term safety. |
| Export sensitive personal data | High | Recent step-up, permission limits, and purpose check | Limit damage if session is hijacked. |
| Edit grades or grant admin privileges | Very high | Appropriate phishing-resistant method; recent authentication; independent permission check | High impact, high targeting likelihood. |
| Confirm money transfer or change recipient | Very high | Strong authentication and confirmation of exact **transaction details** | Must prevent content alteration after user approval. |

### 5.1. A Policy Is a Set of Conditions

Do not store only a variable like `"assurance = 2"` and let every operation pass. Practical requirements may include:

~~~text
Policy for CHANGE_RECOVERY_EMAIL:
  accountRole in permittedRoles
  session is active and not revoked
  authenticatedSubject == targetAccount
  requiredAuthenticator = phishing_resistant_and_user_verified
  reauthenticationAge <= configuredFreshnessWindow
  enrolledCredentialTrusted = true
  riskDecision != block
  explicitConfirmationOfNewAddress = true
~~~

Policy names and time thresholds are **design examples**, not standard-prescribed claim names or timeouts. Authentication methods, usage conditions, and recency must be verified using trusted data. When requirements change with risk, the server must enforce the latest policy at **execution time**, not only when opening the screen.

### 5.2. Distinguishing Three "Strong Enough" Questions

1. **Right person/account?** Is the credential bound to the right account ID, subject, and issuer, not merely a matching email?
2. **Right assurance level?** Does the authenticator/method meet specific conditions: multi-factor, phishing-resistant, user-verified, key-protected?
3. **Recent enough and right transaction?** Is the authentication timestamp still valid, unrevoked, and does approval pertain to the operation being performed?

Answering one or two questions does not prove the remaining one.

## 6. Designing an End-to-End Step-Up Flow

StudyHub lets instructors edit account info using a logged-in session. When changing the recovery email, the server requires reauthentication with a stronger method.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Application/API
    participant V as Verifier or IdP
    participant S as Session/operation store
    U->>B: Requests recovery email change
    B->>A: Sends request with session and new data
    A->>A: Checks session, permissions, policy, and risk
    A->>S: Saves pending operation bound to user/session/details
    A-->>B: Requires appropriate step-up
    B->>V: Executes strong authentication challenge
    V-->>A: Verifiable result
    A->>A: Verifies result, assurance level, recency
    A->>S: Loads pending operation and checks still valid
    A-->>B: Displays details needing final confirmation
    U->>B: Confirms change
    B->>A: Confirms operation ID and anti-CSRF token
    A->>A: Re-checks permissions, policy, contents, freshness
    A->>S: Executes once, audit-logs, and completes
    A-->>B: Returns result
~~~

The diagram distinguishes **additional authentication** from **action execution**. In practice, the transaction may complete right after step-up if policy allows; for sensitive operations, bind the contents and require the user to re-confirm critical fields before execution.

### 6.1. Mandatory Trust Boundaries to Identify

- **Browser/client ↔ application:** clients can be modified, send forged requests, replay, or swap object IDs. Do not trust a client claiming "step-up completed."
- **Application ↔ verifier/authenticator:** accept only evidence matching audience/origin, challenge, signature, credential status, and transaction context.
- **Application ↔ session/operation store:** pending state and assurance levels must be protected, bound to the right account, session, and operation; support expiration and one-time use.
- **Application ↔ external IdP (if any):** trust only configured issuers; verify tokens per protocol, claim mappings, and actual returned assurance level.
- **Application ↔ resource service:** the executing service must check permissions and policy, not merely trust that an upstream screen showed a step-up dialog.

### 6.2. States to Represent

~~~mermaid
stateDiagram-v2
    [*] --> SessionValid: Routine login
    SessionValid --> StepUpRequired: Sensitive operation requested
    StepUpRequired --> Pending: Create pending operation
    Pending --> Verified: Valid challenge, meets policy
    Pending --> Rejected: Wrong / expired / cancelled
    Verified --> Committed: Valid recheck and confirmation
    Verified --> Rejected: Content changed / timed out
    Committed --> SessionValid: Continue session
    Rejected --> SessionValid: Operation not executed
~~~

The **Verified** state does not by itself grant administrative roles. It only records that authentication information was verified. If the user requests a new operation, the application must decide whether that step-up info can be reused or requires starting a new transaction, based on sensitivity, expiration, and transaction-binding requirements.

## 7. Where to Store Assurance Levels and Authentication Freshness?

Trusted information can be managed in a **session store** or verified from a token signed by a trusted source. Reference session models generally simplify immediate state updates and revocation.

Example **conceptual** server-side data:

~~~json
{
  "sessionId": "<opaque-random-id>",
  "subject": "account-42",
  "createdAt": "<timestamp>",
  "lastAuthenticationAt": "<timestamp>",
  "lastStrongAuthenticationAt": "<timestamp-or-null>",
  "verifiedMethods": ["password", "webauthn_uv"],
  "assurancePolicyId": "studyhub-sensitive-v1",
  "revoked": false
}
~~~

This is an illustrative structure, **not a token standard**. Values like `verifiedMethods` must come from actual checks at the verifier; never copy a field self-sent by the browser. Depending on policy, store the credential identifier, protection level, and authentication timestamp so an ordinary TOTP is not confused with a phishing-resistant authenticator.

**Freshness** is the elapsed time from the most recent qualifying authentication to the time of check. Each operation may require a different freshness window; this limit is configured in policy and checked using a trusted server clock. A recent password login **must not be treated as strong step-up** if the action demands WebAuthn with user verification.

One successful step-up should not permanently elevate the entire session to high privilege. Options include:

1. Storing the strong authentication result with a **short lifetime** in the session and re-evaluating it at each sensitive API.
2. Storing an **authorization grant bound to a single operation ID**, expiring and consumed once for especially sensitive actions.
3. Combining both: freshness for medium tasks, operation binding and content confirmation for very high tasks.

Upon password change, credential removal, suspected compromise, or logout, consider **revoking step-up validity and sessions**. If self-contained access tokens remain valid after changes, the system needs a strategy of short TTLs, introspection/revocation, or context-scoped token issuance; clearing a client cookie alone does not revoke circulating tokens.

## 8. Choosing Methods That Actually Achieve the Goal

| Step-Up Method | What Can It Help With? | Limitations to Remember |
| --- | --- | --- |
| Re-entering password | Re-verifies a secret, improves freshness | Does not increase factors; still vulnerable to phishing or leaked passwords. |
| Password + TOTP | Adds evidence from a separate authenticator when properly enrolled and checked | Manually typed codes can be phished or relayed in real time. |
| SMS/email OTP | Checks registered communication channel | Risks of SIM swap, compromised email account, phishing; not inherently fit for high assurance. |
| Push approval | Creates an approval step on a registered device | Defend against push fatigue and accidental approval; display details or matching numbers if needed. |
| WebAuthn/FIDO2 with UV | Cryptographic signature bound to relying party/origin and user verification at authenticator; generally suitable for phishing resistance | Must verify challenge, RP ID, origin, signature, UV, credential policy, session, and recovery. |
| Client key/certificate on managed device | Proves control of private key; may fit machines or enterprise environments | Device policy, certificate lifecycle, and end-user authentication are separate issues. |

A **passkey with user verification** can perform an operation supplying multiple proofs in one interaction. Do not infer factor counts from screen counts. Conversely, password + CAPTCHA or password + IP check still does not become MFA.

**Phishing-resistant** and **multi-factor** are related yet distinct properties. A multi-factor method can still let codes be captured via a fake site. For administrative accounts or high-consequence actions, consider requiring phishing-resistant methods while also protecting sessions and recovery paths.

## 9. Step-Up with OpenID Connect (OIDC)

When an application uses federated login, the verifier may reside at the **OpenID Provider (OP/IdP)**. The application must request, receive, and **verify** assurance information from the IdP; merely redirecting to a login page **does not prove** the required level was met.

Important concepts:

| Parameter/Claim | Practical Meaning | What Not to Infer |
| --- | --- | --- |
| `max_age` (request) | Requests an age limit on authentication at the OP, prompting reauthentication when exceeded. | Only requests freshness; does not automatically select a stronger authenticator. |
| `prompt=login` (request) | Asks the OP to display interactive re-login. | Does not automatically guarantee MFA or higher AAL. |
| `acr_values` (request) | Specifies desired authentication context classes per inter-party policy. | Has no universal meaning across IdPs without agreed values and rules. |
| `auth_time` (ID token claim) | Timestamp when the user authenticated at the OP. | Does not prove a strong method without other evidence/policy. |
| `acr` (ID token claim) | Authentication context class asserted by the IdP. | Useful only when the RP understands and trusts that specific IdP's `acr` mapping. |
| `amr` (ID token claim) | Methods used during authentication. | A method list does not replace verifying policy semantics and assurance level. |

Illustrative example of a **request** when StudyHub redirects to the OP:

~~~text
GET /authorize?
  response_type=code
  &client_id=<registered-client>
  &redirect_uri=<registered-redirect-uri>
  &scope=openid
  &state=<unpredictable-state>
  &nonce=<unpredictable-nonce>
  &code_challenge=<pkce-challenge>
  &code_challenge_method=S256
  &max_age=<policy-freshness-in-seconds>
  &acr_values=<agreed-strong-context>
~~~

This is a **conceptual template**; real names and values must be URL-encoded and configured per the OP and compliant protocol libraries. Do not send literal placeholders above to production.

After the callback, the RP must:

1. Check `state`, registered redirect URI, PKCE binding, and perform secure code exchange.
2. Verify the ID token per OIDC: trusted signature/keys, `iss`, `aud`, `exp`, `iat`, and applicable conditions such as `nonce`, `azp`; do not use an access token as login proof instead of an ID token.
3. Verify `sub` matches the exact account that initiated step-up, avoiding **account switching**; do not rely on matching email to auto-link.
4. Check `auth_time` against freshness policy and `acr`/`amr` against agreed mappings. If the OP does not provide or meet mandatory info, **do not grant execution**; require another method or deny explicitly.
5. Bind the step-up result to the **exact session and pending operation** before executing the action.

Note: requested `acr_values` may be a **hint** or go unmet by the OP, depending on specs, configuration, and implementation. The RP must rely on the **verified result**, not on the values it sent. If essential claims or specific policies are required, agree on and test them with the IdP.

## 10. Pseudocode: Server-Side Step-Up Verification

The following example illustrates an API to change a recovery email. Functions such as `policyFor` and `verifyAuthenticator` represent safely implemented and tested components; this is not production-ready code.

~~~text
POST /accounts/me/recovery-email/change
  session = requireActiveSession(request)
  assertAuthorized(session.subject, "change_recovery_email")
  validateRequestAndCsrf(request)
  policy = policyFor("change_recovery_email", session, riskSignals)

  if not satisfiesAssurance(session, policy):
      op = createPendingOperation(
          actor=session.subject,
          sessionId=session.id,
          action="change_recovery_email",
          targetAccount=session.subject,
          newAddress=request.newAddress,
          expiresAt=now+shortDuration,
          nonce=randomHighEntropyValue,
          status="pending"
      )
      return requireStepUp(op.id, policy.requiredAuthenticator)

  // If conditions are already met, still verify request, permissions, and policy here.
  continueWithValidatedAction(request, session)

POST /step-up/complete
  session = requireActiveSession(request)
  op = findPendingOperation(request.operationId)
  assert op exists and notExpired and status=="pending"
  assert op.actor==session.subject and op.sessionId==session.id
  verified = verifyFreshAuthenticatorResponse(request.proof, op)
  assert verified and meetsPolicy(verified, policyFor(op.action))
  recordVerifiedAssurance(session, verified)
  markOperationVerified(op)
  return displayDetailsForFinalConfirmation(op)

POST /step-up/confirm
  session = requireActiveSession(request)
  op = lockPendingOperation(request.operationId)
  assert op.actor==session.subject and op.sessionId==session.id
  assert op.status=="verified" and notExpired
  validateRequestAndCsrf(request)
  assertAuthorized(session.subject, op.action, op.targetAccount)
  assert meetsCurrentPolicy(session, op, currentRiskSignals)
  assert confirmedDetailsMatchImmutableOperation(request, op)
  executeAtomicallyAndMarkConsumed(op)
  auditSensitiveChange(op)
~~~

Invariants to maintain:

- **Pending operations** are stored server-side and the client cannot directly alter account ID, action type, or approved contents. Sensitive data may be stored encrypted/minimized as required.
- **Challenges/evidence** bind to the authentication request, are single-use or replay-protected, expire, and cannot be reused across other accounts or sessions.
- **Final execution** must re-check authorization and policy; locking/transactions or equivalent mechanisms block duplicate execution from concurrent requests.
- **Transaction contents** cannot be silently altered after step-up. At very high risk levels, the user must confirm the exact recipient/amount/target; generic WebAuthn authentication does not by itself prove agreement to details unless the application binds them into the approval flow.
- **Audit logs** store only necessary metadata, outcomes, timestamps, and credential identifiers per policy; do not log passwords, secrets, one-time tokens, or unnecessary sensitive values.

## 11. Preventing Bypass and Targeted Attacks

| Attack/Design Flaw | Example | Control |
| --- | --- | --- |
| **UI-only enforcement** | Hiding "Change email" behind an MFA screen, while the API accepts direct requests. | Enforce assurance checks at the executing API and all equivalent entry points. |
| **Trusting client-sent flags** | Client sends `stepUpPassed: true`. | Use verified sessions/tokens from a trusted server/IdP. |
| **Method downgrade** | Flow requires a strong passkey yet permits fallback to password alone. | Bind policy to an allowlist of acceptable methods; reject weak fallbacks or route through commensurate recovery. |
| **Stale step-up** | Strong authentication from yesterday still used to change credentials today. | Check `auth_time`/strong auth timestamp against per-task freshness. |
| **Real-time phishing** | OTP typed into fake site and relayed. | Prefer phishing-resistant methods like WebAuthn when risk is high. |
| **Challenge/assertion replay** | Reusing previously successful authentication evidence. | Fresh, unpredictable challenge, verify proper context; consume or prevent reuse. |
| **Post-auth transaction swap** | Completing step-up for account A then altering request to edit account B. | Bind operation to actor, target, session, content, purpose; recheck at commit. |
| **TOCTOU / race condition** | Two concurrent requests use one valid pending operation. | Single-use state, atomic compare-and-set/transaction. |
| **Session hijacking** | Attacker holds cookie and exploits prior step-up. | Limit freshness/scope; protect sessions, prevent XSS/CSRF, per-sensitive-transaction step-up. |
| **IdP account switching** | Step-up callback authenticates a different external account than the logged-in user. | Verify `issuer + subject`, session, and identity link. |
| **Weak fallback/recovery** | Support disables MFA after a poorly verified call. | Commensurate recovery policy, alerts, and auditing of support actions. |
| **Data leakage via logs/URLs** | Tokens/operation secrets logged into analytics or referrers. | Use HTTPS, minimize URL data, mask logs, short TTLs, appropriate referrer policy. |

**Session protection remains essential:** cookies should have appropriate `Secure`, `HttpOnly`, and `SameSite` flags; prevent CSRF via dedicated mechanisms when needed; prevent XSS; rotate session IDs at login or appropriate privilege changes. Step-up does not replace authorization, API authentication, input validation, or token management.

## 12. Recovery Security Determines Step-Up Effectiveness

Suppose an administrator uses a phishing-resistant passkey to approve privilege changes, yet a simple email reset can remove the passkey and add a new authenticator. An adversary who compromises email can bypass the step-up control. Therefore:

1. **Enrolling a new authenticator** requires verification via a sufficiently strong existing method or a dedicated recovery workflow with commensurate assurance.
2. **Changing recovery channels** is sensitive; consider verifying the new channel, alerting the old channel, delaying the change, and restricting high-risk operations post-recovery.
3. **Losing all devices** should not force users into unprotected shortcuts; provide an appropriate alternative proofing flow, controlled support, and audit logs for investigation.
4. **Successful recovery** may require revoking old sessions, re-enrolling factors, and re-evaluating pending operations.
5. **Do not "elevate assurance" via the suspected recovery path itself** if it does not satisfy the target action's conditions.

Recovery paths are often what attackers target once primary login paths are strong enough. The threat model must cover help desks, backup devices, and notification channels.

## 13. Experience and Operational Design

Step-up fails more often from **usability issues** or unclear policies than from cryptographic algorithms. The following decisions help balance both:

- **Explain the reauthentication purpose:** "Confirm with your passkey to change recovery email," avoiding vague MFA prompts.
- **Preserve context:** store forms or pending operations server-side; after successful authentication, users return directly to their task without re-entering data.
- **Avoid pointless repetition:** apply reasonable freshness windows for medium-risk groups, while using transaction-bound confirmation for high-consequence tasks.
- **Support diverse devices and accessibility:** maintain pre-enrolled backup methods, support workflows, and device migration guidance; do not silently downgrade policy just because one device lacks support.
- **Provide failure options:** friendly messages, rate limiting, and security-reviewed recovery paths; avoid leaking whether an account or credential exists.
- **Measure real effectiveness:** step-up completion rates, abandonment rates, error causes, method distribution, false positives, support tickets, anomalous behavior, and recovery time.

Log events when **step-up is requested, verification succeeds/fails, pending operations are consumed or expire, credentials change, and recovery occurs**, while avoiding placing sensitive data in logs. Tune risk-based alerts accounting for network errors, disconnected devices, and multi-tab scenarios.

## 14. Practice Exercise: Step-Up for StudyHub

**Context:** StudyHub serves students, instructors, and administrators. Initial login allows viewing learning content. Instructors edit grades, administrators add users to the admin group, and every user can change their own recovery channel.

### 14.1. Policy Table to Complete by Learners

| Action | Required Permission | Desired Assurance Level | Freshness | Transaction Binding |
| --- | --- | --- | --- | --- |
| Student views lesson | Account owner or granted viewer | Routine session | Per session policy | Resource ID and authorization per request. |
| Instructor edits grades | Instructor assigned to class | Authentication stronger than password-only session | Fresh per risk threshold | Exact student, course, and grade. |
| User changes recovery email | Account owner | Sufficiently strong method, prefer phishing-resistant | Close to time of change | New address confirmed; single-use operation. |
| Administrator adds admin | Administrator with grant permission | Phishing-resistant method per high policy | Very close to operation time | Target account, granted role, final confirmation. |
| New session after recovery | Account owner who completed proper recovery | Based on recovery assurance and remaining authenticators | At time of recovery | Do not auto-grant sensitive actions without sufficient assurance. |

The task is to select **a clear time threshold for each action**, explain why that threshold was chosen, and plan handling when a strong device is unavailable. Thresholds are decided by the design team based on risk, not copied mechanically from examples.

### 14.2. Acceptance Test Suite

| Test Case | Required Result |
| --- | --- |
| User with valid session but insufficient assurance calls grade-edit API directly | API requests step-up or denies; grades are not changed. |
| Client adds `stepUpPassed=true` itself | Server ignores fake flag; still verifies trusted evidence. |
| Reauthenticating with password only in a flow requiring WebAuthn UV | Not approved if policy demands UV/phishing-resistant method. |
| IdP returns `acr` lower than application requirement | RP does not treat step-up as satisfied. |
| IdP returns result for a `sub` different from current account | RP rejects, does not silently switch accounts. |
| `auth_time` is too old even though token is unexpired | Sensitive action denied or reauthentication required. |
| Challenge or magic link reused | Not accepted a second time. |
| Operation ID used from another session/account | Denied due to binding mismatch. |
| After step-up, client modifies target email before commit | Altered data rejected or new transaction confirmation required. |
| Two concurrent commit requests for same operation | At most one execution succeeds. |
| User disconnects and retries | Operation does not execute twice; clear status response returned. |
| Session revoked or account loses permission before commit | Not executed even though prior challenge succeeded. |
| Credential changed or recovery completed | Old sensitive operations re-evaluated under new policy and session state. |
| Student session with strongest authentication calls admin API | API still denies due to lack of **permission**. |

### 14.3. Design Review Questions

1. If an attacker steals a **session cookie without the passkey**, which operations are blocked?
2. If **password and TOTP code are captured via a fake site**, which steps are still at risk of bypass?
3. If the IdP provides an `acr` different from the requested value, what evidence does the application rely on to decide?
4. If the user successfully authenticates for **changing email A**, can the client swap it to **email B**?
5. If one step-up is used for **two concurrent requests**, how do you guarantee it does not execute twice?
6. If email recovery is weaker than passkey step-up, what happens when a device is lost?
7. What metrics should be tracked to reduce false positives while upholding policy?

**Completion criteria:** Learners can articulate an assurance level policy, accurately draw trust boundaries, identify trusted data, explain when reauthentication is needed, and write test cases proving **blocking of actions lacking sufficient assurance**. They must also distinguish elevating assurance from granting permissions and prove intent to approve transactions.

## 15. Further Reading

- **NIST SP 800-63**: concepts of identity, authentication, and federation assurance; check the applicable version before interpreting specific AAL/IAL/FAL requirements.
- **OpenID Connect Core**: requests and claims such as `max_age`, `auth_time`, `acr`, `amr`, `nonce`; how to verify ID tokens and federated context.
- **W3C WebAuthn and FIDO2**: challenges, origin/RP ID, user presence/user verification, and phishing-resistant authentication.
- **OWASP Authentication, Session Management, Forgot Password Cheat Sheets and ASVS**: reauthentication controls, session management, credential lifecycle, and translating design into testable requirements.

In real deployments, choose policies according to your own system's assets and risks, verify how IdPs/authenticators report assurance levels, and test **success flows, failure flows, replay attacks, hijacked sessions, recovery, and access permissions**.
