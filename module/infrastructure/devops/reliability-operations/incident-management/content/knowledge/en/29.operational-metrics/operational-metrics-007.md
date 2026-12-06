# Tracking Impact Duration and Number of Affected Users

An incident can last 90 minutes, yet not every customer is impacted for all 90 minutes. A checkout bug may affect one region during the first 20 minutes and then shift to a specific client version. Some users retry successfully, others fail repeatedly, some accounts cannot complete transactions, and some customers only learn of the issue after contacting support. If a dashboard merely states "incident lasted 90 minutes, 12,000 users affected", it still fails to answer who actually suffered impact, during what intervals, and to what extent.

Measuring impact duration and affected user counts requires combining technical telemetry with behavioral and business-outcome evidence. You must distinguish unique users from requests, sessions, devices, accounts, or transactions; distinguish service degradation time from customer impact time; and distinguish users with confirmed impact evidence from those merely exposed to potential risk.

**A reliable impact metric must define population, identity grain, impact condition, start/end boundaries, time window, deduplication rules, and data sources.** Missing any of these creates double-counting, missed cohorts, or false precision unsupported by evidence.

This lesson belongs to the **Operational Metrics** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, impact severity classification, and Incident Command organization through investigation, mitigation, and recovery verification, alongside emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **tracking impact duration and number of affected users** to size damage, prioritize response, update stakeholders, and drive preventive improvements.

> **Principle:** Count the right unit, measure the right interval, and state certainty explicitly. One user can generate many requests; one account can hold many users; one incident can hit different cohorts at different times. Never sum numbers of different grains and call the total "users affected".

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish incident duration, service degradation duration, customer impact duration, and per-user exposure duration.
2. Establish impact start/end using evidence, intervals, and confidence levels.
3. Distinguish unique users, accounts, sessions, devices, requests, transactions, and customers.
4. Define impacted users and eligible populations per business journey/SLI.
5. Design bounded deduplication and identity stitching without double-counting or guessing identities.
6. Calculate affected user count, affected account count, affected transaction count, exposure ratio, and peak concurrent users.
7. Estimate cumulative user-minutes and handle intermittent, recurring, or multi-cohort impact.
8. Segment by region, tenant, client version, operation, severity, and journey.
9. Combine telemetry, business records, product analytics, support, and synthetic evidence.
10. Handle missing data, sampling, late events, anonymous users, clock skew, and uncertainty.
11. Protect privacy via data minimization, pseudonymous identifiers, and access controls.
12. Build metric contracts, dashboards, incident updates, Game Days, and postmortem actions.

## 1. Four Intervals That Should Not Be Collapsed

An incident has multiple valid time spans depending on the question asked.

| Metric | Start | End | Question |
| --- | --- | --- | --- |
| **Incident duration** | Incident declared | Incident resolved/closed per contract | How long did the incident workflow run? |
| **Service degradation duration** | Service first breaches technical criteria | Service meets recovery criteria | How long was the service degraded? |
| **Customer impact window** | First user-visible impact | Last confirmed user-visible impact | Across what window did customers experience impact? |
| **Individual exposure duration** | User first experiences impact | User impact ends | How long was a specific user affected? |

The customer impact window spans from first to last impact; it may include gaps where no user was affected. Individual exposure duration can also span multiple episodes if a user hits errors, recovers temporarily, and hits errors again.

### Example

- Incident declared: 10:05.
- Service degradation began: 10:00.
- First user affected: 10:02.
- Mitigation applied: 10:20.
- Service met technical recovery: 10:25.
- Last user affected due to queue backlog: 10:42.
- Incident resolved after business reconciliation: 11:00.

Then:
- Incident duration (declared-to-resolved) = 55 minutes.
- Service degradation duration = 25 minutes.
- Customer impact window = 40 minutes.
- Business recovery completed at 11:00.
- Some users may have been impacted for only 2–5 minutes; users with pending transactions may have been impacted longer.

Do not state "customers were down for 55 minutes" when evidence shows 25 minutes of service degradation and residual user impact until minute 42.

## 2. Define Customer Impact Before Counting

Not every technical error causes customer impact, and not every customer impact triggers a server error.

### Impact Conditions Must Be Clear

- Request fails without a successful retry in the journey.
- Latency exceeds thresholds so the action cannot complete.
- User cannot log in, search, pay, or access data.
- Business outcome is wrong or delayed.
- A feature degrades while a fallback still allows completion.
- Data exposure or integrity risk requires treating users as potentially impacted.
- Notifications/emails/webhooks fail to deliver within business SLAs.
- Queue backlogs delay completion even though the API returned success.

### Impact Classification

| Type | Meaning | Example |
| --- | --- | --- |
| **Unavailable** | Cannot use the journey/service. | Checkout cannot create orders. |
| **Degraded** | Usable, but quality falls below criteria. | High search latency, partial timeouts. |
| **Delayed** | Outcome arrives late. | Notification queue backlogged. |
| **Incorrect** | Wrong result or corrupted data. | Wrong order status, duplicate charge. |
| **At risk / exposed** | Potentially exposed to risk; requires verification. | Data may have been accessed unexpectedly. |
| **Recovered with residual impact** | Service recovered, yet consequences remain for some users. | Pending payments awaiting reconciliation. |

Impact definitions must follow service contracts, business journeys, and policy. Never use one generic threshold for every service.

## 3. Choosing the Right Counting Unit

"Affected users" is often loosely applied to completely different units.

