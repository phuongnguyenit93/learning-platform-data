# Testing Accessibility, Latency, and Provider Outages

## 1. Objectives and Boundaries

An MFA system is secure only when legitimate users can complete authentication under real-world conditions, including while using assistive technologies, on slow connections, or during a temporary provider outage. This lesson builds a test plan for three properties: **accessibility**, **acceptable latency**, and **resilience during external dependency failures**. All three properties must be evaluated alongside authentication assurance: improving experience must never turn into an MFA bypass.

Scope covers the login page, method selection step, TOTP challenge, passkey/WebAuthn, security keys, push approval, SMS/voice if permitted by policy, status notifications, factor enrollment, and recovery flows. Do not test only the browser UI; APIs, mobile apps, IAM/SSO systems, SMS/push providers, and verifiers all participate on the path to the final outcome.

The expected deliverable is a repeatable evidence pack: scenario matrix, contextualized measurements, redacted logs, PASS/FAIL determinations, and a list of residual risks. Do not treat a single successful login in a development environment as proof of production readiness.

## 2. Flow Model and Failures to Detect

A typical flow is: user selects method -> application creates a challenge bound to account, session, and deadline -> UI presents the prompt -> device or provider relays response -> verifier checks -> application issues a session at the right assurance level. Each leg can fail differently.

- **Accessibility:** keyboard focus lost, error messages unread, split OTP boxes hard to paste into, countdown timer lacking sufficient time, push status relying solely on color, biometric verification lacking an alternative.
- **Latency:** slow networks, queued SMS delivery, delayed WebAuthn service responses, repeated clicks creating duplicate challenges, perpetual loading spinners, or expiration before the code arrives.
- **External dependencies:** SMS gateway returning errors, push provider disconnected, IdP 5xx spikes, voice channel throttled, cloud region disconnected, clock skew causing TOTP failures.
- **Security:** upon timeout, backend accidentally issues a pre-MFA token; retry consumes an OTP twice; fallback from passkey to SMS bypasses policy; provider failover drops challenge binding.

Trust boundaries must be explicit: the UI does not decide whether MFA passed, notification providers must never grant privileges on their own, and final state is verified server-side with atomic transactions.

## 3. Methodical Accessibility Testing

Start from WCAG criteria applicable to the product and test manually with a keyboard, screen reader, zoom, reduced motion, contrast, localization, and mobile devices. Automated tools can flag technical errors but cannot replace users relying on assistive technologies.

1. Use Tab/Shift+Tab/Enter/Escape to navigate through MFA selection, code resend, method switching, and cancellation. Focus order must be logical; opening a dialog must move focus inside and restore focus upon closing.
2. Check labels, helper descriptions, field-bound errors, and live announcement regions. Screen readers must articulate failure reasons and remediation steps without reading secrets aloud in logs or public regions.
3. Test OTP entry with password managers, string pasting, IMEs, mobile numeric keypads, and controlled autofill. Do not prohibit pasting without a specific security justification; blocking paste does not prevent phishing.
4. When a time limit is a security property of the code, state the duration clearly and provide a safe alternative method rather than extending validity infinitely. Expired-code notices must be easy to understand, and requesting a new code must not automatically elevate privileges.
5. Test cases where users cannot use fingerprints, do not receive push notifications, lack cellular reception, or cannot hold a device; alternative options must satisfy the assurance policy rather than "skipping MFA."

Distinguish **UI accessibility** from **authenticator availability**. A WCAG-compliant page can still exclude users simply because the enterprise mandates only one device type. The test suite must therefore cover enrollment, replacement, and support-assisted policies.

## 4. Measuring Latency and Setting Thresholds

Define distinct milestones: when the user requests a challenge, when the API accepts, when the provider queues it, when the device receives the notification, when the user approves, and when the verifier finishes. Do not lump everything into a single "MFA is slow" metric.

Collect p50, p95, p99, timeout rates, delivery success rates, retry rates, code arrival times, and completion rates segmented by method, device, network region, and time of day. Thresholds in the example below are **lab scenario assumptions**, not universal standards.

| Metric | Assumed lab threshold | How to evaluate |
| --- | --- | --- |
| Challenge creation API p95 | Under 800 ms | Measure at server, isolating provider time |
| Notification delivery failure rate | Under 1% during normal provider health | Distinguish permanent vs. transient errors |
| Time for UI to show clear status | Under 2 seconds | Test on slow networks and with screen readers |
| Percentage of users completing flow | Organization-approved target | Segment cohorts to avoid averages masking disadvantaged groups |

Do not adjust OTP TTLs merely to make a dashboard look good. If codes arrive after expiry, diagnose the root cause across queues, clocks, network regions, or channel selection. New challenges must cancel or invalidate old challenges per designed rules; never leave two codes arbitrarily valid at the same time.

## 5. Testing Provider Outages

