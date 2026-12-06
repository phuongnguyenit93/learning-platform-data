# Testing Policies That Block Ownerless Rules

In the **Alerts as Code** chapter of `DEVOPS_ALERTING_STRATEGY`, this lesson guides how to test a critical policy: prohibiting alert rules from entering production unless an operationally accountable team is identified. Even a rule with accurate PromQL and sound thresholds creates risk if nobody receives notifications when it fires, a `team` label points to a non-existent group, or recipients lack authority to fix the underlying service.

Ownership policies must be enforced automatically in CI and re-verified against live configurations. Tests must prove both sides: valid rules pass, while rules with missing owners, wrong owners, retired owners, or broken on-call routes are caught. Exceptions must carry an approver, scope, and expiration date so they never become permanent workarounds.

## Learning Objectives

After this lesson, operators will be able to:

- Define a clear ownership contract for alert rules and services.
- Distinguish code owners, service owners, and alert/on-call owners.
- Design validators cross-referencing rules against service catalogs, team registries, and routing.
- Write positive tests, negative tests, edge cases, and integration tests for the policy.
- Block ownerless production rules using fail-closed CI and branch protection.
- Govern shared rules, generated rules, and time-bounded exceptions.
- Audit post-deployment drift and catch live rules that lose ownership.
- Test fallbacks, break-glass procedures, and remediation without dropping critical alerts.

## 1. Why ownership must be tested

An alert is a request for action. When it fires, a team must know they are responsible for investigating, mitigating, or escalating the issue. Without clear ownership, common failures follow:

- Alerts go to an unmonitored default receiver.
- Alerts are ignored due to a missing `team` label or unmatched route.
- Alerts reach the wrong team without dashboard access or runbook knowledge.
- Responders assume another team is handling it, delaying response.
- A shared rule changes and impacts multiple services while nobody owns the shared component.
- After a service transfers teams, stale metadata stays behind and keeps misrouting.

Testing ownership is therefore part of rule quality and deployment safety, on par with syntax, expressions, severity, and runbooks. An alert is release-ready only when its service identity, accountable team, and notification destination are all verifiable.

## 2. Defining the ownership contract

### Distinguishing three types of owners

| Owner type | Responsibility | Where verified |
|---|---|---|
| Code owner | Reviews and approves repository changes | `CODEOWNERS`, branch protection, or reviewer policy |
| Service owner | Accountable for service health, behavior, and SLOs | Service catalog/registry |
| Alert owner / on-call owner | Receives and handles alerts when rules fire | Team registry, on-call schedule, and routing config |

The three roles may belong to the same team, but must never be assumed identical by default. SRE may review every change inside the monitoring infrastructure folder, while alerts for `payments-api` must still page the payments team. `CODEOWNERS` does not configure Alertmanager routes automatically.

### Mandatory fields on a rule

A baseline contract for production rules can require:

| Field | Validity condition | Reason |
|---|---|---|
| `alert` | Unique name following conventions | Identify rule and avoid collisions |
| `service` | Existing, active service ID | Identify affected service |
| `team` | Existing, authorized owning team ID | Identify accountable team |
| `severity` | Within standard value set | Determine handling priority |
| `environment` | Valid value; production gated separately | Define deployment scope |
| `runbook_url` | Required for alerts needing responder action | Provide investigation guidance |
| `dashboard_url` | Required when policy mandates | Enable inspecting related signals |

Never treat arbitrary strings as valid owners. Values like `team: unknown`, `team: TBD`, or `team: platform` (when absent from the registry) must be rejected. Validators must check both existence and active status/alert-receiving capability.

### One primary owner and coordinating teams

Every rule needs one primary owner bearing final accountability. You may list `notify_teams` or coordinating teams additionally, but a list of collaborators does not replace the primary owner. When multiple teams share involvement, the alert must clarify who gets paged first versus who receives informational updates.

## 3. Authoritative data sources for verifying ownership

Validators must cross-reference a managed registry. Example:

```yaml
services:
  payments-api:
    status: active
    primary_team: payments
    code_owner_group: org/payments
    on_call_route: payments-primary
    fallback_team: sre-platform
    runbook_base: https://runbooks.example.invalid/payments

teams:
  payments:
    status: active
    on_call_schedule: payments-primary
    notification_receiver: payments-on-call
  sre-platform:
    status: active
    on_call_schedule: sre-platform-primary
    notification_receiver: sre-platform-on-call
```

