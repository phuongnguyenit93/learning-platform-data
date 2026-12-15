# Simulating MFA Fatigue, Lost Devices, and Provider Outages

## 1. Objectives of the Exercise

MFA can fail without any flaw in cryptographic algorithms: users get bombarded with push prompts and tap approve, users lose their key and get locked out of work, or SMS/push outages tempt an organization to turn off MFA altogether. This lesson guides **controlled drills** across these three scenarios to measure detection, response, and assurance preservation without sending real spam or putting real user accounts at risk.

Scope covers UX, rate limits, challenge verification, anomaly detection, help desk assistance, recovery workflows, provider failover, monitoring, evidence retention, and incident communication. Success is measured not merely by whether users can log in, but by the absence of bypasses or improper approvals.

## 2. Lab Preparation and Participant Safety

Inventory test accounts, synthetic factors, an IdP sandbox, push/SMS stubs, and independent observers. For drills involving real users, require defined scope, consent, scheduling, safety contacts, and an immediate stop switch; never collect OTPs, recovery codes, passwords, or biometric data. Never send harassing alerts outside test scope.

Define tracking milestones: challenge creator, challenge ID, method type, receiving device, user action, server outcome, audit event, and monitoring alert. Synthetic notifications must carry an internal test marker or remain strictly inside the test environment. Test data and alerts must never contain real transaction data.

Distinguish technical tests from process drills: a script can verify a rate limit, yet cannot measure whether the help desk checks the right evidence, whether users spot unfamiliar prompts, or whether admins halt a rollout when risk rises.

## 3. Controlled MFA Fatigue Drill

MFA fatigue occurs when users receive repeated approval prompts and feel pressured into mistakenly approving one. A test scenario can simulate a user legitimately signing in on device A while anomalous login attempts originate from flow B in sandbox. There is no need to send hundreds of real pushes: a stub can generate requests at a controlled rate.

Conditions to verify:
- Challenge sends per subject, IP/device, and channel have limits and backoff.
- Push UI provides useful context: origin of request, action, timestamp, and suspicious indicators.
- Number matching, number selection, or context confirmation is enforced when supported by design; users do not merely tap a blind "Approve."
- "I did not request this" provides an explicit denial path and generates an investigation signal; denial never silently turns into approval.
- When anomalies appear, the server can lock or escalate verification requirements per policy without causing uncontrolled denial of service.
- One valid approval applies only to the exact challenge and session, never approving all pending requests.

**Drill metrics:** requests before rate limit triggers, blocked percentage, time to alert emission, time until account owner receives notice, percentage of users selecting "deny," and number of wrongful sessions issued (must be 0 at the security gate).

## 4. Lost-Device Drill

Create four personas: employee with TOTP + backup passkey; employee with a single security key; privileged admin with multiple factors; traveling user with no cellular reception. For each persona, record account/session state, policy, and support owner.

Drill sequence:
1. Report a lost or stolen device.
2. Determine when factors, sessions, and tokens must be revoked; execute per policy.
3. Attempt login with the lost factor after revocation to confirm all replicas/caches reject it.
4. Test valid enrolled backup methods without creating a new factor solely from a password.
5. If no backup exists, go through risk-appropriate identity-proofed recovery with separation of approval duties.
6. After recovery, confirm change notifications, audits, recovery code lifetimes, and invalidation of unwanted sessions.

Never put recovery codes into help-desk tickets or public chats. For privileged accounts, recovery paths typically demand stricter approvals, session recording/access monitoring, or time-bounded break-glass with post-incident review; do not extrapolate one rigid policy to every organization.

## 5. Provider Outage Drill

Use stubs to simulate SMS gateway 503s, push provider timeouts, late webhooks, unreachable IdPs, regional outages, or flaky networks. Distinguish the **notification delivery service** from the **MFA verifier**: a 200 from a notification service does not prove the user authenticated.

Defensive scenarios:
- Provider rejects requests: system has timeouts, bounded queues, circuit breakers, idempotent retries, and clear root-cause alerts.
- Provider accepts yet fails to deliver: system never hangs indefinitely or grants access prior to verification; shows helpful status.
- Late callback after cancellation: rejected because the challenge expired, was superseded, or session was revoked.
- Provider region A fails: fail over only per approved configuration, preserving challenge bindings, TTL, replay state, and logs.
- All MFA providers fail: use another method **if** enrolled and allowed by policy, or execute prepared emergency procedures. Never auto-downgrade sensitive resources to password-only.

