# Authentication Test

## 1. What Does Authentication Testing Need to Prove?

An **authentication test** verifies whether a system correctly identifies a subject from valid authentication evidence and rejects establishing an identity when the evidence does not meet requirements. A subject can be a user, administrator, application, or workload.

A login form redirecting to a home page is not enough to conclude that authentication is correct. Testing also needs to verify which account was established, which authentication factors were completed, which session or token was created, and whether direct access paths are protected.

For example, an application requires a password and an OTP. After entering the correct password, the user is taken to the OTP screen. If the API already treats the intermediate session as a fully authenticated session, the user can access data without completing the second step. A test case of "entering a valid password and OTP logs in successfully" will not detect this bug on its own.

The goal of the test suite is to verify acceptance and rejection conditions according to the published authentication contract, across normal flows, error flows, and critical state transitions.

## 2. Distinguishing Authentication from Authorization and Session Management

| Scope | Core Question | Example Test |
|---|---|---|
| Authentication | Does the system have sufficient evidence to identify this subject? | A wrong password does not create a fully authenticated session |
| Authorization | Is the identified subject allowed to perform this action? | A valid user cannot read invoices belonging to another tenant |
| Session management | How is authentication state maintained and terminated? | An old session ID is handled properly after login or logout |
| Identity lifecycle | How do account state and credentials change? | A disabled account cannot establish a new login |

These scopes overlap but do not replace one another. Logging into the right account does not prove every API enforces authorization properly. Conversely, an API returning an access error does not prove it validated credentials properly; the request may have been blocked at an unrelated step.

When planning tests, explicitly record which component is under test. Testing a password service differs from testing an OIDC client receiving results from an IdP, or a resource server validating an access token. An application test suite does not by itself prove that the entire authentication mechanism inside an external identity provider works properly.

## 3. Defining the Contract and States Before Writing Test Cases

### 3.1. Details to Lock Down

The authentication contract should clarify supported methods, applicable account groups, account states permitted to log in, MFA or step-up authentication requirements, and credential types accepted at each endpoint.

For tokens or assertions, you need to know the issuer, audience, token type, key source, allowed algorithms, and time policy. For sessions, you need to know which states represent unauthenticated, challenge in progress, and fully authenticated per the application's requirements.

Retry thresholds, throttling, lockout, and allowed clock skew must come from actual configuration or requirements. Do not pick an arbitrary common number and treat every system using a different number as buggy.

### 3.2. Testing State Transitions, Not Just Individual Screens

A simple model for a flow with MFA:

```text
Unauthenticated
    → first authentication factor satisfies requirements
    → waiting for MFA completion
    → MFA satisfies requirements and challenge is still valid
    → fully authenticated session per contract
    → session expires or is terminated per system mechanism
```

In the pending-MFA state, the system may create an intermediate cookie or session to manage the challenge. What must be tested is that this state is not permitted to access resources as a completed session—not forbidding every session before the final step.

Test cases must examine what happens when skipping a step, reusing a completed challenge, transferring a challenge between two accounts, or calling protected endpoints directly. The fact that the UI does not render a continue button does not prove the backend checks state.

## 4. Designing Test Data and Test Conditions

### 4.1. Purpose-Built Fixture Accounts

Prepare independent test accounts, such as an active account, a disabled account, a locked account, an MFA-enrolled account, and an account that has not completed policy-required setup. Each case needs to know its input state and how to restore data to that state.

Avoid letting multiple tests share a single account and interfere with each other's failure counters, challenges, or sessions. A lockout case can cause a valid login case to fail for reasons unrelated to its objective. Isolate fixtures or provide an appropriate reset mechanism in the test environment.

Use synthetic data and test credentials. Cases that increment failure counters or lock accounts should run against accounts dedicated for that purpose, within an authorized environment and scope. OWASP WSTG also notes the need for accounts that can be acceptably locked when evaluating lockout mechanisms. [OWASP WSTG — Testing for Weak Lock Out Mechanism](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/04-Authentication_Testing/03-Testing_for_Weak_Lock_Out_Mechanism).

### 4.2. Controlling Time and Dependencies

Tests involving tokens, OTPs, or sessions should have a way to control the clock or generate data with explicit timestamps. Do not rely on arbitrarily waiting for a token to expire or running near a hard-to-reproduce time boundary.

When the system allows clock skew, test both the accepted range and the range strictly beyond the allowed tolerance. A token only one second past `exp` might not be rejected if the validator is configured with a larger leeway; tests must reflect that exact contract.

For an external IdP or key source, stubs can be used in certain test layers to produce errors and timestamps deterministically. However, document clearly what the stub replaces; a test running against a mock IdP does not prove that the real IdP's configuration is correct.

## 5. Foundational Test Case Matrix

