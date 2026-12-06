# Attaching Remediation Guidance and Initial Verification Steps

When receiving an alert, an on-call engineer often has to decide very quickly: is the issue real, how far does it reach, who is responsible, and what should be checked first. A notification that only says “error rate high” forces the recipient to find dashboards on their own, guess the scope, and ask teammates whether a suitable runbook exists. In the first few minutes of an incident, those search steps slow down response and easily lead to unsafe actions.

An actionable alert needs to carry enough context for the recipient to begin verification. The notification should indicate the service and symptom, start time, impact level, supporting signals, owner, dashboard link, and runbook. The runbook should guide initial checks in order, prioritizing read-only data operations that confirm or refute hypotheses before making changes to the system.

## Learning Objectives

After this lesson, learners can:

- Design concise alert payloads with enough information to begin handling.
- Distinguish information that belongs immediately in the notification from detailed content placed in a runbook.
- Write ordered initial verification steps with expected results and next paths.
- Attach dashboards, runbooks, and investigation links scoped accurately to the service.
- Write safe instructions with owners, stop conditions, and escalation mechanisms.
- Test links and notification content across the entire alerting pipeline.

## 1. Which Questions Must a Notification Answer?

An on-call engineer opening a notification typically needs to answer six questions:

1. **What is happening?** Service name, symptom, and alert condition.
2. **Where is it happening?** Affected environment, region, cluster, endpoint, or journey.
3. **When did it start and is it still ongoing?** Start time, measurement window, latest update, and current status.
4. **Who or what is impacted?** Request/transaction volume, error rate, related SLO, or user scope.
5. **Who is responsible?** Owning team, priority level, and contact/escalation channel.
6. **What should I do first?** Safe verification step, suitable dashboard, and runbook.

A good notification does not need to copy the entire runbook into chat or a pager. It needs to help the recipient understand the situation, locate the right place to view data, and start the first step without guessing.

## 2. Distinguishing Alert Payload from Runbook

Notifications and runbooks serve different purposes:

| Aspect | Alert notification | Runbook |
|---|---|---|
| Purpose | Help recognize the issue and start responding | Guide investigation, mitigation, and recovery verification |
| Length | Short, prioritizing decision-making info | Detailed, ordered, with branching paths |
| Key content | Symptom, scope, time, impact, owner, first step | Prerequisites, queries, expected results, actions, stop conditions, and escalation |
| Audience | Alert recipients, on-call team, coordinators | Engineers assigned to handle or assist the incident |
| Updates | Per alert instance and evaluation cycle | Per service version, procedure, and tooling |

In the notification, keep the three most important things: **evidence**, **first verification step**, and **links to detailed guidance**. Long commands, multi-step queries, dependency diagrams, and recovery procedures belong in a version-controlled runbook.

## 3. Minimum Components of an Actionable Notification

A practical payload usually includes the following parts:

| Component | Recommended content | Example |
|---|---|---|
| Title | Severity, service, and symptom | `SEV2: Checkout error ratio is high` |
| Service/scope | Service, environment, region, cluster, or endpoint | `checkout / production / ap-southeast-1` |
| Timing | Start time and measurement window | `Started 10:42 UTC; 5-minute window` |
| Evidence | Current value, threshold, and baseline | `5xx 4.8%; threshold 2%; traffic 120 req/s` |
| Impact | Affected requests/transactions, related SLI or SLO | `Checkout success rate dropped to 94%` |
| Owner | Responsible team and severity | `team=payments; severity=page` |
| First step | One concrete read-only or verification action | `Inspect error ratio by region and release` |
| Links | Dashboard, runbook, incident, or service catalog | URLs matching environment and service |

Not every alert can estimate business impact immediately. If affected user or transaction counts are not yet available, state the existing metrics clearly and avoid guessing. For example, “120 requests/s, 4.8% returning 5xx” is more trustworthy than “many customers affected” when no user data exists.

## 4. Writing Titles and Summaries

Titles need to be specific enough for the on-call engineer to triage in a notification list. You can use the pattern:

```text
<Severity>: <Service> <Symptom> — <Scope>
```

Examples:

- `SEV1: Payment API unavailable — production / APAC`
- `SEV2: Checkout error ratio high — ap-southeast-1`
- `Warning: Order queue backlog growing — worker cluster`
- `Ticket: Search p95 latency above target — staging`

