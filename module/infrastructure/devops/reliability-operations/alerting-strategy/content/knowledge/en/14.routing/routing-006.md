# Handling Shared Services with Multiple Responsible Teams

A platform may have multiple services depending on a shared database, message broker, identity system, DNS, or Kubernetes cluster. When such a component fails, multiple application teams can receive alerts simultaneously. If every notification is sent to every team, on-call engineers get overloaded and it becomes unclear who is coordinating. If notifications go only to the infrastructure-owning team, application teams may not know their functionality is impaired.

Routing for shared services must distinguish **the team responsible for restoring the component**, **the teams owning affected services**, and **the team coordinating the incident**. Each alert needs a single primary owner to take responsibility for the first action; supporting teams are brought in based on evidence and blast radius. This organization keeps ownership clear while still enabling collaboration when a fault propagates across services.

In **DEVOPS_ALERTING_STRATEGY**, this lesson guides you in designing ownership, metadata, and routes for services that have multiple dependent or collaborating teams.

## 1. Why Is Routing Shared Services Harder?

A shared service typically involves two types of responsibility:

- **Platform provider responsibility:** maintaining the shared component, capacity, availability, security, and recoverability.
- **Service consumer responsibility:** ensuring each team's application uses the dependency properly with appropriate timeouts, retries, fallbacks, and SLOs.

For example, the Data Platform team owns a shared database. Payments, Catalog, and Identity all have applications connecting to that database. When the database stops accepting connections:

- Data Platform holds primary responsibility for the database, failover, capacity, and recovery.
- Payments is responsible for assessing affected payment transactions, handling retries, and reconciling data.
- Catalog is responsible for assessing product lookup or update functionality.
- Identity is responsible for verifying impact on login or authorization.
- An incident commander coordinates if the scope and impact require a cross-team incident.

If a database alert is sent simultaneously to all application teams without naming a primary owner, multiple people may attempt risky operations concurrently or wait for someone else to act. If the alert goes only to Data Platform with no impact notification mechanism, consuming teams may fail to prepare mitigations.

## 2. Distinguish Component Owners from Impact Owners

Do not assign ownership solely based on where metrics are emitted or where a host runs. Identify who has the authority and capability to take the first action.

| Responsibility type | Role | Example |
|---|---|---|
| Component owner | Owns and restores the shared component | Data Platform owns the database cluster |
| Service owner | Owns behavior and SLOs of the consuming service | Payments owns checkout and transactions |
| Dependency owner | Team responsible for a related dependency | Network Platform owns inter-region connectivity |
| Incident coordinator | Coordinates across teams, updates scope, and sets priorities | Incident commander |
| Business/service stakeholder | Provides business and customer impact context | Product or customer operations |

An alert about database replication lag should route primarily to Data Platform because that team can investigate replication and failover. An alert about checkout transaction failure rate should route primarily to Payments, even if the initial hypothesis is a slow database. The checkout alert describes service-level impact; Payments needs to verify SLIs and protect transactions. Once there is evidence that the database is the cause, Data Platform is engaged through the coordination workflow.

### One Alert Should Have One Primary Owner

In metadata, use a single owner label with a standardized value, such as `owner_team: data-platform`. Avoid stuffing multiple team names into one label like `team: payments,data-platform,network`, because route matchers become hard to verify, lists are prone to typos, and ownership becomes ambiguous.

Supporting teams can be recorded in annotations, the service catalog, or the incident record. If you need to deliver to multiple receivers, explicitly configure additional routes and verify `continue` behavior; do not rely on a string of team names in a single label.

## 3. Build an Ownership Matrix for Shared Services

Before configuring routes, create a matrix specifying the first-receiving team and supporting teams for each signal type.

| Component / signal | Primary owner | Common supporting teams | First action |
|---|---|---|---|
| Database availability, replication, storage | Data Platform | Payments, Catalog, Identity | Verify primary, replication, connectivity, and failover options |
| Message broker availability, partition health | Messaging Platform | Payments, Fulfillment, Notifications | Check brokers, partitions, consumer lag, and quotas |
| Shared DNS or service discovery | Network Platform | All affected services | Verify resolvers, zones, propagation, and access paths |
| Shared Kubernetes control plane or node pools | Platform Engineering | Workload teams | Check API server, node conditions, capacity, and scheduling |
| Checkout error rate | Payments | Data Platform if dependency evidence exists | Assess transactions, SLIs, scope, and rollback options |
| Identity login failures | Identity | Network or Data Platform depending on cause | Verify authentication flow and dependencies |

