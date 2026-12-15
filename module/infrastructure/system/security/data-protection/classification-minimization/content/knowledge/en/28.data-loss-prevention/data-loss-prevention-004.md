# Preventing Data Printing: Data Loss Prevention Controls for Physical and File Printing Flows

A support agent is authorized to view a customer record in an internal application. They click **Print**, the operating system sends the document to the print spooler, and then routes it to a shared office printer. The document—containing email addresses, transaction IDs, and sensitive notes—is left behind in the output tray. In another scenario, a user selects **Print to PDF**, saves an unmanaged copy in a personal folder, and sends it via a chat application or an external cloud account.

Both are **flows where data leaves its original managed boundary**. Granting only application read access, masking a field on screen, or encrypting the database is not enough to stop printing to paper, exporting to files, and spreading copies.

**Preventing data printing (Print Data Loss Prevention, or Print DLP)** is a set of policies and controls that **prevent, restrict, warn on, or conditionally allow** a person or workload to send data to a physical printer, virtual printer, PDF, or remote printing flow. Decisions must consider **purpose of use, data classification, asset, fields/records, actor, device, print destination, and task state**, rather than relying solely on the Print button.

This lesson belongs to the **Data loss prevention** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides the design of data classification and minimization policies—from inventory, sensitivity labels, processing purposes, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

After this lesson, learners can:

- Distinguish **viewing, downloading, exporting, physical printing, virtual printing, and screen capturing** within a data leakage threat model.
- Describe the path of a print job across **application, browser/desktop, OS, driver, spooler, print server, network, printer, and paper tray**.
- Build a **classification–role–purpose–device–destination–action** policy with `DENY`, `ALLOW`, `APPROVAL`, `SECURE_RELEASE`, and `MONITOR` outcomes.
- Coordinate **RBAC/ABAC, endpoint DLP, device management, print servers, VDI, and applications** rather than expecting one control layer to cover every path.
- Design **field omission, report projection, redaction, watermarks, secure print release, volume limits, and file/spool lifecycles** aligned with purpose.
- Identify control limitations regarding **Print to PDF, remote printing, BYOD, USB printers, photographing paper, and bypass paths**.
- Write YAML policies, pseudocode, Java/Spring Boot examples, Mermaid diagrams, audit events, test matrices, and incident runbooks.
- Evaluate effectiveness using **end-to-end tests, out-of-scope print counts, uncollected printouts, residual copies, and handling evidence**.

> **Scope:** "Preventing data printing" here refers to **DLP for printing documents to paper or files**; it does not refer to programming bugs that write sensitive data into `print()`, stdout, or application logs. Logs are a related flow that may be affected, but they have dedicated safeguards. Example policies and retention periods are technical illustrations, not universal legal rules.

## 1. Why is document printing a data leakage channel?

An employee authorized to view information does not necessarily have a valid reason to **create a paper or file copy**:

- Paper sheets are left behind on trays or shared printers.
- Unauthorized individuals pick up printouts sent to the wrong printer.
- **Print to PDF** files are saved outside managed repositories, uploaded, or sent away.
- Print spool files, driver caches, print-server queues, or printer hard drives retain sensitive data.
- Users print multi-page documents, multiple copies, or print repeatedly to harvest data.
- A document export workflow is abused to bypass an already-controlled Download button.
- Data inside the document is unclassified, or labels disappear during rendering.
- Watermarks/labels fail to appear on the final page or vanish during format conversion.

**A printout is a new copy**, with its own location, custodian, purpose, permissions, and lifecycle. You cannot assume the source data's retention policy automatically makes paper copies disappear.

### 1.1. Goals of print DLP

1. **Prevent printing when unnecessary for the purpose**, especially for sensitive data or large volumes.
2. **Minimize content before printing**: omit fields, generate aggregates, or produce slips with only required data.
3. **Restrict who prints and where**: identity, tenant, case, and managed printers.
4. **Control paper release**: authenticate the recipient at the device and prevent unattended pages.
5. **Protect temporary and derived copies**: PDFs, spools, caches, printers, and print servers.
6. **Produce evidence**: print decisions, page counts, printer, purpose, policy version, and release outcomes.
7. **Preserve legitimate business operations**: avoid blocking all approved record/voucher printing.
8. **Limit the impact of bypass paths** through independent controls.

### 1.2. Do not conflate operations

| Operation | Data Behavior | Supplementary Controls |
|---|---|---|
| **View** | Read inside application | RBAC, tenant, field/record scope |
| **Download** | Receive a file on device | File/export policy, device DLP |
| **Export** | Generate shareable data | Approval, field allowlist, recipient, and retention |
| **Physical print** | Create a physical copy | Print policy, secure release, tray and paper shredding |
| **Print to PDF** | Create a file from the print rendering path | Virtual printer control, output file, storage/sharing DLP |
| **Remote printing** | Route job across environments | VDI/remote policy, destination mapping |
| **Image capture** | Use screenshot/camera | Device/app restrictions, environment, training; never promise absolute blocking |
| **Copy/paste** | Move data via clipboard | Endpoint/clipboard controls where appropriate |

**Disabling the Print button** does not prevent Download → open in another app → Print. Policies must address the **full data path and equivalent methods**.

## 2. Lifecycle of a print job

A typical path, depending on OS and product:

~~~mermaid
flowchart TD
    A["User/workload accesses data"] --> B["Application checks separate view/print permissions"]
    B --> C["Generate print view / PDF / document"]
    C --> D["Client/browser/desktop print API"]
    D --> E["OS print subsystem + driver"]
    E --> F["Print spooler / local temp files"]
    F --> G["Print server / queue (if present)"]
    G --> H["Network / protocol / print device"]
    F --> H
    H --> I["Printer memory/disk"]
    I --> J["Paper tray / secure release"]
    D --> K["Virtual printer: Print to PDF / XPS / file"]
    K --> L["Local file / sync / sharing"]
    J --> M["Paper copy used / destroyed"]
~~~

Some systems send jobs directly from the application or rendering service to the printer without traversing every step above. **Survey the actual path** rather than treating an illustrative diagram as proof of an active print server control.

### 2.1. Policy enforcement points in time

- **Before generating the document:** should a printable copy be created at all? What should it include?
- **Before submitting the job:** are actor, role, purpose, classification, device, and destination valid?
- **In spool/queue:** where is data stored, who can read it, and are encryption/ACLs/TTLs enforced?
- **Before paper exits:** is PIN/badge/secure release needed so the recipient stands at the device?
- **Post-print:** metadata, temp files, PDF outputs, unattended pages, and destruction workflows.

If controls run only when the user clicks a frontend button, the entire downstream flow may escape oversight.

### 2.2. What does "print completed" mean?

Distinct states:

| State | Possible Meaning |
|---|---|
| **REQUESTED** | User requested printing |
| **AUTHORIZED** | Policy permitted the action within scope |
| **RENDERED** | Printable output generated |
| **SPOOLED** | Job sits in queue or temporary file |
| **SUBMITTED** | Sent to subsystem/print server |
| **RELEASED** | Recipient authenticated or job released at device |
| **DEVICE_PRINTED** | Device reported processing/printing per verification capability |
| **PAPER_COLLECTED** | Right person collected the paper, if tracked by a workflow |
| **CANCELED/FAILED** | Job canceled/failed; temporary files may still remain |
| **UNVERIFIED** | Insufficient telemetry to conclude |

A device reporting **PRINTED** does not prove the right person collected the paper from the tray.

## 3. Classification does not automatically grant print permissions

Classification determines risk level, while print permission depends on **valid purpose and data scope**.

| Illustrative Label | Print Evaluation Direction | Must Not Infer |
|---|---|---|
| **Approved PUBLIC** | May permit printing per publication policy | All unlabeled data is PUBLIC |
| **INTERNAL** | Managed devices, work scope, copy limits | Any employee can print any document |
| **CONFIDENTIAL** | Default DENY, or approval/secure release by use case | View permission implies print permission |
| **SECRET** | Strictly restricted, tightly controlled exceptions | Watermark alone justifies printing |
| **PERSONAL_CONTACT** | Omit/mask from reports not needing emails | Masking a few digits anonymizes data |
| **FREE_TEXT/ATTACHMENT** | Inspect content, OCR, labels, and provenance | No regex PII match means safe |
| **UNKNOWN/UNSCANNED** | Restrict/quarantine/review by risk | Allow by default to avoid disruption |

**Labels do not replace purpose authorization.** An analyst may be permitted to print an aggregate report yet barred from printing raw customer tables, even though both assets reside in the same system.

### 3.1. View, Print, Export, and Reveal permissions must be separate

Define distinct operations:

~~~text
booking:appointment:read_summary
support:ticket:read_assigned
support:ticket:print_approved_summary
report:aggregate:print
report:raw:export_approved
contact:email:reveal_for_case
data:high_classification:print_exception
print_job:approve
print_job:release
print_job:admin_queue
~~~

A role allowed to read a ticket in a browser may be denied **printing attachments**, and a print administrator managing queues has no reason to read customer contents.

### 3.2. Separation of Duties

