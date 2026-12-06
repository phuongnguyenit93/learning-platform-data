# Defining Services, User Journeys, and Protected Outcomes

An operational alert is only useful when the recipient understands which service is experiencing an issue, how users are affected, and what action is needed to restore the expected outcome. Therefore, before setting thresholds for CPU, error rate, or latency, the operations team needs to agree on three things: **service boundaries**, **critical user journeys**, and **the outcomes the service must protect**.

Within the scope of `DEVOPS_ALERTING_STRATEGY`, the goal is to design actionable alerts based on service health signals, SLOs, and user impact. Establishing the right context from the start gives subsequent steps—such as setting thresholds, grouping, inhibition, routing to the on-call team, building runbooks, and testing the alerting pipeline—a clear foundation.

## Learning Outcomes

After this lesson, you will be able to:

- Describe a service by the capability it provides, its operational boundaries, its owner, and its key dependencies.
- Break down a user journey into steps with a starting point, success conditions, and potential points of disruption.
- Select protected outcomes and express them using appropriate Service Level Indicators (SLIs) and Service Level Objectives (SLOs).
- Estimate incident impact to distinguish alerts that require waking up the on-call engineer from signals that only need monitoring or creating follow-up work.
- Document sufficient context so an alert can be routed to the right team and guide the recipient to the next action.

## 1. Defining Services and Responsibility Boundaries

### A Service Is a Capability with Consumers

In alert design, a service should be understood as a capability with an input and output contract, users or consuming systems, a team responsible for operations, and outcomes to maintain. A service may be deployed across one or more applications, workers, databases, and infrastructure resources.

Do not assume that a single host, pod, container, or process corresponds to a service. Those are usually deployment components. A service can continue serving users when one instance is replaced; conversely, a shared component can degrade multiple services at once. If each resource is treated as an independent service, the alerting system tends to generate duplicate notifications without indicating which capability is broken.

Distinguish the following concepts:

| Concept | Operational Meaning | Example |
|---|---|---|
| Product | The overall value or experience delivered to customers | Online retail platform |
| Service | A capability that can be described, measured, and assigned operational ownership | Order checkout service |
| Component | Software or resources participating in delivering the service | Checkout API, transaction processing worker, database |
| Dependency | An internal or external capability required by the service to complete its work | Payment provider, DNS, message broker |

A useful service boundary must answer four questions:

1. What is the service responsible for completing?
2. How do users or other systems interact with it?
3. Which team is responsible for recovery when the service degrades?
4. What evidence shows whether the service is fulfilling or failing that responsibility?

Service boundaries do not have to match repository or deployment boundaries. If an API and a worker are released separately but share responsibility for completing a transaction, they can be modeled as components of the same business service. If the worker has independent goals, owners, and SLOs, it may need to be managed as a separate service. This decision should be based on responsibility, measurement, and incident handling.

### Creating a Service Context Profile

For each critical service, document at least:

- **Name and purpose:** what capability the service provides, and for whom.
- **Users and consuming systems:** customers, internal applications, APIs, or scheduled jobs.
- **Entry points:** endpoints, interfaces, topics, schedules, or protocols used by consumers.
- **Key components:** applications, workers, data stores, and critical deployment units.
- **Dependencies:** internal services, external providers, network, DNS, storage, or messaging platforms.
- **Owner:** accountable team, contact channels, and on-call team receiving alerts.
- **Service contract:** success conditions, time bounds, correctness, and agreed SLOs.
- **Operational documentation:** dashboards, runbooks, and escalation procedures when the first-line team cannot resolve the issue.

This profile serves as the reference point for alert routing. An alert that only lists a pod name or metric name typically lacks the information needed for the on-call engineer to identify the service, affected customers, and required action.

## 2. Describing User Journeys

### Start from What the User Wants to Accomplish

A user journey is the sequence of steps a user or consuming system takes to achieve a goal. Describe the journey in terms of outcomes first, and only then map it to APIs, services, databases, and infrastructure.

For example, on a retail platform, an order placement journey might include:

1. The user selects products and quantities.
2. The system validates the cart and calculates the final price.
3. The inventory service confirms and reserves stock.
4. The order service creates the transaction.
5. The payment provider confirms the payment.
6. The system records the order as successful and displays the order ID to the user.
7. A background job sends a confirmation email or notification.

