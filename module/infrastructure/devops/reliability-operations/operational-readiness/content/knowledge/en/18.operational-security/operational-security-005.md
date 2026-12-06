# Protecting Sensitive Data During Diagnostics and User Support

When a service encounters an error, operations and support teams often need to inspect logs, requests, transaction histories, screenshots, or account data to find the root cause. This data can contain personally identifiable information, private content, payment details, tokens, cookies, secrets, or internal data. If support procedures ask users to send full payloads, share unredacted screenshots, or grant engineers broad production access, diagnostics can create a new security incident.

Protecting sensitive data during diagnostics and user support is part of Operational Readiness. A service must enable support teams to diagnose issues with minimal data, just-enough access permissions, clear time limits, and an audit trail. Any data copies created during an investigation must also have an owner, purpose, storage location, expiration, and deletion method.

## 1. Identifying Sensitive Data in Support Operations

Sensitive data is not limited to passwords or card numbers. It can appear in request/response bodies, URLs, headers, logs, traces, crash dumps, attachments, screenshots, session recordings, SQL statements, cache entries, or data exports.

### Common Data Categories

| Category | Examples | Exposure Risk |
|---|---|---|
| Direct identifiers | Full name, email, phone number, address, personal ID number | Unauthorized identification or contact |
| Indirect identifiers | Date of birth, location, organization, order ID combined with other attributes | Linking to identify a person or account |
| Authentication and sessions | Passwords, access tokens, refresh tokens, session cookies, API keys | Account or service takeover |
| System secrets | Private keys, signing keys, database credentials, connection strings | Infrastructure access or service impersonation |
| Financial/transactional | Account numbers, payment details, invoices, transaction histories | Fraud, privacy breach, or data protection obligations |
| User content | Messages, uploaded files, support tickets, free-form text | May unexpectedly contain personal info or secrets |
| Internal operational data | Topology, hostnames, internal IPs, configurations, vulnerability details | Aids infrastructure reconnaissance or attacks |
| Diagnostic data | Stack traces, SQL parameters, core dumps, trace attributes | May inadvertently contain data from memory or requests |

A value does not have to be sensitive in isolation. Multiple seemingly harmless attributes can identify a user when combined. For example, region, timestamp, and transaction type may suffice to link to a specific profile in a small dataset.

### Classification per Organizational Policy

Levels such as Public, Internal, Confidential, and Restricted—or an equivalent internal taxonomy—can be used. Clearly define where each level may be stored, who can view it, whether it may be sent via ticket/email, and whether encryption or approval is required for exports.

Never infer data is public merely because it appears in internal logs. Production logs can still contain customer data and must be protected according to their corresponding sensitivity level.

## 2. Applying Data Minimization Principles

The goal of diagnostics is to answer a specific technical or business question. You do not need to collect all of a user's data if you only need to determine why a request timed out or why a transaction status did not update.

Before requesting data, determine:

- What issue needs investigation and what hypothesis is being tested?
- What minimum data fields can confirm or refute the hypothesis?
- Can a request ID, correlation ID, transaction reference, or timestamp substitute for the full payload?
- Can the issue be reproduced with synthetic data, test data, or masked records?
- Who needs to view the data and for how long?
- Under what workflow will the data be transmitted, stored, and deleted?

### Diagnostic Priority Order

A practical order of preference:

1. Use metrics, health signals, and aggregated status.
2. Look up using non-sensitive internal IDs and a narrow time window.
3. Inspect filtered and redacted logs/traces.
4. Use masked records or synthetic reproduction.
5. Access raw data only when the above levels are insufficient and proper permissions exist.
6. Export or share copies only with an approved purpose, recipient, and duration.

If a payload is needed to reproduce a bug, extract only the relevant fields. Strip tokens, cookies, addresses, emails, payment info, and unrelated content before placing it into a test environment or support tool.

## 3. Distinguishing Masking, Redaction, Tokenization, and Pseudonymization

Data protection techniques have different properties. Choose the technique based on investigation needs and whether the original value must be recoverable.

