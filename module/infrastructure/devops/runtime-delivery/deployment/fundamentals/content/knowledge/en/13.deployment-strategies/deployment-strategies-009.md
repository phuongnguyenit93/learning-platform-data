# Comparing Traffic-Based Canary with User-Group Rollout

When introducing a new version into production, operations teams typically want to limit how many requests or users are initially exposed. Two common rollout patterns exist: routing a percentage of traffic to the new version, or selecting a specific group of users to receive the new version. Both enable partial releases, yet they control risk along different units.

**Traffic-based canary** adjusts the proportion of requests or connections routed to the new version. **User-group rollout** assigns a cohort of users, tenants, or accounts to the new version and keeps that group consistent during testing. Which approach to choose depends on application type, coupling between requests, user identification capabilities, and how impact is measured.

## 1. How Does Traffic-Based Canary Work?

Traffic-based canary exposes the new version to a portion of traffic while the stable version handles the remainder. The router can use weighted load balancing, service mesh, ingress controller, or gateway to tune percentages.

For instance, the team may start with 99% of requests to stable and 1% to canary. If metrics stay within acceptable thresholds, the team raises the share to 5%, 10%, 25%, 50%, and completes rollout. If errors spike, the team stops increasing the share and shifts traffic back to stable.

```mermaid
flowchart TD
    A[Incoming requests] --> B[Traffic router]
    B -->|99%| C[Stable version]
    B -->|1%| D[Canary version]
    C --> E[Compare metrics by version]
    D --> E
    E --> F{Guardrails pass?}
    F -->|Yes| G[Increase canary weight]
    G --> B
    F -->|No| H[Stop rollout and route to stable]
```

Percentages are distribution targets over a sufficiently large request set, not a guarantee that every small batch of requests hits that exact ratio. If the router splits by connection, a single connection can carry many requests; actual request counts reaching each version may diverge noticeably from connection weights. Know precisely what unit the router balances before analyzing results.

Traffic-based canary generally fits APIs or services with relatively independent requests, where large request volumes can be observed to compare errors and latency between versions. However, if a single user's requests depend on one another or on sessions, randomly splitting every request can bounce one user back and forth between two versions.

## 2. How Does User-Group Rollout Work?

User-group rollout picks a predefined group or assigns a consistent cohort to the new version. For example, internal employees, preview opt-in accounts, or 5% of selected tenants receive the new version while remaining users stay on stable.

The selected group can be identified by:

- Authenticated tenant or organization ID.
- Cohorts managed in an experimentation or feature management system.
- Internal, partner, or preview opt-in customer accounts.
- Buckets derived from a stable identifier, such as a hash of user ID or tenant ID.
- A verified attribute such as region or account tier, when relevant to the test.

The router or application layer assigns groups consistently. Every request from a user or tenant in the cohort routes to the new version per policy. Cohort assignment must rest on trusted identity; never allow clients to set arbitrary headers to access preview versions.

```mermaid
flowchart TD
    A[Incoming request] --> B[Authenticate identity]
    B --> C[Resolve user or tenant cohort]
    C --> D{In rollout cohort?}
    D -->|Yes| E[New version]
    D -->|No| F[Stable version]
    E --> G[Measure outcomes by cohort]
    F --> G
```

User-group rollout is especially useful when user experience must stay consistent across multiple requests, when features tie to accounts or tenants, or when teams want feedback from a defined user group. The share of selected users does not necessarily equal the share of traffic they generate.

## 3. Core Difference: The Unit of Rollout Control

Both approaches may start at a small percentage, yet that percentage measures different things.

