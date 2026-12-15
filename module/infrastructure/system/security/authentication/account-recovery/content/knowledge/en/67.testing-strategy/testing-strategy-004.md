# Recovery browser tests

## 1. Purpose of browser testing in account recovery

An account recovery flow can pass API tests and still fail when a user opens an email on a different device, returns to an old tab, or resumes after a network interruption. Browsers hold cookies, navigation history, application storage, and form state; these components determine how users actually cross authentication boundaries.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, recovery browser tests verify recovery journeys for lost passwords, MFA, passkeys, or authentication devices. The test goal is the ability to regain access according to policy while preventing recovery evidence from being used to take over an account.

This lesson focuses on building scenarios, isolating browsers, preparing data, designing assertions, and operating the test suite. Java examples use Playwright for illustration; routes, test IDs, and fixture interfaces represent the sample application's contract and must be mapped to the application under test.

After this lesson, learners can:

- Translate recovery policies into browser journeys with observable outcomes.
- Distinguish UI evidence from server-side evidence.
- Test expired tokens, link reuse, multiple tabs, multiple devices, and old sessions.
- Choose appropriate mock points while preserving end-to-end test value.
- Collect failure evidence without exposing tokens, cookies, or passwords in CI systems.

A reference baseline for the forgot-password branch includes consistent request notices, time-limited single-use tokens, and normal login after password change. These principles are presented in the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). The scenarios below turn them into concrete test contracts and add browser-specific cases.

## 2. Choosing the right test boundary

### 2.1. What can a browser test prove?

A browser test can confirm that the user navigates through the right screens, the browser sends the proper requests, the server returns contract-compliant outcomes, and protected resources are accessible only in permitted states. It also catches bugs that simple API clients struggle to express: cookies missing after redirecting from email, stale tabs retaining expired UI, double-triggered submit buttons, or pages restored from history.

However, a single passing run does not prove tokens have sufficient entropy, database updates are atomic, or every session in every deployment region has been invalidated. Those properties require specialized tests at their corresponding layers. A browser suite should accurately name the evidence it collects.

| Test layer | Appropriate question | What browser tests add |
| --- | --- | --- |
| Unit/domain | Which tokens are allowed, which states allow transitions? | Whether users see the right screens and actions map properly |
| API/integration | How does the server check purpose, account, tenant, lifetime, and permissions? | Whether cookies, navigation, and real forms steer users through the right branch |
| Concurrency | Can two concurrent requests both complete one recovery? | How two tabs or two contexts display outcomes after contention |
| Delivery integration | Are message contents, recipients, and delivery states correct? | Whether the link the user receives opens a complete journey |
| Browser end-to-end | Do real user steps against a real backend succeed per policy? | Full user experience and browser-side authentication boundaries |

For example, seeing a disabled "Complete" button only proves a UI state. To conclude the server rejects expired tokens, the test must observe a request reaching the backend with an expired token and confirm no credential change occurred. If the UI completely blocks that request, server verification assertions must reside in supplementary API/integration tests.

### 2.2. Keep the security core real, control external dependencies

For security end-to-end suites, use a real backend for issuing, verifying, and consuming tokens; credential changes and session checks should also traverse real logic. External email, SMS, or identity verification services can use sandboxes or controlled test adapters.

A test using `route.fulfill()` to mock "recovery succeeded" can only test how the frontend displays that response. It does not confirm the backend updated the password. Keep UI offline-error tests separate from real recovery tests so test names reflect their exact scope.

Not every run needs to traverse real external providers. You can maintain a small provider integration suite in an authorized environment, while regular regression runs use dedicated test mailboxes or SMS sinks.

## 3. Write a behavioral contract before writing click actions

Before each scenario, specify initial state, actions, public outcomes, and permitted side effects. Avoid descriptions like "page works normally" because they fail to define which bugs should fail the test.

Example contract for a sample application:

```text
Branch: Password recovery for a password-only account
Initial state: active account; no recovery currently completing
Request: submit recovery email through public UI
Public response: generic acceptance message
Open link: display form; credentials not yet changed
Valid completion: change password exactly once
Post-completion permissions: require normal login
Completed link: cannot change password a second time
Old sessions: handled per declared policy for this branch
```

This is an illustrative policy, not an assumed configuration of an existing system. Another application might let users choose session revocation in a low-risk branch while enforcing mandatory revocation in a suspected-compromise branch. Tests must reflect that choice directly in their names or inputs.