For high-volume sensitive printouts, separate **requester**, **approver**, and **operator** when risk demands. Not every routine print job requires a second signature; decisions must align with policy and impact.

## 4. Print permission matrix by purpose and destination

| Role/Purpose | Data Type | Printable Scope | Required Controls |
|---|---|---|---|
| Customer / own documents | Documents free of out-of-scope fields | Own records only | Owner/tenant check, output minimization |
| Support agent / active case | Summary of assigned ticket | Print when workflow requires | Field allowlist, approval if needed |
| Support lead / escalation | Scoped case contents | Conditional print | Team/record scope, watermark, secure release |
| Report viewer / analytics | Aggregate metrics | Print aggregate reports | No raw emails/notes |
| Report builder / reporting | Post-projection data | Print within approved report scope | Schema/record scope and reviewer |
| Security analyst / incident | Case-scoped evidence | Paper print per procedure if needed | Chain-of-custody, device and copy limits |
| Platform operator / ops | Health/metrics | Print appropriate diagrams/runbooks | Never print raw PII from DB |
| Vendor / diagnostics | Contract-scoped data | Default no print outside terms | Recipient/contract scope, managed environment |
| Retention executor / data ops | Approved manifest | No permission to print raw records | Separate execution from export/print |

This is an **illustrative matrix**, not granted entitlements. Deployment requires mapping to asset, field, record, tenant, purpose, classification, expiry, printer class, and approval evidence.

## 5. Conditions of a Print DLP decision

A policy can evaluate these variables:

| Variable | Where Verified From? | Risk If Trusting Client |
|---|---|---|
| Subject/role | Identity Provider, role assignments | User self-declares manager role |
| Tenant/team/case | Server-side resource/relationship registry | IDOR/BOLA, printing another tenant's record |
| Purpose | Purpose registry + workflow | Claiming "audit" to unlock printing |
| Data asset/fields | Data catalog and projection | Document contains newly added unreviewed field |
| Classification/category | Trusted label registry/scan | Self-downgrading label to PUBLIC |
| Destination/printer | Managed inventory + device identity | Naming a personal printer like a corporate one |
| Endpoint posture | Verified MDM/EDR/DLP agent status | Unmanaged device claims "compliant" |
| Location/network | Policy and trusted signals | IP is not device identity |
| Time/expiry | Approved access window | Temporary access cached past expiry |
| Volume/page count | Render metadata, quota/history | Splitting jobs to evade thresholds |
| Approval | Approval registry with approvers | Request payload sets `approved=true` |
| Output transformation | Versioned renderer/redactor | PDF retains unremoved hidden text layer |

An illustrative condition:

~~~text
ALLOW_PRINT =
    hasPermission(actor, "support:ticket:print_approved_summary")
    AND ticket.tenant == actor.verifiedTenant
    AND actor.isAssignedTo(ticket)
    AND purpose == "SUPPORT_ASSIGNED_CASE"
    AND content.fields subsetOf approvedSummaryFields
    AND classification within approvedPrintPolicy
    AND device.isManagedAndCompliant
    AND printer.isApprovedForDataClass
    AND printWindowAndApprovalStillValid
~~~

**Never use client-supplied request fields as proof of permissions or printer posture.**

## 6. Policy decisions: from deny to secure release

| Decision | Meaning | When Appropriate |
|---|---|---|
| **DENY** | Block sending document to print path | Missing purpose/permission, wrong tenant, unknown printer |
| **ALLOW** | Permit printing within approved scope | Suitable document, low risk |
| **ALLOW_REDUCED** | Print only data-reduced version | Reports not needing emails/notes |
| **REQUIRE_APPROVAL** | Await authorized decision | Batches or justified sensitive info |
| **SECURE_RELEASE** | Hold job until recipient authenticates at device | Shared printers, documents that must not sit unattended |
| **WATERMARKED_PRINT** | Stamp identity/print job ref onto printout | Deterrence/tracing, does not replace permissions |
| **MONITOR/ALERT** | Observe or alert per policy | Pilot phase, conditionally accepted risk |
| **QUARANTINE_REVIEW** | Halt when classification/format unclear | Uninspectable scanned PDF, `UNKNOWN` label |

**Monitor-only does not prevent leakage.** It helps measure impact during rollouts, but must never be described as a blocking policy.

### 6.1. Fail-closed and operational safety

When the policy engine cannot reach the classification or approval registry, never auto-permit printing sensitive data. Critical workflows may require pre-approved emergency paths with auditing and post-hoc review rather than global fail-open behavior.

## 7. Preventing printing in the application: strong for app-controlled flows

A web app can:

- Omit **Print/Export** endpoints/actions when users lack permission.
- Use a server-side renderer with a purpose-specific **output DTO**.
- Return printable versions with watermarks, classification labels, and case references when approved.
- Bound copy count, time window, tenant, and report scope.
- Issue short-lived, single-use print authorizations when genuinely required.
- Record decision metadata and release state.

However, **applications cannot rely solely on hiding the Print button** to control all printing from browsers or external tools. Once content is fully rendered on the client, users can invoke OS printing, save PDFs, capture screens, or switch browsers depending on the environment.

### 7.1. Blocking printing via CSS/JavaScript: limitations

Print CSS can render only a summary or show a notice. This is useful to **improve UX and minimize data in normal flows**, yet:

- It is not a robust security control against intentional bypass.
- It does not prevent screenshots/cameras.
- It does not protect raw HTML/JSON already delivered to the client.
- It does not cover other applications once a file is downloaded.
- It should never be cited as proof that printing sensitive information is blocked.

### 7.2. Designing print views with field allowlists

For example, the source ticket has `ticketRef`, `status`, `contactEmail`, `notes`, and `attachment`, yet the support printout needs only:

~~~json
{
  "ticketRef": "ticket-demo-204",
  "status": "IN_PROGRESS",
  "issueCategory": "DELIVERY_ERROR",
  "errorCode": "NOTIFICATION_RETRY"
}
~~~

Never fetch the entire entity and expect the client to strip `email`. **Querying a projection** and rendering the field-reduced document avoids creating unnecessary temporary copies.

## 8. Endpoint DLP: enforcement layer outside the application

**Endpoint DLP** can monitor or restrict print operations across apps on managed machines, depending on product capabilities, OS, print subsystem, and how content traverses the pipeline.

Points to verify:

1. Does it control both **physical printers** and **virtual printers/Print to PDF**?
2. Does it recognize trusted **printer destination identities** or only queue names?
3. Does it recognize supported **classification labels** or content?
4. Does it monitor browsers, Office/PDF viewers, desktop apps, and remote sessions?
5. Does it control **USB printers, network printers, print servers, and IPP** per product capability?
6. Are **BYOD/unmanaged/offline** machines in scope?
7. How does it behave when the DLP agent stops, the policy service goes offline, or drivers change?
8. Does it log **decisions and job metadata** without storing raw content?
9. Are there temporary exception policies with owners and expirations?
10. What are false positive/negative rates and operational impact?

**Never state "DLP blocks every print method" simply because an agent is installed.** Coverage must be tested across specific apps, devices, OSes, drivers, and print destinations.

### 8.1. Managed endpoints and BYOD

- **Managed endpoints:** can deploy agents, device posture, print policies, and monitoring.
- **Unmanaged/BYOD:** local print control cannot be reliably assured; restrict original content access, enforce thin clients/VDI, use projections, or deny unmanaged devices access to data requiring print blocks.
- **Offline endpoints:** understand cached policies and agent limitations when disconnected.

Never treat VPN connectivity as proof of a managed or compliant device.

### 8.2. Do not confuse DLP with EDR/MDM

MDM manages device configs, EDR focuses on endpoint threat security, and DLP enforces data policies. Commercial suites may bundle multiple capabilities, yet **each mechanism's policy must still be verified** rather than assumed from product category names.

## 9. Print servers, queues, and spoolers

Even when printing is permitted, data can persist in:

- Local spool files.
- Print-server queues.
- Temporary rendered documents.
- Crash dumps or diagnostic logs.
- Device memory/storage.
- Print job histories or preview thumbnails.
- Server backups/snapshots.
- Vendor-managed print platforms.

### 9.1. Recommended controls

| Location | Controls to Evaluate |
|---|---|
| Workstation spool | File permissions, encryption where appropriate, cleanup, agent policy |
| Print server | RBAC for queues/admins, minimal logging, patching |
| Print network transit | Transport security per protocol/device capability |
| Printer queue | Identity, quotas, routing, and job expiry |
| Printer device storage | Job retention config, admin access, wipe/reset lifecycle |
| Secure release | PIN/badge/ID, release to right person at right device |
| Paper tray | Reduce unattended pages, printer placement, hold window |
| Temp files | Owner, retention, cleanup, and verification |
| Print history | Purpose/retention-bound metadata, no raw content |

A printer with an internal hard drive or memory may retain data in job history or processing buffers. A printer displaying "queue empty" does not guarantee data vanished from every storage area.

### 9.2. Transport security does not replace access control

Even when print traffic is encrypted over the network, an employee can still print to a lobby printer by mistake. Encryption mitigates transit risks; it does not solve **right recipient and right physical copy**.

### 9.3. Administering print servers does not mean reading content

