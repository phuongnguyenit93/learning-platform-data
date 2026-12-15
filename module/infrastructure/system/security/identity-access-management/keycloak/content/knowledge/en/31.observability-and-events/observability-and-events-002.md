# Configuring Event Types, Retention, and Detailed Data

Events in Keycloak help answer questions such as: who failed to log in, which client is encountering errors, which account recently changed credentials, and which administrator modified authorization configuration. For answers to be reliable, you must proactively configure **which events to collect**, **where and how long to store them**, and **which detailed data to keep**.

Enabling every event type and all detailed data does not automatically create a good audit system. It can cause rapid database growth, spread personal data across multiple places, and create too much noisy signal that is hard to use. Conversely, collecting too little can leave operations teams without enough evidence to investigate an account incident or permission change.

This lesson presents how to design event configuration for a Keycloak instance shared across multiple applications and tenants, independent of the programming technologies of those applications.

## 1. Distinguishing Observability Sources

### 1.1. User Events and Admin Events

**User events** reflect activities in the authentication and account lifecycle, including user-driven actions and some client-executed flows. Depending on the version and flows used, they may include login, login errors, logout, registration, credential updates, or token-related operations.

**Admin events** reflect administrative operations passing through supported management paths, such as creating a client, editing a realm, modifying a user, or deleting a resource. The administrative actor may be a human operator or an automation client with administrative permissions.

These two groups have different configurations and purposes. Do not use user events to infer complete configuration change history, nor use admin events to replace full authentication history.

| Group | Example questions | Data typically needed |
|---|---|---|
| User events | Why can't the user log in? | Timestamp, realm, event type, outcome/error, client, user identifier if determined |
| User events | Which client is hitting token flow errors? | Event type, client, error, frequency, and appropriate details |
| Admin events | Who modified a role or client? | Timestamp, admin actor, operation, resource type, resource path, and error if any |
| Admin events | What did the submitted change contain? | Representation data if enabled and present in the event |

Event type names and field contents depend on the specific version, features, and flows. Verify with real events generated on the deployment in use.

### 1.2. Events Differ from Logs, Metrics, and Proxy Access Data

- **Events** serve to track business or administrative actions emitted by Keycloak.
- **Logs** additionally reflect technical errors, startup, database connections, external dependencies, and diagnostics.
- **Metrics** represent counts, latencies, resources, and aggregated indicators per enabled capabilities.
- **Proxy or load balancer logs** show network requests at the layer in front of Keycloak.

An attack blocked by a proxy may not generate a user event in Keycloak. An error before the authentication flow identifies an account may lack a user ID. An application API call using an already-issued token does not necessarily return to Keycloak to create a new event.

Therefore, do not describe Keycloak events as a complete record of every action occurring across the entire system.

## 2. Understanding Event Paths

A useful conceptual model:

```text
Authentication or administrative activity
                 │
                 ▼
       Keycloak generates event
                 │
        ┌────────┴─────────┐
        ▼                  ▼
Internal event store    Configured event listener
        │                  │
        ▼                  ▼
Admin lookup          Logs or other ingestion systems
                           │
                           ▼
                    Analytics/SIEM pipeline
```

These branches have separate operating conditions and reliability. Internal event storage configuration and listener configuration are not the same switch. The list of event types saved internally must not be assumed to be the filter for every listener or external collection system.

For instance, reducing event types saved in the database will not necessarily reduce log volume from a listener emitting them. Conversely, seeing an event in logs does not prove it can be queried in the internal event store.

Verify each branch empirically:

1. Does the test activity generate an event?
2. Is the event stored internally per policy?
3. Which listener receives it and where does it output?
4. Does the pipeline receive everything, assign the right realm, and preserve the right fields?
5. Under what policy is data deleted at each location?

For custom listeners or event stores, read that component's operational contract: failure behavior, retries, deduplication, queue limits, and impact on request processing. Do not assume every component provides exactly-once delivery or has zero impact on login flows.

