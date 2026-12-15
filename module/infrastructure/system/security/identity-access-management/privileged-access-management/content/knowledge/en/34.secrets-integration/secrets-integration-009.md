# Never put secrets in tickets

## 1. Tickets store requests and evidence; vaults protect secrets

In Privileged Access Management (PAM) workflows, tickets typically record the reason access is needed, target resources, approvers, and execution outcomes. A secret is data usable to authenticate or restore access—such as administrative passwords, private keys, API tokens, refresh tokens, recovery codes, or URLs containing authentication details.

The principle of this lesson is: **tickets reference the authorization workflow and privilege usage evidence; secret values stay inside controlled secret management systems**. Approvers do not need to know a password to decide whether to permit a maintenance action. Auditors do not need to see a token to verify an action was approved, executed, and closed on time.

For example, an engineer needs to restart a production service. The ticket can include the asset ID, allowed action, maintenance window, JIT/JEA role, and PAM session ID. There is no need to paste the admin account password into the description or comments so teammates can "log in conveniently."

This is part of secrets integration: the ticketing system manages work; PAM manages privilege elevation and sessions; the vault or secrets manager manages credentials. The three systems can link via reference IDs and audit events without copying secrets across every system due to integration.

## 2. Why are tickets a common source of secret sprawl?

A ticket is not merely a page visible to its creator. Depending on deployment, contents may flow into email notifications, chat apps, search indexes, webhooks, reporting tools, exports, analytics pipelines, and backups. A comment containing a secret may already be distributed before the author can edit it.

Groups allowed to read tickets may also be broader than groups permitted to use credentials. Change observers, vendor support teams, or project managers have reasons to read work status without necessarily having access to production servers.

Putting secrets into tickets undermines multiple PAM controls:

- **Least privilege:** permission to view work progress turns into knowing credentials.
- **JIT:** the secret stays in the ticket after the elevation window closes.
- **Individual traceability:** multiple people can copy a shared credential, obscuring accountability.
- **Revocation:** closing a ticket or removing watchers does not invalidate copied secrets.
- **Rotation:** an old credential appearing in comment history can be mistaken for the currently approved credential.

Hiding a ticket from public interfaces does not turn it into a vault. Internal tickets, private tickets, and staff-only notes must still follow this principle.

## 3. Identifying secrets and reference data

Fields named `password` are not the only secrets. Before posting content, ask: "If an unauthorized person obtains this value, could they log in, impersonate, recover an account, or exchange it for access?" If yes, treat that value as a secret.

| Data intended for a ticket | How to handle |
| --- | --- |
| Administrative passwords, service account passwords | Do not put values in tickets; grant access via vault/PAM |
| Private keys, passphrases, client secrets | Do not attach files or paste contents; manage inside secret store |
| Access tokens, session cookies, refresh tokens, recovery codes | Do not record in tickets; avoid headers or URLs containing these values |
| Signed URLs or one-time links granting access to the holder | Treat as credential material while valid; do not use as ordinary ticket links |
| Ticket IDs, access request IDs, PAM session IDs | Can be used to correlate evidence if the ID itself grants no authentication or data access |
| Credential identifiers or logical vault paths | Include only when classification policy permits; use indirect IDs if path names reveal sensitive architecture |
| Grant/revocation timestamps, granted roles, action outcomes | Process metadata; still restrict readers appropriately |

A URL to the vault UI is suitable only if anyone opening it must still authenticate and pass independent authorization checks. If a URL contains an access token in the query string or acts as a bearer link, it carries access-granting value and is not a safe reference.

Account names, hostnames, and vault paths are not necessarily secrets, yet can still be sensitive information. Do not place them in broadly readable tickets simply because they are not passwords. Use `asset-id` and `credential-ref` so authorized teams can look them up in designated systems.

## 4. Designing the ticket → PAM → vault flow

The authorization flow must check permissions inside the PAM/vault system rather than treating text pasted into a ticket as sufficient proof to retrieve a secret.

```mermaid
sequenceDiagram
    participant U as Operator
    participant T as Ticketing system
    participant A as Approver
    participant P as PAM
    participant V as Vault
    participant R as Target resource
    U->>T: Create request, scope, and duration
    A->>T: Approve request
    U->>P: Request access with ticket ID
    P->>T: Verify approved status and scope
    P->>P: Authenticate user and check policy
    P->>V: Retrieve credential under authorized service identity
    V-->>P: Credential over protected channel
    P->>R: Establish scoped session/action
    P-->>T: Session ID, duration, outcome; no secrets
```

The diagram shows a session-brokering approach and does not assume every product supports identical protocols. With this approach, the operator acts through PAM without viewing the underlying credential. If an application must retrieve secrets directly, it uses its workload identity and separately granted vault permissions; the ticket does not transport secrets.

