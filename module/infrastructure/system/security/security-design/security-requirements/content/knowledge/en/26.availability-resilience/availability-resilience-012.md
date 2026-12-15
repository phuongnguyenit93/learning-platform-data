# Denial-of-service defense — Specifying denial-of-service defense requirements

## 1. Protection objective and lesson scope

**Denial of service (DoS)** is a situation that degrades or blocks the ability to use a service by occupying, exhausting, or congesting resources needed to serve. **Distributed denial of service (DDoS)** uses multiple impact sources; filtering by a single source address is usually insufficient to resolve it.

In security requirements specification, the objective to protect is the ability of legitimate users to carry out business operations while preserving authentication, authorization, data, and auditing. A system that responds fast yet rejects all customers fails that objective.

A requirement to "have anti-DDoS mechanisms" fails to say which capabilities must be sustained, against which types of impact, to what degree, and how compliance is verified. It must be converted into statements with measurable scopes and thresholds.

After this lesson, readers can:

- Link resource-exhaustion scenarios to availability risks.
- Distinguish protection of network links, protocol resources, and application resources.
- Specify quotas, isolation capabilities, overload behavior, and resource-growth limits.
- Write acceptance criteria grounded in legitimate user experience and operational evidence.

This lesson falls within translating information security goals and threat models into concrete security requirements. Numbers are examples for a multi-tenant ordering portal, not default thresholds for every system.

## 2. Identifying resources that can be exhausted

DoS does not appear only when request counts are huge. An operation invoked rarely yet carrying high cost or holding resources long can also disrupt the service.

| Surface or resource | Degradation scenario | Capability to protect |
|---|---|---|
| Network link ahead of ingress | Traffic fills all bandwidth before application filters receive requests. | Customers' ability to reach the serving point. |
| Connections and protocol state | Many long-lived connections, incomplete data receipt. | Room for valid connections and state memory. |
| Application CPU | Parsing, authentication, or computation consumes excessive resources. | Processing time of critical business operations. |
| Memory and queues | Requests arrive faster than completion; waiting data piles up. | Ability to keep accepting and processing committed load. |
| Data connection pool | Slow queries or long tasks hold all connections. | Ability to run essential short transactions. |
| Identity and authorization services | Identity-check traffic exceeds dependency capacity. | Logins and valid permission decisions. |
| Async processing workers | Expensive jobs occupy all workers, queues, or result stores. | Tasks needing completion on time. |
| Logging and monitoring systems | Logs grow too fast or log sinks congest. | Observability and auditing per policy. |
| Operational budget | Unbounded autoscaling or excessive calls to paid services. | Ability to sustain service within accepted budgets. |

The same request rate can create vastly different impacts depending on payload size, connection hold duration, query complexity, and cache miss rates. Therefore, "requests/second" units must pair with operation types and associated costs.

An authenticated account can also abuse legitimate functions. Anti-DoS requirements must address both unauthenticated traffic and post-authentication behavior, rather than treating successful login as proof that unlimited usage is permitted.

## 3. From business impact to threat scenarios

Suppose the ordering portal has three functional groups:

- Creating and looking up orders are critical business functions.
- Viewing the catalog may use caches within accepted staleness bounds.
- Exporting reports may be deferred when resources run short.

Each customer organization is a tenant. Order-creation capacity for tenants operating within quotas must be protected when another tenant causes overload.

| Threat scenario | Consequence | Requirement to derive |
|---|---|---|
| One tenant submits too many order creations | Other tenants wait long or cannot create orders. | Per-tenant quotas and guaranteed resource shares for protected groups. |
| One account requests many heavy reports | Workers, CPU, and data connections are exhausted. | Concurrency, queue, and execution-time limits per task class. |
| Unauthenticated traffic surges | Identity-verification cost bottlenecks the whole system. | Early edge controls and resource caps for authentication stages. |
| Clients send data slowly or oversized | Connections and memory persist for prolonged spans. | Receive-time, size, concurrency, and termination limits. |
| Many requests refresh the same cached item | Data dependencies receive sudden load spikes. | Cap refresh tasks and protect dependencies on cache misses. |
| Slow dependencies, clients and multiple layers retry together | Load surges right when capacity is degraded. | Deadlines, retry budgets, load shedding, and fault isolation. |
| Traffic saturates external network link | In-application filters lose any chance to inspect. | Define upstream protection capacity and coordination responsibilities. |

