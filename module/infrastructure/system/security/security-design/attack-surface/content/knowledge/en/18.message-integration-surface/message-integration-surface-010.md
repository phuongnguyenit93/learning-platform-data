# Email integration: securing email sending, receiving, and processing flows

Email integration is how an application connects to email systems to send notifications, receive messages, process replies, or synchronize mailboxes. Applications may send emails via SMTP relays or provider APIs, receive emails via MX/inbound gateways, handle delivery/bounce events via webhooks, and access mailboxes via OAuth or APIs such as Microsoft Graph or the Gmail API. These integrations support account registration, address verification, password resets, transaction alerts, invoices, security notifications, support tickets, and partner communications.

Email integration expands the **message and integration attack surface** because it connects the application to an external ecosystem spanning multiple trust boundaries: DNS, mail transfer agents, mailbox providers, identity providers, SMTP/API credentials, webhooks, MIME content, attachments, and recipients. A misconfiguration can enable sender spoofing, mass emailing, cross-tenant data exposure, mailbox takeover, header injection, malicious attachment processing, or email-based account authentication bypasses.

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, you must inventory both outbound and inbound flows, identities used to send/read mail, domains and DNS authentication, API/SMTP credentials, templates, webhooks, mailbox scopes, data traversing providers, and auditing mechanisms. The objective is to define who can send mail on behalf of the organization, which applications can read mailboxes, which incoming emails can trigger actions, and how untrusted content is sanitized before entering the system.

## 1. What components make up an email integration?

Email is more than a notification-sending API. A complete integration often involves multiple components:

| Component | Role | Security focus |
|---|---|---|
| Application mailer | Generates content and mail send requests | Recipient authorization, templates, sensitive data, and rate limits |
| SMTP submission/relay | Accepts mail from applications and forwards it | TLS, authentication, relay restrictions, and credentials |
| Email provider API | Sends mail or manages mailboxes via HTTPS APIs | OAuth scopes, API keys, tokens, tenants, and permissions |
| Mail transfer agent (MTA) | Transfers mail between mail servers | DNS/MX, TLS, relay policies, queues, and abuse controls |
| DNS records | Publishes MX, SPF, DKIM, DMARC, and related policies | Domain ownership, record integrity, alignment, and key rotation |
| Inbound gateway/parser | Receives and parses incoming emails | MIME parsers, sender trust, attachments, and resource limits |
| Webhook/event endpoint | Receives delivery, bounce, complaint, or inbound events | Signatures, anti-replay, authorization, and idempotency |
| Mailbox/API connector | Reads, searches, or sends mail from mailboxes | OAuth consent, delegated/app permissions, and mailbox scope |
| Template/rendering engine | Builds HTML/text from business data | Contextual escaping, template injection, and URL validation |
| Attachment processor | Scans, converts, or stores attachments | Malware, MIME spoofing, archive bombs, and sandboxing |
| Audit/analytics | Tracks sends/receives, deliveries, and errors | PII, tokens, recipient visibility, and retention |

An organization may rely on multiple providers: one service for transactional email, Microsoft 365 or Google Workspace for employee mailboxes, an inbound parser for support, and a webhook platform for delivery events. Inventories must connect these components by domain, tenant, identity, and data flow.

## 2. Outbound and inbound flows

### 2.1. Outbound email flow

An outbound flow typically unfolds as follows:

1. A user or backend initiates a business request, such as an invoice or verification email.
2. The application authenticates the caller and validates authorized recipients.
3. The mailer retrieves the template, validated data, and configured sender identity.
4. The application calls SMTP submission or the email provider API using dedicated credentials.
5. The provider/MTA authenticates the domain, queues the message, and delivers to the recipient's MX.
6. The receiving mail system evaluates SPF, DKIM, DMARC, and other reputation/anti-abuse signals.
7. The provider emits delivery, bounce, complaint, or suppression events via webhooks/event streams.
8. The application updates send state and audit records.

~~~mermaid
flowchart LR
    User["User / business event"] --> App["Application mailer"]
    App --> Auth["Authorization + recipient policy"]
    Auth --> Template["Template + safe rendering"]
    Template --> Provider["SMTP relay / Email API"]
    Provider --> DNS["SPF / DKIM / DMARC"]
    DNS --> MTA["Internet mail transfer"]
    MTA --> Recipient["Recipient MX / mailbox"]
    Provider --> Events["Delivery / bounce / complaint"]
    Events --> Hook["Signed webhook"]
    Hook --> App
    App --> Audit["Audit + suppression state"]
~~~

Crucially, the application must control who can request sending mail, from which domain/address, and to which recipients. An email-sending API must never become an open relay for arbitrary callers.

### 2.2. Inbound email flow

An inbound flow typically includes:

1. A sender transmits mail to an organization-published domain or address.
2. DNS MX routes the message to a mail provider or inbound gateway.
3. The gateway accepts the connection, checking protocol rules, reputation, and spam/malware filters.
4. The provider forwards the contents to a webhook, queue, mailbox, or storage.
5. The application verifies the event/request, parses headers and MIME, and classifies content.
6. Attachments or URLs are handled in an isolated, scanned, resource-bounded pipeline.
7. The application executes business actions only after verifying sender, recipient, tokens, and required authorization.

~~~mermaid
flowchart TD
    Sender["External sender"] --> MX["MX / inbound mail gateway"]
    MX --> Filter["Spam, malware and protocol checks"]
    Filter --> Route["Mailbox / inbound route / queue"]
    Route --> Webhook["Authenticated event or webhook"]
    Webhook --> Verify["Signature, timestamp, replay check"]
    Verify --> Parse["MIME and header parser"]
    Parse --> Quarantine["Quarantine attachments / untrusted content"]
    Quarantine --> Scan["Scan, validate and classify"]
    Scan --> App["Application workflow"]
    App --> Audit["Audit, retention and response"]
