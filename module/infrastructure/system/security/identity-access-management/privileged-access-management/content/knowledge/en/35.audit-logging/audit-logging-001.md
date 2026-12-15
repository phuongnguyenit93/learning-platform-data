# Privileged Login Logs

A log line stating “successful login with an administrative account” is not enough to answer who accessed a production server, whether they were authorized to access it, and whether the access went through the PAM system. The target account may be used by multiple people through centralized management; the source address seen by the server may only be the address of a jump host. Conversely, a successful authentication at the PAM portal does not prove that the user actually entered the target resource.

In privileged access management, login logs must help reconstruct the relationship between the originating identity, granted privilege, target account, and access outcome. This lesson explains how to identify events to log, design the data schema, correlate multiple sources, and operate the collection pipeline so that records are genuinely valuable during investigations or audits.

## 1. Objectives and Scope

After this lesson, learners will be able to:

- Distinguish between PAM portal login, target resource login, privilege granting, and privilege usage.
- Identify the data fields required to attribute a privileged login to an accountable identity.
- Design a correlation chain across access requests, authorization decisions, PAM sessions, and target sessions.
- Detect direct access, anomalous failure sequences, and log collection gaps.
- Verify log completeness using test scenarios with known outcomes in a test environment.

The primary scope covers authentication and session initiation events related to privileged accounts or privileged access paths: administrative accounts, service accounts, infrastructure accounts, and highly privileged machine identities. Command logging, session recording, configuration changes, and data access are separate evidence layers. Login logs can link to them, but cannot replace those layers.

## 2. Understanding “Privileged Login” Correctly

### 2.1. Privilege Exists in Resource Context

Do not select only accounts whose names contain `admin` or `root`. An account named `deploy-bot` may have the capability to deploy across an entire production cluster. A regular user may log in with a personal identity and then assume an administrative role for a limited time window.

Classification should be based on privilege catalogs and account–resource relationships, such as:

- Accounts with operating system administrative privileges on target hosts.
- Identities with administrative privileges on databases, network devices, or virtualization platforms.
- Roles with permissions to modify access policies or manage credentials.
- Service accounts with permissions to deploy, modify configuration, or read critical secrets.
- Emergency accounts used when normal access paths are unavailable.

The classification rationale and the version of the classification source should be stored. If an account's privileges change after the event, the investigative system still needs to know under what context the account was considered privileged at the time of login. A lookup against the current catalog does not automatically reflect past state accurately.

### 2.2. Four Easily Confused Milestones

| Milestone | What Can Be Asserted | What Cannot Yet Be Asserted |
| --- | --- | --- |
| Authentication at identity provider or PAM succeeded | An identity passed the recorded authentication step | That person entered the target host or received administrative privileges |
| Access request allowed | A policy or approver allowed an access scope | The connection was established successfully |
| Target login succeeded | The target log source confirmed a login according to its semantics | The user performed a specific administrative action |
| Privilege escalation or role assumption succeeded | An elevated privilege context was created or activated | All subsequent actions were valid or within the approved purpose |

A protocol may authenticate successfully yet fail to open a usable session due to configuration errors, connection limits, or another policy. Therefore, preserve the distinction between `authentication.succeeded` and `session.started` if the data source provides both.

## 3. Identity Model for Accountability

### 3.1. Initiating Identity Differs from Target Login Account

Suppose Lan logs in with a personal identity, is allowed to access server `app-prod-07`, and PAM uses account `ops-admin` to open the session. The target machine may only record `ops-admin` from the gateway address.

The chain that must be proven is:

```text
Lan's personal identity
    → allowed access request
    → connection session managed by PAM
    → ops-admin account on app-prod-07
    → authentication and session initiation outcome at target
```

Do not merge everything into a single `username` field. At minimum, distinguish:

- **Actor:** the identity initiating the action. For human users, this is typically a stable personal identifier in the identity system.
- **Target principal:** the account or role actually used on the target resource.
- **Broker:** the intermediary component establishing the connection or forwarding the request.
- **Target resource:** the resource receiving the connection, which should have an asset identifier in addition to a display name.

Every identifier must be accompanied by its issuing domain or system. Two accounts both named `admin` on two different devices are not automatically the same identity.