The matrix must reflect actual architecture and on-call schedules. A component may have different owners by environment or region. Keep the ownership source of truth somewhere teams can update, and use the same conventions across labels, routes, and runbooks.

## 4. Classify Alerts by Where Detected vs. Where Action Is Taken

To route accurately, distinguish two alert groups:

**Shared component health alerts** detect issues directly in the database, broker, DNS, or platform. The primary owner is usually the component provider team.

**Consuming service impact alerts** detect users unable to complete actions, rising error rates, or SLO degradation. The primary owner is the team owning that service.

Both alert groups can fire together and complement one another. Do not automatically route all application alerts to the platform team just because the application has a shared dependency. Likewise, do not route all shared component alerts to application teams just because they consume the component.

Examples:

| Alert | Primary owner | Why |
|---|---|---|
| `DatabaseConnectionsExhausted` | Data Platform | Needs pool, capacity, or database configuration recovery |
| `CheckoutHighErrorRatio` | Payments | Needs assessment of transaction impact and checkout behavior |
| `BrokerConsumerLagHigh` | Messaging Platform or consumer owner depending on metric | Determine whether lag is at the broker or consumer and who can remediate |
| `IdentityLoginFailureRatio` | Identity | Measures impact on the login journey |

If a metric is insufficient to determine the owner, route to the default operations queue for triage. Do not create speculative routes based on alert names or hostnames.

## 5. Standardize Labels and Annotations for Routing

A simple schema keeps routes behaving consistently:

| Field | Type | Meaning | Example |
|---|---|---|---|
| `service` | Label | Alerting service or component | `shared-database` |
| `owner_team` | Label | Team taking first responsibility | `data-platform` |
| `environment` | Label | Environment | `production` |
| `region` | Label | Geographic scope if applicable | `ap-southeast-1` |
| `severity` | Label | Initial response level | `page`, `ticket`, `warning` |
| `notify_scope` | Label | Special notification scope | `shared_dependency` |
| `affected_services` | Annotation | Consuming services that may be impacted | `payments,catalog,identity` |
| `support_teams` | Annotation | Teams that may need to coordinate | `payments,data-platform` |
| `runbook_url` | Annotation | Remediation guide | Component runbook link |

`owner_team` should be a single value standardized against the team directory. `affected_services` and `support_teams` are context aiding investigation; do not default to using comma-separated strings as routing keys. If automated routing to multiple teams is needed, express it with explicit routes or use an incident orchestration system capable of resolving owner lists.

Do not put request IDs, trace IDs, timestamps, or current metric values into labels. Those values constantly change alert identity and can break deduplication, grouping, and routing.

## 6. Primary Routes by Owner and Environment

Alertmanager selects routes based on labels. You can structure the route tree by environment, owner team, and severity. Example:

~~~yaml
route:
  receiver: operations-default
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="production"
        - owner_team="data-platform"
      receiver: data-platform-oncall
      routes:
        - matchers:
            - severity="page"
          receiver: data-platform-pager
        - matchers:
            - severity="ticket"
          receiver: data-platform-work-queue
    - matchers:
        - environment="production"
        - owner_team="payments"
      receiver: payments-oncall
    - matchers:
        - environment="production"
        - owner_team="identity"
      receiver: identity-oncall
    - matchers:
        - environment="staging"
      receiver: staging-notifications
~~~

This is an illustrative configuration; verify route semantics, receiver inheritance, and branch ordering against your Alertmanager version. The default route `operations-default` must have a person or queue responsible for alerts missing an owner or matching no specific branch.

### Do Not Route Solely by Service Name

A shared service may have multiple instances, regions, and environments. Routing solely by `service` can send staging alerts to production on-call schedules or merge regions with different owners. Combine owner with environment and required scope labels.

### Use Intentional Fallbacks

A fallback is not a place to forget about alerts. It needs:

- An accountable person or intake group.
- A process to verify missing metadata.
- A deadline to route to the right owner.
- A dashboard tracking alerts entering fallback.
- An alert if the fallback receiver stops working.

If the fallback receives too many alerts, that signals incomplete ownership or label schemas.

## 7. Coordinate Multiple Teams Without Broad Flooding

Not every shared-service alert needs to page every consuming team. Select notification breadth based on evidence and impact:

1. **Component signal:** send to the component owner to investigate and restore.
2. **Confirmed impact on one service:** send to the affected service's owner.
3. **Multiple services impacted:** create or escalate a cross-team incident and invite relevant owners via the dependency map.
4. **Widespread impact or coordination needed:** assign an incident commander and use a shared update channel.

One implementation pattern is to route shared-component alerts to the on-call owner while simultaneously sending a copy to incident coordination when `notify_scope="shared_dependency"` and severity requires it. The incident coordination system uses the service catalog to identify affected consuming teams. That way, Alertmanager does not have to infer a team list from a label string.

Example route sending to owner and incident coordination:

~~~yaml
route:
  receiver: operations-default
  routes:
    - matchers:
        - owner_team="data-platform"
      receiver: data-platform-oncall
      continue: true
    - matchers:
        - notify_scope="shared_dependency"
        - severity="page"
      receiver: incident-coordination
~~~

In this configuration, `continue: true` on the first branch allows evaluation of the next sibling branch after the owner route matches. Test to confirm the alert reaches both receivers as intended. Incident coordination is responsible for identifying consuming services and inviting the right teams; do not broadcast to every team by default.

If teams genuinely need independent notifications, create explicit alerts or routes for each actionable group. Avoid fanning out just so "everyone knows," as that increases noise, dilutes owner accountability, and causes on-call fatigue.

## 8. Example Workflow: Shared Database Affecting Multiple Services

Suppose the production database starts rejecting connections in region `ap-southeast-1`. Within one minute:

- `DatabaseConnectionsExhausted` fires.
- `CheckoutHighErrorRatio` fires.
- `IdentityLoginFailureRatio` rises.
- `CatalogQueryLatencyHigh` fires.

Handling workflow:

1. `DatabaseConnectionsExhausted` is routed to Data Platform because it owns the database.
2. Checkout, Identity, and Catalog alerts still route to their respective service owners to evaluate user impact.
3. Given evidence of a shared database dependency in the same region, the correlation system creates a shared incident or links the alerts into one incident.
4. The incident commander determines scope, severity, and priority; engages Data Platform and affected service owners.
5. Data Platform diagnoses and restores the database; application teams assess retries, queues, failed transactions, and data needing reconciliation.
6. After the database recovers, each service owner verifies their service's SLIs and backlog have stabilized.
7. The incident is closed only when related impacts are verified resolved, not merely when the database alert resolves.

Do not let a single database alert replace application-layer impact alerts. The database may become healthy again while applications still suffer backlogs, incomplete transactions, or unrecovered connection pools.

## 9. Cross-Team Handoff and Escalation

When transferring responsibility, notifications need enough context so the receiving team does not have to investigate from scratch:

- Alert or incident ID and start time.
- Affected service, environment, region, and component.
- Confirmed impact on users or SLOs.
- Technical evidence: dashboards, queries, logs, traces, or changes near the onset time.
- Steps already tried and their results.
- Root-cause hypotheses with confidence levels.
- Actions needed from the receiving team.
- Coordinator and shared update channel.

Escalation should rest on concrete conditions:

- Primary owner fails to acknowledge within the deadline.
- Alert keeps firing or blast radius expands.
- Additional services or regions become impacted.
- Access or expertise from another team is required.
- Current mitigation is ineffective or increases risk.

Do not bounce tickets back and forth merely because one team thinks the bug lies in a dependency. The first-receiving team must verify, provide evidence, and collaborate with the dependency owner. While root cause remains unidentified, the incident commander holds coordination responsibility until an actionable owner is clear.