| Grain | What Is Counted? | When Useful? |
| --- | --- | --- |
| **Unique user** | One distinct user identity in population/window. | User experience, user impact. |
| **Customer/account** | One organization, tenant, or account. | B2B impact, contracts, business relationships. |
| **Session** | One usage session. | Journey/UX analysis. |
| **Device** | One device or client installation. | Mobile/IoT/client rollouts. |
| **Request** | One request/API call. | Technical failure volume. |
| **Transaction** | One business operation. | Payments, orders, bookings, transfers. |
| **Attempt** | One try, including retries. | Retry burden and friction. |
| **Subscription/entitlement** | One provisioned service unit. | SaaS availability and tenant coverage. |

One user can have three sessions and ten failed requests. Never sum those into 14 users. When unique users cannot be reliably identified, report the grain you actually have—e.g., "10,000 failed requests across 2,300 observed session IDs".

## 4. Defining Impacted Users

An impacted user is an identity within the selected population with evidence meeting the impact condition during the incident window.

### The Contract Must Answer

- Must users be authenticated, or do anonymous visitors count too?
- Do only failed-transaction users count, or degraded journeys as well?
- If a retry succeeds within the same journey, does the user still count as affected?
- Do registered accounts inactive during the incident window enter the denominator?
- Is a user affected across multiple regions/clients counted once or multiple times?
- Is a shared account counted per account or per human user?
- How are bots, test accounts, and internal traffic handled?
- Are potentially exposed users without request logs included?

### Three Impact States

- **Confirmed impacted:** direct evidence shows the user/journey was impacted.
- **Potentially impacted:** within an at-risk cohort/interval, lacking individual evidence.
- **Not observed impacted:** no evidence in inspected sources; does not prove zero impact.

Keep all three groups separate in reports. Never lump potentially impacted into confirmed counts without stating so clearly.

## 5. Defining Population and Denominator

An affected count lacks meaning without its denominator.

### Common Denominators

- unique active users in the incident window;
- unique users attempting the affected journey;
- eligible users entitled to the feature;
- active customer accounts in the affected region;
- total business transactions attempted;
- sessions active on the service;
- devices running the impacted client version.

### Example

In one hour:
- 50,000 active users across the whole product;
- 8,000 users attempt checkout;
- 1,200 users have at least one failed checkout attempt;
- 300 users have an unknown payment state.

If the impact condition is "checkout attempt failed or did not complete within the journey", an appropriate denominator is 8,000 checkout users, confirmed affected count is 1,200, and the 300 payment-unknown users are flagged as a specific risk group (if already part of the 1,200). Do not use 50,000 as the denominator when measuring the checkout journey impact rate without explaining why.

### Exposure Ratio

**Exposure ratio = unique impacted identities / eligible unique identities × 100%**

Numerator and denominator must share the exact same identity grain, scope, cohort, and time window. If the numerator is accounts and the denominator is users, the ratio is nonsensical.

## 6. Counting Unique Users and Deduplication

### Deduplication Rules

- Pick an identity key with clear semantics.
- Count distinct within incident ID + impact scope + window.
- Use stable pseudonymous IDs when permitted.
- Never sum per-minute unique counts to obtain incident-wide unique users.
- If a user appears in multiple cohorts, count once in the total and optionally in each cohort breakdown; explain the breakdown rule.
- Keep raw event counts separately so failure frequency is preserved.

### Example

Across three windows:
- 10:00–10:10 has 100 users;
- 10:10–10:20 has 120 users;
- 10:20–10:30 has 80 users.

If users overlap across windows, total unique users is not 300. Compute the union of identity sets over the incident window, or use an approximate distinct sketch with documented error bounds.

### Exact vs. Approximate Distinct

- Exact distinct works when volume is moderate and identity data is complete.
- Approximate distinct (e.g., probabilistic sketches) scales to high telemetry volume, provided the algorithm and error bounds are stated.
- Never compare exact counts and approximate counts as though their precision is identical.

## 7. Identity Stitching and Its Limits

One person can appear under multiple identifiers:
- anonymous browser ID before login;
- authenticated user ID after login;
- mobile installation ID;
- session ID;
- account/tenant ID;
- support/customer reference.

Identity stitching reduces double-counting, yet risks wrong inferences or privacy overreach.

### Principles

- Stitch identities only via approved mappings with clear semantics.
- Rely on mappings already maintained in identity/customer systems.
- Never infer human identity from IP address, user agent, or fingerprinting without legal basis and authorization.
- Keep anonymous identities separate when no valid mapping exists.
- Report the percentage of unstitchable records.
- Respect consent, retention, access, and data minimization policies.
- When mappings are missing, report counts at the observed identity grain.

A shared account does not equal one person. In B2B, "affected accounts" is often more reliable when individual end-user counts cannot be established cleanly.

## 8. Impact Start: When Was the First User Affected?

Start boundaries should rest on user-visible or business-outcome evidence.

### Evidence Sources

- first failed transaction;
- first request in the affected cohort breaching SLI;
- first failing synthetic journey;
- first incorrect business state;
- support/customer report with onset estimate;
- provider callback/webhook delay;
- audit/security event with an exposure window.

### Start Can Be an Interval

If synthetics run every minute:
- last passing run: 10:00;
- first failing run: 10:01.

Impact onset lies in (10:00, 10:01]. If the first business event failed at 10:00:18, that provides earlier evidence for that journey. Never assume one probe represents every user/cohort.

### Store Confidence

