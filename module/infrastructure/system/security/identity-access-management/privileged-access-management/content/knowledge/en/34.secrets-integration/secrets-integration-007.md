# Credential broker integration

## 1. What problem does a credential broker solve in PAM?

An application needs to access a database, a pipeline needs to deploy to infrastructure, or an operations tool needs to open an administrative session. If each party holds its own long-lived privileged account, the organization faces multiple simultaneous problems: copied secrets, privileges persisting longer than needed, difficulty identifying actual users, and difficulty revoking access during incidents.

A **credential broker** is an intermediary component that accepts access requests, verifies identity and policy, and coordinates with a secrets management system or target system to provide appropriate access. In PAM, a broker must bind credential usage to a principal, a purpose, a privilege scope, and a traceable lifecycle.

For example, the `payment-migration` pipeline needs to update the `payment_app` schema for two minutes. Instead of reading a shared DBA password from an environment variable, the pipeline proves its workload identity and requests the `payment-schema-migrator` access profile. The broker issues an account or session scoped only to that schema, for the duration permitted by policy.

A broker does not automatically make broad privileges safe. If the database role still has full administrative rights, issuing that role via an API retains the same level of risk. It must be combined with account inventory, least privilege, JIT, operation scoping where the target supports it, monitoring, and audit evidence.

### 1.1. Distinguishing components

| Component | Primary responsibility | What not to assume |
| --- | --- | --- |
| Vault or secret store | Stores, protects, and dispenses secrets per configured mechanisms | Reading a secret from a vault does not equate to business approval or short-lived privilege |
| Credential broker | Validates requests, maps identities to access profiles, orchestrates issuance and revocation | Not every broker creates dynamic accounts or terminates already-open sessions |
| Target system | Enforces real permissions on accounts, tokens, or sessions | The broker marking expiration does not prove target permissions are disabled |
| Session proxy | Mediates connections, can keep credentials out of apps and control sessions | The proxy still needs policies, credential management, and identity verification |
| Approval or workflow service | Records approval decisions by person, task, and scope | A ticket ID submitted by a client is not proof of approval |

These responsibilities may reside in one product or multiple services. When integrating, determine who owns each step rather than relying on product names.

## 2. Choosing an access provisioning model

A broker can integrate in several ways. The choice depends on target system capabilities and how much the application can change.

| Model | How it works | Benefits | Controls needed |
| --- | --- | --- | --- |
| Dynamic credential issuance | Creates a dedicated account, token, or credential for the request | Easy to bind permissions to specific workloads and lifecycles | Creation, expiration, revocation, and cleanup on target must genuinely work |
| Managed static credential distribution | Broker fetches an existing credential from vault to provide to authorized clients | Fits legacy systems lacking ephemeral identity support | Secrets can still be copied; distribution duration does not expire the secret itself |
| Proxied access | Client connects to proxy; proxy uses credential to connect to target | Reduces direct holding of target credentials by applications | Must control connection paths, proxy permissions, and session termination mechanisms |

With shared static credentials, do not promise that revoking one lease will block only one client. If multiple clients know the same password, invalidating copies usually requires changing the password at the target and handling dependent consumers. With dedicated dynamic credentials, impact is better isolated, yet account and session disabling capabilities must still be verified.

With proxied access, prevent bypass paths if the goal is forcing all privileged access through the proxy. Putting a proxy on a diagram while still allowing the same account to log in directly leaves a control gap.

## 3. Architecture and trust boundaries

A baseline design consists of workload, broker, policy decision point, vault or credential issuer, target system, and audit store.

```mermaid
sequenceDiagram
    participant W as Workload
    participant B as Credential broker
    participant P as Policy / Approval
    participant V as Vault / Credential issuer
    participant T as Target system
    participant A as Audit
    W->>B: Prove identity + request access profile
    B->>B: Verify identity, audience, validity
    B->>P: Check principal, resource, action, duration
    P-->>B: Allow or deny + constraints
    alt Allowed
        B->>V: Request issuance within approved scope
        V->>T: Create / configure credential if needed
        T-->>V: Target outcome
        V-->>B: Credential or session info + lifecycle
        B->>A: Grant event, without secrets
        B-->>W: Access channel + lease / expiry
        W->>T: Use per chosen model
        W->>B: Return lease upon completion
        B->>V: Revoke per integration capability
        V->>T: Disable privilege / credential
        B->>A: Verified or pending revocation outcome
    else Denied
        B->>A: Standardized denial reason
        B-->>W: No credential issued
    end
```

