# Designing Webhooks and Bots with Authentication, Authorization, and Audit Logging

## Learning Objectives

After completing this lesson, learners can:

1. Explain the role of webhooks and bots in the incident management ecosystem, and identify trust boundaries as events cross from external systems into internal tools.
2. Distinguish authentication, authorization, validation, integrity, replay protection, and auditability; understand why a valid signature does not automatically authorize a payload to trigger any action.
3. Design webhook authentication using HMAC signatures, asymmetric signatures, mTLS, or OAuth suited to sender/receiver capabilities.
4. Verify signatures against raw request bodies, check timestamps and key identifiers, and enforce replay protection before accepting events.
5. Handle duplicate delivery, retries, event ordering, and idempotency so repeated deliveries never cause dangerous duplicate actions.
6. Build authorization using least privilege, roles/scopes, tenant boundaries, and policies; separate requester identity from executing bot identity.
7. Design bot identities, credential lifecycles, secret rotation, revocation, and separation of duties for sensitive operations.
8. Control ChatOps commands via allowlists, parameter validation, dry runs, approvals, explicit confirmations, guardrails, and rollback/stop conditions.
9. Validate schemas, event types, versions, sources, tenants, and payload fields; treat webhook/chat content as untrusted data until verified.
10. Design audit logs that trace who requested, which bot executed, who approved, what action occurred on which resource, and what the outcome was.
11. Protect audit logs against unauthorized modification/deletion while avoiding exposing secrets, tokens, personal data, or unnecessary sensitive payloads.
12. Operate webhooks/bots safely through rate limiting, network controls, queues, retry policies, monitoring, alerting, and failure handling.
13. Test authentication, authorization, replay, idempotency, tenant isolation, approval bypasses, and audit completeness.
14. Integrate webhooks/bots into incident workflows while preserving Incident Command authority, accountability, and verifiability.

This lesson belongs to the **Tools and Automation** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization through investigation, mitigation, and recovery verification, alongside emergency communications, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **designing webhooks and bots with authentication, authorization, and audit logging** to automate incident activities while preserving safety, authority, and traceability.

> **Principle:** Authentication tells you whether a request came from a trusted source; authorization determines what that source or user is permitted to do; validation checks whether data matches schema and context; auditing records what happened. Never substitute one layer for another.

Service names, endpoints, events, roles, secret names, policies, and examples in this lesson are **hypothetical for training purposes**. Do not use these snippets as complete production configurations. Actual algorithms, libraries, key storage, network policies, retention, and approvals must follow your organization's security standards and target ecosystem.

---

## 1. Why Must Webhooks and Bots Be Designed Securely?

Webhooks allow one system to push events to another when conditions arise. Bots receive commands or events from chat/platforms and can query, update, or trigger workflows. In incident management, they help:
- Create incidents from alerts.
- Synchronize severity and service state.
- Post updates to incident channels.
- Create tasks and handoffs.
- Look up runbooks or dashboards.
- Collect acknowledgements.
- Coordinate escalations.
- Trigger approved automation.

However, webhooks and bots are also entry points capable of mutating system state. If an endpoint trusts payloads without authentication, outsiders can spoof alerts or incidents. If a bot holds overly broad permissions, a mistyped command or compromised account can alter production. Without auditing, the organization struggles to determine who requested an action and what the bot executed.

### 1.1. Automation Amplifies Both Speed and Blast Radius

A bot can execute actions in seconds across many services. While this reduces toil, a policy flaw can propagate faster than manual operations.

Examples:
- A spoofed webhook creates hundreds of incidents.
- Duplicate events cause a bot to open multiple bridges or send repeated pages.
- A bot with admin rights accidentally silences alerts org-wide.
- A message in chat is misinterpreted as a command even though it was casual discussion.
- A payload carrying another tenant ID tricks a bot into updating the wrong customer record.
- A token leaked in logs lets unauthorized actors call APIs.

Therefore, automation requires designing trust, permissions, guardrails, and auditing from the start.

### 1.2. Not Every Incident Operation Should Be Automated

Automation is usually well suited for:
- Collecting context.
- Creating draft records.
- Sending notifications from approved templates.
- Attaching dashboards/runbooks.
- Updating state under explicit policies.
- Creating tasks with identified owners.

High-impact operations such as deploys, rollbacks, failovers, feature disables, access changes, data deletions, or public notices require appropriate authority and controls. Workflows can be partially automated, but they must never automatically bypass approvals or safety checks.

## 2. Distinguishing Control Layers

A secure webhook/bot design requires multiple independent layers.

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Which user or system is sending the request? | HMAC signature, mTLS, OAuth client identity. |
| **Integrity** | Was content modified in transit? | Signature over the raw body. |
| **Freshness/replay protection** | Is the request stale or replayed? | Signed timestamp, nonce, delivery ID. |
| **Validation** | Does the payload match schema, source, event, and scope? | Schema validation, event allowlist. |
| **Authorization** | Is the actor permitted to perform this action on this resource? | RBAC, scopes, tenant policy. |
| **Approval** | Does the action require sign-off from an authorized person? | Two-person approval for failover. |
| **Execution guardrails** | Is the action bounded and stoppable/reversible? | Dry run, blast-radius limit, rollback. |
| **Auditability** | Can we trace who requested what and what occurred? | Append-only audit events. |
| **Observability** | Can we tell whether the integration is healthy or failing? | Delivery metrics, failure alerts. |

### 2.1. A Valid Signature Does Not Grant Authorization

A webhook sender may authenticate cleanly yet send an event type the receiver does not allow. A bot may sign in successfully yet lack permission to silence alerts or alter severity.

Authentication and authorization must be verified separately.

### 2.2. A Valid Payload Does Not Mean a Valid Action

A schema-valid payload can still:
- Target an out-of-scope tenant.
- Reference a service outside the owner's boundary.
- Request a policy-prohibited action.
- Contain out-of-bounds parameters.
- Stem from a stale or duplicate event.

Validation checks data structure and semantics; authorization checks permissions; business rules verify execution preconditions.

### 2.3. Auditing Does Not Replace Prevention

Logging an unauthorized operation does not make it safe. Auditing must work alongside least privilege, validation, approval, and guardrails.

## 3. Defining Trust Boundaries and Threat Models

Before picking libraries or writing endpoints, map which systems sit on each side of the connection and what is allowed across.

### 3.1. Mapping Data Flow

Example:
1. Monitoring platform generates an alert event.
2. Webhook gateway receives the request.
3. Gateway authenticates the sender and verifies freshness.
4. Event is validated and its idempotency key recorded.
5. Event is enqueued.
6. Incident service processes the event.
7. Bot posts updates into the incident channel.
8. An authorized person approves sensitive actions.
9. Action service executes within scope.
10. Audit service logs request, approval, execution, and result.