## 3. Selecting Event Types Based on Questions to Answer

### 3.1. Start from Use Cases

A collection policy can begin with the following table:

| Need | Event group to evaluate | Impact to consider |
|---|---|---|
| Brute-force / credential guessing detection | Login failures and related states | High volume during attacks, may contain entered usernames |
| Unusual login investigation | Successful logins with appropriate context | High volume and involves personal data |
| Account lifecycle tracking | Registration, credential updates, supported verification or recovery actions | Not all change types share the same event name |
| Client and token tracking | Client activity, code exchange, refresh per active flows | Can generate very high volume for clients with frequent refreshes |
| Configuration and permission auditing | Admin events for administrative operations | Must protect detailed data and access permissions |
| Session/logout diagnostics | Logout events and related session flows | Does not replace token checks at applications |

Names like `LOGIN`, `LOGIN_ERROR`, or `LOGOUT` are examples of event types you may encounter. The actual list must come from the deployed version and be verified against active flows; do not copy a list from another environment and treat it as complete.

### 3.2. Error Events and Success Events Complement Each Other

Saving only errors reduces storage volume but loses critical context. For example, many failed logins followed by one success from an unusual source can be more notable than an isolated series of errors.

Saving only successes loses the ability to analyze guessing attempts and why users experience disruptions. A sound policy usually keeps both sides for critical flows, then controls volume through retention periods, tiering, and data selection.

Do not automatically treat an error code as proof an account is under attack. User typos, misconfigured clients, and external IdP changes can produce similar symptoms. Combine events with context and other data.

### 3.3. Notes on Machine-to-Machine Flows

Automated clients can generate different events than browser-based user flows. If you only test with a user account, collection policies may miss all failures in automated services.

Generate representative activity for each client pattern in use: obtaining tokens via allowed grant types, client authentication failures, and refreshes if applicable. Record the observed event types rather than assuming all activities carry ordinary login types.

## 4. Configuring User Event Storage

Control names and locations in the admin UI may vary by version. Procedurally, execute and verify the following decisions for each realm:

1. Enable or disable internal user event storage.
2. Select event types to save.
3. Set retention expiration if supported by the storage mechanism and required by policy.
4. Configure necessary event listeners.
5. Save changes, read back the configuration, and generate test events.

When using the admin UI or Admin REST API, the executing account needs sufficient permissions for the assigned scope. Do not grant platform-wide admin rights just so a tool can read events in one realm if narrower permissions are possible.

### 4.1. Do Not Infer State from a Single Switch

Several reasons why events might not appear:

- Internal storage is not enabled.
- The test event type is not in the saved list.
- Looking at the wrong realm, time filter, or client/user filter.
- Retention expiration is shorter than the queried time range.
- Activity never reached the point where the expected event is emitted.
- The event store or extension has an error.
- The querying account lacks appropriate permissions.

Check these conditions one by one before expanding collection across all data. Increasing verbosity will not fix querying the wrong realm.

### 4.2. Document Filter Scope

Internal configuration documentation should clearly state:

```text
Event type list A:
  applies to internal user event storage of realm X.

Listener B:
  has its own filter and routing verified in pipeline B.

Admin events:
  use separate administrative configuration, not inferred from list A.
```

This description helps prevent operators from disabling an event type in the internal store and mistakenly assuming it disappeared from logs or the SIEM.

## 5. Configuring Admin Events and Representation

### 5.1. Administrative Records Need Sufficient Context

An admin event typically helps identify the operation, resource, timestamp, and administrative actor context. For example, an event may indicate an update operation occurred on a client or user in the realm.

However, an operation record is not necessarily a full diff between before and after states, nor does it guarantee containing every effective value after defaults or processing. To know exactly how configuration changed, you may need to combine:

- Recorded representation if enabled and available.
- Externally managed configuration versions.
- Approved change records.
- Inspecting current state and related audit data.

Do not interpret “there is an admin event” as “there is a full before-and-after snapshot of the resource.”

### 5.2. Meaning and Risks of Include Representation

Depending on the version, the UI has an option similar to **Include Representation** to attach data representations associated with the admin operation. This can be a useful evidence source, but it also expands the scope of stored sensitive data.

Representations may contain user profiles, internal attributes, client configuration details, or other data depending on the operation. Some values may be masked, omitted, or absent from the event; do not treat that as a universal guarantee that all secrets are always stripped.

Before enabling in production:

1. Generate representative operations in a test environment using synthetic data.
2. Inspect exactly which fields appear in the internal store and each export destination.
3. Evaluate personal information, sensitive attributes, and configuration data.
4. Define read permissions, retention periods, and where data needs to be stripped or masked.
5. Accept the decision based on specific audit needs.

Do not enter real secrets into a test case just to see whether they get logged. Use marked synthetic values and inspect within a controlled environment.

### 5.3. Additional Collection During Investigation Windows

If temporarily enabling detailed data, record the realm, start/end times, responsible owner, and storage destination. Once the window ends, confirm configuration has been reverted and collected data is managed per policy.

If the toggle applies broadly to a realm's admin events, do not describe it as a fine-grained per-field filter. When the product does not offer the desired filtering granularity, evaluate data minimization at the source, export destination, or appropriate management layer, while acknowledging which steps already held the data.

## 6. Designing Retention Periods

### 6.1. Choosing Retention from Investigative Needs and Data Responsibility

Retention periods need to balance:

- Typical incident detection timeframes.
- User support and change reconciliation needs.
- Applicable audit or contractual requirements.
- Data sensitivity levels.
- Volume, cost, and database impact.
- Data deletion capabilities and personal data protection policies.

Do not adopt a popular Internet number as the default policy for every realm. Test realms, customer realms, and admin realms may have different needs.

An illustrative model:

| Tier | Purpose | Example retention |
|---|---|---:|
| Internal event store | Operational lookup near time of occurrence | 14 days |
| Central analytics system | Search and incident correlation | 90 days |
| Protected archive store | Serving defined audit requirements | Per organizational policy |

This is a design example, not a Keycloak default or mandatory requirement.

### 6.2. Verify Expiration Units and Scope

If a configuration field accepts seconds, 14 days corresponds to:

```text
14 × 24 × 60 × 60 = 1,209,600 seconds
```

Do not enter day values into a field expecting seconds. Also do not guess the meaning of an empty value or `0`: confirm against the version and storage mechanism in use before applying.

Check how expiration policy actually applies to user events and admin events, especially if using a custom event store. Do not assume one expiration field automatically controls all event groups and all external storage destinations.

### 6.3. Logical Expiration Differs from Instant Deletion

Data cleanup mechanisms may run periodically and depend on implementation. An expiration boundary does not necessarily mean every overdue record is deleted at that exact second.

In a test environment, verify:

- Events remain queryable before expiring.
- After expiration and a reasonable cleanup interval per the operating mechanism, records are handled per policy.
- Cleanup does not cause abnormal load or prolonged errors.
- Log/SIEM/archive destinations have their own active policies.

If deletion within a specific timeframe must be guaranteed, measure and operate a process meeting that interval; do not rely solely on UI labels.

### 6.4. Backups and Exports Are Also Part of the Data Lifecycle

Deleting events from a live store does not automatically remove them from database backups, forwarded logs, exported files, or investigation reports. Retention policies must account for these copies.

When restoring a database, old events may reappear depending on backup contents. Recovery procedures must reapply retention policies and access controls, while avoiding interpreting restored historical data as newly occurred activity.

## 7. Estimating Volume Before Broad Enablement

A simple estimate for the event store:

```text
Raw volume ≈ events per day
           × average bytes per event
           × retention days
```

