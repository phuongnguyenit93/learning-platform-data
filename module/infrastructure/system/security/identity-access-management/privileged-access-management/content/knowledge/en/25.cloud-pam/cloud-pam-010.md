# Cloud activity audit

Cloud activity audit is the collection, protection, correlation, and review of evidence regarding activity occurring across cloud environments. In Privileged Access Management (PAM), audits must explain which human or workload used elevated privileges, via which session, affecting which resources, at what time, and with what outcome.

A record stating "user signed in" does not prove what the user did afterward. A record stating "assumed role" does not prove what data the session read or which settings it changed. Conversely, an API event showing a shared role identity is insufficient to establish the requester, business justification, and related approval.

This lesson aims to design an evidence chain linking identity and authorization to cloud activity, while understanding evidence limits. Field names and normalized queries shown here are illustrative models; map them to real platform schemas and capabilities prior to deployment.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish authentication, authorization/granting, management activity, and data access logs.
- Build a coverage matrix by account, environment, service, and action type.
- Correlate humans or workloads with PAM sessions and cloud events.
- Design evidence storage with permission separation and integrity checks.
- Detect out-of-scope privileged activity and failures in the audit pipeline itself.
- Distinguish finding no logs from proving no activity occurred.
- Prepare incident records with clear provenance, timing, and conclusion limits.

## 2. Which Questions Must Audits Answer?

### 2.1. From Business Questions to Technical Evidence

Common questions include:

- Who modified a production access policy?
- Who read a secret during an incident window?
- Which workload created new credentials?
- What did a break-glass session do after issuance?
- Did the change belong to an approved task?
- Which principal disabled or weakened auditing?
- After a revocation decision, did activity continue or were new sessions issued?
- Which data stores may have been accessed?

Each question requires one or more evidence sources. No single log type always answers everything.

| Question | Sources Typically Needed |
| --- | --- |
| Who authenticated? | Identity system and federation logs |
| Why was access granted? | PAM policies, grants, and approvals |
| Which session was created? | Broker or session-issuance logs |
| Which APIs did the session call? | Control-plane or service audits |
| Which data was accessed? | Data-plane logs matched to the resource |
| How did the resource actually change? | Audits paired with config or state history |
| Was evidence tampered with? | Integrity checks and log-store access history |
| Why are events missing? | Collection settings, telemetry pipeline, and source tests |

### 2.2. Distinguish Requested Action from Final Outcome

An API may only accept a job creation request. Request acceptance does not mean the job completed, data finished transferring, or settings took effect across every instance.

Audits must separate:

~~~text
Request submitted
    -> authenticated and checked
    -> accepted
    -> task executed
    -> outcome verified
~~~

Depending on the service, these steps may appear across different events. When evidence exists only for the initial step, conclusions must stop there.

### 2.3. Audit Means Explainability, Not Merely Storage Volume

Storing huge log volumes can still fall short if:

- Critical data-read events are missing.
- Which human sits behind a shared role is unknown.
- New accounts are not collected.
- Old logs cannot be decrypted when needed.
- Queries skipped malformed records.
- No evidence captures audit configuration at incident time.

Good design identifies questions to answer first, then proves collected data satisfies those questions.

## 3. Classifying Log Sources in Cloud PAM

### 3.1. Authentication and Identity Lifecycle

This source may record:

- Successful or failed sign-ins.
- Step-up authentication conditions.
- Changes to authentication methods.
- Creation, disabling, or attribute edits of accounts.
- Group or entitlement changes.
- Federation setups and trust relationships.

Do not infer every credential-using activity has a matching interactive login. Workloads, temporary credentials, and background processes follow different lifecycles from humans.

### 3.2. Privilege Provisioning and Usage

PAM events should show:

- Requests to use roles or resources.
- Automated decisions or approvals.
- Grants, scopes, and durations.
- Session issuance, extensions, and closures.
- Revocations or condition changes.
- Break-glass usage.
- Broker and policy configuration edits.

PAM should retain denial decisions too when required for monitoring. However, never assume every cloud source logs all blocked requests across every layer; verify coverage per failure type.

### 3.3. Control Plane

Control plane covers resource and configuration management, such as:

- Creating or deleting workloads.
- Editing policies and roles.
- Changing network configurations.
- Creating credentials.
- Altering audit settings.
- Changing log sources or retention.

This is typically a critical event group for catching privilege escalation and control weakening.

