# Organizing accounts for development, testing, and production

A team starting with Datadog often sends data from a few development machines into the same place and then expands to testing and production. As the number of services grows, problems begin to appear: dashboards mix test traffic with real traffic, test alerts page production on-call engineers, users have broader permissions than needed, or a deployment configuration sends data to the wrong organization.

Account design needs to solve two things simultaneously: establish appropriate governance boundaries and maintain sufficient observability across the application lifecycle. In Datadog, the key choice is using one organization with multiple environments, separating production from other environments, or organizing multiple organizations along intentional boundaries.

There is no single optimal structure for every team. Decisions should be based on access permissions, data sensitivity, operational responsibility, integration scope, and configuration manageability. Costs and availability of organizational features must also be verified against the actual account.

## 1. Distinguish boundaries before designing

### 1.1. Organization, users, environments, and cloud accounts

| Concept | Role | Example |
| --- | --- | --- |
| Datadog organization | Account boundary for managing data, users, configurations, and integrations in Datadog | One organization for production and one organization for remaining environments |
| User or automation identity | Principal granted permission to perform actions | Engineer, operations team, pipeline identity |
| Application environment | Stage and purpose of running a workload | `dev`, `test`, `staging`, `prod` |
| Cloud account/project/subscription | Cloud provider's resource and governance boundary | One account running production, one account for testing |
| Cluster, namespace, or host | Technical deployment scope | Production cluster, staging namespace |
| Datadog site | Datadog region or system used by the organization | Site selected in data-sending configuration |

These concepts do not have a mandatory one-to-one relationship. One organization can observe multiple cloud accounts. One environment can span multiple clusters and regions. One user can be granted permissions in multiple organizations if account configuration permits.

An organization name does not substitute for an environment tag. Nor does a namespace automatically become `env` across all signals without an appropriate mapping mechanism.

### 1.2. Environment tags and access boundaries serve different roles

The tag `env:prod` helps filter, group, and correlate data. It is useful for dashboards, APM queries, logs, and monitors when collected consistently.

A display filter showing only production does not automatically create a security boundary for users. The ability to restrict viewing or modifying data, objects, and actions depends on supported permission mechanisms, scope of application, and specific configuration.

Therefore, when the requirement is "this group may only access test data," it must be checked and enforced using appropriate authorization mechanisms. Do not use a dashboard filtered to `env:test` as proof that the user cannot query production elsewhere.

### 1.3. Site and organization must be configured in sync

Data senders need the right destination by site and organization. Credentials of the right type used with the wrong site or destination configuration can cause sending failures or prevent data from appearing where the team is observing.

Site selection relates to deployment requirements and where the service is used. A region tag or organization name does not automatically change where data is ingested and processed. Specific data location requirements must be confirmed against the configuration and service scope in use.

## 2. Clearly define the role of each environment

Before creating organizations or issuing keys, align on the purpose of the environments.

| Environment | Primary purpose | Data and operational characteristics |
| --- | --- | --- |
| Development (`dev`) | Development and diagnostics during coding | Rapid changes, short-lived resources, may need detailed logs within controlled scope |
| Test (`test`) | Automated or integration testing | Contains synthetic/test data, bursty traffic, intentional errors, and frequently created/deleted resources |
| Staging (`staging`) | Deployment rehearsal and testing near production conditions | Needs sufficient similarity in configuration and instrumentation to catch differences before release |
| Production (`prod`) | Serving real work or real users | Needs stability, role-appropriate access, alerts can lead to operational on-call response |

These are example conventions. An organization may use fewer or more environments, but needs a consistent set of values. Avoid simultaneously using `prod`, `production`, `prd`, and `live` for the same meaning without clear reason and mapping.

An environment with real traffic should not be tagged `test` just to avoid alerts or reduce governance. Labels must reflect the actual purpose of the workload.

### Policy for short-lived environments

Feature or preview branches may be created continuously. You can keep `env` within a stable set of values such as `dev` or `test`, and then use a separate intentional attribute to identify test groups when needed.

Do not automatically put every branch name, commit hash, or per-run ID into every metric tag. Cardinality can grow rapidly. Determine which signal types need that level of detail, what searchability is needed, and the retention period.

## 3. Three common organizational models

### 3.1. One organization for all environments

