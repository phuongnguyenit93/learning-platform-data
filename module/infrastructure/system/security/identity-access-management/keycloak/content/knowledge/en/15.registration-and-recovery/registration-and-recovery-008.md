# Protecting SMTP Credentials and Email Content

## Goals and context

Within the **Registration and Recovery** chapter, Keycloak uses email to verify addresses, reset passwords, and prompt users to complete account-related actions. Outbound mail infrastructure is therefore part of the identity protection chain. If SMTP credentials are compromised, attackers can send emails impersonating the service or disrupt recovery flows. If email contents leak, action links can fall into unauthorized hands.

This lesson examines both data classes: **sending authority** held in SMTP credentials and **action authority** carried inside links sent to users. Protecting the SMTP password while logging raw password-reset links leaves the workflow incomplete.

Content applies to Keycloak as a centralized identity management platform across multiple realms, multiple clients, multi-node clusters, and diverse SMTP providers. Principles do not depend on programming languages or application frameworks.

After this lesson, learners can:

- Identify where SMTP credentials and token-bearing emails can leak.
- Configure outbound mail channels with encryption, server verification, and least-privilege scope.
- Distinguish SMTP transport security, domain spoofing defense, and email content security.
- Manage secrets across deployment, backups, rotation, and incident response.
- Design email templates and observability without exposing sensitive data.

## 1. View the full path of an email

```mermaid
flowchart LR
    U[User requests action] --> K[Keycloak]
    S[Controlled secret store] --> K
    K -->|SMTP over TLS| R[SMTP relay or provider]
    R --> D[Recipient mail system]
    D --> M[User mailbox]
    M -->|HTTPS: action link| K
    K --> O[Sanitized events and metrics]
```

In this diagram, TLS from Keycloak to the relay protects **one hop** only. The relay and downstream mail handlers can still inspect message contents depending on architecture. Messages may persist in queues, sent-mail stores, anti-spam engines, email security gateways, or mailbox backups.

Standard email should never be assumed to be end-to-end encrypted. If a message contains a password-reset link, any system authorized to read message contents can see that link. Limit link validity, minimize data inside emails, and choose providers with an appropriate access model.

### Two different kinds of secrets

| Asset | Capability the data can grant | Blast radius if exposed |
|---|---|---|
| SMTP auth password or key | Send mail through relay within granted scope | Many recipients, domain reputation, sending quotas, and service trustworthiness |
| Token in email link | Execute an account action per token rules | Specific account or request; critical for password recovery |
| Profile data inside email body | Personal details and account context | Data leakage, phishing assistance, or account enumeration |
| DKIM signing key | Sign messages for a domain per config | Ability to forge domain-signed mail; typically managed by mail infrastructure |

SMTP secrets and DKIM keys are not the same thing. Keycloak may hold only relay connection credentials while the email provider manages DKIM keys. Clearly define which team owns each secret type and which operations are permitted.

## 2. Realistic threat model

| Attack point | Example | Required control |
|---|---|---|
| Realm configuration | Privileged user switches relay to a server they control | Least privilege, change auditing, and admin account protection |
| Database and backups | Data copies containing sensitive settings leak externally | Encryption, access restrictions, key management, and restore controls |
| Deployment pipeline | Secret appears in logs of a CI/CD step | Secret injection, masking, and restricted run/edit permissions |
| SMTP transport | Unencrypted connection or skipped certificate validation | Mandatory TLS and server identity verification |
| System observability | Logs record full email bodies or token-bearing URLs | Sensitive data filtering, aggregate metrics, and correlation IDs |
| Email templates | User-supplied data injected as HTML or untrusted links | Context-aware escaping, URL source control, and template reviews |
| Test mail reception | Mail catcher receives real production emails | Environment isolation, send-blocking safeguards, and test-data controls |
| Email provider account | Provider admin user compromised | MFA, function-scoped roles, and change monitoring |

One notable risk is relay reconfiguration. An attacker need not read the current SMTP password. If they can point password-reset emails toward their own relay, they can observe subsequent message contents directly. Protecting permissions to modify SMTP settings is therefore just as critical as protecting the password value itself.

## 3. Issue credentials with least-privilege scope

Create dedicated accounts or credentials solely for Keycloak's outbound mail. Never use an administrator's personal account or a shared corporate mailbox with broad unrelated permissions.