Print admins manage queues, drivers, and incidents, yet should not gain default access to raw customer data. Print server audits must restrict stored content and authorized viewers, particularly in third-party support workflows.

## 10. Secure print release and paper trays

**Secure release / pull printing** holds jobs until the recipient authenticates at the device or release point. It reduces pages left sitting in trays, though it cannot guarantee the user protects the paper afterward.

Workflow:

~~~mermaid
flowchart TD
    A["User requests print"] --> B["Authorization + classification + purpose"]
    B --> C{"Permitted?"}
    C -- "No" --> D["DENY + metadata audit"]
    C -- "Yes" --> E["Render minimal document"]
    E --> F["Hold in managed print queue"]
    F --> G["Recipient arrives at printer"]
    G --> H["Approved PIN/badge/identity"]
    H --> I{"Identity and job still valid?"}
    I -- "No" --> J["Do not release / cancel per TTL"]
    I -- "Yes" --> K["Release exact device and job"]
    K --> L["Print + record status and page count"]
    L --> M["Collect paper / govern physical copy"]
    F --> N["Uncollected job expires"]
    N --> J
~~~

### 10.1. Secure release design considerations

- PIN/badge mechanisms must resist sharing/hijacking per product capability.
- Never let jobs sit indefinitely in queues.
- Expired jobs must be purged per policy, including spool/temp copies.
- Users who left a team or lost permissions must not release queued jobs.
- If a job can be released at an alternate printer, verify that device matches the required data class.
- Printers in shared areas may need physical controls and appropriate monitoring.
- Watermarks and cover sheets do not substitute for authenticated recipients.

### 10.2. Users may still fail to collect pages

If a device reports **job completed** without knowing who picked up the paper, audits must record only that exact level of evidence. Pair with tray sweeps, secure shred bins, and unattended-page reporting instead of assuming completed = delivered to authorized person.

## 11. Print to PDF and virtual printers

**Print to PDF** renders content into a file—an **electronic copy**, not paper. A policy banning physical printers while allowing arbitrary virtual printers lets data leave managed storage effortlessly.

Risks:

- PDFs saved to personal folders and auto-synced to the cloud.
- Users picking alternate virtual printers instead of the default PDF tool.
- Apps rendering files before the user chooses a destination.
- PDFs carrying hidden text layers, metadata, attachments, links, or unnecessary data.
- Printed files later uploaded/emailed/chatted to out-of-purpose recipients.
- Source watermarks/labels stripped from PDF output.

### 11.1. Policy strategy

- Treat **Print to PDF** as a **file export** with its own policy.
- For sensitive data, generate PDFs only via **approved server-side exports** where scope can be enforced.
- Endpoint policies can block supported virtual printers; **verify actual coverage** rather than relying solely on printer names.
- Output files should carry classification, owner, purpose, recipient, and retention.
- Never generate intermediate PDFs without a real use case.
- Treat **Save As, Download, screenshots, clipboard, and remote printing** as related flows requiring separate controls.

**You cannot block every way of reproducing on-screen information via print configuration alone.** DLP provides layered risk reduction, not an absolute promise.

### 11.2. Watermarks do not replace redaction

A PDF containing an out-of-purpose email stamped with **CONFIDENTIAL** still exposes that email. Omit unneeded fields before rendering, then consider watermarks for tracing/deterrence.

## 12. VDI, remote desktop, and remote printing

In VDI/remote desktop environments, paths may include:

- Printing from remote apps to local machine printers.
- Printer redirection from session to endpoint.
- Universal print drivers or cloud print services.
- Clipboard and drive redirection.
- Local screenshots/recordings and file uploads via client.
- Policies enforced on server sessions, client endpoints, or both.

A system should never block printing inside VDI while leaving **print redirection** open to unmanaged personal printers.

### 12.1. Design questions

1. Is the actor authorized to access the document by tenant/case?
2. Which data classification policy governs the VDI session?
3. Is printer redirection enabled for that data class?
4. Is the local endpoint managed and running DLP?
5. Is the job rendered/spooled on the server or client?
6. Can **Print to PDF** save onto the local device?
7. When the session ends, how are temp/spool files cleaned up?
8. Can evidence be collected from remote print servers and endpoints?

You may **disable redirection** for sensitive sessions and provide a managed secure-release print service for approved needs. Test every choice on the exact VDI platform.

## 13. Classification and data minimization in printouts

A printout intended solely for **reconciling appointment status** does not need:

- Full email addresses/phone numbers.
- Free-text notes containing sensitive data.
- Session tokens, API keys, headers, or debug details.
- Home addresses when the purpose requires only an order ID.
- Data from other tenants.
- Unrelated edit histories.
- Out-of-scope attachments.

### 13.1. Dedicated print views

Instead of printing full detail pages, design:

- **Appointment summary:** reference ID, date/time, status, service name.
- **Incident technical sheet:** error code, service version, request reference.
- **Monthly report:** approved aggregate figures.
- **Case-specific evidence:** fields required for investigation, with approval and chain-of-custody when required.

Maintain distinct templates with explicit **field allowlists** and labels. A template needing 4 fields should never fetch dozens of PII fields and try to strip them post-PDF generation.

### 13.2. Free text and attachments

When printouts include free-text notes or attachments, field-name checks alone fail. Content classification, proper redaction, scanning, and sensitivity-based review are needed. For PDFs, black boxes drawn over text do not prove text was removed from the output text layer.

### 13.3. Printout metadata

A printout may require:

- Classification and purpose.
- Safe document ID and version.
- Requester/department per policy.
- Page numbers or copy sequence numbers.
- Generation timestamp and handling status.
- Handling instructions for retention/handoff/destruction.

Never put emails, personal IDs, or case secrets directly into watermarks merely for tracing convenience. **Watermarks themselves can become a disclosure source.**

## 14. Page limits, copy limits, and bulk print prevention

Do not simply block jobs exceeding N pages: an actor can split them into smaller jobs if permitted.

Practical controls consider:

- Pages per job and copies per job.
- Number of jobs within an approved window.
- Volume by actor, role, tenant, asset, and sensitivity.
- Repeated prints of the same data.
- Batch printing or anomalous sustained access.
- Purpose and approval for bulk printing.
- Ability to retrieve and cancel unreleased jobs.

Volume limits **do not replace per-record authorization**. Printing a single page containing a secret can be riskier than dozens of public pages.

## 15. YAML: data- and purpose-bound print DLP policy

The template below is an **illustrative schema proposed by this lesson**, not native configuration for Windows, macOS, Linux, MDM, DLP vendors, or print servers. References must link to real registries and approvals in deployment.

~~~yaml
policy_id: BOOKING_PRINT_DLP_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-security-data-owner
policy_version: 1
state: APPROVED_EXAMPLE

inventory:
  asset_catalog_ref: BOOKING_DATA_CATALOG_V3
  classification_registry_ref: BOOKING_LABELS_V3
  purpose_registry_ref: BOOKING_PURPOSES_V2
  managed_printer_registry_ref: ENTERPRISE_PRINTERS_V2
  managed_endpoint_registry_ref: ENDPOINT_POSTURE_V2

defaults:
  unknown_user_or_role: DENY
  unknown_asset_or_label: RESTRICT_AND_REVIEW
  unknown_purpose: DENY
  unknown_printer: DENY
  unmanaged_endpoint_sensitive_print: DENY
  unknown_virtual_printer: DENY
  unscannable_content: QUARANTINE_AND_REVIEW
  no_implicit_view_to_print_permission: true
  no_client_asserted_approval: true

operations:
  - PRINT_PHYSICAL
  - PRINT_TO_FILE
  - PRINT_REMOTE
  - PRINT_BULK
  - RELEASE_JOB

policies:
  APPOINTMENT_SUMMARY:
    purpose_id: SERVE_APPROVED_APPOINTMENT
    required_permission: appointment:summary:print
    record_scope: VERIFIED_OWN_OR_ASSIGNED_RECORD
    allowed_fields:
      - appointment_ref
      - appointment_time
      - appointment_status
      - service_name
    prohibited_fields:
      - raw_contact_email
      - authentication_tokens
      - unrestricted_notes
    endpoint_posture: MANAGED_AND_COMPLIANT
    destinations:
      physical_printers: APPROVED_OFFICE_PRINTERS
      virtual_printers: DENY
    result: SECURE_RELEASE
    watermark_policy_ref: INTERNAL_DOCUMENT_MARKING_V2
    job_ttl_policy_ref: PRINT_QUEUE_LIFECYCLE_V2

  MONTHLY_BOOKING_REPORT:
    purpose_id: MONTHLY_COUNTS_REPORTING
    required_permission: report:aggregate:print
    source_data_product_ref: BOOKING_MONTHLY_AGGREGATES_V2
    output_classification_ref: AGGREGATE_REPORT_REVIEW_V2
    destinations:
      physical_printers: APPROVED_OFFICE_PRINTERS
      virtual_printers: REQUIRE_SEPARATE_EXPORT_APPROVAL
    result: ALLOW_WITH_OUTPUT_VALIDATION

  HIGH_CLASSIFICATION_CASE:
    purpose_id: APPROVED_CASE_INVESTIGATION
    required_permission: print:classified_case:approved
    case_assignment_required: true
    approval_registry_ref: CASE_PRINT_APPROVALS_V3
    allowed_printer_class: CONTROLLED_SECURE_RELEASE
    virtual_printers: DENY
    result: REQUIRE_APPROVAL_AND_SECURE_RELEASE
    output_validation_required: true
    physical_custody_procedure_ref: CLASSIFIED_PAPER_HANDLING_V2

  PLATFORM_DIAGNOSTICS:
    purpose_id: SYSTEM_PERFORMANCE_TROUBLESHOOTING
    required_permission: platform:diagnostics:print
    fields_allowlist:
      - route_template
      - error_code
      - service_version
      - safe_correlation_ref
    exclude_customer_payloads: true
    result: ALLOW_ONLY_REDUCED_OUTPUT