| Criterion | Traffic-Based Canary | User-Group Rollout |
|---|---|---|
| Allocation unit | Requests or connections | Users, tenants, accounts, or cohorts |
| Selection method | Router splits traffic via weights or algorithms | System maps identities into stable cohorts |
| Consistency | Can vary between requests if split per request | Typically preserves the same version per identity throughout testing |
| Primary goal | Evaluate the version under a slice of production load | Evaluate impact on a defined group of users |
| Measurement | Compare request count, error rate, latency, and saturation by version | Compare behavior, completion rate, and feedback by cohort |
| Representativeness risk | Request sample may miss certain user types or business flows | Selected cohort may not represent the entire user base |
| Fits best for | Independent-request APIs, load testing, and technical stability | Sessions, multi-step workflows, multi-tenant apps, and account-scoped features |

For example, routing 5% of requests to canary does not mean 5% of users see only the new version. One user might send 100 requests, with some hitting stable and some hitting canary. Conversely, picking 5% of tenants routes all their requests to the new version, yet if those tenants generate heavy usage, canary may receive far more than 5% of total traffic.

## 4. Pros and Cons of Traffic-Based Canary

### Advantages

**Direct load control:** teams can adjust the proportion of requests hitting the new version and observe behavior as load rises. Useful for catching defects triggered only at higher concurrency or throughput.

**Easy to automate:** routers typically support backend weights, allowing pipelines to adjust traffic via policy. Pairs naturally with automated guardrails on error rate, latency, or saturation.

**No user list required:** for APIs with independent requests or without identity-bound experiences, splitting traffic can be simpler than building cohorts.

**Measures technical behavior by version:** when telemetry tags versions properly, teams can compare canary error rates and latencies against stable over the same period.

### Limitations

**No consistent experience guaranteed:** when split per request, one session can cross two versions. This can break workflows relying on local sessions, local caches, or instance-memory state.

**Request share does not equal user share:** a small cohort of high-activity users may generate most canary traffic, or vice versa.

**Traffic samples may be unrepresentative:** 1% of random requests over a short window may omit rare flows, large tenants, special payloads, or peak hours.

**Connection-level distribution can skew:** sticky connections, HTTP/2 multiplexing, or long-lived connections cause actual request ratios to diverge from configured weights.

**Business impact can be hard to attribute to users:** without cohort or transaction identifiers, teams may know the new version errors without knowing which users were affected or how their journeys changed.

## 5. Pros and Cons of User-Group Rollout

### Advantages

**Consistent experience:** the same user or tenant stays on their assigned version across requests, reducing mid-workflow version splits.

**Targeted testing:** teams can select internal staff, opt-in customers, specific tenants, or a region to validate new functionality and gather feedback.

**User-outcome measurement:** enables comparing workflow completion rates, conversions, support tickets, or feedback between test cohorts and control groups.

**Scoped blast radius:** if a feature misbehaves, cohorts can be removed from the new version without changing routing for everyone else.

### Limitations

**Requires trusted identity:** the system must authenticate users or tenants and preserve stable assignments. This adds requirements for identity, feature management, and routing logic.

**Cohorts may be unrepresentative:** internal staff or preview users often behave and expect differently from typical customers. Good results in a small cohort do not guarantee safety across all segments.

**User count does not equal load:** 5% of tenants can account for 40% of traffic if they are major customers. Size capacity for actual request load, not cohort headcount.

**Requires cohort lifecycle management:** assignments, consent, test expirations, removals, and users switching tenants need explicit rules.

**Can create diverging data and behavior:** if the new version writes data differently, cohorts may leave state that stable cannot handle if users move back. Evaluate data and API compatibility.

## 6. Consistency of Assignment and Sessions

In group rollouts, assignment must be stable. Cohorts can be stored in an experimentation system or computed deterministically via stable hashing of identifiers. For example, the system might map a tenant ID hash into 100 buckets and route selected buckets to the new version.

If cohort membership shifts between requests, users may flip back and forth between stable and canary. That yields an inconsistent experience and complicates analysis. Define when assignment happens, its lifetime, how unauthenticated users are handled, and how assignments stay intact when rollout rules update.

Sticky sessions and cohort assignment are related yet distinct:

- **Sticky session** attempts to keep one session or connection on the same backend.
- **Cohort assignment** determines which rollout group a user or tenant belongs to.