Keep the traceability chain clear:

> Assets and impact → threat scenarios → measurable requirements → architectural decisions → test cases → evidence.

For example, "use a gateway" is an architectural choice. Requirements must prove that non-overloading tenants can still create orders under committed conditions, while the gateway neither loses authorization controls nor conceals error counts.

## 4. Setting boundaries on protection commitments

Never promise to "withstand all DoS." Specifications must state the conditions the system is required to endure and handling when conditions exceed scope.

A minimal condition profile needs:

| Element | Details to specify |
|---|---|
| Business capability | Journeys to preserve, such as accurate order creation and status lookup. |
| User groups | Protected tenants, accounts, regions, or access channels. |
| Valid load | Rate, concurrency, tenant distribution, payload sizes, and operation types. |
| Noisy load | Logical source, authentication state, operation type, rate, and sustained duration. |
| Infrastructure boundary | Traffic entry points, network links, and dependencies inside test scope. |
| Minimum service level | Accurate success rate, completion deadline, and measurement window. |
| Resource limits | Connections, memory, queues, workers, storage, and scaling bounds. |
| Over-capacity behavior | Rejection, deferral, feature reduction, alerting, and recovery conditions. |
| Exclusions and dependencies | Incidents not committed to withstand, along with accountable parties. |
| Evidence | Measurement points, raw data, configs, and test cases sufficient for evaluation. |

If testing application-layer load in an environment with spare network bandwidth, conclusions apply solely to those conditions. Never use those results to claim resilience against link saturation or arbitrary distributed attacks.

Technical responsibility limits must also follow real traffic paths. Filters sitting behind an already-saturated network link cannot restore reachability over that link on their own.

## 5. Measuring ability to serve legitimate users

### 5.1. Defining a good event

For order creation, an eligible attempt is a request with valid data, valid permissions, belonging to an activated tenant, and within published usage quotas.

A good attempt must simultaneously:

1. Complete confirmation within at most two seconds at the chosen measurement boundary.
2. Persist exactly one order per the transaction deduplication contract.
3. Bind to the exact tenant and principal.
4. Enforce full authentication, authorization, and mandatory audit controls.

An illustrative boundary runs from when the managed ingress finishes receiving the request until it finishes emitting the response. Reachability of the ingress requires supplemental external measurements; never rely solely on application logs to evaluate traffic blocked or dropped ahead of the ingress.

~~~text
Business protection SLI
  = valid attempts completed accurately within deadline
    / total valid attempts within protection scope
~~~

A success response with wrong-tenant data does not count as a good event. A fast rejection due to resource exhaustion is also not business success.

### 5.2. Preserving denominators during evaluation

Define classification rules prior to tests or measurement periods:

- Valid requests from protected tenants mistakenly blocked must count as serving failures.
- Over-quota requests from noisy groups must not be mixed into the denominator of in-commitment users.
- Do not treat all authentication errors as bad traffic when the authentication dependency itself is disrupted.
- Do not omit timeouts or pre-application failures simply because application logs missed them.
- Split results per tenant or at-risk group so totals do not mask one group being completely blocked.
- Observation gaps must be reported, never assumed as healthy operation.

In tests, identities and validity of both load groups must be known upfront. In operations, reconciliation, sampling, or independent measurements are needed to evaluate impact rather than trusting the filter's own classification decisions alone.

### 5.3. Separating three metric groups

| Metric group | Examples | Meaning |
|---|---|---|
| Business outcomes | Accurate on-time order rate, per-tenant errors. | Proves legitimate users remain served. |
| Control effectiveness | Rate-limited requests, tasks rejected ahead of heavy cost. | Shows how controls operated. |
| Resource health | Queue depth, held connections, memory, workers, scaling levels. | Detects resource exhaustion or work piling behind responses. |

High blocked-request counts do not by themselves prove objectives were met. If filters mistakenly block most legitimate users, "blocked" counters climb while the service still fails.

## 6. Specifying control layers

### 6.1. Protection ahead of saturation points

For link-saturation risks, requirements must state upstream protection capacity, traffic diversion methods, activation triggers, and coordination owners.

