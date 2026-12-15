# Configuring SMTP and Testing Email Delivery

Keycloak needs to send emails for journeys such as address verification and password recovery. A misconfigured SMTP setup can allow users to log in yet prevent them from completing registration or recovering accounts when needed.

This lesson belongs to the **Realm Management** chapter, walking through per-realm email configuration, test delivery with a sandbox mailbox, and distinguishing verification levels from SMTP connection to completing an account action. The content applies to shared identity systems, independent of the language or framework of integrating applications.

## 1. Expected Outcomes

After this lesson, learners can:

- Identify the correct SMTP host, port, encryption mechanism, and authentication.
- Distinguish From, Reply-To, and envelope sender addresses.
- Configure SMTP in the exact realm and run a connection test.
- Locate the correct recipient of a test, without confusing it with an arbitrary user.
- Verify verification or password reset emails using synthetic accounts.
- Isolate network, TLS, credential, relay policy, and email URL errors.
- Protect SMTP passwords and action links when logging or sharing results.

The main example uses the `acme-mail-lab` realm and an SMTP sandbox. Do not send emails to real recipients outside the agreed testing scope.

## 2. Path of a Keycloak Email

```mermaid
sequenceDiagram
    participant U as User / Administrator
    participant K as Keycloak Realm
    participant S as SMTP Server / Relay
    participant M as Mailbox or Sandbox
    U->>K: Request action requiring email
    K->>K: Determine recipient and build content
    K->>S: Connect, TLS, and AUTH per config
    K->>S: Send envelope and message content
    S-->>K: Accept or reject via SMTP
    S->>M: Store in sandbox or process delivery
    U->>M: Open email
    U->>K: Open action link
    K->>K: Validate link and action conditions
```

There are at least four distinct levels of success:

1. Keycloak connects and authenticates to the SMTP server.
2. The SMTP server accepts the message.
3. The message appears in the expected mailbox.
4. The link and action in the email work properly.

Do not collapse all four levels into a single claim that "email works". A relay accepting a message does not guarantee it reached the Inbox; a message looking right does not guarantee the URL points back to the right realm.

