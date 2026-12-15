# Service Account Audit

## 1. What Does a Service Account Audit Aim to Prove?

A service account is a technical identity used by an application, job, or pipeline to access systems. Because this identity can operate continuously without being tied to an interactive human login session, merely knowing the account exists is not enough to assess security.

A **service account audit** is the process of collecting and reconciling evidence to answer questions about the purpose, permissions, usage, and lifecycle of a technical identity. An audit must distinguish what has been verified, what lacks evidence, and what requires remediation.

Core questions include:

- Which workload does the account serve, which environment does it belong to, and who is accountable?
- Which permissions are currently effective, and do they fit the task?
- Who or which workload can use the account, create credentials, or modify related policies?
- What actions has the account performed, on which resources, and with what outcomes?
- How are credentials issued, rotated, revoked, or expired?
- Do log sources have sufficient coverage and protection to serve as evidence?

Three activities should not be conflated:

| Activity | Goal | Example |
| --- | --- | --- |
| Audit logging | Record events as evidence | Logging a policy change or data read |
| Monitoring | Detect noteworthy events in ongoing activity | Alerting when a service account creates a key outside process |
| Auditing | Evaluate controls and draw conclusions from multiple evidence sources | Confirming an account serves only its intended workload and excess rights were remediated |

Having logs does not automatically prove least privilege is enforced. Conversely, a reasonable permission configuration at inspection time does not prove the account was always used properly in the past.

## 2. Starting with Identity and Accountability Inventory

A list of service account names is a starting point, not an audit record. Each identity must be linked to actual work and an accountable party.

| Information | Meaning during an audit |
| --- | --- |
| Stable account identifier | Distinguish accounts even if display names change or are reused |
| Purpose and consuming workload | Evaluate whether permissions fit the mission |
| Business owner and operating team | Identify who explains and remediates findings |
| Environment and data scope | Distinguish development, staging, production, and sensitivity |
| Lifecycle state | Active, suspended, pending retirement, or retired |
| Authentication mechanism | Runtime identity, federation, impersonation, or long-lived key |
| Related credentials and bindings | Identify identity-usage paths requiring inspection |

A name like `service-bot-01` does not explain the task. A name like `invoice-report-prod` helps identification yet still requires verification against workload configs, pipelines, grant records, and owner confirmation.

If an account has no owner, that is a governance finding requiring action. One cannot immediately conclude the account is unused: it may serve a seasonal task, an infrequent schedule, or an uninventoried system.

## 3. Reviewing Both Account Permissions and Permissions to Use the Account

A service account is both a principal receiving permissions and potentially an object that other humans or workloads are allowed to use. Thus, merely exporting roles directly bound to the account misses an essential portion of audit scope.

### Permissions the service account can exercise

Reconcile actions and resources against confirmed duties. Permission sources can include direct bindings, groups, inherited permissions, resource policies, or platform session mechanisms.

Points to examine include IAM admin permissions, excess data permissions, overly broad resource scope, and ability to transition to stronger identities. Do not judge solely by role names: a role named "operator" or "reader" must still be inspected in context of concrete permissions and accessible data types.

### Entities able to use or alter the identity

Identify who can obtain tokens, impersonate, create keys, attach the service account to workloads, or modify related bindings. Also examine who can alter code, deployment configuration, or pipelines running under this identity.

For example, someone lacking direct database read permission might modify code of a job using an account that reads data. That workload-control path may affect ability to exercise the service account's permissions, depending on real deployment controls.

Audit records should preserve configuration snapshot timestamps, resource identifiers, and policy sources. Explaining a past action requires the policies or change history applicable at that time; current configuration alone cannot deduce effective permissions at every historical point.

## 4. Collecting Three Layers of Events

An access chain can flow from configuration changes, through credential issuance, to resource usage. These three layers answer distinct questions.

```mermaid
flowchart LR
    A[Identity and policy administration] --> B[Credential issuance or acquisition]
    B --> C[API and data access]
    A --> D[Central evidence store]
    B --> D
    C --> D
    E[Workload and pipeline logs] --> D
    D --> F[Audit correlation and conclusions]
```

The diagram depicts evidence sources requiring connection. Not every access produces a separate observable or directly linkable token-issuance event.

| Event layer | Examples to inspect | Audit value |
| --- | --- | --- |
| Administrative | Create, disable, delete account; create key; edit role or binding | Who altered access capability and when |
| Credential | Short-lived credential fetch, impersonation, or platform-logged token exchange | Which identity requested use of the service account |
| Resource | Read, write, delete, API calls; succeeded or denied | What the service account did at target systems |

IAM logs do not automatically cover all data operations. Data-service logs do not necessarily contain full credential-issuance activity either. Each service, operation type, collection setting, and storage destination must be verified.

