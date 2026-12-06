# Protecting Admin Accounts and Delivery Channel Credentials

Alerting systems typically have access to many sensitive components: Prometheus, Alertmanager, paging platforms, email gateways, chat workspaces, webhook receivers, and on-call rosters. A compromised admin account can alter routes, disable alerts, create silences, read incident contents, or swap receiver credentials. A leaked notification token can be used to send spoofed messages, spam operational channels, or access unintended services.

Protecting the alerting system therefore requires two layers of control: managing human and workload identities, and managing the lifecycle of credentials used by delivery channels. Admin accounts need least privilege, strong authentication, and auditing; service accounts need dedicated identities, narrow scopes, and revocable credentials; secrets must be stored, distributed, rotated, and verified through formal processes.

After this lesson, you will be able to:

- Distinguish user accounts, admin accounts, service accounts, and receiver credentials.
- Design least-privilege access for Prometheus, Alertmanager, and paging/notification platforms.
- Protect admin accounts with SSO, phishing-resistant MFA, temporary privileges, and break-glass procedures.
- Store webhook tokens, API keys, SMTP passwords, and client certificates in a secret management system.
- Rotate, revoke, and verify credentials without breaking the alert delivery path.
- Protect webhooks with TLS, request authentication, replay protection, and network restrictions.
- Monitor changes to permissions, routes, receivers, silences, and administrative activity.
- Respond when an account or credential is compromised.

## 1. Identifying the Identities to Protect

A notification pipeline usually involves multiple identity types. Never share one admin account or one token across all components.

| Identity type | Examples | Risk if compromised |
|---|---|---|
| Human user | On-call engineer, SRE, platform engineer. | View or modify configuration within granted scope. |
| Administrator | Admin of Prometheus/Alertmanager, paging platform, or workspace. | Can modify routes, receivers, policies, users, and access permissions. |
| Service account | Workload sending alerts to a gateway or automation updating configs. | Can impersonate the workload or call APIs with the service's permissions. |
| Receiver credential | Webhook token, API key, SMTP password, chat app token. | Can send spoofed notifications, call APIs, or abuse quotas. |
| Client identity | mTLS certificate, workload identity, or OAuth client. | Can impersonate a trusted service. |
| Break-glass identity | Emergency account used when SSO or IAM is down. | If uncontrolled, creates a permanent privileged backdoor. |

Every identity must have an owner, purpose, permission scope, environment, expiration or review cycle, and revocation procedure. If you cannot answer who owns a credential, treat that credential as a risk to remediate.

### Separating Human Identity and Machine Identity

- Every human user accesses systems with an individual identity, never a shared account.
- Every integration or workload has its own dedicated service account.
- Never use an engineer's personal token as a permanent credential for automation.
- Never reuse the same credential across staging and production.
- Never use a single service account with system-wide admin privileges just to send notifications.
- When a user changes teams or leaves the company, revoke permissions per offboarding procedures.

Separating identities enables audits to pinpoint which person performed an action, which workload called an API, and which credential needs revocation during an incident.

## 2. Protecting Admin Accounts

Admin accounts can change alerting policies and notification delivery paths. One erroneous or malicious action can prevent the on-call team from receiving pages during an incident.

### Using Individual Identities and SSO

- Use individual identities linked to the organization's identity provider.
- Enable SSO where supported and integrate with joiner/mover/leaver workflows.
- Never share admin usernames/passwords among team members.
- Require strong authentication when accessing admin UIs or APIs.
- Separate standard daily work accounts from accounts with high administrative privileges.
- Restrict access to admin UIs via internal network, VPN, or identity-aware proxy per policy.

SSO centralizes revocation and auditing, but does not automatically guarantee every session is safe. Control session lifetimes, devices, MFA, access permissions, and token/session revocation capability.

### Phishing-Resistant MFA

Prefer phishing-resistant MFA methods such as security keys or organization-supported passkeys. TOTP can serve as a supplemental option when stronger methods cannot yet be deployed. SMS OTP should not be the sole protection for privileged accounts because it depends on phone numbers and telecom networks.

For admin accounts:

- Enforce MFA per organizational policy.
- Require re-authentication for sensitive actions if the platform supports it.
- Protect MFA recovery and device replacement workflows.
- Alert on logins from anomalous locations, devices, or times.
- Revoke sessions immediately when account compromise is detected.

