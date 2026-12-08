# Revisiting Objectives When Users, Risks, or Architecture Change

Quality objectives guide how a system must operate under real-world conditions. They help teams decide what to prioritize when designing, implementing, testing, and operating a product. However, objectives established at the beginning of a project do not always remain fitting months or years later. Users may change, usage scale increases, new risks emerge, or architecture is replaced. When context shifts, teams must revisit quality objectives to ensure technical decisions continue serving current needs and risk levels.

Within a testing strategy, this review also clarifies what the system needs to verify, by which methods, at which layers, and when. Outdated quality objectives can lead teams to invest testing effort in low-importance areas, overlook emerging risks, or apply acceptance criteria that no longer reflect user expectations.

## 1. Quality Objectives Must Be Grounded in Context

Quality objectives describe attributes the system must satisfy, such as availability, performance, scalability, security, usability, accessibility, recoverability, compatibility, and maintainability. These objectives often compete with one another. Increasing encryption or security checks can add latency; replicating data for higher availability can complicate consistency; adding abstraction layers supports change yet can make the system harder to understand.

Thus, a generic list like "the system must be fast, secure, and scalable" is not enough to guide decisions. Teams must clarify:

- Who needs the attribute and under what situations?
- Which behaviors or events could trigger problems?
- How must the system respond?
- By which criteria can the outcome be measured or verified?
- What is the priority level and consequence if the objective is missed?

A useful objective must be specific enough to drive decisions and verification. For instance, "the order list page must be fast" can be stated more clearly: "During peak hours, under expected load from typical users, 95% of requests to view the order list respond within at most two seconds." The figure in the example merely illustrates how to write criteria; actual thresholds must be agreed upon based on needs, usage data, and acceptable cost.

### Distinguishing Objectives, Metrics, and Thresholds

Three concepts are frequently used interchangeably:

| Concept | Meaning | Example |
|---|---|---|
| Quality objective | Outcome or attribute the system must achieve | Users can reliably look up orders during peak hours |
| Metric | Quantity used to observe outcomes | 95th percentile of response time, successful request rate |
| Acceptance threshold | Value or condition used for evaluation | P95 does not exceed two seconds under agreed load |

One metric can track multiple objectives, and one objective may require multiple metrics. For instance, availability is not reflected solely by the percentage of time a service responds; teams also need to examine business task completion, recovery time, and tolerable data loss.

## 2. Identifying Changes That Should Trigger a Review

Do not wait for a major incident before revisiting objectives. Treat changes that affect expectations, exposure, or system operation as signals for re-evaluation.

### Users and Changing Needs

New user groups may use the product differently than initial users. An internal application opened to external customers faces diverse devices, networks, familiarity levels, and support expectations. A product expanding to users across multiple countries may require additional languages, time zones, data regulations, and accessibility support.

Signals to watch for include:

- Feedback, complaints, support tickets, or surveys showing current experiences fail to meet needs.
- New user groups, roles, business workflows, or access channels being introduced.
- Significant changes in usage volume, such as concurrent users, transaction frequency, or data volume.
- Users needing to complete tasks under new conditions like poor networks, older devices, or assistive technology support.
- Changes in service commitments or customer expectations.

These signals can shift priority rankings. For instance, when a system transitions from an internal tool to a customer-facing service, accessibility, personal data protection, availability, and multi-device support can become far more critical.

### Shifting Risks and Threats

Risk depends on assets to protect, threats, vulnerabilities, likelihood, and consequences. Storing new data types, integrating payments, exposing APIs to partners, or facing regulatory changes can elevate risk even when core functionality appears unchanged.

Teams should trigger a review when:

- Incidents, severe defects, security vulnerabilities, or near-misses occur.
- More sensitive data is collected, processed, shared, or retained longer.
- New patterns of attack, fraud, or abuse emerge.
- The system depends on vendors, services, or libraries introducing new risks.
- Legal, contractual, or policy updates alter organizational obligations.
- The impact of failures grows because the system becomes more critical to business operations.

For example, a feature that previously only displayed data might expand to support editing and exporting data. Objectives for security, authorization, auditing, and recoverability must be revisited because the consequences of erroneous actions have changed.

### Changing Architecture and Technical Environments

Architecture shapes how a system meets quality objectives and where risks arise. Moving from a monolith to multiple services, swapping databases, migrating to the cloud, deploying multi-region, or adding caches can all alter operational characteristics.

Changes typically warranting review include:

- Splitting or merging services, altering module boundaries, and changing communication protocols.
- Changing databases, storage models, backup mechanisms, or data synchronization.
- Migrating deployment platforms, network infrastructure, cloud providers, or geographic regions.
- Adding queues, asynchronous processing, caching, search, or analytics systems.
- Changing authentication, authorization, encryption, secret management, or logging mechanisms.
- Increasing automation, changing release pipelines, or altering resource scaling approaches.

A new architecture can improve one objective while increasing risk to another. For example, splitting services allows independent scaling yet introduces new failure points across networking, communication, routing, and distributed transactions. Teams must re-evaluate objectives and corresponding tests rather than assuming a new architecture is automatically better.