URLs and group names here are illustrative. Real systems should reference the service catalog and on-call schedule provider without storing webhook tokens or credentials.

Checks to perform:

1. Does `service` exist in the registry?
2. Is the service `active`, or `deprecated`/`retired`?
3. Does `team` exist, remain active, and have permission to own services?
4. Does the team have a valid on-call schedule or receiver?
5. Does the rule's `team` match `primary_team`, or hold a valid exception?
6. Is the receiver declared in routing config with a fallback present?
7. Does the code owner group exist in source control?

Never duplicate team lists into individual rules. Duplication creates multiple data sources that drift apart. Rules should hold service/team identifiers while validators look up status and ownership relationships from the registry.

## 4. Classifying rules before validation

Not every rule maps to a single concrete service. Policies should classify rule types to apply the right contract.

| Rule type | Required owner | Policy rule |
|---|---|---|
| Service rule | Service's primary team | Valid `service` and `team` mandatory |
| Shared platform rule | Shared component owner | Shared `component` or `service` and platform `team` mandatory |
| Synthetic/global rule | Synthetic or observability program owner | Dedicated owner and route; never leave blank due to broad scope |
| Generated rule | Generator owner and runtime owner | Validate metadata after rendering |
| Temporary migration rule | Approved interim team | Exception, environment, and expiration mandatory |
| Development/test rule | Environment or test group owner | May use sandbox route; never auto-promoted to production |

Shared rules are not exempt from ownership simply because they cover multiple services. Auto-generated rules cannot skip validation either: validators must inspect both template inputs and final rendered artifacts to ensure owner metadata is preserved.

## 5. Building the policy validator

### Validation workflow

A validator can execute in order:

1. Discover all rules in scope and classify each rule type.
2. Parse YAML, rejecting syntax errors or duplicate keys.
3. Validate schema and mandatory fields.
4. Look up `service`, `team`, and `component` in the registry.
5. Compare the rule's `team` with the official owner; verify exceptions on mismatch.
6. Confirm the team is active and mapped to an on-call route/receiver.
7. Confirm `CODEOWNERS` covers the rule path and referenced groups exist.
8. Validate runbook, dashboard, and routing fallback per severity.
9. Report errors with file path, alert name, failing field, and remediation guidance.
10. Exit non-zero on any production policy violation.

### Illustrative pseudocode

```python
def validate_rule(rule, registry, routing, codeowners, environment):
    errors = []

    if not rule.name:
        errors.append("missing alert name")

    service_id = rule.labels.get("service")
    team_id = rule.labels.get("team")

    if not service_id:
        errors.append("missing service label")
    elif service_id not in registry.services:
        errors.append(f"unknown service: {service_id}")

    if not team_id:
        errors.append("missing team label")
    elif team_id not in registry.teams:
        errors.append(f"unknown team: {team_id}")

    if service_id in registry.services and team_id in registry.teams:
        service = registry.services[service_id]
        team = registry.teams[team_id]

        if service.status != "active":
            errors.append("service is not active")
        if team.status != "active":
            errors.append("team is not active")
        if team_id != service.primary_team:
            if not valid_exception(rule, environment, registry):
                errors.append("team does not own this service")
        if not team.on_call_schedule:
            errors.append("team has no on-call schedule")
        if not routing.has_receiver(team.notification_receiver):
            errors.append("team receiver is not configured")

    if not codeowners.covers(rule.file_path):
        errors.append("rule path has no CODEOWNERS coverage")

    if rule.requires_runbook and not valid_url(rule.annotations.get("runbook_url")):
        errors.append("missing or invalid runbook_url")

    if environment == "production" and not routing.has_fallback():
        errors.append("production routing has no fallback receiver")

    return errors
```

This pseudocode explains logic, not a production-ready script. Real validators must support YAML anchors, file includes, generated rules, relative paths, label inheritance, and registry formats. Crucially, every failure branch must return an explicit error—never turn a registry lookup failure into a passing check.

### Testing inheritance and defaults

Some setups attach `team` at the group or template level for child rules to inherit. That works if the final rendered config preserves the label and the validator understands the exact inheritance semantics. Always inspect config after merging/default expansion, not only isolated source files.