```text
Datadog organization: platform-observability
├─ env:dev
├─ env:test
├─ env:staging
└─ env:prod
```

This model is convenient when a team needs centralized management and cross-environment data comparison. Shared configuration, tag conventions, and service discovery can be simpler than maintaining multiple independent organizations.

Conditions to operate well include:

- Environment tags are attached reliably across all important sources.
- Queries, dashboards, and monitors express scope clearly.
- Permissions meet real needs; do not rely on display filters to restrict access.
- Test and production notifications are routed properly.
- Budgets and data volumes are tracked by environment or owner appropriately.

Typical operational risks are users forgetting the `env` filter, sharing objects too broadly, or configuring an all-environment monitor. If data boundary requirements cannot be met with available permissions and configuration, consider another separation approach.

### 3.2. Separating production and remaining environments

```text
Datadog organization: company-nonprod
├─ env:dev
├─ env:test
└─ env:staging

Datadog organization: company-prod
└─ env:prod
```

This model creates a clearer governance boundary between testing and live operations. It fits when a team wants to control users, integration keys, and production configuration changes within a separate scope.

In return, configuration must be managed in multiple places: dashboards, monitors, integrations, permissions, automation identities, and data rules. Cross-environment comparison also requires an intentional approach; do not assume all queries or links automatically run across organizations.

An important decision is where to place staging. If staging is where risky observability configurations are tested, the non-production organization usually fits. If staging has access or data requirements close to production, those requirements must be evaluated separately. The name "staging" itself does not solve data sensitivity issues.

### 3.3. Separating per environment or unit

```text
Datadog organization: company-dev
Datadog organization: company-test
Datadog organization: company-staging
Datadog organization: company-prod
```

Or an organization can be split by business unit, product, or another governance boundary. The multi-organization model is useful when clear independent management permissions and responsibilities are needed.

Complexity increases with the number of organizations: more configurations to synchronize, more places to audit permissions, and more data paths to verify. A process is needed to create, update, and retire configurations rather than uncontrolled manual copying.

Multi-organization capabilities and related management features depend on the account and services used. Verify actual capability before making this model a mandatory premise for a design.

## 4. Choose a model using concrete criteria

| Criterion | One organization, distinguished by environment | Separate production | Multiple organizations by environment or unit |
| --- | --- | --- | --- |
| Configuration management | Fewer places to maintain | Two main scopes | Many scopes requiring automation and drift control |
| Governance separation | Depends on permission mechanisms within the same org | Clearer at the production boundary | Clear along designed boundaries |
| Data comparison | Usually convenient within the same org scope | Requires appropriate operations or tools between two scopes | Requires a clear plan across multiple scopes |
| Testing config changes | Must control impact on shared objects | Has a non-production place to test | Can test independently, but must manage promoting changes elsewhere |
| Key and integration management | Requires careful classification within the same org | Easy to split into production and the rest | Number of configs and keys increases |
| Usage tracking | Requires reliable data grouping | Separates two main operational scopes | Can separate by design, but still need to understand how usage is recorded |

The decision process should start from requirements:

1. Who needs to view and who needs to modify data, dashboards, monitors, and integrations?
2. Are there any boundaries that must be managed independently?
3. Does production data differ significantly in sensitivity or operational responsibility?
4. Is frequent direct comparison across environments needed?
5. Does the team have the capacity to maintain multiple organizations without configuration drift?
6. Is the planned model supported in the actual account?
7. When changing organizations, how will data paths and user workflows be transitioned?

A larger number of organizations does not automatically make observability better. It is only useful when the additional boundary solves a specific need and someone operates that boundary.

## 5. Build an environment identity contract

Whichever model is chosen, data still needs consistent context. An identity contract describes where a source is allowed to send and which attributes it must carry.

The example below is a design document, not a Datadog configuration used directly:

```yaml
workload:
  service: checkout-api
  environment: staging
  version: 2026.11.29.1
  owner: checkout-team

observability_destination:
  organization_alias: company-nonprod
  site_alias: approved-site
  credential_reference: secret-reference-for-staging

required_context:
  service: checkout-api
  env: staging
  version: 2026.11.29.1
```

Points to align on:

- `service` identifies the application by a stable convention, not changing arbitrarily by environment.
- `env` is an allowed value for that deployment.
- `version` identifies the deployed version to correlate changes.
- Destination and key reference are taken from the appropriate deployment configuration.
- Owner can be identified from tags or the chosen management mechanism.

Datadog uses `service`, `env`, and `version` tags in unified tagging to support data correlation. How these tags are supplied depends on the Agent, library, workload type, and integration. Verify on received data rather than only looking at source configuration.

### 5.1. Keep service names stable across environments

For example, `checkout-api` can exist in both `test` and `prod`, distinguished by `env`. Naming them `checkout-test`, `test-checkout-api`, and `checkout-production` without a consistent convention makes query reuse and version comparison harder.

Valid reasons may exist to use different names, but understand the consequences for correlation, service grouping, and configurations that depend on that name.

### 5.2. Avoid conflicting environment values

A workload should not be tagged with two conflicting environment values simultaneously across configuration layers. For example, an application environment variable says `staging` while the collector configuration tag says `prod`.

When multiple places can supply tags, determine the canonical configuration source, integration precedence rules, and how to detect conflicts. A query showing both values does not prove the workload actually runs in both environments.

### 5.3. Identify shared infrastructure accurately

A cluster or host may serve multiple workloads across multiple scopes. Do not tag the entire resource as `prod` just because one production application runs on it if doing so distorts the meaning of other data.

Separate the shared infrastructure view from the workload view. Only assign service and environment when there is a clear relationship, and use cluster, namespace, or resource attributes to link appropriate context.

## 6. Manage users and permissions by task

### 6.1. Start with an action matrix

Do not only ask who has an account. Identify what actions they need to perform.

| Job group | Typical needs | Scope to consider |
| --- | --- | --- |
| Developer | View telemetry, diagnose applications, edit test objects | Responsible environments and services; production modification permissions per process |
| On-call operator | Investigate production, handle monitors and notifications | On-call services or scope; sufficient read access to resolve issues |
| Platform team | Manage collection standards, integrations, shared configurations | Needed administrative scope and change auditability |
| Business or report viewer | View selected information | Data and objects matching responsibilities |
| Automation pipeline | Create/update a specific set of configurations | Least-privilege action permissions and target organization |

Enforcement must rely on permissions, roles, and restriction capabilities supported by the account. Having permission to view a dashboard does not mean having sufficient—or only the exact necessary—permissions across all related data sources.

### 6.2. Separate read and change needs

Someone investigating incidents may need to read many signal types without needing to edit integrations or manage keys. A pipeline updating dashboards does not necessarily need permission to change every organizational configuration.

Granting permissions by task helps reduce unintended changes and clarifies accountability. For production, define who can edit monitors, mute notifications, modify processing pipelines, or change data policies, because these actions can affect incident detection capability.

### 6.3. Identity lifecycle must be managed

When a person changes teams or leaves the organization, access permissions must be updated. If there are multiple organizations, review each relevant scope rather than assuming a change in one place took effect everywhere else.

With SSO, groups, and automation identities, check mapping capabilities as well as provisioning or revocation behavior in actual configuration. Automated actions should use identities and mechanisms designed for that purpose when supported, to reduce reliance on personal accounts.

## 7. Manage keys and integration configs by environment

### 7.1. Distinguish authentication functions

Datadog has key and authentication mechanisms serving different needs. An API key typically participates in authenticating data sent into an organization. Administrative or query API actions may require an additional application key, permission scopes, or authentication mechanisms corresponding to the endpoint.

Do not use one key type for every purpose by guesswork. Identify the endpoint, operation, and permissions actually needed.

Within the same organization, naming API keys by environment can help with management, rotation, and tracing usage sources. That name does not automatically create a restriction that the key can only send data with a certain `env` value. If strict enforcement of sending into a scope is needed, design must consider organizational boundaries and supported controls.

### 7.2. Separate secret references for production

A reasonable reference structure might look like:

```text
Test deployment configuration
  → test secret reference
  → approved destination for test

Production deployment configuration
  → production secret reference
  → approved destination for production
```

There is no need to put real key values into documentation or repositories to describe the design. Pipelines fetch keys through a secret management system and supply them only to components that need them.

Separating keys helps rotate one scope with minimal impact on another, but effectiveness depends on how configurations are distributed and controlled. If every pipeline can read every secret, different key names alone are not enough to create the desired boundary.