### 3.2. Assets to Protect

- API credentials and signing secrets.
- Incident data and customer information.
- Production controls and automation actions.
- Chat platform tokens.
- Tenant/service identifiers.
- Audit records.
- Queue/event integrity.
- Approval records.
- Runbooks and operational configurations.

### 3.3. Threat Scenarios

- Forged webhook: request impersonating a sender.
- Payload tampering: content altered in transit.
- Replay: valid request re-sent later.
- Duplicate delivery: sender retry creates duplicate events.
- Unauthorized command: user without permission invokes a bot action.
- Privilege escalation: bot uses broader permissions than needed.
- Cross-tenant access: data/actions cross tenant boundaries.
- Secret leakage: tokens appear in URLs, logs, or chat.
- Injection: payload content passed raw into shells/queries/messages.
- Denial of service: request flood exhausts resources.
- Audit tampering: executor alters or deletes traces.
- Approval bypass: action executes prior to approval.
- Confused deputy: high-privilege bot exploited to act on behalf of an unprivileged user.

### 3.4. Threat Models Must Bind to Actions

A webhook that only triggers notifications carries different risk than one triggering a rollback. A bot that reads dashboards carries different risk than one modifying production. Classify by impact potential, data sensitivity, and permission scope.

## 4. Choosing the Right Webhook Pattern

Webhooks are typically HTTP callbacks, though they can also be implemented via event gateways, queues, or integration platforms.

### 4.1. Synchronous Receiver

The sender calls the receiver directly. Suitable when:
- Authentication and validation are fast.
- Only receipt confirmation is needed immediately.
- Heavy work runs asynchronously.

Never hold a request open while a bot makes multiple downstream API calls or waits for human approval.

### 4.2. Gateway and Queue

Common architecture:
- Gateway handles TLS, authentication, rate limiting, and basic validation.
- Event handler validates schema/business rules.
- Idempotency store prevents duplicate processing.
- Queue decouples ingress from workers.
- Workers execute tasks under authorization policies.
- Audit service logs outcomes.

Queues absorb bursts and support controlled retries, but require managing poison messages, ordering, and duplicates.

### 4.3. Webhook Push vs. Polling

Webhook push lowers latency and polling traffic. Polling works when senders lack callback support or for periodic state checks. Both require authentication, authorization, rate limits, and auditing.

### 4.4. Do Not Rely on IP Allowlists as the Sole Layer

IP allowlists add network defense-in-depth, yet cannot replace signatures or client identity. IPs can change, be shared behind NAT, or fail to verify payload integrity. Combine appropriate layers.

## 5. Authenticating Webhooks with HMAC Signatures

HMAC uses a shared secret between sender and receiver to compute a message authentication code. The receiver recomputes the signature over the exact payload and compares it with the received signature.

### 5.1. Basic Flow

Sender:
1. Serialize payload.
2. Generate timestamp/delivery ID.
3. Compute HMAC over the canonical string per specification.
4. Send raw body alongside signature headers.

Receiver:
1. Read raw body.
2. Extract key ID, timestamp, and signature.
3. Fetch the matching secret from the secret manager.
4. Compute HMAC over the exact canonical input.
5. Perform constant-time comparison.
6. Verify timestamp/replay checks.
7. Only then parse and validate the payload.

### 5.2. Why Must Raw Body Be Used?

If the receiver parses JSON and re-serializes it, whitespace, field ordering, encoding, or escaping may differ. A signature computed over altered bytes will no longer match the sender's. Verify against raw bytes exactly per the provider's specification.

### 5.3. Do Not Invent Custom Canonicalization

Providers may sign:
- Raw body.
- Timestamp + raw body.
- Method/path/body.
- Delivery ID + timestamp + body.
- A provider-specific canonical string.

Follow the exact specification. Never strip headers, trim bodies, or alter encodings just to "make signatures match."

### 5.4. Constant-Time Comparison

Avoid standard string equality for signatures when your library provides constant-time comparison. Standard comparison can leak timing side-channel information in certain contexts.

### 5.5. Key Identifiers and Rotation

If the provider supports key IDs:
- Use the key ID to select the secret.
- Accept both current and prior keys during a defined rotation window.
- Log the key ID, never the secret.
- Revoke old keys once the transition window closes.
- Maintain a compromise-response procedure.

Never brute-force across all secrets indefinitely or store secrets in source code.

## 6. Timestamps, Nonces, and Replay Protection

Even a valid signature can be replayed. Replay protection limits reuse of valid requests outside their original context.

### 6.1. Signed Timestamps

The sender includes the timestamp in the signed content. The receiver:
- Checks format and time units.
- Verifies the timestamp falls within the policy acceptance window.
- Keeps clocks synchronized.
- Rejects requests that are too old or too far in the future.
- Never relies on unsigned timestamps.

The acceptance window must balance clock skew and provider retry semantics; avoid a single hardcoded number for every integration.

### 6.2. Delivery IDs or Nonces

Use a unique delivery ID/nonce stored in a replay/idempotency store with an appropriate TTL. Checking and recording the ID must be atomic so two concurrent requests cannot both pass.

### 6.3. Replay vs. Duplicate Delivery

- Replay may be a valid request intentionally re-sent by an attacker.
- Duplicate delivery is typically a sender retry after missing a response.
- Both may carry the same delivery ID.

Receivers should return an idempotent result for already-processed valid duplicates without executing the action a second time. Requests with invalid signatures or invalid timestamps must be rejected.

### 6.4. Replay Protection Cannot Rely on Timestamps Alone

Two identical requests with valid timestamps inside the window can still arrive. Use delivery IDs/nonces or idempotency keys and persist processing state.

## 7. Secure Signature Verification Example

The code below illustrates a conceptual Node.js HMAC pattern. Actual canonical inputs, headers, and algorithms must follow the sender's documentation. This snippet omits framework middleware, secret manager integration, and production persistence.

```typescript
import { createHmac, timingSafeEqual } from "node:crypto";

type VerificationInput = {
  rawBody: Buffer;
  timestampHeader: string;
  signatureHeader: string;
  secret: Buffer;
  nowSeconds: number;
  maxSkewSeconds: number;
};

function verifyWebhook(input: VerificationInput): boolean {
  const {
    rawBody,
    timestampHeader,
    signatureHeader,
    secret,
    nowSeconds,
    maxSkewSeconds
  } = input;

  if (!/^[0-9]{10}$/.test(timestampHeader)) return false;

  const timestamp = Number(timestampHeader);
  if (!Number.isSafeInteger(timestamp)) return false;

  if (Math.abs(nowSeconds - timestamp) > maxSkewSeconds) {
    return false;
  }

  // Example canonical format only. Use the provider's exact specification.
  const signedContent = Buffer.concat([
    Buffer.from(timestampHeader + ".", "utf8"),
    rawBody
  ]);

  const expected = createHmac("sha256", secret)
    .update(signedContent)
    .digest();

  // Parse the received signature using the provider's documented encoding.
  const received = Buffer.from(signatureHeader, "hex");

  if (received.length !== expected.length) return false;

  return timingSafeEqual(received, expected);
}
```