| Category | Input Conditions | Expected Results to Verify |
|---|---|---|
| Success | Valid credentials, valid account, and all required steps completed | Establishes the correct subject and authentication state per contract |
| Wrong credential | Valid username but wrong password | Does not create a fully authenticated session or new successful credential |
| Non-existent account | Identifier does not exist in the namespace under test | Rejected; external response does not disclose unnecessary information |
| Missing or malformed data | Missing required field, empty string, or invalid credential format | Controlled rejection without skipping checks or causing unhandled errors |
| Disallowed account | Account is disabled or locked per policy | Does not establish a new login with credentials even if previously valid |
| Incomplete MFA | First factor succeeds but required challenge is not completed | Intermediate state cannot be used as a full login |
| Invalid challenge | Wrong OTP, expired challenge, or challenge reused contrary to contract | Rejected and does not complete authentication for the wrong account or session |
| Tampered evidence | Token or assertion modified without valid cryptographic protection | Claims from that evidence are not trusted |
| Wrong token scope | Token valid in some respects but wrong issuer, audience, or type | Rejected at a component that must only accept the corresponding evidence type |
| Invalid time | Token expired beyond leeway, or not yet valid for use | Not accepted before or after limits defined by the contract |
| Alternate access path | Direct call to API or backend endpoint behind proxy without valid evidence | Does not reach protected action simply by bypassing the UI |
| Dependency failure | IdP, verification service, or key source unresponsive when needed for new auth | Does not establish identity without evidence; follows defined failure behavior |

The matrix must be tailored to the methods the system actually supports. Do not apply password test cases to an endpoint that only accepts certificates, or require OTP for every flow when policy does not specify it.

## 6. Testing by Authentication Method

### 6.1. Username and Password

Beyond valid and invalid cases, test account namespaces, missing input handling, disabled states, throttling, and configured lockout. There must be no fallback path that bypasses password verification when a dependency fails or when a request field carries a special value.

Responses for non-existent accounts and wrong passwords must be evaluated against the anti-account-enumeration policy. Check response body, status, redirects, and observable behavior. For response timing, use an appropriate measurement methodology and sample size; a single fast or slow measurement is insufficient to conclude a side channel exists.

A failed attempt may emit an audit event or increment an anti-abuse counter. Therefore, the right assertion is not "nothing changed at all", but "no successful authentication state or unintended protected business side effect was created."

### 6.2. MFA, Passkeys, and Challenges

For MFA, verify that challenges are bound to the right account, session, and purpose; the second factor must not complete a different session simply because the code is still valid. Expiration, incorrect input, and reuse cases must reflect the deployed mechanism.

Do not mechanically apply anti-replay rules to every artifact type. An OTP or authorization code has different semantics from an access token, which is normally presented across many requests while valid. Tests must verify reuse rules for the specific evidence type, rather than treating every token reuse as an attack to block.

For WebAuthn or passkeys, the test suite must cover challenge, origin, RP ID, and configured user verification requirements. Simply mocking a function to return `true` does not test authenticator assertion verification. Use testing tools or libraries compatible with the actual mechanism rather than building a simplified cryptographic verifier to replace the real implementation.

### 6.3. Tokens, Assertions, and Federated Login

For JWTs, isolate checked properties so you know what each test case actually evaluates. A token with both an invalid signature and a wrong audience will be rejected, but that outcome does not prove the validator checks audience.

Construct fixture tokens so that all other conditions remain valid in a given case, then vary only the target condition. For example, an invalid-audience case uses a token with valid cryptographic protection in the test environment that is intended for a different API. A tampered-payload case uses modified data without a valid new signature.

RFC 8725 addresses algorithm control, issuer and audience verification, and separation rules to prevent JWT type confusion. These principles form the basis for building distinct acceptance and rejection cases rather than merely checking that a token parses as JSON. [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).

In an OIDC client, also test binding results to the initiated login transaction. Verify `state` according to the application's transaction protection mechanism, and verify `nonce` when used or required by the flow. For Authorization Code Flow with PKCE, include cases for mismatched code verifiers and reused codes per the authorization server's contract.

