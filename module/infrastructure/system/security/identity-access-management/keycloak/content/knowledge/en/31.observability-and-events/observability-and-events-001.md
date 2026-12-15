# User Events and Admin Events

## Objectives and Scope

When a user reports that they cannot log in, you need to know which flow failed, in which realm/client, and what error Keycloak recorded. When permissions or configurations change unexpectedly, you need to know who performed the administrative operation, which resource was affected, and where the evidence remains. These two questions lead to two event groups: **user events** and **admin events**.

Events are an important observability source for an identity platform, but they are only useful when collected within the right scope, interpreted with the right semantics, and protected appropriately. A screen with no events does not prove there was no activity; an error event alone is not sufficient to conclude an attack is underway.

After this lesson, you can:

- Distinguish user events and admin events by activity type, rather than solely by who performed them.
- Read context for realm, client, user, actor, resource, and outcome.
- Distinguish event generation, event storage, and forwarding events to listeners/logs/SIEM.
- Configure and verify collection per realm.
- Query for investigations without confusing the actor with the affected target.
- Set retention limits, access permissions, and sensitive data handling.

This content opens the **Observability and Events** chapter, applicable to Keycloak as a centralized identity platform with users, roles, groups, OIDC/SAML, MFA, federation, and multiple tenants. Examples are independent of application language/framework, not tied to Java or Spring.

## 1. Distinguishing the Two Event Groups

### 1.1. User Events: Activity on the Identity Path

User events describe activities in identity/protocol flows, such as login, registration, logout, credential changes, IdP linking, or token handling. They are not limited to users clicking buttons in the UI.

Examples of technical names in the referenced release's event catalog include `LOGIN`, `LOGIN_ERROR`, `CODE_TO_TOKEN`, `REFRESH_TOKEN`, `REGISTER`, `UPDATE_CREDENTIAL`, and related error types. The specific catalog must follow the release; see [Keycloak EventType](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/events/EventType.html).

A client performing a protocol task can also generate events in this group. Do not infer from the name “user events” that every record has an identified end user or is an interactive browser action.

### 1.2. Admin Events: Administrative Operations on Resources

Admin events help track administrative operations, such as creating a client, modifying a user, changing realm configuration, or changing role mappings. The Admin Console calls the server-side administrative interface; automation or management tools can also perform similar operations via the API.

Modeled operation types include `CREATE`, `UPDATE`, `DELETE`, and `ACTION`; see [Keycloak OperationType](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/events/admin/OperationType.html). You must also read the resource type and resource path to understand the specific operation.

Do not equate an admin event with “a human administrator”. The actor can be a service account or a principal used by automation. Logging into the Admin Console and modifying resources after logging in are different activities.

### 1.3. Comparison Table

| Criterion | User events | Admin events |
|---|---|---|
| Main question | Which identity/protocol flow occurred? | Who performed which administrative operation on which resource? |
| Commonly used classification fields | Event type and error | Operation type, resource type/path, and error |
| Important context | Realm, client, user/session when present | Target realm, actor auth details, target resource |
| Investigation scenarios | Login failure, token/refresh failure, credential or link changes | Client modified, admin permissions changed, account affected |
| Common pitfalls | One flow can generate multiple event types | The actor is not the user being modified in the resource path |
| General limitations | Only knows what is generated and collected | Not a before/after snapshot of every resource by default |

Choose the source based on the action that needs to be proven. An administrator changing their own credential may go through the account flow; automation modifying a user can generate an admin event. A person's role does not by itself determine the event group.

## 2. An Event Being Generated Does Not Mean It Was Retained

### 2.1. Three Layers That Must Be Verified Separately

```mermaid
flowchart LR
    A[Activity processed by Keycloak] --> E[Event generated]
    E --> S[Stored per event store configuration]
    E --> L[Processed by listener per configuration]
    S --> Q[Console or query API]
    L --> C[Logs or integration outputs]
    C --> I[Collector and central store]
```

The diagram illustrates roles, not a guarantee of transaction ordering or delivery guarantees for every provider.

Check separately:

1. Does the action generate the expected event type in this release/flow?
2. Does the configuration store that type for later querying?
3. Does the listener/forwarding path process and deliver the record to the destination?

A record appearing in logs does not prove it is in the database event store. Conversely, finding it in the Admin Console does not prove the SIEM received it.