Notes:
- Middleware must supply the raw body prior to JSON parsing.
- Header format/encoding must match the specification.
- `maxSkewSeconds` belongs in policy/config, not hardcoded from the example.
- Subsequent stages must still verify key ID, replay/delivery ID, schema, event type, and authorization.
- Avoid logging raw signatures unnecessarily; never log secrets.
- Enforce rate limits and request size limits at ingress.

### 7.1. Common Mistakes

- Signing parsed JSON instead of raw body.
- Omitting timestamp from signed content.
- Using non-constant-time string comparison.
- Accepting missing or malformed signature headers.
- Ignoring key IDs.
- Skipping replay checks.
- Parsing/executing payloads prior to verification.
- Allowing fallback to unsigned requests.
- Logging secrets or tokens while debugging.

## 8. Alternative Authentication Mechanisms

Not every sender supports HMAC. Choose an approach based on capabilities, threat model, and credential management.

| Method | How it works | Key controls needed |
| --- | --- | --- |
| **HMAC shared secret** | Both sides share a secret to sign/verify | Secret distribution, rotation, raw-body canonicalization. |
| **Asymmetric signature** | Sender signs with private key; receiver verifies with public key | Key discovery, rotation, algorithm allowlist, key revocation. |
| **mTLS** | Mutual certificate verification during TLS handshake | Certificate issuance, trust chain, expiry, revocation. |
| **OAuth 2.0 client credentials** | Client obtains access token per client identity/scope | Token audience, scope, expiry, rotation, issuer validation. |
| **Signed JWT** | Token containing signed claims | Algorithm allowlist, issuer, audience, expiry, key ID, claim validation. |

### 8.1. Authentication Must Not Be Placed in URLs

Never pass bearer tokens, API keys, or secrets in query strings. URLs are frequently stored in proxy logs, browser history, analytics, and referrers. Use headers or transport mechanisms designed for credentials.

### 8.2. Validating Audience and Issuer

For tokens/JWTs, verify:
- Valid issuer.
- Audience matches receiver.
- Expiry/not-before claims.
- Allowed algorithm.
- Key ID and key trust.
- Subject/client identity.
- Scopes/roles.
- Tenant/organization claims if present.

Never simply decode a JWT and trust its claims; verify the signature and policy.

### 8.3. mTLS and Certificate Lifecycle

mTLS is effective for service-to-service identity. Requires:
- Managed CA/trust store.
- Certificate rotation.
- Revocation/compromise response.
- Identity mapping.
- Never disabling certificate verification to work around transient errors.
- Monitoring expiry and handshake failures.

## 9. Payload Validation and Event Contracts

Even after authentication, the payload remains untrusted data. Validate schema and semantics before entering workflows.

### 9.1. Core Fields to Validate

- Event ID/delivery ID.
- Event type.
- Schema version.
- Source/issuer.
- Created timestamp.
- Resource/service ID.
- Tenant/customer scope.
- Correlation/trace ID.
- Payload size and field types.
- Allowed enum values.
- Required fields.
- Maximum string/array lengths.

### 9.2. Event Allowlists

Never handle an event type just because its name starts with `incident` or `alert`. Use an explicit allowlist, such as:
- `monitor.alert.created`
- `monitor.alert.resolved`
- `incident.severity.changed`
- `incident.owner.acknowledged`

Each event type needs its own handler and policy. Unknown events must be rejected or quarantined per policy rather than guessing a handler.

### 9.3. Schema Versioning

- Require explicit version in payload/header.
- Support a controlled compatibility window.
- Reject unsupported schemas.
- Log version and validation outcome.
- Never silently ignore missing required fields when bumping versions.
- Maintain producer/consumer contract tests.

### 9.4. Do Not Trust Self-Declared Identity Fields from Senders

`tenant_id`, `actor`, `role`, or `approved_by` inside a payload do not grant authority on their own. Map identity from the authenticated client and trusted sources; verify resource ownership on the receiver side.

### 9.5. Payload and Parser Limits

Enforce request body size limits, content types, encoding, nesting depth, and timeouts. Be cautious with JSON/XML parsers, decompression, and malformed structures. Never allow oversized payloads to exhaust memory or CPU.

## 10. Idempotency and Duplicate Handling

Webhooks commonly use at-least-once delivery: senders retry on timeouts or missing acknowledgements. Receivers must ensure duplicates cause no repeated side effects.

### 10.1. Idempotency Keys

Prefer a unique sender-supplied event/delivery ID protected by signature. Otherwise, construct a key from `source + event identity` per contract; avoid hashing payloads alone if two distinct events share identical bodies.

### 10.2. Atomic Processing

1. Receive authenticated request.
2. Validate event.
3. Create/claim idempotency record via unique constraint or atomic insert.
4. If key is already completed, return the corresponding response without re-running side effects.
5. If key is in progress, return status per contract.
6. If new, enqueue or process per workflow.
7. Update outcome and audit.

If claim and enqueue are not atomic, events can be lost or executed twice. Use an outbox/inbox pattern or appropriate transaction boundaries.

### 10.3. Idempotency Does Not Mean Ignoring All Duplicates

If the same ID arrives with a different payload, it may indicate a sender bug or attack. Compare payload digests/metadata per policy and quarantine conflicts. Never silently treat them as identical events.

### 10.4. TTL and Retention

TTL must outlast the retry window, replay threat horizon, and business process. Financial or state-transition events may need longer dedup records than routine alerts. Define retention per semantics and policy.

## 11. Event Ordering, Retries, and Dead-Letter Handling

Some senders do not guarantee in-order delivery. Bots must handle late events without regressing state.

### 11.1. Ordering

If sequences/versions exist:
- Check sequence per resource.
- Reject or hold stale events.
- Never apply backward state transitions.
- Handle missing sequences/gaps per policy.
- Log ordering conflicts.

Do not rely on client timestamps as the sole ordering authority when clocks can skew.

### 11.2. Retry Policy

Retries should:
- Use exponential backoff and jitter.
- Cap attempts and elapsed time.
- Distinguish transient vs. permanent errors.
- Avoid infinite retries on auth/schema errors.
- Enforce a retry budget.
- Trip a circuit breaker when downstream fails.
- Prevent retry storms.

