# Post-incident review

## Objectives

A post-incident review is a structured evaluation after a security incident has been brought under control. Participating teams reconstruct the sequence of events, determine impact scope, analyze causes, and translate lessons into verifiable changes. The goal is to improve system defenses and response capabilities, not to assign individual blame.

In browser security, an incident can originate from XSS, CSRF, CORS misconfiguration, cookie or token leaks, clickjacking, shared caches serving wrong data, replaced Service Workers, or missing security headers. Each case can traverse multiple components: the browser, origin, web application, APIs, CDNs, authentication systems, and operational infrastructure. The review must connect these traces into a unified picture.

After this lesson, you will be able to:

- Prepare and facilitate an evidence-based post-incident review.
- Construct a timeline with timestamps, sources, and confidence levels.
- Assess impact scope across accounts, sessions, data, and browsers.
- Analyze root causes alongside contributing factors without stopping at the immediate bug.
- Evaluate effectiveness of detection, containment, eradication, and recovery.
- Convert findings into remediation action items with owners, deadlines, and verification criteria.

## 1. Why post-incident reviews matter

Once an incident is handled, teams often feel pressure to return to normal operations. If a ticket is simply closed right after service recovery, the conditions that enabled the incident may persist: missing authorization checks on an endpoint, unrotated cookies, unpurged caches, unenforced CSP, or insufficient telemetry to catch a recurrence.

A post-incident review establishes a feedback loop from incidents back into design and operations. The output must answer:

1. What happened and which users or data were affected?
2. Where did the incident start and through which components did it propagate?
3. Why did existing defenses fail to prevent or detect it earlier?
4. How did the team respond—what worked well and what caused delays?
5. What changes are needed to reduce recurrence likelihood or limit impact?
6. How can we prove those changes work?

The review should be held once the emergency is contained and sufficient initial data is available. If active risks remain ongoing, prioritize continued response; questions for later review can be logged. Never delay protective measures merely to wait for the review meeting.

## 2. Execution principles

### 2.1. Focus on systems and working conditions

An incident rarely stems from a single individual action. Look for conditions in design, processes, configurations, tooling, and coordination flows that allowed the bug to reach production or prolonged its impact.

Instead of writing "engineer forgot to enable CSP," dig deeper:

- Does the release pipeline validate security headers?
- Is CSP tested on new routes and on CDN responses?
- Is there detection for headers stripped behind reverse proxies?
- Does deployment documentation clearly specify who approves policy changes?
- Do dashboards alert when violation rates spike or headers disappear?

Describe concrete events and avoid judging participants' character or motives. If a decision contributed to the incident, document the context, available information, and operational pressures at that moment.

### 2.2. Distinguish facts, hypotheses, and unknowns

Every major conclusion must be backed by evidence or explicitly labeled as a hypothesis. For example:

- **Confirmed:** access logs show the profile endpoint returned account A's data on a request served from a shared cache.
- **Hypothesis:** the cache key failed to vary on a header affecting content.
- **Unknown:** how many other clients received cached copies before the cache was purged.

Never turn a hypothesis into fact merely because it sounds plausible. State the data source, timeframe, and observation boundaries.

### 2.3. Protect data during the review

Incident evidence may include cookies, tokens, URLs with identifiers, personal information, payloads, or page contents. Collect only necessary data, restrict access, mask secrets in reports, and adhere to approved retention limits. HAR files, DevTools screenshots, and browser logs must be treated as sensitive data because they may contain authentication headers or response bodies.

## 3. Preparing for the review

### 3.1. Define scope

Start with the incident ID, occurrence timeframe, affected systems, and current status. Clearly state whether the review covers frontend, APIs, CDNs, authentication systems, Service Workers, release pipelines, or all relevant components.

Invite participants by required role: incident commander, application engineers, security team, infrastructure/CDN operations, identity team, customer support, and privacy/legal leads when user data is affected. Do not invite the entire organization if they do not contribute to reconstructing events or deciding actions.

### 3.2. Gather evidence sources

Sources typically useful for browser security incidents:

| Source | Questions it can answer | Limitations |
|---|---|---|
| Access logs/API gateway | Which requests hit endpoints, timestamps, status, routes, and request IDs | May omit full bodies or headers; masking config must be understood |
| Identity provider and auth logs | Logins, refreshes, revocations, password changes, MFA, and revoked sessions | A single device or user may hold multiple sessions |
| CDN/reverse proxy | Cache HIT/MISS, Age, cache keys, forwarded headers, and config changes | Cache headers may vary across tiers |
| WAF and detection systems | Blocked requests, triggered rules, source addresses, and anomalous patterns | Not all malicious requests are recognized |
| CSP Reporting | Violated directives, routes/resources reported at the browser level | Reports can be spoofed, dropped, or coalesced by browsers |
| Browser telemetry | Runtime events, asset load failures, session states logged by the app | Clients can alter, omit, or spoof data |
| Service Worker/Cache Storage | Worker versions, update errors, application-managed caches | Historical snapshots or logs are not always available |
| Release/configuration history | Changes to code, CSP, cookies, CORS, CDNs, and feature flags | Must correlate against actual rollout times |
| Tickets and response comms | Decisions, detection times, and executed actions | Notes may be written late or lack exact timestamps |

Collect read-only copies whenever possible. Keep raw data intact, and record collector, timestamp, source, and transformation steps. If extracting filtered HARs or logs, preserve originals per evidence handling policies and document filtering rules.

### 3.3. Assess data quality

Before building the timeline, verify:

- Timezones of each source and clock skew.
- Whether logs experienced sampling, rotation, gaps, or header stripping.
- Whether request IDs propagated across CDN, gateway, and APIs.
- Whether client-sent timestamps are trustworthy; prefer server-received timestamps when comparing.
- Whether CSP reports or telemetry could reflect spoofed or duplicate requests.
- Whether gaps exist where logs were absent or monitoring suffered outages.

Document data gaps rather than interpolating unobserved events.

## 4. Building the incident timeline

The timeline provides a shared understanding of events. Use a standard time format—typically UTC in technical reports—and add local timezones if helpful for regional teams. Each entry should include timestamp, event, evidence source, confidence level, and impact.

| UTC Time | Event | Source | Confidence |
|---|---|---|---|
| 08:12 | Frontend release rollout begins | Release log | High |
| 08:19 | `script-src` CSP reports spike on profile route | CSP collector | Medium |
| 08:24 | Customer support receives report of unusual page content | Support ticket | High for intake time |
| 08:31 | Response team confirms anomalous request in access logs | API gateway | High |
| 08:46 | Affected flow disabled via feature flag | Change log | High |
| 09:05 | Suspected exposed sessions revoked and cache purge started | Identity/CDN log | High |
| 09:42 | Testing confirms affected flow is blocked | Test record | High |

The table above is illustrative only. In real reports, never enter estimated times as facts. If an event is only known to have occurred within 08:00–08:30, record the range and explain which sources bound that interval.

Timelines should distinguish:

- **Technical start time:** earliest verifiable appearance of faulty behavior or unauthorized access in data.
- **Detection time:** when systems or humans noticed the indicator.
- **Confirmation time:** when the team had sufficient evidence to classify the incident.
- **Containment time:** first action reducing ongoing capacity to cause harm.
- **Eradication time:** when the immediate cause or intrusion vector was eliminated.
- **Recovery time:** when service returned to safe operation.
- **Closure time:** when closure criteria were met and remaining work was assigned.

Never conflate "patch deployed" with "safely recovered." Post-fix verification of caches, sessions, permissions, residual data, and recurrence risk is still required.

## 5. Determining scope and impact

Impact assessment must rely on what an attacker or faulty flow could do, what logs confirm actually occurred, and what remains undeterminable.

### 5.1. Impact dimensions

| Dimension | Question |
|---|---|
| Confidentiality | Was data read, downloaded, displayed to another account, or sent to an unexpected origin? |
| Integrity | Were unauthorized state-changing requests, account actions, or content mutations executed? |
| Availability | Were users blocked from logging in, loading pages, calling APIs, or completing transactions? |
| Accounts and sessions | Were cookies, access tokens, refresh tokens, or sessions exposed, copied, or replayed? |
| User scope | How many accounts, sessions, browsers, routes, or tenants were potentially impacted? |
| Data scope | What data types, timeframes, record counts, and storage systems were involved? |
| System scope | Which origins, subdomains, APIs, CDNs, Service Workers, embedded apps, or partners were involved? |

Clearly distinguish:

- **Confirmed impact:** direct evidence showing data or functionality was affected.
- **Potential exposure:** configurations or conditions permitting impact, without confirmed evidence of exploitation.
- **Unknown:** insufficient data to determine. Clearly state why conclusions cannot be drawn and which actions mitigate residual risk.

Never assert "no data was accessed" solely because logs show nothing if the system previously failed to log the relevant request types.

### 5.2. Checks by browser incident category

**XSS or unauthorized script**

