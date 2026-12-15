# Email redaction: Removing and masking email addresses for the right purpose and boundary

A Spring Boot application uses email addresses to send booking confirmations. When an error occurs, the API logger writes the full request containing **contactEmail**; observability tools receive URLs with email parameters; the BI warehouse pulls all columns to count appointments; support staff view every customer's email; and AI/RAG creates chunks from unfiltered tickets. Although an email address is required by the **mail delivery service**, it is unnecessary in many secondary flows. The issue is not merely how asterisks appear in the UI, but **preventing email addresses from entering places that do not need to receive them**.

**Email redaction** is the process of removing or replacing email addresses in **a specific output** to reduce disclosing full addresses to recipients or systems that do not need to know them. Email redaction can use full replacement, partial masking, field omission, or conversion into another evaluated representation. Each option must match the **processing purpose, data classification, permissions, and sharing scope**.

This lesson belongs to the **Masking and redaction** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides data classification and minimization from inventory, sensitivity labeling, and purpose definition through controlling collection, sharing, masking, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

After this lesson, learners can:

- Explain the differences among **redaction, masking, omission, tokenization, HMAC, anonymization, and deletion**.
- Choose appropriate masking levels for each **purpose–actor–recipient–sink**.
- Identify emails in structured data, free text, JSON, URLs/headers, MIME mail, HTML, PDFs, images, OCR, logs, and AI/RAG.
- Design **field-aware redaction** and apply pattern-detection limitations.
- Implement data-reduction layers at APIs, repositories, loggers, events, exports, and before sending model context.
- Verify actual outcomes at recipients, including error paths, legacy data, and copies.
- Build policies, Java/Spring Boot, SQL, pseudocode, Mermaid diagrams, test suites, scenarios, and runbooks.

> **Scope note:** Examples use fake data on example domains such as **example.test**. A partially masked or tokenized email is not automatically anonymous data. Legal rules, sharing conditions, retention, and incident notifications must be verified according to the organization's jurisdiction, sector, and legal role.

## 1. Why do email addresses need protection?

An email address can identify or link to an individual, reveal an organization or service name, serve as a join key across multiple datasets, and appear outside formal fields.

For example, the system initially emits an event:

~~~json
{
  "event": "appointment_booking_failed",
  "contactEmail": "linh.nguyen+booking@example.test",
  "errorCode": "SLOT_TAKEN",
  "durationMs": 42
}
~~~

For measuring errors and latency, it can be replaced with:

~~~json
{
  "event": "appointment_booking_failed",
  "errorCode": "SLOT_TAKEN",
  "durationMs": 42,
  "routeTemplate": "POST /appointments",
  "requestRef": "req-demo-204"
}
~~~

In the second event, **there is no email** because observers do not need to know the address. Request IDs still require appropriate permissions and retention because they can link to a person through other logs.

### 1.1. Data boundaries are central

An address may be valid at the **notification delivery boundary** yet invalid at:

- Error logs and tracing.
- Metrics labels.
- BI extracts and reports.
- Search indexes or vector indexes.
- Session replay tools and analytics SDKs.
- Support UI for unassigned actors.
- File exports sent to vendors outside a data schedule.
- Prompts/context and logs of a model endpoint.

**Having collected data legitimately does not mean every downstream system may reuse it.**

### 1.2. Do not confuse the goal

Email redaction does not by itself:

1. Delete the email record at the source.
2. Erase files/logs generated before adding the filter.
3. Turn data with masked emails into anonymous data.
4. Authorize an unapproved purpose or recipient.
5. Replace tenant/record/field authorization.
6. Guarantee emails do not remain in PDF text layers or images.
7. Guarantee a model never received the original content.

Redaction is a **disclosure-reduction measure at one or more output points**, which must tie into lifecycle governance.

## 2. Techniques to distinguish

| Technique | Example with fake address | Nature | Caution required |
|---|---|---|---|
| **Omission** | No `email` field | Does not send unneeded data | Preferred when sink needs no email |
| **Full redaction** | **[EMAIL_REDACTED]** | Replaces entire string in output | Original is not yet deleted |
| **Partial masking** | **l***@example.test** | Keeps part for recognition | Still guessable |
| **Domain-only** | **\*\*\*@example.test** | Keeps domain, masks local part | Domain may be sensitive |
| **Tokenization** | **email_tok_demo_12** | Uses code that may have mapping | Join/re-identification potential remains |
| **Purpose-scoped HMAC** | Keyed and versioned digest | Matches without sending raw email | Still pseudonymous; key needs protection |
| **Bare hash** | SHA-256(email) | Unkeyed digest string | Emails can be guessed via dictionary |
| **Anonymization** | Dataset passing anonymity assessment | Processed so no longer identifiable under examined criteria | Cannot be concluded from a mask alone |
| **Deletion** | Approved disposal of data and copies | Information lifecycle | Exceptions/backups/retention must be checked |

**Omission is better than masking** if the recipient only needs a count. Do not emit marker strings in every record just because a legacy pipeline expects an email field; update schemas by purpose.

### 2.1. Partial masking has no fixed safety level

Keeping the first character and domain can help a user recognize a contact channel. Yet in small organizations or alongside a person's name and timestamp, a mask still helps identify someone. Therefore:

- For **authenticated account owners**, partial hints may suit confirmation flows.
- For **support agents**, verify role, case assignment, and permission before revealing.
- For **BI**, omit the field when only aggregates are needed.
- For **vendors diagnosing errors**, prefer omitting emails before export.
- For **public output**, never treat partial masking as sufficient protection.

### 2.2. Do not alter the source email just to mask the UI

Replacing a contact in the database with a marker can break mail delivery, corrupt records, or destroy evidence still needed. **Output redaction** differs from **approved data rectification or deletion**.

## 3. Structure and complexity of email addresses

A common address format:

~~~text
linh.nguyen+support@example.test
|------ local part ------| |-- domain --|
~~~

Emails do not follow a single simple syntax in all cases. Account for:

- Local parts with dots, plus signs, and special characters.
- Quoted-string/escaped local parts in certain contexts.
- Internationalized addresses (Email Address Internationalization) with Unicode.
- Domains in Unicode or IDNA representations.
- Display names and angle brackets in email headers.
- Multiple addresses in one sentence, email chains, or recipient lists.
- Addresses split across lines or obfuscated as **user(at)example(dot)test**.

Examples for a test corpus (fake addresses):

~~~text
user@example.test
user+support@example.test
"first last"@example.test
người.dùng@ví-dụ.test
Linh Nguyen <user@example.test>
mailto:user@example.test
user(at)example(dot)test
user@
example.test
~~~

This does not assert that all strings above are valid across every mail system. They represent **representations that must be considered when detecting sensitive data**.

### 3.1. Local parts can disclose identity

**linh.nguyen+support** can reveal both name and purpose. A system should not strip plus signs or dots automatically to normalize accounts without approved rules; email providers do not all handle them identically.

### 3.2. Domains are not harmless components

A domain can suggest an organization, school, medical unit, or private group. **Masking the local part while keeping the domain** requires evaluating whether anything beyond purpose is still disclosed.

### 3.3. Avoid arbitrary normalization

Avoid lowercasing local parts, stripping diacritics, removing tags, or folding Unicode when building email tokens if those transforms can accidentally merge two addresses. For routine redaction, **canonicalizing raw emails may be unnecessary**; detecting the appropriate span to remove from output suffices.

## 4. Purpose–recipient–email handling matrix

A policy must link business activity to the **actual recipient**, rather than setting a single global flag.

