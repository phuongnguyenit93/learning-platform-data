# Validating Syntax and Label Contracts in CI

An alert rule can be valid YAML and still fail operationally. For instance, Prometheus accepts the rule, yet a missing `team` label leaves Alertmanager unable to find a route; a misspelled `severity` value drops the alert into the default receiver; or a `service` label varying per pod causes a single outage to spawn hundreds of fingerprints. Such bugs often surface only when a real alert fires.

In **DEVOPS_ALERTING_STRATEGY**, validating alerting configuration in CI must verify both syntax and the contracts that downstream components rely on. CI must check rule files, Alertmanager config, templates, required labels, allowed value sets, label-to-route relationships, and firing/resolved behavior using test fixtures. The goal is catching defects before merge and guaranteeing an alert can be identified, routed, rendered, and handled accurately.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish YAML syntax, Prometheus rule validity, Alertmanager config validity, and label contracts.
2. Select validator tool versions matching your runtime versions.
3. Define required labels and allowed value sets per alert category.
4. Validate labels used for routing, ownership, severity, and grouping.
5. Detect high-cardinality labels, dynamic labels, and non-canonical values.
6. Use `promtool`, `amtool`, and policy-as-code in CI pipelines.
7. Write rule unit tests covering firing, resolution, thresholds, and output labels.
8. Design fail-fast CI with contextual error messages and zero secret leakage into logs.
9. Prevent syntactically valid configurations with broken contracts from being deployed.

## 1. Four required layers of validation

An alerts-as-code validation pipeline should separate at least four layers:

| Layer | Question | Tool or check method |
|---|---|---|
| YAML syntax | Does the file parse cleanly with valid YAML structure? | YAML parser, `yamllint`, or equivalent |
| Product syntax/semantics | Are Prometheus rules and Alertmanager config valid for the target version? | `promtool`, `amtool` |
| Label contract | Does the alert carry required labels, valid value types, and routing conventions? | Policy-as-code, schema validation, custom linter |
| Behavior | Does the rule fire/resolve properly with expected inputs and outputs? | `promtool test rules`, integration tests |

Running only a YAML parser is insufficient. A file that parses cleanly can still contain fields unsupported by Alertmanager, broken PromQL, unmatched routes, invalid labels, or notifications routed to the wrong team.

Nor should a zero exit code from `promtool` or `amtool` be mistaken for full routing contract compliance. Those tools validate product structure and semantics; they do not know internal conventions such as which team owns a service, which severities may page, or which labels are mandatory.

## 2. Establishing a source of truth for the label contract

The label contract must be defined and reviewed as an interface between rule authors, Prometheus, Alertmanager, notification receivers, dashboards, and incident workflows.

A typical contract might include:

| Label | Required | Value set / rules | Purpose |
|---|---|---|---|
| `alertname` | Yes, declared by rule | Stable name describing the symptom | Identify alert type |
| `service` | Yes for service-level alerts | Approved service slug from catalog | Ownership and routing |
| `team` | Yes for actionable alerts | Allowed team slug | Select accountable team |
| `severity` | Yes | `page`, `ticket`, `warning`, or internal enum | Priority and receiver |
| `environment` | Yes | `production`, `staging`, `development` | Environment isolation |
| `region` | Per service topology | Valid region slug | Isolate impact scope |
| `cluster` | When cluster-scoped | Stable cluster ID | Grouping and triage |
| `component` | When layer distinction is needed | `api`, `worker`, `database` from enum | Targeted action |
| `runbook_url` | Usually an annotation | Valid documentation URL, never a secret | Handling instructions |

This list is illustrative. Each organization must tailor its contract to its actual routing tree and service catalog. Do not mandate `region` on every alert if a service is single-region; instead, specify clearly when fields are mandatory versus optional.

The source of truth should live in version control and drive both CI checks and configuration generators. Copying contract definitions manually across multiple workflows causes drift. Maintain schemas or policies in a single place with explicit owners, reviews, and change history.

## 3. Distinguishing labels from annotations

Labels affect alert identity, fingerprints, grouping, inhibition, and routing. Changing a label can make Alertmanager treat an alert as a separate instance.