For example, 500,000 events/day, averaging 800 bytes, retained for 14 days:

```text
500,000 × 800 × 14 = 5,600,000,000 bytes of raw data
```

This figure does not yet include indexes, database overhead, replication, transaction logs, and backups. Representations can significantly alter size depending on resource type.

Measure actual distribution by event type and realm. A small number of admin events with large representations can consume substantial space. A login attack can cause user event generation rates to spike sharply compared to normal days.

Monitor at a minimum data growth rate, free space, write/query latency, cleanup jobs, and pipeline lag. Do not use random sampling for mandatory audit evidence and still claim a complete history exists.

## 8. Detailed Data: How Useful and How Sensitive?

### 8.1. Some Fields Require Careful Interpretation

| Field/context | Operational value | Limitations or risks |
|---|---|---|
| Timestamp | Reconstructing activity sequence | Requires clock sync and explicit timezone display |
| Realm | Partitioning investigations and tenants | Display name may change; need consistent identifier in pipeline |
| User ID | Attributing activity to an account | May be missing when authentication has not identified the user |
| Client ID | Analyzing affected application | Does not always equate to a specific user or specific host |
| IP address | Identifying source and access patterns | May pass through proxy/NAT, involves personal data and trusted header config |
| Error/details | Diagnosing root cause | May contain input data or values needing access restriction |
| Resource path | Identifying admin resource | May expose internal identifiers and resource relationships |
| Representation | Understanding data tied to admin operation | Not a full diff; may contain sensitive information |

An IP address is not proof identifying an individual. If Keycloak is behind a proxy, configure and test how source addresses are received from trusted proxies; accepting arbitrary headers from the Internet can corrupt investigation data.

### 8.2. Minimize Data at Each Destination

Not every team needs the same level of detail. An operations dashboard may only need error counts per realm/client; an authorized investigation team needs to look up detailed records.

Appropriate measures may include:

- Emitting only genuinely needed fields into each pipeline.
- Masking or replacing identifiers with values suited for analysis purposes.
- Limiting raw payload storage in error management systems.
- Encrypting data in transit and at rest per the receiving system's model.
- Applying separate read, export, and delete permissions where needed.
- Auditing access to sensitive audit data.

Hashed or substituted identifiers may still be linkable back to a person depending on implementation and auxiliary data. Do not call such data completely anonymous simply because plaintext emails are no longer present.

### 8.3. Keep Secrets Out of Logs and Evidence

Do not intentionally log passwords, OTPs, access tokens, refresh tokens, client secrets, private keys, or still-valid action links. Beyond Keycloak configuration, check proxies, collectors, and support tools to prevent them from recording sensitive requests/responses.

When saving evidence is needed, use redacted excerpts and reference the original in a store with appropriate access controls. Redacting data in a reporting UI does not delete the value stored at the source.

## 9. Example Event Policy for a Realm

The following template is an organization-defined policy document, not a configuration file that can be imported directly into Keycloak:

```yaml
event_policy:
  realm_reference: workforce
  owner: identity-operations
  user_events:
    internal_storage: enabled
    selection_basis:
      - login-success-and-failure
      - credential-lifecycle
      - critical-client-token-operations
    retention_days: 14
  admin_events:
    internal_storage: enabled
    representation: disabled-by-default
    temporary_detail_requires:
      - defined-purpose
      - named-owner
      - end-time
      - sensitive-data-review
  external_pipeline:
    destination_reference: approved-security-pipeline
    filtering_policy_reference: iam-events-filter-policy
    retention_policy_reference: security-retention-policy
  access:
    detailed_readers: approved-investigators
    aggregate_readers: service-operations
  verification:
    - generate-representative-events
    - confirm-internal-and-external-delivery
    - inspect-sensitive-fields-with-synthetic-data
    - verify-expiration-and-cleanup
```

