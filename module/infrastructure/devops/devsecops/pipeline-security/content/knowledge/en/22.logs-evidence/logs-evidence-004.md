# Restricting Access to Reports Containing Source Code, File Paths, or Internal Information

CI/CD reports often contain far more sensitive information than a status summary. Scanners may attach source snippets, filenames, absolute paths, repository structures, internal dependencies, hostnames, registry URLs, cluster names, account IDs, IAM configurations, command logs, or secret metadata. While these details help developers and security engineers investigate, if broadly shared via artifact downloads, dashboards, email notifications, or temporary links, they can reveal architecture and expose additional attack surfaces.

In `DEVSECOPS_PIPELINE_SECURITY`, report read permissions must be grounded in authenticated identity, relationship to the repository/project/environment, and job purpose. Data must be classified before storage or display; full reports separated from summaries; reading, exporting, and sharing restricted; object storage protected; and sensitive accesses audited. Having permission to view pipeline status does not automatically mean someone may download source snippets, raw logs, or reports containing internal information.

The goal is for the right people to view the right slices of data for the right duration, while preserving audit evidence of who accessed what, which data was viewed or exported, and under which approval mechanism.

## 1. Identifying Sensitive Data in Pipeline Reports

Secret values are not the only sensitive data. A report may contain no passwords yet still expose source paths, internal project names, network topology, or unpatched vulnerability details.

Common data categories include:

| Category | Examples | Exposure risk |
|---|---|---|
| Source content | Code snippets, diffs, file fragments, IaC templates | Exposes logic, undisclosed flaws, or implementation details |
| Repository metadata | Repo/project names, private modules, branches, commits, owners | Exposes organizational structure and internal assets |
| File paths | Absolute paths, workspace paths, home directories, mount paths | Exposes hostnames, usernames, layout, and secret/config locations |
| Infrastructure metadata | Account IDs, clusters, namespaces, subnets, internal hostnames | Aids environment mapping and target discovery |
| Dependency details | Private package names, internal registries, unreleased versions | Exposes internal components and supply-chain context |
| Security findings | Vulnerability locations, exploit paths, suppression rationale | Exposes unpatched weaknesses and defensive controls |
| Runtime/build logs | Command lines, environments, processes, API responses | May contain tokens, parameters, or operational data |
| Identity/permissions | User IDs, service accounts, roles, policy paths | Exposes principals and effective permissions |
| Secret metadata | Secret names, vault paths, versions, mount locations | Exposes where credentials are stored and how workloads access them |
| Customer/operational data | Request fragments, tenant IDs, production records | Violates privacy or contractual obligations |

Classify based on actual content and context. A file path in a public repository might be benign, whereas `/srv/runner/prod-payments/secrets/...` reveals host layout and workload names. Do not apply a single blanket label to an entire report if sections carry different sensitivity levels.

## 2. Data Classification and Access Levels

Organizations should define consistent data labels so producers, collectors, storage, and UIs enforce the same policy. For example:

| Label | Content | Default access |
|---|---|---|
| `PUBLIC` | Content approved for publication | Users appropriate for the publication purpose |
| `INTERNAL` | Operational metadata without sensitive source/secrets | Organization members with a business need |
| `CONFIDENTIAL` | Private source, internal dependencies, topology, raw findings | Authorized project/team members |
| `RESTRICTED` | Secret material, credentials, exploit details, sensitive customer data | Designated group with approval and enhanced auditing |

These are example labels and should map to your organization's data classification policy. Do not automatically assign `PUBLIC` just because a report is stored in a public project; raw logs or source snippets may inadvertently contain internal data.

Access rights should be defined per action: viewing summaries, viewing finding details, downloading raw reports, viewing source snippets, exporting evidence, sharing links, and managing retention. A user may be permitted to view a summary without being permitted to download raw artifacts.

## 3. Separating Report Summaries from Raw Reports

Not every viewer needs full scanner output. Create multiple views with different levels of detail:

- **Summary:** scan status, finding counts by severity, policy decision, and remediation owner; excludes source snippets and full paths.
- **Finding detail:** rule, finding ID, component, bounded location, and remediation guidance.
- **Restricted evidence:** raw source snippets, full paths, command output, internal URLs, IaC fragments, or original reports.
- **Forensic export:** complete dataset needed for incidents/audits, restricted to authorized personnel.

Summaries should be generated from classified and redacted data rather than hiding fields with CSS in the browser. If the raw report is sent to the client and the UI only conceals source snippets, the data has already been delivered to an unauthorized party.