endpoint_controls:
  print_to_pdf_classification_policy_ref: VIRTUAL_PRINT_RESTRICTIONS_V2
  remote_printer_redirection_policy_ref: VDI_PRINTING_RESTRICTIONS_V2
  agent_unavailable_sensitive_data: DENY_OR_REVIEW
  log_decision_without_document_body: true

print_service:
  release_method_ref: MANAGED_RELEASE_POLICY_V2
  require_job_identity_binding: true
  delete_unreleased_jobs_after_policy_expiry: true
  spool_cleanup_procedure_ref: PRINT_SPOOL_LIFECYCLE_V2
  restrict_queue_admins: true
  default_no_raw_document_audit: true

lifecycle:
  paper_handling_ref: SENSITIVE_PAPER_HANDLING_V2
  print_to_file_retention_ref: EXPORT_FILE_LIFECYCLE_V2
  device_end_of_life_ref: PRINTER_STORAGE_SANITIZATION_V2
  backup_restore_policy_ref: PRINT_SERVER_RESTORE_V2

governance:
  new_printer_requires_review: true
  new_driver_requires_test: true
  new_field_requires_review: true
  new_user_role_requires_review: true
  new_endpoint_or_vdi_path_requires_test: true
  exception_requires_owner_and_expiry: true
  evidence_metadata_only: true
~~~

`APPROVED_EXAMPLE` indicates only a lesson example, not production approval. A YAML file stating `DENY` while the print server still accepts jobs via another path means the policy is not enforced properly.

### 15.1. Conditions absent from the policy

If a document carries a new label, prints from a new application, or targets an uninventoried printer, the engine must not allow by default to avoid errors. Require `DENY/REVIEW` with an owner and valid remediation path.

### 15.2. Policy version differs from document version

- **Policy version:** which decision logic governed the print request.
- **Document/source version:** exact content read and rendered.
- **Rendered output version/hash:** actual printout created.
- **Approval version:** currently valid approval decision.
- **Printer configuration/version:** actual destination and capabilities.

When data or classification changes between approval and release, enforce a **recheck** per scope/risk. Never use an old approval as permission to print all future document versions.

## 16. Pseudocode: print decisions and minimal document generation

~~~text
requestPrint(actor, assetRef, purposeId, destinationRef, options):
    identity = authenticate(actor)
    asset = catalog.getVerifiedAsset(assetRef)
    purpose = purposeRegistry.resolveForWorkflow(identity, purposeId)

    if identity is missing or asset is missing or purpose is missing:
        return DENY("UNVERIFIED_CONTEXT")

    rolePermissions = accessRegistry.getEffective(identity)
    destination = printerRegistry.getVerifiedDestination(destinationRef)
    posture = endpointRegistry.getVerifiedPosture(identity.endpointRef)

    if destination is missing or posture is unknown:
        return DENY_OR_REVIEW("UNVERIFIED_DESTINATION_OR_ENDPOINT")

    recordScope = authorization.getCurrentAllowedRecords(
        identity, asset, purpose
    )
    if recordScope is empty:
        return DENY("NO_AUTHORIZED_RECORDS")

    printPolicy = policyRegistry.getEffective(
        identity, rolePermissions, asset.classification,
        purpose, destination.kind, posture
    )
    if printPolicy is missing:
        return DENY_OR_REVIEW("UNKNOWN_PRINT_POLICY")

    if printPolicy.action == DENY:
        auditMetadataOnly(identity, assetRef, purposeId, destinationRef)
        return DENY

    if printPolicy.requiresApproval:
        approval = approvalRegistry.getCurrent(
            identity, assetRef, recordScope, purposeId, destinationRef
        )
        if not approval.isValidForCurrentVersion:
            return PENDING_APPROVAL

    projected = repository.readOnlyApprovedFields(
        asset, recordScope, printPolicy.allowedFields
    )

    rendered = printRenderer.renderMinimumDocument(
        projected,
        printPolicy.printTemplate,
        printPolicy.redactionRules,
        printPolicy.safeWatermark
    )

    if not validateRenderedDocument(rendered, printPolicy):
        return QUARANTINE_AND_REVIEW

    if not authorization.recheckCurrentState(identity, asset, recordScope):
        return DENY("STALE_ACCESS_DECISION")

    if destination.kind == VIRTUAL_PRINTER:
        return requireSeparateExportPolicy(rendered, identity, purpose)

    job = managedPrintService.submitToApprovedQueue(
        rendered,
        destination,
        identity,
        printPolicy.releasePolicy,
        printPolicy.queueTTL
    )

    auditMetadataOnly(
        actorRef = identity.safeRef,
        assetRef = asset.safeRef,
        purposeRef = purpose.safeRef,
        printerRef = destination.safeRef,
        policyVersion = printPolicy.version,
        jobRef = job.safeRef,
        action = "SUBMITTED"
    )
    return job.safeRef
~~~

**This is pseudocode**, not production code. Real flows must handle transactions, concurrency, rendered file deletion, job retries, remote printer policies, and avoiding unnecessary plaintext storage.

### 16.1. Do not let clients self-declare safe printers

A request with `printerName = Secure-Office-Printer` does not prove it is a controlled printer. Verify destinations against registries, identities/certificates, or trusted print infrastructure mechanisms.

### 16.2. Approvals must be scoped

An approval should bind **actor, purpose, asset, record/field scope, classification, destination class, max pages/copies if needed, expiry, and reviewer**. Never let an approval for record A print record B.

## 17. Spring Boot: controlled print endpoint

The example illustrates checking authority in the service layer, not a complete application. `PrintAuthorization`, `PrintProjectionReader`, and `ApprovedPrintRenderer` interfaces must be implemented per business scope.

~~~java
@Service
public class TicketPrintService {
    private final PrintAuthorization authorization;
    private final PrintProjectionReader reader;
    private final ApprovedPrintRenderer renderer;

    public TicketPrintService(
            PrintAuthorization authorization,
            PrintProjectionReader reader,
            ApprovedPrintRenderer renderer) {
        this.authorization = authorization;
        this.reader = reader;
        this.renderer = renderer;
    }

    @PreAuthorize("hasAuthority('ticket:print_approved_summary')")
    public PrintDocument createApprovedPrint(
            UUID ticketId,
            Authentication actor,
            String approvedPurpose) {

        // Do not trust tenant, classification, or purpose asserted solely by client.
        PrintScope scope = authorization.resolveCurrentScope(
                actor, ticketId, approvedPurpose);

        if (scope == null || !scope.isCurrentlyApproved()) {
            throw new AccessDeniedException("PRINT_NOT_AUTHORIZED");
        }

        TicketPrintView view = reader.readAuthorizedProjection(
                ticketId,
                scope.verifiedTenantId(),
                scope.verifiedTeamId()
        ).orElseThrow(() ->
                new AccessDeniedException("PRINT_OUT_OF_SCOPE"));

        // Renderer receives only approved fields, never the raw entity.
        return renderer.renderSummary(view, scope.policyVersion());
    }
}
~~~

In practice, add **endpoint/device/printer policies, approvals, watermarks, rendered output validation, queue lifecycles, and auditing**. Spring Security annotations check illustrative authorities; **they do not automatically verify that the actor may print a specific ticket or use a specific printer**.

### 17.1. Anti-example: API letting any role print all data

~~~java
// DO NOT: read full entity and return rendered output for any ticket ID.
@PreAuthorize("hasRole('SUPPORT')")
public byte[] printTicket(UUID ticketId) {
    TicketEntity ticket = ticketRepository.findById(ticketId).orElseThrow();
    return pdfRenderer.renderFullTicket(ticket);
}
~~~

Risks:

- IDOR/BOLA: guessing ticket IDs from other tenants.
- Full entity contains unauthorized emails/notes/attachments.
- No separate print permission.
- PDF can be saved outside scope.
- No printer/secure-release policy.
- Renderers and temp files can create extra copies.

**Correct outcome:** separate view and print permissions, filter records in the repository, use DTOs/projections, validate destinations, and maintain endpoint DLP.

## 18. SQL: metadata inventory and tracking of print jobs

A print management system can record metadata to reconcile **who requested what, which policy decided, job progress, and whether the printout was released**. However, never build a "PDF audit archive" holding full outputs for every job.

The illustrative schema below stores only references, statuses, and scope:

~~~sql
CREATE TABLE controlled_print_jobs (
    job_id UUID PRIMARY KEY,
    actor_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    asset_ref TEXT NOT NULL,
    purpose_id TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    destination_ref TEXT NOT NULL,
    destination_kind TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    state TEXT NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    release_deadline_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ,
    page_count INTEGER,
    copy_count INTEGER,
    verification_state TEXT NOT NULL
);
~~~

**Note:** even with IDs/refs only, this table can link to users and sensitive records. It requires its own roles, retention, and retrieval workflows.

### 18.1. Tracking unreleased jobs

~~~sql
SELECT
    destination_ref,
    state,
    COUNT(*) AS job_count
FROM controlled_print_jobs
WHERE state IN ('SUBMITTED', 'SPOOLED', 'AWAITING_RELEASE')
GROUP BY destination_ref, state
ORDER BY destination_ref, state;
~~~

Counting states alone does not reveal where content sits in spools or devices. Combine with print infrastructure inventory and telemetry.

### 18.2. Checking overdue unreleased jobs

~~~sql
SELECT
    job_id,
    destination_ref,
    policy_ref,
    release_deadline_at
FROM controlled_print_jobs
WHERE state = 'AWAITING_RELEASE'
  AND release_deadline_at IS NOT NULL
  AND release_deadline_at < CURRENT_TIMESTAMP;
~~~

Results are **candidates to inspect/cancel per policy**, not an arbitrary deletion command. Reconcile actual jobs on servers, devices, temp files, and retention/audit policies.

### 18.3. Detecting anomalous print volumes

~~~sql
SELECT
    actor_ref,
    purpose_id,
    COUNT(*) AS job_count,
    COALESCE(SUM(page_count * copy_count), 0) AS requested_page_impressions
FROM controlled_print_jobs
WHERE requested_at >= :approved_window_start
  AND requested_at < :approved_window_end
GROUP BY actor_ref, purpose_id
ORDER BY requested_page_impressions DESC;
~~~

This is illustrative metadata statistics, not proof of wrongdoing. `Page count/copy count` may reflect requested impressions rather than successfully printed pages; reconcile actual prints per device capabilities.

### 18.4. Keep raw documents out of tracking

Never add `raw_pdf`, `document_body`, or `contact_email` columns merely to review jobs. For incidents requiring lawful content preservation, use a dedicated evidence control workflow with owner, scope, permissions, and retention.

## 19. Safe auditing: proving decisions without duplicating data

Example metadata event:

~~~json
{
  "event_name": "print_job_policy_decision",
  "event_time": "2026-11-30T09:30:00Z",
  "actor_ref": "support-demo-14",
  "asset_ref": "support/ticket-demo-205",
  "purpose_id": "SUPPORT_ASSIGNED_CASE",
  "operation": "PRINT_PHYSICAL",
  "classification_ref": "CONFIDENTIAL",
  "destination_ref": "managed-printer-demo-7",
  "destination_kind": "MANAGED_PHYSICAL",
  "policy_version": 3,
  "decision": "SECURE_RELEASE_REQUIRED",
  "job_ref": "job-demo-030",
  "verification_state": "PENDING_RELEASE"
}
~~~

This event uses **synthetic data**. `actor_ref`, `asset_ref`, and `printer_ref` can still reveal work relationships; do not grant all developers default read access.

### 19.1. Distinguishing evidence levels

- **POLICY_ALLOWED:** engine permitted request at evaluation time.
- **JOB_SUBMITTED:** job handed to subsystem.
- **JOB_RELEASED:** authorized recipient triggered release via mechanism.
- **DEVICE_REPORTED_PRINTED:** device reported printing; does not confirm who picked it up.
- **PAPER_HANDOFF_VERIFIED:** separate physical handoff workflow recorded appropriate evidence.
- **JOB_CANCELED:** request canceled; inspect temporary files.
- **PURGE_VERIFIED:** scoped storage verified processed per policy.
- **UNVERIFIED/PARTIAL:** missing data or unverified destinations.

**Never mark `COMPLETED` merely because an HTTP API returned 200.**

### 19.2. Privacy of monitored individuals

Print reports by actor and device can build employee behavioral profiles. Monitoring requires clear purpose, appropriate notice/legal basis, narrow access controls, and dedicated retention. Do not keep page counts/document titles indefinitely for convenience in profiling individuals.

## 20. Watermarks, classification banners, and chain of custody

Watermarks can contain:

- Classification labels and handling instructions.
- Job reference or document version ID.
- Release timestamp.
- Approved department/case name.
- Printout tracing markers.

They support **awareness and deterrence**, yet do not reduce sensitive content inside and do not stop camera capture.

### 20.1. Do not turn watermarks into secondary leaks

Stamping the printer's full email, phone number, or personal ID across every page creates additional sensitive data. Prefer a **pseudonymous job reference** whose mapping only authorized teams can look up within proper retention.

### 20.2. Print-specific redaction

If source documents hold out-of-purpose fields, build a **print-safe version**:

1. Select fields/records per policy.
2. Strip excluded content, including free text/attachments where applicable.
3. Render output.
4. Inspect PDF text, hidden metadata, and links/annotations if exporting a file.
5. Apply markings/watermarks matching residual classification.
6. Validate output and route to controlled print queue.
7. Clean temporary files and store audit metadata.

**Drawing black boxes in a PDF** does not guarantee underlying text was removed if the PDF keeps a text layer; use verified true redaction whenever files may leave managed boundaries.

### 20.3. Chain of custody for special paper records

Certain audit/investigative records with specific obligations may require recording:

- Document ID and version.
- Printer and recipient.
- Timestamp, purpose, authority.
- Copy count.
- Transfer/custody/destruction per procedure.

This is not required for all printed paper. Controls must be proportionate, and **never make extra copies of sensitive content just to manage custody**.

## 21. Retention: lifecycle of printouts and temporary data

No single TTL fits all print artifacts. Evaluate **purpose and copy type**.

| Asset | Purpose | Lifecycle Question |
|---|---|---|
| Source record | Transaction/support/investigation | How long is it still needed or legally required? |
| Print-ready PDF | Approved print prep | Needed after job submission/release? |
| Local spool file | Job transmission | When cleaned, and who verifies? |
| Print-server queue | Awaiting device/secure release | How are expired jobs handled? |
| Printer memory/storage | Rendering and job handling | Can it be wiped/recovered, and what is device policy? |
| Print audit event | Decision traceability | Which metadata is needed and under what conditions? |
| Paper document | Business purpose or obligation | How stored, handed off, and shredded? |
| Print-to-PDF file | Electronic copy export | Separate classification, storage, sharing, deletion |
| Backup/snapshot | Service recovery | Contains spool/job metadata, restore safeguards? |
| Vendor managed print | Outsourced print services | What agreements, retention, and disposal proof exist? |

### 21.1. Expired job does not mean deleted data

A print job can vanish from UI lists while still existing in:

- Temporary files on user machines.
- Spool data on servers.
- Printer storage.
- Render-generated PDFs.
- Versions in backups or diagnostic artifacts.

Understand each system's retention semantics. Never mark `DELETE_VERIFIED` when only an application table row was deleted.

### 21.2. Paper copies require dedicated disposal

For printouts past their purpose, plan paper destruction—appropriate shredding, locked shred bins, collection access, and disposal vendors. **Deleting spool files does not make printed paper disappear.**

### 21.3. Legal hold is not an unlimited license to print

A record held under an obligation may be in `RETENTION_ONLY` status. That does not reopen printing, exporting, or marketing permissions. Prints needed for holds/investigations require separate purpose, scope, permissions, and custody.

## 22. Personal printers, cloud printing, and external vendors

Risks vary depending on destination:

- Managed office printers.
- Shared network printers in public areas.
- Directly attached USB printers.
- Home printers of remote employees.
- Cloud print services.
- External print shops.
- Vendor/subprocessor printers.

### 22.1. Managed print services

A print service provider may receive sensitive content or metadata. Verify:

1. What purpose and authority does the recipient hold?
2. How are jobs encrypted/transmitted/stored?
3. Who operates the print server and can read spools?
4. Are there subprocessors or cross-region storage?
5. What retention applies to jobs, audits, storage, and backups?
6. Upon contract termination, how do return/deletion occur?
7. What audit evidence and incident notification conditions apply?

**NDAs or TLS do not cover the full sharing scope.** Data schedules/contracts and execution checks remain necessary.

### 22.2. Home printers and BYOD

On unmanaged devices, organizations may lack ability to stop or verify physical printing. Never claim a policy inspecting office printers covers all remote workers. Depending on sensitivity, restrict printing outside managed environments and offer alternative business workflows.

### 22.3. Mobile printing

Users can open files on phones and print via services outside the corporate network. Evaluate file permissions, MAM/MDM, apps, network egress, mobile environments, and actual tool capabilities—not only desktops.

## 23. Paths that bypass print policies

Scenarios where organizations believe printing is blocked yet copies still appear:

| Path | Why Risky | Supplementary Control |
|---|---|---|
| Hiding Print button | Browser has its own print menu | Never deliver raw files; endpoint controls |
| Download then print from another app | Print policy lives only in source app | File/export DLP, device management |
| Print to PDF | Becomes a shareable file | Virtual printer and export controls |
| Remote printer redirection | Job routes to unmanaged local printer | VDI/remote policy |
| Printing from phone/BYOD | Agent absent | Device access and conditional policies |
| Screenshot then print image | Bypasses original print API | Limit displayed data, secure workflows |
| Camera photo of screen | Exceeds device technical controls | Physical controls, training, minimize display |
| CSV export then build report | Bypasses reduced template | Data product/export gate |
| Bulk print via service account | Backend lacks per-record checks | Workload identity + scoped print API |
| Printer spoofing managed name | Destination spoofing | Verified printer identity/inventory |
| Printer retains old jobs | Queue UI hides history | Device lifecycle and security validation |

**No print DLP can guarantee people cannot reproduce information they have seen by any means.** Designs must be transparent about limits and minimize accessible data.

## 24. Print DLP and data minimization

The most effective print DLP is not necessarily blocking the most jobs. If a form holds 20 fields yet only 4 serve the purpose, reducing to 4 fields before enabling printing protects even if print controls fail.

### 24.1. What data belongs in a printout?

Ask:

- What information does the recipient need to perform the task?
- Can email addresses be replaced with reference IDs?
- Can only aggregate metrics be printed?
- Must free text/attachments be retained?
- Can the printout link back to the record via an authorized lookup?
- Can an electronic workflow replace paper?
- Are copy count, signatures, and paper storage truly required?

Giving an operator a **ticket ID and error code** is far lower risk than printing a full ticket with a watermark.

### 24.2. Purpose changes require template changes

When a new use case arises, never reuse a full-data support template for analytics or vendors. Each print template must define **purpose, owner, classification, field allowlist, permitted recipients, and retention**.

## 25. Threat modeling: common print DLP failures

| Scenario | Vulnerability | Consequence | Fix |
|---|---|---|---|
| Support reads cross-tenant ticket and prints | Missing object-level auth | Record leakage | Tenant/assignment-scoped queries |
| User prints full entity | Renderer lacks projection | Emails/notes spread | DTO/field allowlists |
| Print to PDF for SECRET data | Uncontrolled virtual printer | File escapes scope | Destination policies, endpoint/export DLP |
| Job prints to public printer | Wrong printer mapping | Others take paper | Verified destinations, secure release |
| Job lingers in queue | Missing TTL | Stale queue/spool copies | Cleanup, expiry, verification |
| Print server admin reads spool | Overly broad privilege | Content disclosure | Least privilege and spool protection |
| BYOD lacks agent | Assumed coverage | Unverifiable | Conditional access/ban raw on unmanaged |
| VDI routes job locally | Printer redirection | Bypasses server policy | VDI/client controls |
| Browser prints directly | Only Print button hidden | DLP bypassed | Minimize source data and endpoint enforcement |
| Watermark instead of redaction | Data remains present | Leakage despite label | Omit/redact before rendering |
| Label lost during PDF conversion | Metadata not propagated | Wrong policy applied | Classification/output validation |
| Printer disk keeps jobs | Missing storage lifecycle | Leak on maintenance/disposal | Device sanitization process |
| Monitoring logs full PDF | Audit becomes copy store | Secondary risk | Metadata-only evidence |
| Service account prints all records | Overbroad permissions | Bulk exfiltration | Scoped workload permissions/quotas |
| Authorized user leaves paper on tray | Missing release control | Picked up by others | Secure release and physical controls |
| Restoring old print server | Stale policy/queue | Re-prints revoked data | Restore checks and purge decisions |
| Unbounded cloud print vendor | Missing DSA/retention | External copies | Third-party review and controls |
| DLP engine offline | Fail-open | Sensitive docs printed | Fail safely, exception workflow |
| OCR fails on scanned upload | Default allow | `UNKNOWN` data printed | Quarantine/review |

## 26. Phased testing and rollout

### 26.1. Discovery

- Inventory users/roles and tasks that genuinely require printing.
- List apps, file formats, report templates, and data categories.
- List printers, print servers, endpoints, VDI, cloud print, and virtual printers.
- Identify where spools/temps are created and who administers them.
- Identify business-critical workflows requiring print availability.
- Review equivalent bypasses such as Save As/Download/Export.
- Identify unsupported OSes/apps/drivers/printers and unverified gaps.

### 26.2. Pilot and monitor-only

Pilot monitor-only in a scoped group to understand print behavior and false positives before broad blocking. However:

- Do not call monitor-only full protection.
- Do not collect full contents for analysis if metadata suffices.
- Restrict who views monitoring data.
- Do not keep test data past policy retention.
- Use synthetic canaries instead of real customer records.

### 26.3. Enforcement

By risk tier:

1. Enable separate print permissions at the application.
2. Build print-safe output templates.
3. Route to approved destinations.
4. Enable endpoint/print server policies on controllable paths.
5. Enable secure release for appropriate risk tiers.
6. Check Print to PDF and VDI redirection.
7. Reconcile lifecycles, exceptions, and uncovered paths.
8. Expand based on pilot evidence, not merely agent installation counts.

### 26.4. Regression

Every driver/OS/browser update, print service change, template edit, classification change, or policy version requires retesting. **One passing pilot does not prove future updates stay safe.**

## 27. End-to-end Print DLP test suite

Tests must cover **allowed paths** and **prohibited paths**—never merely checking a hidden Print button.

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Unauthenticated user requests print | DENY |
| T02 | Role with view but no print permission | DENY |
| T03 | Support assigned to exact ticket | Print-safe summary only when policy allows |
| T04 | Support tries cross-tenant ticket | DENY before rendering |
| T05 | Actor lost assignment | Do not print even if old approval exists |
| T06 | `UNKNOWN` classification | RESTRICT/REVIEW, not default allow |
| T07 | `CONFIDENTIAL` data to unmanaged printer | DENY |
| T08 | Approved `PUBLIC` report to matching printer | ALLOW per policy |
| T09 | `SECRET` data with general role | DENY outside exceptions |
| T10 | Valid approval but expired | DENY/PENDING_APPROVAL |
| T11 | Approval for asset A reused on asset B | DENY |
| T12 | Source data updated post-approval | Recheck source/policy version |
| T13 | Template adds email field | New field not printed automatically |
| T14 | Print view returns full entity | Contract test catches extra fields |
| T15 | PDF has hidden text under black box | Test FAILS, requires true redaction |
| T16 | Scanned attachment fails OCR | QUARANTINE/REVIEW |
| T17 | Classification label lost on PDF render | Output validation blocks/restricts |
| T18 | Wrong printer targeted via spoofed name | Registry/identity validation blocks |
| T19 | Approved corporate physical printer in scope | Queue accepts post-policy |
| T20 | Secure release by different actor | Does not release |
| T21 | Actor revoked before release | Does not release per current policy |
| T22 | Job expires in queue | Canceled/cleaned per policy |
| T23 | Spool file after cancellation | Handled and verified per platform capability |
| T24 | Print server offline | Must not fail-open for sensitive data |
| T25 | Print server admin tries reading raw spool | Least-privilege/access policy restricts |
| T26 | Default Print to PDF | Deny or require export approval by data class |
| T27 | Third-party virtual printer | Actual coverage verified; printer name alone insufficient |
| T28 | Save As/download then print from another app | File/endpoint policy tested separately |
| T29 | Browser `Ctrl+P` with UI Print button hidden | Do not assume frontend blocks printing |
| T30 | USB printer on managed endpoint | Verified per product/policy behavior |
| T31 | Unmanaged laptop | Deny raw access/printing out of scope |
| T32 | Mobile printing | Mobile path governed or gap documented |
| T33 | VDI printer redirection | Blocks unsuitable destinations |
| T34 | Local print from remote session | Does not bypass VDI permissions |
| T35 | Two jobs for same doc submitted rapidly | Volume/anomaly policy flags per scope |
| T36 | Many small jobs exceed aggregate threshold | Aggregate/rate window detects |
| T37 | Single-page `SECRET` | Not allowed merely due to low page count |
| T38 | Watermark contains actor email | Privacy test flags unnecessary data |
| T39 | Uncollected paper on tray | Physical/secure release workflow evaluated |
| T40 | Printer has disk and job history | Storage lifecycle/retirement checked |
| T41 | Cloud print vendor receives full PDF | Contract/scope/retention and recipient verified |
| T42 | Service account prints raw dataset | Denied without scoped manifest/permission |
| T43 | Audit event contains raw document | Test fails; metadata only |
| T44 | Job printed yet paper pickup unverified | State must not report custody verified |
| T45 | Print server backup retains spools | Queue empty does not equal data deleted |
| T46 | Restoring old config | Re-apply policies/revocations before serving |
| T47 | Retention-only data | Print denied under expired purpose |
| T48 | Legal hold placed | Does not grant general print rights |
| T49 | Offline endpoint/agent stopped | Restrictive policy; never auto-allow |
| T50 | Policy engine timeout | Safe outcome, never release sensitive docs |
| T51 | Print job retried | Does not create extra out-of-policy copies |
| T52 | Concurrent tenant/owner change on record | Transaction/version check blocks misprint |
| T53 | Print report output exported via BI | Separate print/export scopes |
| T54 | PDF file has sensitive links/metadata | Output validation and redaction check |
| T55 | Print job logs contain emails/phones | Audit allowlist blocks |
| T56 | New uninventoried printer | Not approved by default |
| T57 | Driver or OS update | Regression tests catch coverage drift |
| T58 | Expired JIT/break-glass access | Cannot continue printing/releasing |
| T59 | Print to PDF file synced to personal cloud | Endpoint/export DLP or gap documented & source restricted |
| T60 | Monitor-only policy | Must not report "blocked" if only alerting |