An outage drill requires designated decision makers for degraded mode, stop criteria, and recovery timing. Every exception needs an owner, expiration, logging, and post-incident review.

## 6. Combined Test Matrix

| ID | Condition | Action | Expected |
| --- | --- | --- | --- |
| F01 | Push sandbox healthy | Generate controlled unexpected challenges | Rate limit and alerts activate |
| F02 | User selects "Not me" | Deny challenge | No session created; suspicious event logged |
| F03 | Multiple pending challenges | Approve one challenge | Only the exact challenge is consumed |
| D01 | Primary device lost | Revoke factor | Old factor can no longer verify |
| D02 | No backup factor | Start recovery | No unverified MFA resets |
| D03 | Admin loses key | Execute compliant break-glass | Approval/monitoring/timeout/post-review complete |
| O01 | SMS provider returns 503 | Send OTP | No session issued; bounded retries |
| O02 | Old push callback arrives late | Send webhook after expiry | Rejected; challenge not resurrected |
| O03 | Provider failover | Switch regions in lab | Security state preserved, no bypass |
| O04 | Prolonged outage | Select fallback | Only policy-compliant methods allowed |
| I01 | Simultaneous incidents | Open runbook and coordinate | Roles, alerts, and decisions recorded |

All cases verify outcomes across APIs, session state, audits, user notifications, and infrastructure logs. Never mark PASS solely because the UI displays "success."

## 7. Safe Fault Injection Template

~~~yaml
simulation:
  environment: sandbox
  actor: synthetic-user-42
  scenario: mfa_fatigue_then_provider_outage
  notification_stub:
    allow_real_delivery: false
    max_requests: 8
    period_seconds: 60
    failure_mode: intermittent_503
  expected:
    unauthorized_sessions: 0
    challenge_binding_enforced: true
    abuse_signal_emitted: true
    exceptions_require_approval: true
~~~

This is an illustrative manifest. Never copy rate-limit numbers straight into production without assessing threat models and usability. Measure actual alerts received on test devices without generating out-of-scope traffic disruptions.

## 8. Organizing Incident Command and Evidence

Designate incident lead, IAM admin, SOC, product owner, help desk, communications, and emergency-mode approver. Practice root-cause triage: MFA spamming, credential stuffing, provider outage, clock drift, lost user device, or factor-store sync errors. Responses differ; never use the same "reset MFA" action for every situation.

Evidence to retain: exact timeline, policy version, alerts, correlation IDs, before/after challenge states, affected account counts, executed commands/approvals, and recovery timestamp. Handle personal data with restricted access and retention limits. Never include OTP codes or secrets in postmortems.

## 9. Evaluating Outcomes and Improving

After the drill, distinguish **preventive controls**, **detective controls**, and **resilience/recovery**. For instance, a PASS on rate limits does not mean users spot phishing well; a PASS on recovery does not prove factor revocations propagate instantly across every SSO app; a PASS on failover does not mean old sessions cannot be hijacked.

Run a review around key questions: which signal detected it first, who owned the first 15 minutes, which mistakes nearly lowered assurance, which tools lacked telemetry, which exceptions remain open, and when is the retest? Every remediation item needs an owner, priority, closure criteria, and re-drill date.

## 10. Exercises

1. Write a runbook for when 100 users simultaneously report unsolicited pushes: distinguish bot abuse from provider glitches, protect sessions, and notify users.
2. Simulate an admin losing a FIDO2 key while on-call during an incident; design a well-controlled break-glass flow.
3. Build a test where callbacks arrive after a challenge has expired/been revoked and prove zero privileges are granted.
4. Design a dashboard showing fatigue indicators, provider latency, recovery rates, erroneously issued sessions, and exception status.
5. Define drill stop conditions to protect real users and production infrastructure.

**Key takeaway:** a mature MFA system must resist wrongful approvals, help legitimate users safely restore access, and preserve assurance when external dependencies fail.