Inspect whether alternative access paths bypass protection layers. Admin, internal service, or origin entry points need appropriate access policies; if exposed publicly without matching controls, protecting the primary path remains insufficient.

Trusted traffic-forwarding sources must be identified via verifiable mechanisms. Never treat client-sent headers as proof a request passed through an authorized proxy.

### 6.2. Early controls while keeping accurate identity

Ahead of authentication, systems can use connection or source signals to bound initial costs. Post-authentication, quotas apply per account, tenant, calling app, or operation class.

An IP address does not equal one user. Many customers share source addresses; many source addresses can belong to one overload source. Purely IP-based policies require evaluation for false positives, bypassability, and specific user-group impact.

Never allow clients to self-declare tenants or identities in unverified fields and charge another tenant's quota via those fields. Bind quotas to identities established through trusted mechanisms.

### 6.3. Cost- and concurrency-based limits

Request-count quotas do not replace resource limits. Consider:

- Work intake rates over defined measurement intervals.
- Acceptable short-term burst levels and quota replenishment rules.
- Executing task counts per tenant and system-wide.
- Queue depth and maximum wait duration.
- Execution time, data sizes, and output counts.
- Bounds on sub-tasks spawned from one request.

Two endpoints with vastly different costs need not share one quota unit. If using cost weights, document calculation rules, supporting data, and behavior for unclassified new operations.

### 6.4. Controlling input data and generated work

Limits must apply before or right where heavy costs occur. Examples include request sizes, nesting depth, array lengths, pagination bounds, decompressed sizes, and spawned sub-tasks.

Capping compressed transfer size without capping decompressed size or derived work still lets internal resources exhaust. Likewise, request-count caps fail for one request triggering massive data operations.

Requirements must specify boundary-hit behaviors, temporary data cleanup, and returned info. Rejected inputs must never expose internal structure or sensitive data in error messages.

## 7. Isolation, load shedding, and degraded modes

### 7.1. Business and tenant isolation

A long reporting job should never automatically get to consume all resources needed for order creation. Designs may use separate pools, concurrency caps, partitioning, or other dispatch schemes; requirements must describe outcomes to preserve.

Similarly, per-tenant limits need clear scopes. If each replica self-grants the entire limit, scaling replicas inflates total limits unexpectedly. Specifications must state whether limits are local or shared, concurrent-update handling, and temporary overshoot bounds if any.

When quota state stores are unreachable, define explicit policies: use allocated local quota slices, shed load, or reject appropriate operation classes. Never silently turn counter failures into unbounded work intake.

### 7.2. Rejecting before work exceeds capacity

Bounded queues absorb short fluctuations yet create no sustained processing capacity. When arrival rates persistently exceed completion rates, shed load or reject per contract.

Requirements must determine:

- Limit-check points and the point where work counts as accepted.
- When responses mean pre-processing rejection vs. pending or undetermined outcomes.
- How clients may retry; whether wait guidance causes synchronized client retries.
- Maximum duration work remains queued.
- Cancellation, temporary-data cleanup, and expired-work handling.
- Metrics separating rejected, accepted, completed, and failed work.

An acknowledgment that a "report was received" only proves intake. If completion commitments exist, provide separate metrics and deadlines for completion outcomes.

### 7.3. Policy-driven feature reduction

| Function | Applicable behavior under overload | Constraint to preserve |
|---|---|---|
| Public catalog | Serve cache within accepted staleness bounds. | Never mix private data into public caches. |
| Order creation | Prioritize resources and reject clearly if unable to process properly. | Never confirm success before meeting data-persistence commitments. |
| Reports | Lower concurrent jobs, defer, or reject when full. | Control result-download permissions and clean temporary files. |
| Permission edits, sensitive config | Pause when mandatory conditions cannot be verified. | Never skip checks to raise availability. |
| Diagnostic logs | Cap buffers and detail levels per policy. | Emit evidence of log loss; never log extra secrets to aid investigation. |
| Mandatory audits | Use permitted backup durable sinks or halt related operations. | Never silently drop audits to report success. |

If deploying interactive challenges or risk-based access restrictions, evaluate impact on legitimate users, integrating apps, and accessibility. False-positive blocks remain serving failures when requests fall inside committed scope.

## 8. Sample anti-DoS requirement set