- Verified: source records the event directly.
- Corroborated: multiple independent sources agree.
- Estimated: bounded interval estimate.
- Inferred: deduced from cohort/service state.
- Unknown: not yet determined.

## 9. Impact End: When Did the Last User Stop Being Affected?

A green service dashboard does not mean every user recovered.

### End Boundaries May Require Multiple Conditions

- service SLI returns to target;
- critical synthetic journeys pass;
- backlogs are drained;
- pending transactions are reconciled;
- data correctness is confirmed;
- affected cohorts can complete journeys;
- residual notifications/webhooks have delivered;
- customer support confirms no new symptoms across an observation window.

### Milestones to Separate

- mitigation applied;
- technical recovery verified;
- customer impact ended;
- business recovery verified;
- incident resolved.

If the service recovers at 10:20 while a queue backlog continues impacting users until 10:45, customer impact end may be 10:45. Without evidence for the final user, report estimated/unknown along with the observation window.

## 10. Intermittent Impact and Multiple Episodes

A user might hit errors 10:02–10:04, succeed 10:04–10:12, and fail again 10:12–10:15.

At least two measures exist:
- **First-to-last exposure span:** 13 minutes from first impact to last impact.
- **Cumulative affected duration:** 5 minutes if summing only confirmed impact intervals.

Do not call 13 minutes continuous downtime. Across large populations, define episodes using journey/session/transaction IDs and gap rules.

### Impact Episode Model

- user/account identity;
- journey/service;
- episode start/end;
- impact type/severity;
- evidence reference;
- recovery/temporary recovery;
- recurrence;
- confidence.

If individual user tracking is infeasible, use time-bucket/cohort estimates and document the method.

## 11. Measuring Concurrent Affected Users

Total unique users across the whole incident differs from how many users are affected simultaneously.

### Peak Concurrent Impacted Users

**Peak concurrent users = max(N(t)) across the incident impact window**

Where N(t) is the count of identities satisfying the impact condition at time or bucket `t`.

Example:
- 10:00–10:05: 300 users;
- 10:05–10:10: 800 users;
- 10:10–10:15: 450 users.

Peak concurrent estimate is 800 if buckets and identity logic measure concurrency accurately. Total unique users across the entire incident might be 1,100 as cohorts rotate over time.

Peak helps size instantaneous blast radius as well as support and mitigation capacity.

## 12. Cumulative User-Minutes

Cumulative user-minutes measures total exposure time summed across all impacted users, capturing both breadth and duration.

**User-minutes = sum of each user's affected minutes**, or approximated by integrating concurrent impacted users over time.

### Example

- 100 users impacted for 10 minutes;
- 200 different users impacted for 5 minutes;
- zero overlap between groups.

Cumulative user-minutes = 100 × 10 + 200 × 5 = 2,000 user-minutes.

If 50 users appear in both groups, deduplicate/model episodes accurately; do not treat groups as disjoint when users overlap.

### Bucket Approximation

With 1-minute buckets:

**User-minutes ≈ Σ impacted_users_in_bucket × bucket_duration_minutes**

This is an estimate if counts represent concurrent users in the bucket. Counting any user who appeared at least once during a wide bucket overestimates duration. Document sampling and bucket size.

## 13. Affected Transactions and Attempts

User counts alone do not reflect full business impact.

Also measure:
- failed transaction count;
- delayed transaction count;
- unknown outcome count;
- duplicate/replayed attempt count;
- successful retry count;
- permanently failed business operations;
- affected value/volume where policy permits;
- backlog size and age;
- outstanding reconciliations.

### Example

One user attempts payment four times:
- 2 attempts time out;
- 1 retry attempt succeeds;
- 1 payment intent remains unknown pending reconciliation.

User count = 1; failed attempts = 2; successful retry = 1; unknown transaction = 1. Never report "4 users affected".

For payments or data integrity, the number of unknown transactions may outweigh raw user counts.

## 14. Partial Degradation and Impact Severity

A service outage may affect only:
- one operation;
- one region;
- one tenant;
- one client version;
- one payment method;
- a feature-flagged traffic slice;
- one transaction type;
- users with a specific entitlement.

### Segmenting Impact

| Dimension | Example |
| --- | --- |
| Region/zone | Region A fails, Region B healthy. |
| Tenant/account | A group of enterprise tenants. |
| Client version | App version 5.2. |
| Operation/journey | Checkout create-order, login, search. |
| Dependency/provider | Payment provider X. |
| Feature | Feature flag Y enabled. |
| User type | Guest, authenticated, admin. |
| Business tier | Standard, premium, regulated cohort. |

Never use aggregate availability to conclude all users are fine. Segments require owners and privacy guardrails; avoid exploding cardinality or placing raw user IDs in labels.

## 15. Cohorts and Denominators Over Time

Populations shift continuously. The 10:00 denominator differs from 10:30 due to traffic peaks, regional rollouts, or campaigns.

### Appropriate Cohorts

- users active during the incident window;
- users attempting the affected journey;
- eligible users in the affected region;
- accounts transacting in the time window;
- devices running the faulty version;
- users in the rollout/feature exposure group.

### Reports Should State

- cohort definition;
- observation window;
- denominator source;
- identity grain;
- inclusions/exclusions;
- late-arriving events;
- sampling/coverage;
- timezone.

Never use total registered accounts as the denominator when only a fraction were active or eligible during the incident window.

## 16. Counting Customers/Accounts in B2B Environments

