# Designing File Structure and Service-Based Ownership

In the **Alerts as Code** chapter of `DEVOPS_ALERTING_STRATEGY`, this lesson guides how to organize alert rules into cleanly structured files and bind operational responsibility to each service. When alert rules, routing, templates, and tests are scattered across one massive configuration, authors struggle to gauge impact scope, reviewers struggle to know who must approve changes, and alerts may reach a team without permission to fix the root cause.

Good alerts-as-code design must answer three questions: where do a service's rules live, who owns changing and maintaining those rules, and how does the system verify that no ownerless rule reaches production. File structure expresses boundaries of responsibility; metadata, registries, `CODEOWNERS`, CI, and routing enforce those boundaries across both development workflows and incident response.

## Learning Objectives

After this lesson, operators will be able to:

- Choose a service-based directory layout to quickly locate rules, routes, tests, and operational docs.
- Distinguish code ownership (who reviews/approves) from operational ownership (who receives and handles alerts).
- Design mandatory metadata so every rule identifies its service, team, severity, and runbook.
- Use a service catalog or registry as the source of truth for owners and alert routing destinations.
- Write automated checks to block rules missing owners, invalid teams, or routes without recipients.
- Manage shared rules, exceptions, ownership transfers, deprecation, and service handoffs.
- Integrate configuration testing, ownership policy checks, and correct-team approvals into CI.

## 1. Principles for organizing alerts-as-code

### Structure reflects service boundaries

A service should have a predictable location holding what its owning team maintains: alert rules, routes or routing metadata, tests, runbook docs, and owner info. When looking up a rule, operators can start from the service name instead of searching a monolithic file spanning thousands of lines.

Reference structure example:

```text
observability/
  alerts/
    services/
      payments-api/
        rules/
          availability.yml
          latency.yml
          saturation.yml
        routing.yml
        tests/
          availability.test.yml
          latency.test.yml
        README.md
      orders-api/
        rules/
        routing.yml
        tests/
        README.md
    shared/
      rules/
        infrastructure.yml
      templates/
        annotations.tmpl
      tests/
    catalog/
      services.yml
    schemas/
      alert-rule.schema.json
    scripts/
      validate-ownership.py
  CODEOWNERS
```

This example illustrates boundaries; adapt directory names and formats to your existing deployment system. Do not add extra nested layers just to mirror every technical label. An on-call engineer needs to locate where to edit a rule in a couple of steps and immediately see who owns it.

### Single source of truth for each piece of data

Avoid declaring the same owner in multiple places and letting values drift apart. You can use a service catalog as the canonical source for `service`, `team`, on-call channel, dashboard, and runbook. Alert files reference the service by a stable identifier; validators check that identifier against the catalog to confirm the owner is active.

If no service catalog exists yet, start with a small registry managed inside the repository. Once a formal catalog exists, migrate to syncing or generating metadata from that source. Either way, clearly establish the authoritative place to update ownership so one person does not edit `CODEOWNERS`, another edits routing, and a third edits a README.

### Separate service-specific configuration from shared components

Rules with service-specific semantics belong in the service directory. Shared infrastructure rules, such as node exporter or monitoring cluster health, belong in the `shared` area owned by the corresponding platform/SRE team. Templates, schemas, and validators also need explicit owners because changing them can affect many services.

Do not move a single service's rule into `shared` simply because others can read it. A rule should only be shared when conditions, labels, priority levels, and operational actions are truly identical. If each service needs a different threshold or runbook, use a parameterized shared module/template and keep concrete configuration with the service.

## 2. Distinguishing code ownership from operational ownership

These two concepts are related but do not replace each other.

| Ownership type | Question to answer | Enforcement mechanism | Expected outcome |
|---|---|---|---|
| Code ownership | Who must review and approve file changes? | `CODEOWNERS`, branch protection, reviewer policy | Changes are reviewed by accountable people |
| Service ownership | Which team owns service health and behavior? | Service catalog/registry | One official owner and contact details exist |
| Alert ownership | Which team investigates when a rule fires? | `team` label/annotation, Alertmanager route, or notification policy | Alerts reach the right on-call team |
| Shared component ownership | Who maintains templates, schemas, base rules, and validators? | `CODEOWNERS` for shared areas and registry | Shared changes have reviewers and operational owners |

A file might be reviewed by the SRE team because it sits in a sensitive configuration area, yet alerts from that file must still route to the payments team if payments owns the underlying service. Conversely, `CODEOWNERS` on the payments directory does not automatically make Alertmanager page the payments team. Both paths must be verified separately.