If `team` is inherited from a directory or catalog, the validator must verify the effective resolved value. Never approve a rule merely because a parent file lists an owner if the deployment loader does not actually attach that metadata.

## 6. Negative testing and policy matrix

### Positive and negative tests

Policy tests require both valid and invalid fixtures. Minimum matrix example:

| Fixture | Condition | Expected outcome |
|---|---|---|
| Valid rule | Active service, primary owning team, active on-call and route | PASS |
| Missing `team` | Owner label omitted | FAIL |
| Empty `team` | Label exists with empty value | FAIL |
| Fake team | `team: unknown-team` | FAIL |
| Fake service | Service ID missing from registry | FAIL |
| Wrong team for service | Different team from primary owner, no exception | FAIL |
| Inactive team | Retired or disabled team | FAIL |
| Missing schedule | Team exists without on-call schedule | FAIL |
| Missing receiver | Schedule exists but receiver unconfigured | FAIL |
| Uncovered by CODEOWNERS | File lacks review owner coverage | FAIL |
| Missing runbook | Page rule without runbook | FAIL |
| Valid exception | Approved interim team, matching environment, unexpired | PASS |
| Expired exception | `expires_at` has passed | FAIL |
| Ownerless shared rule | Missing component/team owner | FAIL |
| Generated rule drops label | Template specifies team yet rendered output omits it | FAIL |
| Registry unreachable | Unable to verify owner | FAIL closed for production |

Tests must assert both exit codes and error messages. A validator returning exit code 1 while printing only `invalid config` slows triage; authors need to see the file, alert, field, and registry entry involved.

### Boundary and edge-case testing

Beyond basics, test:

- Team renames where a legacy alias persists during a transition window.
- Service ownership changing in the same pull request as a rule.
- Services marked `deprecated` that still retain rules during migration.
- Alert groups containing rules from different services.
- Multi-file includes or template-generated labels.
- Exceptions expiring on deployment day across different timezones.
- Teams with an active schedule that currently has no staffed shift.
- Deleted receivers or edited routes out of sync with the registry.
- Broad `CODEOWNERS` patterns overridden by narrower trailing rules.
- Stale registry responses or transient lookup API failures.

For expiration dates, use ISO-8601 dates with explicit UTC or calendar rules. Never let CI behavior depend on runner timezone. If the registry is unreachable, production CI must fail with an `ownership verification unavailable` error rather than assuming all teams are valid.

## 7. Validating CODEOWNERS and branch protection

Checking alert metadata does not replace checking review gates. CI or repository audits must confirm:

1. Alert files match expected `CODEOWNERS` patterns.
2. Referenced groups exist and hold repository review permissions.
3. Branch protection requires `CODEOWNERS` approval on sensitive paths.
4. PR authors cannot self-approve on behalf of owners if policy forbids it.
5. Changes to the service registry, team mappings, or shared schemas require admin group review.

`CODEOWNERS` example:

```text
/observability/alerts/services/payments-api/ @org/payments
/observability/alerts/services/orders-api/ @org/commerce
/observability/alerts/shared/ @org/sre-platform
/observability/alerts/catalog/ @org/service-owners @org/sre-platform
```

Group names are illustrative. `CODEOWNERS` enforces path-based reviews; it does not prove a team has active on-call coverage or working receivers. Verify branch protection in your SCM platform and test routing independently.

## 8. Testing routing and fallbacks

A rule with a valid owner can still become an orphan alert if routing fails. Test end-to-end from labels to receivers:

- `team=payments` routes to `payments-on-call`.
- `team=commerce` routes to `commerce-on-call`.
- Missing or unknown `team` routes to the fallback receiver and triggers a governance alert.
- Disabled receivers fail CI or activate a defined fallback.
- `severity=page` routes to paging paths; `ticket` must not escalate to paging unintentionally.
- Child and parent routes obey matching/`continue` rules for your Alertmanager version.

Test matrix example:

| Input labels | Expected receiver | Result |
|---|---|---|
| `team=payments`, `severity=page` | `payments-on-call` | PASS |
| `team=commerce`, `severity=ticket` | `commerce-ticket-queue` | PASS |
| Missing `team` | `sre-platform-fallback` + governance alert | PASS |
| `team=unknown` | Fallback + validation failure | PASS |
| `team=payments`, receiver missing | CI FAIL | PASS |