Maintain the link between summaries and raw reports via report ID, version, and digest. When a raw report changes or is regenerated, the summary must indicate which version/target it summarizes.

## 4. Defining Who Can Read Which Report Types

Read permissions can vary by repository, project, environment, and data type. Reference roles:

| Role | Summary | Finding detail | Raw source/path | Export evidence |
|---|---:|---:|---:|---:|
| Project developer | Yes | Per project | Per file/repository permission | Per policy |
| Repository maintainer | Yes | Within repo scope | Per source permission and data label | May require approval |
| Security analyst | Yes | Per assigned scope | Per case/need-to-know | Per incident/audit scope |
| Platform operator | Yes | Per service ownership | Not by default | Per task and audit |
| Auditor | Yes | Per engagement scope | Time-bound read-only possible | Per engagement approval |
| External contributor | Allowed parts only | Usually restricted | Not by default | Not by default |
| Organization administrator | Per admin responsibilities | Per policy | Should not read all secrets/source by default | Enhanced auditing |

This table is only a starting model. Actual permissions must follow organizational policies, data classification, contracts, and job scope. Platform administration rights do not automatically equate to rights to read all source code or customer data.

## 5. Applying Least Privilege and Need-to-Know

Grant only enough access for users to complete specific tasks. A developer may need to view findings in files they own without downloading full raw reports for every repository in the organization.

Practices:

- Grant permissions scoped by project/repository/team rather than org-wide when unnecessary.
- Separate permissions to view summaries, details, raw evidence, and exports.
- Use managed groups/teams instead of ad-hoc individual link sharing.
- Do not grant raw reports by default to everyone able to read pipeline status.
- Revoke access when users leave a project, team, or role.
- Use read-only access for auditors and incident reviewers where appropriate.
- Do not grant direct storage bucket access if UI/APIs can enforce narrower policies.

Permissions must be evaluated at both the application layer and object storage layer. If the UI blocks a user while the bucket permits anonymous reads or any member can fetch objects via guessable URLs, application controls are insufficient.

## 6. Using RBAC for Roles and ABAC for Context

RBAC manages roles such as developer, maintainer, security analyst, and auditor. ABAC adds attribute-based conditions: repository ID, data label, environment, incident ID, employment status, or access expiration.

Example policy logic:

```text
allow read_raw_report when
  user.authenticated == true
  and user.active == true
  and user.team in report.allowed_teams
  and report.classification <= user.max_data_classification
  and report.repository_id in user.authorized_repositories
  and request.purpose in approved_purposes
```

This is pseudocode, not the syntax of a specific IAM engine. `RESTRICTED` reports may additionally require an incident/case reference, approval, recent MFA, and short duration. Do not place authorization decisions solely on the frontend; the server must enforce authorization before returning data.

## 7. Enforcing Permissions at Every Access Layer

Reports can be accessed via dashboards, APIs, CLIs, artifact downloads, object storage, email attachments, or integrations. Protecting only one path allows users to retrieve data through another.

Inventory all access paths:

- Web UI and deep links to findings.
- REST/GraphQL APIs or CI provider APIs.
- CLIs, plugins, and IDE integrations.
- Artifact download endpoints.
- Object storage URLs or signed URLs.
- Webhooks/event notifications.
- Email/chat notifications and ticket integrations.
- Exports, backups, archives, and data warehouses.
- Support bundles and incident evidence vaults.

Every endpoint must verify identity, scope, and action. A list API may return summaries, while a detail API must check raw evidence permissions. Download endpoints must re-verify permissions at download time rather than trusting that the user previously opened the summary page.

## 8. Never Relying on the UI to Hide Data

Hiding fields with CSS, JavaScript, or client-side filtering is not authorization. If the JSON response already contains source snippets or internal paths, users can read them from the network panel or by calling the API directly.

Proper controls:

- The server serializes only fields the principal is permitted to view.
- Raw report endpoints have independent authorization.
- Export services check data classification and scope.
- Search/index APIs do not return sensitive snippets to unauthorized users.
- Cached responses are partitioned by identity/scope or sensitive data is not cached.
- Error messages do not disclose out-of-scope paths, queries, or report contents.

Test with unprivileged users and inspect API responses directly. Verifying only that the UI hides fields is insufficient.

## 9. Protecting Source Snippets and Diffs

Scanners may extract source code excerpts around a finding to explain the issue. Snippets can expose business logic, internal endpoints, accidentally committed keys, or sensitive test data.

Display restrictions:

- Display snippets only to users permitted to read the corresponding source/repository.
- Limit line counts and context width to what remediation requires.
- Redact tokens, passwords, private keys, and sensitive data before rendering.
- Exclude snippets from default notifications.
- Block search engines or public indexes from indexing raw snippets.
- Audit views/exports of snippets labeled `RESTRICTED`.
- Respect file-level permissions if the organization partitions source by team.

If a source repository is deleted or a user's access is revoked, old reports should not retain snippet read access simply because the user previously had access. Finding metadata can be retained per retention policy, while re-checking permissions before displaying source context.

## 10. Handling File Paths and Workspace Paths

Absolute paths can reveal usernames, hostnames, mount points, environment names, or credential locations. For instance, `/home/runner/work/payments-prod/private-config/...` reveals far more than a repository-relative path.

Rules:

- Prefer repository-relative paths whenever sufficient to locate a finding.
- Normalize path separators and strip runner workspace prefixes.
- Redact home directories, usernames, hostnames, mount paths, and temporary directories when unnecessary.
- Never display secret mount or credential cache paths in summaries.
- Retain raw paths inside restricted evidence if needed for investigation.
- Prevent path traversal or symlink abuse when APIs fetch files by path.
- Never use client-supplied paths to access the filesystem directly.

Redaction must preserve enough information for developers to locate the file in the repository. For example, `/home/runner/work/repo/repo/src/auth/token.go` can become `src/auth/token.go`, while retaining the raw path in restricted evidence if an incident needs host layout context.

## 11. Protecting Infrastructure and Internal Information

Reports may contain hostnames, private IPs, cluster names, namespaces, cloud account IDs, internal registries, service endpoints, bucket paths, or network topology. Attackers can use this data to map systems.

Classify and display by role:

- Summaries display only normalized service/environment labels.
- Finding details may show internal resource IDs to authorized owners.
- Raw evidence with full hostnames/IPs/paths is restricted to those with an investigative need.
- Public/external reports replace internal names with aliases or non-derivable identifiers.
- Exclude internal URLs, private registry hostnames, and cloud account IDs from external notifications.

Do not redact all identifiers if doing so prevents correlation. Use stable pseudonymous IDs in summaries and keep mappings in a protected system.

## 12. Handling Secrets and Credentials in Reports

Secret scanners or log parsers may capture actual credential values. Once a report contains a token/private key, that report must be handled as sensitive credential data.

Measures:

- Redact secret values before storing them in displayable reports.
- Store finding ID, secret type, location, and a safe fingerprint instead of plaintext.
- Exclude secrets from titles, comments, emails, chat notifications, or analytics events.
- Isolate raw evidence containing secrets in a separately access-controlled vault.
- If a credential might still be valid, trigger revoke/rotate procedures; redaction does not replace revocation.
- Never put secrets in URLs, query strings, logs, or telemetry.
- Verify exports and backups are also protected.

Fingerprints must be designed so they do not become an oracle for guessing secrets. Never use unsalted hashes of passwords/low-entropy tokens as public values. Use secret types, keyed fingerprints, or references issued by the secret management system per policy.

## 13. Redacting Before Ingestion and Before Rendering

A single redaction layer is usually insufficient. Producers may emit raw output; collectors store objects; UIs render reports; export services build archives. Apply controls at appropriate stages.

Suggested processing flow:

1. Producers avoid emitting secrets to stdout/reports in the first place.
2. Collectors inspect payloads, classify, and redact known patterns before generating standard views.
3. Raw objects, if required to be kept, are stored in a restricted store with separate permissions.
4. UIs/APIs enforce per-field/object authorization before returning responses.
5. Export services re-apply classification/redaction and emit audits.
6. Notifications use only approved summaries.

Redaction must be tested with fixtures containing fake tokens, paths, private hostnames, and source snippets. Track false negatives and false positives; a single generic regex cannot catch every secret format.

## 14. Storing Raw Reports in Isolated Storage

Raw reports should be stored in buckets/containers with separate access policies, isolated from public artifacts or static site hosting. Do not keep raw evidence in the same namespace as publicly downloadable artifacts.

Requirements:

- Private-by-default; block anonymous/public access.
- IAM scoped by project/repository/data classification.
- Separate upload, read, overwrite, delete, and retention administration permissions.
- Object versioning or immutable retention for evidence requiring preservation.
- Encryption at rest and TLS in transit.
- Audit object reads, downloads, exports, policy changes, and deletions.
- Never allow untrusted runners to read reports from other runs.
- Never supply broad bucket credentials to a job that only needs to upload a single object.

If a public artifact is needed, generate a separately classified and approved copy. Never alter the raw report's ACL for convenient sharing.

## 15. Using Stable Object References and Controlling Signed URLs