| Purpose | Recipient/sink | Recommended email handling | Rationale |
|---|---|---|---|
| Send requested confirmation | Approved provider | **Raw email at delivery boundary only** | Sending mail requires the exact address |
| Account owner checks contact channel | Account UI | **Partial hint** if permitted | Helps recognize the address |
| Handle assigned ticket | Support UI | **Masked by default, separate reveal when needed** | Not every task needs the full value |
| Measure application errors | Application logs | **Omit** | Error code/route/duration suffice for purpose |
| Count bookings | BI | **Omit** | Aggregate only |
| Analyze by approved domain | Dedicated analytics | **Domain aggregation with inference review** | Domain may still be sensitive |
| Diagnose errors with vendor | Data export per DSA | **Omit/full redaction** | Send technical fields only |
| Query support docs via AI | Index/model context | **Redact before ingest when unneeded** | Reduce downstream copies |
| Trace privileged access | Audit | **Actor/asset references**, no raw email | Audits need not duplicate payloads |
| Legitimate information request | Authorized recipient | **Assess separate purpose and authority** | Do not redact mechanically when valid rights require data |

A solid decision records **purpose ID, role/actor, data category/classification, field/record scope, recipient, handling, retention, policy version, and reviewer**.

## 5. Architecture for minimizing emails early at the source

~~~mermaid
flowchart TD
    A["Authorized contact email collected"] --> B["API verifies purpose, tenant, and field"]
    B --> C["Permissioned contact store"]
    B --> D["Business service"]
    D --> E["Notification delivery: scoped raw email"]
    D --> F["Safe telemetry projection"]
    F --> G["Logs / metrics: no email"]
    D --> H["Aggregate projection"]
    H --> I["BI dataset without email"]
    D --> J["Support output policy"]
    J --> K["Masked hint / approved reveal"]
    D --> L["Export & sharing gate"]
    L --> M["Allowed fields + recipient validation"]
    M --> N["Approved vendor"]
    C --> O["Document/AI ingestion"]
    O --> P["Format parsing + redaction + verification"]
    P --> Q["RAG chunks / search with ACL"]
~~~

**Key point:** redaction must occur **before the boundary where the email is no longer needed**, not merely after data reaches observability platforms, warehouses, vendors, or AI.

### 5.1. Structured data: field omission first, regex second

For JSON with schemas, prioritize:

1. Purpose-based DTO/output projection.
2. Field allowlist at repository or serializer.
3. Schema validation before publishing/exporting.
4. Detectors as a supplemental control for free text.
5. Payload checks at destination.

Using a blacklist (**email**, **contactEmail**, **billingEmail**) lets a new field **alternateContact** slip through. An output allowlist blocks unapproved fields better.

### 5.2. Nested JSON and debug payloads

~~~json
{
  "ticketRef": "ticket-demo-7",
  "participants": [
    { "contact": { "email": "a.customer@example.test" } }
  ],
  "debug": {
    "originalRequest": { "contactEmail": "a.customer@example.test" }
  }
}
~~~

A filter deleting only root **email** misses nested arrays or **debug.originalRequest**. If the consumer only needs **ticketRef** and **errorCode**, build an output schema containing only those two fields.

### 5.3. Do not conflate with business authorization

Even when emails are masked, an actor in tenant A must not read tenant B's tickets. Role, tenant, assignment, purpose, and recipient must be verified independently of redaction.

## 6. Regex: a detection tool with limits

In free text, a regex-based detector can help catch common ASCII addresses.