To implement this policy, map conceptual groups to actual event names and configuration fields of the Keycloak version. Keep policy and implementation evidence reconcilable, avoiding situations where documentation states 14 days while effective configuration differs.

## 10. Post-Configuration Verification Procedure

### Step 1: Read Back Effective Configuration

Check the right realm, user/admin event storage state, saved type list, expiration, and listeners. If using automation, verify the read-back result rather than relying solely on an update operation's success code.

### Step 2: Generate Representative Synthetic Events

In an appropriate environment, generate:

- Successful and failed logins using a test account.
- A selected credential lifecycle operation.
- A valid operation and an error from a representative client.
- An administrative change on a test resource.
- A change with representation using synthetic data if this option must be tested.

Do not make dangerous permission changes or brute-force production accounts just to test the pipeline.

### Step 3: Reconcile Every Destination

Record timestamps and test identifiers, then locate the events in the internal store, logs, and central destination per configured scope. Verify correct realm, client, type, error, and key fields.

One action can emit multiple events, and a pipeline can deliver duplicates. Do not assume “one operation equals one record” when designing reconciliation. Define the expected event set for each scenario and appropriate duplicate identification.

### Step 4: Check for Unintended Data

Search for synthetic data markers in representation and details. Also inspect log documents processed by collectors, as fields may be renamed, duplicated, or pushed to a secondary destination.

### Step 5: Test Retention and Access Permissions

Test expiration in a test environment with an appropriate duration, then restore standard configuration. Use an account with restricted permissions to prove out-of-scope users cannot read or export detailed data.

### Step 6: Test Failure States

In a controlled manner, test destination loss or collector errors to see where alerts appear, whether data is lost, whether retries/duplicates occur, and whether request processing is affected. Document limitations rather than assuming the pipeline always retains complete data.

## 11. Managing Multiple Realms and Tenants

Event configuration must be managed per relevant realm; do not assume settings in one realm automatically apply across all other realms. When creating a new realm, include event policy in provisioning and pre-production checks.

In a centralized pipeline:

- Keep sufficient realm and environment identifiers to prevent mixing data.
- Do not let a tenant administrator view another tenant's events outside assigned permissions.
- Monitor realms with zero data as a state requiring explanation, rather than assuming zero activity.
- Check for drift between standard policy and actual configuration.
- Track changes to event recording configuration using an appropriate audit source.

Audit data stored in the same environment fully controlled by administrators has limitations regarding independence. For high investigative requirements, evaluate a protected storage destination with independent permissions, along with pipeline health evidence. Do not claim logs are immutable merely because they reside on another server.

## 12. Common Configuration Mistakes

| Mistake | Consequence | How to check and fix |
|---|---|---|
| Enabling only a listener and assuming internal storage is on | Cannot look up via the event store | Check storage status and each destination separately |
| Treating internal storage list as a global filter | Logs/SIEM still receive unexpected data | Verify scope of each filter |
| Not saving enough event types for actual flows | Missing evidence for critical clients or MFA | Create test cases for each representative flow |
| Enabling representation without reviewing content | Personal data or sensitive configuration leaked | Test with synthetic data, narrow scope and read permissions |
| Entering wrong expiration units | Retained too short or too long | Confirm units and read back configuration |
| Setting expiration only in Keycloak | External copies persist longer than expected | Plan lifecycle for all destinations and copies |
| Not testing cleanup | Data grows continuously or expired records remain | Measure deletion behavior and monitor jobs |
| Relying on untrusted headers for source IP | Faulty investigation conclusions | Check proxy chain and accepted header sources |
| Deleting data during an incident without procedure | Loss of needed evidence | Coordinate preservation, retention, and access per investigation process |

A sound event configuration must be explainable by purpose and proven with controlled real generated data. When event types, retention periods, and detail levels are managed together, Keycloak provides useful operational and investigative signals without turning the event store into an unbounded repository of sensitive data.