# Boundaries Between Observability Capabilities and Extended Security Products

Datadog can help operations teams understand latency, errors, and infrastructure health, while also providing capabilities serving security work. These two use cases rely on the same underlying system data, yet differ in questions, analysis methods, access permissions, and actions after an issue is detected.

A dashboard showing failed login counts is useful for both operations and security. However, having that dashboard does not prove an organization has attack detection rules, security event handling procedures, or prevention mechanisms. Understanding this boundary helps deploy toward the right goals and avoid confusing "seeing a signal" with "having protection in place."

This lesson focuses on defining observability scope, recognizing extended security capability groups, and designing coordination points between them. The capability groups in this lesson carry architectural meaning; specific product scope, usage conditions, and concrete implementation must be defined per the organization's environment.

## 1. Two different sets of questions

### 1.1. Operations and reliability questions

A team using Datadog to observe applications typically needs to know:

- Can users perform key functions?
- Which service has rising errors or latency?
- Is infrastructure running short on resources?
- How did a new deployment affect system behavior?
- Which processing step or dependent service is causing slowness?

Metrics, logs, and traces provide complementary views to answer these questions. Outcomes typically lead to actions like rollbacks, resource adjustments, query fixes, configuration remediation, or addressing downstream services.

### 1.2. Security questions

Security teams may focus on different questions:

- Does access activity align with granted identities and permissions?
- Are there signs of credential stuffing, abnormal execution, or suspicious changes?
- Does an infrastructure configuration expose resources overly broadly?
- Does a software component contain a vulnerability needing remediation?
- Could an event relate to attack behavior or account compromise?

These questions may require identity data, audit logs, configuration state, software component inventories, and specialized detection rules. Looking solely at CPU, latency, and error rates is usually insufficient.

### 1.3. Why distinguish them?

An attack can cause errors to spike, yet it can also occur at low traffic without noticeably slowing the service. Conversely, an error spike may stem from misconfiguration or legitimate business changes.

Therefore:

- Operational data can provide security leads.
- A lead is not yet a conclusion about cause or intent.
- Security detection capability requires data, rules, and workflows tailored specifically to that goal.

## 2. Same data, different analytical context

Consider a surge in failed login responses.

| Perspective | Core question | Useful additional data |
|---|---|---|
| Operations | Is the login feature failing after a deployment? | Application version, traces, errors from identity service |
| Performance | Is password checking or calling the auth service slow? | Per-step latency, resources, connection wait times |
| Business | Are many users forgetting passwords or did the login flow change? | Outcome categorization and product change context |
| Security | Are there abnormal attempts by account, source IP/origin, or behavioral pattern? | Auth events, identities, access attributes, and detection rules |

The failure count is shared data. Its meaning depends on context.

For example, an application that just changed username normalization rules can produce waves of legitimate user errors. In another situation, attempts concentrated on a group of accounts may signal an issue needing security investigation. Do not draw conclusions from a single aggregate chart alone.

At the same time, information used for security analysis can be more sensitive than aggregated performance data. Data viewing permissions must align with intended use.

## 3. Capabilities typically belonging to observability

Within the scope of learning Datadog for infrastructure and application operations, foundational capabilities include:

| Capability | Typical output | Usage example |
|---|---|---|
| Infrastructure monitoring | Metrics and resource context | Detecting a node under memory pressure |
| APM and distributed tracing | Traces and spans of application activity | Identifying a database call consuming significant time |
| Log management and analysis | Searching, aggregating, correlating events | Finding an error message tied to a request |
| Dashboards | Aggregated views tailored to operational questions | Tracking errors, latency, and traffic by service |
| Monitors and alerting | Notifications when evaluated conditions are met | Alerting when error rate exceeds threshold over a window |
| Experience analytics or external checks when used | Visibility into journeys and availability | Detecting a user flow that fails to complete |

These capabilities can support security. For instance, logs recording a permission change can be searched in log management. However, storing and searching an event does not automatically include risk analysis or security incident response workflows.

A monitor on error response counts remains an operational rule unless the organization explicitly designs security context and corresponding handling procedures. A monitor's name alone does not change the confidence of its conclusions.

## 4. Extended security capability groups

Security capabilities can be built on observability data, specialized data, or a combination of both. Distinguish them by objective rather than treating every feature containing the word "security" as the same layer.

