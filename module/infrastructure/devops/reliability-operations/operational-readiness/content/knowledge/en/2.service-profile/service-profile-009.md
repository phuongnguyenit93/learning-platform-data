# Documenting Assumptions, Usage Limits, and Unsupported Cases

A service profile describes what a service is designed to do, under what conditions it operates, which components it depends on, and which needs it does not yet meet. Within Operational Readiness, this profile helps reviewers understand the exact scope the team commits to operating. It also enables development, SRE/operations, support, and service owners to make decisions from a shared set of facts.

A good profile does more than list features. It must explicitly record unproven assumptions, known limits, safe operating conditions, and unsupported cases. If a service was only load-tested up to a specific level, depends on an external vendor, or lacks a recovery procedure for a particular data type, those facts must appear in the profile. When assumptions change or limits are lifted, the profile must be updated with fresh evidence.

A service profile does not replace architecture docs, runbooks, security policies, or SLO agreements. It gathers the foundational context readers need to understand where those documents apply and where caution is required. For module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, the profile serves as an input to readiness reviews, release decisions, and operational handover.

## Distinguishing assumptions, limits, and unsupported cases

These concepts often appear together yet carry distinct meanings. Naming them accurately helps the team choose the right handling.

| Concept | Meaning | How to document | Illustrative example |
|---|---|---|---|
| Assumption | Something the team treats as true for design, estimation, or operations, not yet fully verified | Record basis, confidence level, verification method, owner, and impact if false | The team assumes the external identity provider meets a specific response time bound |
| Limit / constraint | A known boundary in design, configuration, capacity, or process | Record measured value or applicability conditions, measurement method, controls, and re-evaluation threshold | One worker handles up to a concurrency level verified in testing |
| Unsupported use case | A need or usage pattern outside what the service currently fulfills or has verified | Clearly describe unguaranteed behavior, rationale, alternatives if any, and conditions for future support | The service does not yet support synchronous processing of files exceeding published size limits |
| Known issue | Confirmed misbehavior or defect under specific conditions | Record impact, reproduction conditions, mitigations, owner, and fix status | A reporting query may respond slowly when data exceeds a specific threshold |
| Dependency | Component, team, or vendor required for the service to function or maintain operations | Record owner, relevant contracts or commitments, failure modes, and response plans | API requires identity service, database, and third-party payment gateway |

An assumption can become a limit once measured and confirmed. An unsupported use case may enter a roadmap, yet is only considered supported after implementation and verification evidence exist. A known bug should not be vaguely labeled a "limit" if it causes the service to violate commitments.

## Why service scope must be explicitly documented

**Enables properly scoped release decisions.** Approvers must know which traffic types, data, regions, integrations, and usage patterns a release candidate was evaluated for. If a critical case falls outside tested scope, a Ready decision does not automatically cover it.

**Clarifies SLO/SLI conditions.** SLIs and SLOs are only meaningful when you know which journeys, time windows, and load conditions they measure. If an endpoint, customer group, or dependency is excluded from measurement, that exception must be disclosed with rationale.

**Prevents ungrounded capacity commitments.** A peak load number is only meaningful alongside configuration, dataset, test duration, error rate, and load generation method. Never turn a test-environment result into an unconditional guarantee across all production configurations.

**Supports incident response and handoff.** When on-call responders know what lies outside supported scope, they can triage requests better, spot misuse, and route issues to the right team. The profile also helps support explain limits to users with consistent facts.

**Manages change risk.** When an assumption ceases to hold, the team can pinpoint which architectural choices, alerts, capacity plans, or recovery procedures are affected and require re-evaluation.

## Minimum structure of a service profile

The profile should live where relevant teams can find it, with an owner and change history. Structure may vary by organization, yet should answer the following groups of questions.

### 1. Service identification and purpose

Record the service name, identifier if applicable, short description, service owner, development team, operations team, support channels, and related systems. Describe purpose through journeys or outcomes users need to achieve, not merely technology names.

This section should specify:

- Target audience and primary user groups.
- Critical capabilities or business journeys.
- Supported environments and deployment regions.
- Criticality and expected impact during disruptions.
- Support hours, on-call model, and escalation contacts.
- Services, vendors, and internal teams the service depends on.

If the service has multiple components or support tiers, state clearly which components belong to the service owner's scope and which are managed by other teams. Do not force readers to guess responsibilities solely from an architecture diagram.