In B2B/SaaS, one tenant may contain hundreds of users. Executives typically need both:
- number of impacted tenants/accounts;
- number of users inside those tenants;
- number of tenants with critical workflows affected;
- full vs. partial tenant impact;
- impact duration per tenant;
- business tier/contractual exposure where permitted.

### Example

12 enterprise tenants affected:
- 3 tenants completely lose checkout for 15 minutes;
- 5 tenants suffer high latency for 30 minutes;
- 4 tenants see one payment method fail.

Reporting "12 tenants affected" does not replace classifying impact type and duration. Count distinct tenants and end-users within tenants as separate metrics.

## 17. Anonymous Users, Bots, and Internal Traffic

### Anonymous Users

When only cookie/session IDs exist, call the metric "unique anonymous sessions/identifiers observed"—never claim unique human people. One person uses multiple browsers; multiple people share one device.

### Bots and Automated Clients

- filter bot/test traffic using owned rules;
- track bot impact separately when bots represent customer integrations or partner workloads;
- do not discard customer automation as internal noise;
- version filtering rules.

### Internal Traffic

Internal users may be canary/test runs or employees. Separate them when measuring external customer impact, yet keep them if internal workflows are critical or reportable. Never delete raw evidence.

## 18. Data Sources for Measuring User Impact

| Source | Used For | Limitations |
| --- | --- | --- |
| **SLI/request telemetry** | Failed/slow requests, operations, regions. | Requests do not equal users. |
| **Business events/ledgers** | Order/payment/completion outcomes. | Eventual consistency, corrections. |
| **Product analytics** | Sessions, journey steps, cohorts. | Sampling, consent, identity stitching. |
| **Synthetic monitoring** | User journey availability. | Probes do not represent every user. |
| **Support/CRM** | Reports, complaints, affected accounts. | Reporting bias, duplicate tickets. |
| **Identity/account registry** | User/account mappings. | Permissions, privacy, stale mappings. |
| **Queue/event platforms** | Delayed messages and backlogs. | Consumer ack does not guarantee business completion. |
| **Provider status/APIs** | Dependency impact and delivery. | External status can be coarse. |
| **Client telemetry** | App versions, device/network symptoms. | Offline/buffered events, sampling. |

Pick sources based on the impact condition. If a critical journey emits no business events or correlation IDs, treat that as an observability gap needing corrective action.

## 19. Reconciling Multiple Sources Without Double-Counting

One user may appear in:
- failed request logs;
- product analytics events;
- support tickets;
- business transaction records;
- synthetic cohorts.

Never add unique counts across separate sources if identities overlap.

### Reconciliation Process

1. Identify grain and identity key for each source.
2. Lock incident scope, time window, and impact condition.
3. Normalize timezones/event times.
4. Map IDs using approved identity mappings.
5. Deduplicate by identity + incident + impact episode.
6. Separate confirmed from potentially impacted.
7. Cross-check transaction/business outcomes.
8. Log unmatched/unknown identities.
9. Report confidence, coverage, and source contributions.
10. Preserve per-source counts so reviewers can verify merges.

Without reliable cross-source mapping, report source counts separately rather than inventing a false precision total.

## 20. Missing Data, Sampling, and Uncertainty

Affected user counts are often estimates due to telemetry sampling or missing identities.

### Sources of Bias

- client events dropped while offline;
- sampling discarding part of traffic;
- expired log retention;
- analytics consent blocking collection;
- unstitchable anonymous identities;
- collector lag or drops;
- mobile apps shipping delayed events;
- duplicate retries;
- support hearing only from users proactive enough to file tickets;
- low traffic causing wide ratio swings.

### Reporting Approaches

- exact count when source coverage is full and dedup is reliable;
- lower bound when only confirmed users are known;
- estimate/range when applying sampling/expansion factors;
- unknown when evidence cannot support an estimate;
- coverage/data freshness alongside every count.

Never scale up a sample count by a multiplier if sampling is non-random or the cohort is unrepresentative.

## 21. Privacy and Data Minimization

Measuring impact does not justify collecting unrestricted personal identities.

### Principles

- collect only the identity grain required;
- prefer pseudonymous or stable incident-scoped identifiers;
- never put emails, phone numbers, payment details, or raw user IDs into metric labels;
- restrict access to identity mappings;
- aggregate by cohort whenever sufficient for decisions;
- enforce policy-compliant retention;
- redact before sharing timelines/postmortems;
- document dataset purpose and owner;
- never infer identities via IP/device fingerprinting without authorization.

Executive updates typically need only user/account counts and impacted segments. Keep technical evidence behind restricted access. If customer outreach is required, follow workflows approved by Customer Support, Business, and Privacy owners.

## 22. Per-User vs. Per-Incident Durations

### Incident-Level Customer Impact Window

**Impact window = last confirmed impact time − first confirmed impact time**

Describes the overall window during which the incident caused user-visible impact. Note if start/end are estimated or intervals.

### Per-User Cumulative Exposure

**User exposure duration = sum of intervals where that user met the impact condition**

If a user suffered multiple disruptions, sum episode durations per rules. Avoid reporting first-to-last span across healthy gaps without explanation.

### Service-Level Degraded Duration

**Service degraded duration = service recovery verified − service degradation started**

Measured against SLI/service criteria; may differ from the impact window.

### Never Multiply Unique Users by the Impact Window for User-Minutes

That product holds only if every user remained continuously impacted for the entire window. In reality, cohorts enter and leave over time.