The summary should be one sentence describing the event, not a generic slogan like “Alert fired” or “System issue”. The description provides measured values, time windows, thresholds, and the first action.

Avoid putting unverified causes into the title. If metrics only show rising timeouts, use `PaymentProviderTimeoutRateHigh`; use `PaymentProviderOutage` only when strong evidence proves a provider outage.

## 5. Designing Initial Verification Steps

The first step in a runbook should help the on-call engineer confirm whether the alert reflects an active condition and what its scope is. Prioritize read-only data operations before changing configurations or restarting components.

A good verification step has four parts:

- **Purpose:** the question this step needs to answer.
- **Operation:** the dashboard, query, command, or status page to open.
- **Expected results:** normal and abnormal signs.
- **Next path:** if result A then what to do; if result B then which step or team to hand off to.

Example:

| Step | Operation | Result to check | Next path |
|---|---|---|---|
| 1. Confirm alert | Open service dashboard and inspect last 5-minute window | Is error ratio still above threshold or recovered? | If recovered, check recovery time and resolve condition; if still failing, continue |
| 2. Isolate scope | Slice by region, endpoint, and release | Are errors concentrated in one region or version? | If yes, identify that component's owner; if no, check shared dependencies |
| 3. Correlate signals | Compare 5xx, latency, queue, and dependency health | Did the signals start at the same time? | Choose the matching investigation branch in the runbook |
| 4. Check changes | Review deploy/config history around start time | Was there a related change right before errors rose? | Gather evidence and coordinate with owner before deciding on rollback |

Do not write “check system” or “look at logs” without naming the service, time range, breakdown dimension, and what needs to be confirmed. Specific instructions help on-call engineers act consistently across shifts.

## 6. Reusable Runbook Structure

A runbook should follow a consistent structure so on-call engineers know where to look:

1. **Purpose and scope:** which alerts use the runbook, and which services/environments apply.
2. **Severity and impact:** severity criteria, related SLO/SLIs, and potential user impact.
3. **Owner and contacts:** primary team, dependent teams, on-call channel, and escalation path.
4. **Prerequisites:** required access permissions, tools, dashboards, and data.
5. **Initial verification:** read-only steps, questions, and expected results.
6. **Branching diagnostics:** common hypotheses, confirmation signs, and how to rule them out.
7. **Mitigation:** approved actions, execution conditions, and risks.
8. **Recovery verification:** metrics, SLIs, logs, or synthetic checks that must pass.
9. **Stop conditions and escalation:** when to stop troubleshooting alone, and when to page specialist teams or an incident commander.
10. **Evidence and updates:** timestamps, queries, decisions, and lessons to record.

Runbooks must clearly mark which operations are read-only, which mutate the system, and who has authority to run them. Never place destructive or production-mutating commands at the top of the page without preconditions and confirmation.

## 7. Runbook Example: Checkout High Error Rate

### Purpose

Guide the on-call team in verifying and isolating the `CheckoutHighErrorRatio` alert when checkout HTTP 5xx exceeds 2% for at least 5 minutes.

### Scope and Owner

- Service: `checkout`.
- Environment: production.
- Primary owner: Payments team.
- Coordinating teams: Platform and the team owning payment provider integration.
- Dashboard: checkout service overview and payment dependency health.

### Initial Verification

1. Open the checkout dashboard, select the exact environment and region from the alert labels. Compare current error ratio against the 2% threshold and the baseline for the same time of day.
2. Check request rate and absolute 5xx count. If traffic is very low, verify sample size before drawing conclusions from a ratio.
3. Slice errors by endpoint, release, and provider. Check whether errors are concentrated after a deployment or on a specific dependency.
4. Correlate p95 latency, timeouts, queue depth, and connection pools in the same window. Record the start time of each signal.
5. Check the most recent deploy/config change and payment provider status. Do not infer causation from temporal coincidence alone.

### Handling Branches

- If errors are concentrated in one release with supporting evidence, contact the release owner and execute the approved rollback procedure.
- If errors are concentrated on one provider, coordinate with the integration team and follow the tested fallback routing procedure.
- If errors span multiple regions or dependencies, expand the incident, notify the incident commander, and continue investigating along the service dependency map.
- If metric data is stale or scraping failed, troubleshoot telemetry per the observability runbook; use an independent measurement source to verify user impact.