### 2. Supported usage scope

Describe the conditions the service is designed and verified to handle. Scope may include request types, protocols, client versions, data sizes, regions, authentication methods, integration patterns, concurrency levels, or retention periods.

For each important condition, distinguish:

- **Supported and verified:** backed by appropriate testing or operational evidence.
- **Conditionally supported:** applies only when specific conditions hold, such as size limits, configuration, or calling patterns.
- **Experimental:** usable in limited environments or user groups, not yet a production commitment.
- **Unsupported:** outside current commitment scope.

Do not use the word "supported" unless the team has defined test methods and pass criteria. For critical services, supported scope should be reflected in acceptance tests, user documentation, and release criteria.

### 3. Assumptions and verification methods

Assumptions must be logged as trackable items. A statement like "traffic will be stable" cannot be managed. Frame assumptions as observable or verifiable conditions, such as "peak-hour request rate stays within the load model used in testing," and state which data source will confirm it.

Each assumption should include these fields:

| Field | Question to answer |
|---|---|
| ID and description | What exactly is the team assuming? |
| Basis | Does the assumption stem from requirements, historical data, contracts, design, or team judgment? |
| Scope | Which components, environments, users, or journeys are affected? |
| Confidence level | Is it verified, partially evidenced, or still an assumption? |
| Verification method | Which test, telemetry check, vendor confirmation, or contract review is needed? |
| Owner and due date | Who is accountable for verification, and by when must it finish? |
| Impact if false | How does it affect SLOs, security, data, capacity, recovery, or release? |
| Status | Open, verifying, confirmed, invalidated, or conditionally accepted? |

Prioritize verifying assumptions that could alter release decisions or cause major user impact. A low-risk assumption may be accepted temporarily if it has an owner and a review date. Assumptions touching data protection, access control, recovery, or incident detection require stricter evidence.

### 4. Technical and operational limits

Limits may arise from architecture, configuration, platforms, service contracts, processes, or team capacity. Record measured values and the conditions that produced them. If no measurement exists, mark the limit as an estimate and include a verification plan.

Limit categories commonly requiring review:

- **Capacity and performance:** throughput, connections, concurrency, latency, payload size, processing time, storage capacity, data growth rate, and resource limits.
- **Availability:** single points of failure, deployment regions, maintenance windows, fault detection times, failover capability, and conditions affecting SLOs.
- **Data:** permitted data types, sizes, formats, consistency, retention times, recovery times, and deletion requirements.
- **Security:** supported auth mechanisms, maximum privileges, network limits, secrets management, encryption requirements, and prohibited actions.
- **Integrations:** protocol versions, vendor quotas, timeouts, retry limits, API call rates, and behavior when dependencies are unavailable.
- **Operations:** support hours, target response times, on-call coverage, maintenance windows, change processes, and actions requiring approvers.

Never record a number detached from its measurement conditions. For instance, "achieved 500 requests/second" must be paired with machine specs, instance counts, request types, data sizes, duration, percentile latency, error rate, and dependency health. Readers must know which production configuration that result applies to.

### 5. Unsupported cases and handling

List specific scenarios the service does not handle or has not verified. Avoid vague statements like "does not support heavy load" or "does not support complex integrations." Specify identifiable conditions such as protocol types, versions, sizes, regions, data formats, or behaviors.

Each case should include:

- Description of the out-of-scope usage or need.
- Reason it is unsupported: technical capacity gaps, lack of testing, external dependencies, security risk, or outside product commitment.
- Expected behavior if users attempt it anyway; state only known behavior, never guess.
- Impact on data, security, reliability, and operational support.
- Approved workaround or alternative if available.
- Decision owner, conditions for re-evaluation, and status.

If an unsupported case could trigger a severe incident, reinforce it with technical controls or intake procedures—such as rejecting invalid requests, restricting permissions, alerting, or guiding users. Documenting it alone without detection or prevention may not sufficiently control risk.

### 6. Dependencies, external assumptions, and failure modes

For each critical dependency, record the component or vendor name, dependent capability, owner, connection method, relevant service commitments, and what happens when the dependency is slow, erroring, or unavailable.

Clarify whether the service can continue in degraded mode, which requests must be rejected, whether data is queued, and how recovery works once the dependency returns. If the service relies on vendor quotas or limits, document the source of truth, monitoring mechanism, and response plan if quotas change.

