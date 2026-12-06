# Managing Channel Secrets Outside Configuration Files

Alerting configurations routinely require authentication credentials to dispatch notifications to Slack, Microsoft Teams, PagerDuty, email, webhooks, or SMS providers. Committing webhook URLs, routing keys, API tokens, or SMTP passwords directly in YAML committed to Git exposes those credentials to anyone with access to the repository, backups, or build artifacts. A webhook URL often embeds its secret token inside the URL itself; treat it like a password.

In **DEVOPS_ALERTING_STRATEGY**, protecting channel secrets is integral to the reliability and security of the notification pipeline. Configuration files should declare receivers, routing, and references pointing to secrets; the runtime retrieves actual values from a secret manager or workload identity under least privilege. This lesson covers keeping credentials out of code-managed config files, scoping permissions properly, rotating keys without dropping alerts, and responding when secrets leak.

## Learning Objectives

After this lesson, you will be able to:

1. Identify credentials in notification configurations, including webhook URLs with embedded tokens.
2. Distinguish secret values from secret references and non-sensitive configuration.
3. Select an appropriate secret manager, workload identity, or file mount for your platform.
4. Configure Alertmanager to read secrets from files where supported by version and receiver.
5. Prevent secret leakage across Git, CI/CD, environments, logs, container images, and IaC state.
6. Design least-privilege access, environment isolation, and auditing.
7. Rotate, revoke, and restore credentials safely.
8. Test notification paths without exposing secret values.

## 1. What counts as a channel secret?

A secret is any data an adversary or holder could use to authenticate, dispatch notifications, read data, or act on behalf of the system. For notification channels, common types include:

| Type | Example | Why protect it |
|---|---|---|
| Webhook URL | Slack/Teams incoming webhook URL | Tokens often reside in the URL path; anyone holding it can post to the channel |
| Routing/integration key | PagerDuty Events API routing key | Can trigger pages or create incidents on the service |
| API token | Chat/SMS/voice provider token | Grants API access or consumes paid quotas |
| SMTP credential | Username/password or app password | Can send spoofed emails or spam |
| OAuth client secret | Client secret used to mint access tokens | Can be exchanged for scoped access tokens |
| Private key | Signing key or TLS client key | Enables workload impersonation or authentication |
| Bot token | Telegram/chat bot token | Controls bot actions and accesses granted scopes |
| URL with query token | Endpoint containing `?token=...` | The token remains a credential even inside a config-looking URL |

Not every field in a receiver is a secret. Channel names, receiver names, service labels, timeouts, severities, public certificates, and secret reference names usually need not stay secret. However, internal hostnames or infrastructure topology may count as sensitive under organizational policy; classify according to your threat model.

Practical rule: if someone could use a value to send notifications, call APIs, trigger pages, access resources, or impersonate a workload, manage it as a secret.

## 2. Secret values, secret references, and configuration

Three concepts must stay separate:

| Component | Example | Appropriate storage |
|---|---|---|
| **Secret value** | Real webhook URL or API key | Secret manager, vault, or controlled secret store |
| **Secret reference** | Secret name `prod/alerting/slack-webhook` or mount file path | Configuration repository, deployment manifests |
| **Non-secret configuration** | Receiver name, channel, group interval, service routing | Configuration repository and Git review |

Example configuration referencing a file path:

~~~yaml
receivers:
  - name: platform-chat
    slack_configs:
      - api_url_file: /var/run/secrets/alerting/slack-webhook-url
        channel: "#platform-alerts"
        send_resolved: true
~~~

The actual webhook value lives inside a file mounted at runtime. The repository contains only the file path. `api_url_file` illustrates Alertmanager versions/schemas supporting file-based URL fields; verify documentation for your exact running version before applying.

For receivers supporting corresponding file fields, a routing key can be referenced as:

~~~yaml
receivers:
  - name: incident-pager
    pagerduty_configs:
      - routing_key_file: /var/run/secrets/alerting/pagerduty-routing-key
        send_resolved: true
~~~

Field names like `routing_key_file` and other `*_file` variants depend on version, receiver, and schema. Never assume every secret-bearing field automatically has a `*_file` counterpart. Validate configuration with your exact deployed binary version and test file reading across reloads.

**Never assume Alertmanager expands environment variables inside arbitrary YAML strings.** Syntax such as `$ALERT_TOKEN` may remain literal text if the version or wrapper does not perform expansion. Rely on interpolation only where runtime documentation explicitly guarantees it; avoid unvalidated ad-hoc secret substitution steps.

## 3. Design principles for secret management

Notification secret management should uphold these principles:

- **Never commit secret values:** keep real tokens out of YAML, JSON, Helm values, Terraform variables, and `.env` files.
- **Least privilege:** credentials should only allow posting to the designated channel/service, never org-wide admin access.
- **Environment isolation:** development, staging, and production must use separate credentials.
- **Per-receiver isolation:** Slack, PagerDuty, SMTP, and webhooks use distinct secrets; never share one token across integrations.
- **Short-lived where possible:** prefer workload identity/OIDC and short-lived tokens over long-lived static API keys.
- **Runtime injection:** only the workload dispatching notifications may read the secret.
- **Auditing:** log workload identity, secret version, read timestamp, and rotation events—never log the secret value.
- **Rotation and revocation:** maintain procedures to swap keys, verify delivery, and revoke old keys.
- **Fail closed:** missing or invalid secrets must cause integrations to error explicitly—never send requests with empty credentials or fall back to default tokens.
- **No exposure in diagnostics:** logs state only secret references, versions, or error categories, never values.

## 4. Choosing storage and distribution mechanisms

Depending on infrastructure, select an appropriate model:

| Model | How it works | Best suited when |
|---|---|---|
| Centralized secret manager | Workload authenticates via identity and reads secrets by path/version | Many services need centralized audit, rotation, and policies |
| Vault or equivalent | Issues static or dynamic secrets per policy | Granular access control, leases, and auditing are required |
| Cloud secret store | Workload uses IAM/workload identity to fetch from managed store | Running on cloud with native workload identities |
| Synced Kubernetes Secret | Controller pulls from external store and creates/mounts into pods | Workloads run on Kubernetes and expect volume mounts |
| Provisioned secret files | Deployment system places restricted-permission files on runtime filesystem | Smaller infrastructures with controlled provisioning |

Never pick a store merely because it is convenient for the pipeline. Evaluate encryption at rest and in transit, RBAC, auditing, backups, rotation, availability regions, resilience, and revocation speed if a workload is compromised.

Prefer workload identity or federation whenever supported. Cloud workloads can bind a service account to an IAM role authorized for one specific secret path, eliminating the need to embed a long-lived access key just to fetch a webhook token.

## 5. Delivering secrets into the Alertmanager runtime

A typical flow:

~~~mermaid
flowchart TD
    A[Secret manager] --> B[Workload identity authenticates]
    B --> C[Secret agent or CSI/controller]
    C --> D[Read-only secret file in runtime]
    E[Git repository: receiver and file reference] --> F[Alertmanager config]
    D --> F
    F --> G[Alertmanager dispatches notification]
    G --> H[Slack / PagerDuty / webhook provider]
    I[Audit logs omit secret values] --- A
~~~

The repository holds receivers, routing, and file paths. The deployment platform authorizes the workload to read the exact secrets needed. Secrets are mounted or supplied at runtime, and Alertmanager reads them using its supported mechanism.

Key checks to perform:

- Are secret files mounted read-only?
- Are file permissions restricted to the exact user/group running Alertmanager?
- Does the container run as an appropriate non-root user?
- Does the secret agent leave temporary files or log secret values?
- When a secret version rotates, how does the mounted file update?
- Does Alertmanager require a reload/restart to pick up updated values?
- If the secret manager becomes unreachable, how do existing notifications and pending rotations behave?