### 3.2. Machine Identities Must Also Be Attributed to Workloads

For automated tasks, the actor may be a workload or service account rather than a human. Logs should clearly indicate that this is a non-interactive identity, which workload uses it, and which system owns the workload.

For example, the `release-api` pipeline receives a short-lived credential and logs into a deployment host. Useful evidence includes the authenticated workload identity, run identifier, target account, and a reference to the credential issuance or authorization decision. The person who triggered the pipeline may be recorded as a separate attribute if verified by the system; do not automatically infer that person is the actor for every background login.

A self-reported workload name from an application does not have the same trustworthiness as a platform-authenticated identity. Store the source of the information so investigators understand the limits of the identity attribution.

### 3.3. Do Not Infer from IP Address and Time Alone

IP addresses are useful for investigation but are not unique human identifiers. NAT, VPNs, gateways, proxies, and shared hosts can all make multiple people appear under the same address.

Prefer correlation IDs generated and managed by trusted systems. If matching can only be done by time, address, and account, the result must be treated as a correlation candidate that may be mistaken, especially when multiple sessions occur concurrently.

## 4. Events to Collect

A minimum design needs visibility into successes, failures, and cases blocked before reaching the target.

| Event Group | Example in PAM | Investigative Value |
| --- | --- | --- |
| Authentication to access path | Login to admin portal, gateway, or bastion | Identify the identity and entry point |
| Access request and decision | Request to production host approved or denied | Reconcile login against allowed scope |
| Target authentication | Administrative account accepted or rejected by target | Prove outcome at the resource |
| Session open and close | Terminal or administrative interface session started, ended | Determine session lifespan and link evidence |
| Privilege escalation or role assumption | A session transitions into an elevated privilege context | Add privilege milestone when initial login lacks high privilege |
| Log pipeline health | Collector disconnected, queue full, source stopped sending | Distinguish no access from inability to observe access |

Not every system has a long-lived session. API access using machine identities may only have authentication or decision events per request. In that case, link via request ID or invocation identifier rather than inventing a synthetic session that does not exist in practice.

Logouts also do not always have a reliable record, such as when a machine shuts down abruptly or a connection drops. A status of `unknown` or `terminated_by_timeout` must remain distinct from a normal logout event backed by authoritative evidence.

## 5. Designing the Login Record

### 5.1. Key Field Groups

| Group | Suggested Fields | Meaning and Notes |
| --- | --- | --- |
| Event identification | `event_id`, `schema_version`, `source_event_id` | Distinguish records, track schema changes, and support deduplication |
| Source emitter | `source_system`, `source_instance`, `collector_id` | Know which system asserted the event and which collector received it |
| Timestamps | `event_time`, `observed_time`, `ingested_time` | Separate when the event occurred, when the collector saw it, and when the log store received it |
| Initiating identity | `actor_id`, `actor_type`, `identity_authority` | Distinguish human, service, and identity provider |
| Target account | `target_account_id`, `target_account_name`, `target_account_scope` | Identify the exact account on the right host, domain, or tenant |
| Target resource | `target_asset_id`, `target_name`, `environment` | Use stable identifiers alongside names to support operations |
| Connection source | `client_ip`, `peer_ip`, `gateway_id`, `access_path` | Distinguish the user's machine from the node connecting directly to the target |
| Event semantics | `event_type`, `outcome`, `reason_category` | Separate action type, outcome, and normalized reason |
| Correlation | `access_request_id`, `pam_session_id`, `target_session_id` | Link hops; may be left empty when not provided by the source |
| Policy context | `decision_id`, `policy_id`, `policy_version`, `grant_id` | Reference the decision and privilege granted at the relevant time |
| Data confidence | `actor_attribution`, `correlation_method`, `correlation_confidence` | Indicate what is direct fact versus inferred |

This is an illustrative schema, not mandatory field names for a specific product. During implementation, define data types, lengths, value sets, nullability rules, and supplying sources for each field.

Required fields should depend on event type. For instance, a PAM request denial will not yet have a `target_session_id`; a direct connection bypassing PAM may lack a `pam_session_id`. The absence of these fields is information to analyze, not a reason to drop the event.

### 5.2. Keep Occurrence Time Separate from Receipt Time