The diagram uses direct credential issuance for illustration. With a proxy, the workload connects through the proxy instead of receiving target credentials itself; authentication, policy decisions, and lifecycle management steps still must be defined clearly.

### 3.1. Workload identity

The broker must verify evidence from a trusted identity mechanism, such as workload certificates or tokens signed by a registered identity provider. Exact checks depend on the mechanism, but usually must validate issuer, subject, intended audience, and validity window.

Do not treat the following data as independent proof of identity:

- Self-set `X-Workload-Name` headers from the application.
- Repository names or pipeline names inside the request body.
- Internal IP addresses without appropriate supplementary authentication.
- Unverified ticket IDs unchecked against the approval source.

Client-sent attributes can help describe a request, but must never replace verified identity. For pipelines, distinguish trusted environments from jobs running off unauthorized code or branches ineligible for production rights.

### 3.2. Broker identity

Clients must also verify the broker over a suitably secured channel, including certificate and service-name verification when using TLS. If an application accepts an imposter broker, workload proofs or returned credentials can be stolen or swapped.

The technical identity of the broker or connector on the target must also have minimal scope. If its job is only granting roles for one schema, do not default to system-wide administrative rights. Separate credential issuance, secret reading, policy modification, and audit reading permissions where needed to limit the impact of a single compromised component.

### 3.3. Avoiding turning the broker into a confused deputy

A broker typically holds higher privileges than workloads. Risk arises when a workload can induce the broker to use those privileges to fetch arbitrary secrets or grant access to out-of-scope resources.

Therefore, clients should request a pre-registered access profile rather than passing arbitrary vault paths, user-creation statements, SQL grant strings, or arbitrary target addresses. The broker maps the access profile to internal configuration and validates it against the verified identity.

For example, workload `payment-migration` may request `payment-schema-migrator`, but cannot alter a `database` field to another database and receive the same access. Every combination of workload, environment, resource, and access profile must be explicitly evaluated.

## 4. Designing the integration contract

The contract must tell the client what it is requesting, what permissions it received, until when they remain valid, and how to handle errors. Never leave the client guessing from field names or HTTP success codes.

### 4.1. Access grant request

The example below is an illustrative contract, not a specific product API. Authentication proof travels via the chosen mechanism, outside the business JSON, and is never logged.

```json
{
  "resourceRef": "db/payment-prod",
  "accessProfile": "payment-schema-migrator",
  "requestedTtlSeconds": 300,
  "purpose": "Apply approved schema migration",
  "changeRef": "CHG-DEMO-204",
  "requestId": "migration-run-482-attempt-1"
}
```

Field meanings:

- `resourceRef`: logical identifier mapped to a registered target, not an arbitrary connection string.
- `accessProfile`: pre-defined privilege scope; the broker checks whether the workload may request this profile.
- `requestedTtlSeconds`: client preference, subject to policy limits and target system capabilities.
- `purpose`: operational context; does not grant privileges on its own.
- `changeRef`: reference for the broker to verify approval decisions when policy requires it.
- `requestId`: aids correlation and duplicate request handling; must be bound to the principal and request contents.

The broker must not silently substitute a denied profile with a broader profile. If it must normalize TTL or select another permitted delivery mode, the response must reflect the actual outcome.

### 4.2. Response and lifecycle metadata

Response metadata might include:

```json
{
  "leaseId": "lease-demo-9031",
  "resourceRef": "db/payment-prod",
  "accessProfile": "payment-schema-migrator",
  "deliveryMode": "DIRECT_DYNAMIC",
  "issuedAt": "2026-01-01T10:00:00Z",
  "credentialExpiresAt": "2026-01-01T10:05:00Z",
  "renewable": false,
  "policyVersion": "payment-access-v17",
  "correlationId": "corr-demo-6502"
}
```