### Owners must be verifiable identifiers

Use stable team names or service IDs such as `team: payments` and `service: payments-api`, not individual names as long-term owners. Staff rotate, shifts change, and organizations restructure; a team ID can map to the active on-call group or channel in the catalog.

Every service needs at minimum:

- One primary owning team bearing final accountability.
- One active alert destination with on-call coverage or an escalation path.
- Accessible operational dashboards and runbooks.
- A backup owner or fallback route when the primary team is undeclared or unresponsive.
- Designated approvers for ownership changes in the catalog.

If multiple teams collaborate, record the primary owner and coordinating teams separately. Never put a long list of teams into a single `owner` field because routing cannot cleanly determine primary responsibility.

## 3. Naming conventions and rule metadata

### Stable identifiers

Filenames and alert names should describe the service or component along with the detected condition. For example:

- Files: `rules/availability.yml`, `rules/latency.yml`, `rules/queue.yml`.
- Alerts: `PaymentsApiHighErrorRate`, `PaymentsApiLatencySloBurn`, `PaymentsQueueBacklog`.
- Service ID: `payments-api`.
- Team ID: `payments`.

Avoid overly generic names like `HighError`, `CriticalAlert`, or `Rule1`; they do not tell which system produced the signal. Also avoid embedding the environment in the alert name when environment is already represented by a standard label and no separate identifier is needed.

### Labels and annotations

Labels identify, filter, group, and route alerts; they should be stable with a bounded set of values. Annotations provide human-facing content such as descriptions, actions, and runbook links.

Example of a Prometheus alert rule:

```yaml
groups:
  - name: payments-api.availability
    rules:
      - alert: PaymentsApiHighErrorRate
        expr: |
          sum(rate(http_requests_total{
            service="payments-api",status=~"5.."
          }[5m]))
          /
          clamp_min(sum(rate(http_requests_total{
            service="payments-api"
          }[5m])), 1e-9) > 0.02
        for: 10m
        labels:
          service: payments-api
          team: payments
          severity: page
          environment: production
        annotations:
          summary: "payments-api 5xx error rate elevated"
          description: "Check error rate, latency, and dependencies for payments-api."
          runbook_url: "https://runbooks.example.invalid/payments/high-error-rate"
          dashboard_url: "https://monitoring.example.invalid/d/payments-api"
```

URLs in this example are placeholders; in production, replace them with real links having proper access permissions. The expression is also an illustrative schema example—adjust metrics, labels, and thresholds to your actual SLIs/SLOs.

Minimum fields to validate:

| Field | Purpose | Validation |
|---|---|---|
| `alert` | Unique rule name within managed scope | Non-empty, no duplicates |
| `service` | Service identifier | Exists in registry |
| `team` | Accountable operations team | Valid team with active on-call route |
| `severity` | Handling urgency level | Within allowed value set |
| `environment` | Environment scope | Standard value, not arbitrary |
| `summary` | Signal summary | Clear, understandable text |
| `description` | Condition and context | States signal, scope, or first investigation steps |
| `runbook_url` | Handling guide | Valid and accessible URL |

Do not place `runbook_url`, `dashboard_url`, or long explanations in labels. Annotations do not affect alert fingerprints the way labels do, so wording can be refined without creating a new alert identity.

## 4. Service registry and ownership contract

A minimal registry can be represented as follows:

```yaml
services:
  payments-api:
    team: payments
    on_call: payments-primary
    fallback_team: sre-platform
    runbook: https://runbooks.example.invalid/payments
    dashboard: https://monitoring.example.invalid/d/payments-api
    status: active
  orders-api:
    team: commerce
    on_call: commerce-primary
    fallback_team: sre-platform
    runbook: https://runbooks.example.invalid/orders
    dashboard: https://monitoring.example.invalid/d/orders-api
    status: active
```

The registry should store identifiers and references to team/on-call management sources, avoiding tokens or webhook secrets. `fallback_team` receives alerts when primary mappings are missing or invalid; fallback is not a substitute for fixing root ownership.

### Ownership contract for a service

A service is eligible to deploy alerts to production when:

1. It has a unique service ID and `active` status in the registry.
2. Exactly one primary team is assigned final responsibility.
3. The primary team maps to an active on-call route.
4. A fallback team exists to handle cases where routing cannot find an owner.
5. Periodically verified runbooks and dashboards exist.
6. `CODEOWNERS` or an equivalent review policy covers the service's directory.
7. A process exists to update ownership when the service changes teams, renames, or retires.