Use timestamps with explicit timezones, typically normalized to UTC, at a precision appropriate to the source. A record received at 09:05 may describe a login that occurred at 09:00 but sat in a queue for five minutes.

If only receipt time is stored, investigators can easily misorder approval and login. If only source time is stored, it is difficult to detect delayed log pipelines or sources with clock skew.

Beyond clock synchronization, monitor clock drift and time reliability of critical sources. Do not treat a difference of a few seconds as absolute proof when source skew is uncontrolled. Late-arriving events must have a mechanism to be incorporated into the appropriate correlation window.

### 5.3. Normalize While Preserving Source Meaning

One source records “not permitted to open session,” while another records “invalid credential.” Both may have an outcome of `failure`, yet their causes and remediation actions differ.

The normalization system should:

- Retain original result types and codes when they do not contain data that must be stripped.
- Map to shared reason categories such as `authentication_rejected`, `policy_denied`, `account_restricted`, or `connection_error`.
- Use `unknown` when the cause is not known; do not force every connection error into wrong password.
- Record the mapping version so reports generated before and after a parser change can be explained.

Detailed reasons intended for operations teams may have restricted read permissions. Interfaces returned to end users need not display all of those details.

## 6. Example of a Correlated Record

The following JSON is synthetic data representing a successful target authentication event enriched with PAM context. The original target record and the source information used for correlation must still be preserved separately according to log policy.

```json
{
  "schema_version": "1.0",
  "event_id": "norm-000481",
  "event_type": "target.authentication.succeeded",
  "event_time": "2026-04-18T02:15:32Z",
  "observed_time": "2026-04-18T02:15:33Z",
  "ingested_time": "2026-04-18T02:15:35Z",
  "source": {
    "system": "target-os",
    "instance": "asset-app-007",
    "source_event_id": "os-event-76422",
    "collector_id": "collector-prod-02"
  },
  "actor": {
    "id": "person-1042",
    "type": "human",
    "identity_authority": "corp-identity",
    "attribution": "correlated_from_pam"
  },
  "target": {
    "asset_id": "asset-app-007",
    "name": "app-prod-07",
    "environment": "production",
    "account_id": "account-ops-007",
    "account_name": "ops-admin",
    "account_scope": "asset-app-007"
  },
  "connection": {
    "protocol": "ssh",
    "access_path": "pam_gateway",
    "client_ip": "192.0.2.24",
    "client_ip_source": "pam",
    "peer_ip": "198.51.100.10",
    "gateway_id": "pam-gw-01"
  },
  "correlation": {
    "access_request_id": "req-3051",
    "pam_session_id": "pam-session-8119",
    "target_session_id": "target-session-518",
    "decision_id": "decision-3051-allow",
    "method": "trusted_connection_mapping",
    "confidence": "high"
  },
  "outcome": "success",
  "privilege_context": {
    "classification": "privileged_account",
    "inventory_version": "inventory-2026-04-18"
  }
}
```

This example intentionally uses two different addresses. `client_ip` is the client address observed by PAM; `peer_ip` is the node that the target saw connecting directly. Enriching `client_ip` must not overwrite the original `peer_ip` or mislead readers into thinking the target host saw the client machine directly.

The value `trusted_connection_mapping` is only valid when the integration actually has a reliable mapping table between the two sessions. Do not assign high confidence solely because the account name and timestamps are close.

If the actor has not been identified, leave `actor.id` empty according to the schema and record an `unattributed` status, while creating an appropriate follow-up task. An honestly missing actor is better than filling in a guessed name.

## 7. Building an Evidence Chain from Multiple Sources

### 7.1. Access Flow Through PAM

```mermaid
sequenceDiagram
    participant U as User
    participant I as Identity System
    participant P as PAM
    participant T as Target Resource
    participant L as Log Store
    U->>I: Authenticate with personal identity
    I-->>L: Authentication outcome
    U->>P: Request resource access
    P-->>L: Request and policy decision
    P->>T: Establish connection with target account
    T-->>L: Authentication outcome and target session ID
    P-->>L: PAM session ID and connection mapping
    Note over L: Correlate actor, request, account, and resource
```