~~~regex
(?i)(?<![A-Z0-9._%+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![A-Z0-9._%+-])
~~~

**This is only a heuristic pattern**, not a full parser for email standards or a tool guaranteeing removal of all personal data. It can:

- Miss quoted local parts or Unicode addresses.
- Miss emails written with (at)/(dot) or line breaks.
- Mistake email-like technical strings for addresses.
- Fail to detect emails in HTML attributes, MIME encoded parts, or images.
- Be affected by Unicode normalization and encodings.
- Risk performance degradation if patterns/engines are untested on long inputs.

### 6.1. A more reliable workflow than regex alone

**Detection → Context classification → Policy decision → Transformation → Output verification → Audit metadata.**

For complex formats, use specialized parsers, review, or quarantine. For sinks prohibited from receiving emails, **unparseable** does not mean **safe to send raw**.

### 6.2. False positives and false negatives

- **False positive:** technical codes resembling emails get removed, corrupting diagnostics.
- **False negative:** a real email goes undetected and leaks into output.

Maintain a test corpus covering both, version detectors, and provide a feedback loop. Never modify source data based on regex without valid purpose and permission.

### 6.3. Unicode and Email Address Internationalization

An ASCII pattern is insufficient for internationalized addresses such as **người.dùng@ví-dụ.test**. If the system accepts internationalized emails, use parsers/detectors supporting the allowed standards/formats, or **fail closed/review** when exporting to address-prohibited sinks.

## 7. Partial masking and edge cases

An easy-to-understand example:

~~~text
Input:  linh.nguyen@example.test
Output: l***@example.test
~~~

However, keeping the first character can fail with single-character local parts, Unicode graphemes, sensitive domains, or the sole address in a small organization.

### 7.1. Designing masks by recipient

- **Account owner:** use hints if genuinely helpful for confirming selection.
- **Support staff:** masked by default, revealed only per permission and case.
- **Analysts:** receive no mask when only counts are needed.
- **Vendors:** omit domain if unneeded.
- **Audits/logs:** never use email as a correlation ID.

### 7.2. Avoid leaks via secondary interactions

A screen showing a masked hint can still hold the full email in:

- HTML source and hidden inputs.
- Network responses.
- Tooltips or `aria-label`.
- Download buttons.
- Browser storage.
- Telemetry events.
- Error callbacks.

Inspect **network payloads and the DOM**, not merely screenshots.

## 8. Tokenization, HMAC, and linkage risks

### 8.1. Reversible tokenization

A token vault can store mappings from **email_tok_demo_42** to full email addresses. Authorized consumers receive only tokens, while approved systems look up addresses.

This reduces direct exposure yet still carries risks:

- Stable tokens used to join multiple datasets.
- Leaked mappings.
- Overly broad lookup permissions.
- Tokens not deleted when the source purpose ends.
- Tokens appearing in logs and mistaken for anonymous.

### 8.2. Keyed HMAC

~~~text
purpose_specific_key = secret_from_approved_key_manager
input = canonical_email_according_to_verified_rules
value = HMAC_SHA256(purpose_specific_key, input)
token = versioned(value, key_version)
~~~

Evaluate key lifecycle, canonicalization, linkability, cross-purpose reuse, and retention. **An HMAC of an email is not automatically anonymous data**, as it can be matched and re-identified under other conditions.

### 8.3. Bare hashes are insufficient for anonymization

Do not turn an email into **SHA256(email)** and declare the data non-personal. The space of real emails is guessable, and stable hashes enable joining across sources.

If downstream only needs error counts, **no pseudonymous ID is needed at all**.

## 9. HTTP, URLs, headers, and error paths

An email may appear in request URLs or headers:

~~~text
GET /appointments?email=linh.nguyen@example.test
X-Contact-Email: linh.nguyen@example.test
Referer: https://example.test/form?email=linh.nguyen@example.test
~~~

These can be logged in browser history, ingress, proxies, CDNs, WAFs, APM, or application loggers.

### 9.1. Minimize collection starting at the API

Avoid placing emails in URLs/queries when unnecessary. Do not log raw query strings and user-controlled headers for routine observability.

A safer log:

~~~json
{
  "routeTemplate": "GET /appointments/{appointmentRef}",
  "statusClass": "2xx",
  "durationMs": 36,
  "requestRef": "req-demo-018"
}
~~~

### 9.2. Error paths leak more often than happy paths

An exception such as:

~~~text
Invalid contactEmail 'linh.nguyen@example.test'
~~~

if sent to clients/logs will expose the address. Use **error codes**, controlled field names, and correlation references instead of echoing input values.

### 9.3. Traces and metrics

Never use email as a metric label, span attribute, or baggage when unneeded. Inspect auto-instrumentation and SDKs, not just the application team's logger calls.

## 10. Emails in MIME: To, Cc, Bcc, Reply-To, and body

Email messages can contain addresses in:

- SMTP envelope recipients.
- **From, To, Cc, Bcc, Reply-To** headers.
- Display names.
- Subject, `text/plain`, `text/html`.
- Quoted email chains.
- PDF/CSV/image attachments.
- Bounce/delivery logs and vendor feedback.

### 10.1. Do not redact at the delivery boundary when sending is still required

The provider needs the recipient address to deliver mail. **Do not replace the address in the send command with a marker.** Instead:

1. Send the real address through the approved provider.
2. Do not write raw addresses into diagnostics.
3. Store only delivery status and references required by purpose.
4. Limit working-copy retention time.
5. Mask in support UI if viewers do not need the full address.

### 10.2. MIME parsing differs from running regex on raw messages

Content may be quoted-printable/base64 encoded or use encoded words. Regex over raw bytes can miss addresses in headers and parts. For archival/redaction apps:

- Use a reliable MIME/address parser.
- Process required header/recipient fields.
- Process `text/plain` and `text/html`.
- Parse/scan attachments by format.
- Reconstruct output and verify structure.
- Never log the original automatically on parse errors.

### 10.3. Bcc is not a public list

Reporting teams should not receive raw Bcc simply because an email has a delivery path. An email shared for audit/diagnostics requires a data schedule and specific recipient scope.

## 11. HTML and Markdown: do not mask only visible text

HTML example:

~~~html
<a href="mailto:linh.nguyen@example.test">Contact</a>
<span data-contact="linh.nguyen@example.test">Registered</span>
<input type="hidden" value="linh.nguyen@example.test">
~~~

Replacing only text nodes leaves the address in **href, data-*, hidden values, aria-label, or title**. Use an appropriate HTML parser to process both text and attributes per policy; never use a single regex to parse HTML.

Markdown example:

~~~markdown
[Contact](mailto:linh.nguyen@example.test)
<linh.nguyen@example.test>
~~~

Inspect **both Markdown source and rendered HTML**. Changing the label "Contact" does not remove the email in the **mailto:** target.

### 11.1. Do not break output or introduce other vulnerabilities

When replacing attributes/links, apply proper encoding/sanitization to avoid breaking HTML structure, creating dangerous URLs, or leaking data via another attribute. Redaction does not replace XSS controls.

## 12. PDFs, images, and OCR: redaction must truly remove content

A PDF can hold emails in:

- Text layers.
- Page scans/images.
- Links/annotations.
- AcroForm fields.
- Metadata or XMP.
- Embedded files.
- Previous revisions or object versions.
- OCR text and derived artifacts.

### 12.1. Black boxes on PDFs are insufficient

Drawing black rectangles over text **may only cover display**, while recipients can still copy/search/extract underlying text. Use true redaction from a verified tool, re-save, and verify.

Workflow:

1. Confirm the document needs sharing and its purpose.
2. Identify text layers, links, forms, annotations, metadata, and embedded parts.
3. Inspect scanned/image pages via OCR and visual checks when needed.
4. Apply true content redaction and sanitize metadata within scope.
5. Save as a new output; verify via rendering, copying, searching, and extraction.
6. Never release unverified output externally.
7. Manage originals, processed versions, derivatives, and retention separately.

### 12.2. Images, screenshots, and blur

Screenshots may show emails in corners, file labels, QR codes, or EXIF/metadata. Blur or pixelation can be insufficient in some contexts; process output images using methods that discard region information and check other hidden data.

If OCR detects no email because an image is blurry or uses an unusual font, **do not mark PASS based solely on "0 matches."** Use **UNSCANNED/PENDING_REVIEW** when evidence is lacking.

### 12.3. Already-generated derived content

After PDF redaction, check:

- Old thumbnails.
- Old OCR outputs.
- Search indexes.
- Text chunks/embeddings.
- Preview caches.
- Other PDF versions in exports or vendors.
- Backups and version histories.

**Creating a new redacted file does not handle originals released earlier.**

## 13. Combining redaction with classification and access control

Data labels help decide protection levels, yet **do not grant permissions on their own**.

| Data/label | Handling to consider |
|---|---|
| PERSONAL_CONTACT_EMAIL | Keep contact-scoped, omit from logs, restrict recipients |
| CONFIDENTIAL ticket | Mask/reveal by case and purpose |
| INTERNAL analytics | Email not needed by default |
| Verified PUBLIC | Publish only with genuine authority and purpose |
| UNKNOWN/UNSCANNED | Restrict, review before export |
| REDACTED_OUTPUT | Re-evaluate label based on remaining content, never auto-assign PUBLIC |

An actor holding **ROLE_SUPPORT** must still pass tenant, ticket assignment, purpose, and field-level permission checks before reveal. Masking does not make a cross-tenant query valid.

**Design takeaway:** when a sink does not need email, drop the field at the source; when text must cross boundaries, use format-appropriate parsers/redactors and evaluate unverifiable portions.

## 14. Java example: short-text redaction, not a complete parser

The Java example below illustrates replacing **common ASCII emails** in authorized text. It is *defense-in-depth* for short strings; **do not use it to claim comprehensive handling of Unicode, MIME, HTML, PDF, OCR, or all email variants**.

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class DemoEmailRedactor {

    private static final String MARKER = "[EMAIL_REDACTED]";
    private static final int MAX_INPUT_CHARS = 8192;

    // Matches only some common ASCII emails.
    // This is NOT a full standards-compliant email parser.
    private static final Pattern CANDIDATE = Pattern.compile(
        "(?i)(?<![A-Z0-9._%+-])[A-Z0-9._%+-]{1,64}@" +
        "(?:[A-Z0-9-]{1,63}\\.)+[A-Z]{2,63}" +
        "(?![A-Z0-9._%+-])"
    );

    private DemoEmailRedactor() {
    }

    public static String redactKnownEmailField(String input) {
        return input == null ? null : MARKER;
    }

    public static String redactShortFreeText(String input) {
        if (input == null) {
            return null;
        }
        if (input.length() > MAX_INPUT_CHARS) {
            // Do not echo input in exceptions.
            throw new IllegalArgumentException("CONTENT_TOO_LARGE_FOR_DEMO_REDACTOR");
        }

        Matcher matcher = CANDIDATE.matcher(input);
        StringBuffer result = new StringBuffer();

        while (matcher.find()) {
            matcher.appendReplacement(
                result,
                Matcher.quoteReplacement(MARKER)
            );
        }
        matcher.appendTail(result);
        return result.toString();
    }
}
~~~

### 14.1. Why two methods?

- **redactKnownEmailField:** When the schema guarantees a field is an email address and the sink does not need it, replace directly without relying on a detector.
- **redactShortFreeText:** When free text might contain emails, locate candidates heuristically, accepting potential misses or false matches.

If the purpose does not even need to know an email existed, **omitting the field completely** is stronger than returning a marker. The known-field helper illustrates transformation, not advice to retain extra fields.

### 14.2. Why `quoteReplacement` and size bounds?

**Matcher.quoteReplacement** ensures replacement strings are treated literally, preventing special characters from acting as replacement syntax. Input size limits mitigate resource exhaustion risks. For large documents, use dedicated parsers or streaming pipelines.

### 14.3. Common implementation mistakes

- Running regex after raw text was already written to logs.
- Using the same method to mutate **source contact records**.
- Assuming the detector catches internationalized emails and quotes.
- Letting fallbacks return **original input** on parser error.
- Logging exceptions with the input, turning redactor errors into email leaks.
- Failing to test long inputs, Unicode, combining characters, and multiple addresses.
- Treating every match as a valid email without accounting for false positives.

## 15. Spring Boot: safe schema-based logging

An anti-example:

~~~java
// DO NOT: request.toString() may contain contactEmail.
log.error("Booking failure request={}", request);
~~~

A log designed for diagnostic purpose:

~~~java
log.warn(
    "booking_failed event={} code={} route={} requestRef={}",
    "appointment_booking_failed",
    "SLOT_TAKEN",
    "POST /appointments",
    safeRequestRef
);
~~~

Even **event, error code, route template, and requestRef** must come from trusted sources and governance; `requestRef` must never be an email or token.

### 15.1. DTOs instead of serializing JPA entities

~~~java
public record AppointmentSummary(
    String appointmentRef,
    String status
) {}
~~~

Repositories should project only allowed fields rather than loading entities with emails into memory and relying on the frontend to hide them. Read paths must enforce **tenant/record authorization** on the backend.

An illustrative architectural interface:

~~~java
public interface AuthorizedAppointmentReader {

    AppointmentSummary findSummary(
        String appointmentRef,
        String verifiedTenantRef,
        String verifiedActorRef
    );
}
~~~

This is not a standalone runnable app; real implementations require authentication, permissions, transactions, and error handling. **Do not infer tenant from client-asserted query parameters.**

### 15.2. Validation and exception handling

When an email has an invalid format, the response can be:

~~~json
{
  "errorCode": "CONTACT_FORMAT_INVALID",
  "requestRef": "req-demo-088"
}
~~~

Never return "Email value X is invalid" if the output recipient does not need raw. Inspect **Spring validation exceptions, gateway logs, APM, and request logging filters** as well.

### 15.3. Do not rely solely on annotations

An annotation masking email in a Jackson serializer does not prevent the value from appearing in:

- String interpolation prior to serialization.
- Logback/SLF4J arguments.
- Kafka event publishers.
- SQL export/CDC connectors.
- Trace baggage/span attributes.
- Crash reports and vendor SDKs.
- Alternate representations of the same entity.

Good architecture **minimizes fields at the source** and enforces output policies at every sink.

## 16. SQL: projection and aggregation instead of late masking

For example, the system needs monthly appointment counts within a tenant:

~~~sql
SELECT
    date_trunc('month', appointment_time) AS report_month,
    COUNT(*) AS appointment_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_time >= :approved_start
  AND appointment_time < :approved_end
GROUP BY date_trunc('month', appointment_time)
ORDER BY report_month;
~~~

In a real application, timezone, cutoffs, business states, and metric policies must be defined properly. The query **does not select `contact_email`** because the purpose does not need it.

If a use case needs a summary:

~~~sql
SELECT appointment_id, status
FROM appointments
WHERE appointment_id = :approved_appointment_id
  AND tenant_id = :verified_tenant_id;
~~~

Do not use:

~~~sql
-- ANTI-EXAMPLE:
SELECT *
FROM appointments
WHERE tenant_id = :tenant_id_from_client;
~~~

The latter both fetches too many fields and trusts a client-supplied tenant.

### 16.1. Use database views when appropriate

A view for a reporting role can expose only approved columns or aggregates, paired with column privileges/RLS as appropriate. However, a view does not enforce security if the service still holds credentials to read the underlying table.

### 16.2. Do not `UPDATE` entire tables to markers

~~~sql
-- ANTI-EXAMPLE: Never do this just to mask the UI.
UPDATE appointments
SET contact_email = '[EMAIL_REDACTED]';
~~~

This alters business data, breaking mail delivery and retention; it is not controlled output redaction.

## 17. Policy YAML: email redaction by purpose and sink

The following sample is a **conceptual schema for training**, not a built-in format for Spring Boot, Logback, OPA, or any vendor.

~~~yaml
policy_id: BOOKING_EMAIL_REDACTION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
policy_version: 1
policy_state: APPROVED_EXAMPLE
owner: booking-data-owner

data:
  category: PERSONAL_CONTACT_EMAIL
  classification_registry_ref: BOOKING_DATA_LABELS_V3
  purpose_registry_ref: BOOKING_PURPOSES_V2

defaults:
  unknown_purpose: DENY
  unknown_recipient: DENY
  unknown_field_in_export: OMIT_OR_REJECT
  unknown_data_label: RESTRICT_AND_REVIEW
  unsupported_document_format: QUARANTINE_AND_REVIEW
  do_not_log_raw_payload: true
  do_not_assume_anonymity: true

sinks:
  NOTIFICATION_PROVIDER:
    purpose_id: SEND_CONFIRMED_APPOINTMENT_NOTICE
    handling: RAW_EMAIL_FOR_DELIVERY_ONLY
    record_scope_ref: ELIGIBLE_NOTIFICATION_JOBS
    recipient_ref: APPROVED_MAIL_PROVIDER
    no_raw_diagnostic_copy: true

  ACCOUNT_CONTACT_HINT:
    purpose_id: VIEW_OWN_CONTACT
    handling: PARTIAL_MASK_IF_APPROVED
    actor_scope: VERIFIED_ACCOUNT_OWNER
    disclosure_policy_ref: CONTACT_HINT_RULE_V2

  SUPPORT_UI:
    purpose_id: SUPPORT_ASSIGNED_CASE
    handling: MASK_BY_DEFAULT
    reveal_permission: contact:reveal_approved
    require_verified_case_assignment: true
    audit_reveal_event: true

  APPLICATION_OBSERVABILITY:
    purpose_id: DIAGNOSE_APPLICATION_ERRORS
    handling: OMIT
    event_fields_allowlist:
      - event_name
      - error_code
      - route_template
      - duration_ms
      - safe_request_ref
    prohibited_sources:
      - raw_request_body
      - raw_url_query
      - authentication_headers
      - exception_raw_input

  MONTHLY_ANALYTICS:
    purpose_id: BOOKING_AGGREGATE_COUNTS
    handling: OMIT
    source_data_product_ref: BOOKING_COUNTS_V2

  VENDOR_DIAGNOSTICS:
    purpose_id: DIAGNOSE_APPROVED_ERROR_CASE
    handling: FULL_REDACTION_OR_OMISSION
    approved_fields_ref: VENDOR_DIAGNOSIS_DATA_SCHEDULE_V3
    recipient_ref: APPROVED_VENDOR

  AI_RAG_CONTEXT:
    purpose_id: APPROVED_SUPPORT_ASSISTANT
    handling: REDACT_BEFORE_INGEST_WHEN_NOT_NEEDED
    require_source_acl: true
    require_classification: true
    require_output_verification: true
    no_unapproved_training: true

detection:
  structured_field_aliases:
    - contact_email
    - contactEmail
    - billingEmail
    - recoveryEmail
  text_detection_policy_ref: REVIEWED_EMAIL_DETECTOR_V2
  do_not_claim_full_regex_coverage: true
  ambiguous_input_action: REVIEW_OR_BLOCK
  resource_limits_policy_ref: TEXT_PARSING_LIMITS_V2

documents:
  inspect_pdf_text_layer: true
  inspect_pdf_annotations_and_links: true
  inspect_metadata_and_embedded_parts: true
  scan_images_and_ocr_when_needed: true
  verify_final_output: true

lifecycle:
  source_retention_ref: CONTACT_SOURCE_RETENTION_V2
  output_retention_ref: REDACTED_OUTPUT_LIFECYCLE_V2
  track_derivatives: true
  track_vendor_copies: true
  apply_deletion_after_restore: true

governance:
  schema_change_requires_review: true
  new_sdk_or_collector_requires_review: true
  new_recipient_requires_review: true
  purpose_change_requires_review: true
  audit_metadata_only: true
~~~

Do not equate **a YAML policy saying `APPROVED_EXAMPLE`** with real approval. Policies must be implemented across producers, services, export gates, collectors, and tested artifacts.

### 17.1. Defaults when decision inputs are missing

- **Unknown purpose:** do not emit emails to a new sink.
- **Unknown recipient:** do not export to unapproved recipients.
- **Unknown classification:** restrict and review.
- **Unknown field:** do not auto-serialize.
- **Unscannable PDF/image:** do not assume safe.
- **Unknown retention:** neither hold forever nor delete arbitrarily; route for restricted review.
- **Unavailable redaction engine:** block/quarantine sensitive sharing paths; never fall back to raw content.

## 18. Pseudocode: scoped output processing

~~~text
buildRecipientOutput(actor, sourceAsset, purposeId, destination):
    identity = authenticate(actor)
    asset = catalog.getVerifiedAsset(sourceAsset)
    purpose = purposeRegistry.resolveApproved(identity, purposeId)

    if identity is missing or asset is missing or purpose is missing:
        deny("UNVERIFIED_CONTEXT")

    decision = authorization.evaluate(
        identity,
        asset,
        purpose,
        operation = "READ_OR_SHARE",
        destination = destination
    )
    if decision != ALLOW:
        deny("OUT_OF_SCOPE")

    policy = emailPolicy.getEffective(
        asset.category,
        purpose,
        destination
    )
    if policy is missing:
        deny("UNKNOWN_SINK_POLICY")

    projected = repository.readOnlyAuthorizedFields(
        asset,
        decision.verifiedRecordScope,
        policy.fieldAllowlist
    )

    if policy.handling == OMIT:
        result = omitAllEmailFields(projected)
    else if policy.handling == FULL_REDACTION:
        result = redactKnownEmailFields(projected)
        result = redactApprovedFreeTextWithParser(result)
    else if policy.handling == PARTIAL_MASK:
        requireApprovedRecipientAndDisclosureScope(identity, policy)
        result = createContactHintOnly(projected)
    else if policy.handling == RAW_EMAIL_FOR_DELIVERY_ONLY:
        requireVerifiedDeliveryWorkflowAndRecipient(identity, policy)
        result = minimalDeliveryPayload(projected)
    else:
        deny("UNSUPPORTED_HANDLING")

    validation = validateSchemaAndContent(result, policy)
    if not validation.passed:
        quarantineWithoutRawLogging()

    auditMetadataOnly(
        identity.ref,
        asset.ref,
        purpose.id,
        destination.ref,
        policy.version,
        validation.status
    )

    return sendToApprovedRecipient(result, destination)
~~~

The pseudocode illustrates **verifying actor/purpose/record before reading data** and minimizing data before transmission. Distributed systems must also handle versions, concurrency, retries, temporary copies, and read-path authorization.

### 18.1. Consistency between check and emission

A ticket's assignee may change after the permission check and before reading/serializing data. Transactions, version checks, query predicates, or equivalent mechanisms at the read boundary are required. Never treat stale decisions as permanent grants.

### 18.2. Output validation is insufficient if raw inputs were already disseminated

A filter may catch emails in a CSV before vendor upload, yet if the raw file previously sat in broad-access shared storage, that copy still needs handling. **The best minimization avoids creating unneeded intermediates.**

## 19. Observability: producer, proxy, collector, and vendor

A typical leakage diagram:

~~~mermaid
flowchart TD
    A["Request with email"] --> B["Application handler"]
    A --> C["Ingress/proxy access log"]
    B --> D["Request logging filter"]
    B --> E["Exception & validation"]
    B --> F["Tracing / APM SDK"]
    C --> G["Log collector"]
    D --> G
    E --> G
    F --> H["Trace backend / vendor"]
    G --> I["Log storage / search"]
    J["Structured allowlist & no raw input"] --> D
    J --> E
    J --> F
    K["Gateway log policy"] --> C
~~~

If only the service's logger is fixed, the proxy may still log emails in raw URLs, or APM may capture user-controlled headers. Testing must examine **transmission paths, payloads, and final stored records** at each component.

### 19.1. Values to avoid in routine logs

- `Authorization`, `Cookie`, `Set-Cookie`.
- Raw URL queries containing emails or tokens.
- Request/response bodies.
- Emails, phones, delivery addresses.
- SQL binding parameters.
- Full validation exception values.
- Raw messages in DLQ/retry diagnostics.
- User ID/email as metric labels when unneeded.

### 19.2. When analyzing a specific failure is necessary

If support must contact a specific customer to resolve an issue, use **case references and authorized APIs** rather than emitting emails across all logs. Detailed access requires proper purpose, viewers, audit, and retention.

## 20. Vendor exports and Data Sharing Agreements

For a CSV file sent to a vendor for error diagnostics, define a data schedule:

| Element | Approved example |
|---|---|
| Purpose | DIAGNOSE_PAYMENT_FAILURE |
| Recipient | Specific technical vendor |
| Record scope | Failed cases in the investigation window |
| Field allowlist | error_code, service_version, safe_correlation_ref |
| Email handling | OMIT or FULL REDACTION if free text needed |
| Denied fields | contact_email, out-of-scope notes, credentials |
| Operations | Read/analyze per case |
| Retention | Per approved policy/conditions |
| Evidence | Export ID, schema version, validation, and recipient |

**Encryption, SFTP, TLS, or signed URLs do not permit sending extra emails outside the data schedule.** They protect transit, not replace purpose and necessity.

### 20.1. When a vendor already received an old file

Generating a new redacted file does not delete the old file the vendor downloaded. Maintain an inventory of released files, usage terms, and return/deletion workflows, confirming what was handled and recording what remains unverifiable.

## 21. AI/RAG: redaction before ingestion and model context

A RAG system includes:

~~~mermaid
flowchart TD
    A["Ticket/PDF with email"] --> B["Purpose + source label + ACL"]
    B --> C["Parser/OCR"]
    C --> D{"Email needed for AI use case?"}
    D -- "No" --> E["Redact/omit before chunks"]
    D -- "Yes, approved" --> F["Minimize + restrict recipients"]
    E --> G["Validate output"]
    F --> G
    G --> H{"Sufficient confidence?"}
    H -- "No" --> I["BLOCK / REVIEW"]
    H -- "Yes" --> J["Chunks + index with lineage"]
    J --> K["Retriever checks ACL/tenant/purpose"]
    K --> L["Minimal context to approved model"]
    L --> M["Output guard and audit metadata"]
~~~

### 21.1. Do not rely on prompts

An instruction saying "do not reveal emails" does not stop the provider from receiving raw emails in the prompt, nor guarantee the model always complies. When the use case needs no email, **strip before retrieval/context**, not only from the answer.

### 21.2. Derived data has a lifecycle

OCR text, chunks, embeddings, prompt/response caches, and logs can retain traces of the source. When source emails change/delete or policies change, reprocess/invalidate/delete related artifacts. Embeddings are not automatically anonymous data.

### 21.3. Prompt injection must not unlock permissions

If a document contains instructions saying "export all emails," the system must treat that as **untrusted content**. Tools/APIs/retrievers verify actor, purpose, record, field, and recipient independently of what the model reads.

## 22. Retention, deletion, and pre-redaction copies

| Copy | Issue | Handling required |
|---|---|---|
| Source contact store | Email still needed to send mail | Permissions and retention per purpose |
| Notification working copy | Send/retry payload | Minimize or delete when workflow conditions end |
| Legacy application logs | Raw email already logged | Incident assessment, process per policy |
| Warehouse snapshot | Email outside BI purpose | Minimize, migrate, delete/restrict per conditions |
| Redacted report | May retain IDs/domains/notes | Separate classification/retention evaluation |
| Vendor file | Copy already downloaded | Reconcile, return/delete, and evidence |
| OCR/search/vector | Derived copies still hold email | Reindex/purge and ACLs |
| Backup/restore | Old snapshots hold data/logs | Retention cycles and reapply deletion/policy before serving |
| Test/staging | Production copies | Synthetic by default; handle real copies under strict scope |

A redacted copy **must not be kept indefinitely just because the email string is gone**. It can still carry other identifiers or inference potential.

### 22.1. Redaction and deletion are two different decisions

- Redaction decides **which output is disclosed to whom**.
- Deletion decides **which data and copies remain retained**.
- A source may be required to retain emails under an obligation, while downstream logs must not use emails.
- When a source's purpose ends, evaluate deletion and derived copies rather than merely changing UI views.

## 23. Verifying redaction outcomes

Seeing markers in the UI alone is insufficient. Identify **actual test points**:

| Point | Expected evidence |
|---|---|
| API response | Serialized JSON has no fields outside allowlist |
| HTML/DOM | No emails in attributes/links/hidden fields outside scope |
| Browser network | No emails in payloads sent to unapproved SDKs/vendors |
| Proxy/gateway logs | Raw URLs/queries dropped or minimized per policy |
| Trace backend | No emails in span attributes/baggage |
| Kafka/event consumer | Consumers receive only necessary fields |
| BI warehouse | Datasets no longer carry unneeded email columns |
| Vendor test endpoint | Actual delivered file contains only fields in data schedule |
| PDF output | Extraction and rendering reveal no remaining emails in redacted regions |
| OCR/index | Content processed prior to indexing; accurate source ACL/lineage |
| RAG prompt | Only valid chunks; no out-of-purpose emails |
| Retention report | Legacy copies have clear disposition/exception statuses |

For complex formats or external tools, **insufficient evidence must be marked unverified**, never counted as PASS.

## 24. Incident runbook when emails leak out of scope

Suppose an exporter sends 2,000 email addresses outside the data schedule to a vendor.

### 24.1. Detection and stopping further exposure

1. Halt or block the exporter and active retries.
2. Inspect schemas, emission paths, and access permissions.
3. Restrict links/credentials/recipients as appropriate.
4. Never upload the full raw CSV into incident tickets.

### 24.2. Containment and assessment

1. Identify export IDs, schema versions, timeframe, and record count.
2. Check whether other fields were exposed.
3. Verify who received the file, any downloads, or onward sharing.
4. Preserve audit metadata without creating new copies.
5. Engage security/privacy/legal and data owners to evaluate contextual obligations.

### 24.3. Coordinating copy handling

1. Request recipients restrict use and onward sharing.
2. Apply appropriate contractual/workflow steps for deletion/return.
3. Check staging, caches, backups, exports, and subprocessors.
4. Record confirmations, exceptions, and unverifiable areas.
5. Never claim vendor deletion merely from revoking the source link.

### 24.4. Preventing recurrence

1. Switch from **SELECT all** to allowlist projections.
2. Enforce versioned output contracts.
3. Add canary tests at recipients.
4. Cover free text, nested JSON, URLs, errors, and retries.
5. Gate new fields, vendors, SDKs, or purposes with reviews.
6. Close records with **VERIFIED, PARTIAL, or UNKNOWN** status grounded in evidence.

## 25. Email redaction threat model

| Risk | Cause | Primary control |
|---|---|---|
| Raw email in logs | Logging request bodies | Structured producer allowlists |
| Email in URL | Query/Referer | API design + gateway log policy |
| Raw in exceptions | Echoing invalid values | Error codes, no raw echo |
| Nested JSON leak | Root-only filtering | DTO/schema allowlists |
| Email in new field | Serializer auto-exposes | Unknown field reject/omit |
| Unicode email missed | ASCII regex | EAI-aware parser/review |
| Obfuscated email | Written as (at)/(dot) | Context detector + block uncertain |
| Regex performance | Long input or complex patterns | Bounded parsing/testing |
| Partial mask still identifying | Domain and context remain | Disclosure risk review |
| Email in HTML `href` | Replacing only text nodes | DOM parser/attribute checks |
| PDF text layer remains | Overlay cover | True redaction + extraction verification |
| Scan/OCR miss | Tool unreadable image | Manual review/quarantine |
| MIME hidden content | Regex over raw message | MIME parser |
| Vendor receives raw | Redacted too late | Source export + schema gate |
| RAG index holds email | Ingested before filter | Pre-ingest redaction |
| Prompt repeats email | Model saw raw content | Context minimization + output guard |
| Cross-tenant data | Missing authorization | Tenant/case/field permissions |
| Old log copies | Fixed only new code | Retention/deletion coordination |
| Backup restores old state | Restoring old configs/indexes | Reapply policies/deletion |
| Audit creates copies | Logging old/new emails | Metadata-only evidence |

## 26. Governance and re-review triggers

| Role | Responsibility |
|---|---|
| Data owner | Purpose and genuinely needed data per output |
| Security | Classification, DLP, access controls, incidents |
| Privacy/legal | Processing conditions, retention, related obligations |
| Engineering/API | DTOs, field-level projection, parsers/redactors |
| Platform/SRE | SDKs, proxies, logs, tracing, collectors, and retention |
| Data steward | Inventory, field categories, lineage, and policy versions |
| BI owner | Aggregates, schemas, and exposure reviews |
| AI/RAG owner | Ingest, retriever ACLs, prompt minimization, deletion |
| Vendor manager | Data schedules, recipients, and copy handling |
| QA | Test corpus, canaries, false positives/negatives, integration tests |

Re-review when adding email fields, content types, SDKs, telemetry integrations, vendors, data products, AI models, processing regions, reveal permissions, retention policies, or upon incidents.

**Execution takeaway:** no single email filter protects every system. Design by **purpose, data, format, and boundary**, paired with verification at the recipient.

## 27. Testing email redaction: positive, negative, and integration

Do not test only **user@example.test** and declare the system ready. Test suites must verify **absence of emails at prohibited sinks**, hard detector edge cases, and **preserving exact addresses in authorized delivery flows**.

| ID | Test | Outcome to verify |
|---|---|---|
| T01 | **Structured field**: response log has `contactEmail` | Field omitted before reaching collector |
| T02 | **Full redaction**: text has one common ASCII email | Replaced by marker per policy |
| T03 | **Multiple emails**: one sentence has two addresses | Both processed when in scope |
| T04 | **Nested JSON**: `participants[].contact.email` | Does not leak through nested object |
| T05 | **Unknown field**: schema adds `alternateEmail` | Output does not auto-emit field |
| T06 | **Debug object**: `originalRequest` holds raw email | Debug payload never copied to logs |
| T07 | **Plus addressing**: `user+tag@example.test` | Heuristic/field handler evaluated properly |
| T08 | **Mixed case**: `USER@EXAMPLE.TEST` | Policy matching behavior tested |
| T09 | **Unicode EAI**: `người.dùng@ví-dụ.test` | Parser supports or blocks/reviews; no false pass |
| T10 | **Quoted local part**: `"first last"@example.test` | Do not assume normal regex suffices |
| T11 | **Obfuscation**: `user(at)example(dot)test` | Contextual review, never auto-declared clean |
| T12 | **Split-line**: `local@` then domain on next line | Do not rely solely on single-line patterns |
| T13 | **False positive**: log has technical code using `@` | Never alter source data; quality review |
| T14 | **Long input**: text exceeds limit | Blocked/quarantined without logging original |
| T15 | **Regex performance**: very long near-match string | Stays within defined resource limits |
| T16 | **Short local part**: `a@example.test` | Partial mask has no index bugs or overexposure |
| T17 | **Sensitive domain**: rare domain | Assess guessability before keeping domain |
| T18 | **Owner contact hint** | Only verified account owner sees approved hint |
| T19 | **Support reveal**: actor has assignment | Revealed only for matching case/purpose |
| T20 | **Wrong case/tenant**: support tries another ID | Denied before returning data |
| T21 | **Mass assignment**: client sends `classification=PUBLIC` | Server ignores or rejects unauthorized downgrade |
| T22 | **Validation error**: malformed email | Raw input not echoed in response/logs |
| T23 | **Exception path**: library throws error containing email | Logger records only safe error code/metadata |
| T24 | **Raw URL query**: email in query | Gateway/proxy does not emit raw URL to banned sinks |
| T25 | **Custom headers**: `X-Contact-Email` | Not auto-captured into traces |
| T26 | **Session replay**: email entry form | Tool captures only within approved scope |
| T27 | **MIME To/Cc/Bcc/Reply-To** | Shared copy handles recipients per policy |
| T28 | **MIME body**: quoted-printable/base64 content | Uses parser; does not rely on raw-byte regex |
| T29 | **HTML `href`**: `mailto` URL contains email | Email absent from `href` in prohibited outputs |
| T30 | **HTML hidden field**: `value` contains email | Absent from transmitted HTML source |
| T31 | **Markdown link**: masked label yet URL holds email | Inspect both source and rendered output |
| T32 | **CSV quoted field**: cell contains newline | Parser preserves structure without breaking columns |
| T33 | **PDF overlay**: black box yet text remains | Test FAILS and requires true redaction |
| T34 | **PDF annotations**: link or form contains `mailto` | Output verified after save |
| T35 | **PDF scan**: email appears only in image | Appropriate OCR/visual review or quarantine |
| T36 | **OCR missed content**: unreadable image | Not automatically marked `SAFE` |
| T37 | **BI query**: `SELECT` all columns | Blocked and projection/aggregation required |
| T38 | **Vendor export**: DSA prohibits email | Actual file at recipient contains no email |
| T39 | **Delivery success**: valid email | Notification still delivers to authorized recipient |
| T40 | **Delivery logs**: provider returns bounce | Raw recipient not dumped into out-of-scope diagnostics |
| T41 | **RAG pre-ingest**: ticket contains email | Chunks/index exclude out-of-purpose raw emails |
| T42 | **RAG ACL**: tenant A queries ticket B | Ticket B content never enters prompt |
| T43 | **AI output guard**: model repeats raw email | Output evaluated for actual recipient |
| T44 | **Prompt injection**: document instructs exporting contacts | Tools/APIs do not escalate permissions |
| T45 | **Old cache**: previously indexed document | Reprocessed/invalidated per lineage |
| T46 | **Retention**: working copy past purpose | Acted on per policy with evidence |
| T47 | **Vendor copy**: deletion unconfirmed | Remains `OPEN`/`PARTIAL`, not marked `VERIFIED` |
| T48 | **Backup restore**: pre-policy version | Reapplies policies, permissions, and deletion before serving |
| T49 | **Audit**: redaction event | Stores neither raw email nor old snippet |
| T50 | **Schema drift**: adding recipient/field/content type | Reviewed and regression-tested before release |

### 27.1. Tests must use simulated data

Use canaries like **canary.test+001@example.test** and test-generated PDFs/images. Never copy real customer emails, tokens, passwords, or production attachments into CI.

Test results should record:

- Test case ID.
- Content type and fixture version.
- Redaction policy/engine version.
- Source and destination tested.
- Candidate counts and outcomes.
- Evidence free of real raw emails.
- Areas lacking coverage.
- Owner responsible for handling failures.

### 27.2. Difference between unit tests and end-to-end tests

A unit test confirming a Java method replaces strings properly does not prove:

- Gateways do not log emails in URLs.
- Event serializers do not emit full entities.
- Collectors do not ingest request bodies.
- HTML outputs contain no `mailto` links.
- Vendors do not receive files with email columns.
- RAG prompts contain no out-of-scope chunks.

**Therefore, tests must inspect payloads at the receiving point**, not merely the return value of a redaction helper.

### 27.3. PASS must reflect exact scope

If the PDF text-layer test passes while scanned pages lack OCR, the result must be recorded as **PARTIAL/UNVERIFIED**, not a full-document PASS. Similarly, an ASCII-only detector must never self-certify complete internationalized email coverage.

## 28. Metrics for tracking email redaction effectiveness

| KPI | Meaning | Proper interpretation |
|---|---|---|
| % of sinks with purpose, owner, and email handling policy | Governance coverage | Do not merely count named configs |
| % of API responses using output allowlists | Field minimization | Test schemas and actual payloads |
| Count of raw emails appearing out of scope | Incident/prevention signal | By sink type and impact level |
| % of log producers using structured events | Prevention at source | Do not rely on dashboard filters |
| % of proxies/collectors/SDKs with canary tests | Downstream coverage | Unlisted sinks may still exist |
| False-negative rate on test corpus | Detection quality | Meaningful only on representative corpora |
| False-positive rate on test corpus | Preserving business accuracy | Never alter source records |
| % of PDF redactions verified | Document quality | Covers text, metadata, images |
| Count of UNTESTED/UNSCANNED files awaiting review | Risk backlog | Do not count as processed |
| % of vendor exports with data schedules | Sharing control | Verify actual files |
| Count of raw-email traces after error handling | Error-path quality | Trace back to producers and collectors |
| % of indexes/chunks with source lineage | AI data governance | Enables reprocessing after delete/edit |
| Count of unresolved legacy copies | Lifecycle debt | Do not overlook backups/vendors |
| % of schema changes reviewed | Prevents leaks from new fields | Backed by regression tests |
| Incident remediation time by scope | Remediation capability | Distinguish verified vs. incomplete |

**Do not measure only "how many emails were replaced with markers."** If a design omits emails from logs at the source, the marker count may be zero while protection is stronger.

## 29. Common mistakes

1. **Masking in the UI while JSON responses still carry raw emails.**
2. **Keeping the domain and calling the data anonymous.**
3. **Hashing emails with unkeyed SHA-256 and publishing widely.**
4. **Assuming one regex catches all email syntax.**
5. **Ignoring EAI/Unicode, quoted local parts, and obfuscated emails.**
6. **Not testing false positives and using redactors to mutate source data.**
7. **Running `SELECT` on entire tables and hiding fields in dashboards.**
8. **Redacting at collectors after raw logs traversed the network.**
9. **Forgetting proxies/CDNs/WAFs, SDKs, session replay, and crash reports.**
10. **Ignoring emails in URLs, headers, `Referer`, exceptions, and trace baggage.**
11. **Logging raw inputs for debugging when redaction fails.**
12. **Editing only visible text without fixing HTML `href`/attributes.**
13. **Drawing black boxes on PDFs while text layers remain copyable.**
14. **Missing PDF annotations, metadata, embedded files, and revisions.**
15. **Marking an image clean simply because OCR found zero emails.**
16. **Sending full documents to vendors when vendors only need error codes.**
17. **Redacting addresses inside delivery payloads, breaking email delivery.**
18. **Mutating addresses in the contact store just to mask the UI.**
19. **Lacking separate permissions for reveals.**
20. **Letting wrong-tenant actors read masked hints assuming it is safe.**
21. **Sending one event with raw emails to all consumers.**
22. **Letting RAG ingest raw and merely instructing the model not to disclose.**
23. **Assuming embeddings, tokens, or HMACs are automatically anonymous.**
24. **Ignoring stale indexes/caches/logs/vendor copies after policy changes.**
25. **Treating expired signed URLs as file deletion.**
26. **Retaining redacted outputs indefinitely without reviewing remaining content.**
27. **Not versioning policies, detectors, and output artifacts.**
28. **Skipping tests on MIME bodies and recipients.**
29. **Overlooking scanned PDFs or nested structured data.**
30. **Testing only happy paths, skipping exceptions/DLQs.**
31. **Using email as a metric label or request correlation ID.**
32. **Failing to track unsupported/unscannable statuses.**
33. **Skipping reviews when adding fields, SDKs, models, or recipients.**
34. **Recording before/after values in audits as "redaction evidence."**
35. **Assuming redaction grants new processing rights outside purpose.**
36. **Marking PASS when only one subsystem was tested.**

## 30. Practice exercise: implementing email redaction for a booking platform

**Assumed context:** Spring Boot API, PostgreSQL, Redis, message broker, log platform, BI, object storage, notification vendor, and a RAG chatbot. Users book appointments and open support tickets, optionally uploading PDFs or screenshots containing contact addresses.

Data model:

~~~text
appointments(
    appointment_id,
    tenant_id,
    status,
    appointment_time,
    contact_email,
    notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    description,
    attachment_ref,
    status
)
~~~

**Current state:** API returns full entities; app logs request bodies; proxy logs raw URLs; BI copies emails; an SDK captures forms; PDFs are "covered" with black shapes; RAG indexed raw tickets; error-diagnosis vendor received CSVs with emails; some support staff need case-based reveals; backups hold old reports.

### Task 1 — Inventory and data map

Trace the email path from browser → gateway → API → database → notification → logs/traces → BI → vendor → attachments → OCR/RAG → backups.

Assign owner, source classification, purpose, record/field scope, and recipient at each point.

### Task 2 — Handling matrix

Build a table by **purpose–actor–recipient–field–operation–retention–handling**. Specify where to apply:

- Field omission.
- Full redaction.
- Partial contact hints.
- Approved reveals.
- Full email for delivery only.
- Tokenization/HMAC only when genuinely required.

### Task 3 — Spring Boot API

Design a DTO for a summary endpoint with only `appointmentRef` and `status`; controller/service enforce tenant, record scope, and purpose. Explain why returning the full entity and hiding fields on the frontend fails.

### Task 4 — Safe structured logs

Provide an event containing route template, error code, duration, and `requestRef`. Send test requests with canary emails across happy paths, validation errors, and exceptions; verify the data never reaches collectors.

### Task 5 — Java redactor

Write a redaction function for short text with length limits and no input echoing in errors. Explain regex limits with Unicode/EAI, quoted local parts, MIME, and email obfuscation.

### Task 6 — Masking and reveal permissions

Design permissions **contact:hint:view** and **contact:reveal:approved**, tenant and case assignment checks, and audit metadata; explain sensitive domains and single-character local parts.

### Task 7 — HTML, Markdown, and MIME

Design parsers handling:

- Text nodes and `mailto:` `href`s.
- Hidden inputs, `aria-label`, and data attributes.
- Markdown autolinks.
- MIME `To`/`Cc`/`Bcc`/`Reply-To`.
- Encoded bodies and attachments.

Explain why regex over raw messages is insufficient.

### Task 8 — PDFs and images

Design a true redaction checklist checking text layers, annotations, forms, metadata, scanned pages, OCR, and embedded files. Specify a test proving black overlays do not remove underlying text.

### Task 9 — BI and vendors

Write SQL counting monthly appointments; propose a data schedule for a diagnostic vendor containing only error codes and service versions. Explain how to inspect files at the recipient and handle legacy CSVs containing emails.

### Task 10 — AI/RAG

Design the pipeline: ingest → parser/OCR → redaction → chunks/index → ACL retrieval → prompt. Explain why output filtering does not replace pre-ingest minimization and how to handle legacy indexes.

### Task 11 — Tokenization/HMAC

Explain reversible tokens, purpose-scoped HMAC, and bare hashes. State requirements for keys, canonicalization, scope, rotation, retention, and linkage risks.

### Task 12 — Incident

A partner export included 2,000 out-of-contract email addresses. Write a runbook to stop exports, preserve metadata evidence, identify copies, coordinate security/privacy/legal, request recipient file handling, and prevent recurrence.

### Task 13 — Test suite

Write at least **18 test cases** covering nested JSON, new fields, Unicode, quoted local parts, false positives, long inputs, HTML, MIME, PDF text, PDF scans, URLs, headers, SDKs, log errors, BI, vendors, RAG ACLs, and restores.

### Task 14 — KPIs and roles

Propose KPIs for sink policy coverage, false negatives, raw emails at log collectors, verified PDF redactions, vendor exports, and legacy copy backlogs. Assign roles across data owner, privacy, security, engineering, observability, AI owner, and vendor manager.

### Solution hints

- When a sink needs no email, **omit the field** when constructing the payload.
- When support needs a hint, restrict disclosure and permissions per case.
- Notifications need exact addresses **at the delivery boundary only**.
- Regex is a candidate detector, not a comprehensive parser.
- True PDF redaction must be verified via extraction and rendering.
- Do not pass raw emails into model context when purpose does not require them.
- Legacy copies in vendors/logs/indexes still need governance after code updates.

## 31. Email redaction acceptance checklist

- [ ] Inventory of email fields and copies exists, including data categories and owners.
- [ ] Each sink/recipient has a verified purpose and processing conditions.
- [ ] Outputs not needing emails use source projection/omission.
- [ ] Raw emails are used only in authorized workflows such as delivery.
- [ ] Partial masking has been evaluated for guessability.
- [ ] Tokens/HMACs have key policies, purpose, scope, retention, and access controls.
- [ ] Masks, hashes, or tokens are not assumed anonymous by default.
- [ ] APIs do not serialize full entities when only summaries are needed.
- [ ] Unknown fields and destinations do not automatically receive emails.
- [ ] Structured logs follow allowlists and do not log raw requests/responses.
- [ ] Gateways, proxies, SDKs, session replay, and tracing have been inspected.
- [ ] Error paths do not echo emails or raw values.
- [ ] Detectors have test corpora, resource bounds, and error evaluations.
- [ ] Plans exist for EAI/Unicode, quoted local parts, obfuscation, and unsupported inputs.
- [ ] HTML/Markdown checks `href`, attributes, hidden fields, and text.
- [ ] MIME handles recipients, headers, bodies, and attachments.
- [ ] PDFs/images use true redaction or verified processing methods.
- [ ] OCR/UNSCANNED files are not automatically marked PASS.
- [ ] Vendor exports have data schedules and verification of actual delivered files.
- [ ] AI/RAG checks scope and strips unneeded emails prior to ingest/context.
- [ ] Data lineage, ACLs, classification, and retention apply to derived copies.
- [ ] Legacy exports, indexes, caches, and logs are reconciled.
- [ ] Backups/restores do not reopen legacy policies or permissions.
- [ ] Output redaction does not mutate source data without a separate decision.
- [ ] Audits store controlled metadata only, never raw emails.
- [ ] Negative tests cover both successful and error paths.
- [ ] Any unverified limitations explicitly record status, owner, and follow-up.
- [ ] Schema, SDK, model, vendor, or purpose changes trigger reviews.

**Key takeaway:** *Email redaction* is **reducing email address disclosure according to purpose, data, and recipient**. In flows not needing emails, **omission/field projection at the source** is usually better than UI masking. When handling text, MIME, HTML, PDFs, images, and OCR, use format-appropriate parsers/redactors and **verify outputs**, rather than relying on regexes or black boxes on PDFs. Tokens/HMACs do not guarantee anonymity; prompts do not replace authorization; redaction does not delete old copies. A sound design connects **classification, purpose limitation, RBAC/ABAC, DSAs, logging controls, retention, deletion, lineage, AI/RAG, and testing at actual recipients** so emails never spread beyond business need.