Secret material or session-setup details must travel over the defined delivery channel; never put them into audit metadata, URLs, telemetry, or error messages. The example shows metadata only, not the complete credential-delivery response.

The contract must distinguish at least three milestones:

1. **Lifetime of workload identity evidence:** used to authenticate requests to the broker.
2. **Broker-managed lease duration:** used to track and coordinate the grant lifecycle.
3. **Credential or privilege validity at the target system:** determines actual access capability.

These three durations are not necessarily equal. The broker marking a lease expired cannot by itself expire a static password. An expiring new token or credential may also fail to end an already-authenticated session; check the target's session mechanics.

`leaseId` is a lifecycle control identifier and should not implicitly act as a secret allowing anyone to revoke or renew. Every lease operation must still verify identity and permissions against that lease. Custom interfaces should not treat a lease ID like a bearer credential.

### 4.3. Illustrative policy

```yaml
# Conceptual configuration, not a product schema.
binding:
  verifiedWorkload: payment-migration
  environment: production
  resourceRef: db/payment-prod
  accessProfile: payment-schema-migrator
  maxTtlSeconds: 300
  renewable: false
  approvalRequired: true
  allowedDeliveryModes:
    - DIRECT_DYNAMIC
  onDependencyUnavailable: DENY_NEW_GRANTS
```

The actual role in the database must be configured and verified separately. A role named with `migrator` does not guarantee it has rights solely inside the required schema. The profile must also record owner, approvers, usage conditions, and revocation procedure.

## 5. Integrating into application or job lifecycles

Applications should request access near the time of use, retain credentials briefly, and return leases upon completion. Do not request them at image build time and bake them into artifacts for deployment use.

### 5.1. Execution flow

```text
1. Obtain workload identity proof from registered bootstrap mechanism.
2. Send access profile request to broker over verified channel.
3. Validate grant response: target, profile, delivery mode, actual duration.
4. Open connection or session using newly granted privilege.
5. Perform only authorized work.
6. Close connection / session per application mechanism.
7. Request lease return in cleanup block.
8. If lease return fails, emit secret-free event for reconciliation handling.
```

The application's cleanup block is only one layer of defense. Processes can be killed or machines can lose connectivity before step 7, so the broker needs expiration and reconciliation mechanisms independent of active client lease returns.

### 5.2. Do not copy secrets into longer-lived locations

Clients must not place credentials into command lines, build logs, committed config files, images, artifacts, crash reports, or traces. If integration demands temp files, restrict read permissions, storage paths, retention, and environment-appropriate cleanup. Using memory also does not eliminate all leak vectors; debug dumps and telemetry libraries must still be controlled.

Environment variables may suit some legacy tools yet should not be the default delivery location for all workloads. Evaluate exposure via debug tools, child processes, orchestrator configs, and error reports. Choose integration mechanisms based on the real behavior of the secret-receiving application.

### 5.3. Connection pools and short-lived credentials

Connection pools create two distinct situations:

- New connections may fail to open after credential validity ends.
- Old connections may keep persisting if the target system does not re-authenticate or terminate sessions upon credential revocation.

Applications must know when to stop opening new connections, when to swap credentials, and when to drain or close old pools. Do not reuse a long-lived pool with changed credentials without knowing how the driver behaves.

For short jobs like migrations, issuing once and closing all connections afterward is typically easier to govern than prolonged renewals. For continuous services, design credential handoff, in-flight connection handling, and safe fallback to steady state if credential replacement fails.

## 6. Leases, renewal, revocation, and rotation

### 6.1. Renewal is a new policy authorization decision

Renewal must not be a way to keep a privilege alive indefinitely. The broker must re-verify identity or authenticated session per design, verify the privilege remains allowed, and enforce cumulative duration caps when appropriate.

If the original request was approved for a maintenance window, renewal must not extend privileges past that window. Clients must handle denied renewals by ceasing new work and exiting cleanly, rather than requesting a broader backup account.