Depending on the provider, sending privileges can be scoped by domain, sender address, application, quota, or source network. Pick restrictions the provider genuinely enforces and confirm them through testing. Never assume all SMTP usernames offer identical granular permissions.

Practical principles:

- Separate credentials across production, staging, and development.
- Separate sending domains of different trust tiers when blast-radius containment is needed.
- Permit only necessary `From` addresses or domains if supported by the relay.
- Cap send rates and volumes to fit normal load, with a controlled process for quota increases.
- Restrict source networks of sending hosts when infrastructure and provider support it.
- Never grant mailbox-reading, user-management, or account-wide configuration permissions to a component that only sends mail.
- Keep provider admin accounts separate from credentials used by Keycloak.

If the relay relies on network-based trust instead of passwords, risk still remains. The relay must accurately identify valid senders and never act as an open relay. Passwordless does not mean unauthenticated or lacking source controls.

With OAuth or alternative authentication schemes, verify support across both the relay and your Keycloak version/configuration. Do not simply swap a password for an access token string and assume renewal, scopes, and auth mechanisms work automatically.

## 4. Secure SMTP connections properly with TLS

TLS must ensure two properties: transport encryption and verification that Keycloak is connecting to the exact trusted SMTP server.

### 4.1. STARTTLS vs. implicit TLS

| Pattern | How it works | Common ports |
|---|---|---|
| SMTP with STARTTLS | Begins SMTP session, then upgrades to TLS before sensitive data | 587 for message submission; other setups may use 25 |
| Implicit TLS | TLS session establishes before SMTP dialogue | 465 |

Ports are common conventions only. Follow your relay's exact configuration. Never speculatively toggle multiple SSL/STARTTLS flags at once and assume connecting successfully means it is secure.

In the realm's Email/SMTP configuration, check host, port, TLS options, and authentication for your running version. With STARTTLS, require the deployment to refuse sending credentials or email content if TLS fails to establish. Verify this behavior via testing; an option mentioning STARTTLS does not prove downgrade to cleartext is blocked.

SMTP `AUTH PLAIN` or `AUTH LOGIN` does not encrypt passwords by itself. When using them, a verified TLS channel is a critical safeguard. Never transmit credentials before the secure connection is established.

### 4.2. Certificate validation and trust

The mail server must present a valid certificate matching the configured hostname. Keycloak must trust the certificate chain through the deployment's proper trust mechanism. When using an internal CA, add the exact CA to the version's supported trust store; never disable certificate validation to bypass errors.

Test these cases:

- Expired or not-yet-valid certificates.
- Certificate mismatching the SMTP hostname.
- Missing intermediate chain certificates or untrusted CA.
- Relay failing to offer STARTTLS when TLS is required.
- Blocked network, dropped connection, or timeout.

The expected result on server verification errors is refusing to send sensitive data. If the deployment cannot satisfy this, fix configuration or introduce a properly controlled internal relay rather than disabling security checks.

## 5. Store and distribute SMTP credentials safely

### 5.1. Do not confuse UI masking with data encryption

A password field rendered as dots only stops shoulder-surfing. It does not prove the value is encrypted in the database, masked in all APIs, or stripped from realm exports.

Storage, config retrieval, and secret-reference support vary across versions, providers, and deployment tools. Trace the actual path of the value in your environment. Never promise "Keycloak protects all secrets in every export automatically" without verifying it.

Locations to inspect include:

| Location | Risk | Mitigation |
|---|---|---|
| Realm import files or deploy configs | Secret committed to repo or baked into image | Use placeholders, references, or deploy-time injection via supported mechanisms |
| Terraform state/config tools | Sensitive values stored long-term outside Keycloak | Encrypted backends, restricted access, and retention policies |
| Env vars or mounted files | Anyone with process/container access can read | Limit runtime privileges, avoid env dumps, protect files |
| Database and backups | Sensitive config travels with backups | Encryption, key management, and role-based access |
| Logs, shell history, CLI args | Values captured unexpectedly | Avoid secrets in visible args; never print sensitive payloads |
| Support bundles, heap dumps, core dumps | May contain values resident in memory | Restrict collection, transfer, and storage; sanitize or treat as sensitive |

### 5.2. Use secret stores as supported

If using a vault or secret manager integration, confirm both the provider and the SMTP config field support that reference mechanism in your deployed version. A reference syntax that works for database settings does not automatically work for a realm's SMTP password.