### 2.2. Missing Records Have Many Causes

Possibilities include:

- The action never reached Keycloak, having been rejected earlier by a proxy or external system.
- Looking at the wrong realm, time window, or event type.
- The event type is not in the saved set.
- Storage was not enabled, or was enabled after the incident occurred.
- The record expired, was deleted, or was not forwarded successfully.
- The listener, log level, parser, or pipeline does not cover the path under investigation.

Therefore, an accurate answer is usually “not found in the checked sources,” along with scope and limitations, rather than “that activity did not happen.”

### 2.3. Events, Technical Logs, and Metrics Complement Each Other

| Source | What it helps answer |
|---|---|
| User/admin events | Identity or administrative activity with context |
| Server logs | Runtime, configuration, dependency errors, or diagnostic info |
| HTTP access log/proxy log | Where requests went, communication status, and transport path |
| Metrics | Rates, trends, latency, or aggregated state |
| Application/IdP/LDAP audit | What happened in systems external to Keycloak |

For example, `LOGIN_ERROR` helps identify the error category, while dependency logs can explain an LDAP connection failure. Metrics show errors rising across multiple clients; proxy logs can show that some requests never even reached Keycloak.

Do not turn on verbose logging for everything as a substitute for audit design. Keep each source aligned with its intended purpose and limit sensitive data.

## 3. Reading a User Event

### 3.1. Fields to Identify

The [EventRepresentation](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/representations/idm/EventRepresentation.html) model has fields such as `id`, `time`, `type`, `realmId`, `clientId`, `userId`, `sessionId`, `ipAddress`, `error`, and `details`. Which fields are present and their actual contents depend on the event/release/export source.

| Field group | How to use during investigation |
|---|---|
| `time` | Determine timestamp per source format, normalize timezone when correlating |
| `type`, `error` | Distinguish activity type and recorded error code |
| `realmId` | Bound identity scope; distinguish ID from display name |
| `clientId` | Find related application/protocol, verify source identifier semantics |
| `userId`, `sessionId` | Link activity when data is present |
| `ipAddress` | Connection context as recognized by the system |
| `details` | Additional info per event type; parsers must tolerate missing/new fields |

Do not force every event to have a user ID or session ID. A failure before an account is identified may lack identifiers that a successful login has.

### 3.2. Illustrative Example

The following JSON is a simplified sample with synthetic data, not a mandatory schema for every event:

```json
{
  "id": "event-user-example-01",
  "time": 1795996800000,
  "type": "LOGIN_ERROR",
  "realmId": "realm-sales-example",
  "clientId": "learning-portal",
  "ipAddress": "192.0.2.24",
  "error": "invalid_user_credentials",
  "details": {
    "auth_method": "openid-connect",
    "auth_type": "code"
  }
}
```

From the example, we can state that Keycloak recorded a login error for the stated client/context. We cannot yet conclude:

- Which specific account was compromised.
- Who the sender is from the IP address alone.
- That a single attempt is an attack.
- Whether the application API subsequently allowed or denied a business operation.

Error codes must be read together with the event type, flow, and related sources. Do not turn a string in `details` into verified proof of the sender's identity.

### 3.3. One Session Does Not Equal One Event

An OIDC flow may include login, exchanging an authorization code for tokens, refresh, and logout. Broker/MFA flows add extra steps depending on configuration. Do not use total event count as total user count or session count without defining the counting method.

Similarly, a successful login does not by itself prove every authorization request at the API succeeded. Events on the authentication path and business audits in the application have different scopes.

## 4. Reading an Admin Event: Actor and Target

### 4.1. Separating Both Sides of the Operation

The [AdminEventRepresentation](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/representations/idm/AdminEventRepresentation.html) model includes time, realm, `authDetails`, operation type, resource type/path, representation, and error when present.

Two questions must be kept separate:

```text
Actor: who or which principal authenticated to perform the operation?
Target: which resource in which realm was affected?
```

`authDetails.userId` is not by default the user being modified. `resourcePath` may indicate the target resource, including identifiers rather than display names. The actor's realm context must also be distinguished from the target realm, especially when administering from another realm.

### 4.2. Illustrative Example

