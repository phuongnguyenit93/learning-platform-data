# Assessing Impact When Requirements, Architecture, or Dependencies Change

In the **VALIDATION_TESTING_STRATEGY** module, change is normal throughout the product lifecycle. Business requirements are clarified, architecture is adjusted, libraries are upgraded, partner APIs change, configurations are updated, or a component is replaced. Each change can affect already tested behavior, test case assumptions, data, environments, and operational risks. If a team only checks the modified code without assessing propagating impact, bugs can appear in seemingly unrelated features.

**Change impact analysis** is the activity of identifying which requirements, components, interfaces, data, tests, and operational activities may be affected by a change, and then deciding the appropriate verification scope. The purpose is not to predict every possible failure with certainty, but to build a systematic basis for knowing what needs to be reviewed, retested, updated, or monitored.

This lesson explains how to classify changes, identify direct and indirect scope, analyze dependencies, evaluate risk, select regression tests, update traceability, and manage changes within the development process. The goal is to help teams make testing decisions based on actual impact, reduce missed risks, and avoid mechanically re-running the entire test suite.

## 1. Understanding the goal of change impact analysis

### 1.1. Why can one change have wide impact?

A change often starts at one point but travels through multiple layers:

- Requirement changes can alter business rules, UI, APIs, data, and reports.
- Architectural changes can affect communication flows, consistency, security, resilience, and performance.
- Library upgrades can alter default behaviors, APIs, serialization, or error handling.
- Schema changes can affect applications, migrations, consumers, reports, and historical data.
- Configuration changes can alter timeouts, retries, permissions, caching, or feature flags.
- External service changes can affect contracts, rate limits, authentication, and error handling.

A small change in an API field name can impact many consumers. A large change in internal structure may not alter external behavior if contract boundaries are preserved. Therefore, diff size or the number of modified files is not enough to determine testing scope.

### 1.2. Questions that must be answered

For each change request, the team needs to determine:

1. What is changing and what is the reason for the change?
2. Which behaviors or assumptions will differ from before?
3. Which components, interfaces, and data depend on the changed part?
4. Which requirements and risks are affected?
5. Which existing tests are no longer valid or need to be re-run?
6. Do new test cases need to be created, or do data, environments, and oracles need updating?
7. Is there an impact on compatibility, security, performance, or operations?
8. What evidence is required before accepting the change or releasing?

### 1.3. Outputs of an impact assessment

An assessment can produce the following outputs:

- A list of affected requirements, rules, and quality criteria.
- A list of related components, services, APIs, schemas, and dependencies.
- A list of test cases to update, add, or re-run.
- New risks and verification priorities.
- Assumptions, limitations, and unclear areas.
- Testing, data, and environment plan.
- Owners and completion criteria.
- A decision to accept, defer, or reject the change.

An impact assessment does not have to be a lengthy document. For small changes, a short record with traceability links may be sufficient. For architectural, data, or security changes, deeper analysis and reviews by relevant roles are needed.

## 2. Classifying changes to assess

### 2.1. Requirement change

May include:

- Adding, modifying, or removing functionality.
- Changing business rules or acceptance criteria.
- Changing roles, permissions, or user groups.
- Changing limits, thresholds, or calculation logic.
- Changing user journeys, notifications, or UI.
- Changing non-functional requirements such as latency, availability, or retention.

Determine which old requirements are replaced, which remain in effect, and which journeys are related. A change to a refund rule can affect orders, payments, ledgers, reports, APIs, and customer support.

### 2.2. Architecture change

Examples:

- Splitting one service into multiple services.
- Switching from synchronous to asynchronous processing.
- Changing a database or message broker.
- Adding a cache, gateway, or orchestration layer.
- Changing storage models or data partitioning.
- Moving from single-region to multi-region deployment.
- Changing authentication or authorization mechanisms.