### 27.1. Required testing layers

**Unit tests** check policy evaluators, role/field allowlists, watermarks, and document builders.

**Integration tests** check API → renderer → spool/queue → print server/endpoint per product.

**End-to-end tests** use synthetic data to verify behavior across **physical/virtual printers, VDI, PDF outputs, and logging/recipients**.

**Negative tests** attempt wrong roles, wrong tenants, unknown printers, virtual outputs, stale approvals, and unsupported content.

### 27.2. Do not use real customer records for leak testing

Use synthetic canary documents containing `TEST_EMAIL@example.test`, fake IDs, and fake labels. If testing physical printers, retrieve and dispose of test paper properly; never leave canary documents uncontrolled.

### 27.3. Explicitly document coverage gaps

A DLP agent tested on Windows does not mean mobile/VDI/other drivers are blocked. Test reports should categorize **VERIFIED, FAILED, PARTIAL, UNKNOWN, and NOT_APPLICABLE**; never fold `UNKNOWN` into `PASS`.

## 28. Runbook: confidential document printed to wrong shared printer

**Hypothetical scenario:** a support agent authorized to view a record generates a printout containing emails, notes, and financial info on a printer in a common area.

### 28.1. Containment

1. Stop/cancel related jobs remaining in queues and retries.
2. Check the device, retrieve paper if possible, and preserve proper chain of custody.
3. Restrict access to remaining print job/temp copies.
4. Do not forward scanned photos or paper snapshots into unauthorized incident chats.
5. Protect audit metadata per permissions and investigation purpose.

### 28.2. Scope assessment

- Which actor, role, case, purpose, and approval?
- Which asset, source version, classification, page count, and copies?
- Where is the printer located, and who could access the output tray?
- Does the printer/print server store jobs on disk?
- Was the document previously scanned/photographed/downloaded/Printed to PDF?
- Can it be verified who picked up the paper?
- Are job copies in vendor systems/backups/diagnostic bundles?

### 28.3. Coordinated handling

1. Data owner and security assess technical impact.
2. Privacy/legal/compliance determine obligations per circumstances; never apply a single generic notification deadline.
3. Physical security/facilities assist with physical paper handling.
4. Platform/print administrators handle queue/spool/device state within approved scope.
5. Vendor manager coordinates if a vendor operates the printer/queue.
6. Business owner identifies alternative workflows to avoid disrupting essential operations.

### 28.4. Remediation

- Separate view and print permissions.
- Switch to print-safe projections.
- Audit destination devices and secure release.
- Fix file-printing/remote-printing policies if bypasses existed.
- Review temp/spool lifecycles.
- Add regression tests and audit metadata.
- Reconcile exceptions/evidence before closing.

**Never declare "no leakage" simply because the printer queue was cleared.** If it is unknown who picked up the paper, document evidentiary limits and residual risk.

## 29. End-to-end scenario: multi-tenant booking platform

**Hypothetical architecture:** Spring Boot API, PostgreSQL, Redis, object storage, BI, print service, office printers, VDI, cloud log platform, and support vendor.

Data groups:

- **appointments:** appointment ID, tenant, time, status, email, and notes.
- **support_tickets:** issue description, assigned team, attachments.
- **monthly_booking_aggregates:** monthly appointment counts.
- **security_audit:** actor ref, operation, decision.
- **customer_documents:** PDFs/images potentially containing sensitive info.

### 29.1. Flawed initial design

~~~text
SUPPORT role -> reads full TicketEntity -> Print button in UI
REPORT_VIEWER -> SELECT * FROM appointments -> export PDF
PLATFORM_ADMIN -> administers queue and views any spool file
VDI session -> print redirection to default local printer
Printer queue -> no secure release, jobs linger indefinitely
~~~

Risks include:

- Support prints unassigned tickets by guessing IDs.
- Emails/notes appear unnecessarily in printouts.
- Shared printers fail to distinguish data classes.
- Print to PDF becomes an unapproved export channel.
- Spool files and job histories persist across multiple points.
- Post-restore, old print permissions/queues can reappear.

### 29.2. New design

| Use Case | Data Scope | Policy | Enforcement Path |
|---|---|---|---|
| Customer prints own booking slip | Own appointment only, summary | `ALLOW_REDUCED` | Backend owner check + template |
| Support prints ticket summary | Assigned ticket, allowed fields | `SECURE_RELEASE` when needed | RBAC/ABAC + print service |
| Support prints sensitive attachment | Dedicated scope, review | `REQUIRE_APPROVAL` | Attachment gate + managed printer |
| Analyst prints monthly figures | Approved aggregates | `ALLOW` | BI data product + managed printer |
| Analyst prints email list | Out of purpose | `DENY` | Export/print authorization |
| SRE prints technical docs | Error code/service version | `ALLOW_REDUCED` | Diagnostic projection |
| Incident prints evidence | Specific case and duty | `CONTROLLED_PRINT` | Approval + custody |
| Vendor prints received copy | Per agreement and purpose | Not allowed by default | Third-party controls |
| VDI user prints via redirection | Local destination requires check | `RESTRICT/DENY` if unmanaged | VDI + endpoint DLP |
| User picks Print to PDF | Must be treated as export | `SEPARATE_EXPORT_APPROVAL` | Endpoint/file DLP |

### 29.3. Migration plan

**Step 1:** Inventory all print jobs, templates, endpoints, printers, and printed data.

**Step 2:** Define policies by classification, purpose, actor, tenant, and destination; separate view/print/export permissions.

**Step 3:** Design field-reduced templates and aggregate data products.

**Step 4:** Build managed print workflows, secure release, job thresholds, and device placement.

**Step 5:** Test bypass paths: `Ctrl+P`, Print to PDF, download then print, VDI, BYOD, mobile.

**Step 6:** Govern spools, printer storage, retention, and paper disposal.

**Step 7:** Test with canaries and roll out in phases, observing false positives/negatives.

**Step 8:** Periodically review permissions, devices, vendors, templates, and disposal workflows.

## 30. Metrics and operational accountability

| KPI | What to Measure |
|---|---|
| % assets with classification/purpose-based print policies | Governance coverage |
| % roles separating view/print/export permissions | Least privilege |
| Printers lacking owners or managed status | Inventory gap |
| Untested print paths | Coverage gap |
| Out-of-scope blocked attempts | Policy signal, not sole outcome |
| `CONFIDENTIAL` print jobs bypassing required secure release | Operational gap |
| % print jobs with verified approved destination | Destination control |
| Unmanaged virtual print/remote paths | File exfiltration gap |
| Overdue unreleased print jobs | Queue lifecycle |
| Unattended paper incidents and handling time | Physical risk |
| % spool/temp cleanups with evidence | Temp copy minimization |
| Print job admins holding unnecessary content read rights | Privilege risk |
| % output templates with field allowlists | Data minimization |
| Print exceptions lacking expiry/reviewer | Privilege drift |
| Incidents involving paper and Print to PDF | Realized risk |
| % backup/restore drills re-applying print policies | Recovery validation |
| % vendor print services with data schedules | Third-party coverage |
| Jobs marked `COMPLETE` lacking release verification | Audit quality |

### 30.1. Do not measure success solely by blocked job counts

A policy blocking all printing impedes legitimate work and drives users to bypass controls. Print DLP quality must weigh **in-scope print rates, minimized outputs, destination controls, copy handling, and business outcomes**.

### 30.2. Governance roles

| Role | Responsibility |
|---|---|
| **Data owner** | Defines purposes and required printout fields |
| **Business owner** | Valid print workflows, cases, exceptions |
| **Security** | Classification, DLP policies, threat modeling, and incidents |
| **Privacy/legal** | Processing obligations, retention, monitoring, and notifications |
| **Platform/IT** | Managed endpoints, printers, spoolers, print servers, backups |
| **Application engineering** | Authorization, projections, renderers, and APIs |
| **Facilities/physical security** | Printer placement, paper pickup, document destruction |
| **Vendor manager** | DSA, print vendors, return/deletion, and subprocessors |
| **QA/test owner** | Canaries, OS/driver coverage, and regression |
| **Data steward** | Asset inventory, classification, and lineage |

### 30.3. Mandatory review triggers

- Adding printers, locations, drivers, OSes, or print servers.
- Enabling Print to PDF, virtual printers, or cloud print services.
- Deploying VDI/mobile or opening BYOD.
- Adding roles, purposes, sensitive fields, or new templates.
- Changing classification labels or policy approvals.
- Changing print management vendors or contracts.
- Changing retention, backup/restore, or device end-of-life procedures.
- Incidents of unattended printouts or PDFs sent to wrong recipients.