### Least Privilege and RBAC

Role-based access control (RBAC) grants permissions by job function. Not every engineer needs permission to edit receivers or change credentials.

| Role | Recommended permissions | Permissions to restrict |
|---|---|---|
| Viewer / on-call observer | View alerts, dashboards, notification status, and runbooks. | Cannot edit routes, receivers, or users. |
| On-call responder | Acknowledge, update incidents, create silences within allowed scope and duration. | Cannot administer users or global secrets. |
| Rule maintainer | Modify rules in repositories and approved deployment pipelines. | Cannot grant themselves admin privileges. |
| Alerting administrator | Manage routes, receivers, templates, and policies. | Granted to a small group, with audit and review. |
| Security administrator | Manage identities, MFA, roles, and audit policies. | Do not use these privileges for routine operational tasks. |
| Automation identity | Call only the required APIs or send notifications. | No interactive login or broad admin rights. |

RBAC must map to actual platform actions. If Alertmanager or a deployment tool lacks fine-grained access control, place a reverse proxy, API gateway, or approval workflow in front of admin APIs.

### Temporary Permissions and Approvals

For sensitive actions such as editing production receivers, rotating credentials, or modifying global routes:

- Grant time-bound permissions when needed.
- Require a ticket or change record.
- Require two-person approval for changes that could break critical paging paths.
- Log the requester, approver, timestamp, and change details.
- Automatically revoke permissions on expiration if the platform supports it.

Never leave permanent admin permissions active simply because re-granting them takes time.

## 3. Designing Break-Glass Accounts

Break-glass is an emergency identity used when normal access mechanisms, such as SSO or the identity provider, are unavailable. It is part of disaster recovery, not a backup account for daily convenience.

A secure break-glass procedure requires:

- Pre-created and pre-approved accounts or access methods.
- Credentials stored in a secure vault with access controls and auditing.
- Only a very small group authorized to retrieve the credentials.
- A process to verify the identity of the requester.
- Independent alerts whenever credentials are accessed or the account logs in.
- Recording the reason, timestamp, actions taken, and accountable owner.
- Rotating credentials immediately after use.
- Periodic drills to verify the mechanism still works.

Never send break-glass passwords over email, chat, or tickets. Never exempt this account from MFA without an approved compensating control. If the platform requires an exceptional emergency mechanism, protect it with appropriate physical/technical storage and post-use audits.

## 4. Protecting Service Accounts and Workload Identities

A service account is an identity for a single workload or integration, not a shared account for the whole team.

### Design Principles

- One service account per integration or per clear trust boundary.
- Grant only the required scopes/API permissions.
- Restrict by environment, project, workspace, or receiver.
- Do not grant UI admin permissions if the workload only sends notifications.
- Disable interactive login if the platform supports it.
- Use workload identity or short-lived credentials instead of static secrets whenever possible.
- Assign owner, purpose, `created_at`, `expires_at`, and revocation procedure.
- Audit API calls and detect tokens used from anomalous sources.

For example, Prometheus or a notification gateway may need to send alerts to an internal endpoint. The sender's identity should only be allowed to call that specific endpoint; it does not need permission to read the entire roster or modify users in the paging platform.

### Avoiding Shared Credentials

If the same token is used by multiple receivers, when one integration leaks it is hard to pinpoint the leak source and you must rotate credentials across many systems. Using separate credentials lets you:

- Revoke one integration without disrupting others.
- Audit the exact source of API calls.
- Apply separate quotas and scopes.
- Rotate according to each owner's risk level and schedule.
- Test changes in staging before production.

## 5. Credentials Used in Delivery Channels

Notification channels typically use several types of credentials:

| Credential | Purpose | Key controls |
|---|---|---|
| Webhook bearer token | Authenticates requests to a webhook receiver. | Secret store, narrow scope, rotation, and revocation. |
| API key | Calls paging/chat/email provider APIs. | Separate key per integration, quotas, and expiry if available. |
| SMTP username/password | Authenticates to a mail relay. | Dedicated account, restricted send permissions, and TLS. |
| OAuth client secret | Obtains access tokens for an integration. | Confidential client, minimal scopes, and rotation. |
| OAuth refresh token | Obtains new access tokens. | Store as a long-lived secret, restrict audience, and revoke when unused. |
| Chat bot token | Sends messages to a workspace or channel. | Grant send permission only to required channels. |
| Client certificate/private key | Authenticates workloads via mTLS. | Secret manager, expiry monitoring, and overlapping rotation. |
| Signing secret | Signs or verifies webhooks. | HMAC, timestamps, replay protection, and rotation. |