| Technique | How It Works | When Appropriate | Limitations |
|---|---|---|---|
| Masking | Hides part of a value, e.g., keeping only the last few characters | Display helping support verify the right record | Remaining characters may still identify records in small datasets |
| Redaction | Completely removes sensitive fields or segments | Logs, tickets, screenshots, or exports not needing raw values | Can lose context if stripped too broadly |
| Tokenization | Replaces values with reference tokens; mapping stored separately | Correlating records without exposing raw values | Token vault/mapping must be protected and access-controlled |
| Pseudonymization | Replaces identifiers with scope-consistent pseudonyms | Analyzing multiple events for the same subject | Can still be re-linked if mappings or auxiliary attributes remain |
| Aggregation | Summarizes multiple records into counts or groups | Trend and error-rate analysis | Overly small groups can expose individuals |
| Synthetic data | Generates fake data with similar structure | Reproducing bugs, testing, and training | May miss real-world distributions or edge cases |

### Masking Is Not Anonymization

Masking part of an email or account number does not guarantee users cannot be identified. Hashing an email also does not automatically make data anonymous; email value spaces can be guessed, and unsalted hashes can be reversed via dictionaries. If consistent pseudonymization is needed, use a properly designed and key-managed method—such as HMAC with a protected secret key—and restrict usage scope.

### Testing Redaction Effectiveness

Redaction must be tested across multiple representations: JSON, URL-encoded data, nested objects, headers, stack traces, multiline text, filenames, and serialized data. A filter matching only `Authorization` can miss tokens in query strings or custom headers.

Maintain test fixtures with fake sensitive data to confirm values are masked across every output path. Never use real secrets as test cases.

## 4. Designing Secure Logs from the Source

The most effective way to prevent data leaks is to avoid writing sensitive data into logs in the first place. Backend redaction is a supplemental safeguard, because data may already pass through agents, buffers, or queues before being redacted.

### Using Allowlists for Log Fields

Prefer logging predefined fields useful for operations:

- Timestamp and severity.
- Service, environment, version, and region.
- Operation name or route template.
- Non-sensitive request ID, trace ID, span ID, and correlation ID.
- Standardized error code/category.
- Dependency name and duration.
- Approved business status or aggregated outcome.

Avoid logging full request/response bodies by default. If a body is needed for investigation, use a controlled debug mode restricted by endpoint, fields, approver, and activation window.

### Common Leak Locations

- HTTP `Authorization`, `Cookie`, `Set-Cookie`, and custom authentication headers.
- Query strings containing tokens, emails, phone numbers, or verification codes.
- SQL statements with bind parameters.
- Exception messages containing payloads or connection strings.
- Validation errors echoing user-supplied input.
- Trace baggage or span attributes containing user data.
- Command lines, environment dumps, and process arguments.
- Crash dumps, heap dumps, and diagnostic bundles.
- Debug logging enabled inside third-party libraries.

### Structured Logging and Schemas

Use structured logging to control fields and data types. Sensitive fields should be stripped at the logger or tested redaction processor. Avoid arbitrary string concatenation of user input into logs, as this can cause log injection or unintended data exposure.

Example minimized log:

~~~json
{
  "timestamp": "2026-12-01T10:15:30.123Z",
  "severity": "ERROR",
  "service.name": "order-api",
  "deployment.environment": "production",
  "service.version": "2026.12.01.3",
  "request_id": "req-71b2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "operation": "create-order",
  "error.code": "PAYMENT_PROVIDER_TIMEOUT",
  "dependency": "payment-provider",
  "duration_ms": 3000,
  "customer_reference": "cust-token-82a1"
}
~~~

This example contains no email, authentication token, or payment payload. `customer_reference` should only be used if it is a pseudonym/internal ID that cannot retrieve raw data without separate permissions.

### Layered Redaction

Multiple layers can be applied:

1. Applications do not log sensitive fields.
2. Loggers/filters mask known keys and patterns.
3. Collectors strip or transform fields before forwarding.
4. Backend policies restrict access and exports.
5. Periodic testing confirms no side paths bypass redaction.