If a service lacks complete metadata, it may run in development with `severity: ticket` and a sandbox route, but production must be blocked by policy. Never silently route production alerts to a shared mailbox with no accountable person.

## 5. Mapping ownership in CODEOWNERS and routing

### CODEOWNERS for reviews

Example:

```text
# Service-specific rules and tests
/observability/alerts/services/payments-api/ @org/payments
/observability/alerts/services/orders-api/ @org/commerce

# Monitoring infrastructure and shared libraries
/observability/alerts/shared/ @org/sre-platform
/observability/alerts/schemas/ @org/sre-platform
/observability/alerts/scripts/ @org/sre-platform

# Registry affecting ownership and routing
/observability/alerts/catalog/ @org/sre-platform @org/service-owners
```

Group names in the example must be replaced with real teams or groups in your source control system. `CODEOWNERS` only requests reviews by path; enable branch protection or required review rules so unapproved changes cannot merge.

### Routing for firing alerts

Alertmanager or your notification system can route by `team`, `service`, `severity`, and `environment` labels. Conceptual configuration example:

```yaml
route:
  receiver: sre-platform-fallback
  group_by: [alertname, service, environment, region]
  routes:
    - matchers:
        - team="payments"
      receiver: payments-on-call
    - matchers:
        - team="commerce"
      receiver: commerce-on-call
```

This is a simplified example illustrating the mapping; matcher syntax, route order, and evaluation continuation depend on your Alertmanager version and deployment setup. Validate the actual config with the corresponding tool before rollout.

The default route should be a monitored fallback. If the `team` label is missing, the alert must be retained and routed to fallback or generate a configuration error signal—never silently drop it. If a route can match multiple teams, specify the primary receiver and how coordinating notifications are sent so multiple teams do not each assume the other is handling it.

## 6. Policy to block ownerless rules

### Fail closed for production

A production rule without `service` or `team` is an operational risk: when it fires, no team has clear accountability. CI must verify ownership before rules can be merged or released.

Conditions that must fail:

- Missing `service` label or value not present in the service registry.
- Missing `team` label, non-existent team, or team not mapped to an on-call route.
- Rule `team` differs from the registry's `primary_team` without an approved exception.
- Missing `severity` or `severity` outside the standard enum.
- Missing runbook for alerts requiring responder action.
- Service directory lacks valid `CODEOWNERS` or references a deleted group.
- Production route lacks a valid receiver and fallback.
- Shared rule lacks a declared shared component owner.

Never automatically assign ownership from the commit author, pull request creator, or recent file editor. Those signals do not reflect operational accountability and shift with every commit.

### Exceptions must be scoped and time-bounded

Some rules may not belong to a specific service yet, such as new resource discovery rules or temporary migration rules. Exceptions must declare:

- Reason for lacking service-based ownership.
- Temporary responsible team and alert destination.
- Permitted environments.
- Exception approver.
- Expiration date or closure criteria.

Example:

```yaml
ownership_exception:
  reason: "New workload discovery during onboarding"
  temporary_team: sre-platform
  environment: staging
  approved_by: observability-maintainers
  expires_at: "2026-12-31"
```

This is an illustrative internal policy structure. Validators must check the schema, temporary team, environment, approver, and expiration date. Staging exceptions must not automatically extend to production; expired exceptions must fail CI on subsequent changes and generate notifications for remediation.

### Ownerless rules discovered at runtime

When the system discovers a running production rule missing an owner, treat it as a configuration bug to fix. Keep the alert and route it to the fallback team while firing a governance alert such as `AlertRuleMissingOwner`. Never disable the rule just to stop misrouted alerts, as disabling can lose vital signals. Then identify the service and primary team, and update the registry, `CODEOWNERS`, labels, and routing together in a reviewed change.

## 7. Building automated checks in CI

### Validation layers

CI should execute sequentially from simple structural checks to configuration testing:

1. **Syntax check:** YAML parses cleanly, files have valid structure, and no duplicate keys exist.
2. **Schema check:** rules have required fields, valid data types, and conforming labels/annotations.
3. **Registry check:** `service` and `team` exist; `team` matches the primary owner or has a valid exception.
4. **Review permissions check:** paths have valid `CODEOWNERS`; changes are approved by the right team's reviewers.
5. **Routing check:** every team has a receiver, the default route has a fallback, and no production branch lacks a destination.
6. **Rule check:** Prometheus rules are valid, expressions load, and rule unit tests pass.
7. **Behavioral check:** grouping, inhibition, severity, labels, and annotations behave properly for representative cases.
8. **Deployment check:** package exact files, validate final rendered configs, and verify diffs before publishing.

