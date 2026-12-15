# Testing When Emails Do Not Arrive or Mail Providers Fail

In registration and account recovery flows, email is part of the security path. A missing verification email can trap new users. A delayed password-reset email may carry an already-expired link. An SMTP outage can even accidentally disclose which accounts exist if UI feedback differs between real users and unregistered addresses.

This lesson belongs to the **Registration and Recovery** chapter of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. The goal is designing end-to-end tests from the Keycloak request, through SMTP handoff and provider handling, down to the user's action. Content applies to shared identity systems and is independent of Java, Spring, or business application stacks.

After this lesson, learners can build a reproducible failure matrix, choose accurate evidence per layer, and define safe behavior when mail infrastructure fails.

## 1. "Sent successfully" means success at which layer?

Break the mail delivery chain into independent milestones:

```mermaid
flowchart LR
    A[User requests action] --> B[Keycloak processes and builds email]
    B --> C[SMTP accepts message]
    C --> D[Provider dispatches mail]
    D --> E[Recipient mail system accepts]
    E --> F[Message lands in inbox or another folder]
    F --> G[User opens link]
    G --> H[Keycloak validates link and completes action]
```

Milestones carry distinct meanings:

| Evidence | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Webpage returns normal response | UI request processed along that path | Mail definitely reached the user |
| SMTP returns acceptance code after data | SMTP accepted responsibility for further processing | Mail landed in Inbox |
| Provider reports delivery | Provider recorded outcome at its defined layer | User saw or read the message |
| User opens action page | Browser reached the path | Action completed validly |
| Account state updates accurately | Business conditions of action achieved | All other sessions or credentials were handled as desired |