~~~

Do not treat an incoming email as a trusted command merely because it targets an internal address or carries a `From` header resembling an employee address. Email is externally controlled input; verify identity and permissions in the business context.

## 3. Inventorying the email integration attack surface

Inventories should cover domains, senders, mailboxes, connectors, credentials, webhooks, templates, and where data flows.

| Field | Information to record |
|---|---|
| Integration ID | Email integration identifier |
| Business purpose | Transactional, marketing, support, alerts, mailbox sync, or inbound processing |
| Owner | Business owner, technical owner, and operations team |
| Provider | SMTP relay, cloud email API, mailbox provider, or inbound gateway |
| Domain/subdomain | Sending, receiving, tracking, and bounce domains |
| Sender identity | Permitted `From`, `Reply-To`, `Return-Path`, and display names |
| Direction | Outbound, inbound, or bidirectional |
| Entry points | API routes, jobs, queues, mailboxes, MX, webhooks, and connectors |
| Identity/auth | SMTP accounts, OAuth apps, service principals, API keys, or workload identities |
| Permission/scope | `Mail.Send`, `Mail.Read`, mailbox scopes, or equivalent SMTP permissions |
| Recipient policy | Allowlists, tenant mappings, suppressions, and external recipient rules |
| DNS authentication | SPF, DKIM selectors, DMARC policy, MTA-STS/TLS reporting if used |
| Template/content | Template owner, rendering engine, variables, and HTML policies |
| Attachment handling | File types, size limits, quarantine, scanning, and storage |
| Webhook security | Signatures, timestamps, replay protection, endpoint auth, and retries |
| Data classification | PII, invoices, reset tokens, support content, and attachments |
| Logging/retention | Message IDs, events, recipient visibility, redaction, and retention |
| Network path | Egress, proxies, provider endpoints, inbound sources, and private connectivity |
| Lifecycle | Credential rotation, app consent reviews, domain/key rotations, and decommissioning |
| Evidence | DNS snapshots, provider configs, permission reviews, test results, and verification dates |

Never store API keys, OAuth refresh tokens, SMTP passwords, webhook signing secrets, or real email contents in the inventory. Record only credential references, key IDs, scopes, owners, status, and secret manager locations.

### 3.1. Discovery sources

- DNS zones and registrar/domain management.
- Cloud email providers, SMTP relays, and mailbox administration portals.
- OAuth app registrations, enterprise applications, and consent grants.
- Repositories, IaC, CI/CD variables, secret managers, and environment configurations.
- API gateways, backend routes, scheduled jobs, queues, and workers.
- MX/inbound routing, mailbox forwarding rules, and transport rules.
- Webhook subscriptions, event destinations, and retry configurations.
- Email template repositories, CMS, and localization content.
- SIEM, message traces, delivery logs, bounce/complaint reports, and audits.
- Vendor contracts, data processing agreements, and provider integration inventories.

Reviewing application code alone is insufficient. Domains may hold stale SPF/DKIM/DMARC records, mailboxes may hold hidden forwarding rules, OAuth apps may retain long-lived consents, and providers may still send webhooks to unowned endpoints.

## 4. Sender identity and domain alignment

Email uses multiple fields to identify the sender. Common fields include:

- **From:** the address shown to recipients and generally displayed as the sender.
- **Reply-To:** the address receiving replies; may differ from `From`.
- **Return-Path / envelope sender:** the address used for SMTP bounce handling.
- **Display name:** human-readable label, easily spoofed or misleading.
- **DKIM signing domain (`d=`):** the domain signing headers/body via DKIM.
- **HELO/EHLO identity:** the hostname announced by the SMTP client when starting a session.

Not all fields are visible to end users or carry identical authentication weight. Attackers can mimic executive display names, spoof brand-like `From` addresses, or point `Reply-To` to another mailbox. Design explicit sender identities and never treat display names as authentication proof.

### 4.1. Separating domains by purpose

Separate subdomains can isolate transactional, marketing, support, and internal notifications—for example:

- `transactional.example.com`
- `news.example.com`
- `support.example.com`
- `alerts.example.com`

Separating domains/subdomains helps manage sender reputation, policies, and flows independently. However, avoid spawning too many ownerless or unmonitored domains. Align `From`, `Return-Path`, DKIM signing domains, and DMARC per flow.

### 4.2. SPF

Sender Policy Framework (SPF) publishes in DNS the servers or services authorized to send mail for an envelope sender domain. Mail receivers check whether the sending IP matches the domain's SPF policy.

Principles:

- List only providers and servers genuinely authorized to send.
- Identify all legitimate sending sources: transactional providers, mailbox platforms, CRMs, ticketing, and legacy systems.
- Avoid multiple SPF TXT records for the same domain; consolidate per SPF rules.
- Track SPF's DNS lookup limit (10 lookup-triggering terms per standard) and avoid deep include chains.
- Avoid overly permissive policies allowing all IPs without justification.
- Select an appropriate qualifier; understand differences among `-all`, `~all`, and `?all`.
- Re-audit records after adding or removing providers.

SPF authenticates the envelope sender domain; it does not directly prove the visible `From` address is genuine. DMARC uses alignment to tie SPF/DKIM results to the `From` domain.

### 4.3. DKIM

DomainKeys Identified Mail (DKIM) enables sending systems to sign selected headers and body with a private key; receivers fetch the public key from DNS to verify the signature. DKIM verifies that the message was signed by the domain and that signed content was not altered in transit.

Controls:

- Protect private signing keys inside the provider or an appropriate secret/key management system.
- Use dedicated selectors and establish key rotation workflows.
- Monitor DNS records and selectors actively used by providers.
- Restrict who can alter DKIM configurations and DNS records.
- Confirm the signing domain aligns with organizational domains.
- Never treat a DKIM pass as proof that email contents are safe or that a specific individual sent it.

