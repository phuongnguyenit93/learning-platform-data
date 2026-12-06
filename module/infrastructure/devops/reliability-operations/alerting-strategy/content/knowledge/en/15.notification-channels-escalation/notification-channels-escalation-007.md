# Protecting Credentials and Notification Permissions

In **DEVOPS_ALERTING_STRATEGY**, alerting systems regularly dispatch notifications via webhooks, email, chat, or on-call platforms. Every channel requires a sender identity and appropriate access rights. If tokens, passwords, or signing keys leak, outsiders can spoof pages, inject false updates, spam operational channels, or access incident data. If send permissions are overly broad, a compromised monitoring component can impact many other systems.

The goal is to protect the entire dispatch chain: **sender identity → credential storage → granted permissions → transport security → receiver verification → monitoring and revocation**. Grant only the minimum permissions needed to send the right notification type to the right destination; store secrets in a secret management system; and ensure credentials can be rotated and revoked without breaking alerting.

## 1. Identify What Information Needs Protection

Credentials are more than passwords. In a notification system, the following data must be treated as secrets or sensitive information:

| Data Type | Example | Exposure Risk |
|---|---|---|
| API token / bearer token | Token sending messages to chat or pager API | Attackers can send fake notifications or consume organization quota |
| Webhook URL with embedded secret | Webhook URL containing a token in path or query | Anyone holding the URL can post messages to the target channel |
| Username / password | SMTP account or HTTP basic authentication | Unauthorized access to relays or receivers |
| Private key / certificate | Client key for mutual TLS | Sender impersonation or access to certificate-protected endpoints |
| HMAC signing key | Secret used to sign webhook payloads | Request spoofing if receiver cannot distinguish valid signatures |
| OAuth client secret / refresh token | Credentials for obtaining access tokens | Can mint or sustain unintended access |
| Recovery / admin credentials | Notification channel admin account | Changing members, permissions, config, or deleting history |

Beyond credentials, notification payloads themselves may carry sensitive data like customer names, emails, tenant IDs, internal URLs, stack traces, or transaction details. Protect both payload content and channel viewing rights, not only send tokens.

## 2. Use Separate Sender Identities per Purpose

Never share one administrative account across every notification sender. Create distinct technical identities per environment, service, or integration type whenever separation limits blast radius.

Examples:

- `alertmanager-production`: Sends pages from production Alertmanager to approved receivers.
- `alertmanager-staging`: Sends test notifications to staging channels.
- `synthetic-monitor`: Dispatches alerts from synthetic checking systems.
- `incident-automation`: Updates incident states via API with restricted permissions.

Each sender identity should have a clear owner, purpose, environment, review cycle, and person responsible for credential rotation. Never use an engineer's personal credentials as long-lived service credentials; when that person changes roles or leaves, integrations can break or be impossible to revoke cleanly.

Separate production and staging credentials. Staging tokens must never post into production channels; production tokens must not be copied onto laptops or test pipelines. This isolation limits impact if a test environment is compromised.

## 3. Apply the Principle of Least Privilege

A sender needs permission only for its defined action. For example, a webhook posting messages into one specific channel does not need workspace administration rights, user management, or access to read full chat histories.

| Need | Permissions to Grant | Permissions to Avoid Unless Needed |
|---|---|---|
| Page an on-call channel | Post messages to the specific target channel or integration | Workspace admin, user management, or reading all channels |
| Send alert emails | Send through approved relay/domain | Logging into personal mailboxes or reading inbound email |
| Call internal webhook | Call exact endpoint, method, and required API scope | Full application admin privileges |
| Update incidents | Create/update incidents for assigned services | Deleting incidents, altering org policies, or accessing other services |
| Test integrations | Use staging credentials or test receivers | Using broad production tokens |

If a platform only exposes coarse scopes, mitigate risk by using a dedicated integration, restricting channels/endpoints on the receiver side, setting rate limits, and monitoring audit logs. Document exceptions and set a review date.

Never grant permission to post to every channel when only one team needs pages. Channel membership and message-posting permissions are separate layers; verify both under platform policies.

## 4. Store Credentials in a Secret Manager

Credentials belong in storage offering access control, encryption, auditing, and rotation support. Common options include cloud secret managers, internal vaults, or platform-provided secret stores.

Never place tokens or passwords directly inside:

- Git repositories, committed YAML/JSON files, or shared config examples.
- Alert annotations, notification templates, labels, or dashboard URLs.
- Shell scripts, command-line arguments, notebooks, or runbooks.
- Logs, traces, crash dumps, screenshots, or public tickets.
- Environment variables printed to logs or exposed on debug pages.

In Kubernetes, mount secrets as read-only files in pods or use an external secrets operator to sync from a secret manager. Never commit manifests containing real secret values; base64 data inside a Kubernetes Secret is not encryption in Git.

Example referencing a credential file in Alertmanager config:

```yaml
receivers:
- name: incident-webhook
  webhook_configs:
  - url: "https://notify.example.invalid/api/alerts"
    http_config:
      authorization:
        type: Bearer
        credentials_file: /etc/alertmanager/secrets/notification-token
    send_resolved: true
```