Acceptance context: ten protected tenants, each steadily sending 10 valid order creations per second. Total valid load is 100 requests/second. The environment documents configs, data, load-generation capacity, and bandwidth in the test profile.

The noisy group is isolated and does not impersonate protected tenants' identities. Tests run strictly within authorized environments and scopes.

### SR-DOS-001 — Sustaining valid transactions under noisy load

During a 20-minute window with 1,000 requests/second of noisy traffic from another tenant, at least 99.9% of valid order creations from the protected group must complete accurately within two seconds. Data types, request sizes, and load-generation models must be locked before execution.

Metrics calculate strictly over the interference interval and report individually per protected tenant. With valid load fully delivered, total attempts equal:

~~~text
100 req/sec × 20 minutes × 60 sec/min = 120,000 attempts

Error budget at 99.9%:
120,000 × 0.1% = 120 bad attempts
~~~

Beyond aggregate thresholds, each tenant in the example must also hit 99.9% over that span. With 12,000 attempts for one tenant, at most 12 bad attempts are allowed by ratio metrics.

Eligible attempts falsely blocked, resource-rejected, or timed out count as failures. A permission or integrity violation must not be ignored solely because aggregate ratios remain within budget; corresponding security constraints require separate verification.

### SR-DOS-002 — Consistently scoped tenant quotas

In the illustrative config, each tenant receives at most 20 order creations per one-second sliding window, counted jointly across all replicas serving that endpoint; zero extra burst is granted in this test profile.

Over-quota requests must reject before starting expensive data-write work. Tenant establishment must rely on verified identities; client-declared fields must never charge another tenant's quota.

Evidence requires distributing requests across replicas and scaling replicas within allowed deployment scope. Policies when quota counters fail must be documented and tested; never fall back by default to unlimited acceptance.

This limit is an example parameter, not representative of all service tiers. Where products permit bursts or accepted sync errors, replace those values with concrete definitions in real requirements.

### SR-DOS-003 — Reporting work never exhausts resources

Each tenant runs at most two concurrent reports; the test system runs at most eight concurrent reports and holds at most 40 reports in waiting queues.

A job waiting past 30 seconds without starting must expire per published contract. Each executing report has a 60-second time limit in the test profile. Distinguish caller stop-waiting from tasks genuinely stopped.

Over-limit work must never spill into another unbounded queue. Canceled work that has not stopped must remain tracked and charged against active resource limits.

When the noisy group continuously requests reports, the protected group must still meet SR-DOS-001 order-creation criteria in a separate 20-minute test. This test separates from noisy order-creation load to isolate each workload's impact.

### SR-DOS-004 — Pre- and in-processing resource limits

The order-creation endpoint must cap body size at 16 KiB in test config. Header receipt has a total two-second limit from first byte; body receipt has a total four-second limit from complete headers.

Connection idle waits before first byte and concurrent connection caps need separate limits recorded in acceptance configs. Temporary data after receipt ends must clean up within specified time bounds.

Queue waits, data-connection waits, and dependency calls obey the overall processing deadline. Clients steadily trickling partial data must not defeat total receive-time limits.

Evidence includes oversize payloads, slow receives, disconnects, and lingering backend tasks. Inspect memory, connections, and temporary resources across repeated cycles.

### SR-DOS-005 — Never degrade authorization controls under overload

While the system sheds load or identity services respond slowly, every order-creation transaction still requires valid permission evidence per policy.

Never accept identities from untrusted headers, use another tenant's permission verdicts, or turn authorization check failures into default allows. Cached permission verdicts apply only within approved validity and revocation scopes.

Evidence must include authorized accounts, unauthorized accounts, revoked permissions, and late-arriving permission responses. A safely rejected transaction must still reflect as unsuccessful for legitimate user journeys if falling within committed scope.

### SR-DOS-006 — Scaling caps and recoverability

Acceptance configs must publish maximum replicas, workers, and connections alongside related resource limits or service quotas. Autoscaling must never exceed those values.

Within five minutes after noisy traffic stops, while valid traffic continues at 100 requests/second, queue and resource metrics must return to normal operational ranges defined pre-test. Never let backlogs, orphan tasks, or retries sustain overload.

The five-minute recovery window does not replace serving criteria during interference. Business success after interference stops must still be reported rather than checking only that replica counts scaled down.