Do not put all credentials in a single config file with uniform read permissions. Split them by integration and grant read access only to the corresponding workload.

## 6. Storing Secrets Safely

Secrets must be stored in an organization-approved secret management system, such as a cloud secret manager, Vault, or equivalent secret store. The system should support access policies, auditing, versioning, rotation, and revocation.

### Never Store Secrets in Source Control

Never commit the following to Git:

- Webhook URLs containing tokens.
- API keys or bearer tokens.
- SMTP passwords.
- OAuth client secrets or refresh tokens.
- Certificate private keys.
- Admin account passwords.
- Export files containing session cookies or credentials.

Even a private repository is not a secret store. Git history can retain old values long after they are deleted from the latest commit.

If a secret has been committed:

1. Treat the secret as compromised.
2. Revoke or rotate the credential at the provider.
3. Inspect audit logs and usage.
4. Scrub or rewrite repository history per organizational procedure if necessary.
5. Check forks, caches, artifacts, CI logs, and copies.
6. Do not merely delete the secret line and consider the incident closed.

### Do Not Confuse Base64 with Encryption

Kubernetes Secrets typically represent data as Base64 in manifests. Base64 is encoding, not encryption. Protect Secrets with RBAC, encryption at rest in the control plane per platform configuration, restricted read permissions, auditing, and proper secret management.

Prefer an external secret store or workload identity if the environment supports it. If Kubernetes Secrets must be used, never put real values in Git; control how they are created, synced, mounted, and revoked.

### Delivering Secrets to Workloads

Prefer:

- Workload identity to obtain short-lived credentials.
- A managed secret manager agent or external secret controller.
- Mounting secrets as files with restricted permissions if the application supports it.
- Passing environment variables only when the platform offers no better option and the risk has been evaluated.

Secrets in environment variables can appear in process inspection, crash dumps, diagnostic bundles, or misconfigured logs. Never dump the full environment during debugging. Never pass secrets as command-line arguments because they can appear in process lists or audit logs.

## 7. Configuring Receivers Without Exposing Credentials

Alertmanager receivers may contain endpoints or credentials depending on the integration. Check the schema of your deployed version and how the system injects secrets.

Illustrative config describing only an internal webhook receiver without embedding tokens in the URL:

~~~yaml
receivers:
  - name: oncall-gateway
    webhook_configs:
      - url: https://notify-gateway.internal/v1/alerts
        send_resolved: true
~~~

This example illustrates routing to a gateway only. Request authentication must be designed at a supported layer, such as mTLS, an authenticating reverse proxy, or a gateway receiving workload identity. Do not assume every Alertmanager version or integration supports the same secret fields or auth mechanisms.

### Controlling Configuration Files

- Restrict read permissions on Alertmanager config files and rendered secret files.
- Do not enable debug logging that exposes headers or credentials.
- Protect backups, artifacts, and configuration exports.
- Verify templates do not print full request headers or sensitive payloads.
- Restrict access to reload APIs and administrative endpoints.
- Separate configs by environment and provision only the matching environment's secrets.
- Require review and change approval for production receiver changes.

If configs are generated in CI/CD, ensure secrets never appear in job output, caches, artifacts, or command echoes. Log only the secret reference name or version, never the value.

## 8. Protecting Webhooks and Notification APIs

A webhook is a two-way channel between the sender and the receiver. Both the receiving endpoint and the sender's credentials or identity must be protected.

### Transport Protection

- Use HTTPS with valid certificates.
- Prefer mTLS when both sides support it and certificate issuance/revocation processes exist.
- Restrict inbound traffic via network policies, firewalls, or private connectivity.
- Do not expose receivers to the public Internet unnecessarily.
- Enforce rate limits and payload size limits.
- Validate content type and payload schema.
- Do not follow redirects carrying authorization headers to untrusted hosts.

### Authentication and Replay Protection