Fallback is a safety net for malformed runtime data, never an excuse to accept ownerless rules. Invalid rules must still be blocked prior to production; fallback protects live alerts or unexpected runtime faults.

## 9. CI/CD integration

### Suggested pipeline

```mermaid
flowchart TD
    A[PR modifies alert] --> B[Parse YAML and validate schema]
    B --> C[Load registry and classify rules]
    C --> D[Validate service/team ownership]
    D --> E[Validate CODEOWNERS and branch policy]
    E --> F[Validate routing and fallback]
    F --> G[Prometheus rule tests]
    G --> H[Negative policy tests]
    H --> I[Render final config]
    I --> J[Review and merge]
    J --> K[Deploy staging/canary]
    K --> L[Verify alert routes and runtime ownership]
    L --> M[Production rollout]
```

If any check fails, the production pipeline must stop. Independent jobs like parsing, schema checks, and unit tests can run in parallel, but deployment must depend on all mandatory gates passing.

### Minimal GitHub Actions example

```yaml
name: validate-alerts
on:
  pull_request:
    paths:
      - "observability/alerts/**"

jobs:
  ownership-policy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Validate ownership
        run: python observability/alerts/scripts/validate_ownership.py
      - name: Validate Prometheus rules
        run: promtool check rules observability/alerts/**/*.yml
      - name: Test ownership policy
        run: python -m pytest observability/alerts/tests/test_ownership_policy.py
```

This configuration is illustrative. Pin action and tool versions per repository policy, install the exact `promtool` version, and ensure shell/runner globbing behaves as intended. Never treat this workflow as proof of `CODEOWNERS` approval; branch protection must be configured separately.

### When warnings are allowed instead of failures

Warnings may be acceptable for development or sandbox rules that never page production. For production, missing owners, non-existent teams, absent receivers, or unverifiable registries must fail closed. If an organization needs a migration grace period, define an explicit deadline and migration scope rather than leaving warnings indefinitely.

## 10. Exceptions and break-glass workflows

### Controlled exceptions

Some temporary rules may lack a service owner, such as discovery alerts during onboarding. Exceptions must contain at minimum:

- `reason`: specific justification.
- `temporary_team`: team accountable in the interim.
- `environment`: allowed deployment scope.
- `approved_by`: approving group or role.
- `expires_at`: expiration timestamp.
- `ticket` or work reference tracking permanent ownership completion.

Validators must verify every field, confirm valid approvers, and reject expired exceptions. Never permit wildcards like `team: any` or broad exceptions covering all production services.

### Break-glass during emergencies

When an urgent rule must ship before normal workflows complete, use an approved break-glass process. Record actor, reason, scope, interim owner, expiration, and post-incident reviewer. The alert must have a working interim receiver from day one. After the incident, commit the change into the repository, run full validators, and close the exception.

Break-glass is not a mechanism to disable validators or bypass branch protection. Any bypass must require dedicated privileges, generate audit logs, expire automatically, and undergo post-use review.

## 11. Post-deployment audits and drift detection

CI checks pull requests, which does not guarantee runtime stays accurate forever. Out-of-band edits, deleted receivers, or retired teams can leave running rules ownerless weeks later.

Run periodic audits to:

1. Fetch live alert rules actually loaded in Prometheus/Alertmanager or equivalent systems.
2. Compare effective `service` and `team` values against the current registry.
3. Confirm teams remain active and schedules/receivers still exist.
4. Detect rules with missing labels, unmatched routes, or broken receivers.
5. Emit drift reports and governance alerts routed to a fallback owner.
6. Track remediation time and escalate persistent production violations.

Governance metrics can include:

```text
alert_rules_total{environment,ownership_state}
alert_rules_missing_owner_total{environment}
alert_rules_unknown_team_total{environment}
alert_routes_without_receiver_total{environment}
alert_ownership_exceptions_expiring_total{environment}
alert_ownership_drift_last_success_timestamp_seconds
```

Avoid putting unbounded rule IDs or filenames into metric labels if doing so inflates cardinality. Store per-rule details in reports/logs while aggregating metrics by `environment`, `ownership_state`, or `team`.