Sticky sessions do not guarantee that a user opening multiple sessions stays in the same cohort. If tenant-level consistency is needed, bind assignment to the authenticated tenant ID rather than individual browser cookies.

Avoid using raw emails, names, or personal data directly as routing keys when stable internal IDs exist. Protect assignments against client tampering and exclude sensitive identifiers from metric labels.

## 7. Representativeness and Measurement

Canary is only valuable when observed samples adequately reflect conditions the new version will face in broader rollout. Account for sample size, observation duration, and workload diversity.

For traffic-based canary, monitor:

- Actual requests reaching each version, not just configured weights.
- Error rate, timeouts, p50/p95/p99 latencies, and saturation by version.
- Distribution across paths, methods, request types, regions, and load hours.
- Retry rates, dependency errors, and request-level business metrics.
- Behavior under peak load or seasonal cycles.

For user-group rollout, monitor:

- Actual users/tenants per cohort and the traffic volume they generate.
- Similarity between the test cohort and target user population.
- Workflow completion rates, per-user errors, feedback, and support tickets.
- Outcomes segmented by tenant size, region, or account type where valid.
- Longer-term impacts spanning multiple sessions or days, not just first requests.

In both cases, compare canary against stable over identical time frames and comparable workloads. If canary receives mostly lightweight reads while stable handles heavy writes, comparing overall error rates misleads. Segment metrics by operation type and request complexity.

Avoid drawing conclusions from tiny samples. A handful of successful requests does not prove low error rates; for rare flows or high-value transactions, add targeted tests and business guardrails. Account for metric lag as well: some faults surface only after background jobs finish or data reconciles.

## 8. Data Risks and Cross-Version Compatibility

Both traffic-based canary and user-group rollout can keep old and new versions active together. Thus, schemas, APIs, messages, and configuration must stay compatible during the rollout window.

Scenarios to evaluate:

- Canary writes a new field to the database that stable cannot interpret.
- A user in the new cohort starts a workflow, and a subsequent request routes to stable.
- A new producer emits messages old consumers cannot decode.
- A user leaves a cohort after their data was updated into a new format.
- Traffic rolls back to stable after a migration dropped a field the old version still needs.

Mitigate risks using expand–migrate–contract, controlled dual-reads/dual-writes, API contract tests, and idempotency. Routing changes do not undo written data. Before enabling canary, verify what state the new version writes and whether stable can read or process it.

## 9. Combining Traffic-Based Canary and User-Group Rollout

These two approaches are not mutually exclusive. Teams can pick an internal cohort first and cap what fraction of its requests hits canary, or assign a stable set of tenants while gradually adding more tenants to the rollout.

A combined sequence might look like:

1. Start with internal staff or opt-in tenants, routing all requests of this cohort to canary.
2. Verify functionality, long workflows, sessions, and user feedback.
3. Expand the cohort to a representative set of tenants while capping total canary traffic.
4. Track both tenant count and actual request share so one large tenant does not overload canary.
5. Once experience and load evidence hold, expand cohorts or raise weighted traffic incrementally.
6. Complete rollout when both technical guardrails and business criteria pass.

Combining both controls who tests and how much load the new version receives simultaneously. However, it increases variables to manage: cohort assignments, routing weights, session affinity, and dashboards. Maintain a single source of configuration truth and tag policy revisions in telemetry.

## 10. Example: Releasing a New Version of an Ordering Platform

Suppose `orders-api:4.0.0` updates the order creation flow and adds a delivery-tracking view. The team needs to confirm two things: whether the API handles production load and whether users complete the new workflow smoothly.

Initially, the team selects internal employees and several opt-in preview tenants. Assignment binds to the authenticated tenant ID so every request within the same tenant reaches version 4.0.0. The team tests order creation, status updates, and history lookups across multiple sessions.

Once functionality stabilizes, the team widens the cohort to representative tenants across varied sizes. Simultaneously, the router caps canary traffic at 5% of total requests. If chosen tenants generate more traffic than expected, weights are lowered or canary capacity is scaled up before proceeding.