Annotations supply display details such as summary, description, observed values, and runbook links. They should never serve as routing keys.

Example:

~~~yaml
groups:
  - name: api-slo
    rules:
      - alert: ApiHighErrorRatio
        expr: |
          service:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          service: checkout
          team: commerce-platform
          severity: page
          environment: production
        annotations:
          summary: "Checkout API error rate is elevated"
          description: "Current error ratio is {{ $value }}."
          runbook_url: "https://runbooks.example.invalid/checkout/errors"
~~~

Labels in this example are stable, low-cardinality values used for routing. Measured values belong in annotations. Never create labels like `current_value`, `request_id`, `user_id`, `timestamp`, or strings changing on each deployment. Such values multiply fingerprints, cause identity flapping, or trigger alert storms.

A good contract validates both label presence and label stability. Having all required labels while populating them with dynamic values still breaks the contract.

## 4. Label contracts must reflect Alertmanager routing

Suppose the routing tree branches on `severity` and `team`. CI must guarantee alerts carry values matching the expected routes.

Route example:

~~~yaml
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
    - matchers:
        - severity="ticket"
      receiver: service-ticket-queue
    - matchers:
        - team="commerce-platform"
      receiver: commerce-chat
~~~

If an alert carries `severity: critical` while routes only match `page`, it may fall through to the default receiver. The YAML remains valid, yet routing behavior fails. CI must enforce the `severity` enum and its mapping to receivers.

If a child route requires both `team` and `severity`, the contract must validate the pair. For instance, production service pages require a valid `team`; staging alerts must not route to production pagers unless policy allows it.

You do not necessarily need a separate YAML-parsing test for every single route. You can build a test matrix from label fixtures and verify expected receivers via a tool or integration harness. What matters is testing routing semantics, including route ordering, `continue`, fallbacks, and the default receiver.

## 5. Common label errors to block

| Error | Example | Consequence |
|---|---|---|
| Missing owner | No `team` label | Alert has no clear accountable responder |
| Invalid enum | `severity=critical` when contract allows only `page`/`ticket`/`warning` | Alert hits unintended route |
| Wrong service slug | `checkout-api` instead of `checkout` | Catalog lookup or ownership mapping fails |
| Wrong environment | `prod` instead of `production` | Environment isolation policy misses |
| Missing conditional region | Regional alert lacking `region` | Grouping and triage lose scope |
| Dynamic label | Pod UID, request ID, timestamp | Fingerprints and cardinality explode |
| Inconsistent casing | `CommercePlatform` instead of `commerce-platform` | Matchers fail to match |
| Annotation instead of label | `team` placed only in `description` | Alertmanager cannot route by team |
| Label used for metric data | `latency_ms=823` | Creates new fingerprint whenever value changes |
| Conflicting labels | `service=checkout`, `team=identity` | Pages go to the wrong team |

CI should report the exact file, rule name, missing or invalid label, received value, and expected contract. Never emit a bare "validation failed" without telling the author how to fix it.

## 6. Choosing the validation toolkit

A typical toolkit includes:

- `promtool check rules`: checks rule files with Prometheus's parser and validator.
- `promtool test rules`: executes rule unit tests from test fixtures.
- `amtool check-config`: validates Alertmanager configuration.
- YAML linter/parser: catches malformed YAML, indentation errors, and duplicate keys where supported.
- Policy-as-code: validates required labels, enums, naming, routing metadata, and annotation contracts.
- Integration tests: verify actual routing, receiver mapping, and final payloads.

Pin CI tool versions to your running Prometheus/Alertmanager versions or an approved compatibility matrix. If CI runs a newer `promtool` than runtime, rules may pass pipeline checks yet fail on production servers. Conversely, an outdated tool may reject new syntax that the target runtime supports.

Log tool versions in CI output. Upgrading validation tools should coincide with runtime upgrades or compatibility reviews.

## 7. Validating Prometheus rule files with promtool

A basic CI job:

~~~bash
promtool check rules rules/*.yml
~~~

This command validates the specified rule files. In real repositories, avoid overly broad globs if directories contain non-rule files; specify exact paths or include files via the module's manifest.

When multiple files or rule groups exist, validate all files assembled into the same runtime configuration. Individual files may pass in isolation while the combined set introduces duplicate recording rule names, label conflicts, or unloaded rule groups.

CI must fail immediately whenever `promtool` returns a non-zero exit code. Never swallow parser errors just to keep pipelines green.

## 8. Validating Alertmanager config with amtool

Alertmanager configuration must also be validated using a version-matched tool:

~~~bash
amtool check-config alertmanager.yml
~~~

Beyond syntax, verify elements that govern behavior:

- Root route has a valid default receiver.
- Receivers referenced by routes actually exist.
- Matchers use exact canonical label names and values.
- `group_by`, `group_wait`, `group_interval`, and `repeat_interval` are appropriate.
- Inhibition source/target matchers and `equal` lists are not overly broad.
- Referenced template files exist and parse cleanly.
- Secret references/file paths exist in the deployment environment; CI never prints secret values.
- Test/staging receivers do not accidentally point to production channels.

`amtool` validates configuration within the scope of its version. Some bugs only appear when templates render real payloads or provider endpoints are called; dedicated template tests and integration tests remain necessary.

## 9. Building the label contract policy

At minimum, the policy should enforce:

1. Every alert rule defines `alertname`.
2. Actionable alerts define `team`, `service`, `severity`, and `environment`.
3. `severity` belongs to the approved enum.
4. `team` and `service` exist in the valid catalog list.
5. Regional labels are present on regionally scoped rules.
6. No forbidden labels exist, such as tokens, personal emails, request IDs, or high-cardinality values.
7. Labels use scalar/string types per schema with non-empty values.
8. Annotations provide `summary`, `description`, and `runbook_url` per policy.
9. `runbook_url` is a valid URL containing no credentials.
10. Team/service mappings align with the routing contract.

Not every alert requires paging or a service team owner. Internal telemetry alerts may route to the platform observability team. Classify alert categories and define required fields per class instead of forcing one rigid schema onto everything.

### YAML contract example

~~~yaml
version: 1
alert_contract:
  required_labels:
    - alertname
    - service
    - team
    - severity
    - environment
  allowed_values:
    severity:
      - page
      - ticket
      - warning
    environment:
      - production
      - staging
      - development
  naming:
    service: "^[a-z][a-z0-9-]{1,62}$"
    team: "^[a-z][a-z0-9-]{1,62}$"
  required_annotations:
    - summary
    - description
    - runbook_url
  forbidden_label_patterns:
    - ".*token.*"
    - ".*password.*"
    - ".*request_id.*"
    - ".*user_id.*"
~~~

This contract is illustrative. Regexes, enums, and required fields must align with your service catalog and route tree. Avoid patterns so broad they ban useful labels; review patterns alongside policy owners.

## 10. Policy-as-code in CI

Contracts can be implemented via Conftest/OPA, JSON Schema after converting YAML to JSON, or a custom internal linter. Choose based on complexity:

| Approach | Best suited for | Considerations |
|---|---|---|
| JSON Schema | Relatively static structure and data types | Harder to validate cross-rule and routing-tree relationships |
| Conftest/OPA | Enums, required labels, conditional rules by alert class | Requires policy versioning and policy unit tests |
| `yq`/`jq` scripts | Lightweight pipeline checks | Needs pinned versions and clear parse error handling |
| Custom linter | Complex internal rules, catalog integration | Must maintain tests and compatibility |

Illustrative OPA policy example:

~~~rego
package alert.contract

deny contains msg if {
  some group in input.groups
  some rule in group.rules
  rule.alert
  not rule.labels.team
  msg := sprintf("%s is missing team label", [rule.alert])
}

deny contains msg if {
  some group in input.groups
  some rule in group.rules
  rule.alert
  rule.labels.severity
  not rule.labels.severity in {"page", "ticket", "warning"}
  msg := sprintf("%s has invalid severity", [rule.alert])
}
~~~

Adapt this snippet to your Rego/OPA version and how Conftest loads YAML. Production policies must handle absent `labels` maps, alert classes exempt from certain fields, and rules lacking `alert` (recording rules). Write unit tests for policies covering valid and invalid inputs; never treat illustrative snippets as complete production policies.

## 11. Validating label contracts against a routing matrix

A contract that checks enums alone is still incomplete. Verify that label pairs or combinations route to the expected receiver.

Matrix example:

| Alert class | Input labels | Expected receiver |
|---|---|---|
| Production page | `environment=production`, `severity=page`, `team=commerce-platform` | `oncall-pager` |
| Production ticket | `environment=production`, `severity=ticket`, `team=commerce-platform` | `service-ticket-queue` |
| Staging warning | `environment=staging`, `severity=warning`, `team=commerce-platform` | `staging-chat` |
| Platform telemetry page | `environment=production`, `severity=page`, `team=platform-observability` | `platform-oncall` |
| Unknown team | `team` absent from catalog | CI fail |
| Unknown severity | `severity=critical` | CI fail |
| Missing service | Missing `service` | CI fail for service-level alerts |

You can write an integration test that launches a test Alertmanager instance with candidate config, submits alert fixtures via API, and confirms notifications arrive at the expected mock receiver. This verifies real routing semantics, including route ordering and `continue`.

Never hit production Slack or PagerDuty endpoints from CI. Use mock webhooks or sandbox receivers with short-lived, least-privilege credentials.

## 12. Testing rule behavior with promtool test rules

A rule can parse cleanly yet fail to fire at the right time. Rule unit tests verify input series alongside output labels and annotations.

Rule file example:

~~~yaml
groups:
  - name: api-slo
    rules:
      - alert: ApiHighErrorRatio
        expr: service:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          service: checkout
          team: commerce-platform
          severity: page
          environment: production
        annotations:
          summary: "Checkout API error rate is elevated"
          description: "Error ratio exceeded threshold."
~~~

Condensed test fixture example:

~~~yaml
rule_files:
  - api-slo.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'service:error_ratio:rate5m'
        values: '0 0.01 0.03 0.03 0.03 0.03 0.03'
    alert_rule_test:
      - eval_time: 6m
        alertname: ApiHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              team: commerce-platform
              severity: page
              environment: production
            exp_annotations:
              summary: "Checkout API error rate is elevated"
              description: "Error ratio exceeded threshold."
~~~

Run:

~~~bash
promtool test rules tests/api-slo.test.yml
~~~

This fixture illustrates structure only; sample counts and evaluation timestamps must be tuned to `for` semantics, evaluation intervals, and `promtool` version. Real tests must cover non-firing states, pending transitions, firing after `for`, resolution upon recovery, and exact labels/annotations.

Rule tests do not verify Alertmanager delivery to providers. They verify rule evaluation outputs; routing and delivery must be tested in their own layer.

## 13. Validating label stability and cardinality

The label contract must block labels whose values vary per event or short-lived instance.

Useful checks:

- Allow only registered label keys or per-class allowlists.
- Block keys containing `token`, `password`, `email`, `request_id`, `trace_id`, or `user_id`.
- Block URLs containing query credentials.
- Block timestamps, UUIDs, or random strings in label values unless explicitly exempted.
- Verify `group_by` labels have appropriate cardinality and semantics.
- Enforce canonical values for `team`, `service`, and `environment`.
- Prevent writing metric values into labels; measured values belong in annotations.

Not every UUID is wrong: some systems use stable cluster IDs or resource IDs needed for isolation. What matters is distinguishing stable identifiers from per-request or per-run unique IDs.

You can test label combination counts in staging using sample data, though you should not hardcode one arbitrary cardinality cap across all alerts. Choose limits based on service scale, expected instances, and Alertmanager grouping strategy.

## 14. Validating template and annotation contracts

Annotations are rendered when notifications are generated. Faulty templates can drop summaries or error out when referencing absent labels.

Check that:

- `summary` is concise and describes symptom and service.
- `description` states condition, value, window, and impact.
- `runbook_url` exists and points to the right document.
- Templates never assume optional labels are always present.
- No secrets or personal data are rendered.
- URLs never embed tokens.
- Missing `environment`/`region` never produces broken links.
- Annotations give responders enough context without dumping entire logs.

Example:

~~~yaml
annotations:
  summary: "High API error rate: {{ $labels.service }}"
  description: >-
    Error ratio exceeded threshold. Environment={{ $labels.environment }}.
    Check dashboard and runbook before mitigation.
~~~

If a label is mandatory by contract, CI should fail when it is missing rather than relying on template fallbacks. Template fallbacks help for genuinely optional fields; they do not replace validation of required metadata.

## 15. Checking rule labels vs. external labels

Prometheus can configure `external_labels` to attach metadata to alerts when communicating with external systems, such as `cluster` or `replica`. They should not be used to paper over missing contract metadata in rules.

Distinguish:

- **Rule labels:** metadata for a specific alert, such as `service`, `team`, `severity`, `environment`.
- **External labels:** metadata for a Prometheus instance or monitoring domain, such as `cluster`, `region`, `replica`.
- **Alertmanager routing labels:** actual labels Alertmanager receives after dispatch and relabeling.

CI must verify required labels are produced at the right layer. If routing depends on `team`, never assume a global external label supplies `team` for all services. If `cluster` is added via external labels, inspect deployment config and run end-to-end tests confirming Alertmanager receives it.

In particular, HA Prometheus pairs may use a `replica` label to distinguish senders. Deduplication must handle `replica` cleanly; accidentally stripping `cluster` or `region` can merge unrelated alerts and destroy context.

## 16. Designing a fail-fast CI pipeline

A pipeline can split into sequential jobs:

~~~mermaid
flowchart TD
    A[Pull request] --> B[YAML parse and lint]
    B --> C[promtool check rules]
    C --> D[amtool check config]
    D --> E[Label contract policy]
    E --> F[promtool test rules]
    F --> G[Template and route integration tests]
    G --> H[Diff review and approval]
    H --> I[Build artifact and deploy]
~~~

Job order may vary by repository, but run fast syntax checks first before slower policy and behavioral tests. Any failure in a mandatory step must fail the job.

Generic workflow example:

~~~yaml
name: Validate alerts
on:
  pull_request:
    paths:
      - "alerts/**"
      - "alertmanager/**"
      - "contracts/**"

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Check Prometheus rules
        run: promtool check rules alerts/*.yml

      - name: Check Alertmanager config
        run: amtool check-config alertmanager/alertmanager.yml

      - name: Check label contract
        run: conftest test --policy policy/ alerts/

      - name: Test Prometheus rules
        run: promtool test rules tests/*.yml
~~~

This is an illustrative workflow. In production, pin actions by commit SHA or internal policy; pin `promtool`/`amtool`/Conftest versions; specify exact paths; avoid globs matching non-rule files; and never expose production secrets to pull requests. When multiple Alertmanager or template files exist, validate the entire rendered artifact.

## 17. Example of helpful CI feedback for rule authors

Error messages should tell authors how to fix issues:

~~~text
FAILED: alerts/checkout.yml
Rule: CheckoutErrorRatioHigh

- Missing required label: team
  Required by: production page routing contract

- Invalid severity: critical
  Allowed values: page, ticket, warning

- Unknown service slug: checkout-api
  Known service: checkout

- Forbidden dynamic label: request_id
  Move request_id to an annotation only if operationally necessary.

- Missing required annotation: runbook_url
  Add a link to the approved service runbook.
~~~

A clear error reports:

- File path and rule name.
- Failing field/label.
- Received value (when non-sensitive).
- Violated contract or policy.
- Remediation instructions.
- Link to contract documentation.

Never print full rendered configs if sensitive secret references or injected CI credentials are present. Print only the necessary redacted configuration excerpt.

## 18. Negative tests for contracts and policies

Policies can also have bugs. Test both valid and invalid inputs:

| Fixture | Injected error | Expected result |
|---|---|---|
| Valid service page | Valid `service`/`team`/`severity`/`environment` | Pass |
| Missing `team` | Omit `team` label | Fail |
| Unknown severity | `severity=critical` | Fail |
| Unknown service | `service` absent from catalog | Fail |
| Dynamic label | Add `request_id` | Fail |
| Empty value | Empty `team` | Fail |
| Wrong environment | `environment=prod` | Fail |
| Regional alert without region | Omit `region` for regional class | Fail |
| Optional region alert | Global alert without `region` | Pass |
| Recording rule | No `alert` field | Skip alert contract |
| Optional runbook class | Policy-exempt alert class without runbook | Conditional pass |
| Wrong team-service mapping | `checkout` service assigned `identity` team | Fail |

Test exemptions need an owner and rationale. Avoid permanent allowlists created just to bypass CI without review dates.

## 19. Managing contract changes without breaking routing

The label contract is a shared interface. Changing label keys or values impacts rules, Alertmanager routes, inhibitions, dashboards, notification templates, and automation.

When modifying the contract:

1. Identify every consumer of the label.
2. Add new values to the contract and routing first if backward compatibility is needed.
3. Update rules or producers.
4. Run CI and integration tests with both old and new data during transition.
5. Monitor live routing and receivers.
6. Remove legacy values once no producer or consumer uses them.
7. Record a contract version or changelog entry.

Never rename `team` or `severity` solely for stylistic consistency without checking routes. During transitions, time-bounded aliases may help, paired with metrics confirming whether aliases remain active.

## 20. Protecting CI and configuration from secret leakage

CI needs to validate configuration content without exposing secret values. Key principles:

- Store only secret references in YAML.
- Never inject production credentials into pull-request validation jobs.
- Use mock receivers for integration tests.
- Never enable shell tracing or dump full environment variables.
- Redact webhook URLs, authorization headers, and tokens in logs.
- Run secret scanning prior to merge.
- Enforce policies blocking labels/annotations containing secret names or formats.
- Never store secrets in test fixtures, snapshots, or artifacts.

If CI must verify a secret reference exists, use a scoped identity returning only existence/access status—never read or print the secret value. Provider acceptance testing should use sandbox credentials.

## 21. Measuring CI validation quality

Track validation pipeline effectiveness:

| Metric | Meaning |
|---|---|
| Validation failure rate | Percentage of PRs blocked by configuration errors |
| Escaped defect rate | Number of syntax/contract bugs reaching staging or production |
| Mean validation time | Lead time from commit to CI result |
| False rejection rate | Percentage of failures due to buggy policies or tool/runtime version mismatch |
| Rule test coverage | Percentage of alert rules with firing/resolved tests |
| Contract coverage | Percentage of alert classes checked for complete metadata |
| Routing test coverage | Percentage of routes/receivers verified by fixtures |
| Post-deploy routing defects | Count of alerts misrouted or lacking owners |

Do not optimize CI runtime by stripping critical checks. If false rejections are high, fix the policy or align tool versions rather than disabling gates broadly.

## 22. Pre-merge checklist for alert changes

- [ ] YAML parser/linter passes with no duplicate keys.
- [ ] `promtool` version matches runtime compatibility; all rule files checked.
- [ ] `amtool check-config` passes against the target Alertmanager version.
- [ ] Contract defines required labels by alert class.
- [ ] `severity`, `team`, `service`, and `environment` match valid enums/catalog entries.
- [ ] No dynamic, high-cardinality, or secret labels exist.
- [ ] Rule labels and external labels are cleanly separated.
- [ ] Grouping, inhibition, and route matchers use canonical labels.
- [ ] Annotations include `summary`, `description`, and `runbook` per policy.
- [ ] Templates are tested with both optional and mandatory labels.
- [ ] `promtool test rules` verifies firing, pending, resolved, and output labels.
- [ ] Routing matrix tests confirm expected receivers.
- [ ] Negative tests prove the contract catches invalid configs.
- [ ] CI receives no production secrets and logs never print credentials.
- [ ] Owners/reviewers approve contract or route changes.

## Conclusion

Validating alerts-as-code in CI must go beyond YAML parsing. Validate rules and Alertmanager config with version-matched tools, enforce label contracts per alert class, test routing semantics, and unit test firing/resolved transitions. Labels are your identity and routing interface; missing, off-enum, or dynamic values strip alerts of owners, misroute notifications, or spark storms. A fail-fast pipeline pairing policy-as-code, positive/negative fixtures, and contextual CI errors keeps broken configurations out of production while keeping alert changes reviewable and repeatable.