- Identify affected routes, origins, input sources, and DOM sinks.
- Correlate CSP violations, Trusted Types violations, access logs, and releases.
- Determine whether scripts executed in the application origin, what data could be read, and what actions could be executed.
- Check access to the DOM, same-origin APIs, page data, and JavaScript-readable tokens. Cookies with the HttpOnly flag cannot be read directly via JavaScript, yet XSS can still send requests within the user's session context.
- Assess account scope, persistence duration, and whether payloads remain in stored content.

**CSRF**

- Identify state-changing requests, methods, endpoints, and conditions under which cookies were sent.
- Inspect CSRF tokens, SameSite, Origin/Referer validation, and re-authentication requirements if any.
- Distinguish sent requests from server-accepted actions. Access logs and audit logs must confirm state mutation outcomes.
- Audit endpoints mutating data over GET or endpoints with inconsistent validation.

**Cookie or token exposure**

- Identify credential type, lifetime, domain/path scope, Secure, HttpOnly, SameSite attributes, and where credentials could have appeared.
- Inspect requests using the credentials across access logs, identity logs, and detection systems.
- Revoke affected sessions, refresh tokens, or credentials; verify old tokens are no longer accepted.
- Check whether logs, URLs, analytics, error reporting, browser storage, or support systems retain credentials.

**CORS or improper origin boundaries**

- Identify requesting origins, receiving endpoints, returned CORS headers, and data readable by cross-origin JavaScript.
- Check `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Vary: Origin`, and preflights where applicable.
- Distinguish whether the browser allowed sending the request versus allowing JavaScript to read the response.
- Verify which data was actually read and which accounts/sessions may be impacted.

**Clickjacking**

- Identify pages embeddable in frames, `frame-ancestors` or `X-Frame-Options` headers, and sensitive action flows.
- Check whether any actions were confirmed without user intent.
- Evaluate confirmation steps, re-authentication, and server-side transaction checks.

**Cache or Service Worker**

- Inspect private HTTP caches, shared caches, Cache API, and bfcache as distinct mechanisms.
- Cross-reference `Cache-Control`, `Vary`, `ETag`, `Age`, CDN status, and response payloads.
- Audit account switching, logouts, permission revocations, Service Worker updates, and cache clearing.
- Determine what data could be reused by another user or an invalidated session.

## 6. Root cause analysis

A strong review separates immediate causes, contributing factors, and failed control points. Never stop at "there was an XSS vulnerability" or "a cookie was stolen"; that merely describes the incident category without explaining why the system allowed it to happen and persist.

The 5 Whys can serve as a questioning tool, but avoid forcing every incident into a single linear chain. Many incidents have branching causes.

Illustrative example for a data leak via XSS:

| Layer | Finding |
|---|---|
| Immediate event | A user-controlled string was inserted into the DOM via an HTML-interpreting sink |
| Why did data reach the sink? | A new route used a different rendering method than older routes and lacked contextual output handling |
| Why wasn't the bug caught? | Tests covered only the primary input flow and lacked DOM XSS test cases for the new route |
| Why didn't CSP reduce impact? | The policy still allowed a broad script source and was not enforced across all routes |
| Why was response slow? | CSP reports and telemetry were not grouped by route/version; dashboards lacked regression alerts |
| Contributing factor | The buggy page had a custom rendering path for user-controlled content uncovered by DOM XSS tests and CSP reviews |

From this example, remediation actions could include fixing the sink and contextual encoding, adding regression tests, tightening CSP and rolling out phased enforcement, adding route/version-grouped alerts, and auditing post-deploy caching.

### 6.1. Distinguishing root causes and contributing factors

- **Root cause:** systemic condition that, if eliminated or controlled, would prevent the specific incident from occurring along the observed path.
- **Contributing factor:** increases the probability, scope, or duration of the incident.
- **Failed control point:** measure intended to detect or prevent the incident that failed to operate, lacked coverage, or went unmonitored.
- **Evidence gap:** facts needed that current logs or telemetry cannot answer.

An incident may have multiple root causes. For instance, an unsafe data rendering bug causes XSS; a permissive CSP and missing regression tests are contributing factors; inadequate telemetry is a detection gap.

### 6.2. Evaluating both technical mechanisms and processes

Examine these layers:

- **Design:** origin boundaries, trust boundaries, session models, access controls, and data handling.
- **Implementation:** output encoding, Trusted Types, CSRF protection, CORS allowlists, CSP, and security headers.
- **Infrastructure:** CDN cache keys, reverse proxies, TLS, header forwarding, WAF, and subdomain configuration.
- **Testing:** unit/integration/browser tests, account-switching tests, session revocation tests, and cross-origin tests.
- **Release:** policy change reviews, canaries, feature flags, rollbacks, and cache synchronization.
- **Monitoring:** CSP reports, auth events, client telemetry, access logs, alerts, and cross-service traceability.
- **Response:** tool access, runbooks, decision makers, cross-team coordination, and credential revocation capabilities.