Under SMTP, an acceptance reply after the message data transfers responsibility for forwarding or delivering the mail. It does not guarantee Inbox placement; post-acceptance failures may be reported via separate mechanisms. [RFC 5321](https://www.rfc-editor.org/rfc/rfc5321.html#section-6.1).

Therefore, a test case that merely clicks send and sees a green banner is insufficient. Every test must state which milestone it checks and where evidence comes from.

## 2. Prepare a controlled test environment

### 2.1. Two complementary testing layers

**Internal SMTP integration layer** uses an SMTP sink or mail catcher to trap emails within the test environment. This layer conveniently checks content, links, SMTP errors, and Keycloak states without sending mail to real people.

**Real delivery layer** uses a test provider, sandbox, or team-controlled mailboxes. This layer tests factors an SMTP sink cannot fully simulate: domain sending permissions, provider policies, spam handling, suppression lists, bounces, and latency to recipient systems.

A mail catcher is not proof of Internet Inbox deliverability. Conversely, one successful test send to a single mailbox does not cover SMTP protocol failures, overload, or paths across every Keycloak node.

### 2.2. Minimum test dataset

Prepare independent cases:

- Account with unverified email to test verification flows.
- Local account with valid email to test password recovery.
- Address belonging to no account to test account enumeration.
- Account missing email or ineligible for the tested flow.
- External-IdP account to verify where credentials are managed.
- Team-owned mailboxes to observe delayed, duplicate, or bounced mail.
- Two test realms or tenants if the product supports multiple configuration scopes.

Never use random addresses on third-party domains. For strictly internal tests, use test domains such as `example.test` with an SMTP sink. For real delivery tests, use domains and mailboxes controlled by the organization.

Give every test case a unique ID and timestamp. If sharing one mailbox across tests, uniquely tag messages per case; never grab "the latest email" when tests run concurrently.

### 2.3. Isolate test fault injection

SMTP sinks, mail-viewer UIs, and test credentials should restrict access strictly as needed. Email links can modify account state, even for test accounts.

Inject faults on designated realms and connection paths only. Never alter shared DNS, block shared networks, or replace shared infrastructure certificates just to test one case. A fault test is valuable when it can be cleanly enabled, disabled, and restored.

## 3. Record configuration before injecting faults

In Keycloak, SMTP is configured per realm under **Realm settings → Email**. Settings to cross-check include sender addresses, SMTP host/port, encryption mechanism, and authentication. `From`, `Reply-To`, and `Envelope From` serve different roles; do not treat them as a single address. [Realm email configuration](https://www.keycloak.org/docs/latest/server_admin/#_email).

An inventory table should capture:

| Group | Details to record |
|---|---|
| Sender identity | From header, display name, Reply-To, envelope sender, and permitted sending domains |
| Connectivity | Host, port, network path, DNS, proxy/relay if present |
| Encryption | Implicit TLS vs. STARTTLS, trust chain, and certificate hostname |
| Authentication | Provider-supported mechanism, secret location, and rotation schedule |
| Links | Public hostname, HTTPS scheme, realm, and related client redirects |
| Timing | Action token lifespans, auth session timeouts, and acceptable mail latency |
| UI/Templates | Email theme, locales, HTML and plain-text variants |
| Infrastructure | Keycloak nodes, deployed version, network config, and secret source |
| Provider | Quotas, sandbox status, block/suppression lists, and event lookup methods |

Never record SMTP passwords or client secrets in inventory tables. Record secret-store reference names and version info needed for investigation.

The **Test connection** button helps verify basic connectivity/test sending under current settings, yet does not replace executing real verification or recovery flows. Test emails can differ in recipients, templates, and action links from business emails.

## 4. Define evidence and pass criteria

For each test case, prepare four observation groups:

1. **UI and HTTP:** what does the user see, how long do they wait, is there a resend button, or do they hit a loop?
2. **Keycloak:** are there processing errors, template errors, or SMTP errors; what are the action and account states afterward?
3. **Mail system:** are there matching SMTP transactions, message IDs, or provider events?
4. **End result:** can the user finish the right action on the right account within the allowed window?

An SMTP fault test passes only when both operational handling and security state are accurate. For instance, a refused connection should produce usable diagnostic evidence without flipping email verification to true.

Set thresholds per system design, such as max request latency and mail wait timeouts in test environments. Numbers must be team-selected criteria, not guessed Keycloak defaults.

Never rely on a fixed sleep command and declare mail missing. Poll conditionally up to a deadline where possible, recording which milestones appeared and which did not.

## 5. Failure matrix to cover

| Injected fault | Expected symptom | What to verify |
|---|---|---|
| Unresolvable SMTP host | Outbound DNS failure | Response times out cleanly; diagnostics logged |
| Connection refused | TCP connection fails | Does not report action complete; request does not hang indefinitely |
| Unresponsive connection | Waits until timeout | Appropriate timeout and resources reclaimed |
| TLS hostname mismatch or untrusted cert | Handshake fails | Never disables certificate checks to continue |
| Implicit TLS / STARTTLS mismatch | Protocol or handshake error | Cause identifiable and fixed to right mode |
| Wrong or expired SMTP credential | SMTP auth fails | Secret never leaks in logs or UI |
| Provider rejects sender | Policy-based SMTP rejection | Not confused with user password error |
| Provider returns transient error | `4xx` response class | Clarifies who handles retries and bounds retries |
| Provider returns permanent error | `5xx` response class | Does not blindly resend identical broken requests |
| Connection drops after DATA | Delivery outcome uncertain | Duplicate mail possible; account state stays safe |
| Provider accepts then bounces | Keycloak may see SMTP success | Post-handoff failure remains observable |
| Provider suppression | No mail arrives despite valid request | Cause discoverable via provider logs |
| Quarantined or Spam-filtered | Missing from Inbox | Distinguished from Keycloak failing to send |
| Mail arrives after link expires | Email present yet action fails | Guides user to fresh link; never extends expiry outside policy |
| Provider quota exceeded | Throttled or rejected by provider | Avoids retry storms or stalling login flows |
| Broken email template | Fails to build proper mail | Distinguishes template bugs from SMTP faults |
| Wrong public hostname | Mail arrives yet link unreachable | Links use right domain, HTTPS, and reverse-proxy path |

In SMTP, `4xx` codes indicate transient errors and `5xx` codes indicate permanent errors for that attempt. However, those meanings do not automatically create retry logic in every component. Clarify which system still holds responsibility for the message. [SMTP reply codes in RFC 5321](https://www.rfc-editor.org/rfc/rfc5321.html#section-4.2.1).

## 6. Step-by-step testing workflow

### 6.1. Baseline case: normal send and completion

Before injecting faults, establish a passing baseline:

1. Reset test account to a known starting state.
2. Start the flow via a supported application or Keycloak entry point.
3. Record response and start timestamp.
4. Locate the exact message by account, test ID, and time.
5. Check recipient, subject, locale, HTML/plain-text body, and link.
6. Open the link using the browser context specified by the test.
7. Complete the action and verify account state.
8. Retry the link after completion per single-use policy of the tested action.

If the baseline fails, do not conclude fault-injection cases work. For example, all cases failing to receive mail might simply mean a wrong SMTP host from the start, not the fault you injected.

### 6.2. Reproducible SMTP rejection cases

A fault-injecting SMTP sink makes tests deterministic. Mailpit offers a Chaos feature to return errors at specific SMTP stages with configurable probability. [Mailpit Chaos docs](https://mailpit.axllent.org/docs/integration/chaos/).

Example flag for a test Mailpit instance:

```text
--chaos-triggers Sender:451:100
```

This injects a `451` error at the sender stage with 100% probability. It is a Mailpit flag, not a Keycloak setting. Test deterministic failures before random ones so tests do not flake without explanation.

After enabling the fault:

1. Submit a verification or recovery request.
2. Check the SMTP sink to confirm the fault actually triggered.
3. Inspect user-facing feedback and Keycloak-side errors.
4. Verify the account did not complete the action.
5. Disable the fault and start a fresh valid request.
6. Verify recovery path and total emails received.

Simply cutting network connectivity without proving traffic hit the mail-sending path risks testing the wrong component.

### 6.3. Timeout after DATA: sent or not?

This is an easily missed edge case. The SMTP server may have received the message while the final acknowledgment dropped before reaching the sender. The sender sees a timeout, yet the user may still receive the email.

When testing this, inspect both sides:

- Did the SMTP sink or relay store the message?
- Did Keycloak log an error or success?
- How many extra emails does clicking resend generate?
- With multiple links, do account state and link validity follow policy?

You cannot guarantee "exactly one email" solely from inspecting one HTTP response. Designs must tolerate duplicate emails without causing unintended repeated password changes or allowing replay of completed actions.

### 6.4. Mail received after link expiration

Configure an explicit short test lifespan, hold the message, and open it only after expiration. You do not need to alter cluster-wide clocks to simulate delivery delay.

Expected outcomes:

- Expired link does not execute the action.
- Feedback clearly tells the user to request a new link.
- Resending respects limits and policies.
- No automatic marking of email as verified or setting passwords just to bypass the error.

System clocks must still be synchronized for tests to remain meaningful. When investigating a link "expired upon arrival," compare creation time, provider acceptance time, delivery time, and click time.

### 6.5. SMTP succeeds yet mail never reaches mailbox

With a test provider, simulate or use provider-supported sandbox features for bounces, suppressions, or delays. Never send to real uninvolved recipient addresses.

Collect message IDs or related tracking codes if available. Match provider events against the tested message and request. A "delivered" status must be interpreted per the provider's definition; never treat it as proof the user read the email.

Check sending domains, SPF/DKIM/DMARC per organizational mail architecture, and auth results at the receiving system. If the SMTP sink receives mail fine while provider-routed mail lands in quarantine, investigate the delivery layer instead of tweaking unrelated authentication flows.

## 7. Retries, resending, and outage recovery

### 7.1. Do not assume Keycloak is a durable mail queue

Configuring SMTP does not mean failed requests are automatically queued and sent once the provider returns. Behavior depends on version, mail component, and relay infrastructure. Verify through observation or deployment documentation.

When architectures include durable relays or queues, distinguish:

- Failure **before successful handoff**: caller or resend flow must still decide next steps.
- Failure **after relay acceptance**: relay may retain and retry delivery per its policy.
- **Ambiguous** outcome from dropped responses: duplicates may occur if the caller retries.

Any custom retry layer needs expiration bounds, max retry counts, exponential backoff, and stop conditions when errors become non-retryable. Never let stale password-reset requests sit in queues for hours only to blast expired links upon recovery.

### 7.2. Resending is more than adding a button

Test at minimum:

| Behavior | Test question |
|---|---|
| Rapid repeated clicks | Properly throttled to avoid mailbox flooding? |
| Two open tabs | Creates conflicting state or contradictory notices? |
| Resend after transient failure | Can user retry without admin intervention? |
| Old email arrives after new email | Can user tell which link remains valid? |
| Using old link after completion | Rejected per action policy? |
| Provider just recovered | Causes send spike or chokes Keycloak? |

Never assume resending instantly invalidates all prior links. Behavior varies by action type and version; test combinations of old links, new links, before and after completion directly.

### 7.3. Failover and switching providers

If switching to a backup provider is part of continuity plans, pre-test sending domains, SMTP auth, TLS trust, secrets, quotas, and sender identity. A reachable backup host may not yet be authorized to send for the same `From` address.

Across a Keycloak cluster, check config and network reachability from every relevant node. Just one node failing DNS or missing secret access causes intermittent failures.

After recovery, monitor backlog counts, resend volume, action completion rates, and expired-link errors. Restoring SMTP connectivity is only one milestone, not proof the entire user journey has stabilized.

## 8. Security checks under failure states

### 8.1. Never let SMTP errors become an enumeration oracle

Run identical test pairs against existing and non-existing accounts. Compare:

- Message wording and page structure.
- HTTP status codes or redirect behavior.
- Response sizes for noticeable differences.
- Latency distributions across multiple samples.
- Behavior when the provider is healthy versus when SMTP fails.

If real accounts trigger a public mail-failure message while non-existent accounts return a different notice, attackers can exploit SMTP outages to enumerate identities. OWASP advises consistent responses on forgot-password requests, timing controls, and rate limiting automated requests. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Generic wording might say: "If the information matches an account, recovery instructions will be sent." However, changing wording alone does not fix HTTP, redirect, or timing differences. Measure the deployed flow and theme rather than inferring from default UIs.

Email verification screens shown after a user is already identified have a different context from public forgot-password forms. Evaluate address masking and errors per context rather than applying one message template everywhere.

### 8.2. Never alter security state to hide mail errors

When mail fails, never automatically:

- Mark email as verified.
- Remove mandatory required actions.
- Disable verification requirements realm-wide.
- Send recovery links to a new unverified address outside workflow rules.
- Let support staff set plaintext passwords and send them via email or chat.

Support channels need account-ownership verification and proper role controls. Provider outages never lower the requirement to verify the right person.

### 8.3. Email links are sensitive data

Verify HTTPS, public hostnames, and app redirects. Keep action tokens out of bug reports, broad access logs, screenshots, and support tickets.

If messages pass through link-protection tools or automated scanners, test link behavior before a human clicks. Never assume every URL hit equals a real user. Observe whether a single GET alters state according to your action type and version.

Test tampered, expired, reused, and cross-browser links. Results must match flow policy; do not mechanically require every action to open only in the original browser, as many recovery journeys are designed to work across devices.

## 9. Meaningful operational observability and metrics

Useful metrics to track:

| Metric | Meaning | Caveat to remember |
|---|---|---|
| Send requests by action type | Verification/recovery demand | May include retries or ineligible requests |
| SMTP handoff success rate | Health of initial outbound hop | Does not measure Inbox delivery |
| SMTP handoff latency | Impact on requests and resources | Differs from end-to-end delivery latency |
| Bounce/suppression rate | Failures at or downstream of provider | Depends on data the provider surfaces |
| Resends per journey | Friction users encounter | Distinguish mail errors from abuse |
| Action completion rate | Final journey outcome | Not every recipient chooses to finish |
| Expired-link errors | Latency or link-usage friction | Can rise when users intentionally reopen old emails |

Never use email addresses, user IDs, or action tokens as unbounded metric labels. Use action type, environment, realm, or provider group at a granularity suited to scale and privacy.

An example custom observability record:

```json
{
  "testCase": "RECOVERY-SMTP-451",
  "realm": "learning-test",
  "action": "password-reset",
  "stage": "smtp-handoff",
  "result": "temporary-failure",
  "smtpCode": 451,
  "elapsedMs": 840,
  "correlationId": "opaque-test-id"
}
```

This is an illustrative schema, not Keycloak's default log format and not an actual test run output. If records must link to accounts, use controlled references in an investigation store rather than putting raw identifiers on wide dashboards.

Alerting for outbound mail outages must not depend solely on the failing email system itself. Operational alerting needs an independent delivery channel per organizational design.

## 10. Narrowing down "email not received" reports

A short triage workflow:

1. **Identify the journey:** email verification, forgot password, admin-sent action, or notification? Record realm, timestamp, and target address per support process.
2. **Check send eligibility:** does the account belong to that flow, is the current email valid, and are credentials managed by Keycloak or an IdP?
3. **Check Keycloak evidence:** did the request arrive, and did errors occur before mail building, in templates, or at SMTP?
4. **Verify handoff:** did the relay/provider receive the exact message? If unproven, inspect DNS, network, TLS, and auth.
5. **Query the provider:** check bounces, suppressions, throttling, delays, or destination domain status.
6. **Inspect mailbox and link:** Spam/quarantine folders, mailbox rules, arrival timestamp, hostname, and lifespan.
7. **Recover safely:** fix root cause, instruct requesting a fresh link per policy, and verify final action completion.

Never ask users to paste full password-reset links to prove an email arrived. Use token-free metadata and proper support workflows.

If only one tenant or realm fails, inspect that scope's config, sending domain, provider account, and dedicated path first. If every realm fails simultaneously, inspect shared dependencies before altering individual flows.

## 11. Test records and exit criteria

A test record needs enough detail for others to reproduce:

| Field | What to record |
|---|---|
| ID and purpose | Which fault is tested and why |
| Version/config | Keycloak, SMTP sink or provider, relevant flows and themes |
| Preconditions | Account state, email, action, and test data |
| Fault injection method | Injection point, timing, probability, and blast radius |
| Expected result | UI, timing, account state, and mail evidence |
| Observed result | Actual milestones; never replace with "looks fine" |
| Recovery | How fault was disabled and proof system returned to normal |
| Attachments | Sanitized logs, relevant message IDs, screenshots without secret links |

Before concluding a test cycle, ensure no fault-injection flags, test SMTP configs, shortened token lifespans, or token-bearing test emails remain exposed beyond intended scope.

As a hands-on exercise, pick three scenarios: SMTP returning `451`, SMTP accepting while mail arrives past expiration, and provider recovering after outage. For each scenario, document evidence at every layer, resend behavior, and final account state. Results must demonstrate the system both helps users resume their journey and preserves every designed identity verification and recovery safeguard.