Never assume an application automatically re-reads files on change. Test reload/restart behavior for your exact Alertmanager version and receiver type.

## 6. Kubernetes example with external secret references

On Kubernetes, controllers such as External Secrets Operator or CSI drivers can sync secrets from a secret manager. The manifests below are illustrative references; adapt provider names, IAM roles, and schemas to your platform.

~~~yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: alerting-channel-credentials
  namespace: monitoring
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: production-secret-store
    kind: ClusterSecretStore
  target:
    name: alerting-channel-credentials
    creationPolicy: Owner
  data:
    - secretKey: slack-webhook-url
      remoteRef:
        key: prod/alerting/slack-webhook-url
    - secretKey: pagerduty-routing-key
      remoteRef:
        key: prod/alerting/pagerduty-routing-key
~~~

The Pod mounts the Kubernetes Secret into a read-only directory:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: alertmanager
          image: prom/alertmanager:<PINNED_VERSION>
          volumeMounts:
            - name: alerting-credentials
              mountPath: /var/run/secrets/alerting
              readOnly: true
      volumes:
        - name: alerting-credentials
          secret:
            secretName: alerting-channel-credentials
            defaultMode: 0400
~~~

This structure is illustrative rather than a complete chart/operator manifest. Ensure the container UID/GID can read files under the chosen permissions. When using Helm, pass only secret names or external references in values—never put secret values into committed values files.

Kubernetes Secrets store data as base64 in the API by default, and base64 is not encryption. Enable etcd encryption at rest, restrict RBAC, limit Secret read permissions, secure backups, and audit access. When using CSI mounts directly from external stores, evaluate node/plugin privileges and file lifecycle behavior per driver.

## 7. Preventing CI/CD and GitOps from leaking secrets

Pipelines validate configuration and deploy receivers, yet must never persist credentials into artifacts or logs.

Recommended practices:

- Use protected CI secret stores or workload identity federation to authorize secret retrieval.
- Grant secrets only to protected branches, environments, and trusted deployment jobs.
- Never expose production secrets to workflows triggered from forks or untrusted pull requests.
- Never enable shell tracing (`set -x`) around credential handling steps.
- Never print full environments or dump configuration objects containing secrets.
- Never pass tokens on command lines where they appear in process lists, audit logs, or shell history.
- Never bake secrets into Docker build contexts, image layers, caches, or artifacts.
- Enforce secret scanning and policy checks prior to merge.
- Separate deployment privileges from secret-reading privileges; config reviewers rarely need to view actual secret values.

Example validation step needing only file paths:

~~~yaml
steps:
  - name: Validate alert configuration
    run: |
      amtool check-config ./alertmanager.yml
~~~

Deployment steps obtain secret read access via runner or workload identity and provision files into the runtime. Never echo secrets to console just to "confirm" they were injected.

CI secret masking is only a secondary safeguard. Masking can fail if values are encoded, split, transformed, or printed by a subprocess. Never rely on asterisk masking as a justification to print secrets.

## 8. Avoiding common credential leak locations

| Location | Why risky | Alternative |
|---|---|---|
| YAML/JSON committed to Git | Every clone, fork, and history snapshot retains the secret | Secret reference or file path |
| Committed `.env` files | Easily added to repositories by mistake | Secret store; `.gitignore` is only secondary |
| Helm values / Kustomize patches | Stored in GitOps repos and rendered manifests | External secret reference |
| ConfigMap | Not designed for holding credentials | Secret store or protected Kubernetes Secret |
| Dockerfile / image layers | Secrets linger in image layers and caches | BuildKit secret mounts or runtime injection |
| CI logs / debug dumps | Logs are retained and broadly readable | Never print values; log references and status only |
| Command line / shell history | Captured in shell history and process metadata | File descriptors/secret mounts or secure APIs |
| Terraform state / plans | Sensitive values persist in state files | Protected secret backends, restricted outputs and state access |
| Alert labels/annotations | Payloads propagate across people and systems | Use non-sensitive identifiers only |
| URLs in logs/proxies | Query/path tokens get logged | Redact URLs or use references |
| Ticket/chat pastes | Content gets archived and forwarded | Record only secret ID/version and incident reference |