The assessment must examine new boundaries, inter-component communication, transactions, consistency, failure modes, observability, and deployment mechanisms. Testing each component in isolation may miss errors caused by communication or distributed state.

### 2.3. Dependency change

Dependencies can be:

- Direct or transitive libraries.
- Runtime, framework, or underlying operating system.
- Vendor APIs or SDKs.
- SaaS services or partner systems.
- Container base images.
- Build tools, test runners, or plugins.
- Database driver, broker client, or serializer versions.

Do not look only at version numbers. Read compatibility changes, default behavior changes, security advisories, runtime requirements, and deprecated APIs. A patch upgrade can fix a security bug while also altering edge-case behavior.

### 2.4. Data and contract change

Examples:

- Adding, removing, or changing a field type.
- Changing enums or default values.
- Changing timestamp or currency formats.
- Changing event schemas.
- Changing API requests/responses.
- Changing validation rules.
- Migrating or transforming historical data.

These changes require testing compatibility between old and new versions, old and new data, producers and consumers, as well as rollback or forward recovery capabilities.

### 2.5. Configuration and environment change

Changes can occur outside source code:

- Timeouts, retries, and circuit breakers.
- Feature flags and rollout percentages.
- Resource limits and autoscaling.
- Cache TTLs and connection pools.
- Secrets, certificates, and trust stores.
- Network policies, DNS, and endpoints.
- Locales, timezones, and schedules.
- Service account permissions and access policies.

A misconfiguration can produce different behavior that unit tests do not catch. Verify the effective configuration in the target deployment environment, not just the configuration file in the repository.

### 2.6. Test and tooling change

Impact also needs to be assessed when:

- Changing test frameworks or browser driver versions.
- Changing test data factories or seeds.
- Changing test environments or provisioning methods.
- Changing assertions, oracles, or pass criteria.
- Changing mocking/service virtualization strategies.
- Changing metrics collection or reporting tools.

A change in test infrastructure can produce different results even when the product has not changed. Distinguish product defects from changes in measurement methods.

## 3. Identifying direct and indirect impact scope

### 3.1. Direct impact

Direct impact covers the modified parts or components whose interfaces clearly change. For example, renaming the `customerId` field to `accountId` in an API directly affects:

- The controller or endpoint introducing the change.
- DTOs or schemas.
- Validation and serialization.
- API documentation.
- Test cases calling the endpoint.
- Consumers using that field.

Direct components are usually easy to identify from the change request, diff, schema, or architecture diagram.

### 3.2. Indirect impact

Indirect impact happens through dependency relationships or data flows. The same API change can affect:

- Unupdated mobile apps or frontends.
- Integration partners.
- Event consumers.
- Reports reading transformed data.
- Background jobs using the old field.
- Logs, alerts, or dashboards relying on the attribute name.
- Operational scripts or data exports.

Indirect impact is usually the easiest area to miss. Trace dependencies and business flows rather than stopping at the modified files.

### 3.3. Tracing flows end-to-end

For a given change, identify:

- Data sources or initiating actions.
- Intermediate processing components.
- Interfaces or events crossing each boundary.
- Where state is stored.
- Consumers or background tasks.
- Displayed results or final side effects.

For instance, changing a product pricing rule can flow through catalog, cart, pricing service, order, payment, invoice, refund, and revenue reports. Testing only the product screen is insufficient to confirm the full impact.

### 3.4. Distinguishing change scope from test scope

The code diff scope shows what was modified. The test scope must cover behaviors at risk of being affected, including components whose code did not change.

For example, changing how an event is produced might not modify the consumer code, yet the consumer still needs testing because event schema or ordering may have changed. Conversely, editing an internal documentation file does not necessarily require running the full E2E suite.

## 4. Analyzing dependencies and relationships between components

### 4.1. Types of dependencies

Dependencies can be classified into:

- **Compile-time dependency:** libraries or modules required to build.
- **Runtime dependency:** services, databases, brokers, or runtimes needed at execution time.
- **Data dependency:** components reading/writing the same data or schema.
- **Contract dependency:** APIs, events, or protocols between producers and consumers.
- **Configuration dependency:** environment variables, secrets, feature flags, and policies.
- **Operational dependency:** schedulers, backups, monitoring, deployments, and runbooks.
- **Human/process dependency:** approvals, owners, and support processes.

Classification helps the team find the right people and the right test types when a component changes.

### 4.2. Using a dependency graph

A dependency graph makes propagation paths visible:

~~~mermaid
flowchart TD
    A[Pricing Rule] --> B[Pricing Service]
    B --> C[Cart API]
    B --> D[Order API]
    D --> E[Payment Service]
    D --> F[Order Event]
    F --> G[Notification Consumer]
    F --> H[Analytics Consumer]
    E --> I[Payment Provider]
    D --> J[Invoice / Reporting]
~~~

If Pricing Rule changes, inspect whether downstream consumers and final outputs use the price. This diagram is illustrative; a real system needs to be mapped according to actual dependencies and data flows.

### 4.3. Evaluating dependency strength

For each relationship, determine:

- Which component calls or reads which?
- Is the interface versioned or governed by a contract?
- Is the relationship synchronous or asynchronous?
- Are there retries, caches, or queues?
- Can consumers run an older version?
- Can they be deployed independently?
- When the provider fails, how does the consumer react?
- Is any data stored in the old format?

Pay special attention to dependencies invisible from source code, such as runtime configurations, scheduled jobs, partners, or operational dashboards.

### 4.4. Identifying dependency owners

A dependency inventory needs an owner or responsible team. If a change affects an external team's service, identify a point of contact to confirm contracts, environments, testing windows, and how to handle cases that cannot be tested directly.

Do not assume a rarely mentioned component is no longer in use. Verify through configuration, traffic, consumer registries, or owners.

## 5. Assessing impact on requirements, tests, and data

### 5.1. Tracing from requirements to test cases

Link the change to:

- Requirement ID.
- Acceptance criteria.
- Business rules.
- Risk records.
- Test conditions.
- Test cases and test suites.
- Test data.
- Evidence and defects.

If requirements change without updating test cases, the test suite may continue verifying old rules and produce misleading passes.

### 5.2. Categorizing affected test cases

Affected test cases can be grouped into:

- **Must update:** test cases or expected results that are outdated.
- **Must add:** new tests needed for new behaviors or risks.
- **Must rerun:** existing tests that remain valid but must be re-executed on the change.
- **Review only:** tests to inspect to confirm they are unaffected.
- **No impact with rationale:** no need to re-run, backed by rationale and supporting evidence.

Do not mark a test "no impact" solely because it sits outside the modified directory or module. Examine dependencies and behavior.

### 5.3. Evaluating test oracles

Requirement changes can alter expected results. Verify:

- What is the new expected result?
- Do old rules still apply to historical data?
- Are there exceptions or transition conditions?
- Do messages, error codes, or responses change?
- Who approves the business interpretation?

If the test oracle is not updated, running old tests may yield false failures or false passes.

### 5.4. Evaluating test data

Examine:

- Is old test data still valid?
- Do factories or fixtures generate the new schema accurately?
- Which new boundary values need to be added?
- Are historical or migration datasets needed?
- Have relationships between records changed?
- Are there new sensitive data fields or access permissions?
- Is re-seeding or migration required in test environments?

An enum change may require updating test data, parsers, assertions, reports, and consumers. Modifying only the test case without updating fixtures can cause failures in setup rather than product behavior.

## 6. Assessing risks introduced by change

### 6.1. Risk factors

Each impact should be evaluated by:

- Severity of consequences if behavior is wrong.
- Likelihood of defects occurring.
- Propagation scope across dependencies.
- Complexity and novelty of the change.
- Level of uncertainty or lack of knowledge.
- Detectability of defects before impacting users.
- Rollback or recovery capability.
- Criticality of the data and processes.