A DKIM-valid email can still be a phishing message sent from a compromised legitimate domain. DKIM verifies a domain signature, not message intent or content trustworthiness.

### 4.4. DMARC

Domain-based Message Authentication, Reporting and Conformance (DMARC) binds SPF/DKIM results to the domain in the `From` header via alignment. DMARC lets domain owners publish handling policies for unaligned mail and receive reports.

Common policies:

| Policy | Meaning |
|---|---|
| `p=none` | Collect reports/monitor without asking receivers to quarantine or reject under DMARC |
| `p=quarantine` | Instruct receivers to treat DMARC failures suspiciously, typically routing to spam/quarantine |
| `p=reject` | Instruct receivers to reject mail failing DMARC per policy |

Roll out in stages: begin with monitoring, inventory all legitimate senders, fix alignment, then escalate policies. `pct` can roll out enforcement gradually where appropriate for receivers/providers. Never switch to `reject` before verifying all legitimate senders, or critical business mail may be dropped.

DMARC aggregate reports reveal unexpected senders and misconfigurations. Reports may expose sending infrastructure and recipient domains; govern destinations, retention, and access. Forensic/failure reports, if enabled, can contain sensitive data, requiring privacy and provider-support assessments.

### 4.5. How SPF, DKIM, and DMARC complement each other

| Mechanism | What it verifies | What it does not prove |
|---|---|---|
| SPF | Sending IP is authorized for the envelope sender domain | Visible `From` is genuine or content is safe |
| DKIM | Valid domain signature and signed headers/body unaltered | Specific human identity or uncompromised account |
| DMARC | SPF or DKIM aligns with the `From` domain per policy | Email is free of phishing, malware, or malicious content |

None of these mechanisms substitute for user authentication within applications or out-of-band verification of sensitive requests.

## 5. SMTP submission and relay security

Applications may send mail via SMTP submission to a provider. Distinguish Internet-facing MTA-to-MTA SMTP servers from SMTP submission accepting mail from applications or users. Submission typically requires authentication and dedicated sending policies.

### 5.1. TLS and authentication

- Require TLS when transmitting credentials and email contents over SMTP.
- Verify the SMTP server's certificate chain and hostname.
- Use provider-specified submission ports—commonly 587 with STARTTLS or 465 with implicit TLS; verify provider docs.
- Never silently downgrade to plaintext when TLS handshakes fail.
- Use dedicated credentials per application/environment.
- Never share employee mailbox passwords with backend services.
- Prefer OAuth or short-lived credentials when supported by the provider.
- Rotate/revoke credentials and monitor last-used timestamps.

STARTTLS upgrades an SMTP session to TLS; clients must confirm TLS is actually established. Issuing `STARTTLS` without checking the result or while trusting invalid certificates exposes credentials and contents.

### 5.2. Preventing open relays

An open relay is an SMTP server allowing external parties to route mail through it to unauthorized recipients without proper authentication or policy. Open relays are abused for spam, phishing, and malware, damaging domain/IP reputation.

Controls:

- Permit relaying only from authenticated identities, networks, or clients.
- Block anonymous clients from relaying to third-party domains.
- Distinguish local/authorized recipient domains from external recipients.
- Cap recipient counts, message sizes, rates, and concurrency.
- Monitor queues, deferred messages, failed auths, and outbound volumes.
- Disable unneeded relays/services and bind listeners to proper interfaces.
- Never rely solely on IP allowlists when clients can be compromised or IPs are shared.

### 5.3. Envelope sender and recipients

SMTP envelope sender/recipient control routing and bounce handling, while `From`/`To`/`Cc`/`Bcc` are message headers. Ensure applications never let callers arbitrarily set the envelope sender or send from unmanaged domains. Handle `Bcc` carefully so logging or headers never leak hidden recipients.

Never let users send mail from someone else's address simply by passing a `From` string. Sender identity must map to provider-authorized domains/addresses and caller permissions.

## 6. Email provider APIs and OAuth

Provider APIs typically use HTTPS with API keys, OAuth access tokens, or service principals. Mailbox APIs such as Microsoft Graph or the Gmail API can read, search, send, edit, or delete mail. Privileges must match exact tasks.

### 6.1. Delegated vs. application permissions

- **Delegated permissions:** the app acts within the context of a signed-in user who consented, constrained by user privileges and granted scopes.
- **Application permissions:** the app runs without a signed-in user, often holding broader access per tenant/admin consent and provider policies.

Application permissions may be necessary for automated mailers or shared-mailbox workflows, yet they carry a large blast radius if credentials leak. Restrict accessible mailboxes, resources, and operations via provider-supported policies; never grant tenant-wide read access if an app only needs to send from one service mailbox.

### 6.2. OAuth scopes and consent

Audit scopes such as send mail, read mail, read/write mailbox, offline access, contacts, or directory access. Exact scope names vary by provider. Requirements:

- Request only minimum necessary scopes.
- Separate sending apps from mailbox-reading apps when functions differ.
- Prefer delegated access when business workflows permit.
- For application permissions, scope mailbox access using appropriate provider policies.
- Review admin consents and user consents.
- Protect client secrets/certificates and refresh tokens.
- Monitor app registrations, owners, redirect URIs, and credential expirations.
- Revoke consents and credentials when integrations retire.

Do not assume short-lived access tokens are harmless if refresh tokens or app credentials can mint new tokens. Protect the entire issuance and refresh chain.

### 6.3. API keys and provider credentials

When providers use API keys:

- Provision unique keys per app/environment.
- Restrict permissions across sending, event reading, or template management per provider support.
- Store keys in secret managers; never hardcode in source, images, or client-side bundles.
- Never pass keys in query strings or logs.
- Rotate and revoke on suspected exposure.
- Monitor source IPs, volume, and API actions.
- Separate sandbox keys from production keys.

Any key with send rights can be abused for phishing or spam under the organization's identity. Alert on anomalies in volume, recipient patterns, domains, and sender identities.

## 7. Delivery, bounce, and inbound webhooks

Email providers regularly emit webhooks for delivered, deferred, bounced, complaint, opened, clicked, or inbound-message events. Webhooks are public or private endpoints invoked by providers, so protect them like any integration API.

### 7.1. Webhook verification

Prefer provider-supported HMAC or asymmetric signatures:

- Verify signatures over raw request bodies following the provider's exact algorithm and canonicalization.
- Check timestamps and enforce skew windows to reduce replays.
- Use constant-time comparisons for MACs.
- Verify keys/secrets per provider and maintain rotation processes.
- Never trust requests solely because their IP appears to belong to the provider; IP allowlists are supplementary.
- Defend against replays using event IDs/idempotency keys and persisted state.
- Cap body sizes, content types, timeouts, and request rates.
- Respond quickly after verification and enqueue heavy processing.

Some providers use challenge tokens, header shared secrets, or custom verification schemes. Follow provider documentation precisely; never invent a static secret header lacking proper signatures or strong authentication.

### 7.2. Idempotency and event ordering

Webhooks may be resent upon endpoint timeouts, missing provider acknowledgments, or retry policies. Events can also arrive late or out of order. Handlers must:

- Deduplicate using event IDs/message IDs.
- Record processing state inside idempotent transactions.
- Never assume `delivered` arrives before `open`/`click` or `bounce`.
- Reconcile final state using business rules and event timestamps/provider sequences.
- Maintain dead-letter queues and safe replay workflows.
- Avoid irreversible actions prior to event verification.

Never rely on unverified webhook events to trigger refunds, grant permissions, change payment statuses, or verify identities.

### 7.3. Protecting webhook endpoints

- Require HTTPS and valid certificates.
- Authenticate signatures/tokens per provider.
- Accept only required methods/content types.
- Limit request size and rate.
- Avoid sharing routes with unrelated admin endpoints.
- Redact email bodies, recipients, and attachment metadata in logs.
- Monitor signature failures, replays, duplicates, and retries.
- Periodically verify subscription URLs, secrets, and owners.

## 8. Inbound email and MIME parsing

Email is a complex format. A single message can carry multiple headers, multipart bodies, `text/plain`, `text/html`, inline images, attachments, nested MIME parts, encoded filenames, and transfer encodings. Parsers must handle sender-controlled input safely.

### 8.1. Header parsing and sender identity

Never parse headers via manual string splitting. Use maintained MIME/email libraries that properly handle folded headers, encoded words, duplicate headers, charsets, and malformed input.

Key fields to understand:

- `From`, `Sender`, `Reply-To`.
- `To`, `Cc`, `Bcc` (`Bcc` is typically absent in received messages).
- `Subject`, `Date`, `Message-ID`.
- `Return-Path` and `Received` chains.
- `Authentication-Results`, `DKIM-Signature`, and provider-added headers.
- `Content-Type`, `Content-Transfer-Encoding`, and MIME boundaries.

Headers can be spoofed unless inserted by a trusted MTA. Trust `Authentication-Results` only when added by a mail gateway/provider inside a defined trust boundary; external senders can inject headers with identical names. Read `Received` chains from trusted hops rather than treating every header as proof.

### 8.2. MIME types and actual content

Sender-supplied `Content-Type` and filenames may mismatch actual contents. A `.pdf` attachment may hold something else; an attachment could be an archive, HTML, SVG, or polyglot. Combine:

- Business-driven file-type allowlists.
- Magic-byte/file-signature checks and format-aware parsing.
- Size caps on raw messages, decoded bodies, and individual attachments.
- Caps on MIME part counts and multipart nesting depth.
- Rejection or isolation of unsupported formats.
- Malware scanning and sandboxed inspection.
- Never opening or rendering attachments directly inside trusted application contexts.
- Server-generated storage filenames rather than sender-supplied paths.

### 8.3. HTML email and links

HTML emails may carry script-like markup, remote images, CSS, phishing links, and tracking elements. Email clients block many active elements, yet applications rendering emails inside webviews or dashboards risk XSS if un-sanitized.

When displaying emails inside an application:

- Render `text/plain` when sufficient.
- When rendering HTML, apply maintained allowlist sanitizers stripping scripts, event handlers, dangerous URL schemes, iframes, and unnecessary elements.
- Use sandboxed iframes/isolated origins when complex HTML rendering is required.
- Never inject raw email HTML into the DOM.
- Validate URL schemes; block `javascript:`, `data:`, and prohibited schemes.
- Consider proxying remote images to curb tracking and SSRF risks; enforce egress/SSRF controls when fetching remotely.
- Warn clearly on external links and never auto-load untrusted resources.

The fact that an email client rendered HTML safely does not mean it is safe when re-rendered by your application.

## 9. Attachments, malware, and resource bounds

Email attachments regularly introduce untrusted files. Risks include malware, macros, parser exploits, archive bombs, polyglot files, path traversal during extraction, and CPU/RAM/disk exhaustion.

### 9.1. Safe processing workflow

1. Ingest messages inside an isolated zone.
2. Cap email size and MIME part counts.
3. Parse MIME using updated libraries inside isolated workers.
4. Extract attachments using server-generated filenames.
5. Verify actual file formats, extensions, and metadata.
6. Scan for malware and apply CDR where appropriate.
7. When extracting archives, enforce path-traversal checks, entry counts, decompressed byte caps, depth caps, and timeouts.
8. Store unapproved files in quarantine under least privilege.
9. Move files to active storage only after policy checks pass.
10. Record redacted audit metadata and purge temp files per retention.