The endpoint of the primary journey must be clearly defined. In this example, the core outcome might be that the order is recorded exactly once and the user receives confirmation in the UI. The email is a follow-up step that can be asynchronous; an email delivery failure does not necessarily mean the order transaction failed. It still needs monitoring, but it can have its own target and priority level.

### Document Each Journey with a Consistent Structure

For each critical journey, record:

- **Actor:** who or what system initiates the journey.
- **Goal:** what needs to be accomplished from the user's perspective.
- **Starting point:** the event or request that defines a valid execution attempt.
- **Success condition:** a verifiable event indicating that the goal has been achieved.
- **Required steps:** which steps lie on the path to the primary outcome.
- **Asynchronous steps:** what work happens after the primary outcome has been recorded.
- **Variants:** differing flows by region, account type, payment method, or access channel.
- **Failure modes:** errors, timeouts, incorrect results, stale data, or backlogged work.

Distinguish required steps from supporting steps. A slow email delivery system may degrade the experience without necessarily preventing the user from completing payment. Conversely, an inability to reserve inventory can prevent the transaction from completing even if the API still returns a successful HTTP status code. Looking only at HTTP status codes or individual component health misses this distinction.

### Map the Journey to Services and Dependencies

The diagram below illustrates an order placement journey. This is an example for discussion; an actual architecture may have a different sequence or components.

```mermaid
flowchart LR
    U[User] --> C[Checkout API]
    C --> I[Inventory Reservation Service]
    C --> P[Payment Provider]
    C --> O[Order Service]
    O --> DB[(Order Data Store)]
    O --> E[Order Event Publisher]
    E --> N[Notification Worker]
```

When drawing the diagram, clearly mark:

- The synchronous path where the user waits for a result.
- Asynchronous work that can complete afterward.
- External dependencies not directly controlled by the service team.
- The authoritative state store that confirms the outcome.
- The boundary between service errors and errors caused by invalid input or valid user actions.

A dependency diagram helps narrow down root causes, but it does not by itself determine severity. Severity must be based on how severely the user journey and outcome are affected.

## 3. Selecting Protected Outcomes

### Translate User Goals into Measurable Outcomes

A protected outcome should express what the user needs to receive, not merely what the system needs to do. Common outcome categories include:

| Outcome Category | Question to Answer | Signal Examples |
|---|---|---|
| Availability | Can users perform valid operations? | Ratio of valid requests completed |
| Latency | Do results arrive within an acceptable time? | Transaction latency percentiles |
| Correctness | Does the system return or store accurate results? | Error transaction rate, duplicate records, or reconciliation mismatches |
| Freshness / Timeliness | Is data or work updated fast enough? | Data age, queue wait time |
| Durability | Is confirmed data preserved? | Write errors, recovery errors, or loss of confirmed records |
| Security and Access | Do users have proper access and is data protected? | Abnormal rejection rate, unauthorized access events |

Not every outcome should become an alert that wakes up the on-call team. Assess the impact, how fast the impact grows, and the ability to intervene before choosing the notification method. A metric may be useful on a dashboard without qualifying for paging.

### Distinguish Metrics, SLIs, and SLOs

- **Metric:** a technical or business measurement, such as CPU, request count, order count, or processing time.
- **SLI (Service Level Indicator):** a measurement of a specific aspect of service quality from the user's or service contract's perspective.
- **SLO (Service Level Objective):** an agreed quantitative target for an SLI over a given time window.

A metric only becomes a suitable SLI when the measurement accurately reflects the outcome being protected. For instance, HTTP 200 counts are insufficient to prove an order succeeded if the system returns 200 before persisting the order or confirming payment. You must define a business-meaningful success event and a reliable data source to measure it.

Illustrative examples for the checkout journey:

- Availability SLI: number of valid checkout attempts successfully recorded divided by total valid checkout attempts started.
- Latency SLI: proportion of valid checkout attempts completing within the chosen time limit.
- Correctness SLI: proportion of transactions without duplicate records and with consistent payment and order states.
- SLO: success rate or latency target over a time window agreed upon with the product owner.

Target numbers must be established from user expectations, historical data, business requirements, and operational capacity. Do not copy a generic SLO percentage or latency threshold across all services. When defining an SLI, specify the denominator, exclusion criteria, measurement window, data source, and handling of missing data. If these are unclear, two dashboards may reach different conclusions about the same service.