### 3.1. State model for a recovery attempt

```mermaid
stateDiagram-v2
    [*] --> Requested: Submit request
    Requested --> ProofPending: Accept flow
    ProofPending --> Ready: Verify sufficient evidence
    Ready --> Completed: Commit valid change
    ProofPending --> Expired: Expired
    Ready --> Expired: Expired before commit
    ProofPending --> Cancelled: Cancel flow
    Ready --> Cancelled: Cancel flow
    Completed --> Completed: Replay rejected
    Expired --> Expired: Submit rejected
    Cancelled --> Cancelled: Submit rejected
```

The diagram depicts server-side business states. The frontend may collapse multiple states into the same public message to reduce information leakage. Tests still distinguish internal states via an authorized read-only test observation channel.

If there is a waiting period, add a `DelayPending` state before `Ready`. If manual approval is required, add the corresponding state and a fixture creating the approval decision. Never skip a waiting state just because it makes tests run longer.

### 3.2. Recovery session permissions must be described separately

A cookie used to continue recovery is not automatically a full login session. The contract must specify which states it may read, which actions it may submit, and when it expires.

Test a resource intended only for logged-in users using the recovery context's cookie jar. The expected outcome might be `401` or another rejection code specified for the application. Checking only that the URL is on the login page misses cases where the API still returns private data.

## 4. Designing a repeatable test environment

### 4.1. Browser isolation and server data isolation are two separate things