Keycloak uses SMTP configured on the realm for emails such as address verification or forgot password. [Keycloak Realm Email Configuration Guide](https://www.keycloak.org/docs/latest/server_admin/#_email).

## 3. SMTP Is Configured per Realm

In the Admin Console, select the target realm and open **Realm settings → Email** per your version's UI.

```text
Realm acme-mail-lab → SMTP settings of acme-mail-lab
Realm partners      → SMTP settings of partners
```

Do not assume settings in `master` automatically apply to other realms. The same SMTP relay can be shared across realms, but value management and access permissions per realm must still be defined.

With multiple tenants, establish:

- Whether each realm uses its own sender and credentials or shares a relay.
- Who is allowed to change the SMTP host or sender address.
- Sending limits and per-realm observability.
- Procedures to rotate secrets without breaking sharing parties.

Someone with permission to change SMTP can affect the delivery path of user action emails. Grant permissions and audit changes commensurate with that impact.

## 4. Understanding Fields Before Filling Them In

### 4.1. Sender Identity

| Field | Purpose | Lab Example |
|---|---|---|
| From | Address displayed in the sender header | `no-reply@example.test` |
| From display name | Human-readable name paired with From | `Acme Identity Lab` |
| Reply to | Destination address when a user replies, if set | `support@example.test` |
| Reply to display name | Display name for the reply address | `Acme Lab Support` |
| Envelope from | Envelope address for bounce handling as configured | Leave blank if lab does not need it |

From and SMTP username are not always the same address. Real relays may only allow credentials to send from verified or permitted sender addresses.

Reply-To controls where replies go; it does not grant permission to send mail on behalf of that address. Envelope sender operates at the transport layer and may be subject to provider rules; do not use it as a way to bypass From policies.

Keycloak documentation describes the sender and envelope address fields under realm email settings. [Realm Email Fields](https://www.keycloak.org/docs/latest/server_admin/#_email).

### 4.2. Connection and Authentication

| Information | Where to Get It | Common Mistake |
|---|---|---|
| Host | SMTP server/relay configuration | Entering a URL with `https://` instead of hostname |
| Port | Guide for the server in use | Guessing from memory instead of actual mechanism |
| TLS mode | Mechanism supported and required by server | Confusing implicit TLS with STARTTLS |
| Authentication | Relay policy | Disabling AUTH on a relay requiring authentication |
| Username | Issued SMTP credential | Confusing with Keycloak user or From address |
| Password/credential | Secret store or provisioning process | Reusing Keycloak admin password |

Host is usually a hostname like `smtp.example.com` or an internal service name; this field is not a webmail interface URL.

If the provider requires an authentication mechanism other than basic password, check Keycloak version support and provider policy. Do not assume every email account allows using its web login password for SMTP.

## 5. Choosing the Right TLS Mode

Two mechanisms to distinguish:

| Mechanism | When Encryption Begins | Common Port (Not an Absolute Rule) |
|---|---|---|
| Implicit TLS | TLS starts immediately when opening connection | `465` |
| STARTTLS | Plain SMTP connection first, then upgraded to TLS | `587` |
| Unencrypted SMTP in isolated sandbox | No TLS in this lab model | `1025` in the Mailpit example |

Ports and modes must match server configuration. Do not enable every SSL/STARTTLS toggle thinking "more is better". For instance, speaking implicit TLS to a port expecting plain SMTP initiation can cause handshake failures or timeouts.

Email standards describe implicit TLS on port 465 and STARTTLS deployment on 587; actual protection depends on successful TLS negotiation and proper verification settings. [RFC 8314 on TLS for Email Submission](https://www.rfc-editor.org/info/rfc8314/).

With real relays, verify certificates, hostnames, and trust chains from where Keycloak actually runs. Do not work around certificate errors by disabling verification broadly.

The non-TLS sandbox example below is strictly for isolated lab networks and synthetic data. It is not a template for SMTP credentials over public networks.

## 6. Preparing an SMTP Sandbox

A test sandbox receives and displays emails in testing, letting you inspect content without sending mail to real users. The example uses Mailpit; you can substitute another sandbox if the same goals and connectivity conditions are met.

By default, Mailpit provides SMTP on port `1025` and a web UI on `8025`. Default SMTP has neither encryption nor authentication enabled; test configuration must reflect this accurately. [Mailpit SMTP Configuration](https://mailpit.axllent.org/docs/configuration/smtp/).

### 6.1. Example: Two Containers on One Lab Network

Assume the Keycloak lab already has container `keycloak-lab`. Create a dedicated network for the lesson if none exists:

```powershell
docker network create iam-mail-lab
```

Start the sandbox, replacing the placeholder with a verified tag or digest:

```powershell
docker run --detach --name smtp-lab `
    --network iam-mail-lab `
    --publish 127.0.0.1:8025:8025 `
    axllent/mailpit:<VERIFIED_VERSION>
```

Connect the Keycloak lab container to that network if not already connected:

```powershell
docker network connect iam-mail-lab keycloak-lab
```

If the network or container name already exists, check ownership and existing connections rather than deleting them just to rerun commands.

Key point of this topology:

```text
Keycloak container → smtp-lab:1025
Browser on host    → http://localhost:8025
```

The SMTP port is not published to the host in this example. The web UI is bound to loopback only. Do not enable external forwarding or relaying for this lab unless there is a specific testing need.

Mailpit supports a Docker image and can communicate over a container network without exposing the SMTP port to the entire host. [Mailpit Docker Guide](https://mailpit.axllent.org/docs/install/docker/).

### 6.2. Why Not Set SMTP Host to localhost?

Inside the Keycloak container, `localhost` refers to the Keycloak container itself. The SMTP sandbox is in another container, so use the name `smtp-lab` on the shared network.

If Keycloak runs directly on the host or in Kubernetes, the appropriate address will differ. Test network reachability from the **Keycloak process**, not just from a browser on your local machine.

Being able to open the web UI at `localhost:8025` only proves browser-to-sandbox-UI connectivity works; it does not prove Keycloak can reach SMTP.

## 7. Configuring the Realm for the Sandbox

In the `acme-mail-lab` realm, enter the illustrative configuration:

| Field | Value |
|---|---|
| From | `no-reply@example.test` |
| From display name | `Acme Identity Lab` |
| Reply to | `support@example.test` if needed for testing |
| Host | `smtp-lab` |
| Port | `1025` |
| Enable SSL | Disabled in this default sandbox model |
| Enable StartTLS | Disabled in this default sandbox model |
| Authentication | Disabled in this default sandbox model |

Do not enter real SMTP passwords into a sandbox that does not require authentication. If you intentionally configured Mailpit with TLS or AUTH, use matching parameters instead of the table above.

Save settings via the supported UI. Read them back to verify the right realm and ensure values are not overwritten by an automated configuration source.

### 7.1. Configuration Representation via Admin REST API

In `RealmRepresentation`, SMTP is represented by the `smtpServer` map. Example containing only non-secret sandbox settings:

```json
{
  "smtpServer": {
    "host": "smtp-lab",
    "port": "1025",
    "from": "no-reply@example.test",
    "fromDisplayName": "Acme Identity Lab",
    "replyTo": "support@example.test",
    "ssl": "false",
    "starttls": "false",
    "auth": "false"
  }
}
```

The SMTP map typically uses string values as shown. When automating, use the structure documented for the running version and explicitly verify which attributes need to be preserved; do not assume sending a partial map preserves all existing SMTP fields.

If reading the API returns a masked or omitted password, do not take the masked placeholder as the real secret and send it back. Update credentials only through supported mechanisms and procedures.

Configuring email settings via API still requires realm admin permissions and HTTPS in networked environments. [Realm and SMTP Test API Reference](https://www.keycloak.org/docs-api/latest/rest-api/).

## 8. Testing Delivery from the Admin Console

### 8.1. Preparing the Test Recipient

Before clicking **Test connection**, verify the acting admin user has an email address suitable for the sandbox, for example:

```text
admin-lab@example.test
```

Keycloak's SMTP test API describes testing against the currently logged-in user. Therefore, if the acting principal lacks an email address, the test can fail even when SMTP host and port are correct. [`testSMTPConnection` API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

If the administrator logs into `master` to manage the lab realm, distinguish that admin account's email from a business user's email inside the lab realm. Do not randomly modify another user's email just to fix a test sent to the logged-in principal.

With a service account lacking an appropriate recipient context, do not assume the test operation behaves identically to an interactive user admin console session.

### 8.2. Executing and Cross-Checking Both Sides

1. Confirm you are in `acme-mail-lab`.
2. Review the SMTP values to test.
3. Click Test connection in the UI.
4. Record the success or failure message.
5. Open `http://localhost:8025` and locate the message by recipient/timestamp.
6. Verify the From address, recipient, and test content.

A success notice in the console combined with a visible message in the sandbox provides stronger evidence than either side alone. If the GUI supports testing unsaved values, a successful test does not yet prove values are saved; save and read back settings per procedure.

Do not click send repeatedly in rapid succession. Diagnose an error using logs and responses rather than generating duplicate emails.

### 8.3. API Request Shape for Recognition

Example without SMTP credentials since the sandbox is used:

```http
POST /admin/realms/acme-mail-lab/testSMTPConnection HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <privileged-admin-token>
Content-Type: application/json

{
  "host": "smtp-lab",
  "port": "1025",
  "from": "no-reply@example.test",
  "ssl": "false",
  "starttls": "false",
  "auth": "false"
}
```

This operation triggers an actual test email, not merely a configuration read request. Never place real tokens or real passwords in sample documentation or shared logs.

## 9. Testing a Real Realm Action Email

The SMTP test mainly verifies the test-delivery path. Next, use a realistic journey with a synthetic user.

### 9.1. Testing Email Verification

Prepare a lab user:

```text
Username: mail-lab-user
Email: learner-lab@example.test
Email verified: unverified per the state to test
```

Use the supported send-verification-email function on the user page or configured journey. Then:

1. Locate the email sent to `learner-lab@example.test` in the sandbox.
2. Check the subject and body in the expected language.
3. Verify the link has the right hostname, scheme, realm, and base path.
4. Open the link in an appropriate browser context for the lab user.
5. Complete the action if the system requires additional steps.
6. Read back the user status to confirm the outcome.

Do not manually set `emailVerified=true` just to mark the email verification test as passed. That skips the exact journey under verification.

### 9.2. Testing Password Reset If in Lab Scope

With a synthetic user and permitting policy, test the forgot-password flow or an admin-sent update password action. Verify the email, link, and outcome through the actual journey.

A generic response page may be designed to limit account enumeration. Therefore, do not rely solely on an on-page message as proof that an email was sent or a user definitely exists.

Do not test against real users' email addresses. Also do not reuse password reset links in reports; links may contain tokens capable of performing sensitive actions while valid.

### 9.3. Wrong Link URL Is a Different Error Layer from SMTP

For example, the email arrived in the sandbox, but the link points to:

```text
http://keycloak-internal:8080/realms/acme-mail-lab/...
```

Whereas users must access:

```text
https://sso.example.com/realms/acme-mail-lab/...
```

The SMTP path may be working fine while hostname/proxy settings are wrong. Do not change the SMTP password to fix URLs inside email bodies.

Similarly, `localhost` only resolves to the machine running the corresponding service. When a user opens an email on their phone, `localhost` is the phone, not the lab machine.

## 10. Transitioning to a Relay with TLS and Authentication

When using a real delivery system or controlled staging environment, gather details from the relay owner:

```text
SMTP hostname and port
Implicit TLS vs. STARTTLS
Permitted authentication mechanisms
Dedicated credential for the Keycloak service
Allowed From addresses/domains
Envelope sender policies
Sending, recipient, and message size limits
How to observe message IDs, bounces, or rejections
```

Conceptual example for a relay requiring STARTTLS:

| Attribute | Illustrative Value |
|---|---|
| Host | `smtp.example.com` |
| Port | Per relay, commonly `587` for this model |
| SSL | Disabled when configured for STARTTLS per server |
| StartTLS | Enabled per relay requirement |
| Authentication | Enabled if relay requires |
| Username/credential | Provided by separate provisioning process |
| From | Address authorized by the relay |

Do not treat the table as a configuration for a specific provider. If a provider requires implicit TLS, switch to the corresponding model and retest.

SMTP credentials must be protected as secrets: never commit them, bake them into images, or print full configurations when debugging. Rotate credentials in coordination if multiple realms share them.

## 11. Delivery to Real Mailboxes Is Another Verification Layer

When the SMTP relay accepts a message but the recipient does not see it, check:

- Whether the message is queued, delayed, or bounced.
- Whether the provider's sandbox policy restricts recipients.
- Whether the sender/domain meets the relay's verification requirements.
- Whether the message landed in Spam/Junk or was filtered by mailbox rules.
- Whether the email owner configured domain authentication mechanisms for the sending system.
- Whether rate limits or quotas are taking effect.

Do not use a local capture sandbox to conclude that Internet email deliverability is guaranteed. A sandbox validates integration and content; real delivery traverses intermediaries and separate policies.

If operational support is needed, provide the timestamp, realm, email type, and relevant message ID rather than forwarding full content containing action links.

## 12. Diagnosing Errors by Layer

| Symptom | Layer to Check First | What to Inspect |
|---|---|---|
| Cannot resolve host | DNS/network from Keycloak | Hostname, container network, or service DNS |
| Connection refused | TCP/listener | Is server running, is port right? |
| Timeout | Network path or access policy | Firewall, routes, egress, and endpoints |
| TLS handshake error | Encryption and certificates | Mode, port, hostname, and trust chain |
| AUTH rejected | Credentials or provider policy | Correct user, secret, mechanism, and SMTP permissions? |
| Relay rejects sender | Sending policy | Is From/envelope sender permitted? |
| Console test fails though host/port are right | Test context | Does the logged-in user have a valid email? |
| Test succeeds but email not visible | Delivery/observation | Right recipient, sandbox, queue, and timestamp? |
| Mailpit has email but link fails to open | Action URL | Hostname, scheme, realm, base path, and client device |
| Reset password sends no email | Account journey | User, policy, status, and mail logs |
| Only one replica can send | Per-instance config/network | Are secrets, DNS, egress, and rollout config uniform? |

Read logs at the recorded timestamp. Do not enable debug or protocol trace levels and share raw output without checking for sensitive data.

A successful TCP test only proves port connectivity, not TLS, AUTH, or sending permissions. A successful SMTP test also does not prove action links and account policies are correct.

## 13. Monitoring and Operations After Configuration

Identity emails are part of the account recovery experience and should be monitored as a system function:

- Failure rates and primary causes.
- Delivery completion time via platform-supported metrics.
- Relay quotas or limits.
- Widespread failures after rotating secrets, certificates, or provider policies.
- Configuration drift across environments or instances.

Do not retry indefinitely on every error. Invalid credentials or rejected senders must be fixed; retrying constantly only increases errors and may hit provider limits.

If automated configuration tools manage the realm, bring SMTP changes into the corresponding management source per workflow. Editing the Console without updating the declarative source can be overwritten on the next sync.

Do not use personal admin passwords as SMTP passwords. Separating credentials by purpose allows rotation and revocation without disrupting other access paths.

## 14. Cleaning Up Test Data

Sandbox emails may contain still-valid verification or password reset links. Lab mailboxes also require appropriate access controls and retention limits.

When finished:

1. Delete or handle messages from that exact run in the sandbox.
2. Clean up synthetic users and related actions/sessions within lab scope.
3. Restore prior SMTP settings if the exercise temporarily modified a managed realm.
4. Revoke dedicated relay credentials if no longer used.
5. Stop/remove the dedicated sandbox and network when no dependencies remain.
6. Scrub logs, screenshots, and retained artifacts; do not store intact action links.

Do not stop a shared sandbox or wipe an entire team lab mailbox when only personal test emails need cleanup. If sandbox volumes or DBs persist mail across restarts, stopping the container does not clear that data.

## 15. Lab Completion Criteria

| Criterion | Evidence Containing No Secrets |
|---|---|
| Correct realm | Realm name, environment, and Keycloak version |
| Correct network config | SMTP host/port as seen from Keycloak |
| Correct mode | Note non-TLS sandbox or relay TLS/AUTH |
| Test connection | Result and timestamp, exact test recipient email |
| Message observed | Recipient, From, and subject in sandbox |
| Action email | Completed verification or chosen flow with synthetic user |
| Valid URL | Correct scheme, hostname, realm, and base path |
| Managed secrets | Record storage/provisioning mechanism, not values |
| Data handled | Clear status of emails, users, and lab resources |

Result log template:

```text
Realm and environment:
SMTP server/port:
Network topology:
TLS mode and authentication mechanism:
From and test recipient:
SMTP test result:
Email observation result:
Account email journey tested:
Link check result:
Unverified parts (e.g., Internet delivery):
Lab cleanup status:
```

## 16. Self-Check Questions

1. Why does SMTP configuration in `master` not prove another realm can send mail?
2. Where can From, SMTP username, and envelope sender differ?
3. How does STARTTLS differ from implicit TLS in terms of when encryption starts?
4. Why is `localhost` usually the wrong SMTP host when Keycloak and the sandbox run in separate containers?
5. Under what circumstance can the SMTP test fail because of the administrator's email?
6. How does relay acceptance differ from a user receiving the email and completing the action?
7. If an email link points to an internal hostname, which configuration layer needs inspection?
8. Why can sandbox emails and HAR files be sensitive data even without plaintext passwords?
9. When moving from a sandbox to a real relay, which assumptions must be re-verified?

A complete email configuration requires valid connectivity, valid sending permissions, and valid user journeys. Testing layer by layer helps isolate root causes and avoids mistaking a send confirmation for a verified account recovery capability.