Signed URLs are convenient for downloads, yet they typically act as bearer capabilities: anyone holding the URL can access the object within the URL's lifetime and scope. If logged or forwarded, access can leak unintentionally.

Practices:

- Prefer authenticated download endpoints that check the user on every request.
- If using signed URLs, set short TTLs, read-only methods, and single-object scopes.
- Never allow prefix/bucket-wide access when only one report is needed.
- Never put signed URLs in email/chat logs when login-gated links can be used.
- Do not log query strings containing signatures/tokens into broadly visible access logs.
- Limit usage counts or durations if supported by storage.
- Audit signed URL issuance and the requesting principal.
- Revoke or invalidate leaked links if supported by the platform.

Do not treat signed URLs as a substitute for durable authorization. Verify user permissions before issuing the URL; URLs must not outlive the access need.

## 16. Preventing IDOR and Cross-Project Report Access

Insecure Direct Object Reference occurs when an API allows swapping report IDs, artifact IDs, or run IDs in a URL without verifying ownership/scope. Hard-to-guess IDs do not replace authorization.

Checks:

- Every detail/download request verifies the principal has permissions on the object's project/repository.
- Object lookups enforce tenant/org boundaries before querying contents.
- Do not trust client-supplied `project_id` or `repository_id` without matching against the object.
- Export, preview, and raw download APIs apply the same or stricter policies than detail APIs.
- Error responses do not leak whether an object exists in another tenant if policy requires concealment.
- Background export workers preserve the user/tenant authorization context.

Test by swapping run/report/artifact IDs across two projects, two tenants, and two environments. Test APIs, UIs, downloads, and search endpoints alike.

## 17. Isolating Tenants, Organizations, and Repositories

A centralized CI system may serve multiple tenants or organizations. One repository's reports must never appear to another repository simply because they share a scanner or storage bucket.

Design:

- Tenant/project/repository scope is a mandatory metadata attribute.
- Every object reference carries an owner scope that clients cannot override.
- Storage prefixes or partitions are not the sole control; IAM must isolate tenants.
- Search/index queries always inject tenant filters server-side.
- Cache keys include tenant, principal/scope, and report version.
- Export bundles never mix data across tenants without explicit approval.
- Cross-tenant support/admin access requires a ticket, purpose, and audit.

Verify secondary paths too, such as autocomplete, search suggestions, count endpoints, and dashboard aggregates. An API might withhold raw reports yet still leak repository names or finding counts of another tenant.

## 18. Protecting Search and Indexing APIs

Search indexes often store snippets, paths, rule descriptions, and metadata to speed up queries. If an index is shared more broadly than raw storage, it becomes a data leak vector.

Controls:

- Index per tenant/project and enforce ACL filters at query time.
- Avoid indexing secret values or raw source snippets unless necessary.
- Separate searchable fields from display/restricted fields.
- Never return autocomplete suggestions from objects the user is unauthorized to view.
- Reindex or update ACLs when repository permissions change.
- Expire/delete index entries in sync with raw object retention.
- Audit sensitive queries and bulk result exports.
- Test for query injection and filter bypasses in the search service.

Do not rely solely on browser filtering. The search backend must enforce scope and check permissions before returning results or snippets.

## 19. Caching and Cross-User Leakage Risks

Caches can serve user A's report to user B if cache keys omit scope or responses are marked public. CDNs, reverse proxies, browser caches, and application caches all require scrutiny.

Measures:

- Set `Cache-Control: private, no-store` for raw/restricted reports where appropriate.
- Do not cache authenticated responses in shared proxies unless partitioned by principal/scope.
- Cache content-addressed immutable objects by digest only if authorization is still checked before access.
- Include tenant/project/report version in cache keys.
- Invalidate caches when permissions are revoked or report classification changes.
- Never place raw reports in public CDNs.
- Test signing in with two differently privileged users on the same browser/session and through proxies.

An object with an immutable digest can still be sensitive. Content-addressed storage protects content identity, not read authorization.

## 20. Access Through Notifications and External Integrations

Email, chat, ticketing, and webhooks typically reach broader audiences than a CI project. Never send raw reports or bearer capability links into these channels by default.

Notifications should contain:

- Repository/project alias appropriate for the recipients.
- Run/report ID and overall status.
- Finding counts/severities if permitted by policy.
- A link back to the system requiring login and re-authorization.
- Owner/team and remediation reference.

Avoid sending:

- Source snippets or full file paths.
- Raw scanner reports, command outputs, or IaC fragments.
- Internal hostnames, IPs, registry URLs, or secret paths.
- Tokens, long-lived signed URLs, or attachments containing evidence.
- Other tenants' data or unnecessary personal information.