Never write `${...}` strings into the password field assuming Keycloak will interpolate environment variables. If that field does not support interpolation, the relay will receive the literal string as the password.

Three common approaches:

1. **Keycloak-supported secret references:** config stores a reference; a supported mechanism resolves the value when needed.
2. **Deploy-time injection via admin tooling:** tooling reads the secret with narrow permissions and updates realm config; protect requests, logs, and tool state.
3. **Internal relay isolating external send authority:** Keycloak sends to a controlled relay; the relay holds provider credentials. Secure the network and auth between Keycloak and the relay, since responsibility shifted rather than vanished.

Choice depends on environment. The goal is avoiding unnecessary secret copies and clarifying which components may read the real value.

### 5.3. Backup encryption and key management

Databases encrypted at rest still require control over who can query and export data. Encrypted backups still require restricting who can decrypt them. Storing decryption keys alongside backups with identical access erodes much of encryption's value.

Also test restores: an older backup may contain revoked SMTP credentials. Never restore old config into production and accidentally reintroduce old secrets or send real mail during a drill. Recovery environments need controlled send modes, test addresses, and a secret-refresh procedure before opening service.

## 6. Minimize email content

Password-reset emails must not contain new passwords, reusable temporary passwords, or SMTP credentials. Instead, use action links generated by a supported mechanism with appropriate scope and lifespan.

Typically sufficient content for an action email:

- Clear service name and request purpose.
- Action button or link pointing to the trusted domain.
- Expiration or note that the link is valid only for a limited time.
- Guidance to ignore or report if the recipient did not initiate it.
- Official support channel, explicitly stating not to reply with passwords or tokens.

Example plain-text content:

```text
You requested a password reset for your Learning Portal account.

Open the link below to continue:
[Keycloak-generated action link]

This link expires soon. If you did not request this action,
ignore this email and contact support through official channels.

Support will never ask you to send your password or this link.
```

Do not include role lists, groups, phone numbers, full addresses, or internal account details in the email. Subject lines and previews can appear on device lock screens; minimize sensitive data in those spots too.

### Token lifespan and reusability

Action tokens are not application access tokens. Never infer link lifespans from access token lifespans. Verify the exact token type, lifespan settings, and post-completion behavior for your version and flow.

For operations meant to succeed only once, test reusing the link after completion and after a newer request. Never assume all email action types share identical invalidation or session rules.

Forwarded emails carry their links along. Instruct users never to forward raw links to others. Support staff should investigate using correlation IDs, timestamps, and internal identifiers rather than asking for screenshots of full token-bearing emails.

## 7. Protect action URLs and templates

### 7.1. URLs must originate from trusted config

Links in emails must use Keycloak's true public URL or the domain designed for the action flow. Check hostname, HTTPS, reverse proxies, and forwarded header handling. Proxies must set or sanitize headers per configured architecture so untrusted callers cannot dictate the host appearing in emails.

Never take an arbitrary `returnUrl` from a form and place it straight into an email. Post-action redirects must rely on client settings and allowlisted URIs. Separate two concerns: the verification link's domain and the post-verification redirect target; both must be controlled.

### 7.2. Templates are security-critical code

Keycloak supports email UI customization via themes and supported components. Treat changes as code: versioned, peer-reviewed, deployed controllably, and reversible.

Template editing rules:

- Escape user data according to HTML, attribute, and URL context.
- Use escaping mechanisms and helpers supported by the theme/template engine, verifying behavior on your deployed version.
- Never disable escaping or mark user input as safe HTML just to preserve formatting.
- Never allow users to control `From`, `Reply-To`, subject, or headers via unvalidated input.
- Never build action URLs by concatenating untrusted data.
- Inspect both HTML and plain-text parts, localized variants, and preview snippets.
- Never embed scripts or password-collecting forms inside emails.

Inserting a username into HTML body text and inserting data into an `href` attribute are different contexts. Backend email syntax validation does not substitute for proper template escaping.

### 7.3. Reduce leaks via remote content and tracking

Remote images and tracking pixels can expose open times, network addresses, or identifiers to third parties. Authentication emails should minimize external dependencies and never place tokens inside image URLs, analytics parameters, or campaign tags.

Some providers rewrite links to measure clicks. This routes token-bearing URLs through tracking systems and alters verification behavior. Consider disabling click tracking on action emails if supported by your provider, then re-test the actual link path.