## 31. Common mistakes

1. **Hiding the frontend Print button and calling it comprehensive print prevention.**
2. **Treating View permission as automatically including Print and Export.**
3. **Checking only labels while ignoring purpose, tenant, fields, and record scope.**
4. **Letting the SUPPORT role print full entities for every ticket.**
5. **Trusting client-sent `printerName` without verifying the device.**
6. **Failing to distinguish physical printers from virtual printers.**
7. **Blocking corporate physical printers while letting Print to PDF save out of scope.**
8. **Skipping tests for USB, remote, VDI, or mobile printing.**
9. **Assuming a device on VPN has a DLP agent.**
10. **Installing an agent without testing actual drivers/apps.**
11. **Letting policies fail-open for sensitive data when services disconnect.**
12. **Using watermarks instead of omitting unneeded fields.**
13. **Putting printer users' emails in watermarks without justification.**
14. **Skipping secure release on shared trays when policy requires it.**
15. **Letting print jobs wait indefinitely without TTLs.**
16. **Deleting only queue entries while leaving spool/temp/printer storage.**
17. **Assuming printer-reported "printed" means the right person took the paper.**
18. **Ignoring unattended printouts or camera capture.**
19. **Failing to manage Print to PDF file lifecycles.**
20. **Failing to check PDF hidden text or metadata.**
21. **Not governing output schemas, letting new fields leak automatically.**
22. **Failing to bind exceptions/approvals to asset and version.**
23. **Combining approver and executor for privileged actions without review.**
24. **Logging full PDFs in audits/logs "as evidence."**
25. **Letting print server admins read all content by default.**
26. **Ignoring cloud print vendors, print services, and subprocessors.**
27. **Claiming transit encryption prevents exposed paper on trays.**
28. **Failing to sanitize printer disks before resale/disposal.**
29. **Ignoring jobs inside backups/restores.**
30. **Testing only happy paths, skipping `Ctrl+P` or file exports.**
31. **One OS passing and claiming all endpoints are protected.**
32. **Failing to distinguish monitor-only from real blocking.**
33. **Measuring only blocked jobs, ignoring business impact and coverage gaps.**
34. **Failing to update policies when adding templates, devices, or vendors.**
35. **Retaining paper copies indefinitely because source data is under legal hold.**
36. **Treating single-page sensitive printouts as low risk simply due to page count.**

## 32. Practical exercise: building print DLP for a booking system

**Context:** An application runs on Spring Boot, PostgreSQL, Redis, BI, document store, and RAG; staff work in offices, over VDI, and from home. Offices have shared printers, some supporting secure release, and users can choose Print to PDF.

Data:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    status,
    appointment_time,
    contact_email,
    free_text_notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    issue_category,
    status,
    description,
    attachment_ref
)

monthly_booking_aggregate(
    tenant_id,
    report_month,
    completed_count
)
~~~

Known issues:

- Most support staff can print full tickets regardless of assignment.
- Printers sit in common lobbies without secure release.
- PDFs save locally via Print to PDF and sync to personal clouds.
- Some staff machines lack DLP agents.
- Print spoolers retain jobs after the UI reports completion.
- A vendor manages one printer without a clear data schedule.
- Audit printouts include customer emails in watermarks.
- Restoring the print server can resurrect old jobs or policies.

### Task 1 — Inventory

Map the complete path from API/DB → rendered print view → browser/OS → driver/spooler → print server/print device → paper tray or virtual PDF. Document owners, classifications, copy locations, and verification levels.

### Task 2 — Classification and purpose

Separate booking slips, ticket summaries, BI reports, and investigative evidence. Define field and record scope, purpose, and valid print conditions.

### Task 3 — Role–operation matrix

Design permissions for `view`, `print_summary`, `print_attachment`, `export_pdf`, `approve_print`, `release_job`, and `administer_queue`. Explain why the `SUPPORT` role must not print arbitrary tickets.

### Task 4 — YAML policy

Write an illustrative config covering `CONFIDENTIAL`, `UNKNOWN`, and `INTERNAL`, managed/unmanaged/virtual destinations, secure release, and expiring exceptions; note that YAML does not enforce itself.

### Task 5 — Spring Boot authorization

Write service pseudocode or Java checking identity, tenant, assignment, purpose, current policy, and output field allowlist before generating a print-safe summary. Identify where destination and approval checks occur.

### Task 6 — Print server and spools

List local spools, queues, print server logs, printer disks, and backups; specify lifecycle/cleanup and how to record partial verification.

### Task 7 — Print to PDF

Design separate controls as file exports. Address virtual printers, save dialogs, local file sync, and PDFs containing metadata/links/hidden text.

### Task 8 — VDI/BYOD

Describe handling printer redirection and unmanaged endpoints; state limits when agents cannot be installed and server-side data reduction strategies.

### Task 9 — Secure release

Design release conditions, PIN/badge, expiry, recipient, job states, and unattended paper handling. Distinguish `released` from `paper collected`.

### Task 10 — Incident

A `CONFIDENTIAL` document was printed to the wrong lobby printer. Write a runbook covering containment, paper recovery, identifying copies/print history, privacy/legal coordination, verification, and recurrence prevention.

### Task 11 — Test suite

Design at least **18 tests** covering cross-tenant, missing print permission, `UNKNOWN` label, unapproved printer, Print to PDF, VDI, BYOD, job expiry, spools, driver updates, secure release, malformed PDFs, watermarks, audits, and backup restores.

### Task 12 — KPIs

Define KPIs for printer inventory, tested print paths, % print-safe outputs, unauthorized print attempts, queue cleanup, incidents, print-to-file coverage, false positives, and vendor compliance.

### Solution hints

- **Start with minimal data**, not by blocking `Ctrl+P`.
- **View permission is not print permission**; check actor, tenant, purpose, and destination.
- **Print to PDF is an export**, not a harmless action.
- DLP agents cover only **verified OSes/apps/paths**, never cameras or unmanaged devices.
- **Secure release reduces unattended pages** yet does not prove who took the paper.
- **Watermarks help trace, not remove excess fields**.
- Govern **spools/queues/device storage/paper/backups** under grounded lifecycles.
- Unverified parts must carry `UNKNOWN/PARTIAL`, never `COMPLETE`.

## 33. Acceptance checklist for preventing data printing

- [ ] Assets, owners, purposes, and classifications inventoried.
- [ ] `View`, `Print`, `Download`, `Export`, and `Reveal` permissions separated as needed.
- [ ] Backend record/tenant/field authorization enforced.
- [ ] Print templates contain only minimal data for the purpose.
- [ ] `UNKNOWN/UNSCANNED` data is not auto-permitted for printing.
- [ ] Managed printer registry records owner, location, and trust state.
- [ ] Printer destination does not rely solely on client-declared names.
- [ ] Endpoint DLP coverage measured across real OSes/apps/drivers.
- [ ] BYOD/unmanaged/offline endpoints have restriction policies and clear gaps.
- [ ] Print to PDF/virtual printers governed as file exports.
- [ ] VDI and remote printing checked for printer redirection.
- [ ] Physical printing controlled on printers in shared spaces.
- [ ] Secure release, job expiry, and permission revocation tested where needed.
- [ ] Print servers, local spools, and temp files have proper permissions/retention.
- [ ] Device storage and end-of-life sanitization managed.
- [ ] Paper custody/collection/disposal defined per data class.
- [ ] Watermarks avoid adding unnecessary sensitive data.
- [ ] PDF outputs verified for true redaction/text/metadata.
- [ ] Bulk printing, copies, and rate anomalies assessed.
- [ ] Approvals bind actor, scope, purpose, expiry, and reviewer.
- [ ] Policy/version changes prevent old jobs from releasing automatically.
- [ ] Full PDFs, emails, or raw documents excluded from audit logs.
- [ ] Print jobs distinguish `SUBMITTED`/`RELEASED`/`UNVERIFIED` states.
- [ ] Vendor/cloud printing has agreements, scope, retention, and evidence.
- [ ] Backup/restore re-applies policies, revocations, and deletions properly.
- [ ] Incident runbook covers queues, physical pages, and out-of-scope copies.
- [ ] Integration tests include Print to PDF, USB, mobile, and VDI when in scope.
- [ ] Untested paths are never counted as protected.
- [ ] KPIs reflect data reduction, legitimate access, and true coverage.
- [ ] Changes in OS, driver, printer, template, role, or purpose trigger reviews.
- [ ] Domain QA and legal specifics reviewed in dedicated steps.

**Key takeaway:** *Preventing data printing* means controlling **the creation of paper or file copies via print paths** based on **purpose, classification, permissions, minimal content, device, and destination**. Hiding the UI Print button is insufficient; **Print to PDF is also an export**, and printers/spools/queues/paper create copies requiring separate lifecycles. Practical print DLP combines **backend authorization, field projections, endpoint/VDI policies, managed printers, secure release, thoughtful watermarks, and metadata auditing**, while testing every real path. Value lies in **keeping data with the right people, for the right purpose, at minimal detail, and managing post-print copies**—not claiming every form of copying is blocked.