Before dispatching notifications, resolve recipients from current project/team memberships. Do not use stale recipient lists if memberships have changed.

## 21. Controlling Exports and Bulk Downloads

Exports can bundle multiple reports, source snippets, and metadata into an archive easily shared outside the system. Export capability must be treated as a distinct permission, typically more sensitive than viewing a single finding.

Export policies should specify:

- Who may export and for which data labels.
- Project/repository/environment scope.
- Purpose, ticket/case reference, and required duration.
- Which fields are included in the archive and which must be redacted.
- Maximum object sizes/counts and rate limits.
- Encryption, destination, and recipient allowlists.
- Expiry/retention of export objects.
- Audit events, approvers, and download/access events.

Do not allow an export API to accept an arbitrary list of report IDs and skip per-object authorization. Verify scope on every object and evaluate the combined policy decision before generating the archive.

## 22. Emergency Access and Break-Glass Procedures

Incident responders may need raw source/paths/reports to investigate. Emergency access should be time-bound, narrowly scoped, and heavily audited.

Break-glass access should require:

- Incident/case ID and justification.
- Strongly authenticated user identity, with MFA if supported.
- Specific repository/report/object scope.
- Data classification and intended use.
- Independent approver when conditions allow.
- Automatic expiration and read-only access by default.
- Auditing of all views, downloads, exports, and shares.
- Post-incident review and access revocation.

Do not use break-glass to grant indefinite read access to all reports. If a responder needs additional scope, submit a new request with a clear justification.

## 23. Approval Workflow for Exporting Restricted Data

For reports containing source snippets, internal paths, or customer data, exporting outside the system requires prior review:

1. Identify the requester, recipient, and purpose.
2. Identify report ID/version, data classification, and repository owner.
3. Verify the recipient has valid authorization and data-sharing agreements.
4. Select required fields and redact unrelated portions.
5. Obtain owner/security/legal approval per policy.
6. Generate an encrypted archive and restrict recipient/destination.
7. Record digest, expiry, approver, and audit reference.
8. Confirm receipt by the recipient through approved channels.
9. Track expiry/deletion or legal holds.

Do not email raw files simply because the recipient has a corporate email domain. Check the recipient's clearance/classification and project scope.

## 24. Protecting Data When Generating Reports and Logs

The best access control begins with reducing sensitive data generated at the source. Scanners, build tools, and scripts should avoid embedding entire files, environments, or command outputs in reports when only a finding location is needed.

Producer practices:

- Configure scanners not to capture source snippets if unnecessary.
- Limit context lines and exclude sensitive file types from attachments.
- Redact path prefixes, tokens, query parameters, and customer identifiers.
- Avoid enabling debug/verbose modes on production jobs unless justified and time-bound.
- Never dump environments, process arguments, or secret mounts.
- Use report schemas carrying field classification and sensitivity metadata.
- Separate raw output from summary/notification output.
- Test reports with fixtures containing synthetic sensitive data.

If a producer does not support classification, the collector must assign labels based on source, scanner type, and detected contents; uncertain cases should be treated more restrictively until reviewed.

## 25. Classifying by Individual Finding and Field

A single report can contain both public and internal findings. Classifying only at the whole-report level may be too broad or too loose. Sensitivity can be assigned per finding/field:

- Rule ID and severity: usually viewable within project scope.
- File path: repository-relative or restricted absolute path.
- Source snippet: confidential/restricted per repository policy.
- Secret finding: restricted, never displaying the value.
- Internal URL/hostname: confidential or restricted depending on exposure.
- Remediation guidance: can be displayed more broadly if it does not leak topology.
- Customer data: restricted and may require stronger redaction.

If the UI supports field-level authorization, the server must enforce it before serialization. Otherwise, produce separate report derivatives per classification and store them separately. Never mix sensitive fields into one JSON response and expect the client to hide them.

## 26. Handling Reports from Pull Requests and Forks

Pull requests from forks can generate reports based on externally controlled source. Never let external contributors read reports from other repositories or abuse report endpoints to inspect raw internal paths.

Controls:

- Scope reports by repository/project and PR ID.
- Do not expose secrets or internal runner paths in public comments.
- Public check summaries display only approved information.
- Raw reports are restricted to authorized maintainers/security teams.
- Never allow fork jobs to write into protected-branch storage namespaces.
- Validate links/attachments generated from untrusted sources.
- Never render HTML/Markdown from reports without sanitization.
- Separate candidate reports from authoritative reports of protected workflows.

