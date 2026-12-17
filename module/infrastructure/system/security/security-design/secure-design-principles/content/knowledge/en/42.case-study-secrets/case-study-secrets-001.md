# Designing a Secret Boundary

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain a **secret boundary** as the boundary governing **who may know, hold, use, forward, copy, or modify** a secret, in both design and live runtime systems.
- Distinguish secrets, credentials, cryptographic keys, workload identities, delegated tokens, and sensitive business data; recognize differing permissions even when all require protection.
- Draw **trust boundaries** for flows from identity issuers to secret managers, services, workers, CI/CD, third parties, and observability systems.
- Design secret access according to **least privilege, secure defaults, defense in depth, and fail securely**, avoiding system-wide shared credentials merely for deployment convenience.
- Compare delivering secrets via environment variables, mounted files, agents/sidecars, and SDKs; identify risks of persistence, copying, logging, and overly broad access permissions.
- Address bootstrap identity, rotation, revocation, short-lived credentials, incident handling, and continuity without exposing secrets or granting implicit privileges.
- Design positive, negative, and fault-injection tests proving that workloads cannot read out-of-scope secrets, secrets do not traverse wrong channels, and sensitive actions do not run without authority.
- Document architectural decisions, residual risks, deployment evidence, and a safe migration plan for a multi-tenant SaaS system.

**Module context:** This lesson belongs to the *Case study secrets* chapter of the *Secure Design Principles* module. The module requires applying the principles of **least privilege, secure defaults, defense in depth, and fail-secure error handling**; identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment. Designing a secret boundary is how these principles are applied to **bearers of authority**: keys, tokens, passwords, and the capability to ask another system to act on one's behalf.

## 1. What Is a Secret Boundary?

### 1.1. A Secret Is Not Merely a String to Hide

In a software system, a **secret** is information that unauthorized parties must not know and that can typically be used to exercise or prove a right. Examples:

- API keys for calling payment or email providers.
- Database passwords and login credentials for administrative systems.
- Private keys for signing tokens or workload TLS certificates.
- Refresh tokens, access tokens, and webhook signing keys.
- Data encryption keys, key-encryption keys, or exportable key material.
- Recovery codes, bootstrap credentials, or secrets used during system configuration.

Not all sensitive data is a secret used for authentication: email addresses and invoices require privacy protection but should not be used as credentials. Conversely, a **public key** designed to be public is not a secret, even though its integrity and trusted source must still be controlled.

A **credential** is evidence allowing a principal to prove identity or authority. It may be a bearer-token secret, an asymmetric key pair, or a mechanism that does not require the application to read raw key material. **Workload identity** is the identity of a running component; a secret may be the means to prove that identity, but the two concepts are not identical.

### 1.2. Boundaries Are Defined by Permissions, Not Just Network Paths

A secret boundary must answer:

1. **Who owns it?** Which team or system has authority to create, approve, and revoke it?
2. **Who can issue it?** Which trusted identity provider, secret manager, KMS, or signing service?
3. **Who can read/export it?** Which services, operators, jobs, and runtimes actually receive the secret?
4. **Who may use it?** Which callers are permitted to sign, decrypt, authenticate, or call APIs with the credential?
5. **Where?** Which dev, staging, production, deployment region, tenant, process/container, or host?
6. **For how long?** Issuance time, TTL, expiration time, and revocation mechanism?
7. **Through which channels?** TLS, secret mount, SDK, process memory, queue, CI/CD, logs, or backups?
8. **What happens on failure?** Does the system deny, wait, use a bounded old copy, or fall back to a broad-privilege credential?

A diagram that merely draws “service → secret vault” without stating **which service account and which action on which secret** does not fully capture the boundary.

### 1.3. Two Special Boundary Types to Distinguish

- **Confidentiality boundary:** Who can see raw secret material? For example, a service uses a signing key inside an HSM without being able to export the key.
- **Authority boundary:** Who can request an action backed by a secret, even without seeing the raw key? For example, a service calling KMS `Sign` or `Decrypt`.

Even when a key is **non-exportable**, a workload authorized to call `Decrypt` on any ciphertext still has a large blast radius. Never equate “cannot read the private key” with “cannot abuse the private key.”

## 2. Case Study: Payments and Notifications SaaS

A multi-tenant e-commerce platform comprises:

- **API Gateway:** receives public requests, authenticates clients, and forwards requests to business services.
- **Order Service:** creates and reads orders and orchestrates payment steps.
- **Payment Adapter:** calls the payment provider using a scoped credential.
- **Notification Worker:** pulls invoice-sending jobs and uses an email provider credential.
- **Webhook Receiver:** verifies notifications from the payment provider using a secret or public key per the partner's protocol.
- **Secrets Manager / KMS:** stores secrets or performs controlled cryptographic operations.
- **CI/CD and operators:** build, deploy, configure, and troubleshoot incidents; do not need to read runtime credentials by default.

The legacy design uses a shared secret environment across multiple services:

```text
PAYMENT_API_KEY=<secret>
EMAIL_PROVIDER_KEY=<secret>
DB_ADMIN_PASSWORD=<secret>
WEBHOOK_SIGNING_SECRET=<secret>
JWT_SIGNING_PRIVATE_KEY=<secret>
```

The same set of variables is injected into containers for Order API, Payment Adapter, Notification Worker, and several experimental jobs. A debug job can print the entire environment on error. Deployment tooling shares cloud admin permissions to read every production secret.

**Problem:** even a service that does not need to send email can obtain the email sending key; a vulnerability in Order API can expose payment and database admin credentials; someone modifying a test pipeline can reach production secrets.

### 2.1. Pre-Refactor Diagram

```mermaid
flowchart LR
    U["User / Client"] --> G["Public Gateway"]
    G --> O["Order API"]
    O --> P["Payment Adapter"]
    O --> Q[("Notification Queue")]
    Q --> N["Notification Worker"]
    P --> V["Payment Provider"]
    N --> E["Email Provider"]
    D[("Shared ENV + Admin credential")] --> O
    D --> P
    D --> N
    C["Shared CI/CD runner"] --> D
    O --> L[("Debug logs / error tracker")]
    P --> L
    N --> L
```

A flaw in one component can spread across multiple systems because secrets are **shared beyond business need**. Network segmentation or internal TLS cannot fix the problem if secrets already sit in the memory/environment of services that do not need them.

### 2.2. Target Architecture Goals

- Order Service **does not see** payment provider secrets, email secrets, or webhook signing keys.
- Payment Adapter has its own identity and may only use payment credentials for the right environment and required actions.
- Notification Worker receives only permission to send approved notifications, with no permission to create payment transactions.
- Webhook Receiver has permission only to verify events, not automatically administrative permissions on the payment provider.
- CI/CD deploys identities, policies, and secret references through an authorized workflow, **without needing to print or decrypt runtime secrets**.
- There are no paths copying credentials through queues, logs, tracing, crash reports, artifacts, or support tickets.
- When a secret is exposed, it can be rotated or revoked **for the affected scope alone** instead of changing every secret across the platform.