### 7.3. Cloud integrations must have clear scope

When adding a cloud account, cluster, or external service, record:

- Actual resource source and environment.
- Organization receiving data.
- Site and transport path if applicable.
- Permissions used by the integration.
- Data types collected.
- Owner and handling procedure when the integration fails.

Avoid unintentionally collecting the same source multiple times across different integrations. Duplicate data can skew readings and increase usage volume.

### 7.4. Verify after every key or destination change

After rotating keys or changing configurations, check new data from the selected source. Confirming only that the component restarted or reported no errors is not enough to prove data reached the right place.

You can use an authorized test marker in a log or trace, then confirm the organization, service, environment, and timestamp. For metrics, use a test with a stable name and tags to avoid creating new series continuously.

## 8. Organize dashboards, monitors, and notifications

### 8.1. Put scope in names and queries

A monitor name like `[prod][checkout-api] Error rate increased` helps recipients quickly identify scope. However, the inner query must still filter the right environment and service; the display name does not constrain the query content.

Dashboards with environment variables support switching views, but need clear defaults and presentation. For views used during production on-call, minimize the chance of accidentally reading aggregated data from test environments through appropriate object design.

### 8.2. Separate test notification paths

| Notification type | Appropriate destination by design |
| --- | --- |
| Intentional errors in tests | Destination dedicated to testing |
| Unready test monitors | Person or team building them, per test workflow |
| Actionable production incidents | Responsible team and production on-call path |
| Low-urgency development info | Destination serving development work |

Actual destinations depend on the organization. What must be ensured is that a notification test does not accidentally trigger a production alarm and a production incident is not sent somewhere nobody monitors.

Silence, maintenance, or suppression configurations also need the right scope. An overly broad condition can suppress notifications for unrelated services or environments.

### 8.3. Reuse parameterized configurations

When multiple organizations need similar dashboards or monitors, configuration can be managed as code or through a supported automation workflow. Separate shared parts from environment-dependent parts:

```text
Shared parts
  - metric meaning
  - dashboard layout
  - notification template
  - base query by service

Environment parameters
  - target organization and site
  - env, region, or cluster
  - thresholds appropriate to real load
  - recipients and responsible owners
  - secret references for automation
```

Do not copy a test monitor verbatim to production and assume all parameters are already appropriate. Traffic, late-arriving data, response requirements, and missing-data behavior can differ.

## 9. Track costs by environment and owner

Separating organizations does not automatically reduce generated data volume or total cost. The value of separation is creating clearer management boundaries when the usage model supports it.

Sources to monitor include:

- Number of metric series and tag dimensions creating many combinations.
- Log volume from development and load testing environments.
- Instrumentation scope and trace sampling choices.
- Indexing, search, and retention choices per data type.
- Short-lived resources continuing to send data beyond need.
- Duplicate data due to overlapping collection configurations.

Development may need more detailed logs for diagnostics, but that should have clear scope and duration. Production may need representative data and sufficient evidence for rare incidents. Do not apply the same volume policy to every environment just because they share one organization.

There should be an owner for each major source or service. When costs rise, the team needs to know whether it comes from legitimate traffic, logging changes, new tags, or duplicate collection configurations.

## 10. Design example for a team with three deployment stages

Suppose a team has `checkout-api` running in development, staging, and production. Production serves real users; development frequently creates/deletes workloads; staging is used for release rehearsals.

The team chooses two organizations after confirming account capabilities and permission requirements:

```mermaid
flowchart LR
    D[Development workloads] --> N[Non-production organization]
    S[Staging workloads] --> N
    P[Production workloads] --> O[Production organization]
    N --> NT[Non-production dashboards and destinations]
    O --> PT[Production dashboards and on-call path]
```

### 10.1. Data conventions

| Item | Development | Staging | Production |
| --- | --- | --- | --- |
| `service` | `checkout-api` | `checkout-api` | `checkout-api` |
| `env` | `dev` | `staging` | `prod` |
| `version` | Test build version | Release-candidate version | Released version |
| Target organization | Non-production | Non-production | Production |
| Notification destination | Development/testing team | Rehearsal team | Production responsible team |
| Deployment secret | Dev reference | Staging reference | Production reference |

### 10.2. Verify the path

The team executes one test request in each environment and confirms:

1. Data arrives at the right organization.
2. `service`, `env`, and `version` have the expected values.
3. Core metric, log, and trace sources do not conflict on environment.
4. Test users have the right read and edit capabilities per the designed roles.
5. A test monitor queries the right environment and sends to the right destination.
6. Shared configuration changes can be promoted to production through a controlled process.

### 10.3. Misrouted environment scenario

After a deployment pipeline change, staging is configured to use the production destination. Production dashboards show additional traffic with `env:staging`.

Strict production filters can reduce impact on some charts or monitors, yet data was still sent across the wrong boundary. Fix the configuration source and secret, determine the scope of sent data, check broad query objects, and assess impact per the organization's data management process.

After fixing, verify with new data and confirm both organization and tags. Do not merely change `env` to `prod` so newly sent data matches the destination, because that falsifies workload identity.

## 11. Migrating from a shared model to separating production

If an organization grows and needs a structural change, migrate according to a verifiable plan.

1. **Inventory sources and objects:** services, integrations, keys, dashboards, monitors, pipelines, users, and related automation identities.
2. **Define the target:** organization, site, permissions, and owners for production.
3. **Prepare target configuration:** preserve service/env/version semantics, adjust queries, destinations, and secret references.
4. **Test a small scope:** use an authorized workload or source to confirm data and notifications.
5. **Migrate sources in batches:** record timestamps to distinguish pre- and post-migration data.
6. **Verify investigation capability:** new data is queryable, key correlations work, and monitors have reasonable states.
7. **Decommission the old path as planned:** avoid duplicate data and unused keys still remaining active.
8. **Update operational documentation:** users know where to find new data and which scope holds old history.

Do not assume telemetry history and all objects will automatically transfer to the new organization. Transfer, export, or access capabilities depend on each data type and supported tools. The plan needs to specify which time range is queried where.

If two sending paths must run temporarily for verification, understand technical support and volume impact before doing so. Overlap scope needs a deadline and exit criteria.

## 12. Common organizational mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Using environment-filtered dashboards as permission boundaries | Users may still access data outside intended scope | Verify actual permission mechanisms, choose organizational boundaries when appropriate |
| Multiple spellings for one `env` value | Queries and monitors miss or fragment data | Enforce a standard value set and validate at source |
| Sharing secrets across all pipelines | Hard to rotate, hard to control destinations | Separate references by scope and restrict who can read them |
| Relying only on key names to limit environments | Misunderstanding key capabilities | Check actual supported permissions and constraints |
| Copying monitors without changing recipients | Tests create production noise or incidents miss the right person | Parameterize environment, recipients, and verify end-to-end |
| Splitting into many organizations without managing config | Dashboards, permissions, and monitors drift apart | Have owners, sync processes, and change verification |
| Tagging all shared infrastructure data as production | Data scope is misinterpreted | Distinguish shared resources from workload context |
| Forgetting cloud sources or intermediate collectors | Data continues arriving at the wrong place after migration | Map every collection pipeline and verify each one |
| Splitting organizations expecting automatic cost reduction | Data volume does not decrease as expected | Track usage sources and adjust actual collection policies |

## 13. Design practice exercise

Choose a system with at least two environments. You do not need to modify a real account to complete the design portion.

1. Draw the relationship between environments, cloud accounts/clusters, Datadog organizations, and sites.
2. Choose one of the organizational models and state the requirements the model addresses.
3. Create a convention table for `service`, `env`, `version`, owner, and notification destination.
4. Write a matrix of who needs to read, who needs to edit dashboards/monitors, and who manages integrations.
5. Describe secret references for each deployment path, without writing key values.
6. Choose one metric, log, and trace source and define how to prove data arrives at the right place.
7. Design a test to detect misconfigured environment routing or missing tags.
8. Name one cost source prone to growing in test environments and how to bound it while preserving diagnostic capability.
9. Describe how to promote a monitor from a test environment to production, covering query, thresholds, missing data, recipients, and recovery.
10. If there are multiple organizations, specify how operators find history and compare environments.

A satisfactory design clearly answers three questions: which workload and environment this data belongs to, where it is sent, and who can use or change the related configurations. When those three answers are expressed in verifiable configurations, Datadog has a clear enough organizational foundation to scale observability from development to production.