### 11.3. Acknowledgement Semantics

Receivers should respond per contract:
- Accepted/queued.
- Already processed/idempotent duplicate.
- Rejected due to invalid signature/schema.
- Temporarily unavailable/retryable.
- Conflict/quarantined.

Never return 2xx before durably persisting the event if the system cannot recover events after a crash.

### 11.4. Dead-Letter Queues

Events failing after retries require:
- Stored reference and failure reason.
- Preserved correlation ID.
- Restricted access.
- Avoiding unnecessary secrets/PII.
- Assigned owner and alerts.
- Approved replay procedure.
- Revalidation prior to replay.

Replays must pass through idempotency and authorization; never use manual overrides that bypass these layers.

## 12. Authorization: Defining What a Bot Can Do

Authentication identifies the client/bot. Authorization decides whether that client/bot has permission to act on a specific resource.

### 12.1. Least Privilege

Bots should only be permitted to:
- Read needed services/incidents.
- Create records in assigned projects.
- Update permitted fields.
- Post messages to approved channels.
- Call APIs within defined scopes.
- Execute policy-granted actions.

Never use admin tokens for convenience. Never share a single token across all bots.

### 12.2. RBAC, Scopes, and Resource Policies

Combine:
- RBAC: roles like `incident-reader`, `incident-coordinator`, `incident-approver`.
- OAuth scopes: `incident:read`, `incident:comment`, `incident:ack`.
- Resource policies: specific services/tenants/regions.
- ABAC: conditions based on severity, environment, ownership, or time windows.

Effective permissions are the intersection of identity, role, scope, resource, and policy—not merely a role label.

### 12.3. Separating Read-Only and Action Bots

A bot reading metrics and runbooks does not need rollback permissions. Separate:
- Read-only context bot.
- Incident coordination bot.
- Dedicated action execution service/bot.
- Dedicated approval service.

Separating identities shrinks blast radius and clarifies audits.

### 12.4. Tenant Isolation

If a bot serves multiple customers:
- Tenant scope must map from authenticated sources.
- Verify target resources belong to that tenant.
- Never trust tenant IDs supplied directly by chat users or payloads.
- Always include tenant dimensions in cache keys.
- Never return tenant A data inside tenant B's channel.
- Test cross-tenant denial.

## 13. Designing Bot Identities and Lifecycles

A bot is a managed service identity, not an unowned shared user account.

### 13.1. Bot Identity Record

Every bot requires:
- Unique service principal/client ID.
- Owner and backup owner.
- Business purpose.
- Environments.
- Allowed APIs/scopes.
- Resource boundary.
- Credential/key references.
- Approval policy.
- Contact/escalation path.
- Creation/expiry/review dates.
- Audit destination.

### 13.2. Do Not Use Personal Accounts for Long-Term Bots

Personal accounts break when staff leave, change roles, or hit MFA prompts. Use managed service identities with clear owners. The human requester must still be recorded separately from the bot identity.

### 13.3. Credential Lifecycle

- Provision via secret manager/identity platform.
- Narrow scopes and appropriate lifetimes.
- Periodic/policy-driven rotation.
- Emergency revocation on suspected compromise.
- Never hard-code in repos or images.
- Never share tokens over chat/email.
- Conduct periodic permission reviews.
- Disable when retired.
- Maintain a separate break-glass procedure.

### 13.4. Environment Separation

Dev/test/staging/production credentials must be isolated. Test bots must have no network/permission path to production. Resource IDs and callback URLs must be configured per environment and allowlisted.

## 14. ChatOps Commands: From Text to Permitted Actions

ChatOps speeds up coordination, yet chat is a multi-user, multi-context, free-text environment. Bots must distinguish casual discussion from intentional commands.

### 14.1. Commands Must Have Explicit Structure

Examples:
- `/incident status INC-123`
- `/incident ack INC-123`
- `/incident create --service checkout --severity SEV2`
- `/runbook lookup checkout-timeout`

Avoid interpreting any sentence containing the word "restart" as an operational command.

### 14.2. Verifying the Requester

- Authenticated platform user ID.
- Workspace/server/organization.
- Channel allowlist.
- Membership and role.
- MFA/step-up if required by the action.
- Resource scope.
- Command permission.
- Approval state.

Display names or usernames in message text are not trustworthy identities.

### 14.3. Parsing and Validating Parameters

- Command allowlist.
- Strict grammar.
- Enum/ID validation.
- Length/format constraints.
- No shell interpolation.
- No dynamic SQL.
- No arbitrary URL fetching.
- No untrusted template evaluation.
- Reject unknown flags/parameters.

Payloads and chat text must be treated as untrusted input. Never concatenate text directly into shell commands or queries.

### 14.4. Separating Request, Approval, and Execution

For sensitive actions:
1. Requester submits an action request.
2. Bot displays target, scope, expected effect, and risk.
3. Policy identifies an independent approver.
4. Approver confirms via authenticated identity.
5. Action service rechecks policy/resource/state.
6. Execute within guardrails.
7. Log audit and report outcome.

Never allow a requester to self-approve if policy requires separation of duties.

## 15. Controlling High-Impact Actions

Some commands alter production or affect customers. They need stricter controls than read-only queries.

### 15.1. Action Classification

| Level | Example | Reference controls |
| --- | --- | --- |
| Read-only | Query incident, metrics, runbook | Authenticated user/bot and scope. |
| Low-impact write | Add comment, ACK, create task | RBAC, resource check, auditing. |
| Operational change | Disable feature, shift routing, pause queue | Explicit request, policy approval, dry run, guardrails. |
| High-impact | Rollback, failover, access change, data repair | Independent approval, service/data owner, verification, and rollback/stop plan. |
| External/public | Publish status, customer notice | Comms authority, approved content/version, recipient validation. |

Actual classification depends on your organization's risk model.

### 15.2. Dry Runs and Previews

Before execution:
- Display target and environment.
- State service/region/tenant scope.
- Describe expected effect.
- Note known risks.
- Specify action duration/expiry if applicable.
- Provide rollback/stop procedure.
- Never expose secrets.

A dry run must genuinely produce zero side effects.

### 15.3. Explicit Confirmation

Bind confirmations to the specific action ID, target, and version; never accept a generic "yes" message that could apply to another action. Confirmations should expire and become invalid if the request changes.

### 15.4. Guardrails

- Allowed environment/resource lists.
- Maximum blast radius.
- Rate/volume limits.
- Maintenance/incident state requirements.
- Required approver roles.
- Stop conditions.
- Execution timeouts.
- Rollback/fallback.
- Post-action verification.

### 15.5. Break-Glass