```json
{
  "id": "event-admin-example-01",
  "time": 1795996860000,
  "realmId": "realm-sales-example",
  "authDetails": {
    "realmId": "realm-admin-example",
    "clientId": "admin-client-reference",
    "userId": "principal-automation-example",
    "ipAddress": "192.0.2.80"
  },
  "operationType": "UPDATE",
  "resourceType": "USER",
  "resourcePath": "users/user-target-example"
}
```

This is synthetic data to illustrate structure. The actor is the principal recorded in auth details; the user at the end of the resource path is the affected target. To know which account or client those identifiers correspond to, look up the right realm/authoritative source at the relevant time.

A record without representation does not reveal every attribute that changed. If investigating role grants, look at the right resource path/type and related operations, not just a single `UPDATE` event on the user to infer all permission changes.

### 4.3. One UI Action Can Trigger Multiple Calls

The Admin Console may call multiple endpoints to complete one task. Automation can also retry or perform multiple steps. Therefore, counting a group of admin events does not automatically yield the number of human button clicks.

Also do not assume admin events are an access log of every GET request or of every operation blocked before reaching the audit layer. Verify critical endpoints/operations in the release in use if investigative requirements need that coverage.

If a single account is shared among multiple operators, audits recording only that principal make individual attribution difficult. Designing individual identities and service accounts with clear owners makes evidence more meaningful.

## 5. Enabling Event Storage per Realm

### 5.1. Configuring User Events

In the referenced release's UI, go to **Realm settings → Events → User events settings**, enable **Save events**, select the types to save, and set **Expiration**. Then view/filter on the **Events** page. Admin events configuration is in a separate tab and must be enabled separately; see [Server Administration Guide: Auditing](https://www.keycloak.org/docs/latest/server_admin/index.html#configuring-auditing-to-track-events).

UI names/locations may change across releases. The goal is to confirm three settings: whether storage is enabled, which types are saved, and how long they are kept.

Choose the event set from observability requirements:

| Need | Activity groups to verify |
|---|---|
| Login investigation | Login success/failure and client/flow context |
| Token operations | Code exchange, refresh, and related errors if needed |
| Account security | Credentials, recovery, and identity linking |
| Federation | Broker/federation steps actually in use |
| Protocol-specific tasks | Event types of enabled features |

The saved set must be sufficient for committed questions while estimating volume. Saving only errors loses success context before/after a failure sequence.

### 5.2. Configuring Admin Events and Representation