## 3. Inventory: Identifying Secrets, Owners, and Impact

### 3.1. Why Inventory Comes First

“Using a secret manager” does not secure a system if you do not know:

- Which secrets exist and who created them?
- Which services **actually use them**, and which only receive them for convenience?
- Which source code, build history, deployment configs, process environments, logs, backups, and third-party systems hold the secrets?
- Which actions on which resources does a credential grant?
- If a credential is stolen, what can an attacker do before revocation?

**A secret inventory must not contain actual secret values.** Store only aliases/references, classification, owners, and safe metadata.

### 3.2. Illustrative Inventory Table

| Secret / capability | Owner | Workload that needs it | Effective permissions to restrict | Should not be granted to |
| --- | --- | --- | --- | --- |
| `payment-provider/charge` | Payments Team | `payment-adapter` | Create transactions within approved account and limits | Order API, Email Worker, CI runner |
| `payment-provider/refund` | Payments + Finance | Dedicated refund workflow | Refund under approval conditions | Regular payment creation worker |
| `email-provider/send` | Communications | `notification-worker` | Send approved templates/domains | Payment Adapter |
| `database/order-readwrite` | Data Platform | `order-api` | Read/write tables and tenants per task | CI build, public gateway |
| `webhook-verification` | Integrations | `webhook-receiver` | Verify provider signatures/events | Frontend, Notification Worker |
| `token-signing-key` | Identity Team | Signing service/KMS operation | Sign the right token types per policy | Any token-verifying service |
| `production/deployment-control` | Platform | Approved deploy pipeline | Deploy artifacts per environment | Unapproved build jobs |
| `recovery-key` | Security/DR owners | Controlled recovery procedure | Recovery only per procedure | Application runtime |

For each item, add: risk classification, rotation status, TTL, environment, dependencies, storage location, issuing source, revocation conditions, fallback plan, audit, and decision owner.

### 3.3. Classify by Impact, Not Just String Length

A 16-character token scoped solely to send 10 test emails has a different risk profile from a private key capable of signing JWTs for every user. A long database password that grants administrator privileges across all of production still creates a massive **blast radius**.

You can group secrets as:

- **Highly sensitive:** root CA keys, KMS master/admin authority, platform-wide identity signing keys.
- **Sensitive:** production payment credentials, database write credentials, private-data-scoped access tokens.
- **Restricted:** test credentials with very narrow scope/expiry and no access to real data.

Every tier still requires governance; categorization simply aligns technical controls, approvals, monitoring, and lifetimes proportionally.

## 4. Security Invariants of a Secret Boundary

Before choosing products or SDKs, write down what must always remain true:

| ID | Security invariant | Required evidence |
| --- | --- | --- |
| **INV-SEC-01** | Only verified identities authorized for the exact action/resource may retrieve or use a secret | Tests with valid/invalid workload credentials |
| **INV-SEC-02** | Production secrets are not granted to dev/staging or unauthorized build jobs | Environment separation tests, effective IAM permissions |
| **INV-SEC-03** | Order API cannot read payment/email secrets unnecessary for its task | Negative secret-read and container mount tests |
| **INV-SEC-04** | One tenant/partner cannot use a secret or capability reserved for another tenant/partner | Cross-tenant/partner tests |
| **INV-SEC-05** | Raw secrets never appear in images, source, logs, traces, queues, error reports, or out-of-scope responses | Canary/redaction tests and artifact inspection |
| **INV-SEC-06** | Missing permissions, expiration, issuance failure, or secret manager unavailability **never** leads to an admin fallback | Fault injection and side-effect tests |
| **INV-SEC-07** | Secret revocation/rotation bounds the window during which an old credential remains accepted per policy | Rotation/revocation rehearsal |
| **INV-SEC-08** | Secrets are protected at rest, in transit, and in use along the boundary; never relying on a single layer | Storage ACL, TLS/mTLS, runtime isolation |
| **INV-SEC-09** | Secret access or sensitive sign/decrypt operations produce audit records without secret values | Audit decision/outcome tests |
| **INV-SEC-10** | Mixed-version rollouts and rollbacks do not re-grant broad permissions that were removed | Contract/compatibility tests |

Invariants are only meaningful when their **scope** is defined. For example, INV-SEC-05 must cover logs from the application, proxies, agents, provider SDKs, and error monitoring, not merely one logging function inside Payment Adapter.

## 5. Draw Trust Boundaries and Data Flows Before Choosing a Vault

### 5.1. Illustrative Target Architecture

```mermaid
flowchart TD
    U["External client"] --> G["Gateway"]
    G --> O["Order Service: no payment key"]
    O --> P["Payment Adapter: dedicated identity"]
    O --> Q[("Queue: job reference")]
    Q --> N["Notification Worker: dedicated identity"]
    W["Webhook Receiver"] --> O
    V["Payment Provider"] --> W
    P --> V
    N --> E["Email Provider"]
    P --> S["Secrets Manager / Credential Broker"]
    N --> S
    W --> S
    S --> K["KMS / non-exportable key operations"]
    C["CI/CD: restricted deploy permissions"] --> O
    C --> P
    C --> N
    S --> A[("Protected audit")]
    P --> A
    N --> A
```

The diagram does not imply that every secret must pass through KMS in plaintext or that every provider supports dynamic credentials. It illustrates that **permission to retrieve or use** a secret is decided at a dedicated boundary, based on workload identity and policy.

### 5.2. Boundaries to Distinguish

1. **Internet → Gateway:** clients must never receive payment keys, database credentials, or internal signing keys.
2. **Order → Payment Adapter:** Order sends an authorized business request, **without forwarding provider credentials**.
3. **Workload → Secret Manager:** the workload proves its identity; the secret manager decides allowed actions and secret paths/scopes.
4. **Secret Manager → KMS/HSM:** the key service enforces policies separating use, manage, rotate, and export permissions where appropriate.
5. **Payment Adapter → Provider:** credentials travel only to approved providers over proper channels, never in URLs/queries/logs.
6. **API → Queue → Worker:** messages carry neither raw secrets nor self-asserted execution authority.
7. **CI/CD → Runtime:** build/deploy permission does not automatically imply permission to read all production credentials.
8. **Runtime → Observability:** audit/metrics receive required metadata, never raw secrets.
9. **Production → Dev/Test:** production data and credentials must not flow through unapproved debug or test paths.

### 5.3. Real Trust Boundaries Differ from Org Charts

“Team Payments owns Payment Service” does not mean every process in the payments namespace may read the payment key. A service account can be reused, a pod can mount multiple volumes, and an operator may have permission to exec into workloads.

Therefore, evaluate at the level of **identity, process/container, node, secret-store ACLs, network policies, and actual operational permissions**, not just team names or namespace names.

## 6. Threat Model: How Can a Secret Cross Its Boundary?

### 6.1. Attack Scenarios and Operational Mistakes

