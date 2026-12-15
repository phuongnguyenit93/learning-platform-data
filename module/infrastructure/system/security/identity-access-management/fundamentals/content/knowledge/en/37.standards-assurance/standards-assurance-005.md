# OWASP Authentication Cheat Sheet

## 1. Role in IAM Design and Assurance

The [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) is a practical guide for building secure authentication features. Its topics span passwords, defending against login attacks, re-authentication, monitoring, and federated identity protocols.

Within the Standards and Assurance chapter, its key value lies in translating a claim like "secure login" into reviewable decisions and evidence. Merely citing the document name in a design doc does not prove a system meets its recommendations.

This lesson uses the cheat sheet as a starting point to analyze a hypothetical HR admin portal called **Atlas**. The scenarios, control IDs, and Atlas configurations below are learning examples, not verbatim OWASP requirement lists or certifications.

After this lesson, learners can:

- Select relevant guidance for each authentication flow.
- Identify enforcement points and control owners.
- Design controlled tests and preserve evidence sufficient for evaluation.
- Spot bypass paths via account recovery, sessions, or federated sign-in.

## 2. Starting from Account Entry Paths

Atlas serves employees across multiple enterprises. One enterprise uses local accounts; another signs in via an IdP using OIDC. Administrators can grant permissions, change emails, and enroll new MFA methods.

The engineering team must inventory even flows that rarely appear on the main login screen:

| Atlas Flow | Questions to Answer | Evidence Needed in the Example |
|---|---|---|
| Password sign-in | Who verifies the secret and enforces rate limits? | Actual endpoint tests and active configuration |
| Completing MFA | Can a pre-MFA pending session call business APIs? | Direct API requests before and after MFA |
| Forgot password | Can a recovery token be reused or used on another account? | Token lifecycle test results |
| Changing MFA factors | Can someone holding only a session cookie swap factors? | Factor-change test case lacking re-authentication |
| OIDC sign-in | How does the app verify the IdP's outcome? | Token and mismatched-transaction-binding tests |
| Logout and session termination | Are old sessions still accepted on another node? | Session-reuse test case per termination policy |
| Support-assisted recovery | What evidence do support staff rely on to recover an account? | Procedure, access control, and a drill record |

This starting point prevents a common blind spot: hardening the login form thoroughly while leaving a legacy API or support procedure as an easier entry path.

With SSO, responsibilities must be clearly divided. The IdP may own primary authentication and MFA policy; Atlas still owns accepting federation outcomes, application sessions, and data permissions. For local accounts, Atlas is also responsible for storing and verifying passwords.

User accounts, admin accounts, and workload identities must also be distinguished. Do not assume policies designed for human password entry apply verbatim to automated processes or service accounts.

## 3. Passwords: Usable Policies

### 3.1. Understanding Length Thresholds Properly