| Capability group | Primary question | Types of data or context potentially needed |
|---|---|---|
| Security event analysis and detection | Is there a suspicious sequence of activities or event pattern? | Security logs, audit events, identities, correlation rules |
| Configuration and exposure assessment | Are resources configured per the organization's security requirements? | Resource configs, access permissions, resource relationships |
| Runtime behavior detection | Do processes, files, or system activity show suspicious signs? | Runtime signals and workload context |
| Application security analysis | Do requests or behavior passing through the app show patterns needing investigation? | Request context, application components, appropriate analysis mechanisms |
| Component vulnerability management | Do software components or deployment images have known vulnerabilities? | Component inventory, versions, and vulnerability advisories |
| Investigation and response support | Which resources, owners, and actions relate to a finding? | Evidence, priority levels, owners, remediation workflows |

Do not infer that enabling one capability automatically turns on all the rest. Configuration assessment differs from observing running processes. Detecting a vulnerable library differs from confirming that vulnerability was exploited. Detecting a suspicious request pattern also differs from that request being blocked.

A design document should explicitly specify which capabilities are used, data sources, activation settings, detection conditions, and post-detection actions.

## 5. Visibility, detection, and prevention are three different things

### 5.1. Visibility

The system has enough data for users to inspect an activity.

For example: a log recording a failed login, containing timestamp, service name, outcome type, and an appropriate reference identifier.

Having logs aids investigation, yet does not guarantee anyone is notified when a critical event occurs.

### 5.2. Detection

A mechanism evaluates data against rules or models, then produces a signal requiring review.

For example: multiple failed authentications within a specific scope generate a finding needing investigation.

Detection quality depends on data coverage, normalization, thresholds, context, and rule validation. A finding can be a false positive or may miss related events. "No detections" is insufficient to prove no risk exists.

### 5.3. Prevention or response

An action that alters state or execution flow, such as restricting access, revoking a credential, or enforcing a designed policy.

Do not assume that because data appeared in Datadog, a request was blocked. If active protection mechanisms exist, identify which component enforces them, which conditions permit enforcement, and how outcomes are verified.

Manual response is also an action that modifies the system. It requires an accountable owner and appropriate permissions, especially when an action might disrupt legitimate users.

## 6. Coordination diagram between observability and security

```mermaid
flowchart TB
    APP[Applications and workloads] --> TEL[Metrics, logs, traces]
    CLOUD[Platform configs and events] --> SEC[Audit events and relevant security data]
    TEL --> OBS[Operational analysis]
    TEL --> DET[Security analysis when configured]
    SEC --> DET
    OBS --> OP[Impact detection and performance investigation]
    DET --> TRIAGE[Finding triage and evidence review]
    OP --> JOINT[Coordinate per incident workflow]
    TRIAGE --> JOINT
    JOINT --> ACT[Action by assigned components and owners]
```

The diagram shows the ability to share signals while keeping the two analysis tracks clear. Part of the data can serve both tracks; part appears only when specialized collection is established.

Datadog can serve as the plane aggregating and analyzing signals configured to be sent to it. Enforcement mechanisms for a control may reside in the application, infrastructure, identity system, or corresponding protection tools. Explicitly identify where enforcement lives instead of inferring it from the presence of a dashboard.

## 7. Scenario 1: failed login attempts increase

### Initial evidence

An operational monitor alerts that failed login attempts rose following a deployment. Traces show call duration to the identity service increased, while logs record numerous timeout errors.

A reasonable initial hypothesis is an issue in the authentication path. From the available data, you cannot conclude it is an attack.

### Operations track

The operations team can:

1. Determine impact scope by environment and version.
2. Inspect the identity service and dependency connectivity.
3. Compare behavior before and after the change.
4. Execute remediation per the service's runbook.

### Security track

If additional suspicious indicators exist, the security team can evaluate access patterns and authentication events within authorized scope.

Required data may differ from performance traces. For example, invalid-credential errors must be distinguished from dependency errors, rather than lumping all failures into one count.

### Boundary takeaway

Observability identifies that the system is experiencing impact and supplies technical evidence. Security analysis assesses whether there is behavior requiring handling from an account and system protection perspective. Both can proceed concurrently without prematurely forcing a single shared root cause.

## 8. Scenario 2: healthy application with risky configuration

