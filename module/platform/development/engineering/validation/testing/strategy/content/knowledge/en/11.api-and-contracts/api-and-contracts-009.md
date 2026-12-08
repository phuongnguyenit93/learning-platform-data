# Sharing Responsibility When Another Service or Team Changes

## 1. Why Share Responsibility for Cross-Service Changes?

In a system composed of multiple services, applications, or independently developing teams, a change in one component can impact another component even when the team making the change never touches the other party's source code. A change to a schema, authentication rule, rate limit, network configuration, event ordering, or error handling can cause consumers to fail, misprocess data, or trigger cascading incidents.

No single team can safeguard the entire system alone when changes cross ownership boundaries. The service-providing team understands the provider's implementation and operational limits; the consuming team understands the integration and the consumer's needs; the platform/operations team understands the environment and release mechanics; the product team understands user and business impact. Quality depends on parties sharing information, validating contracts, and jointly managing risk.

Within **VALIDATION_TESTING_STRATEGY**, shared responsibility does not mean everyone holds a vague, collective accountability. Each side must have clear ownership boundaries, coordination obligations, and decision rights. The provider owns its service's commitments and behavior; the consumer owns using the contract properly and testing its own integration behavior; together, parties coordinate impact analysis, prepare evidence, and handle cross-boundary incidents.

The goal of this lesson is to help teams organize that coordination when another service or team changes: knowing who must be notified, analyzing what could be impacted, where to test, what evidence is required, what order to release in, and how to respond when a change causes an incident.

## 2. Defining Ownership Boundaries and Responsibilities

### 2.1. Providers, Consumers, and Platform Owners

In a service interaction:

- **Provider** owns the exposed service or interface. The provider manages implementation, published contracts, versions, changes, compatibility, monitoring, and service announcements.
- **Consumer** calls the API, receives events, or depends on provider behavior. The consumer manages integration logic, assumptions relied upon, error handling, retries, timeouts, data handling, and compatibility inside its own application.
- **Platform/Operations/SRE** manages or supports infrastructure, networking, gateways, pipelines, observability, deployments, access control, and operational incident response per the organizational model.
- **Product/Business owner** defines user journeys and business impact, prioritizes work, communicates with customers, and accepts business risk within authority.
- **Security/Data/Compliance** advises or decides on requirements within security, privacy, data governance, and compliance scope.

One team can simultaneously be the provider of one service and the consumer of another. Boundaries must be defined per interface, not solely by an org chart.

### 2.2. What Providers Must Own

Providers are typically responsible for:

- Maintaining API contracts, event schemas, semantic documentation, and versioning policies.
- Announcing changes likely to affect consumers according to agreed processes and lead times.
- Assessing change impact on known consumers and supported integrations.
- Providing test environments, test data, sandboxes, or verification mechanisms where feasible.
- Running provider tests, contract verification, regression tests, and relevant non-functional tests.
- Stating compatibility limits, support windows, retirement dates, and migration paths.
- Exposing version info, deployment status, metrics, logs, and troubleshooting guidance within permitted bounds.
- Maintaining rollback capability or remediation measures commensurate with the change type.

A provider cannot guarantee consumers will work in all scenarios based on internal tests alone. Providers must supply evidence of contracts and committed behavior; consumers must still validate the integration in their own usage context.

### 2.3. What Consumers Must Own

Consumers are typically responsible for:

- Tracking announcements and changelogs from providers they depend on.
- Relying strictly on published contracts and avoiding dependence on uncommitted implementation details.
- Maintaining consumer contract tests or equivalent checks for critical interactions.
- Properly handling timeouts, errors, retries, rate limits, duplicate events, and supported versions.
- Evaluating impact on data, business workflows, user experience, and downstream services.
- Testing new versions in appropriate environments and reporting results to the provider prior to cutover if risks exist.
- Rolling out upgrades per plan, monitoring post-release signals, and preparing mitigations for incompatibility.
- Reporting bugs, unmet assumptions, or new contract needs back to the provider.

Consumers should not expect providers to preserve every undocumented behavior forever. If a consumer relies on an uncommitted yet critical behavior, coordinate to turn it into an owned, verified requirement.

### 2.4. Shared Responsibilities at the Boundary

Providers and consumers must jointly agree on:

- Technical and business points of contact on each side.
- Which contract serves as the authoritative source of truth and how versions are managed.
- How changes are announced, reviewed, and approved.
- Contract test suites, test data, and shared environments.
- Compatibility conditions during transitional deployment phases.
- Monitoring signals, stop thresholds, rollback triggers, and incident procedures.
- Support duration and how legacy interfaces are retired.

Shared responsibility centers on the interface and cross-system risk. It does not erase individual team ownership boundaries.

## 3. Impact Analysis Before Making Changes

### 3.1. Mapping Dependencies

Before modifying a service with other consumers, the provider must know who uses that interface. A dependency map may include:

- Direct consuming services or applications.
- Indirect consumers via gateways, adapters, event buses, or intermediary services.
- Batch jobs, reports, data pipelines, webhooks, and internal tools.
- Still-supported client, SDK, schema, or message versions.
- Owning teams for each consumer and their deployment environments.

Do not rely solely on static architecture diagrams. Combine service registries, API catalogs, published contracts, access logs, per-client metrics, gateway configs, and confirmation from owning teams. A low-traffic or scheduled consumer may not show up in a short observation window.

### 3.2. Classifying Impact Severity

For each change, assess impact across multiple dimensions:

| Impact Dimension | Questions to Answer | Example |
|---|---|---|
| Interface structure | Do endpoints, fields, data types, headers, or schemas change? | Changing `customerId` from string to integer |
| Business semantics | Do meanings, units, rules, or statuses change? | `amount` shifts from dong to cents |
| Authentication and permissions | Do credentials, scopes, roles, or access policies change? | Adding a required scope to a profile-read API |
| Errors and resilience | Do error codes, timeouts, retries, rate limits, or fallback behaviors change? | Provider starts returning 429 above a new threshold |
| Data and events | Do schemas, ordering, frequency, uniqueness, or retention change? | New event emitted before old confirmation event |
| Non-functional | Do latency, throughput, payload limits, or availability change? | p95 response time increases due to new query |
| Deployment and operations | Do configs, networking, certificates, maintenance schedules, or rollback capability change? | Gateway switches to requiring a newer TLS version |
| Business journeys | Which user flows break if the consumer fails? | Checkout cannot confirm orders |

A change can be schema-compatible yet semantically breaking. For instance, a provider still returns `status` as a string while redefining `PENDING` to cover both transactions sent to the bank and transactions awaiting confirmation. Consumers may misinterpret the status even though structural contract tests still pass.

### 3.3. Analyzing Change by Scope

For each consumer, determine:

1. Which interface or behavior the consumer uses.
2. Which rules or journeys rely on that data.
3. Whether the change causes direct impact, indirect impact, or no impact.
4. Whether code, config, data, permissions, or schedules need updates.
5. Which tests must run and who supplies environments/evidence.
6. Whether deployments can occur independently or require a coordinated order.
7. What happens if the consumer fails to upgrade on time.

Analysis outputs should classify at minimum: verified no impact, compatible pending verification, consumer action required, or breaking change requiring a migration plan. Never conclude "no impact" solely because no errors occurred in a single test run.

### 3.4. Assessing Risk and Priority

Prioritize based on consequence, likelihood, exposure, and detectability/recoverability. Changes involving money, personal data, authorization, transaction states, safety, or compliance obligations require closer scrutiny.

The following tiers can guide coordination:

| Change Tier | Indicators | Minimum Coordination |
|---|---|---|
| Low | Internal implementation, no change to contract or committed behavior; test evidence present | Provider review and appropriate regression tests |
| Medium | Compatible extension, performance or config shift that might affect some consumers | Notify affected consumers, run contract tests and selective integration tests |
| High | Changes to semantics, auth, schemas, limits, or error behavior affecting multiple consumers | Cross-team impact analysis, migration plan, coordinated tests, and release sign-off |
| Critical | Breaking change or major risk to data, money, security, compliance, or availability | Cross-functional decision, mandatory release gate, rollback/remediation plan, and clear communication |

This scale is a reference. Organizations must define criteria per product. Mandatory security or compliance requirements must never be downgraded simply because the consumer count is small.

## 4. Coordinating Between Consumers and Providers

### 4.1. Establishing Contacts and Working Channels

Every critical service should list its technical owner, operational contact, and support channel. Consumers need to know where to find contracts, changelogs, maintenance schedules, and service status. Providers need to know which teams depend on them and how to reach them when compatibility issues arise.