Current password guidance is linked by OWASP to NIST SP 800-63B-4. According to NIST, passwords used as a single factor must be at least 15 characters; passwords used only within an MFA process may be shorter, with a minimum of 8. Maximum length should allow at least 64 characters. This is not a rule saying "just enable one MFA option and all passwords drop to 8." [NIST SP 800-63B-4, Section 3.1.1.2](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

For Atlas, suppose the team selects a 15-character minimum for all local accounts for policy consistency. That is an example decision. If a team wants different thresholds, they must check fallback login paths and situations where MFA is removed or not yet enrolled.

### 3.2. Do Not Turn Formatting Rules into the Sole Metric

NIST does not require mandatory mixing of uppercase, lowercase, digits, and symbols; instead, check against common or breached passwords, allow password managers, and avoid arbitrary periodic password rotation. When compromise evidence exists, trigger appropriate changes. If Unicode is accepted, process it consistently and count length by code points. [NIST SP 800-63B-4, Section 3.1.1.2](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

Test cases Atlas should design:

1. Submit a valid long passphrase through both UI and API; results do not diverge due to form limits.
2. Create two strings identical at the start but differing after an old truncation position; confirm the system does not silently drop the tail.
3. Test pasting passwords from a password manager and autofill functionality.
4. Test Unicode inputs across registration, password change, and sign-in to detect handling differences between flows.
5. Test a value present in the internal blocklist; confirm the user is guided to pick another value without the secret appearing in logs.

If input normalization exists, define it explicitly and test consistently. Do not let one flow trim whitespace while another uses the raw string unintentionally.

### 3.3. Storage and Verification

Passwords must be protected using a dedicated salted password-hashing function, never stored in plaintext or hashed with a single pass of SHA-256. OWASP Password Storage Cheat Sheet prefers Argon2id; choosing algorithms and parameters requires weighing deployment feasibility, performance, and environment constraints. Use library verification functions rather than hashing and comparing strings manually. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

In Atlas's documentation, evidence should describe the algorithm, active parameters, and how legacy records are upgraded. A screenshot of default framework configuration is insufficient if the actual database still stores legacy records.

For legacy systems using bcrypt, watch out for implementation byte-length input limits and avoid silent secret truncation. Do not invent ad-hoc preprocessing steps to bypass limits without reviewed design. [OWASP Password Storage Cheat Sheet — Input Limits of bcrypt](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#input-limits-of-bcrypt).

## 4. Login Responses and Account Enumeration

The Authentication Cheat Sheet recommends generic error responses to limit disclosing whether an account exists, is locked, or had a wrong password. Beyond visible text, differences in HTTP responses and processing times can also leak information. [OWASP Authentication Cheat Sheet — Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages).

For Atlas, an external response might be:

```json
{
  "code": "SIGN_IN_FAILED",
  "message": "Unable to sign in with the provided credentials.",
  "requestId": "req-example-73"
}
```

This is an illustrative application-designed schema. Internally, operations still need to distinguish failure reasons, without exposing all of them in the public API.

To verify, construct three sets of failed requests: nonexistent account, existing account with wrong password, and disabled account. Compare bodies, status codes, redirects, headers, cookies, and timing distributions under equivalent test conditions.

Do not use a rule like "every request must take exactly 200 milliseconds." Infrastructure has noise; what needs investigation is systematic exploitable differences. Conversely, calling a dummy hash on the account-not-found branch does not prove the entire endpoint is free of timing leaks.

Specific error messages still have a place after user verification and within controlled support channels. The design team should specify who sees what information instead of applying one message to every context.

## 5. Defending Against Brute Force and Automated Attacks

Systems face multiple login attack styles: trying many passwords on one account, trying one password across many accounts, or using credential pairs leaked elsewhere. Policies that only block a single IP easily miss distributed attacks and can affect many users behind shared NAT.

The OWASP Credential Stuffing Prevention Cheat Sheet emphasizes MFA, defense in depth, and measuring each layer's effectiveness. Signals like device, IP, and behavior can inform decisions, yet a single signal should not be treated as definitive proof of identity. [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html).

For Atlas, an illustrative design might combine:

- Per-account attempt throttling scoped to a system-trusted tenant boundary.
- Source-based rate limiting and cross-account observation.
- Increasing challenge friction when risk signals appear.
- Monitoring for attacks causing mass user lockouts.
- Simultaneously protecting password, MFA, and recovery endpoints.

Thresholds must be tuned using real traffic and acceptable risk. Parameters such as failure counts, observation windows, delays, and unlock conditions must have owners and versioned configurations.

A key test case for Atlas is holding one account constant while rotating request sources, then holding the source constant while rotating multiple accounts. Run across two nodes to verify counter consistency. Use control accounts to measure impact on legitimate users.

CAPTCHA can raise automation costs, yet should not be treated as sole evidence that credential stuffing is solved. Also verify accessibility and support fallbacks when users cannot complete challenges.

## 6. MFA Must Be Protected Across Its Full Lifecycle

### 6.1. Pending-MFA State Is Not a Full Session

Suppose Atlas requires a password followed by a second factor. Once the password is correct, the server only issues a temporary context sufficient to complete the challenge; that context must not carry business permissions of a full authenticated session.

```mermaid
flowchart LR
    A["Unauthenticated"] --> B["Valid password"]
    B --> C["Pending MFA completion"]
    C --> D["Full authenticated session"]
    D --> E["Re-authenticate when action requires"]
```

This is an example model; it does not mandate passwords before passkeys or in every SSO architecture.

Test by stopping at the pending-MFA step and calling privilege-granting, profile-loading, or session-creating APIs directly. If an API only checks "user ID found," requiring MFA in the UI will not stop this bypass.

### 6.2. Enrollment, Replacement, and Recovery of Factors

OWASP analyzes factor loss, recovery, and replacement as potential account-takeover vectors. When replacing a factor, require re-authentication using an already-enrolled factor—not merely an active session—and send notifications via an appropriate channel. [OWASP Multifactor Authentication Cheat Sheet — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

For Atlas, include these cases:

- A copied session cookie is insufficient to replace authentication methods.
- An enrollment challenge for account A cannot be completed for B.
- A used recovery code cannot be used again.
- A removed factor cannot complete a pending challenge against policy.
- Support channels do not disable MFA solely based on easily known profile details.

MFA methods also vary in resilience. Password plus a knowledge question should not count as two independent factors. Manually entered OTPs can still be relayed via phishing; passkeys/FIDO2 offer phishing resistance distinct from OTPs. Select methods fitting the risk and inspect fallback paths as well. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

Do not infer a formal assurance level solely from an `mfa=true` flag. Evaluation must consider the method executed and every path leading to the same account.

## 7. Account Recovery Is an Authentication Path

For forgot-password flows, OWASP recommends consistent responses, sufficiently strong random tokens, secure storage, expiration limits, and single-use consumption. An unverified recovery request alone must never alter the account. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Example: Atlas sends a recovery link to the registered email. The token must be bound to the specific account and recovery purpose, not serve as universal proof for any sensitive action.

Test matrix designed for the example:

| Case | Test Input | Outcome to Observe |
|---|---|---|
| Normal recovery | Valid token for A | A sets a new password per workflow |
| Wrong account | Token A, request targeting B | B's password is not changed |
| Replay | Already-consumed token | Password is not changed a second time |
| Expired | Token past valid window | Request is rejected |
| Concurrency | Two simultaneous uses of the same token | No two successful consumptions |
| Request spam | Flood requests for A | Abuse controls apply without locking A out solely from unverified requests |
| Link host tampering | Input attempting to alter link host | Link is not sent pointing to a requester-chosen domain |

Also check post-change notifications and active-session handling policies. Do not automatically log users in just because they set a new password if the design requires returning to the standard sign-in flow. [OWASP Forgot Password Cheat Sheet — User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

For SSO accounts, determine whether Atlas actually owns a password. If the IdP owns passwords, Atlas's recovery button must not inadvertently create a local password that becomes a backdoor bypassing enterprise policy.

## 8. Sessions, Re-Authentication, and Sensitive Actions

### 8.1. Maintaining Continuous Authentication Boundaries

Successful sign-in converts initial identity proof into a session used for subsequent requests. Therefore, cookie design and session lifecycles are part of authentication security, not mere UI details.

For cookie sessions, configure `Secure`, `HttpOnly`, and a `SameSite` policy fitting the application flow; regenerate session IDs upon privilege state changes, and enforce server-side expiration and termination. `SameSite` does not replace full CSRF protections. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

For Atlas with federated sign-in, test actual SSO callbacks before locking in cookie policies. A policy strict on paper that breaks callback flows can tempt operations into opening an uncontrolled exception.

Test cases should include reusing session IDs before login, after logout, after privilege elevation, and across different nodes. If a session store or cache has propagation lag, expectations must be stated in a clear validity contract.

### 8.2. Re-Authentication Does Not Grant Extra Permissions

In Atlas, changing recovery email, changing MFA, and granting privileges are three actions requiring checks on authentication recency and method. Users can be required to re-verify with a bound authenticator rather than trusting an old session cookie.

Yet re-proving identity does not automatically grant administrative permissions. The server must still verify the user is authorized to perform the action on the target resource and tenant.

A useful test case is using an ordinary employee account that just authenticated very recently to call an admin-only API. If the request succeeds just because "MFA just succeeded," the system has confused assurance with authorization.

## 9. SSO Does Not Eliminate Verification Responsibilities

OIDC is an identity layer atop OAuth 2.0. Applications consuming authentication results must validate the ID Token per the protocol, including issuer, audience, signature, expiration, and nonce constraints where applicable. The `iss` and `sub` pair provides identity context; email is not a stable identifier key for automatically merging accounts. [OpenID Connect Core 1.0 — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation), [Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

In Atlas, the team must specify which IdPs each tenant is allowed to trust and how external identities map to internal accounts. Never use an arbitrary client-supplied issuer or tenant as the sole basis for granting access.

Evaluation scenarios:

1. An ID Token from another client is sent to Atlas.
2. A token from an IdP not in the tenant's trust configuration.
3. Two IdPs issue the same `sub` value belonging to two different identities.
4. An email matching an existing account is used to request linking.
5. An unlinked identity is reused to sign in.

Applications should have deliberate identity-linking workflows: verify the current account and the identity being added, bind the transaction to the right session, then store the link. Callback protection details must follow the libraries and protocols used rather than stitching together fragmented code snippets.

If SAML or client certificates are used, dedicated verification suites are needed for those mechanisms. One method passing tests does not prove a fallback method passes as well.

## 10. From Recommendations to Assurance Documentation

### 10.1. Every Conclusion Needs a Source, Scope, and Evidence

An Atlas control record can be structured as follows:

```yaml
control:
  id: ATLAS-AUTH-07
  objective: Prevent account takeover via MFA factor replacement from a stolen session
  source:
    document: OWASP Multifactor Authentication Cheat Sheet
    section: Changing MFA Factors
  scope:
    - local-account-mfa-change
    - tenant-admin-mfa-change
  owner: identity-platform-team
  implementation:
    component: factor-management-api
    policyVersion: atlas-auth-policy-v3
  evidence:
    - test: cookie-only-factor-replacement-is-denied
    - test: bound-factor-reauthentication-allows-valid-change
    - observation: factor-change-notification-is-delivered
  conclusion: pending-review
```

IDs and test names are illustrative. The `pending-review` field is a reminder that having an implementation or test names does not mean it has been evaluated. When concluding, link to actual test runs and the version under review.

For controls enforced by the IdP, evidence may include policy exports, tenant settings, and live sign-in tests. The application still needs evidence that it has no local paths bypassing that policy.

If exceptions exist, document the risk, scope, approver, compensating controls, and review date. A note saying "legacy so skip" does not help reviewers understand the consequences.

### 10.2. Logs for Detection and Investigation

The OWASP Logging Cheat Sheet guides selecting events for security and operational goals, protecting logged data, and avoiding turning logs into secret leaks. For authentication, correlate events, subjects, outcomes, and appropriate context. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Example Atlas event:

```json
{
  "event": "authentication.factor_change.denied",
  "accountRef": "internal-account-reference",
  "tenantRef": "tenant-test-4",
  "reason": "REAUTHENTICATION_REQUIRED",
  "policyVersion": "atlas-auth-policy-v3",
  "requestId": "req-example-73"
}
```

Internal reason codes aid investigation without needing to appear in public responses. Never log passwords, OTPs, recovery codes, session cookies, or full tokens. Read permissions and log retention must also match purpose and sensitivity.

Verify alerts through controlled drills. Having records in a logging system is insufficient to prove operations can detect, respond, and recover during an incident.

## 11. Capstone Exercise

For Atlas, pick two primary authentication paths and one recovery path to complete this exercise:

1. Diagram the states from unauthenticated to full session and list APIs permitted in each state.
2. Select applicable controls from the Authentication Cheat Sheet and linked specialized cheat sheets.
3. Explicitly list what the IdP is responsible for and what the application must enforce.
4. For each control, write one denied test case and one valid accepted case.
5. Add bypass cases: legacy APIs, alternate callbacks, other nodes, or support recovery.
6. Collect results under the same configuration version, redact secrets, and state verification boundaries.
7. Record remaining bugs or exceptions with assigned owners.

Example verifiable conclusion: "In the tested deployment, the MFA change endpoint rejects sessions lacking re-authentication; the valid flow succeeds and sends a notification. MFA changes via support were not verified." This conclusion is far more useful than an unscoped "OWASP compliant" label.

When applying this lesson later, consult online source versions and record the verification date. Thresholds, methods, and constraints should be managed as versioned design decisions so library or policy changes do not turn old evidence into false assurance for a new system.