Do not treat simple regexes as the sole solution. Secrets can appear in encodings, nested payloads, or unexpected exception formats. For critical data, prefer schema allowlists and controlled instrumentation.

## 5. Protecting Traces, Metrics, and Diagnostic Data

Observability is not just logs. Traces, metrics, exemplars, and profiling data can also contain sensitive data.

### Trace Attributes and Baggage

Add only attributes needed for investigation such as service, operation, version, dependency, error type, and route template. Never add raw request bodies, authorization headers, session cookies, or payment info to spans.

Baggage can propagate across multiple services and trust boundaries. Use it only for non-sensitive, small, bounded-cardinality attributes with a clear policy. Never use baggage to carry identity or access privileges.

### Metric Labels

Do not put emails, user IDs, request IDs, session IDs, or unique transaction IDs in metric labels. These fields explode cardinality, increase cost, and introduce personal identifiers into metrics systems. Use bounded value sets such as status class, operation, region, service version, or approved customer tier.

### Profiling and Crash Dumps

CPU profiles may be less sensitive than heap dumps, yet stacks, function arguments, or symbols can still expose internal details. Heap/core dumps can contain in-memory tokens, passwords, payloads, and user data. Enable or collect them only under approved procedures, store them in restricted locations, and delete them on schedule.

## 6. Production Data Access Permissions During Support

Support staff need sufficient permissions to resolve issues, yet should not have default access to read all customer data. Permissions must be based on role, purpose, scope, and time.

### Reference Access Tiers

| Role | Typical Appropriate Permissions | Additional Controls |
|---|---|---|
| L1 support | Aggregated status, error codes, masked action history | No viewing of secrets or raw payloads |
| L2 support | Ticket/ID-based record lookups within assigned scope | Read-only, field-level masking, and auditing |
| SRE/on-call | Logs, metrics, traces, and operational metadata | Business data access limited to specific tasks |
| Data owner/specialist | Access to specific fields when deep investigation is needed | Approval, time limit, and recorded purpose |
| Security/incident responder | Expanded permissions under declared incidents | Break-glass, dual control, or post-use review |
| Administrator | Manage policies and access systems | Does not inherently need to read customer content |

This is a reference model. Organizations must map it to actual IAM/RBAC systems and data policies per their classification rules.

### Least Privilege and Field-Level Access

Constrain by:

- Tenant/customer or account scope.
- Service, environment, region, and data category.
- Specific tables, columns, records, or functions.
- Read, export, update, or delete actions.
- Duration and ticket/incident reference.
- Access source, device, and authentication strength.

If a support tool only grants database-level rights, create support views or intermediate APIs returning only permitted fields. Avoid granting arbitrary SQL permissions to all support staff if they only need to check transaction status.

### Read-Only by Default

Investigations should start with read access. If data modification is required, use a separate workflow with confirmation, auditing, and post-condition checks. Never directly edit customer data just to make a dashboard display look right; identify the root cause and use proper business adjustment workflows.

## 7. Just-in-Time Access and Break-Glass

Standing permissions increase the risk of abuse and credential takeover. Just-in-time (JIT) access grants short-lived permissions for a specific task.

A JIT workflow may include:

1. Support personnel create a request linked to a ticket/incident stating the purpose.
2. The system determines the minimum required resources, data fields, and actions.
3. The appropriate owner or approver approves when policy requires.
4. Temporary permissions are granted, preferably via short-lived credentials.
5. Queries and actions are audited.
6. Permissions automatically expire/revoke.
7. Used permissions and outcomes are reviewed after completion.

### Break-Glass

Break-glass is for emergencies when routine provisioning cannot meet response times. It requires:

- Activation criteria and authorized roles.
- Strong authentication and individual identity—no shared accounts.
- Minimum scope and duration needed to perform the task.
- Alerts when permissions activate.
- Immutable or protected audits.
- Revocation upon expiration.
- Independent post-incident review covering queries and viewed data.