| Threat scenario | Wrong path the secret takes | Required control |
| --- | --- | --- |
| Order API exploited | Reads shared mounted env secrets | Do not grant/mount unneeded secrets; narrow identities |
| Untrusted CI job | Prints secrets in build logs or uploads artifacts | Keep production secrets out of builds; separate runner privileges |
| SSRF from a URL-handling service | Calls metadata/credential endpoint and obtains a broad token | Egress control, reduced credential scope, SSRF protection |
| Wildcard vault permissions | Workload reads any production path | Specific ACLs by identity, action, environment |
| Debug/exception logging | Raw token appears in stack trace/error tracker | Redaction at source and sink, canary tests |
| Secret placed into queue | Producers/consumers/DLQ/monitoring can read the token | Queue carries only job references, not credentials |
| Shared key across multiple tenants | Compromise of one tenant exposes another tenant's secret | Partition secrets/grants by tenant or capability |
| Unrotated cert/secret | Leaked credential remains valid indefinitely | TTL, rotation, revocation, and alerting |
| Admin fallback | Vault outage → uses hardcoded root password | Fail securely, never escalate privileges on dependency failure |
| Misconfigured host/sidecar mount | Other processes on the node/container can read the key | Runtime isolation, permissions, mount scope |
| Backup/debug snapshots | Secrets persist in files, memory dumps, or copies | Backup ACLs, encryption, retention, access reviews |
| Key issuer/CI control plane compromised | Attacker self-issues valid credentials | Separation of duties, attestation, auditing, issuance limits |

**The wider the boundary, the larger the blast radius.** A shared secret can turn an incident in a low-criticality worker into a platform-wide breach. Pay special attention to **valid principals that have been compromised**, not only completely anonymous callers.

### 6.2. Distinguish Secret Access from Capability Abuse

Suppose an attacker cannot read the raw payment credential but controls Order Service. If Payment Adapter accepts every `refund` request from Order without checking business authorization, the attacker can still abuse Payment Adapter as a **confused deputy**.

Therefore, two layers are required:

- **Secret boundary:** Order does not possess the payment credential; only Payment Adapter may use the capability.
- **Business authorization boundary:** Payment Adapter calls the provider only when the actor, action, order, tenant, amount, and approvals align.

Without the second layer, “keeping the key in a vault” only hides key material without limiting the actions an attacker can indirectly trigger.

## 7. Solving the Bootstrap Problem: Secret Zero

### 7.1. How Does a Workload Obtain Permission to Read Its First Secret?

If an application must send a static password to log into the secret manager, that password itself must be stored somewhere. This is the **bootstrap problem**, or *secret zero*.

A generally sound approach is **platform-issued workload identity**:

1. The scheduler/runtime verifies the workload using the chosen attestation/identity mechanism.
2. The workload receives short-lived identity proof from a trusted system.
3. The secret manager verifies the issuer, audience, lifetime, identity, and policy conditions.
4. The manager grants only the specific secret or permission to perform operations within the approved scope.
5. The system supports renewal/revocation and auditing.

```mermaid
sequenceDiagram
    participant R as Runtime / Identity Plane
    participant W as Payment Adapter
    participant S as Secrets Manager
    participant P as Payment Provider
    R->>W: Short-lived workload identity proof
    W->>S: Request capability with proof
    S->>S: Verify issuer, audience, workload, policy
    alt Allow matching secret and scope
        S-->>W: Scoped secret/credential or call permission
        W->>P: Business-validated request
    else Deny / Unverified
        S-->>W: Do not issue credential
        W->>W: Do not execute sensitive payment
    end
```

There is no single mandatory bootstrap mechanism. Platforms may use workload federation, service account identity, mTLS workload certificates, signed identity tokens, or equivalents. What matters is **never embedding static root credentials in images to solve bootstrap**.

### 7.2. What Must Be Verified on an Identity Proof

- **Issuer:** is it from a trusted source?
- **Audience:** was the proof issued for the appropriate secret manager/target?
- **Subject/workload:** does it match the exact service account, namespace, environment, and workload?
- **Validity:** is the token/certificate still valid under clock policy?
- **Binding/attestation:** could a caller reuse a proof from another workload?
- **Authorization:** which secrets and actions may this identity read, and are downstream issuance limits enforced?
- **Revocation:** if permission or workload control is lost, how long can the credential survive?

A validly signed token intended for a **different audience** must not be accepted automatically. An authenticated identity without a grant on a specific secret path must likewise be denied.

## 8. Least Privilege in Secrets Manager and KMS

### 8.1. Do Not Grant Wildcards When Only One Secret Is Needed

Example **vendor-neutral pseudocode** policy:

```yaml
workload: payment-adapter
environment: production
verified_identity: prod/payments/payment-adapter

secret_manager:
  allowed:
    - action: secret.read_current
      resource: production/payment-provider/charge
  denied:
    - action: secret.list_all
      resource: production/*
    - action: secret.manage_policy
      resource: "*"
    - action: secret.read_current
      resource: production/email-provider/send

kms:
  allowed:
    - action: key.decrypt
      resource: production/payments/provider-credential-envelope
  denied:
    - action: key.admin
      resource: "*"

network:
  egress:
    - destination: secrets-manager
    - destination: approved-payment-provider
    - destination: audit-collector

default: deny
```

This describes the target intent. Real policies depend on IAM/secret manager/KMS semantics; you must verify **effective permissions**, including role bindings, trust policies, overlapping policies, aliases, and resource conditions.

### 8.2. Separate Administrative Permissions from Usage Permissions

| Capability | Roles/components that may need it | Roles/components that normally do not |
| --- | --- | --- |
| Create secret or key | Approved provisioning workflow | API runtime |
| Modify secret policy | Security/platform owners per process | Notification Worker |
| Read payment credential | Scoped Payment Adapter | Order API, CI build |
| Call KMS `Sign` | Token signing service | Token verifier, analytics |
| Call KMS `Decrypt` | Service with approved decryption purpose | Any service merely sharing the same KMS |
| Rotate/revoke | Controlled privileged automation | Unprivileged user request |
| View metadata/audit | Authorized ops/audit personnel | Public callers |
| Export private key | Usually unnecessary with non-exportable keys | All application runtimes without justification |

A system can keep keys inside KMS/HSM so services only invoke cryptographic operations without receiving raw keys. Even so, `Sign` or `Decrypt` permissions must still constrain inputs, purpose, rate, context, and subjects because they represent **usage authority**, not merely read access.

### 8.3. Secret-Store Permissions Do Not Replace Service Authorization

Payment Adapter may hold permission to use the provider credential; it **must not** let every internal caller create transactions. Before using the capability:

- Verify the calling workload or delegated request.
- Check the business action: charge, refund, capture, or void.
- Verify tenant, resource, limits, and transaction state.
- Scope the provider credential as narrowly as the provider supports.
- Audit the actor and workload without printing credentials or card details.

## 9. Delivering Secrets to Runtime: Choosing the Right Mechanism

### 9.1. Environment Variables