Changes in shared components, public APIs, authentication, financial data, or migrations typically warrant higher scrutiny than an isolated content change.

### 6.2. Impact matrix

A simple table:

| Component / Area | Impact Level | Rationale | Recommended Checks |
|---|---|---|---|
| Pricing service | High | Pricing calculation rule changes directly | Unit, boundary, integration |
| Cart API | High | Returns new prices and totals | Contract, API, E2E |
| Payment | Medium/High | Charged amount sent may change | Integration, reconciliation |
| Invoice | Medium | May use locked-in price | Regression and data check |
| Analytics | Medium | Event or fields change | Contract and consumer test |
| Notification | Low/Medium | Message content may display price | Review and targeted test |

Impact level is not a final conclusion on severity. It helps pinpoint areas requiring assessment and testing.

### 6.3. Controlled risk scoring

Qualitative scales or numerical scores can be used for:

- Impact (I).
- Likelihood (L).
- Propagation (P).
- Uncertainty (U).

Illustrative formula:

```
Change risk score = I × L × P × U
```

Using a 1–5 scale for each dimension helps rank changes needing deep review. However, scores are not exact probabilities and do not replace expert judgment. Document scale definitions, evaluators, and rationale; a critical security risk may require immediate action even if the composite score is not high.

### 6.4. Uncertainty is a signal to investigate

When it is unknown which dependencies use an interface or whether historical data is still read, do not default to low impact. Record assumptions and create verification actions:

- Find consumers or owners.
- Check traffic and logs.
- Inspect contracts or schema registries.
- Run trials in an isolated environment.
- Conduct an architecture review.
- Add targeted exploratory testing.

High uncertainty can expand the review scope even when the diff is small.

## 7. Selecting regression test scope based on impact

### 7.1. Do not re-run everything mechanically

Regression testing confirms that a change does not break existing behavior. Scope should be based on:

- Directly changed components.
- Related dependencies and consumers.
- Affected business journeys.
- Risks and consequences.
- Defect history in similar areas.
- Existing test coverage.
- Cost and execution time.
- Environment representativeness.

A small change in a shared authentication library may require broad regression. An isolated static text change may only require a narrow check.

### 7.2. Test layers to consider

| Test Layer | When to Consider |
|---|---|
| Unit/component | Logic, algorithms, validation, or component changes |
| API/contract | Schema, endpoint, event, or dependency interface changes |
| Integration | Communication, transactions, persistence, or retries affected |
| System/E2E | Cross-system journeys or end-to-end rules change |
| Data migration | Schema, historical data, or format changes |
| Performance | Hot paths, queries, serialization, caching, or load changes |
| Security | Auth, authorization, crypto, dependencies, or trust boundaries change |
| Resilience | Retries, timeouts, queues, failover, or dependency behavior change |
| Accessibility/UI | UI, components, or user journeys change |

Not every change needs every layer. Document the rationale for selection and any remaining gaps.

### 7.3. Dependency-based regression selection

Start from the changed component, follow the graph to consumers, and select tests covering critical paths. Supplement with:

- Direct tests for the component.
- Contract tests at boundaries.
- Integration tests for affected connections.
- E2E tests for high-consequence journeys.
- Data and migration tests.
- Non-functional tests when relevant attributes are impacted.

If the dependency graph is incomplete, widen the review or use broader smoke/regression tests until scope is well understood.

### 7.4. Risk-based test prioritization

Prioritize running first:

1. Core behaviors and severe risks.
2. Public contracts and compatibility.
3. Data, authorization, and transactions.
4. Directly modified paths.
5. Indirect consumers and integrations.
6. Edge cases and historically recurring bugs.
7. Lower-risk checks as remaining resources allow.

Execution order does not mean skipping mandatory checks. If a critical test is blocked, document it explicitly and assess its impact on the release decision.

