# MFA Test: Testing Multi-Factor Authentication Across the Full Lifecycle

## 1. The Goal Is More Than Entering One Valid Code

An MFA test verifies that the multi-factor authentication process is enforced according to policy: the right subject, right factor, right transaction, and right timing.

A single case of entering a password followed by a valid code only tests one happy path. It does not prove the application blocks access while MFA is incomplete, prevents reuse of an already used code, or ensures losing a factor does not become an MFA bypass path.

In an IAM system, the entire lifecycle must be tested: factor enrollment, usage, expiration, replacement, revocation, recovery, and enforcement of the result within the application.

Running example: An Binh requires MFA when employees log into the contract portal and requires fresher authentication before certain sensitive operations. The development team must test both the identity system and how the application interprets authentication results.

This lesson explains how to design a test suite. All scenarios, state names, and sample data are illustrative, not test instructions against a live system.

## 2. Defining What MFA Means in the Flow Under Test

MFA involves distinct factor categories—such as something you know, something you have, or a characteristic of the subject—used within an appropriate mechanism. Two screens or two memorized secrets do not automatically constitute two distinct factors.

Nor should you assume using a single device provides only one factor. An authenticator can combine possession with an appropriate activation step. What needs testing is the actual mechanism and evidence, not the number of UI pages.

Before writing tests, specify:

| Topic | Example Questions |
| --- | --- |
| Supported methods | Which TOTP, push, or public-key mechanisms are deployed? |
| MFA trigger conditions | Every login or only specified flows? |
| Sensitive action requirements | Is a different method or freshness required? |
| Factor state | Enrolling, active, suspended, or revoked? |
| Recovery flow | By what mechanism is a lost factor handled? |
| Exceptions | What are their scope, duration, and audit requirements? |
| Completion milestone | When does the server consider the session to have met auth requirements? |

Do not base test expectations on arbitrary values. Challenge lifetimes, time acceptance windows, attempt limits, and device-remembering conditions must come from the system design or policy.

If expectations are not yet defined, clarify requirements first. Do not adjust tests merely to match whatever behavior the current implementation happens to have.

## 3. Modeling Authentication States

An illustrative flow:

~~~mermaid
flowchart TD
    A[Unauthenticated] --> B[First factor passed]
    B --> C[Pending MFA]
    C -->|Valid evidence| D[MFA satisfied per policy]
    C -->|Wrong or rejected| E[Not completed]
    C -->|Expired or cancelled| F[Challenge terminated]
    D --> G[Establish or elevate session state]
~~~

Real flows can differ, especially when using a multi-factor authenticator in a single step. Regardless of presentation, the server must still know which conditions have been satisfied.

The key check is that an intermediate state does not carry privileges equivalent to a completed state.

For example, the server may issue a cookie or reference ID for a pending-MFA transaction. The existence of the cookie is not a bug; the bug occurs if that cookie grants access to functions requiring complete authentication.

Verification cases should include:

- Calling a protected resource before starting authentication.
- Calling after the first factor succeeds but before MFA is completed.
- Calling after the challenge expires or is cancelled.
- Calling after MFA succeeds.
- Switching accounts or context between steps.
- Resubmitting the result of a completed transaction.

Do not merely check whether the next page appears. Test actual access capabilities and server-side state.

## 4. Layering Tests to Know What You Are Proving

| Test Layer | Focus | Limitations |
| --- | --- | --- |
| Unit test | State rules, lifetimes, and policy conditions | Does not prove integration with providers |
| Integration test | Challenge binding, state persistence, and evidence verification | May bypass real UI or infrastructure |
| Contract test | Semantics of requests, responses, callbacks, and errors | Does not by itself prove all deployment paths |
| End-to-end test | Flows from client across components to the application | Resource-intensive and still requires scope selection |
| Fault and concurrency test | Timeouts, retries, late results, and state races | Requires scenario control for reproducibility |

A mock returning "MFA succeeded" is useful for testing post-authentication branches, but does not prove the real MFA verifier works properly.

Conversely, manual testing solely on a physical device struggles to cover timing edge cases, race conditions, and many lifecycle branches.

A good test suite uses each layer for the right question. Clearly document which components are simulated and which are genuinely under test.