If an emergency path is needed:
- Pre-defined policy and eligible roles.
- Required justification.
- Time- and permission-bounded elevation.
- Dedicated audit logging.
- Notification to owner/security.
- Post-action review.
- Revocation of temporary privileges.

Never create a shared master token for convenience.

## 16. Audit Logging: Answering Who Did What

Audit logs provide evidence of requests, decisions, and executions. Standard operational logs are often insufficient to reconstruct bot actions.

### 16.1. Recommended Audit Fields

- Event/audit ID.
- UTC timestamp and source clock.
- Correlation/trace ID.
- Incident ID.
- Source system/client identity.
- Human requester identity.
- Bot/service principal identity.
- Action/command.
- Target resource/environment/tenant.
- Authorization decision and policy version.
- Approval identity/reference.
- Request reason/ticket reference.
- Redacted or normalized parameters.
- Execution start/end.
- Result/status/error class.
- Changed resource/version.
- Evidence/verification reference.
- Retry/idempotency key reference.
- Source IP/network metadata if permitted by policy.

### 16.2. Distinguishing Requester, Approver, and Executor

A user may request; an approver signs off; the bot executes. Audits must keep all three identities distinct. Never record the bot as the requester simply because it called the API.

### 16.3. Sample Audit Event

```json
{
  "audit_id": "AUD-2026-00421",
  "timestamp": "2026-04-16T03:20:00Z",
  "correlation_id": "corr-example-42",
  "incident_id": "INC-2026-0042",
  "requester": {
    "type": "human",
    "principal": "user-ref-17"
  },
  "executor": {
    "type": "service",
    "principal": "incident-action-bot"
  },
  "action": "queue.pause",
  "target": {
    "service": "checkout",
    "environment": "production",
    "scope": "approved-queue-reference"
  },
  "authorization": {
    "decision": "ALLOW",
    "policy_version": "policy-12"
  },
  "approval": {
    "required": true,
    "approver_ref": "approver-ref-08",
    "approval_id": "APR-2026-009"
  },
  "result": {
    "state": "SUCCEEDED",
    "verification_ref": "verify-ref-22"
  }
}
```

The example uses synthetic references. Never log tokens, signing secrets, full payloads containing PII, or sensitive data in audit records.

### 16.4. Recording Denials and Failures

Audits must record:
- Authorization denials.
- Rejected signatures/schemas in appropriate security logs.
- Expired/rejected approvals.
- Failed/timed-out actions.
- Suppressed retries/duplicates.
- Break-glass usage.
- Approved policy overrides.

Do not log only successful actions.

## 17. Protecting Audit Integrity, Access, and Retention

Audit logs must be difficult for the executing identity itself to alter or delete.

### 17.1. Separation of Duties

- Action bot identities cannot delete audit logs.
- Audit writers can only append via defined interfaces.
- Reviewers have role-scoped read access.
- Audit platform administration is separately controlled.
- Break-glass usage is monitored and reviewed.

### 17.2. Append-Only and Tamper Evidence

Consider using:
- Write-once/retention-lock storage policies where appropriate.
- Centralized logging isolated from workloads.
- Hash chaining or signed batches.
- Immutable object storage.
- Access logging and periodic integrity checks.

These controls require proper threat modeling and operations; never add a bare hash field and declare logs immutable.

### 17.3. Retention

Define retention based on:
- Incident policy.
- Security/audit requirements.
- Contractual/regulatory obligations.
- Data classification.
- Investigation/legal holds.
- Cost and search needs.

Do not invent an arbitrary global retention period. Records owners/Legal/Compliance must confirm.

### 17.4. Avoid Over-Logging

Avoid logging:
- Passwords, OTPs, API keys, bearer tokens.
- HMAC secrets/private keys.
- Full payment details.
- Raw customer payloads when unnecessary.
- Sensitive personal data.
- Internal secret-bearing URLs.

Use references, hashes, or masked fields where appropriate. Retain enough context to audit without turning the audit log into a second sensitive data store.

## 18. Secret Management and Key Rotation

Webhooks and bots rely on secrets. A single leaked secret can enable event spoofing or impersonation of the bot.

### 18.1. Where to Store Secrets

Use an organization-approved secret manager, vault, or identity platform. Never store secrets in:
- Source code.
- Git history.
- Container images.
- Plaintext configs.
- Chat transcripts.
- Public tickets.
- Unprotected CI logs.

### 18.2. Rotation Procedure

1. Generate new key via key management system.
2. Configure receiver to accept the new key by key ID.
3. Update sender via planned rollout.
4. Monitor verification successes/failures.
5. Retire old key after the transition window.
6. Confirm old key is revoked.
7. Record audit and owner.

### 18.3. When Secret Compromise Is Suspected

- Revoke/rotate per incident policy.
- Disable the integration if needed for containment.
- Determine the exposure window and potential abuse scope.
- Inspect audit logs and request history.
- Audit any resulting actions.
- Notify Security/Service Owner.
- Issue new keys over a secure channel.
- Verify the integration and close follow-up items.

Do not merely delete the secret from the current file; scrub history/caches/logs/replicas per procedure.

## 19. Network, Rate Limits, and Resource Controls

Strong authentication alone does not protect receivers from request floods or parser/resource exhaustion.

### 19.1. Ingress Controls

- TLS.
- Request size limits.
- Content-type allowlist.
- Connection/read timeouts.
- Per-client/identity rate limits.
- IP/network restrictions where appropriate.
- WAF/API gateway rules.
- Concurrent request limits.
- Header count/length limits.
- Queue capacity/backpressure.

### 19.2. Egress Controls

Bots frequently call multiple APIs. Restrict:
- Allowed destination hosts.
- DNS/URL validation.
- Egress proxy/policy.
- Request timeouts.
- Response sizes.
- Redirect handling.
- SSRF protections.
- Per-destination credential scoping.

Never let webhook payloads supply arbitrary URLs for the bot to fetch freely.

### 19.3. Business-Semantics-Aware Rate Limiting

An alert burst may be legitimate during an outage. Rate limiting should support:
- Per-source quotas.
- Controlled burst allowances.
- Deduplication/coalescing.
- Priority queues for critical events.
- Backpressure and retry-after semantics.
- Alerts when throttling drops visibility.

Do not apply one flat rate limit across all incident events without classifying criticality.

## 20. Designing Bots Resistant to Input Manipulation

Bots read chat messages, ticket contents, webhook fields, and documents. That content may contain spoofed commands, prompt injections, or malicious strings.

### 20.1. Treat Content as Data

- Only strictly defined command syntax triggers actions.
- Never execute instructions embedded inside event descriptions.
- Never allow payloads to override system policies or authorization.
- Never turn message bodies into shell scripts.
- Escape output when rendering in chat.
- Restrict link/file access.
- Never let bots leak secrets in replies.