Email security gateways may also pre-fetch or scan links before the user clicks. Never "fix" that by disabling token validation. Test the flow against real mail reception infrastructure and ensure action completion requires appropriate user intent rather than triggering unintentionally from a scanner GET.

## 8. Anti-spoofing for sending domains and understanding limits

Transport TLS does not stop someone else from sending forged `From` emails. To help receiving servers evaluate sender authenticity, align sending domain configuration with mail infrastructure.

| Mechanism | Role | What it does not replace |
|---|---|---|
| SPF | Lets receiving servers check if sending IP is authorized for the SPF-checked domain | Content encryption or verifying user clicked link |
| DKIM | Uses signatures to verify integrity of signed parts and signing domain | Content confidentiality against parties able to read the mail |
| DMARC | Checks alignment with visible `From` domain via SPF or DKIM and publishes policy | Guaranteeing inbox placement or stopping every form of phishing |

Verify actual alignment when using third-party relays: the `From` domain, DKIM signing domain, and SPF identity must satisfy the chosen policy. Having a valid DKIM signature for an unrelated domain does not satisfy DMARC for the visible sender domain.

Pick a clear, stable sender address. `Reply-To` should point to an appropriate support channel when replies are needed, never to an arbitrary user-supplied address. Configuring SPF/DKIM/DMARC usually belongs to DNS administrators and email providers; coordinate ownership rather than just changing a field in Keycloak.

## 9. Controlled rotation of SMTP credentials

Rotation means replacing credentials while preserving delivery of essential emails. Never simply overwrite a value and wait for failures.

### Procedure when provider allows two concurrent credentials

1. Create a new credential with equal or narrower permissions and limits.
2. Store it in the secret store per procedure, ensuring no log exposure.
3. Update references/settings for the target realm and environment.
4. Confirm all nodes pick up the new value per deployment mechanism; never assume modifying a file updates every cache.
5. Send test mail to a controlled mailbox, inspect contents, and finish a real action flow.
6. Monitor auth/send error rates and inspect related realms.
7. Revoke the old credential after successful verification.
8. Purge unnecessary copies and record timestamp, operator, and change scope.

If the provider allows only one active credential, schedule the cutover and explicitly define the potential outage window. Rollback paths must match provider mechanics; never document "roll back to old password" if the old password is permanently invalidated.

### Suspected credential compromise

Prioritize stopping unauthorized use commensurate with incident severity. Never keep an exposed credential active simply because a routine cutover procedure isn't finished. Immediate revocation, pausing outbound mail, or failing over to a prepared backup relay may be needed.

In parallel, inspect provider account access, realm configuration changes, send history, source IPs, and secret copies in pipelines or logs. Rotating the secret without closing the leak path leaves the new credential exposed immediately afterward.

Revoking SMTP credentials does not invalidate already-sent action tokens. If email contents were exposed, address affected accounts and link usability via flow-appropriate measures rather than assuming changing the SMTP password closed the incident.

## 10. Environment isolation and multi-realm protection

A mail catcher in development aids testing, yet typically stores raw bodies and tokens for developers to inspect. Therefore, use only test users, test addresses, and test data. Never copy production data with real users into such an environment and turn on outbound mail.

Staging should enforce anti-misdelivery safeguards such as recipient allowlists or a relay accepting only test domains. Relay-level controls are far more reliable than reminding operators to pick test emails.

In multi-realm deployments:

- Document which realm uses which credential, who owns it, and permitted send scope.
- Check templates, `From`, hostnames, and action links per realm.
- Never assume changing SMTP in one realm updates all realms.
- Consider separating credentials when blast-radius isolation across units or tenants is needed.
- Protect bulk update tooling so production settings cannot overwrite another tenant.

Sharing a relay can ease operations, yet quota exhaustion or sender reputation issues in one tenant can affect others. Sharing should be a deliberate decision with proper monitoring and limits.

## 11. Observability without collecting raw emails

You need to know whether the system sent the email and whether the user completed the action. You do not need to log entire MIME bodies or tokens to answer those two questions.

Observability fields can include:

```json
{
  "correlation_id": "request-example-001",
  "realm": "learning",
  "mail_purpose": "account_action",
  "smtp_result_category": "accepted",
  "duration_ms": 240,
  "recipient": "l***@example.net"
}
```