When a PR is merged or closed, report retention and access must follow policy. Do not leave external contributors with access after collaboration ends.

## 27. Sanitizing Rendered Content and Export Files

Reports may contain Markdown, HTML, ANSI escape sequences, terminal control codes, or attacker-crafted filenames. Direct rendering can cause XSS, content spoofing, information hiding, or malicious links.

Requirements:

- Escape HTML and sanitize Markdown using an allowlist.
- Never execute scripts, macros, or embedded content from reports.
- Block `javascript:` and disallowed URL schemes.
- Render source paths and commands as encoded plain text.
- Restrict external links and warn when leaving the system.
- Do not auto-open attachments or preview active content.
- Keep raw evidence in separate storage; the UI uses safe derivatives.
- Guard against CSV formula injection when exporting tabular data.

Sanitization does not replace authorization. Sanitized content can still carry internal information that a user is unauthorized to read.

## 28. Preventing Leakage Through Error Messages and Debug Traces

Failing APIs may return absolute paths, SQL queries, object storage URIs, hostnames, or raw scanner responses. Ordinary users do not need these details.

Design:

- Return generic error codes/messages to clients.
- Log stack traces and diagnostic details to restricted operational logs.
- Never include raw filesystem paths or query strings in public responses.
- Redact tokens and internal endpoints in exceptions.
- Do not disclose cross-tenant object existence if policy requires concealment.
- Correlate errors with a request ID so authorized responders can look them up.

Test missing files, permission denials, unavailable object storage, and parser failures. Error responses must never inadvertently return report contents or full paths.

## 29. Auditing Report Views, Downloads, and Shares

For `CONFIDENTIAL` or `RESTRICTED` reports, you need to know who accessed them and what action they took. Auditing need not record every scroll event, but must capture security-relevant actions.

Events should include:

- Actor ID/type and authenticated session reference.
- Report/object ID, version/digest, and data classification.
- Action: view detail, view source snippet, download, export, share, generate signed URL, or delete.
- Project/repository/tenant scope.
- Purpose/case/ticket reference if required.
- Authorization decision, policy version, and approver.
- Timestamp, request ID, client/app identity, and outcome.
- Bytes/objects exported where applicable.

Do not log source snippets or secret values in access audits. Audits only need metadata for traceability. Access logs must be protected from users who only have report read permissions.

## 30. Monitoring for Anomalous Access

Certain indicators can signal unauthorized report scraping or privilege abuse:

- Users bulk-downloading reports outside their normal project scope.
- Repeated requests for report IDs belonging to other tenants/projects.
- Downloading raw reports immediately after receiving temporary access.
- Signed URLs used from unusual clients/contexts.
- Export archives showing sudden spikes in size or object count.
- Users reading source snippets or internal paths without a project/case relationship.
- Service accounts reading reports unrelated to their own jobs/runs.
- Spikes in authorization denials or enumeration requests.
- Continued access attempts after a user was removed from a team.

Alerts must include actor, object scope, action, and request ID, without raw report content. Distinguish legitimate investigations via case IDs/approvals and appropriate baselines.

## 31. Revoking Access and Handling Shared Links

Access permissions must be re-evaluated when users leave teams, repositories change owners, incidents close, or reports are reclassified.

Steps:

- Revoke group/team memberships and direct grants.
- Revoke sessions/tokens or signed URLs if supported by the platform.
- Invalidate caches holding sensitive data.
- Review export/download history during the window access was active.
- Revoke external shares and verify recipients/destinations.
- Move raw reports to restricted storage if classification increases.
- Preserve audit records of prior permissions and revocation timestamps.

Do not delete audit history when revoking access. If exported files have already been downloaded, revoking source-system permissions does not delete copies; follow procedures to ask recipients to delete/return them and record outcomes.

## 32. Periodic Access Reviews

Report read permissions accumulate via project memberships, nested groups, direct grants, support roles, and break-glass access. Review periodically to remove unneeded permissions.

Reviews should check:

- Who can view summaries, finding details, raw reports, and exports.
- Whether access stems from groups, roles, direct grants, or temporary approvals.
- Whether users/service accounts are still active and still have owners.
- Whether repository/project/environment scopes match current duties.
- Whether raw evidence access matches data classification.
- Whether signed URLs, share links, and export objects remain active.
- Whether cross-tenant admin/support access has valid cases/audits.
- Unusual accesses or unused permissions within policy windows.

Record the reviewer, timestamp, retain/revoke decisions, and remediation tickets. Do not review only user lists; check permission inheritance and integration/service account permissions as well.

## 33. Retention and Secure Deletion of Sensitive Reports