For high-impact changes, hold a brief cross-team review to align on scope, assumptions, test criteria, data, deployment schedules, and incident response. Decisions must be recorded in work tracking or technical documentation accessible to all parties.

### 4.2. Agreements Before Deploying Changes

Before release, parties must answer:

- Which contract or behavior is changing?
- Which consumers are affected and who has confirmed?
- Will the legacy version remain supported, and for how long?
- What code, config, data, or permission updates must consumers make?
- Which tests are run by the provider, which by the consumer, and which jointly?
- Is an appropriate sandbox or integration environment available?
- What evidence gates progression to deployment?
- What thresholds trigger halting rollout or rolling back?
- Who decides if parties disagree or new risks emerge?

Do not wait until release day to invite consumers to test an already-finished change. Early involvement helps consumers uncover wrong assumptions and lets providers adjust contracts before change costs rise.

### 4.3. Consumer-Driven Contracts and Provider Verification

Consumer-driven contracts record the interactions consumers genuinely need. Consumers define request/response or message expectations, and providers verify their implementations satisfy active contracts.

Providers can also publish canonical contracts such as OpenAPI, AsyncAPI, or event schemas. Consumers use those contracts to validate integrations and catch incompatible changes.

Both approaches can combine: provider-managed contracts define the official interface; consumer-contributed contracts reflect concrete needs of individual consumers. Contracts must be versioned, reviewed, and linked to exact provider/consumer versions.

Contract tests do not replace real integration tests. Parties still must verify risks around networking, configuration, permissions, data, event ordering, timeouts, and side effects that contracts cannot fully cover.

## 5. Communicating and Managing Changes

### 5.1. Information Needed in a Change Notice

A useful change announcement should include:

- Service name, interface, and change owner.
- Current version and target version.
- Before/after description covering schema, semantics, errors, security, and non-functional changes.
- Compatibility classification and rationale.
- Potentially affected consumers or teams.
- Required consumer actions, such as updating clients, scopes, schemas, or configurations.
- Environments and dates available for testing.
- Planned release date, parallel support duration, and retirement date if applicable.
- Existing test evidence and remaining limitations.
- Rollout, rollback, or remediation plan.
- Technical contact and issue-reporting channel.

Announcements must not merely say "API updated." Consumers need to understand what changed, whether action is required, and what the deadline is.

### 5.2. Choosing Notification Timing

Advance notice must match impact severity and consumer upgrade capacity. Internal changes that do not alter the contract can be shared via changelogs or standard engineering channels. Breaking changes require enough lead time for consumers to assess, modify, test, approve, and deploy.

If version-support policies or change-notification SLAs exist, follow them. Where none exist yet, providers and consumers must agree on reasonable timelines, state exact dates, and avoid vague phrases like "will notify soon."

### 5.3. Managing Emergency Changes

Severe security vulnerabilities or active incidents may force a provider to change faster than standard processes allow. In that case, the provider must notify via emergency channels, explaining the reason, scope, required consumer actions, and where to get support. Once stabilized, parties backfill decision records, evidence, and remaining impact assessments.

Never use emergency procedures to bypass all controls. Record who approved, what risks were accepted, and what minimum tests were executed.

## 6. Preserving Compatibility and Planning Transitions

### 6.1. Classifying Compatible Changes

| Change Type | Example | Common Handling |
|---|---|---|
| Internal, no change to commitments | Optimizing query while preserving schema and semantics | Provider runs regression and watches metrics; consumers notified per policy if operational impact exists |
| Compatible extension | Adding optional response field or endpoint | Check if consumers handle unknown fields; update contract and provider tests |
| Conditional change | Raising rate limit, adjusting timeout, adding enum value | Analyze how consumers handle limits and unknown values; test across relevant consumers |
| Breaking change | Removing field, changing type, changing semantics, altering required auth | Create versioning/transition plan, parallel support, and explicit sign-off |

Compatibility depends on how consumers actually decode and consume data. Adding an enum value can break a consumer with a strict switch statement; adding a response field can break an older client if its parser rejects unknown fields. Analysis must therefore examine both the contract and common implementation behaviors.

### 6.2. Expand First, Contract Later (Expand-and-Contract)

For schema or API changes, a common risk-reduction strategy is:

1. **Expand provider:** add new fields or endpoints compatibly while preserving legacy behavior.
2. **Verify provider:** test both old and new behaviors and update contracts.
3. **Upgrade consumers:** migrate each consumer to the new interface, running contract tests and integration tests.
4. **Monitor usage:** use logs/metrics to confirm no critical consumers remain on the legacy interface.
5. **Contract:** remove the legacy interface only after support windows expire and stakeholders confirm.

For data changes, account for migrations, dual-read/dual-write if suitable, historical records, and recovery feasibility. Never drop old columns or formats before consumers and batch processes have transitioned.

### 6.3. Compatibility Matrix

When providers and consumers release independently, document supported version combinations. Example:

| Provider | Consumer v1 | Consumer v2 | Status |
|---|---|---|---|
| Provider v1 | Yes | Not yet supported | Current combination |
| Provider v2 expanded | Yes | Yes | Transition phase |
| Provider v3 old fields removed | No | Yes | Only after consumer v1 support ends |

Real matrices must include SDK, gateway, schema, and in-flight message versions if they affect compatibility. Never infer that two versions can communicate simply because both start up cleanly.

## 7. Test Evidence and Change Acceptance Criteria

### 7.1. Evidence from the Provider

Providers should supply evidence suited to the change type:

- Spec/schema linting and validity checks.
- Unit, component, and regression tests for changed logic.
- Provider contract verification against active consumer contracts.
- API tests for happy paths, errors, authentication, authorization, and boundary data.
- Integration tests with relevant databases, brokers, or sandboxes.
- Performance, load, timeout, or recovery tests when non-functional impact exists.
- Compatibility analysis results and list of evaluated consumers.
- Deployment evidence, smoke tests, monitoring, and rollback readiness if needed.

### 7.2. Evidence from the Consumer

Consumers must confirm:

- Consumer contracts or equivalent checks still pass against the new provider.
- Code, SDKs, configurations, scopes, and schemas are updated if needed.
- Critical business flows operate properly in an integration environment.
- Consumers handle timeouts, errors, retries, rate limits, and duplicate events properly.
- Data and state remain accurate across the transition phase.
- Post-deployment signals can detect change-related issues.
- Mitigations exist if the consumer cannot upgrade yet or the provider experiences issues.

### 7.3. Coordinated Evidence

For multi-team changes, maintain a coordination record containing:

- Identified list of consumers and owners.
- Impact analysis findings and open assumptions.
- Change notice and stakeholder confirmations.
- Version/compatibility matrix and rollout order.
- Provider, consumer, and integration test outcomes.
- Known defects, exceptions, residual risks, and approvers.
- Rollout plan, stop criteria, rollback plan, and incident contacts.

### 7.4. Acceptance Criteria

A change should move to release only when agreed conditions are met, for example:

- No unassessed and unapproved breaking changes exist.
- Mandatory consumer contract tests are verified.
- Critical API and integration tests pass on appropriate versions/configurations.
- Security, data, and compliance risks do not exceed acceptable thresholds.
- Affected consumers have upgrade plans or compatibility solutions.
- Evidence, exceptions, and approvers are recorded.
- Adequate monitoring, stop thresholds, and recovery plans exist.

Never substitute an overall test pass rate for critical gates. A single defect that corrupts transactions or leaks data can block a release even if thousands of other tests pass.

## 8. Coordinating Rollouts, Deployments, and Rollbacks

### 8.1. Planning Release Order

Deployment order depends on cross-version compatibility. Under expand-and-contract, providers generally deploy extensions first, consumers upgrade next, and providers remove legacy behavior last. For auth, certificate, or protocol changes, both sides may need parallel support windows to avoid dropped connections.

A release plan should specify:

- Required provider and consumer versions at each step.
- Target environments and early rollout cohorts.
- Start, continue, halt, and expansion criteria.
- Who watches metrics/logs and who holds decision authority.
- Observation window after each step.
- How to coordinate if one team slips its schedule.

### 8.2. Phased Rollouts

For high-risk changes, use canaries, feature flags, or limited user cohorts. Track error rates, latency, ambiguous transactions, consumer contract failures, and business metrics. Expand only when metrics stay within bounds and parties confirm.

Canaries do not automatically protect every consumer. Verify that the canary cohort represents relevant configs, versions, and journeys. If a critical consumer sits outside the canary group, separate verification or plans are still required.