## 10. Common Routing Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Multiple primary owners in one alert label | Unclear accountability and hard-to-maintain routes | One primary owner; list supporting teams separately |
| Shared component alert sent to all consuming teams | Fan-out, duplicate paging, and messy triage | Send to component owner first, use dependency map when impact confirmed |
| Application alerts always routed to platform team | Service-owning team loses sight of SLIs and impact | Route by service owner; invite dependency owner with evidence |
| Missing `environment` or `region` | Staging alerts can hit production on-call; regional scope lost | Add labels and enforce schema checks |
| Route lacks a fallback | Unmatched alerts can be missed | Configure an owned default receiver |
| Matching routes against a `support_teams` string | Complex regexes, error-prone team names, hard to maintain | Use explicit routes or incident orchestration |
| No incident coordinator | Multiple teams take uncoordinated actions | Assign a coordinator when crossing multi-team thresholds |
| Closing incident when component alert resolves | Backlogs or application impact persist | Require service owners to confirm recovery |

## 11. Test Routing for Multi-Owner Services

Before deploying, test at least these scenarios:

1. A production database alert with `owner_team=data-platform` goes to Data Platform's on-call schedule.
2. A production checkout alert goes to Payments even when it carries a database-dependency annotation.
3. A staging identity alert does not go to production on-call.
4. An alert missing an owner goes to fallback and is logged for metadata remediation.
5. A shared-dependency alert with `notify_scope=shared_dependency` and appropriate severity goes to incident coordination.
6. A warning-level shared-dependency alert does not automatically page every team.
7. Two regions failing for the same service stay scoped separately if actions differ.
8. A new alert with a valid owner is not unexpectedly caught by the default route.
9. No unintended loops or fan-out occur when using `continue`.
10. Escalation triggers when the primary owner does not acknowledge.

You can use `amtool check-config` to validate the Alertmanager config and `amtool config routes test` to test sample labels against the route tree. Tool syntax and capabilities vary by version; use the exact version deployed. Beyond static checks, send test alerts to test receivers to verify webhooks, schedules, content, and acknowledgement.

## 12. Operational Checklist

- [ ] Every shared component has one published primary owner.
- [ ] Every consuming service has its own owner and SLOs.
- [ ] A matrix exists for component owners, service owners, and supporting teams.
- [ ] `owner_team`, `service`, `environment`, and required scope labels are standardized.
- [ ] Supporting teams are not crammed into a multi-valued owner label.
- [ ] Component alerts route to the component owner.
- [ ] User-impact alerts route to the service owner.
- [ ] Correlation and incident coordination mechanisms exist when multiple services are impacted.
- [ ] The default receiver has an accountable recipient and handling workflow.
- [ ] Acknowledgement, escalation, and handoff are clearly defined.
- [ ] Routes, `continue`, fallbacks, and multi-team notifications have been tested.
- [ ] Recovery is confirmed on both the component and consuming services before closing an incident.

## 13. Self-Check Exercise

A shared message broker owned by Messaging Platform is experiencing rising consumer lag. Payments, Notifications, and Fulfillment all use the broker. Initially only the Payments consumer lags; 10 minutes later, Notifications also fails to deliver messages. The broker is still accepting new messages.

**Question 1:** Which team should an alert about broker partition health route to?

**Answer:** Messaging Platform, because that team owns the broker and can address partitions, broker capacity, or platform configuration.

**Question 2:** Which team should an alert about delayed payment transaction processing route to?

**Answer:** Payments, because this is impact on a service and SLO owned by Payments. Messaging Platform is invited to assist once evidence points to the broker.

**Question 3:** When Notifications is also affected, should all alerts be broadcast to every team?

**Answer:** No. Create or update a cross-team incident, keep each alert routed to its service owner, and invite affected owners via the dependency map. An incident commander coordinates shared updates.

**Question 4:** Once the broker is healthy again but Payments still has a transaction backlog, is the incident complete?

**Answer:** No. Payments needs to verify the backlog is drained, transactions are consistent, and SLIs have recovered. Shared component health does not fully represent the health of every consuming service.

## Key Takeaways

For shared services, separate component ownership from consuming-service impact ownership. Every alert gets one primary owner to take first responsibility; supporting teams are invited based on the dependency map and evidence. Route by owner, service, environment, and scope; use incident coordination for cross-team incidents; and keep fallbacks, acknowledgement, escalation, and handoff clear. Only close an incident when both the shared component and affected services have confirmed recovery.