**Pros:** easy to integrate with existing applications; supported by many SDKs.

**Risks:**

- May be inherited by child processes or exposed in debugging, snapshots, or crash reports depending on OS/tooling.
- When a secret changes, the application may need a reload or restart; it does not automatically adopt new values.
- If a whole pod/container receives a shared set of secrets, a compromised dependency or process can read multiple unnecessary credentials.
- Observability tools or config-dump mechanisms may accidentally log values.

It is inaccurate to say “environment variables are always insecure”; they can fit under specific controls. However, for sensitive secrets, evaluate **who can inspect process env, injection mechanics, rotation, and redaction**.

### 9.2. Permissioned Mounted Files

**Pros:** supports filesystem permissions and mount restrictions, avoids copying into environment variables; some agents can update files on rotation.

**Risks:**

- Multiple containers sharing a volume or overly broad file permissions.
- Application/SDK caching old credentials in memory even after the file updates.
- Secrets getting copied into backups or diagnostics.
- Symbolic links / atomic file replacement and reload timing must be handled properly.
- A compromised pod can read files granted to that pod, so mounting does not replace runtime isolation.

### 9.3. Direct SDK or Credential Broker

The service uses a verified workload identity to request secrets/credentials when needed, optionally caching briefly per policy.

**Pros:** avoids shipping static credentials at deploy time; enables scoped/TTL-bounded issuance and auditing of grants and usage.

**Risks:** the secret manager or identity service becomes a dependency; retries and caching can be misconfigured; SDKs may log requests or accidentally send tokens to unapproved targets. Constrain permissions, TTLs, fault tolerance, and caching scope.

### 9.4. KMS/HSM Operations with Non-Exportable Keys

For signing or encryption keys, prefer **never exporting the raw private key** when the platform supports it. Applications send authorized sign/decrypt requests and receive results.

**Note:** the capability can still be abused. If a signing service signs arbitrary JWT claims requested by a low-privilege workload, a non-exportable key still does not enforce business authorization.

### 9.5. Selection Table

| Option | Best suited when | What must be proven |
| --- | --- | --- |
| ENV injection | Legacy apps, container permissions controlled, rotation planned | No excess injection, no env/log printing, safe reload/restart |
| File mount | Workload can read restricted files, agent supports updates | Correct permissions, reload works, no volume/backup leakage |
| Secret manager SDK | Workload identity and suitable APIs exist | Correct identity/ACL, cache TTL, outage handling does not fail open |
| Broker/dynamic credential | Target systems support narrow/short-lived credentials | Scope, issuance, expiry, revocation, and observability |
| KMS/HSM operation | Application does not need raw keys | Usage permissions restricted and arbitrary calls disallowed |

**No single option always wins.** Pick the approach that minimizes exposure and abuse scope within your operational model.

## 10. Secret Boundaries in Multi-Tenant Systems

### 10.1. Isolate Secrets by Tenant, Provider, and Environment

Suppose the platform lets each tenant integrate its own email provider account. If Notification Worker receives a single `EMAIL_GLOBAL_KEY` authorized to send email for every tenant, a tenant-mapping bug could send via the wrong account.

Controls to consider:

- Associate secrets or capabilities with tenant/provider/account using authoritative data.
- Ensure workers process only jobs verified for actor, tenant, template, and provider account.
- Have the secret manager verify workload identity and **permitted request scope**; never let callers pick arbitrary secret paths using a self-declared `tenant_id`.
- Maintain a protected mapping from job/tenant to credential ref.
- Support per-tenant revocation/rotation without disrupting unrelated tenants unnecessarily.
- Audit provider account usage per tenant and workload without logging API keys.

### 10.2. Avoid Logical Tenant-Supplied Path Traversal

Anti-pattern pseudocode:

```typescript
// UNSAFE: client-supplied tenantId is concatenated into a secret path.
async function sendMail(request: HttpRequest) {
  const secretPath = "production/email/" + request.body.tenantId;
  const apiKey = await secrets.read(secretPath);
  return provider.send(apiKey, request.body.message);
}
```

Even if the secret path is well-formed, a caller can request another tenant's secret if the boundary does not verify the tenant's provenance. Better pattern:

```typescript
type VerifiedJob = {
  jobId: string;
  tenantId: string;
  providerAccountId: string;
  permittedTemplate: string;
};

async function sendApprovedMail(jobId: string, worker: VerifiedWorkload) {
  if (worker.identity !== "notification-worker-prod") {
    throw new ForbiddenError();
  }

  const job: VerifiedJob = await jobStore.loadAuthorizedJob(jobId);
  if (!job) throw new ForbiddenError();

  const account = await tenantAccounts.resolveApprovedAccount({
    tenantId: job.tenantId,
    providerAccountId: job.providerAccountId
  });

  const credential = await credentialBroker.getForApprovedAccount({
    workload: worker.identity,
    accountRef: account.credentialRef,
    action: "email:send"
  });

  return emailAdapter.sendApprovedTemplate({
    credential,
    template: job.permittedTemplate,
    jobId
  });
}
```

This is pseudocode; `loadAuthorizedJob`, `resolveApprovedAccount`, and `getForApprovedAccount` must be backed by authoritative data. Verify retry/idempotency, grant status, and cleanup so exceptions never leak credentials. Never let callers submit an arbitrary `credentialRef` and trust it as approved.

### 10.3. Separate Data Encryption Keys from Decryption Authority

A system can use envelope encryption: data keys encrypt data; KMS-managed keys protect data keys. Real designs must define the key hierarchy, encryption context, decrypt permissions, rotation, and backup strategy.

Even with **per-tenant keys**, a service authorized to decrypt every tenant still creates cross-tenant risk. Conversely, sharing one KMS key across tenants does not automatically break tenant isolation if policies, encryption context, and data access are properly designed. Evaluate **effective permissions and isolation models**, rather than merely counting keys.

## 11. Preventing Secrets from Leaking via Unintended Channels

### 11.1. Where Secrets Get Copied Unintentionally

Secrets can appear unexpectedly in:

- URL query strings, redirects, referrers, browser history, or access logs.
- HTTP headers or request bodies recorded by proxies, WAFs, or APMs.
- Exception messages, debug statements, stdout/stderr, crash dumps, or core dumps.
- Distributed trace attributes, baggage, metric labels, or analytics events.
- Message queues, dead-letter queues, or job payload snapshots.
- Container image layers, build caches, package artifacts, or source history.
- Ticketing/chat/email/support systems and screen shares during troubleshooting.
- Backups, database dumps, temporary files, and storage objects with improper ACLs.

**Even when data is TLS-protected in transit**, it can still be logged at either endpoint or at a proxy that sees plaintext after termination.

### 11.2. Data Minimization and Redaction

Principles:

1. Do not pass secrets if the recipient only needs the result of an action. For example, Order API asks Payment Adapter to charge, **without receiving the payment provider key**.
2. Do not pass secrets in queues when you can pass `job_id` and let the worker fetch a valid grant at execution time.
3. Log only audit metadata such as secret alias, workload identity, action, policy version, and outcome; never log secret values.
4. Restrict SDK/proxy logging, especially `Authorization` headers, cookies, raw bodies, and error payloads.
5. Consider canary token detection in test environments to verify no leaks hit critical sinks.
6. Filter at the **source** and at collectors/sinks as needed; do not rely on a downstream regex redactor catching every encoding or secret format.
7. Separate log/trace read permissions and retention periods according to data classification.

### 11.3. Logging a Decision Without Logging the Secret

```json
{
  "event": "secret.access.decision",
  "time": "2026-12-03T08:00:00Z",
  "workload": "payment-adapter",
  "environment": "production",
  "secret_ref": "payment-provider/charge",
  "action": "read_current",
  "policy_version": "v12",
  "decision": "allow",
  "outcome": "credential_delivered",
  "request_ref": "opaque_request_72"
}
```

This is synthetic data. For a service that only calls KMS `Sign`, an appropriate outcome is “operation accepted/completed” rather than “credential delivered.” Audit records must describe **the actual action taken** and enforce proper integrity and retention controls.

## 12. Runtime Isolation: Once a Secret Enters a Process, Who Can Read It?

### 12.1. A Workload Authorized to Read a Secret Forms a New Trust Boundary

Once a secret enters Payment Adapter's memory, an attacker achieving code execution in that process may use or extract secrets within the process's privileges. No “vault” can protect data already handed to a fully compromised process.

Therefore, constrain:

- The number of secrets granted to each process.
- The permissions of the workload identity on other resources.
- Root privileges, privilege escalation, host/secret volume mounts, runtime sockets, and node access paths.
- Unnecessary egress, especially to endpoints outside allowlists or metadata services.
- Operator debug/exec permissions and process memory/core dump read access.
- How long credentials stay in memory and the ability to force refresh/revocation.

### 12.2. Do Not Expose Secrets to Unneeded Dependencies

A library converting PDFs, processing images, or parsing user-uploaded files can be exploited. If it runs in the same process as payment secrets, it inherits the application's environment and privileges.

Mitigations depending on the threat model:

- Isolate untrusted input processing into a worker with its own identity **carrying no payment secrets**.
- Pass minimal data only; do not pass request contexts containing tokens or full config objects.
- Restrict the worker's network and filesystem access.
- Ensure only the service responsible for calling the provider receives the credential.
- Test the impact when a dependency fails or is compromised at each boundary.

**Running a container as non-root is good but insufficient** if the container still holds a cloud role able to read every production secret.

### 12.3. Token Exfiltration and SSRF

A service can be abused to hit metadata/credential endpoints via client-supplied URLs. If infrastructure tokens hold broad privileges, an attacker can borrow the workload's authority.

Defense in depth:

- Do not accept arbitrary URLs for functions that do not need them.
- If URL fetching is required, validate scheme, host, DNS resolution, redirects, and internal/metadata IP ranges appropriate to the design.
- Restrict egress and connections to the control plane.
- Use workload identities with least privilege; never give metadata credentials admin permissions.
- Never automatically attach Authorization headers or secrets to redirects or unapproved destinations.
- Write SSRF tests protecting the boundary without attempting harm against real systems.

Do not treat a single-point URL check as sufficient; DNS, redirects, and proxies can alter the effective destination.

## 13. Rotation and Revocation Are Part of Design, Not Just a Cron Job

### 13.1. Distinguish Rotate, Revoke, and Disable

- **Rotate:** issue a new credential/key and transition legitimate workloads to it.
- **Revoke:** render an old credential/grant no longer accepted per issuer/provider capabilities.
- **Disable:** temporarily suspend a credential or capability.
- **Expire:** certificate/token becomes invalid based on time.
- **Re-encrypt / rewrap:** update the protection layer on encrypted data when changing keys per the chosen scheme.
- **Recover:** restore legitimate access from backups/incident procedures.

Not every provider supports instant revocation, concurrent credentials, or short-lived tokens. Designs must state the **maximum acceptable revocation latency**, behavior of open sessions, and risk reduction during transition windows.

### 13.2. Controlled Rotation Workflow

```mermaid
flowchart TD
    A["Issue new credential/version"] --> B["Verify identity, scope, and permissions"]
    B --> C["Distribute reference/secret to authorized workloads"]
    C --> D["Test connectivity / permitted actions"]
    D --> E["Canary and shift traffic per plan"]
    E --> F["Assess sessions, caches, and jobs using old credential"]
    F --> G["Revoke/disable old version"]
    G --> H["Verify old authority no longer works"]
    H --> I["Audit + update inventory/runbook"]
```

When a provider supports **overlapping** two credentials, old and new versions can coexist briefly to avoid disruption. However, overlap temporarily increases the total number of valid credentials, so it must have clear scope and expiration.

When a provider allows only one active key, design the cutover timing, reload mechanism, retry handling, and operational plan. Never assume “zero-downtime rotation” is possible with every provider.

### 13.3. Common Rotation Blind Spots

- Processes caching credentials in memory and failing to re-read secret mounts.
- Connection pools or SDKs holding onto old token versions.
- Long-running workers, queued jobs, or tasks currently retrying.
- Already-issued certificates/tokens affected by changed trust policies or resource permissions.
- A deployment region that has not yet received the new secret version.
- Backups containing old secrets that could be restored.
- A webhook verifier accepting only one signing key while the provider transitions between two keys.
- Code rollbacks requiring an old secret that was already revoked.

Never keep old secrets permanently just “in case of rollback.” If the old release cannot operate safely with the new credential, plan to roll forward or pause affected functionality.

## 14. Failing Securely When the Secret Manager or Provider Fails

### 14.1. Permission Issuance Failures Must Not Create New Permissions

An anti-pattern:

```typescript
// UNSAFE: falls back to an admin credential when secrets manager fails.
async function getPaymentCredential() {
  try {
    return await secrets.get("production/payment/charge");
  } catch {
    return process.env.LEGACY_PLATFORM_ADMIN_KEY;
  }
}
```

This error path widens privileges at the exact moment policy or credential delivery is failing. It also prolongs reliance on high-privilege legacy credentials.

Intentional pattern:

```typescript
async function usePaymentCapability(
  verifiedWorkload: VerifiedWorkload,
  approvedRequest: AuthorizedPaymentRequest
) {
  const capability = await secretBroker.obtain({
    workload: verifiedWorkload,
    action: "payment:create",
    resource: "provider-account-approved"
  });

  if (!capability.valid || !capability.scopeAllows(approvedRequest)) {
    throw new AuthorizationNotGrantedError();
  }

  return paymentAdapter.createApprovedPayment({
    capability,
    request: approvedRequest
  });
}
```

This is pseudocode. On a secret manager timeout, `obtain` must never silently return a broad capability. The application may return a transient error, keep the job pending, or use a cached credential **that is still valid and within approved policy**. Never default to “use whatever is cached” when revocation may have occurred.