Dashboards split stable and canary on error rate, latency, order creation success rate, abandoned orders, and support tickets. If canary latency climbs or workflow completion drops past guardrails, the team stops expansion, reverts cohorts to stable if data remains compatible, and inspects traces. If metrics remain steady across the observation window, more cohorts are added and traffic ramps up.

This example shows user-group rollout validates targeted user experience while traffic-based canary bounds technical load. Both must align with data compatibility checks and rollback plans.

## 11. Criteria for Choosing a Rollout Approach

Use these questions to pick the right allocation unit:

| Question | Prefer Traffic-Based Canary When… | Prefer User-Group Rollout When… |
|---|---|---|
| Are requests independent? | Requests lack session coupling and split cleanly per request/connection | Multiple requests form a workflow needing consistency |
| Is trusted user identity available? | Identity is unneeded or kept out of routing | Authenticated user/tenant identity and cohort assignment exist |
| What is the test objective? | Testing load, latency, errors, and backend behavior | Testing UX, workflows, and per-group outcomes |
| Must users stay on one version? | Not required, or session affinity suffices | Same version must stick per user/tenant |
| Is traffic evenly distributed? | Actual requests per version can be measured and capped | Cohort control is needed despite uneven usage across groups |
| Can data be isolated by group? | Shared data stays compatible across versions | Tenant/cohort boundaries are clear and data isolation is enforceable |

In practice, a team might choose traffic-based canary for high-volume stateless services and user-group rollout for session-heavy apps or account-bound features. If both kinds of evidence are needed, combine them in stages with distinct success criteria per stage.

## 12. Common Mistakes When Selecting a Rollout Unit

**Confusing request share with user share:** 10% of traffic does not mean 10% of users see the new version. Measure both request counts and user/tenant counts when relevant to decisions.

**Splitting requests randomly for stateful workflows:** a user creates data on the new version and queries it on the old version. Use stable cohorts or compatible data design.

**Choosing cohorts with only internal users:** internal groups rarely reflect large tenants, legacy clients, or real business flows. Deliberately expand to representative groups.

**Assigning based on untrusted headers:** clients spoof headers to enter canary. The gateway must authenticate identity and generate internal routing attributes.

**Measuring aggregated metrics:** canary faults get hidden by stable volume or low-traffic cohorts. Segment by version, cohort, and request type.

**Expanding too fast:** increasing traffic or adding tenants before gathering enough samples and observation time. Set appropriate guardrails and windows.

**Ignoring data compatibility:** moving a user back to stable after canary wrote data stable cannot read. Test rollback and compatibility prior to rollout.

## 13. Checklist Before Enabling Canary or User-Group Rollout

Before starting, the deployment team should verify:

- [ ] Allocation unit is explicitly defined as request, connection, user, tenant, or cohort.
- [ ] Configured weights are distinguished from actual request share and user count.
- [ ] Router and assignment algorithm behave deterministically and traceably.
- [ ] User/tenant attributes are authenticated; clients cannot bypass controls to select versions.
- [ ] Stable and canary are compatible across schemas, APIs, messages, and configs during overlap.
- [ ] Canary capacity suffices for actual traffic, including high-usage tenants or groups.
- [ ] Dashboards separate technical and business metrics by version/cohort.
- [ ] Minimum sample sizes and observation windows precede any percentage or cohort increase.
- [ ] Guardrails, stop conditions, rollback routing, and owners are established.
- [ ] Retries apply only to safely retryable requests; long sessions and workflows preserve consistency.
- [ ] Identity data is protected and omitted from inappropriate metric labels.
- [ ] Routing policies are versioned, audited, and reversible to prior configs.

Traffic-based canary controls the load hitting a new version; user-group rollout controls who experiences that version. Picking the right allocation unit, keeping assignments and routing consistent, measuring separately by version/cohort, and checking data compatibility enable partial rollouts to yield trustworthy evidence before system-wide expansion.