Do not scan only outer email wrappers; scan child files post-extraction or conversion. Never execute or publicly serve attachments prior to inspection.

### 9.2. Resource limits

- Maximum raw email size.
- Total decoded bytes post base64/quoted-printable decoding.
- Maximum size per attachment.
- MIME part counts and nested multipart depth.
- Archive entry counts and total decompressed bytes.
- CPU, memory, wall-clock timeouts, and worker concurrency.
- Retry counts and total processing time per message.

Size metadata inside emails may be forged. Count actual bytes in streams and abort when quotas are exceeded. Error handlers must clean up staging and never leave partial files where downstream systems could mistake them as approved.

## 10. Email templates, header injection, and dynamic content

Email templates routinely combine user, order, invoice, URL, display name, and HTML data. Without context-aware encoding, attackers can inject HTML, malicious links, or spoofed headers.

### 10.1. Header injection

Header fields like `Subject`, `From` display name, `Reply-To`, and recipients must be built via email libraries. Never concatenate raw input directly into headers. CR/LF or control characters can split headers, add recipients, or alter contents if handled unsafely.

Mitigations:

- Use standard address/header APIs; never hand-serialize RFC messages via string concatenation.
- Reject CR/LF and disallowed control characters in fields.
- Validate mailbox addresses with proper parsers rather than relying solely on simple regexes.
- Cap subject/display-name lengths and recipient counts.
- Disallow callers from choosing `From`/`Return-Path` outside allowlists.
- Test Unicode, quoted display names, commas, semicolons, and folded headers.

### 10.2. Template injection and contextual escaping

Never evaluate user-supplied templates as server-side templates with access to objects or functions. If custom templates are needed, use sandboxed engines, restrict exposed variables, and block arbitrary function calls or loaders.

When rendering:

- HTML-escape data in text nodes.
- Attribute-escape data inside HTML attributes.
- URL-encode/validate URLs before placing them in `href`/`src`.
- Provide plain-text templates alongside HTML for compatibility.
- Keep user input out of CSS, JavaScript, and raw HTML.
- Validate final outputs via sanitizers whenever untrusted HTML is involved.

An HTML-escaped string is not automatically safe in URL, CSS, or JavaScript contexts. Encoding must match the exact output context.

### 10.3. Links and tokens inside emails

Verification and password-reset emails typically include tokenized links. Tokens must:

- Be generated with a cryptographic random generator.
- Have short lifespans and bind to the exact user/action.
- Be single-use or explicitly invalidated upon completion.
- Avoid embedding sensitive data directly in URLs.
- Stay out of access logs, analytics, and referrers.
- Be verified server-side prior to performing actions.
- Never construct URLs from untrusted `Host`/`X-Forwarded-Host` headers; use a configured canonical origin.

Putting reset tokens in query strings can leak them into browser history, proxy logs, or referrers. Fragments or token-exchange flows may mitigate this, provided client behavior is understood and server-side verification remains enforced.

## 11. Email for account verification and password recovery

Email frequently underpins account recovery, making the email address an access-control factor. If an email account is compromised, an attacker can intercept reset links or verification codes.

Principles:

- Never treat an entered email address as verified until the user completes the flow.
- Keep verification/reset tokens short-lived, single-use, and revocable.
- Avoid blatantly disclosing whether an account exists via differentiated responses.
- Rate-limit appropriately by account, IP, device, and destination domain.
- Never send passwords or long-lived secrets via email.
- For email address changes, verify the new address and consider notifying the old address.
- For sensitive actions, require reauthentication or step-up authentication beyond email when warranted.
- Never rely on email as the sole factor for high-impact operations if the threat model demands strong MFA.

Email delivery can be delayed, quarantined as spam, or forwarded to other mailboxes. Never build security flows assuming emails arrive instantaneously or are readable exclusively by the intended user.

## 12. Mailbox integrations and mail access permissions

Applications may connect to mailboxes to ingest support emails, create tickets, sync history, or send mail on behalf of employees. Mailbox privileges are generally far more sensitive than transactional sending privileges because mailboxes hold contracts, personal info, password resets, attachments, and internal discussions.

### 12.1. Limiting mailbox scope

- Connect only required mailboxes/shared mailboxes.
- Separate mail-reading apps from mail-sending apps when functions differ.
- Use delegated permissions when aligned with user workflows.
- For application permissions, scope accessible mailboxes via provider policies/features.
- Never grant tenant-wide read/delete access if only one support mailbox is needed.
- Never enable send-on-behalf permissions if the app only needs to read.
- Periodically review OAuth consents and app owners.
- Revoke tokens/consents when staff depart or integrations end.

### 12.2. Mailbox forwarding and rules

Mailbox rules can auto-forward mail externally, delete messages, move mail to hidden folders, or alter handling. Attackers who compromise a mailbox often create forwarding rules to quietly exfiltrate data or hide security alerts.

Monitor:

- New rules forwarding to external domains.
- Auto-forwarding enabled at the mailbox or tenant level.
- Rules hiding/deleting alerts, invoices, or security notifications.
- Changes to delegates, mailbox permissions, and send-as/send-on-behalf rights.
- New app consents granting mailbox read/send scopes.
- OAuth tokens used from anomalous clients or locations.

Enforce forwarding policies at the organization and mailbox levels rather than leaving rule governance solely to end users.

## 13. Webhooks, events, and provider subscription lifecycles

Integrations may subscribe to webhooks or event feeds for message events. Subscriptions can expire, require renewal, or point to stale URLs after domain changes.

Controls:

- Record owner, callback URL, event types, credentials, and expiry for every subscription.
- Protect subscription create/edit/delete operations via RBAC.
- Verify URL challenges/tokens per provider.
- Renew prior to expiry and alert on renewal failures.
- Delete obsolete subscriptions.
- Re-verify callback URLs after domain or ingress changes.
- Maintain webhook secret rotation workflows covering secret overlap.
- Prevent sandbox subscriptions from sending events to production endpoints and vice versa.

A stale subscription can continue shipping data to an endpoint controlled by someone else if a domain expires or DNS changes. Inventory and verify callback URL ownership across the entire lifecycle.

## 14. Privacy, email data, and retention

Emails frequently contain PII and business data: names, addresses, invoices, order IDs, tokens, support issues, conversation threads, and attachments. Providers may process data in other regions or retain messages/events under separate policies.

Questions to answer:

- Which emails contain sensitive data, and must they really be sent via email?
- How long does the provider retain message bodies, attachments, and event metadata?
- Which provider subprocessors or regions are used?
- Who can view message traces, templates, bounce reports, and mailboxes?
- Are tracking pixels/click tracking enabled, and do they comply with privacy policies?
- Do logs store recipients, subjects, URLs, or bodies?
- What is the retention for mailboxes, archives, quarantine, and backups?
- Do data deletion requests cover providers, backups, exports, and webhook stores?

Minimize data in emails: send brief notices directing users to an authenticated application instead of attaching full sensitive records. Never transmit passwords, API keys, long-lived reset secrets, or unnecessary financial details. Use encryption or secure portals per business needs.

### 14.1. Tracking pixels and click tracking

Tracking pixels and link rewriting can capture open timestamps, IPs, user agents, and click behavior. This data may constitute personal data or create privacy risks. If used:

- Enable only for approved purposes.
- Disclose appropriately in privacy notices.
- Minimize collected data and retention.
- Never treat open events as definitive proof a recipient read an email; proxies/caches and privacy protections generate false or prefetched opens.
- Protect tracking endpoints against enumeration and abuse.

## 15. Bounces, complaints, suppression, and sender reputation

Outbound emails can be deferred, bounced, or marked as spam by recipients. Systems must handle feedback to avoid repeatedly emailing invalid addresses or users who complained.

Concepts:

- **Hard bounce:** nonexistent address or permanent failure per provider classification.
- **Soft bounce / deferred:** temporary error such as full mailbox or transient server refusal.
- **Complaint:** recipient marks the message as spam.
- **Suppression list:** addresses/domains blocked from further delivery per policy.
- **Unsubscribe:** request to stop receiving marketing or policy-regulated emails.

Controls:

- Classify bounces via provider reason codes.
- Stop retrying hard bounces or complaints indefinitely.
- Apply backoff for transient failures.
- Honor unsubscribes and suppressions consistently across sending systems.
- Prevent single users from abusing APIs to blast large lists.
- Separate transactional vs. marketing consent.
- Monitor volume, complaint rates, bounce rates, and reputation.
- Protect suppression lists from unauthorized edits or deletions.

Do not treat suppression lists as unrestricted recipient databases. Limit export rights and retain only fields required to enforce policy.

## 16. Network egress and integration protection

Applications typically connect to SMTP hosts, provider APIs, OAuth token endpoints, webhook endpoints, or mailbox APIs. Control egress by hostname/port/provider endpoint and workload identity.

Principles:

- Allow only workloads needing email integration to reach required provider endpoints.
- Use HTTPS/TLS and verify certificates.
- Restrict SMTP relays to approved servers; disallow arbitrary hosts/ports.
- Never let callers control arbitrary SMTP hosts or API base URLs.
- If fetching remote images/links from emails, enforce SSRF protections and block metadata/private networks per policy.
- Route through proxies/egress gateways when centralized outbound governance is needed.
- Isolate sandbox and production egress.
- Block inbound parsers from reaching metadata services, secret endpoints, or management networks.

An email processing service can become an SSRF primitive if it automatically downloads URLs from bodies, remote images, or attachment references. Fetch URLs only when required by business logic, parse via standard libraries, restrict schemes/hosts/ports, validate DNS and resolved destination IPs, handle redirects safely, and cap response sizes and timeouts.

## 17. Secrets, key rotation, and service identities

Email integrations typically use SMTP passwords, API keys, OAuth client secrets, certificates, refresh tokens, DKIM signing keys, and webhook secrets. Every credential requires an owner, scope, rotation, and revocation plan.

Controls:

- Store credentials in secret managers or key vaults.
- Keep secrets out of source code, container images, frontend bundles, email templates, and logs.
- Separate credentials by app, environment, and function.
- Prefer workload identity/federation and short-lived tokens.
- Restrict who can read, rotate, or export secrets.
- Monitor last-used timestamps and API activity.
- Rotate prior to expiration and after staff/vendor transitions.
- Immediately revoke exposed credentials and audit activity during the exposure window.
- Verify consumers have switched to new keys before revoking old keys when overlap is needed.

DKIM private keys and webhook signing secrets carry unique impacts: an exposed key lets attackers sign forged emails under your domain or spoof events into your application. Never share one secret across providers, endpoints, or environments.

## 18. Logging, auditing, and monitoring

Email logs should answer who requested sending/receiving, which integration processed it, which recipient scope applied, what the provider returned, and how events were verified—yet logs can accidentally capture email contents or credentials.

Useful metadata:

- Integration ID, provider, environment, and sender identity.
- Internal message ID and provider message ID.
- Authenticated caller/user/workload identity.
- Recipient count and recipient domain; avoid storing full addresses unless needed.
- Template ID/version and business category.
- Event type, provider status, bounce/complaint category, and timestamp.
- Webhook event ID, signature verification outcome, and replay outcome.
- Normalized SMTP/API response codes.
- Attachment count/size/type and scan status without storing contents.
- OAuth app ID, scopes, and token operation metadata without storing tokens.
- Credential/key IDs and rotation events.