The diagram represents logical events; in real systems, log transport typically passes through agents or collectors and records may arrive out of order.

To verify a login, trace the following questions:

1. Which system authenticated the initiating identity?
2. Which actor, account, resource, and time window did the allow decision apply to?
3. Which connection did PAM create, and using which account?
4. Did the target report authentication or session initiation as succeeded or failed?
5. Is there a reliable mapping between the PAM event and the target event?

An approved request for host A does not explain a login to host B. An expired privilege does not become valid merely because a ticket exists with the same username.

### 7.2. Use Properly Scoped Correlation Keys

A target session ID may only be unique within a single host or a single boot cycle. When storing it, combine the ID with its source scope, such as asset identifier and boot context if provided by the system. Likewise, a request ID is only meaningful when the system that generated it is known.

Do not trust a client-supplied header just because it is named `pam-session-id`. If an ID is propagated across multiple hops, define who generates it, which components are authorized to attach or modify it, and how to verify the trustworthiness of that attachment.

For sources that do not support ID propagation, the integration may build mappings from the broker, connection metadata, and target logs. Document limitations and multi-candidate cases. Do not pick an actor at random just to force every event to have populated fields.

### 7.3. Shared Accounts and Credential Checkout

When PAM provides a proxied session, the system can link each session to the initiator without revealing the target password to that user. When only credential checkout is used, checkout evidence shows who received the credential during a time window; it does not always prove who used the credential for each individual login.

If two people can simultaneously use the same target account, logs recording only the account name lack accountability. Additional controls must be designed, such as individual accounts, short-lived privileges or credentials with distinct identities, appropriate exclusive checkout controls, or mandatory routing through an access path with session mapping. Do not assert full accountability merely because an account is stored in a vault.

## 8. Key Detection Scenarios

### 8.1. Privileged Login Without a Matching PAM Path

A successful target login that cannot be matched to a PAM session may indicate direct access, an un-onboarded account, an emergency exception, or a collection failure. This is a signal requiring inspection, not automatically an intrusion.

To make the signal actionable, you need:

- An inventory of which resources require routing through PAM and effective from what time.
- An inventory of accounts or workloads permitted to use alternate paths, with owners and exception expiration dates.
- Log ingestion health status from both PAM and the target over the time window under review.
- A late-event wait window and tested correlation criteria.

The illustrative query below uses three logical tables, not direct implementation syntax for every system. It assumes tables are deduplicated, `target_logins` contains logins on resources requiring PAM, and the reconciliation pipeline has waited past the allowed latency.

```sql
SELECT
    t.event_id,
    t.event_time,
    t.target_asset_id,
    t.target_account_id,
    t.peer_ip
FROM target_logins t
LEFT JOIN pam_target_links l
    ON l.target_event_id = t.event_id
LEFT JOIN approved_exceptions e
    ON e.target_asset_id = t.target_asset_id
   AND e.target_account_id = t.target_account_id
   AND t.event_time >= e.valid_from
   AND t.event_time < e.valid_until
   AND e.scope_match_verified = TRUE
WHERE t.outcome = 'success'
  AND t.privileged = TRUE
  AND l.target_event_id IS NULL
  AND e.exception_id IS NULL;
```

`scope_match_verified` indicates that the system verified additional exception conditions such as connection source, task type, and environment. Do not use a broad exception keyed only on account name to suppress all logins.

The query output is a list of logins requiring investigation. When the PAM source is losing logs, attach a missing-evidence status and handle the observability incident in parallel; do not automatically treat all results as unauthorized logins or suppress all alerts.

### 8.2. Multiple Failures Followed by Success

A failure sequence can come from credential guessing, misconfiguration, or a service that has not updated its credential after rotation. A success following a string of failures elevates scrutiny, but does not by itself prove account compromise.

Evaluate the actor or target account, resource, access path, authentication type, connection source, and repetition cadence together. Avoid collapsing all failures from the same gateway into the activity of a single person.

For example, a workload failing strictly once per minute after a credential rotation has a different investigation path than multiple privileged accounts being probed from an unfamiliar source. Alert thresholds must be chosen based on operational data and system criticality, rather than adopting an illustrative number as a universal rule across every environment.

### 8.3. Successful Login Outside Privilege Scope