Examples of common configuration check commands (varying by version and project format):

```bash
promtool check rules observability/alerts/services/payments-api/rules/*.yml
promtool test rules observability/alerts/services/payments-api/tests/availability.test.yml
amtool check-config observability/alerts/alertmanager.yml
```

These commands validate rules or Alertmanager config; they do not confirm teams exist, `CODEOWNERS` is accurate, or owners are on call. Ownership requires a dedicated validator cross-referencing rules against the registry and review policies.

### Validator logic example

Pseudocode:

```python
for rule in all_alert_rules:
    service_id = rule.labels.get("service")
    team_id = rule.labels.get("team")

    require(service_id, "missing service label")
    require(team_id, "missing team label")
    require(service_id in service_registry, "unknown service")

    service = service_registry[service_id]
    if team_id != service.primary_team:
        require(valid_exception(rule, service), "team does not own service")

    require(team_has_on_call(team_id), "team has no active on-call route")
    require(valid_runbook(rule.annotations.get("runbook_url")), "missing runbook")
    require(codeowner_rule_exists(rule.file_path), "missing CODEOWNERS mapping")
```

This pseudocode illustrates the policy logic, not a directly runnable script. Real validators must handle file globs, YAML anchors if used, generated rules, shared rules, exceptions, `CODEOWNERS` path matching, and group resolution per your SCM system.

### Negative testing is mandatory

A validator is only proven effective when invalid cases are actively blocked. Minimum test matrix:

| Case | Expected outcome |
|---|---|
| Rule with valid service and team | PASS |
| Missing `team` | FAIL with message identifying file and rule |
| Service missing from registry | FAIL |
| Team non-existent or lacking on-call | FAIL |
| Team is not primary owner, no exception | FAIL |
| Different team with valid, approved exception | PASS within exception scope |
| Expired exception | FAIL |
| Shared rule missing shared component owner | FAIL |
| `CODEOWNERS` points to non-existent group | FAIL |
| Route missing receiver/fallback | FAIL |
| Rule missing required runbook | FAIL |

Error messages should state the file path, alert name, missing field, and how to fix it. Avoid generic messages like `validation failed`, which slow down remediation and encourage teams to bypass checks.

## 8. Managing shared rules and ownership changes

### Shared rules need dedicated owners

Shared rules typically span more than one service. SRE/platform teams may own the shared logic and schema; individual service owners supply parameters and handle impacts on their services. Documentation must distinguish who owns the template from who owns generated instances.

If a template generates alerts for multiple services, the rendered alert metadata must still include the specific `service`/`team`. Never route all template alerts to SRE just because the template resides in an SRE directory.

### Transferring a service

When a service changes owning teams:

1. Update the service registry with the new primary team and on-call route.
2. Update `CODEOWNERS` so the new reviewers are required.
3. Verify routing labels/receivers and fallbacks.
4. Check runbook, dashboard, access permissions, and escalation paths.
5. Run CI ownership and route tests.
6. Perform the change in one pull request approved by both old and new owners or service catalog admins.
7. After rollout, fire a controlled test alert or run route tests to verify delivery to the right team.
8. Remove the old mapping once the handoff is confirmed.

Never change only the `team` label inside an alert file. If `CODEOWNERS`, the registry, and routes are not updated together, changes might be approved by the old team while pages route to the new team, or vice versa.

### Retiring services and deprecating rules

When a service is decommissioned, change its status in the registry to `deprecated` or `retired` per convention. Before deleting rules, verify no traffic, workloads, dashboards, or downstream alert consumers remain. Old rules still need an owner during migration; do not remove ownership at the moment a service shuts down if historical data or uncleaned resources persist.

## 9. Safe change and deployment workflow

An alert rule pull request should show reviewers:

- Responsible service and team.
- Business or SLO reason for adding/modifying/deleting the rule.
- Changed expressions, thresholds, `for`, severity, and labels.
- Runbook, dashboard, and receiver to be used.
- New tests or existing test results.
- Impact on grouping, inhibition, and current routes.
- Rollout, monitoring, and rollback plan.

Reference workflow:

1. Create a branch and modify files in the owning service's directory.
2. Run formatter, schema checks, ownership validator, and rule tests locally.
3. Open a pull request; the system automatically requests `CODEOWNERS` review.
4. CI checks syntax, registry, routes, rule tests, and exceptions.
5. Reviewers verify the rule is actionable, thresholds match SLOs, and the runbook works.
6. Merge under branch protection; deploy to staging or a small subset of services.
7. Verify rules load, alert labels match, routes reach the right team, and no duplicate alerts appear.
8. Expand rollout; monitor alert volume, firing/resolved transitions, and notification errors.
9. If routing or rules cause unexpected impact, roll back the released config version and retain evidence for fixes.

Never edit production config directly to bypass CI. When emergency action is required, follow an approved break-glass procedure recording actor, reason, scope, and expiration; then sync the change back into the repository to avoid drift.

## 10. Complete service example

Suppose `payments-api` is owned by team `payments`. Structure:

```text
observability/alerts/services/payments-api/
  rules/
    availability.yml
    latency.yml
  routing.yml
  tests/
    availability.test.yml
  README.md
```

The service README should include:

```markdown
# payments-api alerts

Service: payments-api
Primary owner: payments
On-call route: payments-primary
Fallback: sre-platform
Dashboard: <internal link>
Runbooks: <internal link>

## Alert inventory
- PaymentsApiHighErrorRate — page — availability runbook
- PaymentsApiLatencySloBurn — page — latency runbook

## Change ownership
CODEOWNERS: @org/payments
Shared policy owner: @org/sre-platform
```

When adding `PaymentsApiHighErrorRate`, the PR must update the rule, tests if behavior changes, and metadata if owner or route changes. CI confirms `payments-api` exists, `payments` is primary team, the team has on-call, the runbook is valid, `CODEOWNERS` exists, and the rule parses. If someone removes the `team` label, CI must fail before merge.

When payments transfers to `commerce-payments`, update the registry, `CODEOWNERS`, and routing mapping in the same handoff workflow. Firing alerts after rollout must reach the new on-call; fallback remains active as a safety net if the new mapping has not rolled out everywhere yet.

## 11. Common design mistakes

- **One monolithic file for all services:** hard to review, prone to merge conflicts, and obscures ownership. Split by service and isolate shared rules.
- **Using CODEOWNERS as routing:** `CODEOWNERS` only governs code reviews; alerts require labels and receivers.
- **Assigning the file author as owner:** creators may switch teams or not be on call. Use service/team IDs from the registry.
- **Checking only non-empty fields:** `team: unknown` passes a non-empty check but cannot route. Validators must verify team existence and on-call coverage.
- **Allowing arbitrary owners differing from the registry:** metadata drifts and alerts misroute. Allow differences only via approved, expiring exceptions.
- **Missing fallback:** rules without a valid team may be dropped or misrouted. Maintain a default receiver and governance alerts for broken mappings.
- **Shared rules lacking owners:** template changes can break many services. Assign a shared component owner and require their review.
- **Non-expiring exceptions:** temporary rules become permanent fixtures. Mandate `expires_at` and test expiration enforcement.
- **Testing only positive configurations:** valid rules pass, yet policy fails to catch ownerless rules. Add negative tests.
- **Out-of-sync ownership transfers:** registry, `CODEOWNERS`, and routing point to different teams. Transfer ownership atomically with full mapping checks.
- **Storing secrets in the repository:** webhook tokens or credentials leak during review. Store only receiver names or secret references; keep actual secrets in a secret manager.

## 12. Pre-merge and pre-release checklist

- [ ] Every rule sits in the directory of the owning service or shared component.
- [ ] Filenames, alert names, and service IDs follow stable conventions.
- [ ] Labels contain `service`, `team`, `severity`, and `environment` per policy.
- [ ] Annotations contain appropriate summary, description, and runbook links.
- [ ] Service/team exist in the registry; primary owner and on-call route are active.
- [ ] `CODEOWNERS` requires the right reviewer groups and branch protection is enabled.
- [ ] Shared rules have a shared component owner.
- [ ] CI checks syntax, schema, registry, ownership, routing, and rule tests.
- [ ] Negative tests prove ownerless rules or invalid teams are blocked.
- [ ] Exceptions specify reason, scope, approver, and expiration date.
- [ ] Default/fallback receiver is monitored; alerts are never silently dropped on missing mappings.
- [ ] No secrets appear in labels, annotations, or the repository.
- [ ] Rollout, post-release verification, and rollback plans are defined.

When file structure mirrors service boundaries and ownership is automatically validated, every alert rule has a home, a reviewer, and an accountable on-call team. CI acts as the gate keeping orphan configurations out of production; the registry, `CODEOWNERS`, and routing work together to keep technical and operational accountability aligned throughout the service lifecycle.