Never log passwords, API keys, OAuth tokens, refresh tokens, DKIM private keys, webhook secrets, signed link tokens, or full bodies/attachments. Subjects and recipients may also hold sensitive data; apply redaction or pseudonymization.

### 18.1. Anomalous signals

- Sudden spikes in outbound volume or new recipient domains appearing.
- An app sending from a sender identity outside the allowlist.
- Rapid climbs in hard bounce/complaint rates.
- API keys/SMTP credentials used from unfamiliar sources.
- New OAuth consents granting broad mailbox read/send scopes.
- Mailboxes creating forwarding rules to external domains.
- Spikes in webhook signature failures, stale timestamps, or event replays.
- Multiple reset/verification emails requested for the same account.
- An integration suddenly sending attachments or off-baseline content.
- Unexpected changes to SPF/DKIM/DMARC records.
- DKIM signing keys or webhook secrets rotated outside change windows.
- Spikes in inbound parser timeouts, MIME part counts, or attachment sizes.
- Bulk edits or deletions of suppression lists/unsubscribe states.

Correlate provider message traces, application audits, identity logs, DNS change histories, and ticket/change records before concluding an incident. Never rely on a single metric alone, as legitimate campaigns can also elevate volume.

## 19. Controlled email integration review workflow

A review should progress from domains and identities to contents, webhooks, and mailboxes:

1. **Lock scope:** domains, providers, mailboxes, APIs, SMTP relays, webhooks, environments, and email types permitted for review.
2. **Map data flows:** chart outbound/inbound paths, providers, DNS, mailboxes, queues, attachment processors, and log destinations.
3. **Inventory sender identities:** `From`, `Reply-To`, `Return-Path`, subdomains, domain owners, and send privileges.
4. **Inspect DNS authentication:** SPF, DKIM selectors, DMARC alignment/policy, and MTA-STS/TLS reporting if used.
5. **Inspect SMTP/API auth:** TLS, relay restrictions, OAuth scopes, app permissions, key storage, and rotation.
6. **Inspect recipient authorization:** callers, tenants, recipient allowlists, suppression, and rate limits.
7. **Inspect templates:** header construction, contextual escaping, URLs, reset tokens, and HTML rendering.
8. **Inspect inbound parsers:** MIME handling, sender trust, attachments, archives, resource limits, and quarantine.
9. **Inspect webhooks:** signatures, timestamps, anti-replay, idempotency, subscription owners, and expiry.
10. **Inspect mailbox scopes:** delegated/application permissions, forwarding rules, delegates, and app consents.
11. **Inspect privacy:** body/attachment retention, tracking, log redaction, and provider data processing.
12. **Inspect monitoring:** send volume, bounces, complaints, auth failures, DNS changes, and credential use.
13. **Model attack paths:** caller -> mailer credential -> provider/domain -> recipient, or inbound sender -> parser/webhook -> application action.
14. **Remediate and verify:** narrow privileges, fix records/policies, test with test mailboxes/domains, and update the inventory.

Send test emails strictly to authorized test mailboxes/domains. Never send spam, phishing, or malicious attachments to real recipients. Use provider sandboxes, test mailboxes, and harmless attachments to validate policies.

## 20. Example: verification and transaction notification emails

A SaaS platform uses an email provider API to send signup verifications, password resets, and invoices. Initially, the backend used a production API key authorized to send from any sender identity; the API accepted recipient, `From`, subject, and HTML body directly from the frontend. Provider webhooks updated delivery statuses, yet the endpoint checked only a static header. A separate support mailbox connected via application permissions could read every tenant's mailbox.

The review identified key risks:

- Users could send mail from spoofed addresses or to out-of-policy recipients.
- HTML/bodies could contain unescaped content and headers were vulnerable to injection.
- A broad-scoped API key was shared across multiple functions.
- Webhook events could be spoofed or replayed.
- The support connector held read access across far more mailboxes than required.

Improved design:

1. Backend accepts only defined business email types; frontend cannot submit arbitrary `From` addresses or raw HTML.
2. Sender identity maps server-side based on templates and verified domains.
3. Transactional, support, and sandbox credentials are separated and stored in a secret manager.
4. Provider API calls run over TLS with narrow token/key scopes and owned rotation schedules.
5. Recipients are validated per account/tenant with rate limits and suppressions enforced.
6. Templates enforce contextual escaping, canonical origin URLs, and short-lived single-use tokens.
7. Domains publish SPF/DKIM/DMARC; DMARC rolls out from monitoring to strict enforcement after confirming all senders.
8. Webhooks verify signatures/timestamps, block replays, and process idempotently.
9. Support connector accesses only the required shared mailbox; application permissions are scoped via provider policies.
10. Logs capture redacted message/event metadata only; alerts fire on volume, complaint, or OAuth scope changes.

The redesigned architecture restricts who can send mail, which domains/addresses are used, and which mailboxes can be read. Email remains an external channel; reset tokens and sensitive actions are verified server-side rather than trusting unauthenticated email contents or events.

## 21. Security baseline for email integrations