## 3. Describing Objectives with Quality Scenarios

A quality attribute scenario helps turn a general desire into an analyzable and verifiable situation. A scenario typically has six parts:

1. **Source of stimulus:** who or what component generates the event?
2. **Stimulus:** what event or condition occurs?
3. **Environment:** what state or load level is the system operating under?
4. **Artifact affected:** which part of the system must handle it?
5. **Expected response:** what must the system do?
6. **Response measure:** what condition proves the response meets requirements?

Availability example: "When an order-processing node fails during peak hours, the orchestrator routes requests to healthy nodes so users can still submit orders; the successful submission rate remains above the agreed threshold and outage duration does not exceed the recovery limit." This scenario helps the team identify tests needed for failover, duplicate request handling, data consistency, and operational observability.

Security example: "When an unauthorized user attempts to read another person's order details via API, the system denies the request, discloses no data, and logs the event per audit policy." From this scenario, the team can design API-level authorization tests, negative tests, and log checks.

One objective may have multiple scenarios because different stimulus sources and environments pose distinct risks. Conversely, one scenario can impact multiple objectives. For instance, a network outage between two services can affect availability, consistency, and response time simultaneously.

## 4. Process for Reviewing Quality Objectives

Reviewing should be a structured activity involving people who understand business needs, operations, security, architecture, and testing. A practical workflow includes these steps:

### Step 1: Document Changes and Scope of Impact

Describe what changed, when it changed, and why. Identify affected users, processes, data, components, integrations, and environments. Avoid starting by picking a familiar metric and trying to justify keeping it.

### Step 2: Gather Evidence

Use data suited to the type of change: user feedback, behavioral analytics, traffic volume, incidents, test results, operational alerts, security assessments, contract requirements, and architecture decisions. Separate observed data from assumptions. If data is missing, state what must be measured or verified before locking thresholds.

### Step 3: Review Existing Objectives

For each objective, determine whether it remains suitable, needs adjustment, needs additions, or can be retired. Check whether scope, users, environments, metrics, and thresholds still reflect current situations. An older objective might remain valid while needing new scenarios for a new environment.

### Step 4: Assess Risks and Priorities

Evaluate likelihood, impact severity, blast radius, and detectability before consequences materialize. A likelihood-and-impact matrix can aid discussion, though scores should not be treated as absolute objective truth. Risks touching safety, privacy, finances, or legal compliance may warrant high priority even when estimated probability is low.

### Step 5: Align on Objectives and Trade-offs

Rewrite objectives as scenarios with measurable criteria. Record who accepts residual risk, required costs, and other objectives potentially impacted. If desired thresholds cannot be reached immediately, establish temporary mitigations, timelines, and conditions for revisiting.

### Step 6: Update Architecture, Testing, and Operations

Translate new objectives into design requirements, architectural decisions, test cases, release criteria, alerts, and operational runbooks. Every critical objective needs pre-release verification or post-release monitoring, depending on its nature.

### Step 7: Document Decisions and Monitor

Save the objective version, rationale for change, evidence, participants, accountable owners, and next review date or trigger event. Monitor actual outcomes to see whether the new objective is achieved and delivers expected impact.

```mermaid
flowchart TD
    A[User, risk, or architecture change] --> B[Scope the impact]
    B --> C[Gather evidence]
    C --> D[Review objectives and scenarios]
    D --> E[Assess risks and trade-offs]
    E --> F[Agree on new objectives]
    F --> G[Update design, testing, and operations]
    G --> H[Monitor results]
    H --> I{Context or results changed?}
    I -->|Yes| B
    I -->|No| H
```

## 5. Translating Reviewed Objectives into a Testing Strategy

Quality objectives create value only when translated into suitable verification activities. After aligning on objectives, teams must evaluate testing across different layers as well as operational activities.

| Objective or Risk | Applicable Verification Methods | Evidence to Collect |
|---|---|---|
| Performance as user count rises | Load testing, stress testing, API performance testing | Percentile response times, throughput, resource utilization, and error rates |
| Recoverability when dependent services fail | Controlled fault injection, integration testing, recovery drills | Detection time, recovery time, data loss, or duplicate processing |
| Security when exposing APIs to partners | Authentication, authorization testing, negative testing, and security reviews | Properly rejected requests, zero leaked data, and audit trails |
| Usability for new user segments | Accessibility testing, usability testing with representative users | Task completion rate, interaction errors, and participant feedback |
| Compatibility after platform migration | Regression testing, compatibility testing, and testing on target environments | Results across supported browsers, devices, operating systems, or configurations |
| Maintainability after splitting services | Contract testing, integration testing, and deployment workflow checks | API compatibility, independent deployability, and defect investigation time |

Not every objective can be fully verified through automated testing. Usability requires observing real users perform tasks; security may require specialist assessment; recoverability requires drills under near-operational conditions. Automated testing, manual testing, expert review, and post-release monitoring complement each other.

### Determining Verification Timing