### 20.2. Separate Automated Analysis from Execution Authority

A bot may summarize an incident or suggest a runbook. That suggestion grants zero authority to run commands. The action service must still independently verify identity, policy, approvals, and guardrails.

### 20.3. Preventing Command Injection

Never concatenate input into shell commands. Use APIs or libraries with parameterized arguments. Validate enums/IDs against allowlists. If spawning a process is unavoidable, use a fixed executable and argument array without shell interpolation.

### 20.4. Preventing Confused Deputy Attacks

If a bot has higher privileges than users:
- Verify the user is authorized to request that action.
- Never use bot privileges to bypass requester permissions.
- Preserve requester identity in the authorization context.
- Re-authorize at the action service.
- Never trust `approval` fields inside payloads.

## 21. Reference Flow for Incident Webhooks and Action Bots

An architecture can separate ingress, event processing, authorization, approval, and execution.

```mermaid
flowchart TD
    S["Monitoring / Chat / Partner"] --> G["Webhook or Bot Gateway"]
    G --> T["TLS + Authentication"]
    T --> V["Signature / Timestamp / Replay checks"]
    V --> P["Schema + Event Allowlist"]
    P --> I["Idempotency / Inbox Store"]
    I --> Q["Durable Queue"]
    Q --> W["Incident Event Worker"]
    W --> A["Authorization Policy"]
    A --> R["Read / Coordination Actions"]
    A --> H["Approval Workflow"]
    H --> X["Action Execution Service"]
    R --> L["Audit Service"]
    X --> L
    L --> M["Monitoring / Review"]
```

### 21.1. Decoupling Ingress from Execution

The gateway only receives and authenticates events before enqueueing. Workers handle business logic. The action service executes under its own policy. This minimizes request hold times and improves retry control.

### 21.2. Decoupling the Chat Bot from Privileged Action Services

The chat bot can accept commands and render previews. A separate action service validates requester/approver/policy prior to calling production APIs. Never give the chat bot direct admin privileges.

### 21.3. End-to-End Correlation

Carry correlation IDs across:
- Webhook delivery.
- Queue messages.
- Incident records.
- Chat commands.
- Approvals.
- Action executions.
- Audits.
- Verifications.

Do not replace every ID with one generic identifier; link distinct meaningful references together.

## 22. Observing and Operating Webhooks/Bots

An integration can authenticate cleanly yet still be unreliable if events drop, lag, or the bot stalls.

### 22.1. Key Metrics to Track

- Requests received.
- Authentication pass/fail.
- Signature/timestamp failures.
- Schema rejections.
- Duplicate/replay suppressions.
- Queue depth/age.
- Processing latency.
- Retry counts.
- Dead-letter counts.
- Authorization denials.
- Pending/expired approvals.
- Action successes/failures.
- Audit write failures.
- Secret/certificate expiries.
- Rate-limit events.

### 22.2. Actionable Alerts

Alerts need owners, severities, runbooks, and actions. For example, an audit write failure may need to halt privileged actions if policy mandates auditing. Never emit a metric without an assigned responder.

### 22.3. Fail Closed or Fail Open?

Decisions depend on control type:
- Authentication/authorization failure: normally reject.
- Audit unavailable: for privileged actions, may need to fail closed if auditing is mandatory.
- Read-only status queries: may use safe fallbacks.
- Queue unavailable: never return `accepted` if the event was not durably stored.

Document failure modes and business impacts. Do not default to fail-open just for availability if it breaks security boundaries.

### 22.4. Health Checks and Synthetic Integration Tests

Verify:
- Can the sender connect?
- Are certificates/keys still valid?
- Is signature verification working?
- Are queues and workers processing?
- Does the bot still have the right permissions?
- Do approval callbacks work?
- Are audit writes succeeding?
- Do alerts route accurately?

Synthetic tests must use test identities/resources and never trigger live production actions.

## 23. Security and Reliability Testing

Tests must go beyond happy paths, verifying every layer from ingress to auditing.

### 23.1. Authentication Tests

- Missing signature.
- Invalid signature.
- Wrong key ID.
- Wrong algorithm.
- Modified raw body.
- Expired timestamp.
- Future timestamp beyond policy.
- Revoked key.
- Invalid/expired certificate.
- JWT with wrong issuer/audience/expiry.

### 23.2. Replay/Idempotency Tests

- Same delivery ID twice.
- Concurrent duplicate requests.
- Same ID with different body.
- Replay within timestamp window.
- Late-arriving events.
- Sender retry after timeout.
- Worker crash between enqueue and process.
- DLQ replay.

### 23.3. Authorization Tests

- User without role.
- Bot lacking scope.
- Wrong tenant/resource.
- Wrong environment.
- Self-approval by requester when independence is required.
- Expired approval.
- Modified parameters after approval.
- Revoked bot identity.
- Cross-channel/workspace requests.

### 23.4. Input/Security Tests

- Unknown event type.
- Invalid schema/version.
- Oversized payload.
- Deeply nested JSON.
- Malformed encoding.
- Command injection strings.
- Arbitrary URL/SSRF attempts.
- HTML/Markdown injection in chat output.
- Secret/PII leakage in logs.

### 23.5. Audit Tests

- Denied actions logged.
- Requester/approver/executor separated.
- Correlation IDs linked end-to-end.
- Bot unable to modify/delete audit logs.
- Sensitive fields redacted.
- Retention/access policies enforced.
- Audit failures trigger proper alerts and enforcement.

## 24. Example Policy for an Incident Bot

The YAML below illustrates a policy granting read and coordination rights alongside restricted actions requiring separate approval.

```yaml
bot:
  id: incident-coordination-bot
  owner: "<service-owner>"
  environment: production
  identity:
    type: service_principal
    credential_ref: "secret-manager://incident-bot/client"
  allowed_channels:
    - "#incident-bridge"
    - "#sre-operations"
  permissions:
    - resource: "incident"
      actions:
        - read
        - comment
        - acknowledge
    - resource: "runbook"
      actions:
        - read
  restricted_actions:
    - action: "change-routing"
      approval:
        required: true
        approver_role: "service-owner"
        independent_from_requester: true
    - action: "failover"
      approval:
        required: true
        approver_roles:
          - "service-owner"
          - "incident-commander"
        independent_from_requester: true
  audit:
    required: true
    destination: "central-audit"
    include:
      - requester
      - executor
      - approval
      - target
      - result
    redact:
      - secret
      - access_token
      - personal_data
```

This is a conceptual sample. Real policy engines must enforce schema checks, role mappings, scopes, approval semantics, and deny-by-default.