## 23. Example Impact Metric Calculation

Suppose a checkout incident has the following data:
- 10:00–10:10: 400 unique users with failed attempts;
- 10:10–10:20: 650 unique users with failed attempts, 250 of whom already appeared in the prior bucket;
- 10:20–10:30: 300 unique users with failed attempts, 100 of whom already appeared in the prior two buckets;
- eligible checkout users in window: 5,000;
- peak concurrent impacted estimate: 520;
- impact onset evidence: 10:02;
- last failed transaction evidence: 10:27;
- technical recovery verified: 10:22;
- residual pending transactions resolved: 10:35.

### Calculations

- Unique impacted users = 400 + (650 − 250) + (300 − 100) = 1,000.
- Exposure ratio = 1,000 / 5,000 × 100% = 20%.
- Customer impact window (first to last event) = 25 minutes (10:02 to 10:27).
- Service degraded duration must be computed from service degradation start to technical recovery; do not blindly assume 10:02 if the service SLI breached elsewhere.
- Business residual impact continued until 10:35.
- Peak concurrent estimate = 520 per bucket-level concurrency method.

If you only had per-bucket unique counts without knowing overlap, you could not compute an exact total of 1,000. This example assumes exact identity overlap was resolved. If overlap is approximate, label the total as estimated.

## 24. User-Minutes Example with Intermittent Impact

Over 15 minutes:
- minutes 0–5: 100 concurrent impacted users;
- minutes 5–10: 60 users;
- minutes 10–15: 20 users.

Assuming these are concurrent unique counts per non-overlapping bucket, estimated user-minutes:
- 100 × 5 = 500;
- 60 × 5 = 300;
- 20 × 5 = 100;
- total = 900 user-minutes.

Incident-wide unique users may be fewer than 180 if the same users span multiple buckets. User-minutes measures total exposure, not unique people.

## 25. Exposure Ratio and Impact Rate

Ratios are only meaningful when numerator and denominator share matching semantics.

### Ratios

- **User impact rate:** unique impacted users / eligible unique users.
- **Account impact rate:** impacted accounts / eligible accounts.
- **Transaction failure rate:** failed business transactions / attempted business transactions.
- **Session impact rate:** impacted sessions / eligible sessions.
- **Journey completion loss:** baseline completion minus observed completion for the same cohort/window.

### Baseline Comparison

When traffic shifts by hour/day, baselines must match:
- service/journey;
- region/cohort;
- day/time pattern;
- denominator;
- release/feature state where relevant.

Never compare Monday 10:00 against Sunday 10:00 without adjusting for traffic profile differences.

## 26. Repeat Impact and Retry Burden

One user can suffer multiple failures without raising the unique user count.

Also measure:
- failed attempts per impacted user;
- retry count;
- repeat impact episodes;
- time between failures;
- successful retry rate;
- abandoned journey rate;
- unresolved transaction count;
- support contacts per impacted account.

### Example

1,000 users are impacted, generating 8,000 failed attempts. The average is 8 attempts/user if evenly spread, yet failures may concentrate in a small subset. Inspect percentiles/distributions, not just means.

Retry burden can amplify service load and prolong incidents. It can also trigger duplicate side effects if idempotency is missing.

## 27. Customer Impact by Severity and Critical Journey

Severity must not rely solely on raw user counts.

Consider:
- proportion of population affected;
- number of critical accounts/tenants;
- journey type;
- unavailable vs. degraded vs. incorrect impact;
- data integrity/security exposure;
- duration and recurrence;
- availability of workarounds;
- business/contractual obligations;
- geographic/regulatory scope per policy.

A bug hitting 10 users that corrupts data or blocks critical transactions may warrant higher severity than mild latency affecting many users.

## 28. Dashboard for Impact Duration and Affected Users

### Suggested Panels

1. Customer impact window and confidence.
2. Service degraded duration vs. incident duration.
3. Unique impacted users/accounts per incident.
4. Confirmed vs. potentially impacted.
5. Peak concurrent impacted users.
6. Cumulative user-minutes.
7. Exposure ratio across eligible cohorts.
8. Affected transactions, attempts, unknown outcomes.
9. Impact by region/tenant/client version/journey.
10. Per-user episode duration distribution where permitted.
11. Last impact event and residual backlog.
12. Data coverage, sampling, identity stitch rate, and freshness.

### Dashboard Annotations

Annotate:
- impact onset/end estimates;
- mitigation applied/verified;
- deployment/config changes;
- cohort expansion/contraction;
- business recovery;
- data backfills/reconciliation;
- metric definition/version changes.

### Aggregation Caution

Never sum distinct users across regions if users move or access multiple regions. Use a global dedup key or report regional counts separately while noting unknown overlap.

## 29. Incident Updates: Reporting Impact Responsibly

### Update Template

~~~text
INC-902 | 10:30 ICT | STATUS: MITIGATING

Customer impact
- 1,000 unique checkout user IDs confirmed in current analysis.
- 12 enterprise accounts have at least one affected transaction.
- Impact onset evidence: between 10:00 and 10:02 ICT.
- Latest failed transaction observed: 10:27 ICT.
- 300 payment intents remain under reconciliation.

Service status
- Technical SLI returned to target at 10:22 ICT.
- Residual business impact may continue until pending intents are reconciled.

Data quality
- Counts are based on authenticated user IDs and business events.
- Anonymous sessions are reported separately and are not included in unique-user total.

Next update
- 10:45 ICT or earlier if scope changes.
~~~