Raw reports may be needed for audits or incidents, but should not be kept indefinitely. Retention must align with data classification, source retention, regulations, and investigative needs.

Policies should define:

- Retention periods for summaries, finding details, raw reports, and export derivatives.
- Extended periods during incidents/legal holds.
- Who may alter retention or delete objects.
- How to delete objects, versions, replicas, caches, and search indexes.
- How to handle backups and immutable retention.
- How to retain digests/metadata/references after raw objects expire.
- Audit events for expiration/deletion and verification results.

Deleting an object from the UI does not guarantee deletion from bucket versions, backups, CDN caches, or search indexes. Deletion procedures must cover replicas where feasible and document technical limitations.

## 34. Responding to Report Exposure Incidents

When a report or signed link is discovered to have been shared outside intended boundaries:

1. Identify the report/object ID, version/digest, and data classification.
2. Determine who could access it, who accessed/downloaded it, and the exposure window.
3. Revoke leaked signed URLs, share links, or permissions.
4. Block public access and inspect object ACLs/storage policies.
5. Invalidate caches/CDNs/indexes per supported mechanisms.
6. Identify exposed contents: source, paths, internal URLs, secrets, customer data, or permission metadata.
7. If secret values were exposed, revoke/rotate credentials and investigate usage.
8. Instruct external recipients to delete copies per procedure and record confirmation.
9. Preserve access logs, object versions, and exposure evidence.
10. Fix the policy, endpoint, or notification flow that caused the incident.

Do not just change an ACL and close the incident. Determine whether data was downloaded, cached, or forwarded, and whether any credentials require revocation.

## 35. Testing Access Controls and Leak Prevention

Testing must cover both authorized access and denied access:

- Project users can view reports within their proper scope.
- Users from other projects cannot access reports by swapping IDs.
- Users with summary-only access cannot fetch raw reports via APIs/downloads.
- Fork contributors cannot read source snippets/internal paths.
- Search/autocomplete does not return out-of-scope objects.
- Caches do not serve another user's/tenant's responses.
- Expired signed URLs or wrong objects/methods are denied.
- Exports enforce authorization on every object.
- Notifications contain no raw snippets, secrets, or internal paths.
- Revoked memberships lose access across old sessions/caches per policy.
- Break-glass grants expire automatically and generate complete audits.
- Secret fixtures are redacted across UI, API, exports, and logs.
- Malicious HTML/Markdown in reports is sanitized before rendering.
- Audits record views/downloads/exports/shares without storing sensitive content.

Run tests with canary accounts and synthetic data. Never test by sharing raw production reports with unauthorized users.

## 36. Example Report Access Policy

This YAML example illustrates separating summary, detail, raw evidence, and export permissions:

```yaml
apiVersion: evidence.example.internal/v1
kind: ReportAccessPolicy
metadata:
  name: pipeline-report-access
spec:
  defaults:
    classification: CONFIDENTIAL
    anonymousAccess: false
    publicCache: false
  actions:
    summary.read:
      roles: [developer, maintainer, security_analyst, auditor]
      scope: repository_membership
    finding_detail.read:
      roles: [developer, maintainer, security_analyst]
      scope: authorized_repository
    source_snippet.read:
      roles: [maintainer, security_analyst]
      requireSourcePermission: true
    raw_report.download:
      roles: [security_analyst, incident_responder]
      requireCaseReference: true
      maxGrantMinutes: 60
    evidence.export:
      roles: [incident_responder, auditor]
      requireApproval: true
      requireDestination: true
```

Schema and role names are illustrative only. Map them to a real IAM/authorization engine, defining inheritance, deny precedence, user deactivation, and tenant scope. Do not rely on a policy file inside an application repository if contributors themselves can edit the policy protecting their own reports.

## 37. Example Field-Level Authorization Logic

A report may return different fields per principal. Pseudocode example:

```text
summary = load_report_summary(report_id)
response = {
  report_id: summary.id,
  scan_status: summary.scan_status,
  finding_counts: summary.finding_counts,
  policy_decision: summary.decision
}

if authorize(user, "finding_detail.read", summary.repository_id):
    response.findings = load_safe_finding_details(report_id)

if authorize(user, "source_snippet.read", summary.repository_id)
   and authorize_source_permission(user, summary.repository_id):
    response.source_context = load_redacted_source_context(report_id)

if authorize(user, "raw_report.download", report_id):
    response.raw_report_link = issue_short_lived_download_reference(report_id)

return response
```

This is pseudocode. Each `authorize` check must verify user state, tenant, project, classification, and policy version server-side. Download links must re-check permissions upon use; never include raw report URLs in summary responses for unauthorized users.