If the receiver supports signed webhooks:

- Verify the HMAC/signature using the active secret.
- Check the timestamp within a short acceptance window.
- Use an event ID or delivery ID to prevent duplicate processing.
- Use constant-time signature comparison if implementing verification yourself.
- Support an overlap period when rotating signing secrets.
- Audit verification outcomes without logging secrets or sensitive signatures.

If the sender does not support signatures, use another proven authentication method such as mTLS, private networking, and an authenticating gateway. Never append query-string tokens to URLs because URLs can leak into proxy logs, browser history, or monitoring.

### Idempotency and Retries

Senders may retry when responses are lost even if the receiver succeeded. Receivers must:

- Identify a stable event/page identity.
- Persist processing state to avoid creating duplicate tickets or incidents.
- Return clear responses when an event has already been processed.
- Handle retries with caps and backoff.
- Never treat every retry as a new incident.

## 9. Credential Rotation and Revocation

Static credentials can leak, expire, or become orphaned. Rotation must be a tested operational procedure, not a manual scramble only during an incident.

### Zero-Downtime Rotation Procedure

If the provider supports multiple active credentials simultaneously:

1. Generate a new credential with appropriate scope and expiry.
2. Store it in the secret manager under a new version.
3. Grant the target workload permission to read the new version.
4. Update the integration or receiver via a controlled rollout.
5. Send a synthetic notification and verify delivery/acknowledgement.
6. Monitor authentication errors and usage of the old credential.
7. Revoke the old credential after confirming all senders have switched.
8. Record the audit entry and update the inventory.

If the provider only allows one active credential at a time:

- Schedule a change window and estimate potential downtime.
- Prepare the new credential, rollback config, and owner.
- Perform the update quickly under an approved procedure.
- Verify end-to-end immediately after the change.
- Keep an independent backup channel available if primary notifications drop briefly.

Never revoke the old credential before verifying the new sender when the process supports overlap. Conversely, when a credential is suspected compromised, prioritize containment and immediate revocation per incident response, then restore delivery with a new credential.

### Rotation Schedule and Expiry

Frequency depends on credential type, provider capabilities, and organizational policy. Use:

- Short expiry for automatically re-issuable tokens.
- Periodic rotation for static secrets.
- Immediate rotation upon suspected compromise, owner departure, or scope change.
- Expiry tracking for certificates and OAuth credentials.
- Alerts well ahead of expiration to allow time for handling.

Do not pick a single fixed cadence for every secret type without considering rotation capability and disruption risk. Automated rotation beats manual reminders, provided each rotation is followed by verification testing.

## 10. Credential Inventory and Ownership

An inventory should show which secrets exist, where they are used, and who is accountable, without storing secret values themselves.

| Inventory field | Example |
|---|---|
| Secret ID | pager-prod-webhook-v3 |
| Purpose | Send alerts to the on-call gateway. |
| Owner | Observability team. |
| Consumer | Alertmanager production. |
| Environment | Production. |
| Scope | Send alerts to a single gateway only. |
| Created / rotated | Creation timestamp and last rotation date. |
| Expiry | Expiration date if supported by provider. |
| Storage reference | Path or ID in the secret manager, never the value. |
| Last verified | Most recent synthetic delivery timestamp. |
| Revocation procedure | Approved documentation or revocation steps. |

Review the inventory periodically to find:

- Secrets with no remaining consumers.
- Credentials without an owner.
- Tokens with broader permissions than needed.
- Secrets overdue for rotation per policy.
- Certificates nearing expiration.
- Staging credentials used in production.
- Single tokens shared across multiple integrations.

Revoke unused secrets to shrink the attack surface.

## 11. Auditing and Detecting Anomalous Admin Activity

Audit logs must record who did what, when, on which target, and with what outcome.

Events to monitor:

- Admin logins, MFA failures, or authentication method changes.
- Creation, modification, and deletion of users, roles, and service accounts.
- Creation, reads, rotation, or revocation of secrets.
- Changes to routes, receivers, templates, or integrations.
- Alertmanager config changes and reloads.
- Creation of unusually broad or long-duration silences.
- Changes to inhibition rules that could mask alerts.
- Changes to notification destinations or escalation policies.
- API calls from service accounts outside normal sources or hours.
- Use of break-glass accounts.