In a human checkout approach, only the authorized user retrieves the credential from the vault during the permitted window. They must not forward the credential via tickets afterward. Upon completion, the workflow performs check-in, revocation, or rotation per policy and target system capabilities.

Constraints to enforce on the system side:

1. The requester matches the approved person or group.
2. Resource, environment, and action match ticket scope.
3. The request is uncancelled and still within the allowed time window.
4. The identity calling the vault has only the permissions needed for the integration flow.
5. Callbacks to the ticket contain only allowed fields; never copy raw vault responses.

Never accept a self-asserted string like `approved=true` from a submitter to grant privileges. Integrations must verify status from an authoritative source; webhook events must be authenticated via platform-supported mechanisms while cross-checking scope before executing privileged actions.

## 5. Safe ticket template

A good ticket answers who, what, where, for how long, who approved, and where evidence resides. The example below is an illustrative data model, not configuration for a specific product:

```yaml
request_id: CHG-DEMO-024
purpose: Restart report processing service after configuration update
environment: production
asset_ref: ASSET-DEMO-017
requester_ref: USER-DEMO-042
access:
  pam_role: report-service-restart
  allowed_actions:
    - restart-report-service
    - read-service-health
  duration_minutes: 30
  credential_ref: CRED-DEMO-008
approval:
  change_approval_ref: APR-DEMO-051
  access_approval_ref: APR-DEMO-052
evidence:
  pam_session_ref: SESSION-DEMO-063
  validation_result: Service running and health check passed
  access_end_result: JIT privilege ended
```

The identifiers in the example serve lookup purposes only and hold no authentication capability. In real adoption, organizations must assess each field's sensitivity and restrict viewers. Never add `password`, `token`, `private_key`, or `vault_response` fields for convenience.

Completion status should reflect actual evidence. If JIT privilege expired yet a session remains open, or check-in occurred without confirming rotation, never write a blanket "fully revoked." Record partial outcomes and event IDs so authorized reviewers can inspect them.

A support comment can be concise yet complete:

> Access request approved under APR-DEMO-052. Operator opens PAM and requests role report-service-restart referencing CHG-DEMO-024. Access window is 30 minutes. After the task, record the session ID and service check result in the ticket. Do not send credentials via comments or attachments.

## 6. Commonly overlooked leak paths

### 6.1. Logs and diagnostic commands

Debug output can contain `Authorization` headers, cookies, connection strings, environment variables, or request bodies. Pasting full output into a ticket and trying to mask fields afterward increases exposure risk. Select only needed sections, strip sensitive fields, and review the sanitized version before uploading.

Example diagnostic snippet showing structure instead of values:

```text
request_id: REQ-DEMO-076
method: POST
endpoint: /internal/report/restart
authorization: [REDACTED]
response_status: 403
reason: Current role lacks restart-report-service permission
```

Never attach the unredacted original containing tokens next to the sanitized copy. For connection strings, provide connection type, endpoint ID, and the error separately; avoid keeping credentials in a URI and masking only the obvious portion.

### 6.2. Screenshots, videos, and archives

Screenshots can capture open secret fields, clipboard managers, or tokens in address bars. Archives may hold `.env` files, configs with credentials, or uninspected dumps. Session videos can also capture secrets if a user ever displayed them.

Prefer reproducing issues in test environments with dummy data, or retaking screenshots after removing sensitive data. If image editing is unavoidable, sanitize irreversibly in the exported file and verify the exact file being sent. Covering text with a removable layer or cropping only part of a UI does not guarantee original data is gone from the file.

### 6.3. Automated integrations

A connector can inadvertently put secrets into tickets by logging full response bodies, exceptions, or job contexts. Designing responses using an allowlist of safe fields is typically easier to govern than sending everything and trying to scrub sensitive keywords.

For example, a connector response might contain only:

```json
{
  "requestRef": "CHG-DEMO-024",
  "accessRequestRef": "ACCESS-DEMO-091",
  "state": "APPROVED",
  "sessionRef": "SESSION-DEMO-063",
  "credentialDeliveredToTicket": false
}
```

The final field merely describes the example contract and does not by itself prove system safety. Check error paths too: timeouts, retries, auth errors, and parsing failures must not put secrets into logs or comments. Never paste connector tokens into tickets for another team to "test for you."

## 7. When support asks for a credential

A legitimate support request does not mean everyone participating in the ticket is authorized to receive secrets. Responders may need sanitized configuration, error codes, time windows, session IDs, or separately granted access.

Follow this sequence:

1. Clarify the task needing support and the exact evidence required.
2. Send sanitized data or provide evidence via a system with proper read permissions.
3. If direct access is needed, create an access request for the exact person, resource, and duration; use PAM or an organization-approved access mechanism.
4. If sharing a secret is an unavoidable requirement of an approved workflow, use a dedicated secret-transfer mechanism with recipient controls, expiration, and auditing. Record only the transfer reference ID in the ticket.