## 8. Impact assessment by change type

### 8.1. When business requirements change

For example, the order cancellation policy changes from "cancellable before shipping" to "cancellable only before confirmation."

Assess:

- Order statuses and state transitions.
- User permissions and support roles.
- UI, APIs, and error messages.
- Inventory, payments, and refunds.
- Background jobs or events handling cancellation.
- Reports and historical data.
- Test cases for valid states, invalid states, and timing boundaries.

New tests need to cover CONFIRMED, SHIPPED states, and retry or concurrent action cases if applicable.

### 8.2. When architecture changes

For example, switching notification processing from synchronous to event-driven.

Assess:

- When the response is returned.
- Event schema and versioning.
- Broker, queues, and consumers.
- Retries, duplicates, ordering, and dead-letter queues.
- Accepted vs. delivered state.
- Observability and correlation IDs.
- Behavior when a consumer stops or backlog grows.
- Ability to deploy old and new versions simultaneously.

The test suite must add contract, integration, asynchronous behavior, idempotency, and resilience tests. Checking only that the API returns 202 does not prove notifications were processed correctly.

### 8.3. When a dependency is upgraded

For example, upgrading a database driver or JSON library.

Assess:

- Changed or removed APIs.
- Serialization/deserialization behavior.
- Default timeouts, pooling, or retries.
- Performance and memory usage.
- Exception and transaction handling.
- Runtime and OS compatibility.
- CVEs and licenses.
- Components sharing the dependency.

Use unit/contract tests, integration tests against real databases or services in test environments, and performance tests if the dependency sits on a critical path.

### 8.4. When a schema or API changes

For example, changing a response field from an integer to a string or modifying an enum.

Assess:

- Current consumers and older versions.
- Mobile apps that may update slowly.
- Stored events or messages currently in queues.
- Historical data.
- SDKs and API documentation.
- Validation, parsing, and reporting.
- Versioning and deprecation plans.

Test backward and forward compatibility. If compatibility cannot be maintained, plan for a new version, transition window, and handling of un-upgraded consumers.

### 8.5. When configuration or infrastructure changes

For example, lowering timeouts or changing autoscaling.

Assess:

- Timeout and retry rates.
- Load shedding and backpressure.
- Connection pools.
- Queue backlog.
- Resource limits and startup behavior.
- Behavior under sudden load spikes.
- Alerts and autoscaling policies.
- Cost and recovery capability.

Testing should use target-like configurations and appropriate load/failure scenarios. Unit tests are insufficient to validate autoscaling or network policies.

## 9. Managing change in the development lifecycle

### 9.1. Change impact analysis process

A suggested workflow:

1. **Intake the change:** record rationale, objective, scope, and requester.
2. **Identify baseline:** current version of requirements, architecture, APIs, schemas, and tests.
3. **Classify the change:** requirement, architecture, dependency, data, configuration, or test infrastructure.
4. **Trace impact:** identify direct components, indirect components, and owners.
5. **Assess risk:** consequence, likelihood, propagation, and uncertainty.
6. **Plan verification:** new tests, updated tests, regression, environments, and data.
7. **Review and approve:** relevant owners confirm scope and criteria.
8. **Execute and collect evidence:** run tests according to plan.
9. **Evaluate results:** update defects, risks, and decisions.
10. **Close the change:** update documentation, traceability, and lessons learned.

~~~mermaid
flowchart TD
    A[Change request] --> B[Classify and establish baseline]
    B --> C[Trace dependencies and data flows]
    C --> D[Assess impact and risk]
    D --> E[Select test scope and evidence]
    E --> F[Review / Approval]
    F --> G[Implement and test]
    G --> H{Criteria met?}
    H -- No --> I[Defect / Mitigation / Rework]
    I --> G
    H -- Yes --> J[Update traceability and release record]
~~~

### 9.2. Review gates for high-risk changes

For changes affecting public APIs, data, security, or architecture, reviews should include:

- Owner of the modified component.
- Owners of consumers or dependencies.
- QA/test lead.
- Architect or platform owner when needed.
- Security/data owner when relevant.
- Product or business owner if rules change.

The review must confirm that impacts are identified, testing is sufficient, and deployment and recovery plans are appropriate.

### 9.3. Managing emergency changes

Emergency changes may require a shortened process, but should not skip core risk evaluation. At minimum, capture:

- Reason for urgency and scope.
- Affected components, data, and users.
- Minimum required testing.
- Rollback or recovery plan.
- Authorized approver.
- Post-deployment monitoring.
- Post-change review to backfill evidence and update documentation.

Once stabilized, complete missing traceability and regression testing.

## 10. Documenting and tracing decisions

### 10.1. Change Impact Record template

| Field | Content |
|---|---|
| Change ID | Change identifier |
| Summary | Short description of the change |
| Reason | Rationale and goal |
| Baseline | Version of requirements, code, schema, or architecture |
| Change type | Requirement, architecture, dependency, data, config... |
| Direct impact | Directly changed components and interfaces |
| Indirect impact | Related consumers, data flows, and processes |
| Requirements / Risks | Affected requirements and risks |
| Dependencies / Owners | Dependent components and owners |
| Test impact | Tests to add, modify, re-run, or review |
| Data / Environment | Required data and environment preparation |
| Compatibility | Old/new compatibility and transition plan |
| Deployment / Recovery | Deployment, rollback, or recovery approach |
| Evidence | Results to collect |
| Assumptions / Gaps | Assumptions and unverified areas |
| Decision | Accept, defer, or reject |
| Approvers | Reviewers and approvers |

### 10.2. Maintaining traceability

A traceability chain can look like:

```text
Change ID
  -> Requirement / Architecture / Dependency
    -> Impacted component and interface
      -> Risk
        -> Test case / Test suite
          -> Test run and evidence
            -> Defect / Decision
              -> Release record
```

Traceability helps answer why a test was selected, which tests need updating on the next change, and what evidence supports a decision.

### 10.3. Recording reasons for not testing an area

If the assessment concludes an area is unaffected, record:

- Area examined.
- Dependency relationships checked.
- Reason for no impact.
- Supporting evidence or assumptions.
- Reviewer if risk is significant.

This prevents "not running tests" from being mistaken for oversight or omission.

## 11. Measuring the effectiveness of impact analysis

Metrics to track:

- Percentage of changes with impact analysis prior to deployment.
- Number of bugs caused by missed indirect impacts.
- Percentage of test cases requiring updates after changes.
- Number of regression tests catching related bugs.
- Number of changes requiring rollback or hotfix.
- Time from change request to test scope decision.
- Number of dependencies without clear owners or contracts.
- Percentage of change records with complete traceability.
- Percentage of emergency changes with a post-review.

Do not use these metrics to encourage bureaucratic paperwork. The goal is to uncover blind spots, improve dependency mapping, and reduce change-related defect costs.

### 11.1. Evaluating impact analysis quality

A good impact analysis:

- Correctly identifies baseline and scope.
- Includes both direct and indirect impacts.
- Traces critical dependencies.
- Evaluates risk and uncertainty.
- Selects test scope with clear rationale.
- Documents assumptions and gaps.
- Has assigned owners and reviewers.
- Links cleanly to post-test evidence.

### 11.2. Learning from escaped bugs

When a bug appears after a change, review:

- Which dependency was not identified?
- Which test cases were outdated?
- Were any consumers or historical data overlooked?
- Was risk underestimated due to lack of information?
- Was the test environment representative?
- Was evidence available but unexamined?
- Were there out-of-process configuration changes?

Update graphs, checklists, test suites, or review processes to reduce recurrence.

## 12. Comprehensive example: API contract change

Suppose an order API changes the `totalAmount` field from a decimal number to an object containing `value` and `currency`.