### 14.2. Failure Handling Matrix

| Failure | Reaction to avoid | Secure design behavior |
| --- | --- | --- |
| Unverifiable workload identity | Trusting `X-Service-Name` or token in request body | Deny secret/capability issuance |
| Secret path missing | Reading a shared admin secret instead | Do not execute; fail in a controlled manner |
| Secrets Manager timeout | Failing open and bypassing authorization | Wait/bounded retry; never escalate privileges |
| KMS `Decrypt` denied | Using a hardcoded root key | Do not decrypt; audit with accurate error code |
| Expired token | Treating expired tokens as valid | Refresh per policy or halt task |
| Unsynchronized rotation | Copying secrets to every service to “test” | Restore config; constrain transition scope |
| Provider credential revoked | Using an unapproved provider account | Pause action; only approved fallbacks |
| Mandatory audit fails to write | Continuing privileged ops without evidence | Follow policy: halt/wait or durable fallback audit |
| Credential found in logs | Only deleting the current log line | Isolate privileges, assess exposure, revoke/rotate, handle copies |
| Backup restore brings back old credential | Restoring broad permissions already removed | Reconcile policies/secrets; verify post-restore |

**Optimizing availability never means dropping controls.** Define safe degraded modes before incidents occur.

## 15. Secret Boundaries with Partners: Payments, Email, and Webhooks

### 15.1. Outbound Provider Tokens

Payment Adapter needs a token to call the payment provider. A solid design ensures:

- Credentials belong to a specific provider account with the narrowest scope the provider supports.
- Only Payment Adapter or approved workflows have permission to read/use them.
- Requests go to approved provider endpoints over TLS with matching egress policies.
- Tokens stay out of query strings; proxies/SDKs are prevented from logging Authorization headers or full requests.
- Rate limits, transaction caps, idempotency, and abuse alerts exist independently of key protection.
- Charge and refund use separate capabilities/approvals if supported by the provider and business logic.

**Secret custody** and **business authorization** protect different layers: keeping a token secret does not by itself stop a valid service from sending an unauthorized refund request.

### 15.2. Inbound Webhook Verification

Partners may sign payloads with a shared secret or private key and provide a public key for verification, depending on protocol. Determine:

- The exact verification secret/key source, environment, and provider account.
- Inputs and canonicalization required by the contract; do not mutate the payload before verification in a way that invalidates accuracy.
- Time bounds/event IDs and replay protection where supported by the protocol.
- Process only authenticated events valid for the business state; never treat an unverified JSON `payment_succeeded` field as truth.
- A secret used to **verify** must not implicitly grant **charge/refund** rights.
- Rotation may require accepting both old and new keys within a controlled window if the provider supports it.

Even when a public verification key is not confidential, **its source and integrity** must remain trusted. Never log raw webhook signing secrets when signature verification fails.

### 15.3. Token Signing Keys vs. Verification Keys

An identity service can keep its private signing key inside KMS/HSM while other APIs receive only the public key to verify. This shrinks the signing key's **confidentiality boundary**.

Verify:

- Only the signing service can invoke signing operations for the permitted token types.
- Critical claims, issuer, audience, scope, and TTL are validated before signing.
- Verifiers fetch public keys from trusted sources, avoiding trusting an attacker's key.
- Key rotation plans `kid`/versioning and controlled caching per protocol.
- When a signing key is suspected compromised, have a plan covering token invalidation/lifetimes and trust replacement.

Do not grant a verifier service read access to the private signing key merely because “it works with JWTs.”

## 16. CI/CD, Test Environments, and Administrative Privileges

### 16.1. Separate Build, Release, and Runtime

A typical pipeline:

```mermaid
flowchart LR
    S["Source / Build job"] --> A["Artifact registry"]
    A --> R["Approved release job"]
    R --> C["Runtime deployment config"]
    C --> W["Payment workload identity"]
    W --> M["Secrets Manager"]
    M --> K["KMS / credential store"]
    R -. "No raw payment key needed" .-> M
    S -. "No production secrets" .-> M
```

**Build** typically needs only source, dependencies, and artifact push rights. **Release** needs controlled deployment rights. **Runtime** needs permission to use secrets for a specific function.

If a CI build job can read all production secrets, code from untrusted dependencies or pull requests could execute inside an environment holding high-value credentials. Classify job/trigger trust, separate pipeline identities, and keep production secrets out of unnecessary build steps.

### 16.2. Secrets in Development and Testing

- Use **test/sandbox** credentials with scoped permissions and synthetic data; never copy production tokens for convenience.
- Keep real secrets out of fixtures, test snapshots, and sample files.
- Run integration tests with least-privilege test credentials in isolated environments.
- For negative tests, use secret aliases and revocable test tokens, avoiding exposure of real data.
- When testing rotation, fault injection, or incident recovery, use simulated/controlled environments and review impact.
- Ensure test logging does not print secret values into CI artifacts.

A sandbox secret is still a secret if it can be abused to incur cost or access sensitive test data; never put it in a public repository by default.

### 16.3. Separation of Duties and Break-Glass

Consider separating these roles:

| Role | Primary permissions | Key restrictions |
| --- | --- | --- |
| Developer | Read code, non-secret config, run sandbox | No default access to read production secrets |
| Build pipeline | Build/test artifacts | Cannot read production payment provider keys |
| Release pipeline | Deploy approved artifacts | Does not need to export raw signing keys |
| Service runtime | Use exact credentials/capabilities needed for function | Cannot alter IAM/secret policies |
| Secret rotation automation | Issue/rotate/revoke within approved scope | Cannot grant itself unbounded permissions |
| Security/incident responder | Investigate, revoke, and recover per procedure | Elevated access is time-bound, approved, and audited |

**Break-glass** should not be a pre-populated admin environment variable inside every container. If emergency access is needed, it must have a distinct identity, scope, expiration, justification, alerts, post-incident review, and clear revocation path.

## 17. Incident Response: Suspected Secret Exposure

### 17.1. Beyond Just “Changing the Password”

When a token is found in logs or a workload is compromised, determine:

1. **Which credential/capability** may be exposed; raw secret or metadata only?
2. **Exposure source:** logs, artifacts, containers, support tickets, backups, or an abused service account?
3. **Scope:** a token for one action/tenant or all of production?
4. **Timeline:** since when could it have been exposed, when does it expire, and are sessions open?
5. **Accepting targets:** which providers, DBs, storage, KMS, and services accept this credential?
6. **Actions taken:** what do audits show about usage and outcomes; which data/transactions were affected?
7. **Containment options:** can you revoke immediately, disable accounts, block egress, or pause sensitive actions?
8. **Recovery:** which gates govern credential replacement, trust updates, verification tests, and re-enabling functionality?

Distinguish **removing observable copies** from **rendering the credential unusable**. Deleting a log line does not revoke a copied token; rotating a token does not automatically delete copies sitting in artifacts.

### 17.2. Illustrative Response Sequence