Do not claim OTP replay protection is tested if tests replace the entire verifier with a stub function returning pass or fail based on a flag.

## 5. Building a Risk-Based Test Matrix

You can combine dimensions such as subject, method, account state, factor state, and action.

An illustrative minimal matrix:

| Scenario | Primary Expectation |
| --- | --- |
| Right account, active factor, valid evidence | Completes strictly according to policy |
| Wrong evidence | Does not elevate authentication state |
| Expired evidence | Cannot be used to complete a new transaction |
| Evidence from another account | Does not authenticate the wrong subject |
| Challenge from another transaction | Does not bind result to an unrelated session |
| Revoked factor | No longer accepted past the defined effective point |
| Suspended account | Does not grant access just because MFA factor is valid |
| Policy requires a different method | Does not silently downgrade requirement |
| Flow exceeds attempt limit | Enforces control according to policy |
| Provider encounters error | Does not mark MFA as passed by default |

For each supported method, test the success path to confirm the feature remains usable. A suite containing only rejection cases can miss a system blocking all users.

Also test high-impact roles and flows. Policies for administrative accounts or sensitive operations may differ from standard flows.

## 6. Testing Factor Enrollment

Enrollment is when the system binds a factor to an account. If this step is flawed, subsequent authentications might verify the factor accurately while belonging to the wrong person in control.

Cases to consider:

- Can someone who has not met enrollment prerequisites call the enrollment API?
- Is the enrollment session bound to the right account?
- Is an unconfirmed factor treated as active?
- Can confirmation data from another session complete enrollment?
- What state does a cancelled or expired enrollment leave behind?
- Do retries create multiple unexpected factors?
- Does listing factors expose secrets?

For TOTP, the seed or QR data used for setup is a secret. The test suite must verify that access flows and logs do not leak this data beyond its necessary scope.

Do not mark a factor active simply because the UI displayed a QR code. Completion evidence matching the chosen enrollment mechanism is required.

If the system allows enrolling the first factor and adding supplementary factors under different conditions, separate the test cases. An exception on the initial step should not automatically apply to all subsequent modifications.

## 7. Testing OTPs, Time Windows, and Attempt Limits

For OTPs, test both value verification and usage lifecycle.