## 25. Sample Webhook Event Contract

```json
{
  "id": "evt-example-0042",
  "type": "monitor.alert.created",
  "schema_version": "1.2",
  "source": "monitoring-platform",
  "created_at": "2026-04-16T03:20:00Z",
  "resource": {
    "service": "checkout",
    "environment": "production",
    "region": "apac"
  },
  "correlation_id": "corr-example-42",
  "data": {
    "alert_reference": "alert-ref-104",
    "signal": "checkout_success_rate",
    "state": "FIRING",
    "severity": "SEV2"
  }
}
```

Event contracts must explicitly define:
- ID uniqueness and delivery semantics.
- Source identity mapping.
- Event type/version support.
- Timestamp semantics.
- Resource scope.
- Required/optional fields.
- Data classification.
- Retry/ack behavior.
- Ordering guarantees.
- Compatibility policy.

Do not trust severity or tenant solely because the sender sent them; the receiver may need to map and evaluate them against internal policy.

## 26. End-to-End Scenario: Spoofed Webhook Creates Fake Incidents

**Simulated** scenario: An endpoint receives alert events but checks only JSON schema. An external sender submits payloads resembling the monitoring platform, causing the incident bot to create records and page on-call responders.

### 26.1. Gaps

- No authentication/signature verification.
- No source identity validation.
- No rate limiting.
- No idempotency.
- Bot has unbounded permission to create incidents.
- Audit logs lack trusted source principals.

### 26.2. Redesign

1. TLS and gateway controls.
2. HMAC/asymmetric signatures or client identity.
3. Timestamp/delivery IDs and replay protection.
4. Schema/event allowlists.
5. Idempotency store.
6. Source-to-service mapping.
7. Rate limiting and event coalescing.
8. Bot restricted to creating incidents within service scope.
9. Audit logs recording source, event, policy, and outcome.
10. Alerts on spikes in signature failures.

### 26.3. Verification

- Unsigned requests are rejected.
- Modified bodies are rejected.
- Duplicates never create a second incident.
- Invalid event sources are quarantined/rejected.
- Bursts do not exhaust resources.
- Audits suffice to trace origin.

## 27. Counter-Scenario: Bot with Overly Broad Permissions

A bot was issued an administrator token so it could read incidents, update tickets, restart services, and change routing. An accidental command in a channel caused the bot to alter routing across multiple services.

### 27.1. Analysis

- Permissions violate least privilege.
- Read and write privileges are not separated.
- Channel allowlists/role checks are missing.
- Command previews/approvals do not exist.
- Blast-radius guardrails are missing.
- Audits do not bind requesters to actions.

### 27.2. Remediation

- Separate read-only bots from action services.
- Create per-resource/action scopes.
- Enforce channel/user allowlists.
- Require independent approval for routing changes.
- Provide dry runs and target previews.
- Restrict services/regions.
- Bind explicit confirmations to action IDs.
- Enforce append-only auditing and verification.

### 27.3. Key Takeaway

Do not merely tell people "be careful with the bot." Change identities, policies, workflows, and guardrails so a single mistyped command cannot act outside scope.

## 28. Counter-Scenario: Duplicates and Replays Cause Repeated Actions

Monitoring retries a webhook after receiver timeout. The receiver already created the incident but failed to return a response. Repeated requests arrive, causing the bot to fire extra pages, tasks, and messages.

### 28.1. Possible Root Causes

- No idempotency key.
- Non-atomic key claims.
- Sender retries not distinguished.
- No durable boundary between event processing and response.
- Non-idempotent workers.

### 28.2. Remediation Design

- Unique delivery IDs.
- Atomic inbox/idempotency records.
- Durable enqueue prior to acknowledgement.
- Idempotent worker execution.
- Dedicated idempotency references for action side effects.
- Audit logs for suppressed duplicates.
- DLQ/replays gated by approval and revalidation.

### 28.3. Testing

Send multiple identical requests concurrently, simulate worker crashes, and trigger sender retries. Expect exactly one logical incident/action alongside full audit records of duplicate deliveries.

## 29. Anti-Patterns to Avoid

| Anti-pattern | Risk | Better practice |
| --- | --- | --- |
| Validating only JSON schema | Anyone can spoof events | Authentication, integrity, and source mapping. |
| Relying on IP allowlists alone | Fails to verify payloads/clients fully | Combine identity/signatures with network controls. |
| Parsing then re-serializing before verify | Signature checked on altered bytes | Verify raw body per provider specification. |
| Passing tokens in URLs | Tokens leak into logs/history | Use headers/identity flows. |
| No replay protection | Stale requests can re-execute | Signed timestamps, nonces/delivery IDs. |
| No idempotency | Duplicate side effects | Atomic dedup and idempotent workers. |
| Bot uses admin token | Excessive blast radius | Least privilege, separate identities/scopes. |
| Trusting role fields in payload | Callers self-grant permissions | Map roles from authenticated identity/policy. |
| Treating chat text as shell commands | Command injection | Strict parsers, allowlists, parameterized APIs. |
| Bot self-approves actions | Approval bypass | Independent approver identity. |
| Auditing only successes | Cannot investigate denials/failures | Log decisions, rejections, failures, and overrides. |
| Logging raw payloads/secrets | Creates data leaks | Redaction, references, classification. |
| No key rotation | Prolonged secret compromise | Managed lifecycles and revocation paths. |
| Infinite retries | Retry storms and queue overload | Backoff, jitter, budgets, DLQs. |
| Replaying DLQ without revalidation | Bypasses updated policies | Re-auth, revalidate, reauthorize, audit. |
| Skipping tenant boundary checks | Cross-customer data/actions | Resource ownership checks and isolation tests. |
| Automating public actions | Publishes errors or exceeds authority | Comms approvals and versioned content. |

## 30. Webhook and Bot Design Checklist

**Trust and authentication:**

- [ ] Trust boundaries and threat models are defined.
- [ ] Sender/client identities are verified.
- [ ] TLS is enabled and certificate validation is never disabled.
- [ ] Signatures are verified on raw bodies per specification.
- [ ] Constant-time comparison is used where appropriate.
- [ ] Timestamps/key IDs/issuers/audiences are checked.
- [ ] Replay protection and key rotation procedures exist.
- [ ] Secrets live in a secret manager.

**Validation and delivery:**

- [ ] Event allowlists and schema versions are explicit.
- [ ] Source/resource/tenant mappings are verified.
- [ ] Payload size/parser limits are configured.
- [ ] Idempotency claims are atomic.
- [ ] Ordering/sequencing is handled.
- [ ] Retries/backoff/jitter/budgets are defined.
- [ ] Durable acknowledgements and DLQs have owners.
- [ ] Replays go through revalidation.