Reconcile the event against privileges granted at the time of access:

- Was it the authorized actor or workload?
- Was it the right account, role, resource, and environment?
- Did the access timestamp fall within the validity window?
- Did the access method match the policy decision?
- Do emergency exceptions have evidence and post-access review per procedure?

“Outside business hours” is contextual, not a standalone conclusion. On-call shifts, scheduled deployments, and incident response can all produce valid after-hours access. Conversely, a login during business hours can still be invalid.

### 8.4. Log Loss from Privileged Resources

Having zero failure records does not mean nobody attempted to log in. A source may have auditing disabled, a stopped agent, a broken parser, or an interrupted transport path.

Monitor heartbeats, ingestion latency, queues, parse error counts, and buffer utilization. For low-traffic systems, “no logins in an hour” is not a reliable health check; an operational signal independent of login volume is required.

## 9. Protecting Log Data and Transport Pipelines

### 9.1. Keep Credentials Out of Evidence

Logs may contain authentication method, authentication result, or a safe credential reference. Do not log passwords, private keys, OTP codes, recovery codes, session cookies, or bearer tokens. Also avoid copying entire requests containing authorization headers just for “full context.”

A credential reference should only be an internal identifier designed for logging, incapable of being reused for access. Audit session identifiers must be separated from tokens capable of hijacking a session. Hashing an access token and logging it does not inherently resolve all risks and does not replace proper log field design.

IP addresses, personal identities, hostnames, and access reasons can also be sensitive information. Collect only necessary data, enforce read access controls, control exports, and define retention periods matching investigative needs and organizational obligations.

### 9.2. Separate Target Admin Privileges from Evidence Modification Privileges

If a target host administrator can also delete centralized logs, collection fails to provide necessary independence. Forward logs to a store protected by separate administrative domains and appropriate access controls, restrict delete or modify operations, and audit access to the log store itself.

Mechanisms such as immutable storage, retention locks, signatures, or hash chains can assist tamper detection depending on design. They do not prove the source recorded every event, nor do they inherently prevent a compromised source from emitting false records. Combine source protection, multi-source reconciliation, and completeness monitoring.

Transport should authenticate senders and protect data in transit. However, transport security does not equate to durable receipt. Clearly define when the sender considers an event received: merely in collector memory, or durably persisted per the system's guarantees.

### 9.3. Preventing Loss, Duplication, and Log Structure Corruption

During network disruptions, sources or collectors may require buffering and retry mechanisms. Enforce capacity limits, alert when nearing full, and define overflow handling. Never allow log loss to occur silently.

Retries can produce duplicate records. Deduplication should rely on event identifiers combined with source scope, aligned with actual source characteristics; do not deduplicate merely because two lines share the same user and same second. Two legitimate logins can happen very close together.

Values such as usernames or error strings may contain unexpected characters. Log in structured formats, escape properly for the format, enforce length limits, and never concatenate untrusted data directly into plain-text log lines. When displaying data in investigative tools, continue to handle content safely for the rendering context.

## 10. Onboarding Workflow for a Login Log Source

### Step 1: Select Resources and Semantics to Prove

Identify resource types, access methods, privileged account groups, and permitted access paths. For each source, clearly document which events represent authentication, which represent session initiation, and which are merely connection requests.

The expected output is a source mapping specification and the investigative questions the source can answer, along with known limitations.

### Step 2: Configure and Verify Fields

In a test environment, generate one controlled successful login and one controlled failed login. Compare the log at the source against the record received in the central store. Verify whether account, resource, addresses, timestamps, action type, and outcome are preserved.

Only test failures on authorized accounts and environments, with a small enough count to avoid account lockouts or operational impact.

### Step 3: Verify PAM–Target Correlation

Generate an access flow through PAM with an individual user identity. Verify that you can trace from actor to target account and back. Repeat with two concurrent sessions to uncover matches relying solely on timestamp or account name.

If an access path only uses credential checkout and cannot attribute individual logins, document that limitation rather than marking accountability as complete.

### Step 4: Test Authorized Exception Paths

In the lab, establish a controlled direct connection to a resource requiring PAM and verify that the system flags the missing PAM link. Next, test a valid emergency exception to verify it is still logged and carries the proper exception reference.