### Tie Outcomes to Impact Levels

To evaluate impact, answer:

- How many users or transactions are affected?
- Is a core journey or a secondary feature disrupted?
- Does the impact occur across all regions or only in one segment?
- Do users have a way to proceed or a safe workaround?
- Is data at risk of being corrupted, lost, duplicated, or unrecoverable?
- Is the impact growing rapidly or already bounded?

Do not rely solely on absolute error counts. A hundred errors out of a million requests may be less severe than ten errors out of ten transactions in a critical payment flow. Error rate, user scope, journey type, and business consequence must be considered together.

## 4. From Service Context to Alert Intent

Before creating an alert, be able to write the following statement:

> When [measurable condition], [outcome or journey] is being impacted at [scope/rate], so [responsible team] needs to [specific action] within [appropriate timeframe].

Example: "When the valid checkout completion rate drops continuously while traffic remains normal, the order placement journey is failing for users; the Commerce On-call team needs to check the transaction dashboard and payment dependency status following the checkout runbook." Team names and actions in the example should be replaced with your organization's actual details.

An actionable alert typically includes all of the following elements:

1. **Subject:** the relevant service and journey.
2. **Symptom:** the SLI or health signal violating its target.
3. **Impact:** the user group, region, transaction ratio, or outcome at risk.
4. **Urgency:** whether immediate on-call intervention is needed or it can be handled during business hours.
5. **Owner:** the team receiving and coordinating the response.
6. **Action:** the dashboard, query, runbook, or initial mitigation step.

Prioritize alerts based on observable user-facing symptoms, such as failed transaction rates, latency exceeding targets, or queues delaying outcomes. Cause-based signals such as high CPU, increasing memory, or a failed instance remain important, but they usually need context. They can serve as early warnings or investigation tasks; only page when there is corresponding impact and action.

A simple classification can be used to align response behavior:

| Response Level | Typical Situation | Appropriate Response |
|---|---|---|
| Urgent | Core journey unavailable at wide scale, severe risk of data loss or corruption | Wake up the on-call team, initiate incident process, and provide status updates |
| High | Significant portion of users degraded, impact accelerating, or limited time to recover | Notify the on-call team and investigate within the committed timeframe |
| Medium | Secondary feature degraded, narrow scope, or workaround available | Create a tracked task with an owner and due date |
| Low / Informational | Abnormal signal without clear impact yet, or trend requiring observation | Record on a dashboard or send a non-waking notification |

This is a reference framework, not a mandatory severity definition. Each organization must agree on criteria, response times, escalation paths, and who is authorized to declare incident severity. An alert should not have high severity simply because a metric has a large numeric value; it must reflect consequences and remaining time to act.

## 5. Example: Defining Protection Scope for the Checkout Service

Suppose an e-commerce platform has a checkout service. The table below shows how to connect user goals with measurements and responses.

| Element | Example Description |
|---|---|
| Service | Checkout, responsible for accepting and completing valid order requests |
| Users | Customers on web and mobile apps |
| Primary Journey | Validate cart → reserve inventory → process payment → record order → return confirmation |
| Core Outcome | Valid orders are recorded exactly once with consistent state |
| Supporting Outcome | Confirmation email or notification is sent within target time |
| Availability SLI | Ratio of valid checkout attempts ending in a successful order status |
| Latency SLI | Ratio of checkout attempts completing within the agreed time limit |
| Critical Dependencies | Inventory reservation service, payment provider, order data store, and message broker |
| Owner | Commerce team; on-call team name and contact channel declared in the service catalog |
| Initial Action | Check per-step success rates, dependency latency, and transaction status; follow the checkout runbook |

From this profile, several distinct observability scenarios follow:

- If checkout fails at the inventory reservation step, users cannot complete the journey even while the API and database remain healthy.
- If the payment provider responds slowly, end-to-end journey latency may rise before the failure rate rises. Both outcome and latency must be monitored.
- If the order is already recorded but the email worker fails, the core outcome can still succeed. A separate alert is needed for notification delay or backlog, with the appropriate owner and urgency.
- If an event is published twice and creates duplicate orders, this is a correctness issue even if the request success rate remains high.