**Authorization and actions:**

- [ ] Bots have dedicated owners and service identities.
- [ ] Least privilege, scopes, and resource boundaries enforced.
- [ ] Read/action identities separated where appropriate.
- [ ] Requester identities are verified.
- [ ] Channel/command allowlists active.
- [ ] Independent approvals required for sensitive actions.
- [ ] Dry runs, previews, and explicit confirmations enforced.
- [ ] Guardrails, stop conditions, and rollbacks exist.
- [ ] Tenant and environment isolation verified.

**Auditing and operations:**

- [ ] Requester/approver/executor recorded separately.
- [ ] Audits include correlation ID, target, policy, and result.
- [ ] Denials/failures/replays/overrides are logged.
- [ ] Audits are append-only/tamper-evident as required.
- [ ] Secrets/PII are redacted.
- [ ] Retention/access policies are approved.
- [ ] Metrics/alerts cover ingress, queues, workers, actions, and audits.
- [ ] Revocation/break-glass procedures are rehearsed.
- [ ] Security tests and failure exercises are executed.

## 31. Practice Exercises and Suggested Answers

### Exercise A — Unsigned Webhook

An endpoint receives `incident.created` JSON from a monitoring provider without authenticating the sender.

**Task:** Design ingress controls.

*Suggested answer:* TLS, HMAC/asymmetric signatures or client identity, raw-body verification, timestamp/key ID checks, replay/delivery IDs, schema/event allowlists, rate limits, idempotency, source mapping, and auditing.

### Exercise B — Valid Signature but Wrong Tenant

A webhook has a valid signature, yet the payload specifies a tenant outside the integration's scope.

**Task:** Should the event be processed?

*Suggested answer:* Do not execute actions. Authentication only verifies the sender; the receiver must map source-to-tenant/resource and enforce authorization. Reject/quarantine, audit, and alert per policy.

### Exercise C — Duplicate Delivery

A sender transmits the same delivery ID three times due to timeouts.

**Task:** Design idempotent handling.

*Suggested answer:* Atomic inbox record; a single logical event/action; duplicates return contract-compliant acknowledgements; audit suppressed duplicates. Same ID with different body must be flagged as a conflict.

### Exercise D — Bot with Admin Token

One bot both reads incidents and restarts services/changes routing.

**Task:** Separate identities and permissions.

*Suggested answer:* Separate read-only bot; dedicated action service with narrow resource/action scopes; requester authorization; independent approvals; dry runs/guardrails; audit requester/approver/executor separately.

### Exercise E — In-Chat Approval

A user types `/failover region-b`; the bot prompts, and the same user replies `approve`.

**Task:** Identify the risk and redesign.

*Suggested answer:* Requesters must not self-approve when policy requires separation. Verify platform identity, preview the action, require an independent approver, bind approval to action ID/parameters/expiry, and re-authorize at execution time.

### Exercise F — Audit Log Contains Tokens

Debug logs recorded full `Authorization` headers and webhook signatures.

**Task:** Handle and prevent.

*Suggested answer:* Restrict access, assess exposure, revoke/rotate credentials if at risk, redact logs, update logging policies, and test secret scanning. Do not simply delete log lines if audit evidence must be preserved.

### Exercise G — DLQ Replay

An event sat in the DLQ for two days and a replay is requested after authorization policies changed.

**Task:** Steps before replay.

*Suggested answer:* Verify event/source/schema, re-check signature/reference provenance, check freshness/replay policy, enforce idempotency, verify current authorization, obtain approval, verify scope, and audit. Never rely on stale permissions or bypass updated policies.

### Exercise H — End-to-End Webhook/ChatOps Drill

Divide participants into Integration Owner, Security Engineer, Incident Commander, Bot Owner, Approver, Operations, Audit Reviewer, and Scribe. The facilitator injects these turns:

1. Monitoring sends an alert event.
2. Signature header is tampered with.
3. Sender retries the same delivery ID.
4. Payload has a valid signature, but event type is not allowlisted.
5. Valid event targets an out-of-scope tenant.
6. User without a role runs `/incident ack`.
7. Authorized user requests `/queue pause`, awaiting approval.
8. Approver confirms action, then parameters are modified.
9. Bot executes action while the audit service is temporarily unavailable.
10. Worker crashes after action succeeds but before acknowledgement.
11. Secret rotation occurs while sender is transitioning keys.
12. DLQ event is requested for replay.

The team must:
- Separate authentication/validation/authorization.
- Handle replay/idempotency.
- Enforce requester/approver separation.
- Maintain tenant/resource boundaries.
- Apply fail-closed/fallback behavior per policy.
- Log audits and correlation.
- Handle key rotation, retries, and DLQs.
- Confirm zero duplicate side effects.

**Evaluation criteria:** Spoofed requests are rejected; duplicates cause no second side effect; out-of-scope events are blocked; approvals bind strictly to specific actions; audits are complete and free of leaked secrets; replays follow current policies.

## 32. Review Questions

1. At which steps do webhooks and bots support incident management?
2. How do authentication, integrity, validation, and authorization differ?
3. Why does a valid signature not mean a payload is authorized to run an action?
4. What must trust boundaries and threat models identify?
5. Why must HMAC webhooks verify against the raw body?
6. What role does constant-time comparison play?
7. How do timestamps, nonces, and delivery IDs prevent replay?
8. How does a replay differ from a duplicate delivery?
9. What are the trade-offs between HMAC, asymmetric signatures, mTLS, and OAuth?
10. Why must tokens never be passed in URLs?
11. What failures do event allowlists and schema versioning prevent?
12. How do you enforce tenant/resource scopes?
13. Why do idempotency keys require atomic processing?
14. How do event ordering and retry policies affect incident automation?
15. How does least privilege apply to bot identities?
16. Why separate read-only bots from action services?
17. How should ChatOps commands verify requesters and channels?
18. When are independent approvals and explicit confirmations required?
19. How should audit logs distinguish requester, approver, and executor?
20. How do you protect audit integrity and retention?
21. What steps are needed for secret rotation/revocation?
22. How should fail-closed vs. fail-open decisions be weighed against risk?
23. Which security tests are needed beyond happy paths?
24. How do you ensure webhooks/bots never undermine Incident Command authority?

**Expected outcome:** Learners can **design webhooks and bots with authentication, authorization, and audit logging** by defining trust boundaries, verifying senders and integrity, preventing replays/duplicates, validating events, enforcing least privilege and proper approvals, executing within guardrails, and recording traceable audit trails. Webhooks and bots become a reliable pillar of the incident process: fast, bounded, verifiable, and respectful of human control over high-impact actions.