Do not disable collection simply because a login uses a break-glass account. Emergency access requires even stronger logging and post-incident review.

### Step 5: Test Collection Failures

Simulate a log pipeline outage in the lab, recover it, and check event replay, latency, alerts, and duplicate records. Also test parser errors: a running collector whose records fail to parse still creates blind spots.

If there is a policy to block access when auditing cannot be guaranteed, clearly design the decision point, trigger conditions, and emergency bypass path. Do not blindly apply a blanket blocking behavior to every system merely because the log store is lagging.

### Step 6: Finalize Operational Criteria

Define the source owner, incident responders, latency targets, retention period, periodic verification schedule, and alert scope. These values must be chosen by the organization based on risk and actual capacity; no single retention period or alert threshold fits all sources.

## 11. Practice Scenario

The operations team receives alerts for three events on `app-prod-07`:

| UTC Time | Event | Available Evidence |
| --- | --- | --- |
| 02:15:32 | `ops-admin` login succeeded | Target log matches Lan's PAM session and a valid access decision |
| 02:18:10 | `ops-admin` login succeeded | Target log from another source, no corresponding PAM session seen yet |
| 02:20:00 | Collector on a gateway disconnected | Unknown whether data is buffered or lost |

Do not conclude the second event is definitely unauthorized access from these three lines alone. Nor should you dismiss it simply because a collector outage occurred afterward.

A grounded investigation approach:

1. Preserve the relevant source and central store logs, recording the investigative time window.
2. Verify the asset identifier, account, and addresses of the 02:18:10 event to rule out host confusion or identically named accounts.
3. Verify which PAM source should hold the evidence and check that source's collection health before, during, and after the event.
4. Search for late-arriving sessions or access requests, check approved exceptions, and correlate relevant network data.
5. Verify whether the account can be used outside PAM and who could have used it at that time.
6. If no reliable link is found, retain the unattributed status and handle it under the corresponding incident procedure.

The investigation output must distinguish directly observed facts, inferred information, and unknowns. “No PAM log found in the current store” is a search result; “no PAM session existed” is a stronger assertion requiring sufficient evidence.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Logging only successful logins | Blind to credential guessing or post-rotation failures | Collect successes, failures, and denied decisions with accurate semantics |
| Using one account name field across all hops | Loses relationship between user and target account | Separate actor, target principal, and identity scope |
| Treating PAM login as target host login | Reports successful access even if connection never reached target | Correlate PAM outcome with target authentication or session start |
| Treating gateway IP as user IP | Misattribution or collapsing multiple people together | Store client address and target-observed peer address separately |
| Auto-filling actor from nearest session | Misattribution during concurrent access | Use trusted mapping or explicitly record unattributed |
| Dropping events missing a request ID | Drops precisely the access bypassing managed paths | Retain events and mark missing context |
| Counting log lines to prove completeness | Silent sources or duplicates skew conclusions | Monitor source health, latency, deduplication, and end-to-end checks |
| Storing credentials to aid investigations | Log store becomes a secret exposure point | Store only methods and safe references |
| Assuming every anomaly is an attack | Increases noise, misses real operational errors | Evaluate policy, exceptions, log quality, and related evidence |

## 13. Self-Check Checklist

Before considering privileged login logs a usable evidence source, answer:

- Do you know which accounts and resources were classified as privileged at the time of the event?
- Do you separate the initiating identity from the target login account and automated workloads?
- Do you separate authentication, access decision, session initiation, and privilege escalation?
- Do you collect both successes and failures from required sources?
- Do you preserve both occurrence time and ingestion time, and monitor latency?
- Can you explain the correlation method, identifier scope, and confidence of the match?
- Can you observe direct logins, emergency exceptions, and events missing a PAM link?
- Are logs protected, credentials excluded, and permissions to read, export, modify, or delete evidence controlled?
- Can you detect silent sources, parser errors, full buffers, and duplicate records?
- Have you proven the collection pipeline works using lab scenarios with known outcomes?

A design that answers these questions enables operations teams to trace back from a login to the right actor, granted privilege, and relevant resource while pinpointing where evidence is missing. That forms the foundation for reviewing privileged access and investigating incidents using data with clear provenance.