Adding a file to `.gitignore` does not remove an already committed secret. Deleting a line in a new commit does not revoke an exposed token. If a credential ever entered Git, treat it as compromised and perform rotation/revocation.

## 9. When to use environment variables

Environment variables can simplify injection, yet they risk exposure via process inspection, crash dumps, debug endpoints, child processes, or accidental environment dumps in logs. They also persist for the process lifetime and are harder to update without restarts.

Preferred order:

1. Workload identity fetching short-lived tokens on demand when supported by the provider.
2. Secret manager agent/CSI providing read-only files at runtime.
3. Environment variables only when required by the application or integration and properly locked down.

If you must use environment variables:

- Inject them only into the process that needs them.
- Avoid passing them down to child processes that do not require credentials.
- Never log environments or enable debug dumps.
- Restrict process metadata read permissions on hosts.
- Use narrowly scoped tokens with short TTLs.
- Define update procedures on rotation, typically requiring controlled restarts/rollouts.
- Never render environment variables into labels, annotations, or templates.

In particular, never assume Alertmanager config automatically substitutes environment placeholders. Where expansion is needed, use a documented runtime-supported mechanism and verify it before rollout.

## 10. Access permissions and credential isolation

Each integration needs dedicated credentials, least-privilege scopes, and clear ownership.

Permission matrix example:

| Identity | Secret accessed | Required permission |
|---|---|---|
| Alertmanager production | `prod/alerting/slack-webhook-url` | Read only the production Slack secret |
| Alertmanager production | `prod/alerting/pagerduty-routing-key` | Read only the service's routing key |
| Alertmanager staging | Corresponding staging secrets | Post only to test channels/services |
| CI config validator | Needs no live delivery secrets | Read repository and validate schemas only |
| CI deploy identity | Runtime secrets within deploy scope | Provision designated secrets into workload |
| Developer workstation | No production secrets by default | Use sandbox credentials or approved break-glass workflow |

Never share one token across all environments. Compromising staging must never jeopardize production credentials. Isolate secret paths, IAM roles, namespaces, service accounts, and destination channels.

Secret manager policies should constrain:

- Which principals can read which secrets.
- Which paths/versions are accessible.
- Which environments or regions are authorized.
- Who can rotate, delete, or alter policies.
- Access windows and conditions.
- Break-glass procedures and post-use audits.

Permission to read secrets does not automatically grant permission to edit routing or deploy config; permission to merge YAML does not require viewing actual credentials.

## 11. Rotating credentials without interrupting alerts

Webhook or provider credentials may require rotation periodically, during staff turnover, upon expiration, or upon suspected leakage. Rotations must avoid windows where Alertmanager cannot dispatch pages.

An overlap procedure when providers support multiple active credentials:

1. **Create new credential:** mint a new token/key scoped to the exact channel.
2. **Store new version:** write to the secret manager as a new version; never commit to Git.
3. **Deliver to runtime:** update secret mounts or references via deployment mechanisms.
4. **Controlled reload/restart:** apply the new value according to verified Alertmanager/agent behavior.
5. **Test delivery:** dispatch a test notification to a test channel or receiver; confirm delivery and payload.
6. **Monitor:** watch authentication errors, delivery failures, and notification success long enough to be confident.
7. **Revoke old credential:** revoke only after confirming all senders use the new credential.
8. **Record audit:** log actor, timestamp, secret version, and outcome—never log the token value.