```mermaid
flowchart TD
    D["Detect suspected credential exposure"] --> T["Triage: type, scope, owner, timestamp"]
    T --> I["Isolate workload / reduce permissions per plan"]
    I --> R["Revoke / rotate / replace credential"]
    R --> V["Verify new identity and permissions"]
    V --> A["Reconcile audit, outcomes, and affected data"]
    A --> C["Handle copies in logs/artifacts/backups appropriately"]
    C --> P["Restore functionality with verification"]
    P --> L["Post-incident: update policies, tests, runbooks"]
```

Steps may execute in parallel during a real incident under coordinated procedures. If a credential provider lacks immediate revocation, constrain allowed actions and exposure windows using available controls instead of assuming rotation alone solves it.

### 17.3. Care with Audits and Investigations

Investigating does not mean copying secrets into tickets or chat. Use:

- Secret/certificate reference IDs, fingerprints, or versions **when doing so does not expose sensitive data and is properly controlled**.
- Timestamps, identities, secret actions, environments, and policy decisions/outcomes.
- Events from secret managers, KMS, providers, and applications.
- Forensic artifacts with restricted access, retention limits, and integrity protection.

When the threat is a compromised signing key, assess impact on **already-issued tokens** and verifiers, not only the workload holding the key.

## 18. Verifying Secret Boundaries with Positive, Negative, and Fault Tests

### 18.1. Effective Permissions Test Matrix

| Test | Context | Expected result |
| --- | --- | --- |
| Valid workload/secret | Payment Adapter requests charge credential for its environment | Allow within approved scope; audit omits key |
| Wrong workload | Order Service requests payment credential | Deny |
| Wrong function | Notification Worker requests refund credential | Deny |
| Wrong environment | Staging workload requests production secret | Deny |
| Enumeration rights | Payment Adapter attempts to list all production secrets | Deny if outside task |
| Policy tampering | Runtime workload tries to grant itself read access to another secret | Deny |
| Wrong audience | Token issued for another service presented to secret manager | Deny |
| Expired token | Workload presents expired credential/identity proof | Deny or refresh per procedure |
| Cross-tenant | Tenant A job tries to obtain tenant B credential | Deny; no provider call |
| Wrong provider account | Worker alters `accountRef` bypassing approved mapping | Deny |
| Control plane failure | Workload fails to verify identity | No secret issued |
| Stale cache | Credential revoked while SDK cache still holds it | Does not exceed approved validity window |
| Secrets Manager outage | Payment request cannot fetch valid credential | No admin fallback; controlled error/wait |
| Rotating keys | Old/new credentials coexist during transition window | Only approved versions work |
| SDK debug | Trigger API error with canary token | Canary does not appear in logs/traces/artifacts |
| Untrusted CI job | PR build tries to read production secret | Deny; no secret in environment |
| Backup restore | Restoring old configuration | Does not resurrect wildcard grants or revoked secrets |
| Compromised workload | Attempt action outside identity's permissions | Blocked by IAM/KMS/provider/data layer |

**Run negative tests using real identity types and policies** in a controlled test environment. A mocked test returning `secrets.get() => DENY` does not prove production IAM will deny an overlapping wildcard role.

### 18.2. Testing Leaks and Side Effects

Do not measure only HTTP 403 responses. For a denied request:

- No secret returned in the response or exception.
- No provider call executed on behalf of an unauthorized user.
- No payment job or email dispatched.
- No token written to queues/dead-letter queues, metric labels, traces, or error trackers.
- No records of another tenant read via an overly broad credential.
- Audit accurately logs actor/workload, action, policy version, and outcome.

A denial may still generate a **security audit/counter for the denied action**; that is an intentional security side effect, distinct from the prohibited business operation.

### 18.3. Safe Canary Secret Testing

A test string with no real privileges can serve as a **canary** to detect unintended log or artifact paths:

1. Choose a fake secret strictly for test environments that cannot call real services.
2. Inject the canary through the corresponding injection/SDK path within approved scope.
3. Simulate debug conditions, exceptions, retries, timeouts, and crash reports.
4. Inspect designated sinks: logs, traces, alerts, DLQ, CI artifacts, and support events.
5. If the canary appears outside the boundary, fix both the source and collector and re-test.

Canary tests do not prove **every encoding and leak path** is covered; they provide supplemental evidence. Never use real production secrets as canaries.

### 18.4. Mutation Testing in Isolated Environments

Intentionally inject flaws into test configurations:

- Open wildcard `secret.read production/*` to Order API.
- Mount the payment key into Notification Worker.
- Add `catch { return ADMIN_KEY; }` when the secret manager fails.
- Switch secret mapping to use a client-supplied `tenant_id`.
- Remove Authorization header filtering in the error tracker.
- Extend token TTL without checking revocation policy.
- Put production credentials into an untrusted build job.

Test suites, policy-as-code, or guardrails must catch these regressions. **Never push privilege-breaking mutations to production** or commit them into release artifacts.

## 19. Rollout and Practical Exercise: Separating Secrets in a Legacy SaaS

### 19.1. Migration Roadmap

| Phase | Work | Verification gate |
| --- | --- | --- |
| **0. Inventory** | Secrets, owners, workloads, storage locations, permissions, consumers, providers, backups | No raw secrets in documentation |
| **1. Define invariants** | Scope, boundaries, environments, privacy, failure behavior | Threat scenarios and negative tests defined |
| **2. Establish identity** | Workload identity/federation, trust anchors, and policies | Workloads cannot self-assert other identities |
| **3. Provision stores** | Secret paths, KMS keys, IAM/ACLs, audit | Narrow permissions and deny by default |
| **4. Remove shared injection** | Stop injecting all secrets into every process; split Payment/Email/Webhook | Test each workload cannot read unneeded secrets |
| **5. Migrate consumers** | SDK/mount/credential broker, reload, TTL | Canary works properly without leaks |
| **6. Rotate shared credentials** | Issue new, cut over services, revoke shared secrets | No valid caller still needs old credentials |
| **7. Restrict network/runtime** | Egress, service accounts, mounts, debug/CI rights | No direct bypasses |
| **8. Rollout with guardrails** | Mixed-version, canary, monitoring, fault injection | No fail-open, no cross-tenant |
| **9. Cleanup** | Remove old permissions, extra env vars, artifacts, exceptions, backdoors | Effective permissions match design |
| **10. Sustain** | Scheduled/event-driven rotation, audit reviews, runbooks | Owners and re-evaluation triggers assigned |

For high-value secrets, do not wait for the entire migration to finish before fixing an active exposure. Prioritize **immediate isolation, revocation, or scope reduction** with an appropriate continuity plan.

### 19.2. Mixed-Version State

During canary, the new Payment Adapter fetches its dedicated credential while an older replica still holds the shared `PAYMENT_API_KEY`. If operators revoke the old key immediately, old replicas fail; if kept indefinitely, the new boundary is not truly enforced.

Determine:

- Which versions have stopped reading the old secret?
- Are there long-running jobs, caches, or connection pools using the old credential?
- Do new services accept the old secret version format?
- Do trust policies and provider credentials support overlap?
- Would a code rollback force runtime to request broad credentials that were already revoked?
- Which is safer when rollback is impossible: roll forward or pause sensitive functions?

**The goal is not “never have an incident,” but never turning an incident into a reason to reopen global privileges.**

### 19.3. Practical Exercise Prompt

A team is migrating an e-commerce SaaS from a monolith to microservices. Current state:

1. Order API, Payment Adapter, and Notification Worker all receive `PRODUCTION_ALL_SECRETS` via environment variables.
2. CI jobs run under a cloud admin role able to read/export all secrets.
3. The payment provider has one key shared for both charge and refund.
4. Webhook Receiver logs full request headers when signature verification fails.
5. Notification Worker uses `tenant_id` from the message to construct the email provider secret path.
6. An SDK sends raw requests/responses to the error tracker in debug mode.
7. In staging, services share the same issuer/trust policy as production without clear privilege separation.
8. When the secret manager fails, code falls back to an old admin key stored inside the image.
9. A backup holds old credentials and could restore both secrets and broad wildcard permissions.
10. The team only has functional payment success tests for tenant A and has never tested rotation.

**Tasks:**

- Draw trust boundaries and mark incorrect secret paths.
- Create an inventory of at least six secrets/capabilities with owners and authorized workloads.
- Write five security invariants with clear negative tests.
- Propose policies for Payment Adapter, Notification Worker, Webhook Receiver, and CI/CD.
- Explain how to prevent confused deputy when Payment Adapter is the only component holding the provider credential.
- Design credential retrieval using workload identity and choose an injection mechanism.
- Plan rotation to revoke the shared secret in a mixed-version state.
- Select fault injection and leak tests that must pass before rollout.

### 19.4. Reference Solution Direction

**Boundaries:** remove shared secret injection; Payment Adapter holds only the charge capability, with a separate conditional refund workflow; Notification Worker uses verified jobs to resolve provider accounts rather than trusting message tenant IDs; Webhook Receiver holds only the verification key/secret per provider without charge permissions. Order API sends authorized business commands without passing payment keys.

**Identity and permissions:** each production workload has its own identity, with secret-store ACLs restricting action/resource/environment; CI builds cannot read production secrets. Runtime cannot manage policies; KMS Sign/Decrypt operations are separated from key administration rights.

**Logging:** strip raw Authorization/sensitive headers/bodies at the source and error tracker; run canary tests in an isolated environment. Never let logs become a secondary credential store.

**Rotation:** issue new credentials within provider limits, migrate canary services, verify, revoke shared secrets, audit replicas/jobs/backups, and alert on old credential usage. If the provider lacks overlap support, execute a controlled cutover with a safe degraded mode.

**Fail securely:** without a trusted secret manager or policy, do not execute unauthorized charges/refunds; never fall back to an admin key from the image. Errors should report accurate types (deny, unavailable, expired), while responses disclose no secrets.

**Testing:** Order API cannot read payment keys, CI cannot read prod secrets, staging has no prod rights, Notification Worker cannot read other tenants' credentials, logs contain no canaries, old tokens fail beyond revocation limits, and policy outages cause no provider side effects.

### 19.5. Rollout Stop Criteria

Halt expansion or disable risky paths upon observing:

- Production secrets appearing out of scope in logs, queues, artifacts, responses, or error trackers.
- Low-privilege services reading payment/email credentials outside their responsibility.
- Staging/test workloads accessing production secrets.
- APIs without proper authorization triggering provider calls via a key-holding service.
- Secret manager/PDP errors causing hardcoded admin credentials to be used.
- Revoked credentials still working past the approved validity window.
- Rollback procedures recreating `PRODUCTION_ALL_SECRETS` or wildcard permissions.

Release gates should require **test evidence and configuration versions**; functional success or absence of 5xx errors does not prove the secret boundary holds.

## 20. Pre-Deployment Design Review Checklist

- [ ] Identified secrets/capabilities, owners, environments, workloads, tenants, and exposure consequences.
- [ ] Inventory stores no raw secrets; includes references, purpose, scope, TTL/rotation, and owners.
- [ ] Mapped trust boundaries from issuers/secret managers to runtime, providers, CI/CD, backups, and telemetry.
- [ ] Workload identity is verified from trusted sources; privileges are never self-granted from headers/messages.
- [ ] Secret manager/IAM/KMS grants permissions strictly by required actor, action, resource, environment, and context.
- [ ] No shared service accounts or root credentials across workloads with distinct responsibilities.
- [ ] Payment/email/webhook secrets are kept out of services that do not need them, including test environments.
- [ ] `read key` is not conflated with `Sign`/`Decrypt` authority; every capability has a policy.
- [ ] Payment/Email Adapters enforce business authorization before using provider credentials.
- [ ] Tenant/provider secret mappings derive from verified data, not self-asserted `tenant_id`.
- [ ] Decided secret delivery mechanism (ENV, file mount, SDK, broker, or KMS operation) and reload/rotation handling.
- [ ] Runtime/containers, network egress, secret mounts, debug/exec, and metadata endpoints are appropriately restricted.
- [ ] Secrets do not enter source, images, artifacts, logs, traces, queues, DLQs, crash dumps, or out-of-scope URLs.
- [ ] Build/release/runtime have separate identities and permissions; untrusted PRs/builds cannot read production secrets.
- [ ] Rotation/revocation procedures address sessions, caches, running workers, mixed versions, and provider limitations.
- [ ] Secret Manager/KMS/identity outages do not cause admin credential fallbacks or fail-open behavior.
- [ ] Incident response, isolation, auditing, and handling of log/backup copies are defined.
- [ ] Positive/negative tests use real workload identities in controlled test environments.
- [ ] Fault injection, leak canary, and side-effect tests prove denied operations do not invoke unauthorized credentials.
- [ ] Canary/rollout, rollback, or roll-forward never resurrect shared secrets or old wildcard grants.
- [ ] Audits distinguish secret issuance decisions from usage and business outcomes without exposing secret values.
- [ ] Residual risks, exceptions, owners, and release criteria are documented in the design/ADR.

## 21. Conclusion

**Designing a secret boundary** means defining and verifying the **boundaries of custody, issuance, and usage authority** for keys, tokens, passwords, and capabilities across a system. Putting every secret into a vault improves storage management, but remains insufficient if every service can read every secret, workloads can borrow another service's permissions, or secrets get copied into logs and artifacts.

This case study demonstrates starting from **trust boundaries and security invariants**, separating workload identities, restricting permissions across secret managers/KMS and providers, protecting runtime data, blocking unintended secret channels, and enforcing business authorization in services holding keys. **Least privilege, secure defaults, defense in depth, and fail securely** must hold during normal operations, dependency failures, rotation, and rollbacks. Only when negative tests, fault injection, leak checks, and effective-permission verification all pass does the secret boundary genuinely shrink the **blast radius** while keeping the system safe to operate and evolve.