Break-glass is not a way to bypass all controls. Where possible, require two-person confirmation for high-risk actions or Restricted data. Where prior approval cannot wait, immediate post-review must follow per policy.

## 8. Secure User Support Procedures

A solid support process helps staff know what to ask, what they can view, and how to handle submitted data.

### During Intake

- Verify the requester's identity per support procedures.
- Confirm they are authorized to request information or changes for that account.
- Collect ticket ID, timestamp, service, environment, and necessary reference IDs.
- Never ask for passwords, OTPs, private keys, full card numbers, or tokens.
- Instruct users to redact sensitive info before sending screenshots/files.
- Use organization-approved upload channels instead of personal email or uncontrolled chat.

### During Investigation

- Start from request/correlation IDs and a narrow time window.
- Look up masked data first.
- If raw data is required, file a JIT request with purpose and owner.
- Do not download entire tables or user profiles if only one record is needed.
- Never share customer data through unapproved channels.
- Log queries or critical actions per audit policy.

### When Responding to Users

- Provide only information within what the user is authorized to know.
- Never send internal logs, stack traces, topology, or another user's data.
- Explain outcomes using reference IDs or sanitized statuses.
- If evidence must be attached, produce a redacted copy and inspect it before sending.
- Never ask users to resend secrets to "verify."

## 9. Protecting Data in Tickets, Chat, Email, and Screenshots

Ticketing and support tools often retain data longer than operational logs while being accessible to many staff and vendors. Thus, tickets must be treated as a data store.

### Ticket Contents

Store:

- Issue description and impact.
- Internal reference IDs.
- Timestamp and timezone.
- Service/feature/version.
- Standardized error codes.
- Investigation findings and actions taken.
- Access-controlled links to logs/traces instead of copying full data.

Avoid storing:

- Passwords, OTPs, API tokens, session cookies.
- Full payment data or unnecessary personal identifiers.
- Full payloads when only a subset is needed.
- Raw unredacted logs.
- Screenshots showing unrelated tabs, URLs, emails, or other account details.

### Screenshots and Session Recordings

Before sending a screenshot or recording:

1. Close unrelated tabs/windows.
2. Mask names, emails, phone numbers, personal IDs, tokens, and other people's data.
3. Check URLs, breadcrumbs, notifications, and clipboard previews for secrets.
4. Keep only the screen region needed for the issue.
5. Review the final file before uploading.
6. Delete drafts or temporary recordings per procedure.

If support tools offer session recording, notify participants and enforce appropriate policies restricting viewers, retention, and sensitive data handling. Never assume recording can be enabled by default for every support session.

### Sharing Links

Links to logs or dashboards can indirectly grant data access. Never use public links or non-expiring links for Restricted data. Verify recipients, scope, expiration, and access permissions after sharing.

## 10. Exports, Support Bundles, and Reproduction Data

Support bundles can contain logs, configs, environment variables, process lists, certificates, temporary files, and client details. Before exporting, know exactly what the bundle includes.

### Pre-Export Controls

- Define the list of files and fields to collect.
- Strip secrets, tokens, cookies, private keys, and unrelated data.
- Mask or pseudonymize user identifiers.
- Restrict by time range and service under investigation.
- Record owner, ticket, recipient, and purpose.
- Encrypt files and use approved transfer channels.
- Set expiration and delete after task completion.

### Production Data in Test Environments

Do not copy entire production datasets to laptops, sandboxes, or dev environments to reproduce bugs. Prefer synthetic data. If real data is necessary, apply masking/pseudonymization, scope limits, access controls, and policy approvals.

Also check inferred data. A dataset stripped of names that retains addresses, timestamps, and transaction IDs can still be re-identified when combined with other sources.

### Secure Deletion

Deleting a file from a UI or recycle bin does not necessarily erase all copies in backups, sync clients, or caches. Use managed storage with retention/deletion policies and verify deletion via platform mechanisms. Do not promise instant deletion from backups if the system maintains separate retention cycles.