### Alerting on Sensitive Actions

Prioritize alerts when:

- A new admin is created or granted elevated permissions.
- MFA is disabled or recovery methods are changed.
- A production receiver endpoint is modified.
- A credential is accessed by an unregistered workload.
- Multiple authentication failures or anomalous API calls occur.
- A silence is created across many services or for a long duration.
- Break-glass is activated.

Never send secrets, passwords, or tokens into audit logs. Log the secret ID, version, actor, operation, and outcome instead of the value.

### Protecting the Audit Pipeline Itself

Ship audit logs to storage with restricted write permissions, explicit retention, and tamper-evident/deletion-detection capabilities. Alertmanager administrators should not simultaneously hold permissions to erase all audit evidence of their own actions wherever separation of duties is possible.

## 12. Protecting Delivery Channels by Type

### Email and SMTP

- Use a dedicated sending account, never an employee's personal mailbox.
- Grant relay or sender identity permissions only as approved.
- Enforce TLS per mail gateway policy.
- Protect SMTP passwords or OAuth credentials in a secret manager.
- Monitor quotas, bounces, authentication failures, and sender reputation.
- Restrict recipients or domains where operations allow.
- Never put sensitive incident content in unprotected emails.

### Chat and Collaboration Platforms

- Use dedicated bot/app identities per integration or workspace.
- Grant send permissions only to required channels.
- Do not grant workspace-wide read permissions if only message posting is needed.
- Rotate bot tokens on owner changes or suspected leaks.
- Review app installations and channel memberships.
- Do not treat incoming webhook URLs as publicly shareable links; protect them as secrets.

### SMS and Voice Providers

- Use organizational accounts and MFA for management portals.
- Separate permissions for viewing billing, managing phone numbers, and creating API keys.
- Restrict destinations and rate/quota limits to reduce spam or runaway cost risks.
- Protect API keys and monitor usage.
- Alert on changes to sender IDs, outbound numbers, or routing.
- Never read secrets or authentication details aloud in voice prompts.

### Paging/On-Call Platforms

- Separate responder, schedule manager, and organization admin roles.
- Use personal identities for acknowledgements and schedule edits.
- Protect API tokens used to update schedules or escalations.
- Audit changes to primary/secondary on-call rotations and escalation policies.
- Maintain an access recovery plan for when SSO fails.

## 13. Protecting Prometheus and Alertmanager

Prometheus and Alertmanager usually sit inside an operations network, but do not assume their endpoints are safe just because they are not on the public Internet.

Controls to consider:

- Place UIs and admin APIs behind a reverse proxy or identity-aware access layer.
- Enable TLS for appropriate connections and verify certificates.
- Restrict network access to reload, admin, and API endpoints.
- Separate metrics read permissions from configuration write permissions.
- Restrict read permissions on config files containing receiver integrations.
- Manage config files and secrets through a reviewed pipeline.
- Never expose administrative endpoints to the public Internet.
- Monitor changes to flags, configs, routes, and receivers.
- Protect backups and snapshots that contain secrets.

Built-in authentication and authorization capabilities depend on version and deployment method. If the application does not provide full RBAC, place external access controls in front and test all direct network paths to prevent proxy bypass.

## 14. Responding When an Account or Credential Is Compromised

When credential compromise is suspected, prioritize stopping abuse while maintaining alert delivery capability.

### Response Procedure

1. **Identify credential type:** admin account, service account, webhook token, API key, SMTP password, OAuth secret, or certificate.
2. **Determine scope:** environments, receivers, permissions, and workloads that could use the credential.
3. **Containment:** lock the user/session or revoke the token according to severity and incident procedures.
4. **Restore delivery:** issue a new credential, update the secret store, and verify the receiver with a synthetic alert.
5. **Inspect audits:** look for anomalous API calls, logins, config changes, route edits, silences, or notifications.
6. **Hunt for exposure:** Git history, CI logs, artifacts, backups, shell history, tickets, and chat.
7. **Revoke copies:** rotate related credentials and revoke remaining active sessions/tokens.
8. **Verify:** confirm only legitimate integrations remain active and alerts still reach the right receivers.
9. **Document:** record timeline, impact, decisions, and preventive actions.

### If an Admin Account Is Compromised