A service responds quickly, has a low error rate, and shows stable resources. However, a storage resource is configured to permit broader access than intended.

Metrics and traces may show no performance problems at all. Looking only at operational dashboards, the system looks healthy.

Configuration and access review is the direct lens for this issue. A configuration finding must be checked against scope, intended purpose, and actual requirements before remediation.

The takeaway is: **operational health does not mean all security requirements are met**. Likewise, a configuration finding does not automatically prove unauthorized access occurred. Assessing past activity requires appropriate event evidence.

## 9. Scenario 3: a vulnerable library

An analysis tool reports that an application contains a library with a known vulnerability.

This information helps with prioritization and remediation, yet requires distinguishing:

- Does the component exist inside the application or deployment image?
- Which version is actually running?
- Do the relevant conditions apply to how the application uses that component?
- Is there evidence of exploitation or impact?
- Which team is responsible for updating and verifying?

APM can provide context about running services and versions, helping tie a finding to an owner. It does not replace component verification or vulnerability patching.

After updating, the operations team can use metrics, logs, and traces to verify the application still functions properly. Confirming security remediation must rely on verification criteria matching the original finding.

## 10. Purposeful data collection

### 10.1. Do not assume operational data is always sufficient

A generic error log like "request failed" helps neither operations nor security much. A structured log distinguishes event types and outcome categories.

Illustrative example with synthetic data:

```json
{
  "event_type": "authentication_result",
  "service": "learning-api",
  "env": "staging",
  "outcome": "failure",
  "reason_category": "invalid_credentials",
  "actor_reference": "test-account-17",
  "request_reference": "request-demo-42"
}
```

This is an event template for design discussion, not a detection rule configuration or mandatory Datadog schema.

Points to note:

- Outcome categories should separate business errors from dependency errors where possible.
- Reference identifiers must be designed around purpose and data usage permissions.
- Do not log passwords, access tokens, or secret payloads in events.
- Serialize data with proper structure rather than concatenating raw input directly into arbitrary log strings.

### 10.2. Collecting enough does not mean collecting everything

Recording full request bodies, headers, or user data can increase risk and data volume while still failing to answer the exact investigative question.

Good design selects fields based on need:

| Question | Information to consider |
|---|---|
| Is this a technical error or a legitimate auth failure? | Outcome type and reason category |
| Which service and environment does the event belong to? | Service identity and environment |
| Is it related to a traced request? | Properly configured correlation context |
| Who is responsible for handling it? | Service or resource owner |
| Is detailed identity info required? | Investigative purpose, viewing permissions, and data policy |

An altered or truncated identifier should not be assumed anonymous. Re-identification risk with individuals or accounts must still be evaluated.

### 10.3. Sampling mechanisms have different consequences

Traces are commonly governed by sampling or policy-based retention. Some operational logs may also be filtered to reduce noise.

If a security investigation path requires specific coverage, the impact of those mechanisms must be evaluated. Do not assume data sampled for performance goals still satisfies every security detection objective.

Specify clearly which sources are mandatory, which can be reduced, which fields are required, and how data loss is detected.

## 11. Access permissions and credentials

Observability and security can share a platform without sharing every permission.

For example:

- An application engineer needs to view traces for the service they own.
- On-call operations needs to view dashboards and logs to handle impact.
- A security investigator may need a broader scope of events.
- Integration administrators may need to modify connections and collection permissions.

Distinguish permissions to view data, modify collection settings, edit detection rules, and execute response actions.

Granting additional permissions to collect a signal type must have a reason tied to that capability. Do not elevate an Agent or integration account to broad privileges just to "turn on all security."

If a capability requires extra permissions, the design document must specify:

1. Requested permissions and related target resources.
2. Data retrieved via those permissions.
3. Component utilizing the permissions.
4. Configuration owner.
5. How credentials and permission changes are managed.

Do not place credentials in dashboards, diagnostic logs, or shared documentation.

## 12. Operational monitors and security detections need separate workflows

A good alert needs actionable context, yet handling criteria can differ.

| Aspect | Operational alert | Security detection |
|---|---|---|
| Goal | Reduce impact on availability and performance | Assess, contain, and remediate security risk |
| Typical starting point | Errors, latency, resources, signal loss | Events, configurations, behaviors, or vulnerabilities |
| Additional evidence | Traces, logs, deployment changes, dependency metrics | Identities, audit events, resource relationships, detection context |
| Recipients | On-call responders and service owners | Security team and resource owners |
| Actions | Service recovery, rollback, configuration adjustment | Investigation, verification, and measures per granted authority |