## 7. Evaluating the response process

The post-incident review must assess decisions and outcomes across each phase. The objective is identifying what reduced impact and what requires improvement.

| Phase | Evaluation questions |
|---|---|
| Detection | What was the first signal? How long did recognition take? Were alerts missed or too noisy? |
| Triage | How did the team classify severity and scope? Did any assumptions misdirect the investigation? |
| Containment | Which measures stopped ongoing impact? Did they disrupt legitimate users? |
| Eradication | Were the immediate cause, compromised credentials, scripts, configs, or caches eliminated? |
| Recovery | What criteria governed restoration? Were sessions, permissions, caches, and security headers verified afterward? |
| Communication | Did users, support, operations, leadership, and stakeholders receive timely information? |
| Follow-up | Who owns remaining actions? Are deadlines and verification criteria defined? |

Measure timings using factual milestones:

- **Time to detect (TTD):** duration from verifiable start time until incident detection.
- **Time to acknowledge:** duration from alert until an owner engages.
- **Time to contain:** duration from detection until ongoing impact is reduced.
- **Time to recover:** duration until service returns to a safe operational state.

These metrics are meaningful only when start times are defined consistently and data quality is sound. When start times are unknown, report bounds rather than fabricating false precision.

## 8. Turning lessons into remediation actions

Every finding must lead to an actionable, verifiable change. Avoid vague items like "improve security," "raise awareness," or "enhance monitoring" without expected outcomes.

A solid action item requires:

| Field | Content |
|---|---|
| ID | Unique identifier for the action |
| Finding | Related finding or cause |
| Action | Specific change to implement |
| Owner | A single primary role or team accountable |
| Due date | Target completion date |
| Priority | Priority based on risk and scope |
| Dependency | Required systems, teams, or decisions |
| Acceptance criteria | Verifiable condition for closure |
| Evidence | Test results, logs, configs, or PR links proving completion |
| Status | Open, In progress, Blocked, Done, or Risk accepted |

Example:

| Finding | Action | Acceptance criteria |
|---|---|---|
| Profile page risks being stored in shared cache | Set proper cache policy for personal responses and update CDN rules | Two-account test on same URL; A's response never served to B; headers and CDN state verified |
| CSP unenforced on a group of routes | Tighten allowlist, deploy report-only then phased enforcement | Browser tests confirm out-of-policy scripts blocked; valid scripts run; reports received |
| Old sessions remain valid after revocation | Update session/refresh token revocation flow and add API checks | Revoked credentials rejected across protected endpoints |
| Telemetry does not distinguish releases | Add normalized app version and route ID | Dashboards group accurately by version/route and alerts are reproducible |
| CSRF tests omit new endpoints | Add browser integration tests for state-changing requests | Tests confirm requests missing tokens or from invalid origins are rejected per design |

Prioritize by severity, recurrence likelihood, affected user count, exploitation difficulty, and residual uncertainty. Immediate mitigations and long-term preventive actions may differ; document their relationship clearly.

Never close an action item merely because code merged. Acceptance criteria must prove actual behavior changed in the target environment.

## 9. Post-remediation verification

Every action needs a verification method prior to closure. For browser security changes, verify both configuration and actual browser behavior.

| Change category | Verification method |
|---|---|
| CSP and Trusted Types | Inspect live response headers across routes; test valid and violating behavior in supported browsers |
| Cookies/sessions | Verify cookie attributes, rotation, logout, revocation, and API access using old credentials |
| CSRF | Test valid requests, missing tokens, invalid tokens, and invalid origins |
| CORS | Test allowed and disallowed origins; confirm browsers read responses only as designed |
| Clickjacking | Attempt embedding sensitive routes in cross-origin frames and inspect protective headers |
| Caches | Test identical URLs across two accounts, after logout, after privilege revocation, and after cache updates |
| Service Workers | Test worker updates, cache versions, offline flows, and account-switching behavior |
| Telemetry | Trigger test events, confirm collector receives proper schema, and verify dashboard grouping |

Automated regression tests are needed for reliably reproducible behavior, paired with manual verification for browser- or infrastructure-dependent conditions. Record browser versions, environments, timestamps, and evidence. If tested only in staging, define production rollout verification steps.

## 10. Post-incident review report

The report should keep its executive summary concise while providing enough technical detail for other teams to understand and verify. The following structure can be used:

### 10.1. General information

- Incident ID:
- Title:
- Occurrence date:
- Start/end time (UTC):
- Affected systems and origins:
- Incident commander:
- Participating teams:
- Current status:

### 10.2. Executive summary

Brief description of the incident, confirmed impact, primary containment measures, and recovery status. Explicitly state what remains unknown.

### 10.3. Impact

- Affected users/accounts/tenants:
- Affected data types or features:
- Impact on confidentiality, integrity, and availability:
- Exposure window:
- Confirmed impact:
- Potential exposure:
- Unknowns and data limitations:

### 10.4. Timeline

List UTC timestamps, events, evidence sources, and confidence levels. Clearly mark estimated milestones.

### 10.5. Causes and contributing factors

Describe the technical progression, immediate causes, root causes, failed control points, and observability gaps. Tie each conclusion to evidence.

### 10.6. Response evaluation

Record what worked well, what slowed response, key decisions, chosen trade-offs, and needed improvements to runbooks or coordination.

### 10.7. Action items

| ID | Action | Owner | Due date | Priority | Acceptance criteria | Status |
|---|---|---|---|---|---|---|
| SEC-001 |  |  |  |  |  | Open |
| SEC-002 |  |  |  |  |  | Open |

### 10.8. Approval and follow-up

Record report approvers, residual risk acceptance decisions, follow-up review date, and where evidence is stored under controlled access.

## 11. Example: data leak via browser cache and CDN

An application displayed profile details at a fixed URL. Following a CDN configuration change, responses from the personal endpoint were cached in a shared cache. User A visited the page first; a subsequent request from User B received the cached response.

During response, the team disabled the faulty cache rule, purged affected objects, audited access logs, and notified data governance teams. The post-incident review must clarify:

1. **Timeline:** when the CDN change deployed, when cache HITs began, the first potentially cross-served request, and containment time.
2. **Scope:** which URLs/routes were impacted, how long objects remained cached, how many HIT requests occurred, and what personal data responses contained.
3. **Evidence:** access logs, cache status, Age, request IDs, response metadata, and a two-account reproduction test.
4. **Cause:** why the personal endpoint matched a shared caching rule; why cache keys and response directives failed to prevent it.
5. **Response:** whether the rule was disabled across all POPs, whether objects were purged, and whether session revocation or regulatory notifications are required.
6. **Prevention:** appropriate `private, no-store` policies for endpoints, cache allowlists for public assets, two-account tests in release pipelines, and alerts when personal endpoints record HITs.

A single successful reproduction in staging proves the bug can occur, but does not prove how many production users received exposed data. Actual scope must rely on logs and cache lifetimes; if data is missing, the report must explicitly state the uncertainty bounds.

## 12. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Recording only symptoms | Systemic causes persist | Reconstruct event chains and identify failed control points |
| Blaming an individual | Loses insight into design and process conditions | Use neutral language focused on systems |
| Treating CSP reports as proof of successful exploitation | Misjudges severity | Correlate with request logs, auth logs, and actual impact |
| Concluding no impact because logs lack data | Misses scope due to logging gaps | Document observation gaps and classify as unknown |
| Fixing only code without checking CDN/cache | Stale responses or configs continue being served | Inspect entire delivery path and run verified purges |
| Closing work immediately after deploy | Unclear whether controls actually work | Require acceptance criteria and test evidence |
| Action items lacking owners or deadlines | Findings never reach completion | Assign a single primary owner, due date, and tracker |
| Pasting raw HARs/logs into broad reports | Leaks tokens, cookies, or user data | Keep controlled originals and create redacted copies for readers |

## 13. Completion checklist

- [ ] Incident is contained and residual risk status is documented.
- [ ] Review scope, participants, and evidence sources are defined.
- [ ] Timeline includes timezones, sources, and confidence levels per milestone.
- [ ] Impact is classified into confirmed, potential exposure, and unknown.
- [ ] Relevant browser mechanisms evaluated: origin, cookies/sessions, CSP, CORS, CSRF, clickjacking, caches, and Service Workers.
- [ ] Root causes, contributing factors, failed control points, and telemetry gaps are distinguished.
- [ ] Detection, triage, containment, eradication, and recovery phases are evaluated.
- [ ] Each remediation action has an owner, due date, priority, and acceptance criteria.
- [ ] Tests or evidence verify actions altered actual behavior.
- [ ] Evidence is protected, secrets redacted, and retained per policy.
- [ ] Residual risks have formal acceptance or remediation plans.
- [ ] Follow-up date set to review action items and recurrence risk.

A post-incident review is complete when the team holds an evidence-based narrative of the incident, understands the conditions that created and prolonged its impact, and converts lessons into owned changes with clear verification criteria. The most important outcome is that systems and response processes improve, making similar incidents harder to trigger and faster to detect, contain, and recover from if they occur.