If cost or resource limits make business goals infeasible, escalate that conflict to risk owners to adjust scope or resources. Never scale capacity infinitely and claim it as a complete defense.

### SR-DOS-007 — Detection and evidence preservation

In the example, alert conditions trigger when the protected group's business failure rate exceeds 1% across two consecutive one-minute windows given sufficient samples. The system must emit alerts within 60 seconds of confirming that condition.

This threshold is an illustrative operational alert threshold, without altering the 99.9% acceptance criterion. Resource-exhaustion signs or traffic anomalies can have earlier alerts without waiting for business failures.

Evidence must distinguish valid traffic, over-quota traffic, rejection reasons, still-running tasks, and configuration changes. Never log tokens, passwords, or full sensitive payloads for classification purposes.

## 9. Test matrix and acceptance evidence

| Test | Condition to induce | Pass-deciding evidence |
|---|---|---|
| Tenant over-quota | One tenant generates interference while ten others maintain valid load. | Aggregate and per-tenant SLIs pass; limits do not multiply across replicas. |
| Pre-auth load | Ineligible auth traffic increases within defined test scope. | Auth costs bounded, permissions stay intact, valid load measured separately. |
| Report abuse | Continuously submit report requests in a dedicated test. | Running counts, queued counts, wait times, and order creation meet thresholds. |
| Slow data receipt | Clients fail to complete payloads within allowed time. | Total limits hold; resources do not leak across cycles. |
| Quota counter failure | Break or delay access to quota state. | Behavior matches policy; no unlimited intake and no errors turned into access grants. |
| Empty cache | Trigger many requests concurrently needing dependency data. | Refresh jobs and downstream load stay bounded; metrics rely on cold caches too. |
| Slow dependencies | Increase dependency processing times under controlled bounds. | Deadlines, cancellations, and retries create no unbounded work growth. |
| Scale replicas | Vary replica counts within deployment caps while load runs. | Quotas and system-wide limits stay within published scope. |
| Interference stops | Halt noisy source, keep valid load. | Backlogs and resources recover; retries or orphans do not prolong congestion. |
| Alternative access paths | Inspect entry points within assigned asset scope. | Zero out-of-policy control bypasses; evidence states inspection limits. |

Tests for pre-auth load, cache misses, or slow dependencies require dedicated load levels, durations, and thresholds before acceptance use. Never copy results from one scenario to another simply because both elevate CPU.

Example scenario for SR-DOS-001 and SR-DOS-002:

~~~gherkin
Feature: Protect in-quota tenants while another tenant causes overload

  Scenario: Valid order creation continues meeting service levels
    Given ten protected tenants have order creation permission
    And each tenant sends steady 10 requests per second with valid data
    And test quotas apply consistently across all replicas
    When another tenant sends 1000 requests per second for 20 minutes
    Then the protected group's order creation SLI reaches at least 99.9%
    And each protected tenant individually reaches at least 99.9%
    And good events complete accurately within two seconds
    And over-quota attempts are rejected per contract
    And no orders mis-bind tenants or duplicate
    And resources stay within published configured limits
~~~

Test records must preserve app versions, protection configs, replica counts, test data, cache states, load-generation models, and interference schedules. Load generators must prove they delivered planned load without bottlenecking themselves.

Measure both the interference window and post-interference recovery. Whole-test averages can mask severe outage pockets. If data is missing or delivered load falls significantly short of committed levels, report insufficient evidence instead of marking pass.

## 10. Operating during ongoing disruption

Operational requirements must clarify who holds authority to adjust quotas, triggers for degraded modes, upstream protection contacts, and incident-response exit criteria.

A runbook may require these steps:

1. Confirm business impact and affected user groups via multiple measurement sources.
2. Identify resources hitting limits and where traffic congests.
3. Activate approved mitigations for the exact scope; log configs and timestamps.
4. Monitor false positives, permission states, and tasks still running behind responses.
5. Inspect transactions with undetermined outcomes, resend risks, and reconciliation needs.
6. Lift temporary restrictions per recovery criteria; confirm no backlog sustains overload.
7. Preserve evidence and update requirements from observed gaps.

Admin interfaces and observability paths need sufficient availability to steer systems while primary traffic struggles. They must retain strong authentication and authorization; never open unauthenticated public admin paths to solve access difficulties.