### 12.1. Identifying impact

**Direct:**

- Order API schema and serializer.
- Validation and response mapping.
- Unit and API tests.
- Contract documentation.

**Indirect:**

- Web and mobile clients.
- Payment service.
- Invoice/reporting.
- Event consumers.
- Data export and analytics.
- Test fixtures and mock servers.

### 12.2. Risks

- Old consumers cannot parse the new response.
- Currency is dropped or the wrong currency is used.
- Rounding behavior changes.
- Events already in queues still use the old schema.
- Historical reports misinterpret data.
- Mocks do not reflect the new contract.

### 12.3. Test plan

- Unit tests for mapping, validation, and rounding.
- Contract tests with supported consumers.
- Integration tests between Order and Payment.
- E2E order creation and payment with multiple currencies if in scope.
- Tests for historical data and old events.
- Compatibility tests with old and new versions running side-by-side.
- Regression on reports and exports.
- Checking logs, metrics, and alerts for parse errors.

### 12.4. Acceptance criteria for the change

- Contract versioning and deprecation are defined.
- Critical consumers are tested.
- Interpretation of historical data and events is clear.
- Mandatory tests pass on target artifacts.
- Rollout and rollback/recovery plans are reviewed.
- Limitations or unverified consumers are explicitly documented.

## 13. Common mistakes

1. **Looking only at the code diff:** missing consumers, data, and indirect dependencies.
2. **Judging impact by file count:** changing a few lines can still affect many systems.
3. **Not updating test oracles:** tests continue asserting old rules.
4. **Running tests only for the modified component:** missing contracts and cross-system journeys.
5. **Ignoring historical data:** the new version works with new data but fails on old data.
6. **Not identifying dependency owners:** not knowing who confirms compatibility.
7. **Assuming patch upgrades are always safe:** overlooking default or library behavior changes.
8. **Not checking effective configuration:** reviewing only files in the repository.
9. **Using risk scores mechanically:** scores masking critical risks or lacking justification.
10. **Ignoring uncertainty:** assuming poorly understood areas are unaffected.
11. **Running the entire suite without targeting:** wasting time without prioritizing risky paths.
12. **Not documenting why regression was skipped:** unable to explain what was verified.
13. **Emergency changes without post-review:** missing traceability and tests after deployment.
14. **Not updating the dependency graph:** subsequent impact analyses continue missing the same areas.

## 14. Checklist for impact assessment when requirements, architecture, or dependencies change

- [ ] Change request has an ID, objective, rationale, and owner.
- [ ] Baseline of requirements, architecture, APIs, schemas, and dependencies is identified.
- [ ] Change is classified by type and scope.
- [ ] Direct and indirect impacts are traced.
- [ ] Related dependencies, consumers, data flows, and owners are identified.
- [ ] Requirements, acceptance criteria, and test oracles are reviewed.
- [ ] Data, fixtures, migrations, and historical states are evaluated.
- [ ] Old/new compatibility and parallel deployment are examined.
- [ ] Functional, security, data, performance, and operational risks are evaluated.
- [ ] Uncertainty and assumptions are explicitly recorded.
- [ ] Tests are categorized as update, add, rerun, review, or no impact with rationale.
- [ ] Regression scope is selected based on dependencies and risk.
- [ ] Environments and required evidence are defined.
- [ ] Owners and review/approval roles are assigned.
- [ ] Rollout, rollback, or recovery plans are reviewed when needed.
- [ ] Test results and decisions are linked to the Change ID.
- [ ] Untested areas have clear rationale and limitations.
- [ ] Post-change review checks for escaped defects and updates processes.

Impact analysis helps teams look beyond the modified lines to understand which behaviors, components, and risks may be affected. When dependencies are traced, test scope is chosen by risk, assumptions are stated explicitly, and results are traced back to the change request, teams can test with sharper focus while still protecting critical functionality and quality attributes.