### 3.4. Data Plane

Data plane covers using resource contents or functions:

- Reading or writing objects.
- Retrieving secrets.
- Running a data query.
- Invoking a processing function.
- Exporting data.

A read-only principal can still cause major impact by reading sensitive data or secrets. Never skip read logging just to focus on edits and deletes.

### 3.5. Application, OS, and Interactive Session Logs

Cloud audits do not fully replace:

- Business logs inside applications.
- Operating system events.
- Database logs.
- Command or session captures via PAM.
- Pipeline and artifact logs.

An operation inside a VM may generate no corresponding cloud control-plane API call. Conversely, many cloud actions run via SDKs without a screen to record.

Correlate across sources when investigative questions span multiple layers.

## 4. Key Platform Differences

### 4.1. AWS CloudTrail

CloudTrail Event history lets you view recorded management events over the past 90 days in an AWS Region; it does not show data events. For other data or longer retention, design appropriate collection and storage rather than treating Event history as a complete audit store. [CloudTrail Event history](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events-console.html).

Data events describe operations on or within resources, such as S3 object operations. Trails and event data stores do not record data events by default; configure appropriate selectors. [Logging data events with CloudTrail](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/logging-data-events-with-cloudtrail.html).

Design consequence: if the goal is proving which objects a session read, finding session-creation or bucket-config events fails to meet that goal.

### 4.2. Azure

Azure Activity log mainly captures control-plane activity. In-resource operations require appropriate resource logs collected via diagnostic settings. Activity log does not typically log read operations, nor is it an authentication/authorization log for every request blocked before starting. Activity log retention is 90 days; longer retention needs additional destinations configured. [Activity log in Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/fundamentals/activity-log).

Design consequence: do not rely on Activity log alone to prove secret reads or identify every denied access attempt.

### 4.3. Google Cloud