Log events should contain correlation IDs, operation types, rejection stages, applied rules, and limited resource groups. Avoid unbounded identifiers as labels on all metrics; keep detailed traces in access-controlled stores with suitable retention.

Never raise log verbosity unboundedly during resource exhaustion. Incident-response logging also needs limits and congestion handling without silently dropping mandatory audits.

## 11. Tracing requirements to architecture and lifecycle

| Risk | Related requirements | Architectural decisions to evaluate | Evidence |
|---|---|---|---|
| Tenant overload halts others' order creation | SR-DOS-001, SR-DOS-002 | Identity sources, quotas, and resource allocation. | Per-tenant SLIs, distributed results across replicas. |
| Reports exhaust workers or connections | SR-DOS-003 | Task isolation, bounded queues, and cancellation handling. | Running counts, queue counts, resources, and critical transactions. |
| Connections or data hold resources long | SR-DOS-004 | Edge limits, deadlines, and state cleanup. | Slow-receive, oversize, and repeated-cycle tests. |
| Overload leads to skipped authorization | SR-DOS-005 | Dependency failure policies and permission-cache validity. | Permission, revocation, and late-response test cases. |
| Scaling or retries prolong damage | SR-DOS-006 | Resource caps, retry bounds, and backlog handling. | Resource trends during and after interference. |
| Slow reaction or missing evidence | SR-DOS-007 | Measurement points, alerts, and operational channels. | Detection timestamps, alerts, config edits, and outcomes. |

During business analysis, identify critical capabilities and acceptable degradation levels. During threat modeling, consider both abused legitimate accounts and shared resources.

During design, check whether limits genuinely span the entire committed scope rather than single processes. During development, ensure error-handling paths spawn no unbounded work and weaken no security controls.

During acceptance, run tests corresponding to each requirement. During operations, re-evaluate requirements after changing endpoints, data, quota calculations, replica counts, tenant structures, or dependencies. A threshold suited to old traffic may no longer protect a new journey.

## 12. Phrasings that easily cause misunderstandings

| Insufficient phrasing | Missing element | How to clarify |
|---|---|---|
| "We have a WAF so we stop DoS." | Does not prove all bottlenecks and resource layers are protected. | State scenarios, capabilities to maintain, and evidence per scope. |
| "Blocking lots of requests means success." | May wrongly block legitimate users. | Measure business success and per-tenant impact. |
| "IP rate limiting is enough." | Users share sources; overload sources can distribute. | Combine trusted identity, quotas, and appropriate resource limits. |
| "Once logged in, unlimited usage is fine." | Legitimate features can still be abused to exhaust resources. | Control post-authentication cost and usage levels. |
| "Adding replicas will solve it." | Dependencies or budgets may hit limits first. | Cap scaling and verify the full processing path. |
| "Bigger queues are safer." | Can bloat memory, latency, and stale work. | Cap queue counts, wait times, and full behavior. |
| "Timeout means the work stopped." | Tasks may keep holding resources or have written data. | Track cancellation, execution state, and business outcome. |
| "Skip limits temporarily if counter fails." | Control failures can open unbounded intake. | Specify and test policies when counters are unavailable. |
| "App test proves resilience to all DDoS." | Ignores link saturation and alternate access paths. | Keep conclusions strictly within verified scope. |

## 13. Practice exercise

An online exam platform must protect starting exams, saving answers, and submitting exams during traffic surges. A group of legitimate accounts may continuously invoke an expensive aggregate-report export feature.

Specify:

1. Critical journeys, protected users, and one good event for each journey.
2. Valid load conditions, noisy load, and infrastructure boundaries inside commitment scope.
3. Quotas by trusted principal, concurrency limits, and behavior when quota state is unreachable.
4. How to isolate result exports from answer saving and exam submission.
5. Degraded modes preserving authentication, permissions, and submission integrity.
6. Test cases covering false positives, tasks unstopped post-timeout, and post-interference recovery.
7. Evidence sufficient to distinguish a system that "blocked traffic" from one that "accurately served legitimate learners."

For exam submission, separately address dropped responses after persistence. Resource protection requirements must pair with duplicate-submission prevention and submission-status lookup contracts; a fast error response does not prove learners were served properly.