Build a **stub provider** in the test environment capable of returning 429, 500, 503, timeouts, random delays, duplicate deliveries, out-of-order notifications, and delivery-success ACKs that never actually deliver. Never trigger real SMS/pushes to production user numbers or accounts.

Standard test scenarios:

- **Slow provider:** backend enforces bounded timeouts, UI shows pending status, users are not stuck. Queues do not grow unbounded, and retries use backoff/jitter while respecting rate limits.
- **Total provider failure:** system logs the incident, stops futile retries, and offers another method **only if policy and enrollment state permit**. Never issue a bypass session.
- **Provider returns duplicate responses:** handle idempotently by request/challenge ID; a single approval never creates multiple sessions.
- **Region/provider failover:** preserve user, challenge, TTL, attempt count, and audit trail bindings; do not reuse secrets in the wrong environment.
- **Post-incident recovery:** inspect backlogged queues; delayed old notifications must be rejected if the challenge has expired or been superseded; never "retroactively approve" a cancelled session.

The single most critical fallback rule is **fail closed for sensitive resources**: users may see an error notice, be guided to try another enrolled method, or use an approved emergency access process, yet must never bypass the assurance gate simply because an SMS gateway failed.

## 6. Minimum Test Case Matrix

| ID | Condition | Action | Result to verify |
| --- | --- | --- | --- |
| A01 | Keyboard-only | Sign in, choose TOTP, enter code | Sequential focus, readable errors, no mouse required |
| A02 | Screen reader enabled | Try wrong code and expired code | Distinct announcements, no secrets exposed |
| A03 | Zoom 200–400% | Switch method and cancel | Primary buttons and content remain visible |
| L01 | High RTT, packet loss | Request SMS then resend | UI shows state, rate-limited, no infinite duplicate challenges |
| L02 | Notification arrives after TTL | Enter old code | Rejected, path to request a new one |
| P01 | Gateway returns 503 | Initiate SMS MFA | No session issued before verification |
| P02 | Push returns duplicate callback | Approve once | Single outcome, complete audit |
| P03 | Provider recovers | Receive old push after cancellation | Old response has no effect |
| P04 | Fallback forbidden by policy | Force "sms" parameter via API | 403/deny or equivalent policy error, no assurance downgrade |
| C01 | User lacks primary device | Select support flow | Safe/approved option exists, no backdoor |

Each test must record: test ID, policy version, account type, method, network condition, action, API outcome, server state, audit event, timestamp, and conclusion. Keep synthetic data separate from real personal data.

## 7. Fault Injection Practice Template

A simulator can offer the following modes without integrating a real provider:

~~~yaml
provider_stub:
  mode: delayed_503
  delay_ms: 1500
  http_status: 503
  duplicate_callback: false
  drop_delivery: true
test_expect:
  challenge_state: pending_or_failed
  session_mfa_level: not_satisfied
  retry_policy: bounded_exponential_backoff
  audit_event: provider_delivery_failed
~~~

Run the same scenarios across SMS, push, and other external-provider flows. For passkey/WebAuthn, simulate unsupported devices, user cancellation, and expired challenges instead of faking valid signatures. Testing can be automated via API/UI integration, while screen reader behavior, wording, and notification delivery experience still require manual verification.

## 8. Observability and Sensitive Data

Correlation IDs must span request -> challenge -> provider -> verification -> audit without containing OTP codes, TOTP secrets, full phone numbers, biometric data, or signature payloads. Monitor error rates and latencies without putting secrets into logs/traces. Every trace kept for testing must have a retention policy and restricted access controls.

When simulating provider failures, also verify operational alerts: do alerts detect rising timeouts; can on-call engineers distinguish a broken provider from credential stuffing; do dashboards show impacted users by region/method; and do runbooks specify assurance-preserving fallback and rollback actions?

## 9. Acceptance Criteria and Exercises

A test cycle PASSES when every mandatory case in the matrix has evidence, no bypass path issues sessions before MFA verification, no critical accessibility defects remain unresolved, and approved SLOs are measured under valid conditions. Authentication assurance defects always take higher priority than shaving a few percent off latency.

**Exercise 1:** Design a flow with three methods—TOTP, passkey, and SMS—and decide how to handle SMS delayed by two minutes when the code TTL is one minute. Explain why extending TTL is not the default solution.

**Exercise 2:** Build a keyboard/screen reader matrix for passkey enrollment; specify focus events, cancellation errors, alternative methods, and evidence.

**Exercise 3:** Create a fault injection table for 429/503/timeout/duplicate/late callbacks and specify the server states to observe, idempotency criteria, retries, and fail-closed behavior.

**Final checklist:** user testing with assistive technology conducted; p95/p99 measurements segmented by cohort; fault injection performed without real data; downgrade controls verified; alerts/runbooks in place; evidence of challenge binding and post-failure access restrictions collected. This represents the balance among security, reliability, and usability in operating MFA.