Do not move secrets to email or chat just to avoid putting them in tickets. That still spreads credentials to systems lacking matching controls. An encrypted attachment on a ticket also fails to solve the issue if the decryption password travels in the same channel or decryption rights exceed credential usage rights.

Break-glass cases must still fetch credentials through prepared emergency channels. Tickets may have evidence appended afterward per response procedures, yet must never become storage for emergency passwords.

## 8. If a secret was accidentally pasted into a ticket

Editing a comment curbs further spread, not proof the secret was unexposed. Incident handling must examine the credential value, everywhere the content was delivered, and activity after the exposure timestamp.

### Step 1 — Contain further spread

Notify via designated response channels, restrict ticket read access if permitted, and stop notifications/integrations from distributing the data further when feasible. Do not reply by quoting the section containing the secret. Record the ticket ID, comment or attachment ID, and timestamp instead of copying the secret into another incident ticket.

### Step 2 — Revoke or rotate at the source

Identify the credential type and owner to choose appropriate measures:

| Exposed data type | Coordinated action needed |
| --- | --- |
| Access token or session cookie | Revoke token/session per system capability; verify which active sessions need termination |
| Service account password | Controlled rotation, update consumers, and verify old credential loses validity |
| Private key | Replace key, remove trust for corresponding public key on relevant targets |
| Client secret or API key | Create replacement value, migrate consumers, and disable old value based on urgency |
| Recovery codes | Invalidate or regenerate code set per system capability |

Never assume changing a password ends all previously issued sessions or tokens. Check target system mechanisms and perform separate session revocation when needed. With service accounts, coordinate to minimize disruption; if signs of exploitation appear, urgency may require immediate invalidation per the response team's decision.

### Step 3 — Clean up storage and distributed copies

Coordinate with ticketing administrators to handle content, attachments, and history per permissions, platform features, and retention requirements. Check email, chat, webhooks, exports, or downstream systems involved. Do not claim "all copies deleted" without evidence; backups and immutable history may require protection, access restriction, and handling under retention policies.

### Step 4 — Investigate and store secret-free evidence

Review read permissions, notification recipients, ticket access events, vault/PAM audits, and target logs during the relevant window. Correlate credential usage against identities, sessions, and allowed scope. Absence of ticket-read logs does not mean nobody viewed or copied it.

The incident ticket should record discovery time, credential ID, revocation/rotation actions, when the old value lost validity, inspection scope, and evidence-backed conclusions. If raw evidence containing secrets must be preserved, store it in a controlled evidence repository per response procedures—never re-attach it to ordinary tickets.

### Step 5 — Fix the root cause of leakage

Identify the cause: ticket templates asking for passwords, connectors dumping full responses, debug logs with headers, or manual actions. Fix that exact point and re-verify with dummy data. Simply telling users to be more careful will not fix an automated integration that still logs secrets on error paths.

## 9. Verifying workflows with dummy data

Never use live credentials to test whether filters block them. In test environments, use known dummy strings and test descriptions, comments, attachments, notifications, and integration payloads.

Test scenarios must map to expected behavior:

| Scenario | Expected outcome |
| --- | --- |
| Create new access request | Ticket contains only scope, duration, approval, and reference IDs |
| Open link to PAM/vault without permission | System still requires authentication and authorization checks; ticket ID grants no access |
| Approved ticket past its window | PAM denies new privilege grants per time policy |
| Connector errors on payload with secret-like dummy string | Ticket and operational logs do not display that dummy value |
| Submit sanitized diagnostic output | Only needed analysis remains; no unredacted original attached |
| Close out work | Evidence exists that privilege/session ended and credential handled appropriately |

Secret scanning can help catch some patterns, yet cannot detect every password, custom key, or secret inside images. Scanners are a supplementary defense; ticket designs and integration contracts must avoid accepting secrets from the start. When triggered, alerts should also avoid echoing the entire detected value.

## 10. Practice scenario

The operations team receives a ticket reporting a service cannot connect to a database. One member suggests attaching the actual configuration file and service account password for a quick check.

The proper response is providing sanitized errors, asset ID, and configuration ID while keeping credentials in the vault. The diagnostician receives an appropriate time-bound role via PAM or an approved workload identity. If the secret must be replaced, the ticket links to the rotation request and records connection test results—never recording old or new values.

If a config file containing the password was already attached earlier, removing the file is only part of the response. The team must also assess distribution scope, rotate the credential, update consumers, confirm the old value stops working, and review activity during the exposure window.

After this exercise, learners should be able to explain three things: why ticket read access does not imply credential knowledge; what information suffices for approvals and audits without exposing secrets; and why editing a ticket does not replace revoking or rotating an exposed credential.