Numbers are hypothetical. While figures remain fluid, write "at least", "estimated", "verifying", or an interval. Never present exact counts when identity stitching or sampling is unreliable.

## 30. Runbook for Investigating User Impact

1. Identify incident ID, service, journey, severity, and scope.
2. Align on the impact condition with Service/Business Owners.
3. Choose the identity grain: user, account, session, device, or transaction.
4. Define eligible population and observation window.
5. Gather first/last known good and first/last bad evidence.
6. Collect business events, request telemetry, synthetics, support, and provider evidence.
7. Normalize timezones/event times and handle late events.
8. Deduplicate identities within the incident window.
9. Separate confirmed, potential, and unknown impact.
10. Segment by region, tenant, client version, and operation.
11. Calculate impact window, user count, account count, transaction count, and exposure ratio.
12. Estimate peak concurrent and user-minutes if data supports it.
13. Check residual impact after technical recovery.
14. Document privacy/data-quality limitations and confidence.
15. Update IC/Business/Comms on cadence.
16. Save queries, source references, and metric definitions in the incident record.

Never start by running a user-count query before agreeing on the impact condition and denominator. An accurate query over the wrong population still yields the wrong conclusion.

## 31. Roles and Responsibilities for Measuring Impact

| Role | Responsibility |
| --- | --- |
| **Incident Commander** | Confirms scope/severity, coordinates response, and requests impact updates. |
| **Service Owner** | Defines technical service impact and SLIs. |
| **Business Owner** | Defines journeys, eligible populations, and business outcomes. |
| **Data/Analytics Owner** | Identity grain, dedup, cohorts, denominators, and query quality. |
| **Observability Owner** | Telemetry coverage, freshness, sampling, and metric pipelines. |
| **Customer Support** | Customer reports, affected account evidence, and contact patterns. |
| **Privacy/Security Owner** | Access, minimization, sensitive data, and exposure classification. |
| **Communications Lead** | Tailors verified impact messaging to audiences. |
| **Scribe** | Records impact timestamps, sources, confidence, decisions, and changes. |

One person can cover multiple roles in small incidents, yet someone must explicitly verify figures and hold authority to share identifying details.

## 32. Case Study 1 — Only One Region Affected

Checkout in Region A fails 100%; Region B is normal. Global dashboard availability stays at 99.7%.

### Analysis

- segment by region and journey;
- denominator is eligible checkout users in Region A;
- count unique users/accounts in A;
- compare failed transactions against total attempts;
- check if users fell back to B;
- distinguish users whose retries succeeded vs. pending states;
- compute the impact window specifically for Region A.

Never use a global aggregate to downplay impact when an entire cohort is down.

## 33. Case Study 2 — High Latency Where Requests Eventually Succeed

Search latency jumps from 200 ms to 8 seconds. Many users retry; some abandon the journey.

### Analysis

- distinguish degraded from unavailable;
- measure p50/p95/p99 latency;
- count unique users experiencing journey latency above SLO;
- count abandoned sessions and retry attempts;
- measure completion rate;
- define a user-visible threshold;
- do not count every slow request as a unique user.

A request can be slow while the user still finishes; the impact contract must reflect real thresholds.

## 34. Case Study 3 — One User Counted Multiple Times Across Devices

A customer signs in on web and mobile; each device carries a different installation ID. Dashboards report 2,000 affected devices.

### Analysis

- retain device count;
- if approved identity mappings exist, compute unique authenticated users separately;
- never stitch anonymous devices without a mapping;
- report stitch coverage rate;
- never substitute device count for user count;
- protect mappings and share only aggregates.

## 35. Case Study 4 — Customer Impact Continues After Service Recovery

The API turns healthy at 10:20, yet a notification queue backlog delays alerts until 10:45. Users who initiated transactions earlier have not received outcomes.

### Analysis

- service recovery at 10:20;
- residual impact via notification journey until 10:45;
- measure delayed transactions/notifications;
- identify affected users/accounts from business events;
- verify delivery and reconciliation;
- close customer impact only when the workflow meets contract outcomes.

Never close the impact window solely because the API health check turned green.

## 36. Case Study 5 — Anonymous Traffic and Incomplete Identity

A public site fails for unauthenticated visitors. Web analytics has session IDs but no user IDs.

### Analysis

- report unique anonymous sessions observed;
- do not call them unique people;
- supplement with synthetic checks and request counts;
- note consent/sampling coverage;
- provide an estimated range if a valid method exists;
- keep authenticated user counts separate;
- never infer identity via IP fingerprinting.

## 37. Case Study 6 — Payment Timeouts with Unknown Outcomes

1,500 users attempt payment; 400 requests time out. The ledger confirms 250 uncommitted, 100 committed despite response timeout, and 50 undetermined.

### Analysis

- unique users differ from transaction attempts;
- keep the 50 unknown in a separate group;
- never auto-retry the 100 committed transactions;
- Payments Owner verifies ledger/provider state;
- count affected users/accounts by identity;
- report transaction outcomes separately;
- customer impact may persist through reconciliation.

## 38. Case Study 7 — One Tenant Completely Locked Out

An enterprise tenant has 600 seats; none of its users can access the product due to an entitlement sync failure, while all other tenants are healthy.

### Analysis

- affected account count = 1;
- potentially eligible users = 600 seats, though active/attempting users may be fewer;
- count confirmed impacted users from evidence;
- report tenant-level impact separately;
- verify entitlement recovery and user access;
- do not turn 600 seats into 600 confirmed users without evidence.