This is an example for a custom observability layer, not Keycloak's default log schema. If a masked address still identifies individuals within a small dataset, continue restricting access and retention.

Never record these fields in standard logs:

```text
smtp_password
Authorization header
Full MIME body
Full URL with action token
Token in query string
Unfiltered realm config payload containing secrets
```

Reverse-proxy access logs and analytics tools can still record query strings even after application logs are filtered. Inspect the entire chain: proxy, load balancer, APM, frontend error trackers, and support tools.

Metrics to monitor include send failure rates, SMTP auth errors, TLS errors, send latency, action completion rates, and quota consumption. Distinguish relay acceptance from delivery, open, and action completion. Each step is a separate signal.

Never leave verbose SMTP debugging enabled long-term in production to chase one bug. When truly needed for diagnosis, restrict duration, viewers, test data, and storage; inspect output before shipping to centralized logging.

## 12. Deployment testing

These tests evaluate actual configuration and processes. They do not guarantee every Keycloak version shares identical secret-handling or token behavior.

### Channel and credentials

- Test messages route through the right relay, sending domain, and environment.
- Connection fails when SMTP certificate is invalid or required TLS cannot establish.
- Revoked credentials can no longer send; new credentials work across required nodes.
- Credentials lack unnecessary provider-admin or mailbox-read permissions.
- Test sending with an out-of-scope `From` to verify restrictions if supported by provider.
- Inspect outputs of deployment tools, exports, backups, and config state on the actual version using appropriate test data.

### Content and links

- Both HTML and plain-text messages contain only necessary data.
- Usernames with special characters never become unintended HTML or headers.
- Links use the exact public hostname, HTTPS, and realm.
- Test expired links, already-completed links, and links fetched by email scanners.
- Test end-to-end through the organization's real mailboxes and email security gateways.
- Confirm zero tokens appear in tracking, remote images, access logs, or error reports.

### Availability and recovery

- Slow or unreachable relays do not hang user flows indefinitely.
- Failure messages are appropriate without leaking unnecessary account details.
- Resends are rate-limited and do not cause email storms on provider recovery.
- Restoring backups into drill environments sends zero messages to real users.
- SMTP accepting mail while response drops is treated as an ambiguous state needing reconciliation rather than assuming total failure and retrying infinitely.
- Credentials of other realms or environments are never overwritten during rotation.

Link test results to Keycloak version, relay, connection type, secret delivery path, and environment. One successful send from a single node does not prove password reset works across the whole cluster.

## 13. Operational example for a learning platform

A platform uses Keycloak for several learning portals and sends verification plus password-reset mail. Operations chooses a relay with separate credentials for production and staging.

Defensive design includes:

1. Production realms use only sender addresses under domains configured with proper SPF, DKIM, and DMARC.
2. Keycloak connects to the relay over verified TLS; deployment refuses to transmit sensitive data without a secure channel.
3. Credentials come from a vetted secret distribution mechanism, never from repositories or images.
4. Templates state only service name, purpose, action link, and support guidance; roles, groups, and learning history stay out of mail.
5. Provider disables click tracking on action emails if supported by features and settings; link paths are re-tested after changes.
6. Reverse proxies strip token-bearing query strings from standard logs.
7. Staging routes via a relay allowing only test recipients.
8. During rotation, operations tests verification and reset flows, checks multiple nodes, and then revokes the old credential.
9. Upon secret exposure, responders revoke sending rights and trace leak sources; if mail contents also leaked, affected action tokens and accounts are assessed separately.

This design protects sending authority, transport, mail data, and operational continuity. Each layer solves a distinct problem and must be verified on the live system.

## 14. Key principles to remember

- SMTP credentials grant sending authority; email tokens can grant account action authority. Both require protection.
- TLS from Keycloak to the relay is not end-to-end encryption for the entire email journey.
- UI password masking does not prove databases, exports, backups, or deployment tools are secret-free.
- Never assume a secret-reference mechanism from one config section works for all SMTP fields.
- Permissions to alter relays and templates matter just as much as permissions to read passwords.
- SPF, DKIM, and DMARC defend sending-domain spoofing; they neither encrypt content nor guarantee inbox delivery.
- Minimizing sensitive content, governing links, and keeping tokens out of logs limit blast radius if one layer fails.
- Credential rotation requires testing real outbound flows; revoking credentials does not revoke already-issued links.