### Recovery Verification

- Error ratio returns below threshold for the specified hold duration.
- Checkout success rate and latency return to target levels.
- Queues are drained with no abnormal backlog remaining.
- Transactions are neither lost nor duplicated; necessary reconciliation steps have been performed.
- Alert returns to resolved state and does not recur during the post-recovery observation window.

Rollback, failover, or configuration changes must reference procedures approved by the organization. This runbook only describes how to select a branch; the operator must verify conditions and authorization before mutating production.

## 8. Attaching Accessible and Accurate Links

Links in notifications are only useful when recipients have access and the destination page matches the alert scope.

Provide:

- **Service-scoped dashboard:** pre-opened to the exact service, environment, region, and time range if the platform supports URL variables.
- **Alertname-specific runbook:** link directly to the relevant guidance section, not just the documentation homepage.
- **Service catalog:** owner, dependencies, criticality tier, SLO, and contact channels.
- **Incident or change record:** if a related incident or change already exists.
- **Dependency status page:** affected external providers or upstream systems.

Do not attach a generic dashboard URL that forces the on-call engineer to pick dozens of filters manually. Pass necessary parameters, but avoid putting sensitive data, tokens, personal information, or transaction IDs into URLs that may be logged in many places.

Links need proper access permissions for the on-call team and periodic verification. If a runbook moves, update the rule annotation and verify the link in a notification test. Avoid personal URLs or temporary paths accessible to only one person.

## 9. Putting Content into Alert Rules

Prometheus alert rules support labels for routing and annotations for presenting content. Values that vary per evaluation should go in annotations, not in labels where they alter fingerprints.