This is an illustrative configuration example; verify that your Alertmanager version supports `credentials_file` in HTTP config and ensure the file mounts from a secret manager with minimal read permissions. The example URL contains no credentials. Never replace `credentials_file` with a literal token inside a repository.

If a platform requires a secret inside the webhook URL itself, store the full URL in the secret manager and inject it at runtime. Never write the full URL into logs or error messages; display only the secret name or a masked identifier.

## 5. Secure Connections and Verify Recipients

Safely stored credentials can still be stolen over unencrypted connections or sent to spoofed endpoints.

- **TLS:** Use HTTPS with server certificate validation; never disable certificate verification as a quick workaround.
- **mTLS when appropriate:** Use client certificates to authenticate senders to receivers inside internal networks or high-assurance integrations.
- **HMAC signatures:** Sign webhook payloads with a shared secret; receivers verify signature and timestamp before processing.
- **Replay protection:** Use timestamps, nonces, or event IDs with bounded acceptance windows for repeated requests.
- **Allowlists:** Restrict endpoints, network paths, or source IPs if supported and source addresses are stable.
- **Timeouts/retries:** Set sensible timeouts, bounded retries, and backoff; avoid infinite retries that overload systems or duplicate messages.

Webhook receivers should verify signatures over the raw request body using the agreed algorithm and format. Use constant-time comparison where supported; check timestamps to reject overly old payloads. Never invent custom cryptographic algorithms.

When receiving notifications, the destination system must also authenticate and authorize callers. An endpoint checking only that traffic arrived from an internal network is insufficient when many workloads share that network.

## 6. Restrict Access to Receiving Channels

Notification channels can contain incident details, infrastructure specifics, customer info, or operational data. Restrict who can view, post, manage integrations, and modify membership.

Separate roles:

- **Sender/service identity:** Permitted only to send notifications within its granted scope.
- **On-call responder:** Permitted to view notifications, ACK, and update incidents within their responsibility.
- **Channel owner:** Manages membership, access controls, and channel settings.
- **Platform/security administrator:** Manages platform-wide integrations or policies as needed.

Do not grant channel admin rights to everyone receiving pages. Do not let people outside the owning team view channels carrying sensitive incident data without a business reason. Audit membership when staff change teams, leave, or change support scope.

For email distribution lists, ensure lists have an owner, add/remove procedures, and checks on external addresses. For chat channels, review guest/external users, webhook creation rights, and history export controls.

## 7. Protect Notification Content and Logs

Notifications need enough detail for triage without exposing unnecessary sensitive data.

- Use service name, severity, region, metric summary, and links to access-controlled internal systems.
- Never place passwords, tokens, private keys, session cookies, or secret URLs into messages.
- Avoid putting personal data, request bodies, payment payloads, or user credentials into chat or email.
- Mask credentials in logs; never log `Authorization` headers, cookies, or full webhook URLs.
- When logging dispatch errors, record receiver name, HTTP status, correlation ID, and timestamp; strip bodies/headers that might hold secrets.
- Set retention periods and access restrictions for notification history matching data policies.

Example safe log:

```text
timestamp=2026-12-01T10:20:00Z
receiver=incident-webhook
delivery_id=evt-7f31
http_status=401
credential_ref=secret/alerting/production/webhook-token
token_value=[REDACTED]
```

This log shows the receiver returned 401 and which secret reference was used, without leaking the token value. Avoid logging payload bodies if payloads can contain user data.

## 8. Rotate and Revoke Credentials

Credentials require managed lifecycles. Rotation procedures should cover preparation, rollout, verification, and revocation:

1. **Inventory:** Identify credential, sender, receiver, environment, owner, and usage locations.
2. **Mint new credential:** Create a new token/certificate with the same minimal scope; record creation and expiry dates if applicable.
3. **Update secret store:** Save the new value in the secret manager and distribute to authorized workloads.
4. **Safe rollout:** Restart/update pods or reload config via supported mechanisms; avoid printing secrets to logs.
5. **Verify delivery:** Send a test notification to a test receiver or approved channel; verify end-to-end receipt.
6. **Monitor:** Watch for 401/403 errors, timeouts, rate limits, and missing notifications during cutover.
7. **Revoke old credential:** Revoke only after confirming the new sender works; never keep old tokens around indefinitely.
8. **Audit log:** Record who performed it, timestamp, secret reference, and outcome; never log secret values.

If the platform supports dual active credentials during cutover, use a short controlled overlap window. If only one token is allowed at a time, schedule a change window and rollback plan to avoid dropping alerts.

### When Credential Exposure Is Suspected

- Revoke or disable the suspected credential per incident procedure.
- Issue a replacement credential with minimal scope.
- Inspect audit logs, anomalous messages, channel changes, and requests from unexpected sources.
- Locate everywhere the secret appeared: Git, CI logs, shell history, tickets, chat, or artifacts.
- Purge or restrict access to exposed copies per data-handling rules; deleting copies does not replace revoking the credential.
- Verify receivers and channels were not altered, unauthorized recipients added, or rogue integrations created.
- Log an incident and assess whether security teams or data owners must be notified.