A dependency without a clear owner or failure response plan is an operational risk to surface in ORR. The profile need not duplicate entire architecture diagrams, yet must provide sufficient links or identifiers for reviewers to locate details.

### 7. Relationship to SLIs/SLOs, alerting, and recovery

The profile must specify which SLIs/SLOs apply to the described service scope. State the measured user journeys, data sources, measurement windows, exclusions, and handling when operating outside supported scope. Never exclude error traffic or problematic users merely to make metrics look better.

For alerting, note detectable critical conditions, alert-receiving teams, and matching runbooks. If a limit can be exceeded, specify which telemetry signals approach toward that limit, which thresholds require action, and who is accountable.

For data and recovery, document backup scope, integrity assumptions, restore conditions, and cases lacking a recovery procedure. If RTO or RPO only holds in a specific configuration or region, state that condition explicitly. Any plan never rehearsed must be marked unverified.

## Documentation templates for the profile

The tables below are structural templates. Example values illustrate formatting only, not commitments or live metrics of a specific service.

### Assumptions table

| ID | Assumption | Basis and scope | Verification method | Owner / due date | Impact if false | Status |
|---|---|---|---|---|---|---|
| A-01 | Peak-hour traffic falls within the tested load model | Forecast data for primary API journey | Compare telemetry post-rollout and re-run load tests if traffic shifts | Service owner / before broad rollout | Higher latency, higher errors, potential SLO breach | Needs verification |
| A-02 | Identity provider maintains sufficient quota for expected load | Current quota info and contract | Confirm quota, configure usage alerts, and test limits in staging | Integration owner / before release | Users unable to authenticate or rate-limited | Verifying |

### Limits and unsupported cases table

| ID | Type | Condition or boundary | Evidence / verification status | Impact | Handling and re-review conditions |
|---|---|---|---|---|---|---|
| L-01 | Limit | A deployment config is only verified up to the load in the test report | Load test report tied to specific version and configuration | Results cannot be extrapolated to other configurations | Re-test when configuration changes or load forecasts exceed scope |
| U-01 | Unsupported | An integration type has not been tested or lacks a support agreement | No compatibility evidence | May fail or lack support during outages | Use approved integration pattern; open review when demand and test plan exist |

### YAML assumption record

The example below illustrates storing an individual assumption in a document management system. Organizations may adapt field names to their tooling while keeping sufficient traceability.

```yaml
id: A-03
description: "Peak traffic stays within the range used for capacity testing"
scope:
  service: "example-api"
  environment: "production"
basis: "Traffic forecast provided by the product team"
confidence: "partial"
verification:
  method: "Compare telemetry and run load tests"
  owner: "service-owner"
  due_date: "YYYY-MM-DD"
impact_if_false:
  - "Increased latency"
  - "Error rates may breach SLO"
status: "open"
last_reviewed: "YYYY-MM-DD"
```

Dates and identifiers in the example are placeholders. When applying this, populate real data and link to accessible evidence.

## How to verify and manage information lifecycle

Logging an assumption is only the first step. The team needs a plan to convert it into verified fact or a conditionally accepted decision.

**Select appropriate verification methods.** Capacity assumptions require load data or tests; quota assumptions require vendor confirmation and usage tracking; recovery assumptions require performing a restore; access assumptions require checking configs and testing access; support accountability assumptions require confirmation from the receiving team.

**Tie evidence to versions and conditions.** Store links to test results, dashboards, contracts, architecture decisions, or drill minutes. Record service version, configuration, environment, and timestamp of the evidence. Evidence from older versions may remain helpful yet does not automatically validate a new version.

**Track status and deadlines.** An item can be open, verifying, confirmed, conditionally accepted, invalidated, or closed. Every unclosed item must have an owner and review date. If a deadline passes without evidence, escalate the risk or make a fresh decision instead of letting items linger indefinitely.

**Review on changes.** Update the profile when architecture, configurations, traffic, data types, vendors, deployment regions, SLOs, RTO/RPO, on-call coverage, or support scope change. After major incidents or failed drills, revisit related assumptions to identify needed fixes.

**Preserve decision history.** When a limit changes or an unsupported case enters scope, record effective date, approver, applicable version, and verification evidence. Do not overwrite history in ways that prevent operators from seeing under which conditions an older release was evaluated.