If a provider permits only one active credential at a time, schedule the rotation window, prepare a rollback plan, and establish a backup contact channel. Never revoke the old key before the new sender works unless responding urgently to a compromised secret.

Scheduled rotation does not replace emergency revocation. If a token leaks, revoke it immediately per provider capabilities, accept a controlled interruption, and cut over to a new credential.

## 12. Responding to exposed secrets

Treat any credential discovered in Git, logs, tickets, chat, artifacts, or screenshots as a security incident.

Response sequence:

1. **Assess type and scope:** provider, integration, environment, token permissions, and exposure window.
2. **Revoke or disable:** invalidate the exposed credential immediately; do not merely delete the line from the repo.
3. **Provision new credential:** mint a least-privilege replacement and store it in the secret manager.
4. **Restore notification path:** update runtime, reload/restart, and test delivery.
5. **Audit usage:** inspect provider and secret manager audit logs for suspicious activity.
6. **Purge copies:** remove from active files, accessible logs/artifacts, and Git history per procedure; remember clones/caches may persist.
7. **Notify owners:** inform security/platform owners and service owners per incident policy.
8. **Investigate root cause:** identify how the secret slipped past code review, CI, logs, or operations workflows.
9. **Add safeguards:** secret scanning, policy gates, tighter permissions, and updated guidance.

Never paste exposed credentials into incident tickets to prove leakage. Reference secret identifiers, safe fingerprints, or provider audit events instead. Rewriting Git history reduces accidental exposure but never substitutes for revocation/rotation; you cannot guarantee every clone is purged.

## 13. Validating configurations and secrets without printing values

Validation must confirm configurations reference valid secrets and notifications actually send, without reading or printing secrets to terminals.

Appropriate checks:

- Validate Alertmanager YAML using the matching `amtool`/binary version.
- Verify secret references exist and workload identities hold read access.
- Verify mounted files exist, are non-empty, and carry proper permissions; display metadata only, never contents.
- Dispatch test notifications to test receivers/channels.
- Confirm providers return success and receivers capture expected payloads.
- Confirm logs contain no sensitive URLs, tokens, or headers.
- Test expired or revoked secrets in staging to confirm failures are detected.
- Test rotation while Alertmanager runs and across reloads/restarts.
- Confirm staging workloads cannot read production secrets.

Configuration check example:

~~~bash
amtool check-config /etc/alertmanager/alertmanager.yml
~~~

File metadata check without printing contents:

~~~bash
test -s /var/run/secrets/alerting/slack-webhook-url
stat -c '%a %U %G %n' /var/run/secrets/alerting/slack-webhook-url
~~~

`stat` flags vary across Linux distributions and operating systems; use the equivalent command for your environment. Never run `cat`, `printenv`, `env`, `set`, `curl -v`, or debug dumps to verify secrets. When testing HTTP delivery, use a test receiver that redacts sensitive headers and URLs in logs.

## 14. Monitoring secret lifecycles and notification reliability

Even well-protected secrets can expire, get revoked, or lose read permissions. Monitor lifecycles and delivery paths:

- Active secret version currently used by workloads.
- Expiration timestamps or upcoming rotation dates where providers expose them.
- Permission errors when workloads read secrets.
- Authentication/authorization errors from notification providers.
- Notification delivery failure rates per receiver.
- Lead time from rotation until senders confirm using the new version.
- Count of credentials nearing expiration or lacking confirmed owners.
- Periodic test notification outcomes.

Never attach secret values, webhook URLs, or tokens as metric labels. Use secret reference names, receiver names, environments, and normalized error classes. Avoid logging raw provider responses if they echo URLs or request headers.