NIST SP 800-63B states the requirement to accept an OTP only once during its validity period, and describes time windows and attempt controls for corresponding mechanisms. Appropriate requirements from this can ground system criteria. [NIST SP 800-63B, Single-Factor OTP Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#single-factor-otp-verifiers)

Essential case groups:

| Case Group | What to Confirm |
| --- | --- |
| Value | Valid code, wrong code, and malformed input handled per design |
| Timing | Before, inside, and past acceptance boundaries |
| Reuse | Used evidence does not produce additional authentication events |
| Binding | Code bound to the right subject and flow |
| Attempt limits | Multiple failures managed within the right scope |
| Resend or regenerate | Old and new behavior matches policy without expanding guessing attempts |

Do not treat the UI countdown timer as the source determining whether a code is valid. The server is responsible for enforcing acceptance conditions.

For TOTP, time-step transitions and application challenge expiration can be two distinct conditions. Tests must clarify which condition they are checking.

When time leeway exists, test right at the inner and outer edges of the defined window. Do not alter the clock of a shared machine for tests; use time-control capabilities within the test environment.

For mechanisms sending a new code, check the behavior of the prior code per design. Do not assume all methods share the same challenge-replacement rules, especially without conflating TOTP with server-issued codes over another channel.

Attempt limits must also be tested across session switches, resend requests, or parallel requests. Counting errors only on the client does not prove server-side controls are effective.

## 8. Testing Push and Asynchronous Responses

A push flow has at least two sides: the session requesting authentication and the factor receiving the approval prompt.

Cases should include:

- Approving the right pending request.
- Denying the request.
- User not responding until expiration.
- Response arriving after the transaction was cancelled.
- Duplicate or out-of-order responses.
- Result belonging to a different subject, factor, or challenge.
- Notification delivery failures or callback reception errors.

An approval result must bind to the specific transaction. Do not treat "the account just approved some push" as sufficient to complete all pending sessions for that account.

If context is displayed to help the user match the transaction, verify that content matches the server-side transaction. Showing the right UI while the server uses the wrong challenge is still a bug.

Push rate limits should be tested per policy in a controlled environment. Automated tests must not flood personal devices with real notifications.

Callbacks from providers must be validated for origin and validity per the integration contract. A self-declared success callback must not bypass transaction binding conditions.

## 9. Testing Public-Key and WebAuthn When Deployed

Do not assume every public-key mechanism or passkey automatically satisfies the same MFA requirement. Cross-check authenticator capabilities, user verification, and the flow's policy.

If WebAuthn is used, the test suite must cover challenge, origin, RP ID, credential-to-account binding, signature, and applicable user verification requirements for that case. These are parts of the assertion verification procedure in the specification, not merely checking that the browser returned a response. [W3C WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion)

Illustrative cases:

| Scenario | Expectation |
| --- | --- |
| Valid assertion for current challenge | Passes if all other conditions are met |
| Mismatched challenge | Does not complete transaction |
| Invalid origin or RP scope | Rejected outside allowed configuration |
| Credential does not belong to target account | Does not authenticate the wrong subject |
| Policy requires user verification but result fails it | Does not elevate state to required level |
| User cancels operation | Preserves appropriate state; not treated as success |
| Credential revoked in the system | No longer accepted per design |

Virtual devices or authenticators are useful for many automated cases. Appropriate checks on actual supported combinations of devices, browsers, and factors are still needed.

Do not equate a touch gesture confirmation with satisfying all user verification requirements. Expectations must rest on protocol evidence and policy.

## 10. Reuse, Retries, and Concurrency Handling

Critical bugs may surface only when two requests inspect the same state before that state is updated.

For example, two requests send the same evidence to the same challenge nearly simultaneously. If both observe an "unused" state, the system might produce two unexpected completions.

Tests must observe business side effects, not just HTTP codes:

- How many times did the challenge transition to completed?
- How many new sessions or authentication outcomes were created?
- Was the evidence consumed properly?
- What does the audit log show?
- How are retries after lost responses handled?

A system may return an existing result for a valid idempotent retry by design. Thus, two identical responses do not automatically prove two new authentications occurred.

An illustrative case:

~~~yaml
testId: MFA-REPLAY-01
preconditions:
  - Synthetic account has an active factor
  - A pending challenge exists
  - Valid OTP evidence is available in the test environment
steps:
  - Complete the challenge with valid evidence
  - Resubmit the same evidence for the completed transaction
expected:
  - No new authentication event arises from reuse
  - No extra sessions generated beyond defined retry behavior
  - State and processing events can be reconciled
~~~

For OTPs, test replay prevention at the scope of the verifier itself, rather than merely storing a flag on one screen or local challenge.

If the same account has multiple concurrent transactions, a result in one transaction must not automatically satisfy MFA for other transactions, unless such authentication-state reuse is explicitly designed and scoped.

## 11. Testing Sessions, Step-Up, and Remembered Devices

MFA results must be consumed properly by the application. An identity provider validating properly while the application misreads the result can still introduce a vulnerability.

Cases to consider include:

| Scenario | What to Check |
| --- | --- |
| First factor only | Lacks privileges of a completed session |
| Client self-sends MFA-passed flag | Does not alter trusted server-side state |
| Pre-existing session | Does not elevate automatically without meeting conditions |
| Action requiring fresher auth | Verifies freshness and method per policy |
| MFA complete but lacks business permission | Still checked by authorization |
| Subject or tenant change | Does not reuse out-of-scope context |
| Remembered device | Effective only within defined scope |
| Revoking remembered state | Takes effect per published mechanism and timeline |

Remembering a device is no reason to skip all checks for every action. A standard login flow and an administrative action can have different requirements.

Do not test only the "trust this device" button. Inspect server-managed values, lifetimes, scope, revocability, and behavior on other devices or accounts.

After logout or session revocation, check what is permitted to continue per design. Do not assume deleting cookies in one browser terminates all sessions or tokens everywhere.

## 12. Factor Replacement, Disabling MFA, and Account Recovery

These paths can change who controls an account. They should receive no less testing simply because they are not on the main login screen.

OWASP emphasizes protecting factor changes rather than relying solely on an active session, and providing appropriate notifications upon changes. These points help define test cases for factor management flows. [OWASP MFA Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

Case groups:

- Does renaming a factor differ from adding or replacing a factor?
- Does adding a new factor require appropriate preconditions?
- Which flow requires re-authentication when replacing a factor?
- Is revoking an old factor enforced at the verification point?
- Is disabling MFA restricted per account policy?
- Does losing all factors route through the dedicated recovery path?
- What permissions and evidence does support staff have when handling requests?
- Does the user receive required notifications?

If recovery codes are used, test single-use enforcement, account scoping, and behavior when issuing replacement code sets per design. Recovery codes are secrets, not convenient data to print in test reports.

Recovery flows must be tested to ensure they do not accidentally create a weaker path undermining the MFA requirement. Do not treat knowing an email, phone number, or public profile information as sufficient evidence merely because it is a support request.

Modification operations can also have intermediate states. If adding a new factor fails, verify whether the previously active factor remains usable and whether any temporary data must be cleaned up.

## 13. Testing Dependency Failures and Timing Conditions

Dependencies can fail at different points: before sending a challenge, after sending but before receiving a response, or after verification but before the application receives the result.

Useful cases:

| Simulated Failure in Test Environment | Expected Outcome to Reconcile |
| --- | --- |
| Code delivery service unavailable | Does not consider code sent or MFA passed |
| Verifier times out | Does not accept evidence by default |
| Late callback | Does not resurrect a terminated transaction contrary to policy |
| Persisting success state fails | Does not create an uncontrolled half-complete state |
| Response lost after completion | Retry does not produce duplicate side effects |
| Test clock crosses boundary | Outcome matches time window and leeway |
| Policy changes while pending | Behavior follows defined transition rules |

Distinguish user rejections from technical failures. Categorization aids operations, but neither may grant access automatically.

If fallback methods are supported, only authorized methods and conditions may be used. Do not silently downgrade requirements when a provider fails.

Using controllable clocks, simulated callbacks, and targeted fault injection keeps tests repeatable. Avoid depending on long sleep intervals or real providers coincidentally suffering outages.

## 14. Test Data, Secrets, and CI

MFA test suites require secrets to execute valid cases, but must keep them confined to the test scope.

Organize:

- Dedicated synthetic accounts and test tenants.
- Factors and credentials never shared with real users.
- Sandbox or mocked notification channels where appropriate.
- Clear configuration separating real and simulated components.
- Resettable time, state, and data.
- Cleanup rules for data generated in each run.
- Test execution permissions suited to the environment.

Do not put TOTP seeds, recovery codes, access tokens, or QR data into CI logs, failure screenshots, or broadly shared reports.

An MFA bypass mechanism for testing may help test unrelated features, but cannot serve as evidence that the real verifier passes. Also enforce controls so test configurations never become active outside their intended scope.

For tests requiring real SMS or push delivery, limit scope and frequency to the test environment. Test suites must not generate mass notifications or impact real accounts.

When running in parallel, each case needs sufficiently independent data. One test consuming a code or revoking a factor can break another test if they share the same state.

## 15. Evidence and Test Suite Completion Criteria

A useful test report should state:

| Item | Example |
| --- | --- |
| Deployment and policy version | Know which system version was tested |
| Method and flow | Do not lump all MFA types under one label |
| Initial conditions | What states the account and factor were in |
| Action | Which request or step was executed |
| Expectation | Which states and permissions should or should not be reached |
| Observation | Actual response, state, and side effects |
| Limitations | Which components were mocked or uncovered |
| Outcome | Pass, fail, or inconclusive |

Do not record secrets as evidence. You can use test case references, redacted events, and synthetic state snapshots.

Test count or pass rate alone does not prove MFA is adequately protected. Verify whether critical flows—recovery, factor replacement, direct APIs, and evidence reuse—have been covered.

At An Binh, a suite that only tested browser TOTP entry would be expanded to cover pending-MFA states at the API layer, concurrent challenges, factor replacement, and post-authentication session permissions. Afterward, every fixed bug gets a regression test at the appropriate layer.

An MFA test is valuable when it proves both sides: users meeting requirements can complete their work, while invalid input, missing state, dependency errors, and factor-modification paths do not grant privileges outside policy.