- Revoke the account's sessions and tokens.
- Lock or downgrade permissions per IAM procedures.
- Check for newly created accounts, roles, and altered MFA/recovery methods.
- Check recently modified receivers, routes, silences, and inhibitions.
- Verify no unfamiliar notification destinations or webhooks were added.
- Restore configs from a reviewed source after verifying integrity.
- Force re-authentication and reset affected authentication methods.

### If a Webhook/API Credential Leaks

- Revoke the credential at the provider or receiver.
- Create a new credential with minimal scope.
- Update secret references and roll out to the integration.
- Check usage, quotas, and invalid requests.
- Send a synthetic alert and verify delivery.
- Purge the credential from artifacts or copies per procedure.

Never just remove the secret from the current file and consider the incident resolved. The old credential must be revoked because copies may exist in many places.

## 15. Testing Access Controls and the Secret Lifecycle

Testing should verify both allowed cases and denied cases.

| Scenario | Expected result |
|---|---|
| Viewer opens alerts page | Can view permitted data, cannot edit receivers. |
| Responder creates an in-scope silence | Succeeds within policy permissions and duration. |
| Responder edits admin role | Denied and audited. |
| Service account sends alert | Can call only the granted endpoint. |
| Service account calls admin API | Denied. |
| Credential expires | Request fails clearly and an integration health alert fires. |
| Old credential after rotation | Rejected after revocation time. |
| New credential after rotation | Synthetic notification succeeds. |
| Invalid webhook signature or stale timestamp | Receiver rejects the request. |
| Webhook sends duplicate event ID | Does not create duplicate side effects or incidents. |
| Break-glass is accessed | Audit log and independent alert are generated. |
| Admin changes production receiver | Has approval, audit, and end-to-end verification. |

### Periodic Checks

- Review admin and service account permissions on a schedule.
- Check token/certificate expirations and rotations.
- Test revoking a test credential and verify the delivery path raises an alert.
- Drill the break-glass procedure in an allowed environment.
- Scan repositories and pipeline artifacts for secrets.
- Verify audit logs are shipped to independent storage.
- Run synthetic notifications after every credential change.

## 16. Account and Delivery Channel Protection Checklist

### Identity and Permissions

- [ ] Admin users use individual identities, never shared accounts.
- [ ] SSO and strong MFA are enabled per policy.
- [ ] RBAC and least privilege exist for viewer, responder, maintainer, and admin.
- [ ] Privileged access is time-bound whenever possible.
- [ ] Separate service accounts exist per integration and environment.
- [ ] Break-glass has an owner, audit, alerts, and post-use rotation procedure.
- [ ] Offboarding revokes users, sessions, tokens, and related permissions.

### Secrets and Receivers

- [ ] Webhook/API/SMTP/OAuth/client certificates are stored in a secret manager.
- [ ] No secrets in Git, command lines, logs, artifacts, or tickets.
- [ ] Secrets are separated by integration and environment.
- [ ] Secret read permissions are granted only to workloads that need them.
- [ ] Owner, inventory, expiry, and rotation schedules exist.
- [ ] Rotations are verified with synthetic notifications.
- [ ] Old credentials are revoked after cutover or immediately on compromise.
- [ ] Receivers enforce TLS and appropriate authentication.
- [ ] Webhooks have replay protection/idempotency where needed.

### Audit and Operations

- [ ] Auditing covers logins, roles, secrets, receivers, routes, and silences.
- [ ] Alerts exist for sensitive administrative actions.
- [ ] Audit logs are protected from unauthorized modification or deletion.
- [ ] Prometheus/Alertmanager UIs and APIs have restricted access.
- [ ] An incident procedure exists for credential compromise.
- [ ] A backup channel exists if primary credentials or providers are revoked.
- [ ] Access-denied and credential-rotation tests run periodically.

## Conclusion

Protecting admin accounts and delivery channel credentials is essential for a trustworthy alerting system. Use individual identities, strong MFA, RBAC, and temporary permissions for humans; dedicated service accounts, narrow scopes, and workload identities for machines; store secrets in a secret manager without committing or logging them; and rotate with delivery verification. Auditing changes to permissions, receivers, routes, and silences helps detect anomalous behavior. When a credential is compromised, revoke promptly, inspect trails, and restore delivery with a newly verified credential.