### 6.2. Revocation must be tracked through to the target system

A revocation flow may include these states:

```text
ACTIVE → REVOCATION_REQUESTED → TARGET_CONFIRMED → CLOSED
                              ↘ RETRY_PENDING
```

`REVOCATION_REQUESTED` means the request was accepted, not yet that access was blocked. If the connector cannot reach the database, the broker must retain failure evidence and continue processing per policy. Alerts for overdue revocations and accountable handlers are required.

`TARGET_CONFIRMED` also requires concrete definition: was the account locked, token invalidated, privilege removed, or session terminated? These outcomes are not equivalent. During incident response, disabling credentials may need to be paired with terminating active sessions.

### 6.3. Static credential rotation

Rotation is replacing a credential; revocation is removing the ability to use granted privileges. The two are related yet do not substitute for one another.

With shared static secrets, inventory dependent consumers before rotating, coordinate updates at the target and distribution points, and verify applications adopt the new version. Never mark rotation successful merely because the vault stored a new string while the target still accepts the old string.

If the system supports a two-credential transition window, bound the overlap window and verify the old credential truly loses validity after cutover. If only a single password exists, design the update sequence and recovery plan matching target capabilities, avoiding unplanned outages.

## 7. Handling errors without privilege escalation

| Scenario | Expected integration behavior | Evidence to retain |
| --- | --- | --- |
| Invalid identity | Reject before fetching or issuing credential | Reason code, correlation ID; do not log raw token |
| Unauthorized access profile | Reject; do not try a broader role | Verified principal, resource, policy version |
| Approval source unreachable | Handle per defined policy; do not assume approved | Dependency error and decision state |
| Target created account but client response lost | Query outcome or retry via anti-duplication mechanism | Request ID, lease ID, and provisioning outcome |
| Broker or vault unavailable | Bound retries; do not fall back to out-of-band old passwords | Error rate, latency, affected workload scope |
| Revocation failed | Keep incomplete state, controlled retries, and alerts | Timestamp, retry count, target outcome |
| Client died before returning lease | Expiration and reconciliation handle independently | Open lease, actual duration, cleanup outcome |

### 7.1. Retries and duplicate requests

A timeout does not prove the operation never happened. If the broker already created an account yet the client received no response, uncontrolled retries can create multiple accounts and leases for the same job.

Idempotency mechanisms must define retention windows, how keys bind to principals and request contents, and behavior when a key is reused with different contents. Never let a different client reuse `requestId` to retrieve an earlier request's credential. Nor should raw responses containing secrets be logged to serve retries.

Clients should use retry caps and appropriate backoff; avoid thousands of workloads requesting credentials simultaneously the instant a broker recovers. If provisioning failed partially, the system must detect and clean up orphaned resources rather than merely deleting broker-side records.

### 7.2. Caching and broker outage scenarios

Client-side secret caching increases lifetime and the number of places needing protection. If cached, bind entries to principal, resource, access profile, and actual validity; never serve one workload's credential to another workload. Never extend local TTLs to mask dependency failures.

Whether an already-granted privilege remains usable during a broker outage depends on the credential, target system, and policy. Explicitly document this behavior rather than calling everything "fail-closed" and assuming all open sessions were cut.

Emergency access, if allowed, needs a separate, authorized, audited break-glass workflow. An automatic code branch reading a fallback admin password when the broker errors is not a controlled recovery mechanism.

## 8. Audit, monitoring, and incident response

A useful grant record should answer: who requested, what was accessed, under which policy, for how long, with what outcome, and how access was revoked.

Fields should align consistently across broker, issuer, and target:

```text
eventType
eventTime
verifiedSubject
workload / environment
resourceRef
accessProfile
requestId / correlationId
leaseReference
policyVersion
approvalReference (if any)
decision / resultCode
grantedExpiry
revocationState
```

Do not log passwords, private keys, bearer tokens, connection strings containing secrets, or full request headers. Lease identifiers, target accounts, and approval references must also be classified and protected by sensitivity; if an identifier grants control over access, do not treat it as harmless metadata.