This example shows that a dashboard containing only CPU, memory, and HTTP status is insufficient to confirm service health. Direct signals about user journeys and business outcomes are needed.

## 6. Gathering and Verifying Context

Do not build a service profile solely from architecture diagrams or one engineer's memory. Combine multiple sources:

- Talk to product owners to identify journeys and consequences customers care about.
- Talk to support teams to learn what errors users commonly report, how they recognize them, and what workarounds exist.
- Talk to development and operations teams to identify components, dependencies, limits, and recovery procedures.
- Inspect traces, logs, metrics, and business events to verify the actual path of a transaction.
- Use synthetic tests or controlled test transactions to verify the journey from entry point to outcome.
- Compare success definitions against real data, including timeouts, retries, cancellations, and asynchronous processing.

When disagreements arise, document the assumptions and who needs to confirm them. For example, the development team might treat an accepted request as success, whereas the product team only considers a transaction successful when the user receives an order ID. This definition must be agreed upon before using it as an SLI.

## 7. Common Pitfalls

- **Starting from infrastructure:** creating alerts for every CPU, pod, and disk without knowing which journey is affected. Start from outcomes, then choose supporting technical signals.
- **Lumping everything into one service:** an alert with an unclear owner or a service with too many independent goals is hard to route and hard to set SLOs for. Split by responsibility and response capability.
- **Ignoring asynchronous work:** the API returns success while queues back up or background tasks fail to finish. Clearly distinguish completed outcomes from pending ones.
- **Measuring counts instead of rates or quality:** fluctuating traffic can increase error counts even when quality is stable, or mask a high error rate in a small flow. Choose denominators that reflect the journey accurately.
- **Omitting ownership:** alerts go to a shared channel with no one accountable for handling them. Bind services to an on-call team, escalation path, and runbook.
- **Setting arbitrary SLOs:** copying another service's target or picking round numbers without understanding user expectations. Verify with data and stakeholder agreement.
- **Unactionable alerts:** recipients see an abnormal metric but do not know what to check. Every alert needs context, links, and initial troubleshooting steps.

## 8. Hands-On Exercise

Choose a service your team operates—such as a login API, payment processor, data synchronization service, or notification sender. Complete the following steps:

1. Write a one-sentence description of the service's responsibility and identify its primary users.
2. List its entry points, key components, dependencies, and owning team.
3. Describe one critical journey with its starting point, success condition, required steps, and asynchronous steps.
4. Choose up to three protected outcomes. For each outcome, state how it is measured, the data source, and the SLO to be agreed upon.
5. Describe two scenarios: one that requires waking up the on-call engineer and one that only requires creating a follow-up task.
6. Draft a sample alert containing the service, symptom, impact, receiving team, and first action.

Evaluate your work with these questions: Can a newly onboarded on-call engineer identify the service and owner? Can they tell what users are unable to accomplish? Can the success condition be verified from data? Is a primary journey failure distinguished from a secondary job failure? If not, add more context before designing alert rules.

## Service Context Profile Template

The template below is a reference structure for teams to align information. It is not a mandatory configuration schema for any specific monitoring tool.

```yaml
service:
  name: checkout
  purpose: Complete valid customer order requests
  owner_team: commerce
  primary_users:
    - web customers
    - mobile app customers
  entry_points:
    - checkout API
  dependencies:
    - inventory reservation
    - payment provider
    - order database
    - message broker
  critical_journeys:
    - name: place_order
      start: valid checkout request is received
      success: order is recorded exactly once with consistent state
      synchronous_steps:
        - validate cart
        - reserve inventory
        - confirm payment
        - record order
      asynchronous_steps:
        - send confirmation email
  protected_outcomes:
    - name: checkout_success
      sli: ratio of valid checkout attempts recorded successfully
      slo: target agreed upon by product owner and operations team
    - name: checkout_latency
      sli: ratio of checkout attempts completed within the time limit
      slo: target agreed upon by product owner and operations team
  operations:
    on_call_team: commerce-on-call
    runbook: checkout runbook published in the internal system
    dashboard: checkout journey health dashboard
```

A complete profile is the input to alert design. Once boundaries, journeys, outcomes, SLOs, and owners are clear, the operations team can select signals, set thresholds, group related alerts, inhibit noisy secondary notifications, and route incidents to the right people.