For example, Google Cloud classifies calls to the Service Account Credentials API such as `GenerateAccessToken` under Data Access audit logs. Collecting these events depends on supported audit log settings; one should not assume enabling admin logs is enough. [Google Cloud: Service Account Credentials audit logging](https://docs.cloud.google.com/iam/docs/audit-logging/audit-logging-iamcreds)

## 5. Data Fields That Form Usable Evidence

A useful record must contain enough data to identify an action and evaluate its origin. Exact schemas vary by system; the table below models collection and normalization design.

| Field group | Useful content |
| --- | --- |
| Time | Event time, ingestion time, and timezone or time standard |
| Event identifier | Event ID, log source, and schema version if applicable |
| Effective identity | Principal used by the target system when processing the request |
| Identity usage source | Initiating principal, delegation chain, or verified workload if provided by log source |
| Action and resource | API or operation, resource identifier, and environment |
| Outcome | Success, denial, or error; appropriate reason code |
| Correlation info | Request ID, trace ID, session ID, or workload run ID when validly grounded |
| Credential | Credential type, key ID, or session ID when platform-provided; never secret values |
| Context | Source address, runtime, or useful policy attributes permitted for collection |

Not every field is always present. Unavailable values must remain missing or unknown rather than being guessed and treated as platform-issued evidence.

Example of a **hypothetical normalized** record for a data read:

```json
{
  "eventId": "evt-1042",
  "eventTime": "2026-11-20T02:10:04Z",
  "ingestedAt": "2026-11-20T02:10:08Z",
  "source": "storage-audit",
  "effectivePrincipal": "sa-invoice-report-prod",
  "initiatingPrincipal": "pipeline-release-prod",
  "attributionSource": "provider-delegation-metadata",
  "credentialType": "short-lived",
  "credentialKeyId": null,
  "action": "object.read",
  "resource": "data/prod/invoices/input/part-001",
  "result": "SUCCESS",
  "requestId": "req-8391",
  "workloadRunId": "run-582"
}
```

This is not a vendor schema. `initiatingPrincipal` must only be populated from evidence with clear provenance; `workloadRunId` may need enrichment from a trustworthy workload source. Client-supplied strings must not be treated as independent proof of the initiator.

## 6. Distinguishing Effective Identity from Accountable Human

When an API logs `sa-invoice-report-prod`, what is established first is that the system processed the request under that identity. Logs may not indicate exactly which human drove the request.

Several scenarios are possible:

- The workload used the identity attached to its runtime.
- A principal obtained short-lived credentials to perform work under the service account.
- Multiple processes shared a long-lived key of the account.
- Credentials were stolen and used outside the intended workload.

If multiple places hold the same key, logs may show only the service account or key ID without distinguishing who held the key. The account owner is not automatically the actor behind every operation by that account.

Some platforms record additional delegation metadata to aid attribution. For example, Google Cloud audit log examples show the principal creating credentials and cases where resource logs include `serviceAccountDelegationInfo`. Availability of these fields must be verified per service and authentication mechanism. [Google Cloud: Example logs for service accounts](https://docs.cloud.google.com/iam/docs/audit-logging/examples-service-accounts)

When correlating events, distinguish:

- **Direct linkage:** records carrying a session identifier or delegation chain supplied and cross-referenceable by authoritative sources.
- **Supporting correlation:** matching time, runtime, job, or network address that narrows hypotheses without proving causality alone.

An IP address is not a unique workload identity. NAT, proxies, or shared runners can cause many processes to share a source address. Sharing a service account and having two close timestamps is also insufficient to prove a specific token caused the second action.

## 7. Reconciling a Timeline of Suspicious Activity

Suppose `sa-invoice-report-prod` is responsible for reading invoice data and writing reports. During a window, the system observes:

| UTC time | Observed evidence |
| --- | --- |
| 02:00 | A binding granting broader permissions to the account was modified |
| 02:03 | A new key creation event occurred for the account |
| 02:08 | Resource logs recorded multiple reads outside the expected reporting data area |
| 02:15 | The regular reporting job completed |

This sequence warrants investigation; it does not automatically prove all events were caused by the same person or the same credential.

Reconciliation must clarify:

1. Was the binding change approved, which actor performed it, and what changed?
2. Which account did the new key belong to, who was permitted to create it, and does it correspond to a legitimate deployment change?
3. Did the reads actually exceed business needs and approved permissions?
4. Do access logs provide a key ID, delegation info, or anything directly linking them to the suspected credential?
5. Do workload and pipeline logs confirm corresponding operations, or merely record that the job ran?
6. Are there collection gaps preventing a firm conclusion?

A cautious conclusion might be: verified that permissions were expanded and out-of-scope data was read; insufficient evidence to attribute all reads to the new key. Unverified portions must remain explicit in the report rather than turning hypotheses into facts.

## 8. Queries Supporting Audits

Once data is normalized into a query store, events can be searched by identity and time range. The following statements are **illustrative SQL on a hypothetical schema**, not direct queries for any product. Time parameters must be handled according to the actual system's data types and timezones.

```sql
SELECT event_time, event_id, source,
       initiating_principal, effective_principal,
       action, resource_id, result
FROM audit_events
WHERE effective_principal = :service_account_id
  AND event_time >= :from_time
  AND event_time < :to_time
ORDER BY event_time, event_id;
```

Do not filter only on effective principal when searching for all changes involving an account. In key-creation or binding-edit events, the managed account may appear in the target field while the effective principal is the administrator.

```sql
SELECT event_time, event_id, initiating_principal,
       action, target_principal, result
FROM audit_events
WHERE target_principal = :service_account_id
  AND action IN ('account.key.create', 'account.use_binding.change')
  AND event_time >= :from_time
  AND event_time < :to_time
ORDER BY event_time, event_id;
```

Action names in the example are hypothetical normalized names. Real audit queries must also account for duplicate event sources, late-arriving events, and which fields represent errors or states of long-running operations.

When counting activity, distinguish request count, log-event count, and business-action count. Retries can generate multiple requests; one operation can emit multiple records; repeatedly forwarded records can duplicate. Do not deduce accessed data object counts solely from an unexplained total log row count.

## 9. Verifying Audit System Coverage

"No events seen" can have multiple explanations: the account was inactive, the operation is unlogged, logging was disabled, events were filtered out in forwarding, arrived late, or expired past retention.

Therefore, verify the evidence pipeline using controlled, authorized operations in an appropriate environment. For instance, perform a credential usage and a test data read, then verify they appear at expected sources and storage destinations. Never let tests alter production data outside approved scope.

Useful checks include:

- Do critical operation types actually produce logs, including data reads and denied accesses where supported by the service?
- Do logs pass intact through filters, routing, and collection pipelines?
- Are timestamps correlatable, and do they distinguish event time from ingestion time?
- Are backlogs, forwarding errors, lost sources, or logging-config changes detected?
- Do log readers hold permission to view required sources, or are they interpreting an access-restricted subset?

Do not mark a service account "unused for 90 days" merely because a 90-day query returns no rows. A more accurate statement is "no activity observed within the stated covered sources and timeframe." Account retirement still requires checking job schedules, dependencies, and owners.

## 10. Protecting Logs and Audit Data

Audit logs are assets requiring protection. They can reveal system topology, identities, data paths, and sensitive actions.

Do not log private keys, passwords, `Authorization` headers, access tokens, refresh tokens, or full credentials. When correlation is needed, prefer platform-provided non-secret key or session identifiers. Logging sensitive data and protecting log access are emphasized in OWASP logging guidance. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

Beyond contents, control the following capabilities:

- Who can read, export, alter retention settings, or delete logs?
- Can the audited workload disable log sources or delete its own evidence?
- Is there centralized storage with appropriately separated administrative permissions?
- Are changes to routing, retention, and log-store access detected?
- Do forensic exports record source, extraction time, and preservation method?

Retention duration must align with operational, investigative, and organizational policy needs; no single number fits every system. If checksums are used to preserve exports, checksums detect modifications from calculation onward; they do not prove the original source data was complete or accurate.

## 11. From Findings to Evidence-Backed Remediation

A useful report turns observations into trackable work rather than merely listing accounts or dumping raw logs.

Example finding:

```text
Subject: sa-invoice-report-prod
Observation: Holds read permissions on data outside the approved invoice area.
Evidence: Policy snapshot at inspection time and related inherited bindings.
Risk: Workload could access out-of-scope data if compromised.
Action: Narrow bindings at the appropriate grant source; verify dependencies.
Owner: Reporting operations and data governance teams.
Closure criteria: Evidence of updated policy, valid flows continue working, and
out-of-scope access is denied by the relevant authorization control.
```

This is a reporting template, not a finding about any live system. Priority should reflect exploitability, resource sensitivity, blast radius, and existing compensating controls.

When revoking keys, reducing permissions, or retiring service accounts, verify both operational impact and control effectiveness. Deleting a key does not necessarily invalidate previously issued tokens; blocking new credential issuance does not mean all existing sessions stop immediately. Platform revocation and policy-evaluation mechanics dictate proper verification.

Close a finding only once remediation is executed and re-verification evidence is clear. If an exception is accepted, record the approver, justification, scope, and review criteria per organizational process.

## 12. An Accountable Audit Result

A service account audit must state the account scope, environments, timeframe, data sources, and key limitations. For each identity, it should link purpose, owner, effective permissions, credential-usage paths, and observed activity.

A strong conclusion goes beyond "audit logs exist" or "no errors found." It identifies which controls were verified, which findings were remediated, and which areas still lack sufficient evidence. This approach governs workload identities under least privilege and maintains traceability throughout the service account lifecycle.