## 38. Managing Sensitive Data in Dashboards

Aggregate dashboards may show finding counts, repositories, owners, and release states across multiple projects. Aggregate metrics can still reveal internal information, such as secret project names or when a critical vulnerability was discovered.

Design:

- Scope dashboards by organization/team/project membership.
- Hide or alias sensitive projects/repositories for viewers outside owners.
- Restrict drill-downs to raw reports under a separate policy.
- Prevent CSV/JSON exports from bypassing dashboard filters.
- Never cache aggregates across tenants without partitioning.
- Audit drill-downs and exports of sensitive data.
- Avoid showing source paths or internal hostnames in default tooltips.

Aggregate does not mean public. Evaluate inference risks from small counts, combined filters, or time series before allowing broad sharing.

## 39. Controlling Integration and Service Account Permissions

Integrations may read reports to create tickets, send chat alerts, or update dashboards. These service accounts require dedicated scopes rather than using developer credentials.

Check:

- Integration owner team and purpose.
- Repository/project scope and maximum data classification.
- Permitted fields and excluded fields.
- Export/share permissions vs. summary-read only.
- Token/identity TTL, rotation, and last-used time.
- Destination/recipient allowlists.
- Audit events for API reads and outbound transfers.
- Behavior when an integration is disabled or its owner changes.

Do not grant organization-wide report read permissions to a bot that only creates tickets for a single repository. If an integration needs raw details, require a case-specific scope and log audits.

## 40. Report and Raw Evidence Protection Checklist

Before publishing reports or opening access, verify:

- [ ] Reports are classified by source snippets, paths, infrastructure metadata, and secret contents.
- [ ] Summaries are separated from raw reports and contain no restricted fields.
- [ ] Server-side authorization verifies user, tenant, project, repository, and action.
- [ ] View, detail, snippet, download, and export permissions are separated.
- [ ] Raw object storage is private-by-default with encryption and auditing.
- [ ] API, UI, CLI, search, export, and download enforce the same policy.
- [ ] Source snippets are shown only to users with corresponding source permissions.
- [ ] Absolute paths and internal hostnames are redacted or restricted.
- [ ] Secret values do not appear in standard reports or notifications.
- [ ] Caches/CDNs do not leak data across users/tenants.
- [ ] Signed URLs have short TTLs, specific object/method scopes, and audits.
- [ ] Exports specify purpose, recipient, approval, and retention.
- [ ] Dashboard aggregates do not expose out-of-scope projects/findings.
- [ ] Access audits record views/downloads/exports/shares without storing raw content.
- [ ] Retention, legal holds, and deletions cover objects/indexes/caches/backups appropriately.

## 41. Review and Data Exposure Response Checklist

Periodically or after an incident, verify:

- [ ] Memberships, direct grants, nested groups, and service accounts have accurate owners.
- [ ] Break-glass grants have expired and undergone post-incident review.
- [ ] External shares, signed URLs, and export objects are no longer valid beyond need.
- [ ] Access logs show actor, object, action, scope, and authorization result.
- [ ] Alerts exist for bulk downloads, cross-tenant lookups, and anomalous access.
- [ ] Redaction fixtures are tested across UI, API, exports, and notifications.
- [ ] IDOR, search filters, cache isolation, and object storage ACLs are tested.
- [ ] Exposed reports are quarantined/permission-restricted and caches/indexes are cleared.
- [ ] Secrets exposed in reports are revoked/rotated and access audits reviewed.
- [ ] External recipients have been instructed to handle copies per procedure.
- [ ] Evidence, object versions, access logs, and incident timelines are preserved.
- [ ] The policy/endpoint/notification flaw causing the incident is fixed and retested.

## 42. Operating Principles

Classify reports by their actual contents, especially source snippets, absolute paths, internal hostnames, private dependencies, permission metadata, and secrets. Separate summaries from raw evidence; enforce server-side authorization across every access path; assign distinct permissions for finding details, source context, downloads, exports, and shares. Protect object storage, search indexes, caches, dashboards, notifications, and integrations under the same tenant/project scope.

Prefer repository-relative paths, redact secrets and unnecessary infrastructure details, keep raw evidence in restricted storage, and audit all sensitive access actions. Signed URLs must be short-lived and object-scoped; exports require purpose, recipient, approval, and retention. Review permissions periodically, revoke sessions/links when needed, and maintain response procedures when reports are exposed. Never treat hiding fields in the UI or using hard-to-guess IDs as authorization. Consider reports protected only when APIs, storage, caches, exports, and sharing channels all enforce the policy.