## 39. Case Study 8 — Intermittent and Recurring Impact

A cohort sees errors 10:00–10:05, recovers 10:05–10:20, then errors again 10:20–10:25.

### Analysis

- customer impact window = 25 minutes from first to last impact;
- confirmed affected episodes = two intervals;
- cumulative exposure = 10 minutes for users hit by both episodes;
- count unique impacted users once;
- log recurrence event separately;
- investigate whether the first mitigation only masked symptoms briefly.

Never report "continuously unavailable for 25 minutes" if an actual recovery occurred in between.

## 40. Metric Contract for Impact Duration and Affected Users

### Required Fields

| Field | Content |
| --- | --- |
| Metric name | Customer impact window, impacted users, user-minutes… |
| Definition | Condition qualifying as impact. |
| Grain | User, account, session, device, transaction, or bucket. |
| Population | Eligible identities/journeys. |
| Start/end | Event boundaries and timezone. |
| Deduplication | Identity key, episode rules, and overlap handling. |
| Inclusion/exclusion | Bots, tests, internal traffic, anonymous, potential impact. |
| Source of truth | Business events, telemetry, analytics, support. |
| Missing data | Lower bound, estimate, unknown, and confidence. |
| Privacy | Pseudonymization, access, retention. |
| Owner/version | Owner and definition version. |

### Sample Contract YAML

~~~yaml
metric_id: "incident.customer_impact_users.v1"
name: "Confirmed unique impacted users"
definition: "Distinct eligible user identities with at least one confirmed failed checkout journey during the incident window"
grain: "pseudonymous_user_id"
incident_scope:
  service: "checkout"
  journey: "create-order"
  regions: ["region-a"]
population:
  denominator: "unique eligible users who attempted checkout in the same window and scope"
  source: "approved business event dataset"
impact_condition:
  - "checkout journey failed and no successful completion in the journey window"
start_event: "first confirmed impacted business event"
end_event: "last confirmed impacted business event"
deduplication:
  key: "incident_id + pseudonymous_user_id"
  count_once_per_incident: true
inclusion:
  - "authenticated eligible users"
exclusion:
  - "synthetic test identities"
  - "known internal test accounts"
uncertainty:
  anonymous_sessions: "reported separately"
  incomplete_identity_mapping: "coverage reported"
privacy:
  raw_identifiers_in_dashboard: false
  access: "restricted analytics role"
owner: "Business Data Owner"
definition_version: 1
~~~

Adapt this sample contract to your organization's actual schemas, policies, and semantics. Never expose raw user IDs in dashboards merely for query convenience.

## 41. Calculation and Interpretation Exercises

### Exercise A — Distinct Users

Three buckets show 100, 150, and 90 unique session IDs; overlaps between consecutive buckets are 40 and 30. Can you determine unique people?

*Hint:* You can only calculate unique session IDs under the given mapping; you cannot assert unique people if sessions do not map to users. You also need the overlap between bucket 1 and bucket 3 to compute an exact union.

### Exercise B — Impact Window

Service degraded from 09:55 to 10:30; first customer failure at 10:02; last failed transaction at 10:41; business reconciliation finished at 10:50. How do you report the milestones?

*Hint:* Service degradation duration 35 minutes; customer impact window at least 39 minutes; residual business recovery until 10:50. Report each boundary separately.

### Exercise C — User-Minutes

Bucket 1 has 40 concurrent impacted users for 5 minutes; Bucket 2 has 20 users for 5 minutes. Estimate user-minutes?

*Hint:* 40×5 + 20×5 = 300 user-minutes if counts are concurrent estimates and buckets do not overlap in time.

### Exercise D — Exposure Ratio

500 unique users are impacted out of 4,000 eligible users attempting the journey. What is the impact rate?

*Hint:* 12.5%. Verify numerator and denominator share the same identity grain, cohort, and window.

### Exercise E — 30-Minute Game Day

Assign roles: IC, Service Owner, Business Owner, Data Analyst, Observability, Support, Privacy Owner, and Scribe. The facilitator introduces injects:

1. **Minute 0:** Checkout error rate spikes in Region A.
2. **Minute 3:** Dashboard shows 700 failed requests; an executive asks for user count.
3. **Minute 6:** Analytics shows 250 session IDs; business events show 180 user IDs.
4. **Minute 9:** Some users retry successfully; some payment outcomes are unknown.
5. **Minute 12:** Region B is normal; global availability stays high.
6. **Minute 15:** Service SLI returns to target, yet a queue backlog remains.
7. **Minute 18:** Support has 12 tickets from 5 enterprise accounts.
8. **Minute 21:** Identity mapping stitches only part of anonymous sessions.
9. **Minute 24:** Team calculates unique users, accounts, sessions, transaction outcomes, and user-minutes with confidence.
10. **Minute 27:** Privacy Owner reviews audiences and shareable data.
11. **Minute 30:** IC presents customer impact window, residual impact, data quality, and next update.

### Evaluation Criteria

- Were the right grain and denominator selected?
- Did the team avoid equating failed requests with users?
- Did they deduplicate and explain overlaps?
- Did they separate confirmed/potential/unknown?
- Did they separate service recovery from business recovery?
- Did they measure impact by cohort/region?
- Did they state uncertainty and data coverage?
- Did they protect identity data?

## 42. Pre-Publication Checklist for Impact Metrics

### Definitions and Time