A clean browser context separates cookies and storage across roles. Playwright supports creating multiple contexts within one browser; when integrating a custom Java test runner, actively create and close contexts aligned with the test lifecycle. See [Playwright Java: Isolation](https://playwright.dev/java/docs/browser-contexts).

A new context does not create a new account, clear server-side tokens, or reset rate-limit counters. Therefore, each test needs its own data namespace, including account, tenant, received mail, recovery attempt, and related counters.

| Component | Recommended isolation unit | Common bug when shared |
| --- | --- | --- |
| Browser context | One role or one device in one test | Session from previous test bypasses login step |
| Account | One test, unless intentionally shared | Password modified mid-test by another test |
| Recovery attempt | One specific journey | Grabbing a link that was already consumed |
| Mailbox/SMS sink | Dedicated run ID and recipient address | Reading another worker's message |
| Backend clock | Dedicated test instance or supported namespace | Expiry test breaks all running tests |
| Rate-limit state | Exact key and scope of test case | Workers inadvertently lock each other out |

For "two devices" tests, create two contexts. Two tabs in the same context suit cookie-sharing scenarios; they do not simulate two independent devices. If testing IP-based policies, two contexts on the same runner machine still share an IP, so corresponding network test infrastructure is needed.

### 4.2. Fixtures are for data setup, not bypassing controls

Fixtures can create test accounts, read messages in a mail sink, set test time, or fetch read-only snapshots. The actions under proof—such as submitting a request and completing recovery—must still go through the UI and real backend.

Never build a public endpoint accepting `skipVerification=true`. A valid test control plane must isolate access permissions, restrict environments, enforce namespace bindings, and have no ability to manipulate real accounts outside its granted scope.

Cleanup must run even when tests fail. Clean up only accounts and messages belonging to the test's namespace; never reset the entire database or rate limiter in a shared environment. If cleanup fails, report it separately so operators see residual data.

### 4.3. Fetching the exact message for the exact request

Never pick "the latest email in the entire mailbox". Use filters combining run ID, recipient, purpose, and request timestamp; if the system has an internal correlation ID, the fixture can use it for matching. Never put account IDs or tokens into public responses just for testing convenience.

The mail sink should support bounded conditional waiting. On timeout, report "no message received for attempt X" with sanitized IDs; never print entire email contents to logs.

Before navigating, validate the link's scheme, origin, and path against a test allowlist. This serves both as an email template assertion and prevents the runner from following a link to the wrong environment. Never rely solely on string `startsWith`, because matching a valid hostname prefix does not guarantee the same origin.

## 5. Priority scenario matrix

Each row in the matrix needs both browser-side outcomes and server-side conditions. The IDs below are suggested case names for traceability, not lesson IDs or metadata to add to YAML.

| ID | Scenario | Browser evidence | Server evidence or constraint |
| --- | --- | --- | --- |
| RB-01 | Request for existing and non-existing email | Consistent message and public response structure | No credential change upon initial request |
| RB-02 | Valid link, single completion | Form opens; outcome shown; new login succeeds | Target account credential changes exactly once |
| RB-03 | Token expires before submit | Expired outcome shown; restart path available | Commit rejected; credentials unchanged |
| RB-04 | Reopen used link in new context | Message indicating unable to proceed | No second credential change |
| RB-05 | Two tabs open the same attempt | Second tab handles stale state sensibly | Only one commit per contract |
| RB-06 | Open link only, do not confirm | No completion outcome displayed | Credentials unchanged, business flow incomplete |
| RB-07 | Refresh, Back, Forward after completion | Old page does not re-execute change | Repeated requests create no new effect |
| RB-08 | Network drop or lost response on submit | Way to determine outcome and continue safely | Do not assume request went unprocessed |
| RB-09 | Link for wrong account, purpose, or tenant | Rejected with safe message | Out-of-scope accounts untouched |
| RB-10 | Recovery context calls private resource | UI does not unlock full permissions | Protected API still rejects |
| RB-11 | Old session after high-risk recovery | Old tab prompted to authenticate when calling server | Old session/refresh token handled per policy |
| RB-12 | Lost MFA or passkey | Traverses appropriate evidence and re-enrollment branch | Verification requirements not lowered via fallback |
| RB-13 | Cooldown or request rate limit | Buttons and notices reflect real state | New context does not bypass account-level control |
| RB-14 | Navigate from email on a different device | No redirect loops or unjustified progress loss | Evidence bound per published design |
| RB-15 | Recovery cancelled while tab is open | Old tab receives unable-to-continue state | No commit after cancellation takes effect |

You do not need to multiply the entire matrix across every browser right away. Prioritize the core set on supported engines, then add navigation, cookie, history, and device cases according to actual risk.

## 6. Assertions require independent outcomes

A strong test typically has three checkpoints: what the user sees, what the server accepts or rejects, and how business state changes. These points must be independent enough to avoid situations where UI and response both report success even though data was never updated.

### 6.1. Positive outcomes

After a successful password change, use a clean context to log in with the new password. For a password-only account in the sample application, the old password must be rejected. If the account still has MFA, logging in with the new password may stop at the next challenge; in that case, verify the right challenge rather than demanding the dashboard appear.

Test snapshots can return `credentialRevision` or state transition counts, but should not return password hashes, plaintext tokens, or unnecessary identifying data. Comparing revisions shows an update happened; logging in via the public path proves the new credential actually works.

### 6.2. Negative outcomes

For invalid tokens, verify the rejection outcome and that the credential revision did not change. Never conclude "secure" just because an error dialog appeared: the backend could have changed the password while the frontend hit a response parsing error.

For asynchronous effects, snapshots must use an appropriately consistent read or a bounded conditional wait. Immediately reading a lagging replica and seeing stale data does not prove no change occurred. When the specification defines a propagation window, state the deadline within which tests must observe the final state.

### 6.3. Synchronizing on meaningful conditions

Wait for a specific response around the submit action, then wait for the expected UI state. Filter responses by method and endpoint; on pages with multiple requests, do not use generic conditions like "any response with status 200". Event-waiting APIs are documented in [Playwright Java: Network](https://playwright.dev/java/docs/network).

Element assertions should use stable locators and auto-retrying mechanisms. [Playwright Java: Assertions](https://playwright.dev/java/docs/test-assertions) describes assertions that retry conditions within a bounded timeout. This does not replace defining the right business completion condition.

Avoid `Thread.sleep(5000)` to wait for emails or page transitions. Fixed delays slow down fast cases while still being too short when CI is overloaded. Nor should you wait for "network idle" as sole proof if the application has telemetry or background connections.

## 7. Java example: testing password change and token expiration

### 7.1. Sample application contract

This example uses JUnit Jupiter and Playwright Java. The test suite is an abstract class so the project supplies a fixture adapter and base URL. It does not assume the repository already contains corresponding endpoints or implementation classes.

Example UI contract:

- `/account-recovery` has test IDs `recovery-email`, `recovery-request-submit`, `recovery-request-status`.
- The link from the mail sink opens a form with `new-password`, `confirm-password`, `recovery-complete-submit`.
- Submitting the form sends `POST /api/account-recovery/complete`; success returns `200`, expired returns `410`.
- Outcomes display `recovery-complete` or `recovery-unavailable` respectively.
- `/login` has `login-email`, `login-password`, `login-submit`, `login-success`, `login-error`.
- `GET /api/private-marker` returns `401` for contexts without a full login session.

The `410` status code, test ID names, and increment-by-one revision are choices of the sample application. For systems returning the same code across multiple invalid token types, adapters and assertions must follow that contract; never add public error details solely so tests can distinguish them easily.

### 7.2. Test class and fixture boundary

```java
import com.microsoft.playwright.Browser;
import com.microsoft.playwright.BrowserContext;
import com.microsoft.playwright.Page;
import com.microsoft.playwright.Playwright;
import com.microsoft.playwright.Response;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.time.Duration;

import static com.microsoft.playwright.assertions.PlaywrightAssertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

abstract class RecoveryBrowserContractTest {
    interface TestAccount {
        String id();
        String email();
        String initialPassword();
    }

    interface RecoveryTicket {
        String url();
    }

    interface RecoveryFixture extends AutoCloseable {
        TestAccount createPasswordOnlyAccount();

        RecoveryTicket awaitMessageFor(
                TestAccount account, Duration timeout);

        long credentialRevision(TestAccount account);

        String newPassword();

        void advanceServerClockPastExpiry(RecoveryTicket ticket);

        @Override
        void close();
    }

    // URL without trailing slash, using HTTPS in the test environment.
    protected abstract String baseUrl();

    // Each call creates an isolated namespace; do not return a shared singleton fixture.
    protected abstract RecoveryFixture openFixture();

    private Playwright playwright;
    private Browser browser;
    private RecoveryFixture fixture;

    @BeforeEach
    void start() {
        fixture = openFixture();
        playwright = Playwright.create();
        browser = playwright.chromium().launch();
    }

    @AfterEach
    void stop() {
        try {
            if (browser != null) browser.close();
        } finally {
            try {
                if (playwright != null) playwright.close();
            } finally {
                if (fixture != null) fixture.close();
            }
        }
    }

    private Page freshPage() {
        BrowserContext context = browser.newContext();
        return context.newPage();
    }

    private RecoveryTicket requestRecovery(TestAccount account) {
        Page page = freshPage();
        page.navigate(baseUrl() + "/account-recovery");
        page.getByTestId("recovery-email").fill(account.email());
        page.getByTestId("recovery-request-submit").click();
        assertThat(page.getByTestId("recovery-request-status"))
                .hasText("If the information matches, instructions will be sent.");

        return fixture.awaitMessageFor(account, Duration.ofSeconds(10));
    }

    private void openRecovery(Page page, RecoveryTicket ticket) {
        URI allowed = URI.create(baseUrl());
        URI received = URI.create(ticket.url());
        assertTrue("https".equals(received.getScheme()),
                "Recovery URL must use HTTPS");
        assertTrue(allowed.getHost() != null
                        && allowed.getHost().equalsIgnoreCase(received.getHost())
                        && effectivePort(allowed) == effectivePort(received)
                        && received.getUserInfo() == null
                        && "/account-recovery/complete".equals(received.getPath()),
                "Recovery URL is outside the test allowlist");
        page.navigate(ticket.url());
    }

    private int effectivePort(URI uri) {
        return uri.getPort() == -1 ? 443 : uri.getPort();
    }

    private Response complete(Page page, String password) {
        page.getByTestId("new-password").fill(password);
        page.getByTestId("confirm-password").fill(password);
        return page.waitForResponse(
                response -> response.url().equals(
                        baseUrl() + "/api/account-recovery/complete")
                        && "POST".equals(response.request().method()),
                () -> page.getByTestId("recovery-complete-submit").click());
    }

    private Page login(TestAccount account, String password) {
        Page page = freshPage();
        page.navigate(baseUrl() + "/login");
        page.getByTestId("login-email").fill(account.email());
        page.getByTestId("login-password").fill(password);
        page.getByTestId("login-submit").click();
        return page;
    }

    @Test
    void completingRecoveryChangesPasswordAndRequiresNormalLogin() {
        TestAccount account = fixture.createPasswordOnlyAccount();
        long before = fixture.credentialRevision(account);
        RecoveryTicket ticket = requestRecovery(account);
        Page recoveryPage = freshPage();

        openRecovery(recoveryPage, ticket);
        assertThat(recoveryPage.getByTestId("new-password")).isVisible();
        assertEquals(before, fixture.credentialRevision(account),
                "Opening a recovery link must not change credentials");

        String replacement = fixture.newPassword();
        Response result = complete(recoveryPage, replacement);
        assertEquals(200, result.status(), "Unexpected completion result");
        assertThat(recoveryPage.getByTestId("recovery-complete")).isVisible();
        assertEquals(before + 1, fixture.credentialRevision(account),
                "Expected one credential update");

        // This APIRequestContext uses the recovery context's cookie jar.
        var privateResponse = recoveryPage.context().request()
                .get(baseUrl() + "/api/private-marker");
        try {
            assertEquals(401, privateResponse.status(),
                    "Recovery must not grant a full login session");
        } finally {
            privateResponse.dispose();
        }

        Page newPasswordLogin = login(account, replacement);
        assertThat(newPasswordLogin.getByTestId("login-success")).isVisible();

        Page oldPasswordLogin = login(account, account.initialPassword());
        assertThat(oldPasswordLogin.getByTestId("login-error")).isVisible();

        Page replay = freshPage();
        openRecovery(replay, ticket);
        assertThat(replay.getByTestId("recovery-unavailable")).isVisible();
        assertEquals(before + 1, fixture.credentialRevision(account),
                "Reopening a used link must not update credentials");
    }

    @Test
    void serverRejectsExpiryBetweenOpeningFormAndSubmitting() {
        TestAccount account = fixture.createPasswordOnlyAccount();
        long before = fixture.credentialRevision(account);
        RecoveryTicket ticket = requestRecovery(account);
        Page recoveryPage = freshPage();

        openRecovery(recoveryPage, ticket);
        assertThat(recoveryPage.getByTestId("new-password")).isVisible();

        // Control the backend clock scoped specifically to this test.
        // Do not alter the OS clock or the clock for all workers.
        fixture.advanceServerClockPastExpiry(ticket);

        Response result = complete(recoveryPage, fixture.newPassword());
        assertEquals(410, result.status(), "Expired recovery was not rejected");
        assertThat(recoveryPage.getByTestId("recovery-unavailable")).isVisible();
        assertEquals(before, fixture.credentialRevision(account),
                "Expired recovery must not change credentials");

        Page unchangedLogin = login(account, account.initialPassword());
        assertThat(unchangedLogin.getByTestId("login-success")).isVisible();
    }
}
```

To use this class, projects need a concrete subclass providing `baseUrl()` and `openFixture()`, JUnit/Playwright dependencies, a browser runtime, and a sample application matching the contract. The code snippet does not set up the environment itself, implement the fixture, or represent a test suite runnable out of the box on any repository.

The fixture adapter must ensure `newPassword()` produces a valid value distinct from the initial password; `credentialRevision()` reads committed state under a consistent contract; and `awaitMessageFor()` selects the right message within the current namespace. Never print objects containing secrets in `toString()` or assertion messages.

The replay case here checks reopening the link after completion. It does not prove that an old commit request, if replayed directly, is always rejected. Supplement this with API tests replaying the request per the system's proof/grant mechanism, or a browser case with two forms opened before commit if you want to test that UI behavior.

The expiration case intentionally opens the form before advancing the backend clock. It assumes the sample page does not automatically close the form immediately when the server clock changes. If the application proactively updates state and prevents submission, keep the corresponding UI assertion and test the server via a separate API case; never alter production UI to force a browser test to send a request.

## 8. Expiration, cooldown, and waiting periods

Recovery involves at least three time sources: the backend clock deciding validity, the JavaScript clock displaying countdowns, and the messaging system's clock. Shifting one source does not mean the other two also change.

Playwright provides a clock for the page environment, affecting browser-side time APIs; documentation describes this scope at [Playwright Java: Clock](https://playwright.dev/java/docs/clock). It does not automatically shift `java.time.Clock` inside a running server service.

Split time tests into clear objectives:

1. **Backend expiry:** issue token, advance test-scoped backend clock past expiry, submit request, and confirm server rejection.
2. **Countdown UI:** control the page clock and confirm notices or buttons change state per expiration data.
3. **Client/server skew:** keep client countdown valid while expiring the backend; UI must handle the new response properly.
4. **Cooldown:** confirm that when the client reopens the page or creates a new context, the server still enforces limits for the right account/attempt.
5. **Cancellable delay:** during the wait, user cancels through an allowed channel; the old form cannot complete afterward.

Pick boundary points matching the precision the system supports. For instance, if the specification is `now < expiresAt`, integration tests check before deadline, at deadline, and after deadline. Browser tests can choose timestamps far enough from the boundary to test a stable journey instead of relying on a few milliseconds of network latency.

If real Redis TTLs are used while the Java clock is mocked, the token store can still expire under a different clock. Fixture design must specify which components are controlled; use dedicated instances or matching test expiry mechanisms to avoid one test having two conflicting concepts of "expired".

## 9. Multiple tabs, multiple devices, and prematurely opened links

### 9.1. Two valid forms coexisting

Open the same attempt in two tabs before completion. The first tab succeeds in changing credentials; the second tab may still hold the form in its DOM. When the user submits in the second tab, the server must return an outcome per the single-use rule, and the UI must guide the user to start over or check status.

Create a two-context variant if you want to separate cookies. Some systems exchange a bearer token for a context-bound recovery grant as soon as the link is opened. In that case, the second open may be rejected upfront. This behavior must be specified rather than assuming every design allows two forms open simultaneously.

If the goal is to test races, two sequential `click()` calls do not create real contention evidence. Use backend concurrency tests with clear synchronization points; browser tests only supplement the experience of both sides after one wins. With Playwright Java, avoid multiple threads manipulating shared Playwright objects without proper coordination; separate runners when parallelism is needed.

### 9.2. Reopening on a different device

A common real-world flow is submitting a request on a desktop computer and opening the email on a phone. Tests must document whether the design allows cross-device handoff or requires an additional linking step. If browser binding exists, messages must explain how to proceed rather than creating a dead-end loop.

Do not reuse the first device's storage state for the second context unless the scenario intentionally tests the same session. Doing so would accidentally erase the very boundary the test aims to check.

### 9.3. Link scanners, refreshes, and history

For credential-changing actions, an automated link scanner opening a URL via GET must not automatically complete the business operation. Tests can simulate a link open prior to the user, then observe whether the user still has a valid way to continue or receives a new link.

Distinguish completing recovery from exchanging a token for a restricted grant. The system might perform a token exchange on navigation to reduce keeping secrets in URLs; tests must explicitly check the impact and recoverability when a scanner or wrong device opens it first.

After success, test refresh, Back, and Forward. An old page may be restored from browser memory and still display prior data. The key outcome is that no new commit occurs and all subsequent requests still undergo current authorization checks. A single back-navigation does not guarantee the browser engine used the back-forward cache; only draw conclusions about specific caching mechanisms when the test has evidence it was used.

## 10. Post-recovery sessions

To test session revocation, create at least two contexts before the recovery event: context A holds a logged-in session, context B performs recovery. After B completes, A must perform an action calling a real private resource. Do not merely check whether the old dashboard is still visible on screen.

For a mandatory-revocation policy branch, you can use the following check sequence:

```text
Given A is logged in and can read a private marker of the test account
And B opens recovery for that same account in an independent context
When B completes recovery belonging to a branch requiring session revocation
Then A calls the private resource again and is rejected within the specified window
And old refresh credentials, if any, do not mint new sessions violating policy
And B receives only subsequent permissions matching current verification state
```

Changing cookies in context B does not by itself prove context A lost access. Conversely, A's cookie still existing does not prove the session remains valid: the server may have revoked it. You must observe authentication results from the server.

If the application uses self-contained access tokens with a remaining validity window, state the revocation window and sensitive-resource check mechanism explicitly. Do not apply an "every request immediately returns 401" assertion to an architecture without that guarantee; if recovery risk requires faster revocation, that is a design issue to uncover, not a reason to raise timeouts arbitrarily. Session expiration and invalidation mechanisms are analyzed in [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

## 11. Extending to MFA, passkeys, and lost devices

Changing a password is not equivalent to recovering MFA or passkeys. Browser suites need fixtures describing initial authentication methods and permitted recovery branches. Never create a password-only account and use that result to conclude the lost-MFA branch is also secure.

| Situation | What to simulate | What to confirm |
| --- | --- | --- |
| Forgot password, still has MFA | Active MFA factor present | New password does not automatically bypass mandatory challenge |
| Lost TOTP, still has recovery code | Valid backup code | One code is usable only per defined rule; registering new factor requires proper authority |
| Lost sole passkey | No matching credential on test authenticator | Approved recovery path exists; cancelling does not create a login |
| Lost one device, still has another | Two contexts and evidence from remaining device | Confirms the right transaction; does not unlock another attempt |
| Suspected compromise | Old session and method flagged compromised | At-risk methods and old sessions handled per policy |

Resetting MFA is a distinct sensitive branch. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) outlines recovery options and considerations for replacing authentication factors. Browser tests must confirm the actual implementation requires the right evidence for the chosen branch.

For WebAuthn/passkeys, virtual authenticators are helpful for testing integration paths supported by the tool. However, they do not replace all OS behaviors, passkey syncing, physical devices, or user verification. Run that matrix only on engines and automation mechanisms that actually support it; add real-device testing for experiences that cannot be reliably simulated.

Never mock WebAuthn success and call that an end-to-end cryptographic test. You can use mocks to test screens when the user cancels or when the browser lacks support, but name the test's scope accurately.

## 12. Anti-abuse and avoiding account enumeration

For public recovery requests, compare existing and non-existing emails across messages, status codes, JSON structures, redirects, and browser-observable details. A page displaying identical text while the response returns `userExists: true` still leaks information.

Compared responses must share identical input conditions, such as rate-limit state and locale. Never compare a just-rate-limited account against a fresh address and conclude the difference is always account enumeration.

Timing a single pair of requests in CI does not prove timing-enumeration resistance. Keep browser tests to catch obvious branching; if timing evaluation is needed, use a dedicated measurement plan with many samples, controlled environments, and proper statistical criteria.

For rate limits, create a test configuration with small thresholds while keeping the same handling logic. Send a bounded number of requests, verify cooldown state, and retry with a clean context. Test accounts and counters must be isolated; never use high traffic or real accounts to prove this control.

CAPTCHA tests should use the provider's sandbox mode or an authorized test adapter. Solving real challenges through automated tricks is not the goal of recovery regression; the value to test is that the application prompts for evidence at the right time and the backend rejects when evidence is missing or wrong.

## 13. Network interruptions and undetermined outcomes

Distinguish two situations that often surface identically as "Connection error":

- The request never reached the server: there is no basis to assume credentials changed.
- The server committed, but the response never reached the browser: credentials may have changed, and the token may already be spent.

Blocking the request in the browser before sending only simulates the first case. To reliably simulate the second, you need a proxy or fault hook in the test environment with a breakpoint after commit and before response. Never treat an arbitrary timeout as proof that a request committed.

UI behavior when the outcome is unknown should guide users to a valid status-determination step, such as attempting normal login or continuing via a designed verification mechanism. Avoid automatically re-granting full permissions or repeating sensitive effects because the frontend guessed the prior operation failed.

If the system uses idempotency keys, tests should preserve the key when resending the same action and verify the same business outcome. Idempotency does not turn a token into multi-use, and does not allow altering the payload to switch to a different password within the same transaction. For designs without keys, test single-use rules and outcome recovery guidance per existing contracts.

## 14. URLs, navigation, and sensitive data

Recovery tokens may appear in initial navigation URLs, forms, responses, or recovery grants. Browser tests must verify where the application intends to strip secrets from URLs, as well as how pages handle outbound links and third-party resource requests.

Do not verify `Referrer-Policy` merely by inspecting the header name. To confirm secrets do not reach another recipient, use a test-environment receiver and observe the requests it receives. Distinguish same-origin, cross-origin, and navigation types per application policy.

`HttpOnly` prevents page JavaScript from reading cookies, but automation tools or traces can still see related data. Browser suites should inspect secure cookies via the context API without writing values to logs. Assert on `Secure` and HTTPS only when the environment genuinely uses HTTPS; local development configurations may not reflect deployment policy.

Recovery pages can also send data to analytics, error reporting, or session replay tools. When observing network traffic, retain only sanitized endpoints, event types, and outcomes. Block or sandbox external services in CI per environment configuration to avoid sending test data outside unintentionally; never mock the core endpoints the test needs to prove.

## 15. Usability and cross-browser differences

Recovery happens when users have already lost an access method, so a difficult UI can push them into manual support or repeated requests. Browser cases should check keyboard entry and confirmation of passwords, post-validation focus, field labels, error messages, and how to restart when a token is no longer usable.

Also test password manager autofill, opening links from email apps, small viewports, and supported locales. Never accidentally disable paste in tests and treat it as a mandatory policy; input behavior must follow product design and assistive tool support.

Accessibility automation catches a subset of structural issues. It does not replace keyboard or screen-reader evaluation for dynamic status announcements and critical verification steps.

Select the browser matrix from the product's supported scope. A reasonable set might be core journeys on Chromium, Firefox, and WebKit, followed by real-device checks for platform-specific behavior. Automated WebKit does not equal full coverage of Safari behavior across all iOS versions.

## 16. Running in CI and interpreting results

### 16.1. Splitting the suite by purpose

The change-triggered group should be small, deterministic, and targeted at critical boundaries: valid recovery, invalid/expired tokens, recovery context lacking login permissions, and branch-specific session handling. Extended groups can cover multiple browsers, devices, provider failures, navigation history, and fault injection.

Record application build, policy configuration, browser engine, locale, fixture type, and any non-sensitive seeds used. This metadata helps reproduce failures without storing tokens or message contents.

When running in parallel, each worker must have isolated data and clock scope. If a real resource must be shared, apply explicit coordination or separate into a sequential group instead of increasing retries to mask data collisions.

### 16.2. Failure evidence must be controlled before capture

Screenshots, videos, traces, HAR files, console logs, and URLs in assertion errors can contain secrets. Define capture policy before running: disable certain artifacts on sensitive steps, capture only sanitized data, or restrict access and retention when raw artifacts are needed for investigation.

Masking a password field in a screenshot does not sanitize tokens in the address bar, request bodies, cookies, or DOM snapshots. Nor should you wait to redact tokens after files are uploaded to an artifact store. Data minimization must happen before or at the appropriate capture point.

A safe result record can look like this:

```text
scenario=RB-03
stage=complete
browser=chromium
expected=expired_rejected
observed=expired_rejected
credentialRevisionChanged=false
correlation=sanitized-test-reference
```

Do not put recovery URLs, passwords, OTPs, authorization headers, or cookie values into this record. If the test failed to prove the server processed the request, `observed` must reflect the lack of evidence rather than recording a speculative security conclusion.

### 16.3. Diagnosing failures by broken boundary

| Symptom | First place to check |
| --- | --- |
| No message in sink | Queue, delivery adapter, recipient/attempt filter, deadline |
| Link has wrong origin | Template, public URL config, message generation environment |
| Form opens but commit rejected | Purpose, expiry, binding, token already used, CSRF |
| UI reports success but new login fails | Credential commit, subsequent policy, frontend response handling |
| Fails only in parallel runs | Shared account, mailbox, clock, or rate-limit state |
| Old tab still calls private API against contract | Session revocation mechanism and propagation window |
| Test passes only after retry | Race condition, waiting on wrong condition, unisolated data, or real bug |

Retries can help identify infrastructure instability, but a passing retry does not erase prior evidence of two commits or an unauthorized session access. Keep and triage the first failure; never let security-boundary test suites pass solely via retries.

## 17. Practical exercise

Choose a test application with a forgot-password branch and a lost-MFA branch. Write a separate behavioral contract for each branch specifying required evidence, recovery session permissions, and post-completion session policy.

From those contracts, build the following cases:

1. Valid password recovery and re-login via a clean context.
2. Token expires while the form remains open, comparing UI against server outcome.
3. Two tabs opened before one tab completes, checking the remaining submission.
4. Old session calls a private resource after recovery in a mandatory-revocation branch.
5. Lost-MFA branch does not enter full login when only password-branch evidence is completed.
6. Server committed but response was lost; user has a designed way to determine outcome.

For each case, specify what uses a real backend, what uses a sandbox, which wait conditions are used, and which artifacts are allowed to be stored. Separately mark properties that must be supplemented by API, concurrency, or real-device tests.

Completion criteria require every case to have a defined initial state, dedicated namespace, browser actions, observable outcomes, and properly scoped cleanup. When an assertion fails, readers must be able to pinpoint which boundary failed and what evidence is missing, rather than merely seeing "account recovery failed".