## 11. Protecting Secrets During Diagnostics

Secrets can leak when users submit configs, engineers run debug commands, or pipelines dump environment variables.

Principles:

- Never ask users for passwords, OTPs, tokens, or private keys.
- Never copy secrets into tickets, chat, source code, shell history, or logs.
- Use a secret manager and short-lived credentials to access dependencies.
- Redact `Authorization`, `Cookie`, query parameters, and connection strings.
- Never enable full environment debug dumps in production.
- If a secret appears in logs or tickets, treat it as potentially exposed.
- Revoke/rotate secrets per runbook, determine usage scope, and inspect access logs.
- Restrict who can read exports or crash dumps containing secrets.

Do not merely mask values in the UI. Check where secrets are stored, buffered, backed up, and replicated, along with deletion or rotation capability after exposure.

## 12. Monitoring Access Behavior and Detecting Abuse

Correct permissions on paper are insufficient; you must know who actually accessed data, when, and for what purpose.

Monitor events such as:

- Support/admin logins and role changes.
- JIT or break-glass activations.
- Restricted data queries or high-volume queries.
- Support bundle exports/downloads.
- Access to tenants/customers outside normal scope.
- Changes to masking/redaction policies.
- Creation of public/shared links or expanded recipient permissions.
- Access outside business hours or from unusual sources, per policy.
- Production data modification/deletion actions.

### Audit Records

An audit record should capture individual principal, role/session, ticket/incident, action, resource, scope, timestamp, outcome, and approval reference. Do not log full sensitive content in audit logs; log reference IDs and accessed data categories.

Audit logs must be protected against modification/deletion by the same people authorized to perform the logged actions. Maintain dedicated retention, read controls, and alerting for the audit pipeline.

### Detecting Anomalous Behavior

Example signals:

- A support account querying many tenants within a short span.
- A JIT session accessing Restricted fields outside its scope.
- Bundle exports far larger than ticket needs.
- Frequent break-glass activations or activations lacking incident references.
- A user downloading data and sharing it via unapproved channels.

Anomalous signals must be investigated in context; do not conclude abuse from a single isolated metric.

## 13. Handling Sensitive Data Exposure During Support

If secrets or personal data are found in tickets, logs, chat, recordings, or support bundles, handle it as a security event per organizational policy.

A reference sequence:

1. Stop further sharing: restrict access, revoke links, or move content into a controlled zone.
2. Preserve required evidence per the incident process; do not delete audit trails.
3. Determine data types, subjects, scope, timeframe, and copies that may exist.
4. For secrets/credentials, revoke or rotate and inspect usage logs.
5. Identify recipients, vendors, storage systems, backups, and sync locations that may have received the data.
6. Redact or delete copies per approved workflows; document locations that cannot be immediately deleted and their retention periods.
7. Assess impact, notification obligations, and escalation with Security/Privacy/Legal per policy.
8. Fix root cause: logging rules, support workflows, permissions, training, or tooling.
9. Verify data is no longer shared out of scope and monitor for signs of abuse.
10. Record decisions, accountable owners, and action items.

Never unilaterally delete tickets or logs before the incident owner determines evidence preservation needs. Likewise, do not keep sharing sensitive content inside ordinary investigation channels.

## 14. Retention and Lifecycle of Support Data

Support data should not be kept indefinitely merely because it might help a future investigation. Each data type requires retention aligned with purpose, obligations, and policy.

| Data | What to Define |
|---|---|
| Support tickets | Duration by request type, access rights, legal hold, and deletion |
| Logs/traces with identifiers | Retention, masking, querying, and export permissions |
| Support bundles | Short ticket-bound expiry, recipients, and deletion mechanism |
| Session recordings | Purpose, notice, viewers, duration, and redaction procedure |
| Audit logs | Retention per audit/security needs, tamper resistance |
| JIT access records | History of grants, queries, and revocations |
| Temporary data on engineer machines | Encryption, device management, cleanup, and verification |
| Backups/replicas | Expiration cycles and deletion constraints by storage architecture |