### 8.3. Preparing Rollbacks and Remediation

Rollback can mean reverting the provider to a prior version, toggling off a feature flag, routing consumers back to an old endpoint, or restoring configs. However, rolling back code does not always revert data or side effects already committed.

Before releasing, answer:

- Is the prior version still compatible with current schemas/data?
- Can migrations be safely reversed, or is a forward migration required?
- Can emitted messages or created transactions be processed by the older version?
- Can consumers keep working if the provider reverts to the prior version?
- Can the faulty change be isolated and disabled independently?
- Who decides to roll back and who notifies other teams?

For changes that cannot be safely rolled back, prepare forward-fix, compensating transaction, data recovery, or feature-degradation options. Do not assume having a rollback button suffices without verifying data and consumer compatibility.

## 9. Handling Cross-Service Incidents

### 9.1. Detection and Scoping

When consumers fail after a provider change, parties must rapidly determine:

- Start time and most recent change version.
- Affected consumers, endpoints, messages, or user cohorts.
- Whether the error is reproducible and what triggers it.
- Related metrics, logs, traces, correlation IDs, and response codes.
- Impact on data, transactions, security, and business journeys.
- Whether other consumers or downstream dependencies suffer cascading effects.

Use synchronized timestamps and correlation IDs when communicating. Strip tokens, secrets, and sensitive data from logs before sharing across teams.

### 9.2. Response and Mitigation

Prioritize containing impact on users and data. Depending on the situation, disable features, throttle traffic, switch to a compatible endpoint, pause consumers, route messages to retry queues, or roll back the provider.

An incident coordination group should designate an incident commander, provider investigator, consumer investigator, operations lead, and business communications contact. Parties must align on a single status source to prevent conflicting updates.

Avoid changing multiple components simultaneously without knowing the root cause, unless urgent containment is required to stop ongoing harm. Log every action and timestamp for post-incident review.

### 9.3. Recovery and Verification

After applying mitigations, run verification checks on affected flows, reconcile data, and monitor metrics. Declare recovery only when evidence shows the service operates within acceptable parameters and backlogged data processing is under control.

If duplicate transactions, lost messages, or data inconsistencies occurred, execute dedicated reconciliation and remediation procedures. Restoring an endpoint does not mean business data is already repaired.

### 9.4. Learning from Incidents

Once stabilized, providers and consumers jointly conduct a blameless review to determine:

- Why the change was not caught before release?
- Did the dependency map or announcements miss a consumer?
- Did contract tests accurately reflect the semantics the consumer relied on?
- How did test environments differ from production on the decisive factor?
- Did release gates and monitoring provide sufficient signals?
- Did rollback or forward-fix perform as planned?
- What tests, metrics, docs, processes, or ownership adjustments are needed?

Post-incident action items need owners, due dates, and completion criteria. Update contracts, risk registers, checklists, and test plans to prevent recurrence.

## 10. RACI and Decision Matrices

### 10.1. RACI for Cross-Service Changes

RACI distinguishes Responsible (R), Accountable (A), Consulted (C), and Informed (I). Each activity should have one clear A role; organizations may adapt roles to fit real structures.

| Activity | Provider owner | Consumer owner | Platform/SRE | Product owner | Security/Data |
|---|---|---|---|---|---|
| Maintain provider contract | A/R | C | I | I | C when relevant |
| Identify affected consumers | A/R | R/C confirm usage | C | I | I |
| Consumer-side impact analysis | C | A/R | C | C | C when relevant |
| Announce provider change | A/R | I | I | I | I/C for sensitive changes |
| Consumer contract testing | C | A/R | I | I | C when relevant |
| Provider verification | A/R | C | I | I | C when relevant |
| Coordinated integration testing | R | R | C/R per environment | I | C by risk |
| Approve provider release | R | C | R/C | A per release policy | C/A for mandatory domain requirements |
| Approve consumer upgrade | C | R | C | A per release policy | C/A for mandatory domain requirements |
| Cross-service incident response | R | R | A/R technical coordination per on-call model | A for business impact | C/R by incident type |
| Customer communication | C | C | I | A/R | C when relevant |

This RACI is a reference example. If an organization has dedicated incident commanders, service owners, or release managers, place those exact roles in the matrix. Never assign A to multiple teams on the same activity without naming one final decision-maker.