Cloud Audit Logs comprises Admin Activity, Data Access, System Event, and Policy Denied logs. Admin Activity is always written. Data Access largely requires explicit enabling; BigQuery is an exception to that default. Logging capabilities and event contents must be checked per service. [Cloud Audit Logs overview](https://docs.cloud.google.com/logging/docs/audit).

Design consequence: seeing audit service names enabled at the org level does not replace verifying specific operations and read access to the log types needed for investigation.

### 4.4. Do Not Normalize by Erasing Differences

You can normalize for multi-cloud searching, while preserving:

- Source and original schema.
- Provider event type.
- Timestamp and outcome semantics.
- Resource scope.
- Optional fields and missing data.
- Reference to raw records.

Never turn missing status into `success`, every principal into `user`, or all read actions into one identical action category. Normalization must never fabricate nonexistent evidence.

## 5. Building a Coverage Matrix

### 5.1. Dimensions to Inventory

The matrix should cover:

- Relevant organization, tenant, or partition.
- Account, subscription, or project.
- Region and service.
- Environment.
- Principal type.
- Resource type.
- Critical actions.
- Success events and denial types to monitor.
- Origin, storage, and query locations.
- Owner.
- Latest test.
- Exceptions and unresolved risks.

Never treat the current account list as the complete historical scope. Closed accounts or transferred projects may still pertain to past incidents.

### 5.2. Example Matrix

| Scope | Actions to Know | Sources to Verify | Test |
| --- | --- | --- | --- |
| Production IAM | Modify trust or role permissions | Management audit | Edit lab role and verify events |
| Sensitive object storage | Read and delete objects | Resource-specific data audit | Read, write, delete lab object |
| Secret store | Retrieve secrets | Service-specific audit | Retrieve dummy secret in lab |
| PAM broker | Issue and deny sessions | Broker and token service logs | Valid, expired, wrong-target grants |
| Log store | Edit policy, retention, encryption keys | Management and storage audit | Run controlled test change |
| Release pipeline | Execute production change | Pipeline logs and target audit | Correlate run ID to activity |

Perform tests solely on authorized resources. Real data or destructive production actions are unnecessary to prove logging works.

### 5.3. Tracking New Accounts and Resources

An audit pipeline needs an onboarding workflow whenever any of these appear:

- New account or project.
- Newly used Region.
- New service.
- New sensitive resource group.
- Third-party access path.
- New credential issuance mechanism.

Check both inherited settings and actual state. A template containing audit config does not prove all resources were deployed with that template.

### 5.4. Document Exceptions Explicitly

If logs meeting requirements do not yet exist for an action, record:

- Missing action and scope.
- Why it is not collected yet.
- Available alternate evidence.
- Limits of alternate evidence.
- Owner and remediation plan.
- Re-evaluation deadline.

Never quietly drop that action from the denominator and report "100% audited."

## 6. Collection and Storage Architecture

### 6.1. Reference Flow

~~~text
Identity / PAM / cloud APIs / data services / apps
                         |
                         v
              Collection and routing
                         |
              +----------+-----------+
              |                      |
              v                      v
     Protected raw archive   Normalization & indexing
              |                      |
              |                      v
              |             Correlation & alerting
              |                      |
              +----------+-----------+
                         v
            Investigation and evidence export
~~~

Raw archives and analytics stores serve distinct purposes. Analytics stores enable searching; raw archives preserve provenance and enable re-verification. One system may combine functions, yet know which property is backed by which mechanism.

### 6.2. Separation of Permissions

A reference authorization model:

| Group or Principal | Required Permissions | Capabilities to Restrict |
| --- | --- | --- |
| Collector | Write to right destination or read right source | Cannot administer general business resources |
| Parser | Read assigned records, produce normalized data | Cannot modify raw originals |
| Analyst | Query within task scope | Cannot alter retention or delete evidence |
| Audit administrator | Manage pipeline per workflow | Cannot self-ratify all own changes |
| Evidence exporter | Export exact approved case files | Cannot access all sensitive data arbitrarily |
| Business workloads | Needed operational permissions | Cannot modify or delete audit stores |

If business-environment admins also hold full rights to edit log stores, a high-privilege incident can affect both resources and evidence.

Define clearly which boundaries the architecture actually protects, even against organization-level administrative rights.

### 6.3. Protecting Storage Destinations and Encryption Keys

Controls to consider:

- Write, read, modify, and delete permissions.
- Retention policies and tamper-resistant locks if used.
- Permissions to alter lifecycle or storage tiering.
- Encryption key administration rights.
- Ability to decrypt historical data.
- Required backups or replicas.
- Log export paths.
- Change and approval procedures.

Keeping encrypted objects while losing decryption capability can still cripple investigations. Manage key lifecycles in line with evidence retention and recovery needs.

### 6.4. Availability and Resilience

Know how the pipeline reacts when:

- A source fails to send.
- A collector loses permissions.
- The destination rejects writes.
- Queues back up.
- A parser encounters a new schema.
- The query store has an outage.
- An encryption key becomes unavailable.

Collect telemetry on errors, retries, backlogs, and dropped data. Never allow parsers to swallow errors and report pipeline health merely because the process stays up.

## 7. Normalizing Events While Preserving Semantics

### 7.1. Reference Field Set

A normalized schema can include:

| Group | Illustrative Fields |
| --- | --- |
| Source | `provider`, `sourceType`, `schemaVersion` |
| Scope | `tenantId`, `accountId`, `region`, `environment` |
| Event ID | `sourceEventId`, `requestId`, `rawReference` |
| Time | `occurredAt`, `ingestedAt` |
| Principal | `principalType`, `principalId`, `sessionId` |
| Request origin | `sourceIdentity`, `delegatedBy`, `workloadRunId` |
| Action | `service`, `operation`, `actionCategory` |
| Resource | `resourceId`, `resourceType` |
| Outcome | `outcome`, `errorCode`, `completionState` |
| PAM | `grantId`, `changeId`, `correlationStatus` |
| Quality | `parseStatus`, `missingFields`, `mappingVersion` |

Not every source provides every field. Missing values must be represented honestly alongside handling rules.

### 7.2. Normalized Event Example

~~~json
{
  "provider": "example-cloud",
  "sourceType": "resource-audit",
  "sourceEventId": "evt-7301",
  "occurredAt": "2026-11-26T07:12:30Z",
  "ingestedAt": "2026-11-26T07:14:05Z",
  "accountId": "production-account",
  "principalType": "assumed-role-session",
  "principalId": "billing-evidence-reader",
  "sessionId": "session-019",
  "sourceIdentity": "operator-017",
  "operation": "object.read",
  "resourceId": "reports/run-2026-11-26/report-a",
  "outcome": "success",
  "grantId": "GRANT-2841",
  "correlationStatus": "matched",
  "rawReference": "evidence/source/evt-7301",
  "mappingVersion": "audit-map-3"
}
~~~

This is not a native event from AWS, Azure, or Google Cloud. `grantId` may be enrichment added via joining with PAM, rather than a field written directly by the provider.

Record the provenance of every enriched field. Investigators must distinguish "directly asserted by the cloud source" from "inferred by the correlation engine."

### 7.3. Source Fields Can Be Optional or Truncated

In CloudTrail, fields such as identity, action, service source, time, errors, and parameters carry specific semantics; some fields appear only on applicable API or event types, and some contents have size limits. Never build parsers assuming every record contains a full fixed payload. [CloudTrail record contents](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-event-reference-record-contents.html).

Designs should:

- Retain raw records.
- Track mapping versions.
- Handle new fields in a controlled way.
- Alert on missing required fields.
- Quarantine parse-error events for reprocessing.
- Never fill in `success` when outcome is undetermined.

### 7.4. Occurrence Time Differs from Ingestion Time

`occurredAt` is event time per the source's semantics. `ingestedAt` is when the system received or processed it.

Observed lag can be computed as:

~~~text
observedLag = ingestedAt - occurredAt
~~~

Standardize timezones, clock handling, and field meanings. If lag is negative or unusually large, inspect mappings and time sources rather than altering raw data.

Do not order entire investigations strictly by ingestion time, since events can arrive late or out of order.

### 7.5. Duplicates and Retries

One operation can emit multiple records, while one record can be delivered multiple times. These are two different issues.

Deduplication must use keys matching the source's contract, such as combining source event ID and scope. Never rely solely on timestamp and API name.

When coalescing records, preserve explainability:

- Which record is a redelivery.
- Which record belongs to another operation.
- Why records were merged.
- Which raw record backs the result.

Counting redeliveries as separate admin actions distorts alerts and reports.

## 8. Correlating Identity, PAM Sessions, and Cloud Activity

### 8.1. Correlation Chain

~~~text
Enterprise human or workload identity
                |
                v
       PAM request / grant
                |
                v
       Cloud session issuance event
                |
                v
       Action on resource
                |
                v
       Outcome and actual state
~~~

One role can be used by many humans and workloads. Trace back via session context, identity source, and session-issuance events—not just role names.

### 8.2. Join Confidence Levels

Correlation results can be classified as:

- **Deterministic match:** direct link via controlled identifiers or evidence chain.
- **Rule-based match:** joined via defined attributes requiring assumptions.
- **Unmatched:** missing data or no grant found.
- **Conflicting:** multiple candidates or inconsistent metadata.

Never upgrade an approximate time-based join into a definite claim about the human executor.

If multiple sessions share the same name during one window, require additional data. Client-chosen session names or ticket IDs do not prove identity or approval.

### 8.3. Distinguish Initiator from Direct Principal

A human can create a job that a service later runs under another service account. Audits should retain:

- Initiator where evidenced.
- Executing workload or service.
- Direct principal calling the API.
- Delegation chain or job reference.
- Request time and execution time.

Never blame every service action on the person who created the resource months earlier. Prove the link to the execution under review.

### 8.4. Automated Sessions and Workloads

For pipelines, useful fields include:

- Repository or code source.
- Workflow.
- Run ID.
- Released version.
- Environment.
- Workload identity.
- Authorizing grant or policy.
- Target role and resources.

Attributes have value only if source and mappings are protected. An environment variable set by untrusted code must not become sole attribution proof.

## 9. Detecting Anomalous Privileged Activity

### 9.1. Start from Behavior and Boundaries

Often useful detection categories:

- New privilege grants or widened trusts.
- Out-of-band credential creation.
- Operational roles editing policies or audits.
- Principals accessing out-of-task resources.
- Break-glass usage lacking matching records.
- Session issuance or refreshes after grant closure.
- Changing log destinations, filters, retention, or encryption keys.
- Data-access volume diverging markedly from confirmed tasks.
- Activity from ownerless principals.

Define concrete events and contexts. A rule checking only whether a role name contains `admin` misses high privileges with other names.

### 9.2. Combine Conditions Instead of Concluding from One Weak Signal

A new IP address does not prove compromise. Workloads shift infrastructure or traverse proxies. An unfamiliar user agent can be a legitimate tool.

Stronger signals typically come from combinations:

~~~text
Session holding elevated privileges
    + cannot correlate to valid grant
    + accesses out-of-task resource
    + edits audit settings or spawns new permissions
~~~

Keep evidence for each condition and show unknowns explicitly.

### 9.3. Illustrative Query Finding Unmatched Grants

~~~sql
SELECT
    account_id,
    principal_id,
    session_id,
    operation,
    resource_id,
    occurred_at,
    source_event_id
FROM normalized_cloud_events
WHERE action_category = 'privileged'
  AND occurred_at >= :start_time
  AND occurred_at < :end_time
  AND correlation_status IN ('unmatched', 'conflict');
~~~

This is illustrative SQL over a custom normalized schema, not a query pasted directly into a specific product.

Results form a review list. They may represent:

- Out-of-process activity.
- Late-arriving grant records.
- Broken session mappings.
- Legitimate workloads not yet onboarded.
- Missing historical data.

Do not assume every returned row is unauthorized behavior.

### 9.4. Activity After Grant Closure

Distinguish:

- New sessions issued after grant closure.
- Old sessions still authorized under credential lifetimes.
- Previously submitted jobs running later.
- Services continuing tasks under their own identities.
- Delayed logs for actions occurring earlier.

Rules must use occurrence time and right context, not merely log ingest time. Conclusions depend on the designed permission lifecycle contract.

## 10. Detecting Missing or Weakened Audits

### 10.1. Missing Logs Is a Distinct Finding

Zero events in a window can happen because:

- No activity occurred.
- The source was never enabled.
- A filter dropped that event type.
- The write destination failed.
- The collector lost permissions.
- The parser rejected the schema.
- The query targeted the wrong account, time, or log type.
- The investigator lacks permission to view the data.
- Data has not arrived yet.
- Data aged past retention.

Therefore, "not seen" is a state needing explanation, not proof of "did not happen."

### 10.2. End-to-End Health Monitoring

Required telemetry:

- Source status and event-selection settings.
- Record counts emitted or delivered by the source where available.
- Delivery errors.
- Backlogs and oldest queued record age.
- Ingest latency.
- Parse failure rates.
- Filtered or dropped events.
- Archive and encryption-key access errors.
- Synthetic test outcomes.

A log-count chart at zero cannot separate a quiet environment from a broken pipeline without extra signals.

### 10.3. Synthetic Testing

Periodically generate benign activity in a lab or test resource:

1. Use an identified principal.
2. Execute a small permitted action.
3. Record timestamp and test ID.
4. Locate event at source.
5. Locate raw record at archive.
6. Locate normalized record.
7. Verify correlation and test alert.
8. Save latency and result.

An end-to-end probe tests far more layers than merely checking whether a collector process is running.

Probes must resemble critical activity types. One control-plane event does not prove secret-store data auditing works.

### 10.4. Protecting Audit Configurations

Treat these edits as privileged actions:

- Disabling sources or editing filters.
- Deleting or changing sinks.
- Editing log-store policies.
- Shortening retention.
- Swapping keys or decryption rights.
- Editing parsers and mappings.
- Disabling alert rules.
- Adding principal-exclusion exceptions.

Record who changed what, justification, before-and-after configs where retrievable, and post-change test results. Never let the same principal easily alter both business operations and evidence of those operations.

## 11. Integrity and Evidence Provenance

### 11.1. Integrity Differs from Completeness

Integrity answers: was the record under review altered out-of-process or since a verified checkpoint?

Completeness answers: were all activities required to be logged actually captured, delivered, and retained?

They do not replace each other:

~~~text
Unmodified file
    does not mean
All required activities are inside the file
~~~

A 100% intact log set can still lack data events because the right source was never enabled.

### 11.2. CloudTrail Integrity Validation Example

CloudTrail supports signed digests with hashes to verify whether delivered logs were altered or missing under its validation mechanism. Enabling log file integrity validation causes digests to be delivered; enabling it does not automatically run validation. [CloudTrail log file integrity validation](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html).

If validation was disabled during a period, digests are not created for logs delivered during that period. Re-enabling it does not retroactively restore an unbroken integrity chain across prior gaps. [CloudTrail digest file structure](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-digest-file-structure.html).

Designs must store validation scope, timeframe, and results—not merely a `"feature enabled"` flag.

### 11.3. Limits of Self-Computed Hashes

Hashing an exported file checks whether a copy matches the exported file. It does not prove:

- The file came from the real provider.
- The file was unaltered prior to hashing.
- The dataset was complete.
- The credential user was the account owner.
- Collection settings were right at incident time.

Tie hashes to provenance, extraction method, timestamp, extractor, and applicable verification mechanisms.

### 11.4. Evidence Export Package

A package can include:

- Case ID.
- Investigative question and scope.
- Log sources.
- Time range and timezone.
- Query and query version.
- Filters, pagination handling, and late data notes.
- File list and hashes.
- Integrity validation results if applicable.
- Extractor and export time.
- Limitations, gaps, and assumptions.
- Chain of custody and access history.

Normalized summaries or tables should reference raw records so others can re-verify conclusions within authorized permissions.

## 12. Retention, Sensitive Data, and Investigator Access

### 12.1. Pick Retention from Verified Needs

Retention needs may come from:

- Incident detection dwell time.
- Re-investigation capability.
- Access review cycles.
- Internal requirements or applicable obligations.
- Data types and retrieval costs.
- Key recovery and data-reading tool longevity.

Do not set one arbitrary retention across all sources. Record owner, basis, and how readability is verified throughout the required retention span.

Source retention and central-archive retention can differ. Export early enough by design to avoid losing data before transfer.

### 12.2. Audit Logs Contain Sensitive Info Too

Logs can contain:

- Personal or workload identifiers.
- Resource names.
- Network addresses.
- Request parameters.
- Query contents.
- Customer metadata.
- Error messages carrying business context.

Never assume audit data is completely sanitized. Inspect actual contents and avoid injecting secrets, tokens, or sensitive payloads into organization-generated logs.

### 12.3. Keep Raw Originals and Produce Analysis Views

One design pattern protects raw originals narrowly while providing normalized or masked views to wider teams.

Masking needs:

- Clear rules.
- Processing version.
- Documentation of which fields changed.
- Access controls on full originals.
- Authorized re-linking during investigations.

Never silently edit raw originals and pass them off as provider-delivered data.

### 12.4. Investigator Access Is Also Privileged

Investigators can see data across many environments. Apply least privilege to:

- Account or project scope.
- Log types.
- Time ranges.
- Ability to view sensitive fields.
- Export rights.
- Access duration.

Investigator queries and evidence exports should also be audited per system requirements. Never share one account across all investigators.

## 13. Review and Response Workflows

### 13.1. Signal-Driven and Sample-Based Reviews

Combine:

- Near-real-time alerts for critical behaviors.
- Periodic reviews of permission changes.
- Reconciling PAM sessions with grants.
- Checking every break-glass event.
- Sampling privileged activity by impact tier.
- Checking log sources and exceptions.

Reviews need owners and outcomes. Opening a dashboard repeatedly without acting on findings does not prove a control works.

### 13.2. Reference Investigation Sequence

1. Define initial question, resource, and time window.
2. Check which audit sources cover the target action.
3. Preserve relevant data and record provenance.
4. Identify direct principal and session.
5. Link back to human or workload, grant, and approval.
6. Build timeline by occurrence time.
7. Check permissions and configuration at event time if data exists.
8. Identify impact and spawned actions.
9. Execute containment per authorized runbook.
10. Verify effectiveness and state conclusion limits.

Current policy is not necessarily incident-time policy. Concluding what permissions existed then requires historical records or explicitly noting missing evidence.

### 13.3. Do Not Wait for Perfect Audits to Stop Ongoing Impact

During incidents, evidence may be incomplete. You may need to block session issuance, restrict rights, or isolate workloads per authorized response procedures.

State clearly which facts supported the decision, what remains unknown, and timestamps of action. Then continue gathering data to bound scope.

Avoid confusing "no logs found yet" with "no risk," yet avoid claiming data was exfiltrated solely because one session was issued.

## 14. Practice Scenario: Missing Evidence of Report Reads

### 14.1. Context

An on-call engineer received a session to read Billing production reports under `GRANT-2841`. Later, an alert fired on a policy edit to the report store.

Investigators found:

- PAM request and approval.
- Cloud session-creation event.
- One policy-edit event.
- No object-read events in the management history screen.

Someone concluded: "No read logs exist, so no data was accessed."

### 14.2. Analysis Required

That conclusion lacks sufficient foundation. Determine:

- Does the screen or source viewed display data events?
- Was data auditing enabled on that exact store and action at the time?
- Were any filters or exclusions active?
- In which account, project, or Region does the data sit?
- Does the investigator have permission to read that log type?
- Did events arrive late or sit outside the query window?
- Was the policy-editing session the exact issued session?
- Were other workloads or principals involved?

If data auditing was never enabled, full read history may be unrecoverable from that source. Enabling audits after an incident does not retroactively generate unrecorded events.

### 14.3. Required Deliverables

- Timeline with verified facts and unknowns.
- Coverage matrix at incident time.
- Correlation chain linking grant, session, and actions.
- Assessment of policy edit and related effective permissions.
- List of usable alternate evidence with limits.
- Remediation plan for the audit gap.
- Post-fix verification results.
- Revised report wording avoiding claims beyond data.

The goal is drawing conclusions matched to evidence strength, not forcing every case to claim certainty over every action.

## 15. Acceptance Test Plan

| Test | What to Prove |
| --- | --- |
| Make IAM edit on lab resource | Management event reaches source and destination |
| Read dummy sensitive lab data | Data audit logs right action and resource |
| Retrieve dummy secret | Evidence source appropriate for service exists |
| Intentionally denied request | Know which source logs it and limits where not logged |
| Issue session via PAM | Identity, grant, and session correlate |
| Principals sharing a role | Two humans or two workloads never confused |
| Redelivered record | Deduplication produces no false counts |
| Late-arriving event | Timeline uses right time and handling works |
| Schema has new or missing fields | Parser never silently drops data |
| Log destination rejects writes in lab | Delivery failure detected and recovery works |
| Modify log-selection config | Audited and coverage re-tested post-change |
| Business principal tries deleting protected logs | Restricted per permission model |
| Export investigation package | Includes source, query, file list, and copy checks |
| Read historical data in cold tier | Restorable and decryptable within requirements |
| New account or project | Brought under control automatically or per workflow |

Every test needs inputs, authorized resources, expected events, source-appropriate wait times, and clear PASS criteria.

Never generalize one passing test across all accounts, services, and action types.

## 16. Evaluation Metrics

### 16.1. Coverage Metrics

- Percentage of cloud scopes with an assigned audit owner.
- Percentage of critical privileged actions with tested log sources.
- Count of exceptions lacking suitable compensating evidence.
- Time to onboard new accounts or services.

Denominators must be the confirmed catalog of actions and scopes, not merely sources already sending logs.

### 16.2. Quality and Usability Metrics

- Ingest latency by source category.
- Parse failure rate or missing mandatory fields rate.
- Percentage of sessions matched to grants.
- Percentage of conflicting correlation events.
- Integrity validation results across applicable scopes.
- Success rate retrieving historical evidence.
- Count of unexplained pipeline log drops.

### 16.3. Operational Metrics

- Time to detect and triage critical signals.
- Time to reconstruct identity-to-resource chains.
- Percentage of alerts closed with conclusions and evidence.
- Count of audit changes bypassing workflow.
- Percentage of break-glass uses post-reviewed.
- Time to verify effectiveness after revocation measures.

Do not optimize alert count alone. Few alerts can mean strong controls—or disabled sources and broken rules.

## 17. Self-Check Questions

**Does an assume-role event tell you which data the session read?**

No. You need resource-activity audits with appropriate coverage.

**Does seeing no logs prove an action did not occur?**

No. Rule out collection gaps, read permissions, wrong queries, latency, and retention expiration before concluding.

**Is an intact log set guaranteed complete?**

No. Record integrity and action coverage are two distinct requirements.

**Does an exported file's hash prove the data source is trustworthy?**

It verifies the copy matches the hashed contents. Provenance and completeness require separate evidence.

**Is a shared role enough to hold one individual accountable?**

No. You need session context and controlled correlation back to the human or workload.

**Why must logs arriving after grant expiry be analyzed carefully?**

They may be delayed events, old sessions, pre-submitted jobs, or services acting under separate identities. Use accurate timestamps and permission lifecycle contracts.

**Should full tokens and secrets be stored to make investigations easier?**

No. Collect only needed data, protect sensitive info, and avoid creating another credential leak vector.

**Why is permission to edit retention or encryption keys a privileged permission?**

It can destroy the ability to retain, read, or verify evidence, even without directly altering business resources.

Cloud activity auditing delivers value when reviewers can tie authorization decisions to real activity, verify evidence provenance, and understand missing-data gaps. In Cloud PAM, collecting the right event types, protecting the pipeline, and testing traceability must be maintained alongside managing roles, sessions, and credentials.