Alerts for expiring secrets need an owner and deadline. When providers omit expiry metadata, maintain an inventory/rotation policy tracking last rotation timestamps and internal due dates.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Committing webhook URLs directly | Anyone with Git read access can post to the channel | Revoke/rotate and move to a secret manager |
| Putting tokens in Helm values | Secrets appear in GitOps repos and rendered manifests | Store secret references only |
| Sharing tokens between staging and production | Less-trusted environments jeopardize production | Isolate credentials and permissions |
| Treating base64 as encryption | Kubernetes Secrets can be read if RBAC/API/etcd lack protection | Enable encryption at rest, RBAC, and audits |
| Assuming environment variables auto-expand | Alertmanager reads literal placeholders or fails config checks | Use supported file fields or documented injection |
| Printing environments to debug | Credentials leak into CI logs or support bundles | Log redacted metadata and error codes |
| Deleting secrets only in a new commit | Legacy tokens remain usable from history/clones | Revoke first, rotate, then clean history |
| Revoking old tokens too early | Notifications drop before new tokens take effect | Use overlap windows and verify first (except leak incidents) |
| Receivers lacking a test path | Credential failures surface only during real incidents | Run periodic test notifications |
| No secret access auditing | Hard to investigate who read or modified secrets | Enable auditing and review anomalies |

## 16. End-to-end test scenarios

Before promoting receivers to production, test:

| Scenario | How to test | Expected outcome |
|---|---|---|
| Valid secret reference | Mount test secret and send test alert | Receiver captures expected notification |
| Missing secret | Omit file in staging | Integration fails explicitly; no fallback to another credential |
| Wrong permissions | Deny workload read access | Access denied logged without leaking secret values |
| Expired/revoked token | Use disabled test token | Delivery failure detected and routed to owner |
| Rotation | Supply new version, reload/restart per policy | Test notification succeeds using new version |
| Old credential revoked | Revoke after cutover | Senders continue delivering cleanly |
| CI from fork/PR | Trigger untrusted workflow | Zero production secrets exposed |
| Secret scanning | Introduce fake credential-shaped string in test fixture | Scanner blocks or warns per policy |
| Log redaction | Induce auth error in test environment | Logs omit tokens, sensitive URLs, and headers |
| Environment isolation | Staging workload attempts reading production secret | Access denied |
| Provider outage | Force test receiver/provider timeout | Retries and fallbacks follow policy without notification storms |

Use sandbox credentials and test channels. Never trigger production pages to test rotations without prior coordination and informed recipients.

## 17. Pre-release checklist

- [ ] Zero secret values exist in Git, YAML, Helm values, ConfigMaps, images, or artifacts.
- [ ] Webhook URLs, routing keys, bot tokens, and SMTP credentials are classified as secrets.
- [ ] Repositories store only secret references or file paths.
- [ ] File fields are verified supported on the exact target version and receiver.
- [ ] No assumptions about environment interpolation unless explicitly documented by the runtime.
- [ ] Secret manager enforces encryption, RBAC, auditing, and backups.
- [ ] Workloads use dedicated identities reading only necessary secrets.
- [ ] Staging and production use separate credentials.
- [ ] Mounted files are read-only with strict permissions and zero log exposure.
- [ ] CI/CD withholds production secrets from untrusted workflows.
- [ ] Rotation, overlap, verification, and revocation procedures exist.
- [ ] Incident response procedure exists for compromised credentials.
- [ ] Test notifications and auth/delivery failure monitoring are active.
- [ ] Secret scanning and config checks are enforced in the pipeline.

## Conclusion

Credentials for Slack, PagerDuty, webhooks, SMTP, and external channels must be managed as secrets even when disguised as URLs. Configuration files should store only receivers, routing, and secret references; runtimes retrieve values from secret managers, workload identities, or protected file mounts. Verify version-specific file field support, avoid unverified environment interpolation, enforce least-privilege read access, and isolate credentials across environments. Rotations must verify delivery before revoking old keys; when secrets leak, revocation and rotation come first. With auditing, secret scanning, and periodic delivery checks, alerting configurations stay managed as code without turning repositories or pipelines into credential stores.