Retention must align with organizational legal, contractual, privacy policy, and incident hold requirements. Do not apply a single arbitrary retention period to all data types.

## 15. Example: Supporting a Stuck Payment Transaction

A user reports their order was charged yet the UI still shows "awaiting payment." Support must determine the status without asking the user for card numbers, OTPs, or full statement screenshots.

Safe workflow:

1. Verify requester identity and account access rights per procedure.
2. Collect the internal order ID and transaction timeframe.
3. Check aggregated dashboards to see if the payment dependency is failing.
4. Use order ID/correlation ID to search redacted logs and traces.
5. If provider reference inspection is needed, use a support view showing only the masked reference and transaction status.
6. If raw data is necessary, submit a ticket-linked, read-only, short-lived JIT request.
7. Reconcile Order Service status with Payment Service/provider using the permitted transaction reference.
8. Never send raw payloads or logs via ticket; record findings using safe statuses and references.
9. If data adjustment is required, route to a business workflow with an approver and audit.
10. Revoke JIT access, close the ticket, and confirm temporary exports expired/deleted per policy.

Engineers can resolve the issue using statuses, references, and traces without viewing the user's card details or credentials.

## 16. Testing Diagnostic and Support Workflows

Data protection procedures must be tested before go-live, not merely documented.

| Scenario | What to Verify |
|---|---|
| Logs with mock Authorization/Cookie | Secrets are stripped across all log sinks |
| Payloads with mock email/phone | Redaction/masking works even on nested fields |
| Query strings with mock tokens | URL logging does not retain sensitive values |
| Exceptions containing SQL parameters | Error handlers do not log raw parameters |
| Support user queries another tenant | Access is denied and audited |
| JIT access expires | Permissions are automatically revoked |
| Break-glass | Triggers alert, audit, and post-use review |
| Support bundle export | Secrets and out-of-scope data are stripped |
| Screenshots/session recordings | Viewers, retention, and redaction follow policy |
| Synthetic data reproduction | Bugs reproduce without raw production data |
| Secret appears in a ticket | Containment/rotation workflow triggers |
| Audit pipeline disruption | Alerts fire and appropriate fail-safe behavior occurs |

### Pass/Fail Criteria

- No real secrets in logs, tickets, test reports, or support bundles.
- Support staff access only data within assigned scope.
- JIT/break-glass enforces expiry, auditing, and revocation.
- Exports document content manifests, recipients, and retention.
- Redaction is tested across real log/trace/ticket paths.
- Upon exposure detection, access can be restricted, secrets rotated, and copies investigated.
- On-call staff can resolve representative cases with minimal data.

## 17. Evidence Required in Operational Readiness Review

ORR must confirm the service can be diagnosed and supported without expanding customer data risk.

| Evidence Group | Contents | Review Question |
|---|---|---|
| Data inventory/classification | Sensitive fields, sources, classification levels, and owners | Do we know where sensitive data appears? |
| Data minimization | Log schemas, support views, field allowlists, and synthetic data | Can issues be investigated with minimal data? |
| Redaction tests | Test fixtures, rule versions, sanitized output samples | Is secret/PII masking proven across every path? |
| Access model | RBAC, field/tenant scopes, read-only, and effective permissions | Does support have just-enough rights without crossing tenants? |
| JIT/break-glass | Requests, approvals, expirations, audits, and revocation evidence | Is elevated access time-bound and reviewed? |
| Support workflow | Ticket templates, identity verification, approved channels | Do staff know what data may be requested and shared? |
| Export/session controls | Bundle manifests, recording policy, encryption, retention | Are copies controlled from creation to deletion? |
| Secret handling | Secret manager, rotation/revocation, and exposure runbooks | Are exposed secrets revoked and investigated? |
| Audit/monitoring | Access events, export events, alerts, and audit retention | Are anomalous access or exports detected? |
| Incident response | Containment, evidence preservation, notification/escalation | Is there a process when data leaks? |
| Validation | Test reports, sample tickets, and support drills | Can staff resolve cases without raw data? |