Monitoring should cover denied requests, provisioning errors per connector, overdue leases, revocation latency, orphaned accounts, and policy changes. API success counts alone do not prove PAM controls are working.

When a workload is compromised, identify that principal's leases, block further issuance or renewal, revoke granted access, and handle target-side sessions per integration capabilities. If the workload received shared static credentials, assess rotation and impacts on co-consumers rather than merely closing one lease in the broker's database.

The design must also stipulate durable audit persistence. For operations with strict audit requirements, event-logging failures must trigger predefined behavior, such as denying new grants or using an approved durable queue. Never silently drop audits to report success.

## 9. Integration example: database migration pipeline

### 9.1. Scope

A production pipeline is permitted to run migrations only in the `payment_app` schema. Typical jobs take two minutes; the illustrative policy allows up to five minutes with no renewal. The broker uses the pipeline's workload identity, not an admin password embedded in the repository.

Responsibilities are divided as follows:

- The application team defines required migration operations and closes connections when the job completes.
- The database owner configures and verifies the restricted role and target-side invalidation mechanism.
- The PAM team manages the broker, access profile mappings, lease lifecycles, and auditing.
- Approvers validate the exact change, environment, and time window per policy.

### 9.2. Normal flow

1. The pipeline obtains identity evidence from the job runner platform; evidence must match the receiving broker.
2. The broker verifies identity, environment, and eligibility to request `payment-schema-migrator`.
3. The broker checks the approval reference from the authoritative source, including permitted scope and time window.
4. The issuer creates a dedicated credential, applies the restricted database role, and returns the grant result.
5. The pipeline opens a connection, runs the migration, closes the connection, and requests lease return.
6. The broker tracks target-side invalidation, saves outcomes, and alerts if incomplete.

The five-minute TTL is an example value only. Choose based on job duration, target expiration/revocation capabilities, and operational requirements. If a migration may exceed that window, address it in workflow design before running; do not rely on ad-hoc privilege extensions mid-flight.

### 9.3. Verification checklist during integration deployment

| Scenario | Outcome to observe |
| --- | --- |
| Valid workload requests valid profile | Receives exact permitted privilege scope and duration |
| Different workload requests same profile | Denied; no unintended accounts or leases created |
| Pipeline swaps `resourceRef` to out-of-scope target | Denied before target-side provisioning |
| Evidence has wrong audience or expired | No credential issued |
| Ticket is for wrong environment or expired window | Cannot be used to grant production access |
| Credential used against out-of-scope schema | Target system rejects out-of-scope actions |
| Job dies right after receiving credential | Lease handled upon expiration; account does not persist indefinitely |
| Credential expires while session remains open | Session behavior documented per target mechanics; handled if termination is required |
| Target unreachable during revocation | Pending status and alerts retained; not reported as revoked |
| Grant response lost and client retries | No out-of-policy duplicate grants; no secret leaked via lookup mechanism |
| Broker unavailable | Does not fall back to backup admin account |
| Logs and traces collected | Events correlate without containing credentials |

These verifications belong to integration deployment, not a single successful API test call. They pinpoint where broker policies and actual target permissions may diverge.

## 10. Adoption roadmap for existing systems

You do not need to migrate all privileged accounts to a broker at once. Start with one workload that has a clear owner and a well-bounded task.

First, inventory active credentials, storage locations, target resources, dependent parties, and actual permissions. Then define minimal access profiles, bootstrap identities, and target-appropriate delivery methods. Select one small flow to integrate, including auditing, revocation, and error handling from the beginning.

During migration, avoid keeping old access paths open indefinitely. Once the new flow is verified, handle old credentials and known copies per plan, confirm dependent workloads remain healthy, and assign accountability for remaining accounts. If rollback is needed, the plan must specify which privileges are restored, duration, and usage evidence; never automatically restore shared administrative accounts without controls.

A complete credential broker integration must connect workload identity, authorization decisions, target system permissions, and revocation evidence. It is this linked chain that enables PAM to eliminate standing privilege and clarify accountability when accessing sensitive resources.