Enabling admin event storage preserves administrative operation metadata. The **Include representation** option adds JSON documents related to the admin call per supported mechanism; it can significantly increase stored data. See [Auditing admin events](https://www.keycloak.org/docs/latest/server_admin/index.html#_auditing_admin_events).

Deciding to enable representation must weigh investigative needs, sensitivity, size limits, and retention. Do not assume every field already masks secrets, especially with custom data or extensions.

Representation is also not a complete before/after diff log. It may reflect the payload or a representation related to the operation; reconstructing configuration history requires understanding endpoints and combining appropriate configuration version sources.

### 5.3. Checking Every Realm That Needs Coverage

With multiple realms, configuring one realm does not prove the entire platform is audited identically. Maintain an inventory of realms, owners, event sets, and retention.

If multiple tenants share one realm, permissions to view audit data must reflect tenant boundaries. A dashboard filter does not replace access control at the API/data store. Do not grant full-realm read access just because recipients are instructed to enter only their tenant filter.

### 5.4. Late Enablement Cannot Record the Past

Enabling Save events after an incident does not retroactively create records for prior unsaved events. Evidence may still exist in logs, IdPs, proxies, or applications, but those are separate sources to search.

After changing configuration, generate test activity and verify end-to-end. Do not wait for a real incident to discover the saved types set is missing a type needed for investigation.

## 6. Listeners and Log Paths Need Separate Configuration

### 6.1. Save Events Does Not Equal Enabling Every Output

Listeners receive events to act upon according to configuration. The log path is also governed by log levels of the listener, category, and handler. The [Configuring logging](https://www.keycloak.org/server/logging) documentation describes configuring these levels and outputs.

Therefore, when wanting to observe successful logins in logs, verify the corresponding listener and relevant filter levels. Enabling database storage alone or raising the root log level alone does not prove all required records will reach the collector.

Do not use changing a log level as proof that the audit database changed as well.

### 6.2. A Delivery Chain Must Be Measured

For a centralized pipeline, you need to know:

```text
Emission source and how instance/realm are identified
Forwarding path and format
Event time and ingest time timestamps
Error handling, retries, and duplicate data if any
Behavior when destination is unavailable
Buffer/retention limits at each hop
Permissions and encryption in transit/at destination
```

Do not automatically assign exactly-once guarantees to every listener or to log scraping. Confidence levels must be based on the actual implementation mechanism and failure tests.

If collecting the same event from both the database API and logs, avoid double counting. Use the event ID when the source provides it and it is appropriate, along with environment/source identifiers; matching only timestamp and user ID can wrongly merge distinct legitimate activities.

### 6.3. Monitor Pipeline Health Too

A dashboard with no events may be missing data. Monitor ingest latency, parser errors, backlog, collector health, and collection configuration changes.

You can use an appropriate periodic verification activity to confirm the path from source to store remains open. This is an observability path check; do not create real accounts/tokens and abandon them or send unintended notifications just to generate traffic.

## 7. Querying via Console or Admin REST API

### 7.1. Filter Narrowly First, Expand When Needed

Start with realm, time window, event type, and known identifiers. Keep timezones consistent across investigators, servers, and the SIEM.

The Admin REST API provides endpoints to query user/admin events with filtering and pagination; refer to [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html). Read example using synthetic data:

```http
GET /admin/realms/sales-example/events?type=LOGIN_ERROR&first=0&max=100
Authorization: Bearer <token-with-appropriate-permissions>
```

```http
GET /admin/realms/sales-example/admin-events?operationTypes=UPDATE&first=0&max=100
Authorization: Bearer <token-with-appropriate-permissions>
```

The path uses the realm name per the API, while event data may contain the realm ID. Verify time parameters, name encoding, and filter identifier semantics for the API version in use. Do not copy real access tokens into reports or shared histories.

### 7.2. Pagination Does Not Guarantee Complete Export

If the source continues receiving new events while querying by offset, data can shift between pages depending on ordering and window. A full page of 100 rows does not prove there are only 100 events.

When building a collector, you need an appropriate window re-read strategy, duplicate handling, and gap detection per API capabilities. Test burst, expiration, and read error cases. Do not promise zero lost events just because `first` and `max` were used.

For an incident investigation, record both the query criteria and extraction timestamp. That way others can understand what was checked and what was not.

### 7.3. Actor Filters Differ from Target Filters

When asking “which automation modified user U”, search by target/resource path and then read the actor. If you only filter auth user by U, you are asking about actions performed by U, which may miss the operation that modified U.

Similarly, administrative activity from another realm needs to be correlated against auth context and target realm. Do not search only the target realm's login source and conclude the actor did not authenticate.

## 8. Using Events to Detect Issues on Solid Evidence

### 8.1. Rising Login Errors Do Not Have a Single Cause

Possibilities include user typos, misconfigured clients, flow changes, expired external credentials, LDAP/IdP outages, or suspicious automated activity.

Analyze by realm, client, error type, time range, and related infrastructure sources. One IP may be a shared proxy/NAT; multiple IPs may belong to the same campaign. Do not use IP alone to attribute responsibility to a human individual.

When Keycloak is behind a proxy, IP reliability also depends on detection configuration and header origin. The [Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy) documentation outlines the trust conditions to consider. Do not accept client-supplied headers as trusted origin evidence if the deployment path does not guarantee it.

### 8.2. Define Counting Formulas Correctly

An illustrative ratio:

```text
Observed LOGIN_ERROR ratio
= Number of LOGIN_ERROR events
  / (Number of LOGIN events + Number of LOGIN_ERROR events)
```

This is only a ratio over two collected event types within the same scope, not by default the ratio of all real authentications or all affected users. If one type is missing, the saved set changes, or the parser changes, before/after comparisons can be invalid.

Set thresholds based on baseline, traffic volume, and client criticality. A low-traffic client can have a high error ratio from just a few events; a large client can have many errors yet a low ratio.

### 8.3. Notable Administrative Changes

Depending on the operating model, you may prioritize watching:

- Changes to admin permissions, critical roles/groups, or policies.
- Changes to clients, redirect URIs, mappers, or IdP trust.
- Changes to MFA flows or authentication configuration.
- Modifications affecting many accounts in a short time.
- Changes to collection configuration or deletion of audit data.

This list is an analysis target. Map it to actual operations/resources/events of the release and test representative scenarios. Do not invent an event name for each business behavior and assume Keycloak emits that exact name automatically.

## 9. Protecting Event Data and Evidence

### 9.1. Metadata Can Still Be Sensitive

Events may contain usernames, user IDs, IP addresses, clients, resource paths, protocol details, or representation data. Pseudonymized identifiers can still help link individual activity; do not treat all metadata as public data.

Store only the fields needed for defined objectives. When normalizing into a central store, apply appropriate filtering/data minimization and protect raw records if retention is genuinely required.

Do not store passwords, OTPs, authorization codes, access/refresh tokens, or private keys in analysis tables. Custom components and new parsers must be checked to ensure secrets are not placed into `details` or representation.

### 9.2. Separate View, Configuration, and Delete Permissions

People who need to investigate do not necessarily need permission to change the collection set or delete history. Design least-privilege permissions per the mechanisms of the release and data store.

Clear user events/Clear admin events functions are deletion operations, not UI refreshes. In production environments, they must follow retention policies and assigned permissions, with an appropriate evidence source for sensitive changes.

An event table within the same administrative system does not automatically become a tamper/delete-resistant store. If evidentiary requirements demand independence, design appropriate architecture and permissions in an external store, then verify the forwarding path.

### 9.3. Retention Is Both an Operational and Data Decision

Retention must cover committed investigation windows and align with organizational policy. At the same time, account for volume, growth, index/query cost, and the source's cleanup capability.

The database event store, log files, and SIEM may have different retention periods. Document clearly which source is used when an incident exceeds Keycloak's retention window.

Do not keep every representation indefinitely just because you can. Also do not delete early at the source before confirming the central destination has received data per stated objectives.

## 10. Investigation Example Connecting User Events and Admin Events

At 09:10, a tenant reports many users cannot log into the portal. Earlier at 09:00, an automation run updated client configuration.

Analysis procedure:

1. Identify the realm/client, time window, and affected flow.
2. Search error user events before/after 09:00; group by type/error, avoiding disclosure of personal data outside scope.
3. Check other clients to see whether errors are isolated to the portal or broader.
4. Search admin events related to the client/flow in that window.
5. Read auth details to identify the automation principal; read target to identify the modified resource.
6. Cross-check permitted configuration revisions/payloads, dependency logs, and deployment reports.
7. Verify the hypothesis with an appropriate test flow; do not conclude causality solely from temporal proximity.
8. After fixing, verify valid logins succeed and invalid requests are still rejected.

If the admin event has no representation, metadata may still point to the actor and resource. Knowing before/after values requires configuration sources or additional evidence. Do not infer a full payload from a single `UPDATE` event.

A good report separates: what was observed, hypotheses, confirming evidence, and remaining data gaps.

## 11. Collection Verification Lab

Use a prepared test realm and test accounts in an appropriate environment. Do not use production accounts or create actions with unintended impact.

### 11.1. Preparation

- Record the release, realm, and current storage/listener configuration.
- Select the user events set to test and environment-appropriate retention.
- Enable admin events; decide on representation based on test sensitivity.
- Identify authorized viewers and paths to logs/central store if present.
- Record timestamps and timezone as reference benchmarks.

### 11.2. Generating Small Scenarios

| Scenario | What to observe |
|---|---|
| Successful/failed login with test account | Type, client, user when present, and appropriate error |
| Refresh/logout per supported flow | Corresponding event if selected and generated |
| A harmless admin operation on a test object | Operation, resource, and actor/target properly separated |
| Automation performing a test operation | Service principal properly identified |
| User without audit view permission attempts access | Denied per policy |
| Forwarding to central store if present | Received accurately, with time/source and duplicate control |

Do not demand every scenario produce exactly one event. Record actual results, record counts, and observation limits.

### 11.3. Completion Criteria

The lab passes when you can confirm:

1. Expected event types are generated and stored/delivered to required sources.
2. Querying the right realm and time returns the test activity.
3. Actor and target are read accurately.
4. No secrets appear in shared data.
5. Unauthorized roles cannot read out-of-scope audits.
6. Retention and data gaps are clearly documented.

For operating systems, continue re-verifying after changing releases, flows, listeners, parsers, or collection architecture. An existing audit configuration does not by itself prove evidence still travels from identity activity to where investigators can use it.