Evidence should include data classification, log schemas, redaction test reports, IAM matrices, JIT workflows, support playbooks, export manifests, retention policies, audit dashboards, and drill results. Never place real customer data or secrets in the ORR evidence package.

### Pre-Go-Live Review Questions

- Have sensitive fields been inventoried across logs, traces, tickets, recordings, and support bundles?
- Do logs use allowlists and omit request/response bodies by default?
- Does redaction cover headers, URLs, SQL parameters, exceptions, and nested payloads?
- Can investigations rely on internal IDs, aggregated status, and masked data?
- Are support roles scoped by tenant, field, action, and duration?
- Do JIT/break-glass workflows enforce approvers, expiry, auditing, and revocation?
- Are ticket/chat/email/upload channels approved and access-controlled?
- Do screenshots, recordings, and support bundles have review/redaction procedures?
- Is production data blocked from being copied to dev/laptops outside policy?
- Does secret exposure have rotation/revocation runbooks and access-log checks?
- Do retention/deletion rules for tickets, exports, recordings, logs, and temporary copies have owners?
- Have negative access, redaction, export, and incident response tests been run?

## 18. Common Mistakes

- Sending full requests for debugging: payloads may contain secrets and unrelated data.
- Logging all headers for convenience: `Authorization`, `Cookie`, and custom tokens can leak.
- Assuming partial masking equals anonymization: remaining attributes can re-identify individuals when combined.
- Hashing personal data and calling it anonymous: predictable values can be reversed without proper keyed design.
- Giving support default production read access: widens data exposure if an account is compromised.
- Using shared admin accounts: impossible to attribute actions to individuals.
- Granting JIT without revoking: temporary permissions turn into standing permissions.
- Sharing public dashboard links: out-of-scope parties can view customer data.
- Pasting real data into tickets: tickets often have broader retention and audiences than source systems.
- Sharing unreviewed screenshots: URLs, other tabs, notifications, or clipboards can leak data.
- Copying production databases to test environments: creates extra sensitive copies and widens risk scope.
- Redacting only at the backend: secrets already traversed agents, queues, and intermediate storage.
- Failing to monitor exports: makes abnormal data downloads hard to detect.
- Deleting evidence immediately after exposure: can destroy information needed for incident investigation.
- Retaining support bundles indefinitely: multiplies copies and exposure duration.

## 19. Pre-Go-Live Sensitive Data Protection Checklist

1. Has sensitive data been classified and mapped across logs, traces, tickets, recordings, and exports?
2. Does every support use case have a purpose, owner, and minimal field set?
3. Do logs/traces enforce allowlists, redaction, and tests for headers, URLs, SQL parameters, exceptions, and payloads?
4. Is synthetic or masked data used to reproduce errors where appropriate?
5. Are masking, redaction, tokenization, and pseudonymization chosen to match the objective?
6. Do support roles enforce read-only, tenant/field scope, and least privilege?
7. Do JIT/break-glass workflows enforce approvals, expiry, auditing, alerts, and revocation?
8. Do ticket/chat/email/upload paths use approved channels and prohibit sending secrets?
9. Do screenshots, recordings, and support bundles enforce review/redaction, encryption, and retention?
10. Is production data prevented from being copied to environments or devices outside policy?
11. Does secret exposure have containment, rotation/revocation, and copy-location checks?
12. Do audits record who accessed what data, under which ticket, when, and with what outcome?
13. Do retention and secure deletion have owners for tickets, logs, exports, recordings, and temporary copies?
14. Have negative access, JIT expiry, export, redaction, and incident response been tested?
15. Do remaining exceptions and residual risks have owners, deadlines, and authorized risk acceptors?

Protecting sensitive data during diagnostics and user support enables operations teams to uncover root causes without creating extra data copies or excessive access rights. When data is minimized, redaction is verified, production access is scoped and time-bound, and every export is traceable, ORR has a solid basis to confirm the service can be supported safely after go-live.