If a running production rule is found without an owner, never bulk-disable rules. Preserve the signal, route via fallback, file a governance incident, and assign remediation. Once the official service/team is confirmed, update the registry, labels, `CODEOWNERS`, and routes together in a reviewed change.

## 12. Complete testing example

Suppose the following rule is added to `payments-api`:

```yaml
groups:
  - name: payments-api.rules
    rules:
      - alert: PaymentsApiHighErrorRate
        expr: sum(rate(http_requests_total{service="payments-api",status=~"5.."}[5m])) > 1
        for: 10m
        labels:
          service: payments-api
          team: payments
          severity: page
          environment: production
        annotations:
          summary: "payments-api error rate elevated"
          runbook_url: "https://runbooks.example.invalid/payments/errors"
```

CI executes:

1. Parse YAML and verify valid alert name, expression, and duration.
2. Look up `payments-api`, confirming the service is active and `primary_team` is `payments`.
3. Look up `payments`, confirming the team is active with an on-call schedule.
4. Confirm receiver `payments-on-call` exists in routing config.
5. Confirm the file falls under `org/payments` in `CODEOWNERS` and the PR holds required approvals.
6. Validate `runbook_url` against internal URL policy.
7. Run `promtool check rules` and rule unit tests.
8. Run negative fixtures proving omitting `team`, changing it to `unknown`, or changing it to `commerce` without an exception all fail the job.
9. Render final config and verify `team=payments` survives all include/template steps.
10. Deploy to staging, fire a controlled test alert, and confirm `payments-on-call` receives it.

If an author drops `team`, the validator reports, for example: `alerts-as-code/services/payments-api/rules/availability.yml: PaymentsApiHighErrorRate: missing required label 'team'`. The PR cannot merge to the production branch until ownership is declared or a valid exception is approved.

## 13. Common design mistakes

- **Checking only non-empty labels:** `team: unknown` passes. Look up teams in the registry and verify active status.
- **Treating CODEOWNERS as alert ownership:** code reviewers may differ from on-call teams. Validate both code ownership and runtime routing.
- **Deriving owners from commit authors:** file creators do not necessarily own operations. Use the service catalog.
- **Passing when registry checks error out:** verification failed, yet the pipeline ships anyway. Production must fail closed when verification is unavailable.
- **Skipping shared/generated rules:** generated outputs can lose metadata. Validate both sources and rendered artifacts.
- **Unbounded exceptions:** temporary waivers become permanent. Require `expires_at` and test expiration logic.
- **Testing only positive cases:** validators remain unproven against orphan rules. Write negative fixtures for every failure condition.
- **Using fallback as ownership:** alerts pile into a shared inbox with nobody accountable. Fallback is only a safety net.
- **Skipping runtime audits:** live configs drift post-merge. Periodically reconcile running rules against the registry.
- **Disabling ownerless alerts:** suppresses health signals. Keep alerts active, route via fallback, and fix ownership.

## 14. Pre-enablement policy checklist

- [ ] Ownership contract distinguishes code owner, service owner, and alert/on-call owner.
- [ ] Service catalog/registry holds service ID, primary team, and active status.
- [ ] Team registry verifies active team status, on-call schedule, and receiver.
- [ ] Production rules carry valid `service`, `team`, `severity`, and `environment`.
- [ ] Shared, synthetic, and generated rules have dedicated ownership categories defined.
- [ ] Validators inspect effective owners after includes, defaults, and template expansion.
- [ ] `CODEOWNERS` covers paths and branch protection enforces required approvals.
- [ ] Routing tests confirm primary receivers, fallbacks, and missing-team handling.
- [ ] Negative tests prove missing owners, wrong owners, inactive teams, and missing routes are blocked.
- [ ] Exceptions include reason, scope, approver, ticket, and expiration date.
- [ ] Production CI fails closed when registry verification is unavailable.
- [ ] Staging tests confirm alerts reach the right on-call team.
- [ ] Runtime audits detect drift and emit governance alerts.
- [ ] Break-glass, post-review, and rollback procedures are documented.

An ownership policy is trustworthy only when tests prove valid rules pass and orphan rules are blocked. Combining registries, `CODEOWNERS`, routing validation, negative tests, and runtime audits ensures every alert carries clear accountability from rule creation through incident resolution.