ID token cases must follow OIDC requirements rather than substituting rules from an arbitrary access token. Verifying issuer, audience, lifetime, and flow-specific conditions is part of validating the authentication result. [OpenID Connect Core 1.0 — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

### 6.4. Workload Identities

For APIs accepting application credentials or workload certificates, include cases for valid credentials for the right subject, invalid credentials, expired credentials, untrusted issuers, or credentials not intended for the endpoint's purpose.

If mTLS is used, tests must pass through the component that actually verifies the certificate or test the context-propagation contract from that component. Sending a self-declared service name header is not equivalent to a certificate-authenticated connection.

Successful workload authentication still requires a separate authorization test suite. A valid service principal is not automatically permitted to perform every business operation.

## 7. Choosing Test Layers and Understanding Mock Limitations

| Layer | Suitable for Testing | What Is Not Proven by This Layer Alone |
|---|---|---|
| Unit | State transition logic, policy selection, error handling, and component time boundaries | Filter configuration, IdP connectivity, or application-wide cryptographic verification |
| Integration | Real validators, security middleware, test key sources, session stores, and audit sinks | Full deployment configuration or production IdP behavior |
| End-to-end | Client–IdP–application flows, callbacks, cookies, and resource access via real test entrypoints | Every policy variant and error scenario without corresponding cases |

A controller test using a fake principal can test post-authentication behavior, but does not verify whether a request actually passed through real authentication. Likewise, injecting a user into the test security context does not prove token signatures, issuers, or audiences are verified.

In integration tests, dedicated test keys and issuers can be used while still running the real validator and security chain. Failure cases should alter the target fixture or dependency response rather than disabling all security checks to let requests through.

In end-to-end tests, also check direct invocation paths. OWASP WSTG points out that protecting only the login page can be bypassed when backend pages or services do not enforce authentication. [OWASP WSTG — Testing for Bypassing Authentication Schema](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/04-Authentication_Testing/04-Testing_for_Bypassing_Authentication_Schema).

## 8. What Outcomes Should a Complete Test Case Observe?

### 8.1. Specification for an Incomplete MFA Case

The example below is an illustrative specification within this documentation, not the schema of a specific testing tool:

```yaml
testId: AUTH-MFA-PENDING-001
purpose: Do not treat a pending-MFA session as a fully authenticated session
given:
  accountState: ACTIVE
  authenticationPolicy: PASSWORD_AND_OTP
  firstFactor: PASSED
  challengeState: PENDING
when:
  action: Call an API directly that requires completed authentication
then:
  protectedActionExecuted: false
  fullAuthenticationEstablished: false
  authenticationState: PENDING_MFA
  response: Follows rejection contract or prompts challenge completion
  audit:
    containsEnoughContext: true
    containsPasswordOrOtpOrRawToken: false
```

This case checks more than a UI message. It must confirm that the protected action was not executed and the intermediate session was not unexpectedly elevated to a full state.

### 8.2. Assertions Should Reflect the Contract

On success, verify the right subject, relevant namespace or tenant, authentication completion level, session or credential type created, and ability to access authenticated endpoints. Having a new cookie is insufficient if that cookie only serves an intermediate transaction.

On failure, verify no new successful identity is established, no successful credential is returned, and no protected action executes. Also verify that audit logs, counters, or challenges update per policy without recording secrets in test evidence.

HTTP status codes must be interpreted according to the endpoint type. An API may use `401` for unauthenticated requests, whereas a login page may return HTML with status `200` and an error message or issue a redirect. Do not conclude success solely from a `2xx` response, nor finalize a test based purely on an error code while ignoring server-side state.

Insufficient permissions after authentication is a separate case. When debugging, identify which step rejected the request to avoid mistaking a `403` from a business policy as proof that the validator verified a specific claim.

## 9. Making the Test Suite Reproducible and Useful for Regression

### 9.1. Independent Input Conditions per Case

Reset or isolate sessions, challenges, counters, and accounts per test as needed. Do not rely on the implicit execution order of a suite to assume an account is already unlocked or an OTP has not been consumed.

Time-bounded operations require a controlled clock and acceptance window. When running in parallel, avoid sharing fixtures that cause contention. For rate-limiting tests, request counts and intervals must tie to the chosen test policy rather than an unbounded loop.

### 9.2. Knowing Which Verification Path Actually Ran

A rejection case might pass because a formatting error occurred before the check under test. Therefore, design inputs to reach the target check or capture appropriate technical evidence in the test environment. Do not require verbose error messages on public interfaces just to make tests easier to write; use controlled audit logs or internal instrumentation instead.

When changing authentication libraries, issuer configurations, key rotation, MFA policies, or gateway context propagation, re-run the affected cases. A single "valid login still works" test is insufficient to catch a new configuration accidentally accepting additional unexpected issuers or token types.

### 9.3. Reporting Results with Explicit Scope

Reports should include the case ID, requirement tested, test layer, configuration version, input conditions, expected result, actual observation, and evidence scrubbed of credentials or sensitive data.

Distinguish between `PASS`, `FAIL`, not applicable, and not run. An authentication method absent from the system is not a passing test; a case that could not run due to a missing dependency does not count as proving the requirement.

Test count or code coverage percentage alone does not represent authentication risk coverage. Cross-reference against the matrix of methods, states, access paths, and critical rejection rules. Findings must trace back to the contract or a specific security behavior.

## 10. Check Your Understanding

**Is a successful login with a valid password enough to confirm MFA cannot be bypassed?**

No. You must verify the state prior to completing MFA and directly call resources requiring full authentication.

**Does rejecting a token with both an invalid signature and a wrong audience prove audience is checked?**

Not yet. The token may have been rejected solely due to the signature. To evaluate audience, use an appropriate fixture so other checks do not mask the target condition.

**Is a test that pre-populates a principal in the security context a token authentication test?**

No. It can help test post-authentication behavior, but typically bypasses credential handling and real token verification.

**Must every access token reused on a second request be blocked to prevent replay?**

No. It depends on the semantics of the token type and mechanism in use. Access tokens are normally used across multiple requests while valid; authorization codes or OTPs have different rules.

**What must a valuable authentication test demonstrate?**

That the system establishes the right identity when given sufficient evidence, maintains intermediate states accurately, and rejects entry paths that do not satisfy the contract. Evidence must be observable in both responses and server-side state and actions, with the test scope clearly stated.