Example:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{service="checkout", code=~"5.."}[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          team: payments
          severity: page
        annotations:
          summary: "Checkout error ratio is high in {{ $labels.region }}"
          description: >-
            Error ratio is {{ $value }} for service {{ $labels.service }}
            in {{ $labels.environment }}/{{ $labels.region }}.
            Verify traffic, 5xx count, recent releases and payment dependencies.
          dashboard_url: "https://dashboards.example.invalid/checkout?region={{ $labels.region }}"
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-ratio"
```

`.invalid` URLs are only placeholders; replace them with real internal URLs. This example assumes the metric has `service`, `environment`, `region`, and `code` labels and those labels are preserved in the result. Before deploying, verify that template variables are supported by the platform and that rendered URLs actually open the right dashboard.

## 10. Writing Safe and Executable First Steps

A runbook is a guide for high-pressure moments. Reduce the chance of mistaken actions:

- Start with read-only checks of state, metrics, logs, and change history.
- Explicitly state the environment and resource to inspect to avoid running commands on the wrong cluster.
- Specify the time range and filters to use; avoid commands that return overwhelming output.
- State normal and abnormal results so the on-call engineer does not have to interpret them blindly.
- Clearly mark production-mutating operations, required permissions, approvals, and rollback steps.
- Never ask on-call engineers to paste secrets, tokens, customer data, or sensitive payloads into chat/tickets.
- Do not use deletion, broad restarts, or failover as default steps before verifying cause and impact.
- Record evidence and timestamps before making changes to support post-incident investigation.

If a step can disrupt the service, state prerequisites, impact scope, approvers, and stop criteria. If the on-call engineer lacks permissions or is unsure, the runbook must clearly state which team to escalate to.

## 11. Managing Ownership and Document Lifecycle

A runbook without a maintainer gradually goes stale. Every document should have:

- An owner responsible for content and a backup.
- Applicable service and alertname.
- Version or most recent update date.
- Link to the canonical repository or document management source.
- Review schedule, especially after changes to the service, dashboards, dependencies, or deployment process.
- Feedback channel when instructions are no longer accurate.

Update the runbook in the same pull request that changes an alert rule or instrumentation. When renaming an alert, service label, dashboard variable, or owner, re-verify links and routing. After an incident, record which steps enabled fast verification, which caused confusion, and update the runbook accordingly.

## 12. Testing Notification Content End-to-End

Checking whether an alert expression returns the right value is not enough. Verify the final content received by the on-call engineer:

1. Create a test scenario in staging or a simulated environment so the alert transitions from pending to firing.
2. Check that alertname and labels have the right service, environment, region, severity, and team.
3. Verify summary/description render the right values, with no unrendered template variables or confusing blank fields.
4. Open the dashboard URL and verify filters match the alert instance.
5. Open the runbook URL using an on-call engineer's account; confirm access and the exact guidance section.
6. Execute the initial verification steps on test data; check whether results and next branches are clear.
7. Verify the notification delivers via the expected receiver, grouping preserves context, and escalation works.
8. Recover the test data, verify the alert resolves, and check that the resolution notification has enough information.

Test missing labels or annotations, broken URLs, inaccessible dashboards, moved runbooks, and alerts grouped across multiple instances. Never use production to induce incidents or make mutating changes solely to test notifications without an approved drill plan.

## 13. Common Mistakes

- **Sending only alert name and value:** on-call has to hunt for service, scope, and guidance. Add owner, timestamp, impact, and links.
- **Stuffing the whole runbook into the notification:** long content is hard to read on pagers and chat. Keep the first step, move detailed guidance to the runbook.
- **First step too vague:** “check logs” does not state filters or what to look for. Specify service, window, and question.
- **Only system-mutating commands:** on-call may restart or rollback before verifying. Start with read-only checks and decision criteria.
- **Linking to dashboard homepage:** recipients waste time picking service and filters. Create properly scoped links.
- **Runbook with no owner:** content becomes outdated as the service changes. Assign an owner and review schedule.
- **Inaccessible URLs:** link exists but on-call cannot open it. Test with an actual on-call role.
- **Putting dynamic data in labels:** fingerprints change and notifications split. Place measured values in annotations.
- **Not testing templates:** notifications show unrendered variables or miss critical fields. Test final rendered payloads through real receivers in a test environment.
- **No recovery criteria:** alert resolves, yet on-call does not know whether the service is stable. Specify target SLIs, backlog, and observation window.

## 14. Pre-Enablement Notification Checklist

- [ ] Title states service, symptom, and severity per convention.
- [ ] Notification includes environment, region/cluster, and start time.
- [ ] Includes current value, threshold, measurement window, and traffic/denominator when needed.
- [ ] Includes SLI/SLO impact or clearly states impact data is unavailable.
- [ ] Includes owner, receiving team, and escalation level.
- [ ] Includes a concrete, read-first initial verification step.
- [ ] Includes service- and scope-matched dashboard URL and runbook URL.
- [ ] Runbook includes prerequisites, expected results, handling branches, and stop criteria.
- [ ] Production-mutating operations are marked with proper permissions and approvals.
- [ ] No secrets, tokens, or personal data in labels/notification URLs.
- [ ] Runbook has an owner and is reviewed alongside service/rule changes.
- [ ] Tested payload rendering, links, routing, grouping, escalation, and resolve.

### Practice Exercise

An alert currently sends this content:

```text
ALERT: HighErrorRate
value=0.08
```

Additional context shows the errors belong to the `checkout` service, production environment, region `ap-southeast-1`; the 5xx rate is 8% over 5 minutes, threshold is 2%, traffic is 80 requests/second, and payment success rate dropped from 98% to 91%. Owning team is Payments. The runbook has steps to check the dashboard, slice by release/provider, and inspect recent changes.

Rewrite the notification so the on-call engineer knows what to do first, then determine which content belongs in the runbook rather than the notification.

**Suggested answer:** The title can be `SEV2: Checkout error ratio high — production / ap-southeast-1`. The body states the 8% 5xx rate against the 2% threshold over a 5-minute window, 80 req/s traffic, and payment success dropping from 98% to 91%; owner Payments. The first step is to open the checkout dashboard filtered to the matching region and release, confirm whether errors are ongoing, and slice by provider. Attach dashboard and runbook links. Detailed queries, rollback/failover branches, execution permissions, and recovery criteria belong in the runbook.

## Conclusion

Alert notifications must help recipients recognize the issue, understand its scope, and begin verification immediately. Runbooks provide the detailed investigation sequence, expected results, handling branches, stop conditions, and recovery verification methods. Prioritize safe first steps, attach service-accurate links, maintain ownership, and test the final content through the actual receiving channel. When notifications and runbooks are designed together, on-call engineers can move from signal to action with less guesswork and fewer risky operations.