## Using the service profile in Operational Readiness Review

Prior to ORR, the service owner should provide an up-to-date profile and highlight items affecting the release candidate. Reviewers do not need to read every detail sequentially; they should focus on assumptions and limits tied to upcoming changes, criticality, and known risks.

During the review session, ask sequentially:

1. Does the evaluated scope match how the service will be used post-release?
2. Are there unverified critical assumptions that could alter the go/no-go decision?
3. Are capacity, data, security, and dependency limits measured or controlled in production?
4. Could an unsupported case be triggered accidentally or misused? Are appropriate rejection, alerting, or alternative guidance mechanisms in place?
5. Do on-call responders know how to recognize when the service nears a limit and where to find runbooks?
6. Do residual risks have authorized acceptors, expiration dates, and re-review conditions?

The profile can lead to three distinct outcomes:

- **Sufficient evidence within scope:** critical assumptions are verified, limits are controlled, and unsupported cases are disclosed, prevented, or handled appropriately. ORR can proceed through remaining criteria.
- **Conditional:** unresolved assumptions or limits remain, yet risks are assessed with clear acceptors, compensating controls, release scope, and deadlines. Phased rollout or heightened monitoring may be required.
- **Not ready:** missing ownership info, uncontrolled critical risks, live scope exceeding evidence, or no way to detect and respond to an important limit. Additional evidence or controls are required before release.

Never let a "verifying" item automatically flip to passing on launch day. Decision-makers must understand the uncertainty and consequences if an assumption proves false. Risks affecting data safety, access control, recoverability, or incident detection must follow organizational release-blocking criteria.

## Example: profile for a request-processing API

Suppose a team builds an API that intakes requests from client apps and delegates part of the work to an external service. This is a hypothetical example illustrating profile documentation; it does not represent a live system's configuration or commitments.

**Supported scope:** The API accepts requests matching published schemas and auth mechanisms, deployed in organization-approved environments. Key journeys have success rate and latency metrics. Supported client versions must be listed and compatibility-tested.

**Assumptions to verify:** expected peak traffic stays within the tested load range; the external vendor has adequate quota; incoming data matches expected sizes and formats; the on-call team has access to dashboards and incident tools. Each assumption has a verification method and owner.

**Known limits:** some requests depend on the vendor's throughput and quota; end-to-end latency may rise when the dependency slows down. This limit must be measured via telemetry, governed by timeouts and retries, and alerted on when dependency error rates rise.

**Unsupported cases:** an untested integration protocol and a payload type outside the published schema. The API must reject or handle them per the defined error contract; users are guided to use supported protocols and schemas. The team should not silently transform data in unverified ways.

**ORR implications:** reviewers check whether load tests represent expected traffic, quotas are confirmed, dependency alerts route to on-call, and runbooks cover timeout remediation. If no controls exist for quota exhaustion, that may be a release blocker or require a scoped rollout with explicit risk acceptance.

Post-release, if telemetry shows live traffic exceeding assumptions or the vendor alters quotas, the service owner updates the profile, evaluates impact on SLOs and capacity, and decides whether to scale, rate-limit, or change integration patterns. The profile thus reflects live state and informs subsequent operational decisions.

## Common mistakes when writing the profile

- **Recording assumptions as facts:** readers cannot tell what was measured versus forecasted. Mark confidence levels and verification methods.
- **Stating limits without measurement conditions:** a capacity number without configuration, load shape, and error rate is easily misread as a universal guarantee. Record context and evidence.
- **Describing unsupported cases too vaguely:** support and users cannot tell which cases are excluded. Describe them using identifiable conditions and expected behavior.
- **Failing to assign owners:** open items lack tracking and get forgotten. Every item needs an owner and review date.
- **Failing to update after changes:** stale profiles mislead reviewers into wrong decisions. Trigger reviews on changes and preserve history.
- **Documenting without controls:** a critical limit requires detection or prevention through configuration, telemetry, testing, or procedures. Documentation is part of control, not the entire control.
- **Marking every exception as accepted:** conditional acceptance requires authorized approval, scope, mitigations, and expiration dates. Never let exceptions become indefinite commitments.

A service profile delivers value when developers, operators, and decision-makers share a clear understanding of operating scope, remaining assumptions, and unsupported cases. When backed by evidence, owners, and review dates, the profile becomes a reliable foundation for ORR, releases, and operational handover.