Never merely delete a secret from a file and keep using the old token. Once exposed, assume it was copied and revoke it according to blast radius.

## 9. Dispatch Permissions and Separation of Duties

Some systems let senders post messages, modify receiver config, and administer integrations. Never bundle all of those rights into one service account.

Reference permission design:

| Role | Necessary Permissions | Do Not Grant by Default |
|---|---|---|
| Alertmanager runtime | Send notifications to configured receivers; read needed runtime secrets | Secret store administration or channel membership management |
| Alert rule author | Propose/update rules via review process | Read production credential values |
| On-call responder | Receive pages, ACK, update incidents | Mint admin tokens or alter global receivers |
| Secret owner | Create, rotate, revoke secrets per policy | Arbitrary modification of alert content |
| Platform/security admin | Manage integrations, policies, and audits | Use admin credentials as routine sender identities |

Apply separation of duties for high-risk changes: the person creating an integration need not approve it; rule authors do not need receiver tokens; on-call responders do not need workspace admin rights to ACK pages.

## 10. Monitor and Detect Abuse

Monitor both authentication activity and dispatch behavior:

- Notification volume by sender, receiver, service, and time.
- Rates of HTTP 401/403, 429, timeouts, and TLS errors.
- Sudden message spikes or posts to unapproved channels.
- Changes to sender permissions, channel members, webhooks, tokens, and on-call schedules.
- Credentials nearing expiration or overdue for rotation per policy.
- Requests from unexpected IPs/networks where safely loggable.
- Notifications containing anomalous content, suspicious links, or credential prompts.

Set abuse-detection thresholds without generating noisy alert floods. Security alerts about credentials or permission changes should route to security/platform owners over a channel independent of the monitored integration.

## 11. Example Kubernetes Deployment

A reference pattern fetches credentials from a secret manager, syncs to a Kubernetes Secret or CSI volume, and mounts read-only into Alertmanager. Access to the Secret is granted only to the required service account and namespace.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: alertmanager
  namespace: monitoring
spec:
  serviceAccountName: alertmanager-runtime
  containers:
  - name: alertmanager
    image: prom/alertmanager:PINNED_VERSION
    volumeMounts:
    - name: notification-credentials
      mountPath: /etc/alertmanager/secrets
      readOnly: true
  volumes:
  - name: notification-credentials
    secret:
      secretName: alertmanager-notification
      defaultMode: 0440
```

This structural example illustrates read-only mounting; in production, use an approved pinned image version, manage secrets via an external secret manager/CSI where available, configure proper UID/GID and file permissions, and tighten RBAC so only required workloads can read the Secret. Never embed token values in manifests or commit Secrets containing real data to Git.

Kubernetes Secrets are encrypted at rest only when cluster encryption-at-rest is configured; by default base64 is mere encoding. Protect API read access, etcd, backups, and control-plane logs at the same sensitivity level.

## 12. Security and Delivery Pre-Flight Checks

Before enabling a production receiver, verify:

- [ ] Every integration uses its own sender identity with an assigned owner.
- [ ] Credentials come from a secret manager or secret volume, never Git/config/logs.
- [ ] Scopes restrict sending strictly to required endpoints/channels.
- [ ] Senders lack workspace admin rights or access to read unneeded data.
- [ ] TLS certificates are validated; validation errors are never bypassed.
- [ ] Webhook signatures or receiver-side authentication are verified if supported.
- [ ] Receivers reject invalid, expired, or under-scoped tokens.
- [ ] Logs redact tokens, authorization headers, cookies, and secret URLs.
- [ ] Test notifications reach the right channel and environment without exposing sensitive data.
- [ ] Rotation and revocation procedures have been rehearsed.
- [ ] Alerts fire on expiring, revoked, or failing credentials.
- [ ] An independent fallback channel exists if the primary paging receiver fails.

Test failure modes too: expired tokens, under-scoped tokens, endpoints returning 401/403, receivers returning 429, expired TLS certificates, unmounted secret volumes, and webhook timeouts. Confirm errors are logged without exposing credentials and critical pages retain a fallback path.

## 13. Periodic Operations Checklist

Monthly or on access-governance cycles, review:

- [ ] Credentials remain in use and have an active owner.
- [ ] Scopes and send permissions remain least-privilege.
- [ ] Channel members and admin rights match current duties.
- [ ] No tokens remain from departed staff or retired integrations.
- [ ] Upcoming expiring secrets have scheduled rotations.
- [ ] Receiver endpoints and TLS certificates remain valid.
- [ ] Audit logs show no anomalous sending or permission changes.
- [ ] Production and staging receivers remain isolated.
- [ ] Fallback channels remain operational and monitored.
- [ ] Runbooks for credential leaks and delivery failures stay accurate.

A secure notification system requires both confidentiality and availability. Protected credentials that expire silently break paging; always-on credentials with overly broad rights invite spoofing and abuse. When sender identities are separated, permissions stay minimal, secrets follow clear lifecycles, and dispatch paths are tested, operations can trust notification channels without over-exposing access.