- [ ] Impact condition is defined by journey/business outcome.
- [ ] Incident, service, and customer impact durations are separated.
- [ ] Start/end have evidence, timezones, and confidence.
- [ ] Intermittent episodes and residual impact are handled.
- [ ] Technical recovery is separated from business recovery.

### Counting and Population

- [ ] User/account/session/device/transaction grain is clear.
- [ ] Denominator matches grain, cohort, and window.
- [ ] Deduplication and identity stitching follow policy.
- [ ] Confirmed/potential/unknown are separated.
- [ ] Rules exist for anonymous/bot/internal traffic.
- [ ] Per-bucket distinct counts are not wrongly summed as global uniques.
- [ ] Request/attempt/transaction counts are not labeled as users.

### Data Quality and Privacy

- [ ] Sampling, missing data, late events, and freshness are documented.
- [ ] Exact/approximate/estimated counts are distinguished.
- [ ] Source of truth and query references are saved.
- [ ] Privacy, access, retention, and redaction are verified.
- [ ] Dashboards do not expose raw identities.
- [ ] Owner/version/definition are recorded.

## 43. Common Anti-Patterns

| Mistake | Consequence | Proper Practice |
| --- | --- | --- |
| Calling failed requests affected users. | Exaggerates or miscounts impact. | Pick identity grain and deduplicate. |
| Summing per-bucket unique users. | Double-counts users spanning buckets. | Compute union of identity sets. |
| Using incident duration as customer impact duration. | Misstates exposure length. | Separate declared/resolved, service, and user impact. |
| Calling session IDs unique people. | Overclaims beyond evidence. | Report unique sessions observed. |
| Using registered users as denominator. | Rate fails to reflect eligible population. | Use active/eligible journey cohort. |
| Merging confirmed and potential impact. | Blurs evidence vs. exposure. | Report both groups separately. |
| Multiplying unique users by impact window for user-minutes. | Overestimates exposure. | Use episode/bucket concurrency. |
| Closing impact when health checks turn green. | Misses backlogs and transaction residuals. | Verify business recovery. |
| Stitching identities by IP fingerprint. | Privacy risk and false links. | Use approved mappings. |
| Summing numbers across sources. | Double-counting. | Reconcile using stable IDs. |
| Dropping unknown transactions. | Hides data/business risk. | Report unknown outcomes separately. |
| Giving exact counts under unclear sampling. | False precision. | Report range/estimate and coverage. |
| Watching only global aggregates. | Misses region/tenant/client cohorts. | Segment impact cleanly. |
| Setting severity by user count alone. | Misses data loss/security/critical journeys. | Combine impact type, criticality, and duration. |

## 44. Postmortems and Improving Impact Measurement

Postmortems should evaluate whether the organization knew who was impacted, for how long, and what residual impact remained after technical recovery.

### Post-Incident Review Questions

1. Did the impact condition reflect user-visible/business outcomes?
2. Did start/end boundaries have evidence and confidence?
3. Was incident duration substituted for customer impact window?
4. Were grain and denominator consistent?
5. Was there double-counting from session/device/region overlap?
6. Did identity stitching track coverage and privacy controls?
7. How did sampling/late events/missing data affect counts?
8. Were confirmed/potential/unknown separated?
9. Were service recovery and business recovery confirmed separately?
10. Were user-minutes based on proper concurrency/episode data?
11. Were support/customer reports reconciled?
12. Did dashboards segment critical cohorts?
13. Did impact metrics have owners/versions/query references?
14. Which corrective actions improve instrumentation or identity coverage?

### Sample Actions

| Finding | Corrective Action | Verification |
| --- | --- | --- |
| Only request counts available, no user grain. | Add policy-compliant pseudonymous journey identity. | Controlled journey test and coverage audit. |
| Session counts summed with overlap. | Incident-wide distinct logic and overlap tests. | Synthetic multi-session test. |
| Residual business impact unmeasured. | Add queue/pending/reconciliation events. | Recovery Game Day. |
| Anonymous traffic unclear. | Separate session metrics and identity coverage. | Analytics data-quality review. |
| No region/tenant segmentation. | Standardize bounded cohort dimensions. | Region/tenant impact drill. |
| Exact counts from sampled telemetry. | Add sampling metadata and estimate bounds. | Sampling simulation. |
| Dashboard exposes raw identities. | Aggregate/pseudonymize and restrict access. | Privacy review. |
| Impact end lacks evidence. | Define business recovery criteria and observation window. | End-to-end recovery test. |

Every action needs an owner, deadline, acceptance criteria, evidence, and review date. Never blame analysts for missing counts if the system emits no events or no authorized mapping exists.

## 45. Key Takeaways

**Tracking impact must clearly answer who was affected, in what unit, over what interval, and with what certainty.** Separate incident duration, service degradation duration, customer impact window, and individual exposure duration. Distinguish unique users, accounts, sessions, devices, requests, attempts, and transactions; match denominators by grain, cohort, and window. Deduplicate via approved identity keys, report anonymous/potential/unknown separately, and never sum per-bucket or unreconciled multi-source counts. Measure peak concurrent users, user-minutes, exposure ratios, and transaction outcomes where data permits; handle intermittent impact and residual business impact after technical recovery. Document sampling, missing data, late events, confidence, and privacy controls. **Good impact figures carry metric contracts, sources, scope, owners, and clear limits so the Incident Commander, Business Owner, and Communications Lead can decide wisely without exaggerating or hiding real harm.**