Shift checks earlier when they yield reliable signals at low cost. For instance, authorization rules can be tested at unit or API levels on every pull request. Attributes dependent on real environments—such as failover, data recovery, or high-load capacity—may need testing in integration or pre-release environments. Post-release, monitoring and drills continue validating objectives under live conditions.

If objectives change while test suites, release criteria, and operational alerts stay unchanged, the organization risks claiming a quality level it never actually verifies. Therefore, every objective update must link clearly to affected checks and evidence.

## 6. Example: From Internal App to Multi-Tenant Service

Suppose an order management system initially served only employees inside one organization. The system handled moderate traffic over a stable internal network, with pre-provisioned user accounts. Later, the company decides to open the system as a multi-tenant service for external customers and partners across multiple regions.

This change affects all three dimensions:

- **Users:** broader volume and roles; users connect from varied devices and networks; clearer experiences and stronger support are needed.
- **Risks:** customer data must be isolated across tenants; public APIs face potential abuse; outages directly disrupt customer operations.
- **Architecture:** requires load scaling, multi-region deployment, tenant-scoped identity and access control, and partner system integrations.

The team revisits initial objectives and identifies additions and adjustments:

| Topic | Objective Before Change | Objective After Review | Impact on Testing |
|---|---|---|---|
| Performance | Performs well for internal load | Sustain percentile response times under projected high load | Add load tests, stress tests, and regional performance tracking |
| Security and privacy | Internal users view only permitted data | Every request isolates data across tenants and enforces org-level permissions | Add cross-tenant authorization tests, negative API tests, and log verification |
| Availability | Maintenance allowed during internal windows | Service meets customer availability commitments with incident notification workflows | Test failover, recovery, and verify operational metrics |
| Usability | Employees receive training | New users can complete core tasks independently | Usability testing, accessibility testing, and error guidance checks |
| Compatibility | Limited internal browser configurations | Support committed browsers and devices | Expand compatibility test matrix |

The team must also set specific thresholds using projected load data, customer commitments, and investment capacity. Never pick a number simply because it is common in another project. New objectives then feed into data partitioning design, identity mechanisms, deployment architecture, test suites, and operational dashboards.

This example shows how a shift in user base alters security and availability requirements, while an architectural shift introduces new test scenarios. Quality reviews must examine those interconnections rather than treating each attribute in isolation.

## 7. Managing Trade-offs and Avoiding Common Mistakes

Revisiting objectives does not mean raising every threshold to its maximum. Every improvement carries costs in time, infrastructure, complexity, and operations. Teams must understand trade-offs and agree on acceptable levels with stakeholders.

Common mistakes include:

- **Keeping objectives unchanged just because they were approved:** older decisions may rest on outdated assumptions. Re-examine evidence and current context.
- **Reviewing only after incidents:** incidents are vital signals, yet shifts in users, scale, or architecture also merit evaluation before broad rollout.
- **Setting vague objectives:** words like "fast," "secure," or "stable" cannot define acceptance conditions. Describe scenarios and measures.
- **Choosing easy-to-measure metrics over desired outcomes:** test counts or code coverage do not prove the system satisfies quality needs.
- **Optimizing one attribute in isolation:** boosting availability via data replication can impact consistency and cost; evaluate the full scenario.
- **Failing to update tests and operations:** new objectives have no effect if release criteria, tests, and alerts still reflect old objectives.
- **Treating reviews as mere formality:** meetings without evidence, decisions, owners, or follow-up actions rarely produce real change.
- **Setting ungrounded thresholds:** thresholds must reflect user expectations, baselines, risk levels, and technical capability; note assumptions if further validation is needed.

To prevent these issues, each decision should clearly state what changed, what evidence supports it, which objectives are impacted, what residual risks remain, and who owns execution. When data is lacking, schedule a bounded measurement period or trial before locking long-term targets.

## 8. Establishing Review Cadence and Maintaining Traceability

Event-driven reviews fit major changes: launching to new user groups, partner integrations, infrastructure migrations, data model changes, discovered vulnerabilities, or severe incidents. Additionally, teams can run periodic reviews to catch assumptions that shifted quietly. Frequency should match rate of change and risk level; critical or fast-evolving systems need more frequent reviews.

A review record should contain at minimum:

- Review date, system scope, and participants.
- Changes or signals triggering the review.
- Evidence, assumptions, and uncertainties.
- Prior objectives kept, modified, added, or retired.
- Agreed quality scenarios, metrics, and thresholds.
- Trade-offs, residual risks, and authorized risk acceptors.
- Tests, architectural decisions, release criteria, or alerts needing updates.
- Accountable owners, deadlines, and conditions for the next review.

Maintain links among quality objectives, requirements, test scenarios, architectural decisions, and operational evidence. When an objective changes, the team can trace which artifacts need revisiting. When a test fails or an operational metric degrades, the team can also pinpoint which objectives and risks are affected.

## Conclusion

Quality objectives reflect a system's usage context and risk profile at a point in time. When users, risks, or architecture change, teams must gather evidence, re-evaluate quality scenarios, align on priorities, and translate outcomes into design, testing, and operations. Structured reviews supported by traceability keep the testing strategy focused on verifying what truly matters to the product.