| Domain | Recommended baseline |
|---|---|
| Ownership | Every provider/domain/mailbox/webhook has an owner and business purpose |
| Sender identity | `From`, `Reply-To`, and `Return-Path` allowlisted; never accepted arbitrarily from callers |
| DNS | Consolidated SPF, valid DKIM signing, DMARC alignment, and monitored policy rollout |
| SMTP | Verified TLS, submission auth, relay restrictions, and zero open relays |
| Provider API | Narrow OAuth/API key scopes; separate credentials per app/environment |
| Mailbox | Delegated/application permissions matched to need; scoped mailbox access |
| Recipient | Per-user/tenant authorization, quotas, rate limits, and suppressions |
| Template | Standard email libraries, header validation, contextual escaping, and URL validation |
| Token link | Random, short-lived, single-use tokens, unlogged, using canonical origins |
| Inbound | Updated MIME parsers, clear sender trust, attachment quarantine, and resource bounds |
| Webhook | Signature/timestamp verification, anti-replay, idempotency, and subscription lifecycles |
| Attachment | Allowlists, scanning, sandboxing, archive limits, and safe storage |
| Privacy | Data minimization, retention, tracking transparency, and provider reviews |
| Secrets | Secret manager, key rotation, owners, and revocation plans |
| Network | Egress allowlists, TLS validation, and SSRF controls for remote fetches |
| Logging | Minimal message/event metadata, redaction, and independent auditing |
| Abuse response | Bounce/complaint handling, suppressions, and incident processes |
| Lifecycle | Review consents, DNS, domains, webhooks, and credentials upon changes/offboarding |

Exceptions require an owner, rationale, scope, expiration, and compensating controls. Never deploy an organization-wide API key or mailbox permission merely to save configuration effort.

## 22. Common mistakes

- **Configuring only SPF:** overlooks DKIM, DMARC alignment, and uninventoried senders.
- **Equating SPF/DKIM pass with safe email:** legitimate domains can be compromised or abused for phishing.
- **Enabling DMARC `reject` before inventorying senders:** risks dropping legitimate mail from CRMs, ticketing, or legacy systems.
- **Embedding mailbox passwords in backends:** creates long-lived credentials with broad scope.
- **Granting application permissions to read all mailboxes:** expands blast radius if app credentials leak.
- **Letting frontends pick `From`/recipients/bodies:** turns the mailer into an arbitrary email-sending tool.
- **Concatenating headers directly:** creates CRLF/header injection vulnerabilities.
- **Rendering unsanitized HTML emails:** introduces stored/reflected XSS in dashboards.
- **Trusting sender-supplied `From` or `Authentication-Results`:** bypasses mail gateway trust boundaries.
- **Trusting webhooks solely by source IP:** misses spoofing, replays, or provider config changes.
- **Handling webhooks non-idempotently:** retries can duplicate emails, refunds, or tickets.
- **Trusting attachment `Content-Type`/filenames:** misses MIME spoofing and malicious files.
- **Scanning attachments inline during API requests:** triggers timeouts, resource exhaustion, and availability issues.
- **Fetching email URLs without controls:** enables SSRF via remote images/link previews.
- **Logging reset tokens or signed links:** turns logs into credential stores.
- **Ignoring bounces/complaints/unsubscribes:** drives abuse and degrades sender reputation.
- **Overlooking forwarding rules:** compromised mailboxes can quietly exfiltrate mail externally.
- **Failing to decommission stale webhooks/OAuth apps:** data continues flowing to unowned endpoints or apps.

## 23. Testing checklist

| Test case | Expected result |
|---|---|
| Unauthorized caller requests sending email | API rejects |
| Caller supplies out-of-allowlist `From` | Backend ignores or rejects |
| Recipient belongs to another tenant | Not sent if caller lacks permission |
| Subject/display name contains CR/LF | Rejected or safely encoded |
| Template contains user-supplied HTML | Output contextually escaped/sanitized |
| Reset link uses expired or previously used token | Server rejects |
| URL constructed from arbitrary `Host` header | Ignored; configured canonical origin used |
| Invalid SMTP TLS certificate | Client rejects connection; no plaintext fallback |
| Unauthenticated SMTP relay attempt | External relaying blocked |
| Sandbox API key calls production endpoint | Rejected per provider/environment policy |
| OAuth app requests excessive scopes | Consent/policy review detects and blocks |
| Invalid webhook signature or overly stale timestamp | Request rejected |
| Resent webhook event ID | Handler processes idempotently |
| Inbound email has malformed MIME | Parser fails safely without crashing worker |
| Attachment exceeds size/part/depth limits | Rejected or quarantined |
| Attachment format outside allowlist | Not distributed or auto-opened |
| Mailbox creates external forwarding rule | Audited/alerted per policy |
| Unverified DMARC source | Detected before tightening policy |
| Bounce/complaint/unsubscribe | Suppression state updated and honored |
| Logs checked for tokens/API keys/sensitive bodies | Absent or redacted |
| Expiring webhook subscription / stale endpoint | Alerts fire and renew/decommission runs |

Record the integration ID, test mailbox, sender domain, synthetic event ID, provider response code, and timestamp. Never save credentials, reset tokens, signed URLs, or emails containing real data in reports.

## 24. Self-check

1. Which trust boundaries exist in outbound and inbound email flows?
2. What do SPF, DKIM, and DMARC verify, and what do they fail to prove?
3. Why must `From`, `Reply-To`, and envelope sender be governed separately?
4. What risks do open relays pose to domains and sending infrastructure?
5. How do delegated permissions differ from application permissions?
6. Why must email webhooks verify signatures, timestamps, and event IDs?
7. Which resources must MIME parsers and attachment processors bound?
8. How can header injection and template injection arise in email flows?
9. Why must signed reset links be short-lived, single-use, and excluded from logs?
10. How can mailbox forwarding rules and OAuth consents create data leakage paths?
11. Why cannot CORS, SPF/DKIM passes, or IP allowlists replace authorization and identity verification?
12. How should an inventory link domains, providers, identities, webhooks, mailboxes, attachments, and audit evidence?

When you can answer these questions, you can inventory email integrations from DNS/domains through SMTP/APIs, mailboxes, webhooks, and parsers; restrict send/read privileges; authenticate sender domains; handle untrusted content and attachments safely; and detect abuse via bounces, complaints, events, or credential changes. Secure email integration must be governed end-to-end across sending, receiving, processing, storage, and privilege revocation.