### 10.2. Decision Matrix for Changes

| Scenario | Provider Must Do | Consumer Must Do | Release Decision |
|---|---|---|---|
| Internal change, no commitment shift | Run regression and verify metrics do not degrade | Monitor notices; test if known impact exists | Can release per provider process once evidence passes |
| Compatible field or endpoint addition | Update contract, test parser/serializer and provider | Confirm consumer ignores or properly uses new addition | Release once compatible with supported consumers |
| Semantic or limit change | Analyze consumers, notify, and provide transition | Evaluate logic, update handling, and run integration tests | Release only after affected consumers have approved plans |
| Breaking change | Provide version/compatibility window and retirement plan | Upgrade, verify, and confirm migration schedule | Do not remove old interface before transition conditions are met |
| Emergency change due to security/incident | Send emergency notice, bound change, provide guidance | Apply needed measures, check impact, and confirm | Authorized decision-maker approves per emergency process; log risk and evidence |
| Post-release incident | Investigate provider, mitigate, and share status | Investigate consumer, protect data, and verify recovery | Incident commander/release authority coordinates actions by impact severity |

## 11. Practical Coordination Examples

### Example A: Provider Changes Data Type of an API Field

A customer service plans to change `customerId` from string to integer. Several consumers store it as a string, and some IDs may contain alphabetic characters.

The provider compiles a consumer list from registries and access logs, announces the change with before/after examples, classifies it as a breaking change, and proposes a new `customerNumericId` field for transition. Consumers check storage, serialization, search, and historical data, then run contract tests against the new provider. Both sides agree on parallel support, track usage of the old field, and retire it later. Even if most consumers migrate, the provider does not delete the old field while a critical consumer has not upgraded.

### Example B: Provider Changes Error Responses and Rate Limits

An API that previously returned `503` under load now enforces rate limits and returns `429` with wait-time details. Consumers have immediate auto-retries that could amplify load and trigger retry loops.

The provider announces new thresholds, error codes, and retry headers. Consumers adopt exponential backoff with jitter, bound retry attempts, and retry only safe or idempotent operations. Integration tests simulate consecutive `429`s, missing or invalid headers, timeouts, and recovery. Both sides monitor `429` rates, retry counts, latency, and transaction completion rates post-release.

### Example C: Data Team Changes an Event Schema

A data team adds a required field to the `CustomerUpdated` event. One legacy consumer deserializes strictly and rejects the new field; a scheduled batch job runs only nightly.

The provider inspects the schema registry, consumer contracts, and scheduled job inventory. Teams announce a transition window, emit compatible events during support, and test queued messages. Consumers update parsers and test with both old and new events. Removal of the old schema waits until the nightly batch job completes successfully across a representative cycle and consumers confirm.

### Example D: Authentication Change Affecting Multiple Teams

A provider migrates an API from static keys to OAuth scopes. This is a security change that can disrupt consumers lacking token-issuance flows.

The security team defines minimal scopes, credential issuance/revocation workflows, and audit requirements. The provider publishes a parallel-support schedule, sandbox, and migration guide. Consumers implement token retrieval, secure secret storage, and tests for expired, wrong-scope, and revoked tokens. The release gate confirms no critical consumers remain on static keys before disabling the legacy mechanism, barring policy-approved emergencies.

### Example E: Incident Caused by Incompatible Deployment

A provider deploys a version removing `paymentStatus` before a batch consumer upgrades. The consumer starts failing during its nightly run, leaving payment statuses unreconciled.

Teams coordinate to halt the batch job if data corruption threatens, restore the legacy field or deploy a forward-fix, and then reprocess pending records idempotently. The incident commander coordinates updates, the Product owner assesses business impact, and the data team reconciles transaction counts. Post-incident, they add scheduled jobs to the consumer inventory, enforce compatibility-matrix checks, and add gates preventing field removal while consumers remain active.

## 12. Change Coordination Records and Notice Templates

### 12.1. Change Coordination Record

Every major cross-service change should have a record including:

| Field | Content |
|---|---|
| Change ID | Change identifier and linked ticket/PR |
| Provider/service | Service, interface, and owning team |
| Version | Current version, target version, and effective date |
| Change description | Before/after, structure, semantics, security, errors, and non-functional |
| Affected consumers | List of direct/indirect consumers and contacts |
| Impact analysis | Impact level, assumptions, data, and risks |
| Compatibility | Breaking/non-breaking classification, version matrix, and support window |
| Test plan | Provider, consumer, contract, integration, performance, and security |
| Evidence | Reports, pipeline results, sanitized logs, and team confirmations |
| Release plan | Sequence, canary, deployment window, and coordinator |
| Rollback/mitigation | Stop conditions, rollback, forward-fix, or compensation measures |
| Approval | Approver, exceptions, and residual risks |
| Communication | Channels, notice date, recipients, and acknowledgement status |

### 12.2. Short Notice Template

```text
Subject: API Change [service/endpoint] - [version]

Provider and owner:
Expected affected consumers:
Target release date:
Old version end-of-support date (if any):

Changes:
- Before:
- After:
- Compatibility classification:

Required consumer actions:
- Code/config/permission updates:
- Tests to run:
- Confirmation deadline:

Evidence and environments:
- Contract/schema:
- Provider verification results:
- Sandbox/integration environment:

Release and recovery plan:
- Deployment order:
- Stop threshold:
- Rollback/forward-fix:

Technical contact and support channel:
Residual risks/exceptions:
```

Templates must be filled with concrete details. Never send a notice containing only a subject and release date while omitting what changed, affected consumers, or required actions.

## 13. Common Pitfalls

- **Assuming the provider bears sole responsibility for integration:** providers cannot verify every way consumers use an API.
- **Assuming consumers must adapt to every change:** providers still must honor contracts, notice policies, and committed support windows.
- **Failing to maintain a consumer inventory:** changes overlook batch jobs, webhooks, or low-frequency integrations.
- **Checking only schemas:** semantics, permissions, states, retries, and operational limits can still break consumers.
- **Notifying too late:** consumers lack enough time to update, test, and deploy.
- **Lacking a single coordinating owner:** questions and bugs bounce across teams without coordination.
- **Running tests only on the provider:** consumers may rely on wrong assumptions or unique configurations.
- **Running tests only on the consumer:** providers may make changes breaking other uninvolved consumers.
- **Deploying breaking changes across multiple parties simultaneously:** hard to isolate root causes and hard to roll back independently.
- **Overlooking scheduled consumers:** batch jobs or backlogged data can be missed.
- **Rolling back without checking data:** old versions may fail to read new data or messages.
- **Failing to update after incidents:** the same class of compatibility error can repeat on the next release.

## 14. Shared Responsibility Checklist for Changes

### Before Developing the Change

- [ ] Provider and consumer owners of the interface are identified.
- [ ] Current contracts and versions have an authoritative source.
- [ ] Dependency map covering direct, indirect, and scheduled consumers has been reviewed.
- [ ] Structural, semantic, security, data, performance, and operational impacts are analyzed.
- [ ] Change is classified by compatibility tier and risk level.
- [ ] Parties aligned on notifications, support windows, and coordination contacts.

### Before Release

- [ ] Provider verification and appropriate regression tests pass.
- [ ] Consumer contract and integration tests for critical consumers pass.
- [ ] Version matrix and deployment order are agreed upon.
- [ ] Consumers received notice and confirmed their action plans.
- [ ] Residual risks, exceptions, and approvers are documented.
- [ ] Metrics, logs, traces, and alerts exist to detect impact.
- [ ] Stop criteria, rollback or forward-fix, and decision-makers are defined.

### After Release

- [ ] Monitor technical and business indicators during the defined observation window.
- [ ] Confirm consumers and batch jobs operate cleanly on the new version.
- [ ] Reconcile data or events if the change impacts state.
- [ ] Incidents are coordinated through a shared contact and updated to stakeholders.
- [ ] Evidence, contracts, changelogs, and compatibility matrices are updated.
- [ ] Post-incident actions have owners, deadlines, and completion criteria.

## Conclusion

When another service or team changes, quality depends on organized coordination among providers, consumers, platform, product, and relevant specialists. Providers must govern contracts and communicate transparently; consumers must verify integrations and compatibility; together, parties analyze impacts, align on evidence, release order, and incident response. Clear ownership boundaries, responsibility matrices, contract testing, transition plans, and incident workflows enable independent changes to proceed safely while protecting cross-service business journeys.