An incident may engage both tracks. For example, suspicious traffic exhausting resources causes operational impact and requires security evaluation.

To coordinate well, share common timestamps, resources, and evidence while identifying a clear coordinator. Do not allow two teams to apply conflicting changes unknowingly.

Automating impactful actions must be designed and validated within authorized boundaries. Just because a rule generates a notification is not enough basis for it to alter access permissions or block users.

## 13. Cost and deployment scope

Extended security capabilities may require extra data, additional in-environment components, or extra platform processing. Do not assume every capability is already included simply because the organization uses Datadog for metrics or APM.

When scoping, review:

- Which capabilities actually serve current objectives?
- What extra logs, audit events, or runtime signals are needed?
- Do collection components add resource overhead?
- Which accounts, workloads, and services must be covered?
- Are retention policies and search permissions appropriate?
- Who is responsible for tuning rules and handling findings?

Specific billing factors depend on products and usage agreements. In architectural design, document factors that increase data volume and scope rather than relying on an assumption that all telemetry carries identical cost.

At the same time, avoid optimizing cost solely by dropping data without evaluating its investigative impact. A rarely opened source can still prove vital in a special situation.

## 14. How to scope a Datadog project

Suppose the project goal is "observe the online learning system."

### Step 1: Turn goals into questions

For example:

- Are learners enrolling in courses successfully?
- Which APIs have high latency?
- Which workers process slowly?
- Which data services cause errors?
- Is there a need to detect suspicious login activity?

The first four questions primarily drive operational scope. The last question requires defining separate security data and analysis requirements.

### Step 2: Explicitly document deployed capabilities

An illustrative scope:

```text
Operational scope:
- Infrastructure and service metrics.
- APM for core APIs.
- Collection and analysis of necessary logs.
- Impact-based dashboards and alerts.

Security scope to define separately:
- Authentication event sources.
- Rules and criteria for evaluating suspicious activity.
- Recipients, investigation permissions, and handling workflows.
- Enforcement mechanisms if active protection is required.
```

This describes responsibilities. You do not need to deploy every capability group upfront if they do not belong to assigned goals.

### Step 3: Define evidence of completion

Do not use "feature enabled" as the sole criterion.

For observability, verify that a test request produces signals under the right service and environment, and that a controlled error can be investigated.

For a security detection rule, verify using authorized test data, within the assigned environment and scope, that events are ingested, the rule reacts accurately, and owners receive sufficient context to evaluate.

Verifying prevention mechanisms, if present, must have separate criteria covering enforcement behavior and impact on legitimate activity.

## 15. Request classification exercise

For each request below, identify: primary question, required data types, appropriate capability group, and responsible owner.

| Request | Initial analysis direction |
|---|---|
| Enrollment API p95 rises after deployment | Performance observability and version comparison |
| Many failed login responses | Needs cause categorization; may involve both operations and security |
| A resource has broader access permissions than expected | Configuration and permission assessment |
| A container shows steadily rising memory usage | Resource observability and application behavior |
| A software component has a reported vulnerability | Component verification, impact scope, and remediation plan |
| Want to know if a suspicious request was blocked | Check enforcement evidence of the configured protection mechanism |

Pick two requests and draw the data path from source to analysis. Then answer:

1. How far can existing operational data go?
2. What additional data or context is needed?
3. Which data requires restricted access?
4. Is the result an observation, a detection, or evidence of an enforced action?
5. What criteria suffice to confirm the work is complete?

## 16. Knowledge self-check

1. Why can a system with low latency and a small error rate still carry security risk?
2. Why are rising failed login counts insufficient to prove an attack?
3. How do collecting logs and having security detection rules differ?
4. How does detecting a library vulnerability differ from confirming exploitation behavior?
5. When can a sampling mechanism designed for performance leave data gaps for other objectives?
6. What must be verified before concluding a request was blocked?
7. Why should data viewing permissions and collection configuration permissions be separated?
8. How should a project deploying only metrics, logs, and APM describe its security scope?

Datadog can enable multiple teams to collaborate on system context. That value is clearest when each goal is tied to the right data sources, analysis mechanisms, accountable owners, and completion evidence.
